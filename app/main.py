"""Arzi's server: the pages, the API they use, and what guards both.

POST /api/ask      words, typed or spoken -> a line of JSON for each part as it is ready (see agent.ask)
POST /api/notice   a photo of a notice -> the same
WS   /api/live     words while the person speaks (live.py)
     /api/cases    saved paperwork: letter, steps, reminders, the office's clock and the next letter
GET  /api/say      Arzi's own words, spoken

A visitor is known only by a random secret in a cookie that scripts cannot read. It is set when they first ask for
something, and DELETE /api/me removes everything saved under it.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import secrets
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date, datetime, time as clock_time, timedelta
from typing import Callable, Iterator, Literal

import segno
from anyio import to_thread
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, WebSocket
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection

from app import agent, came, clock, content_studio, counter, details, helper, jobs, kb, letter as letters, limits, live, paper, reminders, samvaad_proxy, sarvam_client as sc, translate, video
from app.config import ROOT, Settings
from app.guardrails import check_input
from app.lang import LANGS, STATES, guess, normalise
from app.store import Store

log = logging.getLogger("arzi")
S = Settings()
store: Store | None = None   # opened when the server starts
STATIC = ROOT / "app" / "static"
MAX_UPLOAD = 10 * 1024 * 1024
ROOM = 1024 * 1024   # for the rest of a form, beside its file
YEAR = 365 * 86400


@asynccontextmanager
async def _life(_: FastAPI):
    global store
    store = store or Store(S.db_path)
    translate.store, limits.store, sc.meter = store, store, store.meter

    async def tidy() -> None:
        while True:
            store.purge(S.keep_days)
            await asyncio.sleep(6 * 3600)
    job = asyncio.create_task(tidy())
    to_thread.current_default_thread_limiter().total_tokens = 100   # short requests, each on a thread; 40 is the usual number
    sc.warm(S)
    yield
    job.cancel()


class Shell:
    """Around every request: only Arzi's own pages may use the API, each visitor gets a secret, and pages get their
    security headers. Written as plain ASGI so that streamed answers are not held back."""

    CSP = "; ".join(["default-src 'self'", "script-src 'self' blob: 'wasm-unsafe-eval'", "worker-src 'self' blob:", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
                     "font-src 'self' https://fonts.gstatic.com", "img-src 'self' data: blob:", "media-src 'self' blob: data:",
                     "connect-src 'self' blob: https://apps.sarvam.ai wss://apps.sarvam.ai https://*.sarvam.ai wss://*.sarvam.ai", "object-src 'none'", "base-uri 'none'",
                     "form-action 'self'", "frame-ancestors 'self' https://huggingface.co"])
    HEADERS = {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin",
               "Permissions-Policy": "microphone=(self), camera=(self), geolocation=(), payment=()"}

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        conn, api = HTTPConnection(scope), scope["path"].startswith("/api/")
        if api and not limits.own_page(conn):
            return await Response('{"detail":"not_here"}', 403, media_type="application/json")(scope, receive, send)
        secret = conn.cookies.get("arzi", "")
        new = not limits.SECRET.fullmatch(secret)
        if new:
            secret = secrets.token_urlsafe(32)
        scope.setdefault("state", {})["secret"] = secret
        keep = new and api and scope["method"] == "POST"   # nothing is stored in the browser before it is needed

        most = ROOM + (video.MOST_BYTES if scope["path"] == "/api/video" else MAX_UPLOAD)
        said, got, over, started = conn.headers.get("content-length", ""), 0, False, False
        big = Response('{"detail":"big"}', 413, media_type="application/json", headers={"Connection": "close"})
        if said.isdigit() and int(said) > most:   # refused before any of it is read
            return await big(scope, receive, send)

        async def some():
            """The body, piece by piece. One that turns out to be too big ends here."""
            nonlocal got, over
            message = await receive()
            got += len(message.get("body", b""))
            over = over or got > most
            return {"type": "http.disconnect"} if over else message

        async def reply(message):
            nonlocal started
            if over and not started:   # what the app makes of half a file is not sent
                return
            started = True
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                for k, v in self.HEADERS.items():
                    h.setdefault(k, v)
                h.setdefault("Cache-Control", "no-store" if api else "no-cache")
                if keep:
                    h.append("Set-Cookie", _cookie(conn, secret))
            await send(message)
        try:
            await self.app(scope, some, reply)
        except Exception:
            if not over or started:
                raise
        if over and not started:
            await big(scope, receive, send)


def _cookie(conn: HTTPConnection, secret: str, age: int = YEAR) -> str:
    https = conn.url.scheme == "https" or (S.behind_proxy and conn.headers.get("x-forwarded-proto", "").startswith("https"))
    return f"arzi={secret}; Path=/; Max-Age={age}; HttpOnly; " + ("Secure; SameSite=None; Partitioned" if https else "SameSite=Lax")   # None: Hugging Face shows apps in a frame


class Files(StaticFiles):
    """Windows can register .js as text/plain, and browsers refuse to run a module served that way."""
    TYPES = {".js": "text/javascript; charset=utf-8", ".webmanifest": "application/manifest+json"}

    def file_response(self, full_path, *args, **kwargs):
        r = super().file_response(full_path, *args, **kwargs)
        for end, kind in self.TYPES.items():
            if str(full_path).endswith(end):
                r.headers["content-type"] = kind
        return r


app = FastAPI(title="Arzi", lifespan=_life, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Shell)
app.include_router(samvaad_proxy.router)
app.mount("/static", Files(directory=STATIC), name="static")


# helpers --------------------------------------------------------------------------------------------------

def me(request: Request) -> str:
    return request.state.secret


def costly(request: Request) -> None:
    limits.spend(request, S, store.spent_today() if store else 0)


def mine(case_id: str, secret: str = Depends(me)) -> dict:
    case = store.case(secret, case_id)
    if not case:
        raise HTTPException(404, "no_case")
    return case


def _full(case_id: str, secret: str, **more) -> dict:
    case = store.case(secret, case_id)
    if not case:
        raise HTTPException(404, "no_case")
    return {**agent.full(case, S, store), **more}


def _upload(f: UploadFile) -> bytes:
    data = f.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "big")
    if S.offline:
        raise HTTPException(503, "no_key")
    return data


def _kind(data: bytes) -> str:
    kind = {b"\xff\xd8": "jpg", b"\x89P": "png", b"%P": "pdf", b"RI": "webp"}.get(data[:2])
    if not kind:
        raise HTTPException(415, "not_a_photo")
    return kind


_said: OrderedDict[str, tuple[str, str]] = OrderedDict()   # Arzi's last answers, by a random name, so they can be played


def _sayable(text: str, lang: str) -> str | None:
    if S.offline or not text or not LANGS[lang].voice:
        return None
    token = secrets.token_urlsafe(12)
    _said[token] = (text, lang)
    while len(_said) > 500:
        _said.popitem(last=False)
    return token


def _stream(request: Request, secret: str, key: str, events: Callable[[], Iterator[dict]], case: str = "") -> StreamingResponse:
    """The work goes on without the page (see jobs.py). The same key again joins it, and is not counted or paid for again."""
    job = again = jobs.find(secret, key)

    def lines(job: jobs.Job) -> Iterator[str]:
        lang = S.default_lang
        for e in events():
            job.case = (e.get("case") or {}).get("id") or job.case
            yield json.dumps(e, ensure_ascii=False) + "\n"
            lang = e.get("lang") or (e.get("case") or {}).get("lang") or lang
            if e["type"] in ("answer", "reply") and (token := _sayable(e.get("reply") or e.get("text"), lang)):
                yield json.dumps({"type": "say", "id": token}) + "\n"
    if not job:
        costly(request)
        job = jobs.start(secret, key, lines, lambda: store.forget(secret), case)
    return StreamingResponse(job.listen(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no", **({"X-Arzi-Again": "1"} if again else {})})


# pages ----------------------------------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/line", response_class=HTMLResponse)
def line() -> str:
    return (STATIC / "line.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "mode": "offline" if S.offline else "online"}


@app.get("/api/setup")
def setup(lang: str = "en-IN") -> dict:
    lang = normalise(lang, "en-IN")
    known = list(kb.services().values())
    titles = translate.say([x["title"]["en-IN"] for x in known], lang, S)
    return {"online": not S.offline, "line": samvaad_proxy.ready(), "finds": bool(S.agent_id) and not S.offline, "video": list(content_studio.LANGS) if not S.offline and S.dubs_per_day > 0 else [], "app": S.app_link, "keep_days": S.keep_days,
            "langs": [{"code": k, "en": l.en, "native": l.native, "voice": bool(l.voice), "rtl": l.rtl} for k, l in LANGS.items()],
            "states": [{"code": k, "name": n, "lang": l} for k, (n, l) in STATES.items()],
            "services": [{"id": x["id"], "title": x["title"].get(lang) or t, "states": x.get("states") or []} for x, t in zip(known, titles)]}


# asking ---------------------------------------------------------------------------------------------------

@app.post("/api/ask")
def ask(request: Request, text: str = Form(""), audio: UploadFile | None = File(None), lang: str = Form("auto"), state: str = Form(""), office: str = Form(""),
        case: str = Form(""), who: str = Form("", max_length=60), key: str = Form("", max_length=60), secret: str = Depends(me)) -> StreamingResponse:
    data = _upload(audio) if audio else None
    if not data and not text.strip():
        raise HTTPException(422, "empty")

    def events() -> Iterator[dict]:
        words, spoken, trace = text, lang, []
        if data:
            hint = lang if lang in LANGS else None
            words, heard = sc.start(lambda: sc.transcribe(data, audio.filename or "speech.webm", S, language=hint), trace).result()
            if not words.strip():
                yield {"type": "empty"}
                return
            spoken = hint or normalise(heard, guess(words, S.default_lang))
        yield from agent.ask(words[:3000], S, store, secret, lang=spoken if spoken in LANGS else None, state=state if state in STATES else "",
                             office=office if office in LANGS else None, case_id=case or None, steps=trace, who=helper.name(who))
    return _stream(request, secret, key, events)


@app.post("/api/notice")
def read_notice(request: Request, image: UploadFile = File(...), lang: str = Form("auto"), who: str = Form("", max_length=60), key: str = Form("", max_length=60), secret: str = Depends(me)) -> StreamingResponse:
    data = _upload(image)
    kind = _kind(data)
    return _stream(request, secret, key, lambda: agent.from_notice(data, f"notice.{kind}", S, store, secret, lang if lang in LANGS else None, who=helper.name(who)))


SAMPLES: dict[str, dict] = json.loads((ROOT / "kb" / "samples.json").read_text(encoding="utf-8"))   # tools/samples.py made them


def _example(secret: str, d: dict) -> str:
    """Saves one example as if it had been worked on, with its dates counted from today."""
    ago = d.pop("submitted_ago", None)
    case = store.new_case(secret, *(d.pop(k) for k in ("service", "lang", "office_lang", "state")), **d, sample=True)
    sent = (clock.today() - timedelta(days=ago or 0)).isoformat()
    store.event(case["id"], "notice" if case.get("notice") else "said", lang=case["lang"], on=sent)
    if case.get("letter"):
        store.event(case["id"], "written", langs=[x["lang"] for x in case["letter"]["copies"]], on=sent)
    if ago:
        with store.change(secret, case["id"]) as c:
            c["submitted"] = sent
        store.event(case["id"], "submitted", on=sent)
    if case.get("came"):
        store.event(case["id"], "came", on=case["came"]["date"])
    return case["id"]


@app.post("/api/examples/day")
def example_day(request: Request, lang: str = "en-IN", secret: str = Depends(me)) -> list[dict]:
    """A helper's list with six invented people, so that the list can be tried before there are real ones."""
    limits.spend(request, S, 0)
    _clear_examples(secret, lambda c: c.get("who"))
    for d in helper.example_day(SAMPLES, lang):
        _example(secret, {k: v for k, v in d.items() if k not in ("choices", "photo")})
    return cases(secret)


def _clear_examples(secret: str, which: Callable[[dict], object] = lambda c: True) -> None:
    for c in store.cases(secret):
        if c.get("sample") and which(c):
            store.drop(secret, c["id"])


@app.delete("/api/examples")
def clear_examples(secret: str = Depends(me)) -> list[dict]:
    _clear_examples(secret)
    return cases(secret)


@app.post("/api/examples/{name}")
def example(name: str, request: Request, lang: str = "en-IN", secret: str = Depends(me)) -> dict:
    """A whole result that was made before. It needs neither Sarvam nor credit, so a visitor can always see what Arzi does."""
    limits.spend(request, S, 0)
    d = next((json.loads(json.dumps(SAMPLES[k])) for k in (name, f"{name}:{lang}", f"{name}:en-IN") if k in SAMPLES), None)
    if not d:
        raise HTTPException(404, "no_example")
    more = {k: d.pop(k) for k in ("choices", "photo") if k in d}
    return _full(_example(secret, d), secret, **more)


# a short video, speaking the person's language ----------------------------------------------------------------

@app.post("/api/video", dependencies=[Depends(costly)])
def start_video(film: UploadFile = File(...), lang: str = Form(...), secret: str = Depends(me)) -> dict:
    if S.offline:
        raise HTTPException(503, "no_key")
    if lang not in content_studio.LANGS:
        raise HTTPException(422, "no_voice")
    try:
        return video.begin(film.file, lang, secret, S, store)
    except video.Refused as e:
        raise HTTPException(429 if str(e) == "video_limit" else 422, str(e)) from None
    except Exception:
        log.exception("a video could not be sent")
        raise HTTPException(502, "failed") from None


def _video(token: str, secret: str) -> tuple[dict, str]:
    mine = None if S.offline else store.my_dub(secret, token)
    if not mine:
        raise HTTPException(404, "no_video")
    try:
        return video.look(mine, S)
    except Exception:
        log.exception("a video could not be looked up")
        raise HTTPException(502, "failed") from None


@app.get("/api/video")
def last_video(secret: str = Depends(me)) -> dict | None:
    return _video("", secret)[0] if not S.offline and store.my_dub(secret) else None


@app.get("/api/video/{token}")
def video_state(token: str, secret: str = Depends(me)) -> dict:
    return _video(token, secret)[0]


@app.get("/api/video/{token}/file")
def video_file(token: str, secret: str = Depends(me)) -> StreamingResponse:
    _, url = _video(token, secret)
    if not url:
        raise HTTPException(409, "not_ready")
    try:
        parts, headers = video.fetch(url)
    except Exception:
        log.error("a finished video could not be downloaded")
        raise HTTPException(502, "failed") from None
    return StreamingResponse(parts, media_type="video/mp4", headers=headers)


@app.websocket("/api/live")
async def listen(ws: WebSocket, lang: str = "") -> None:
    if not limits.own_page(ws):
        return await ws.close(1008)
    await ws.accept()
    try:
        if S.offline or lang not in LANGS:
            raise HTTPException(503)
        limits.spend(ws, S, store.spent_today())
    except HTTPException:
        await ws.send_json({"type": "off"})
    else:
        sc.warm(S)
        await live.serve(ws, lang, S, store.meter)
    try:
        await ws.close()
    except RuntimeError:   # the page closed it first
        pass


# saved paperwork ------------------------------------------------------------------------------------------

@app.get("/api/cases")
def cases(secret: str = Depends(me)) -> list[dict]:
    """What needs something first comes first, then what was touched last."""
    return sorted((agent.brief(c, S) for c in store.cases(secret)), key=lambda b: (helper.ORDER.index(b["need"]["kind"]), b["need"]["on"] or "9"))


@app.get("/api/cases/{case_id}")
def one(case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    busy = jobs.writing(case["id"])   # asked first: work that ends in between has then been saved
    return _full(case["id"], secret, writing=busy)


@app.post("/api/cases/{case_id}/again")
def write_again(request: Request, case: dict = Depends(mine), secret: str = Depends(me)) -> StreamingResponse:
    """What is missing, because Sarvam or the server failed while it was written."""
    if not agent.missing(case) or jobs.writing(case["id"]):
        raise HTTPException(409, "not_missing")
    return _stream(request, secret, "", lambda: agent.again(case, S, store, secret), case["id"])


@app.delete("/api/cases/{case_id}", status_code=204)
def drop(case: dict = Depends(mine), secret: str = Depends(me)) -> None:
    store.drop(secret, case["id"])


@app.delete("/api/me")
def forget(request: Request, response: Response, secret: str = Depends(me)) -> dict:
    response.headers["Set-Cookie"] = _cookie(request, "", 0)
    jobs.forget(secret)
    return {"deleted": store.forget(secret)}


class Who(BaseModel):
    who: str = Field(max_length=60)


@app.post("/api/cases/{case_id}/who")
def name_it(body: Who, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """Whose papers these are."""
    with store.change(secret, case["id"]) as c:
        c["who"] = helper.name(body.who)
    return _full(case["id"], secret)


@app.post("/api/cases/{case_id}/hand")
def hand_over(request: Request, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """A link and its QR code, with which the person opens these papers on their own phone, once. The part after # never reaches a server's log."""
    limits.spend(request, S, 0)
    token, until = store.hand(secret, case["id"])
    link = f"{request.headers.get('origin') or str(request.base_url).rstrip('/')}/#/take/{token}"
    return {"link": link, "until": until, "qr": ["".join(map(str, row)) for row in segno.make(link, error="m", micro=False).matrix]}


class Token(BaseModel):
    token: str = Field(max_length=60)


@app.post("/api/take")
def take(body: Token, request: Request, secret: str = Depends(me)) -> dict:
    limits.spend(request, S, 0)
    case = store.take(secret, body.token)
    if not case:
        raise HTTPException(410, "link_gone")
    return _full(case["id"], secret)


class Line(BaseModel):
    copy_: int = Field(alias="copy")
    line: str
    text: str = Field(max_length=2000)


@app.post("/api/cases/{case_id}/line", dependencies=[Depends(costly)])
def change_line(body: Line, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """One line of one copy was typed over. The other copy follows."""
    d = letters.edit(case["letter"], body.copy_, body.line, body.text, S) if case.get("letter") else None
    if not d:
        raise HTTPException(404, "no_line")
    with store.change(secret, case["id"]) as c:
        c["letter"] = d
        c["edits"] = {**(c.get("edits") or {}), body.line: re.sub(r"\[\[[^\]]*\]\]", "", check_input(body.text).text)[:600]}
    return _full(case["id"], secret)


class Office(BaseModel):
    lang: str


@app.post("/api/cases/{case_id}/office", dependencies=[Depends(costly)])
def change_office(body: Office, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    if body.lang not in LANGS or not case.get("letter"):
        raise HTTPException(422, "no_lang")
    d = letters.readdress(case["letter"], kb.get(case["service"]), body.lang, case["lang"], S)
    with store.change(secret, case["id"]) as c:
        c.update(letter=d, office=body.lang, office_lang=d["office_lang"])
    return _full(case["id"], secret)


class Done(BaseModel):
    done: bool


def _step(case: dict, i: int) -> dict:
    steps = case.get("steps") or []
    if not 0 <= i < len(steps):
        raise HTTPException(404, "no_step")
    return steps[i]


@app.post("/api/cases/{case_id}/steps/{i}")
def tick(i: int, body: Done, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    _step(case, i)
    with store.change(secret, case["id"]) as c:
        c["steps"][i]["done"] = body.done
    return _full(case["id"], secret)


@app.post("/api/cases/{case_id}/steps/{i}/smaller", dependencies=[Depends(costly)])
def make_smaller(i: int, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    old = _step(case, i)
    new = agent.smaller(case, i, S)
    if new:
        with store.change(secret, case["id"]) as c:
            if c["steps"][i]["do"] == old["do"]:   # nothing moved while Sarvam was thinking
                c["steps"][i:i + 1] = new
    return _full(case["id"], secret, same=not new)


@app.post("/api/cases/{case_id}/plan", dependencies=[Depends(costly)])
def plan(step: int = Form(...), text: str = Form(""), at: str = Form(""), audio: UploadFile | None = File(None), case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """When will you do it? Said, typed or picked."""
    _step(case, step)
    now, when = clock.now(), None
    if at:
        try:
            when = datetime.fromisoformat(at).replace(tzinfo=clock.IST)
        except ValueError:
            pass
    else:
        said = sc.transcribe(_upload(audio), audio.filename or "speech.webm", S, language=case["lang"])[0] if audio else text
        when = clock.when(translate.readable(check_input(said).text, case["lang"], S), now, S) if said.strip() and not S.offline else None
    if not when or not now < when < now + timedelta(days=366):
        raise HTTPException(422, "no_time")
    with store.change(secret, case["id"]) as c:
        c["steps"][step]["at"] = when.isoformat()
    return _full(case["id"], secret)


# at the counter -------------------------------------------------------------------------------------------

def _desk(desk: str) -> str:
    if desk not in LANGS:
        raise HTTPException(422, "no_lang")
    return desk


@app.get("/api/cases/{case_id}/counter")
def ready_words(desk: str, case: dict = Depends(mine)) -> dict:
    """The usual questions in both languages. They come from the phrase book, so they work without any credit left."""
    return {"phrases": [{**p, "say": _sayable(p["theirs"], desk)} for p in counter.phrases(case["lang"], _desk(desk), S)]}


@app.post("/api/cases/{case_id}/counter", dependencies=[Depends(costly)])
def at_counter(who: Literal["me", "desk"] = Form(...), desk: str = Form(...), text: str = Form(""), audio: UploadFile | None = File(None), case: dict = Depends(mine)) -> dict:
    """One of the two has spoken. The other one reads and hears it in their own language."""
    source, target = (case["lang"], _desk(desk))[::1 if who == "me" else -1]
    said = sc.transcribe(_upload(audio), audio.filename or "speech.webm", S, language=source)[0] if audio else text
    try:
        d = counter.cross(said, source, target, S)
    except Exception as e:
        log.warning("counter failed: %s", type(e).__name__)
        raise HTTPException(502, "failed")
    if not d:
        raise HTTPException(422, "empty")
    return {**d, "who": who, "say": _sayable(d["shown"], target)}


class Said(BaseModel):
    who: Literal["me", "desk"]
    en: str = Field(max_length=2000)


class Talk(BaseModel):
    talk: list[Said] = Field(max_length=80)


@app.post("/api/cases/{case_id}/counter/done", dependencies=[Depends(costly)])
def counter_done(body: Talk, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """What the officer told them becomes the next steps. The conversation itself is not saved."""
    try:
        d = counter.told([x.model_dump() for x in body.talk], case["lang"], S)
    except Exception as e:
        log.warning("counter steps failed: %s", type(e).__name__)
        raise HTTPException(502, "failed")
    with store.change(secret, case["id"]) as c:
        steps = c.get("steps") or []
        at = next((i for i, x in enumerate(steps) if not x.get("done")), len(steps))
        c["steps"] = [*steps[:at], *d["steps"], *steps[at:]]
    if body.talk:
        store.event(case["id"], "counter", steps=len(d["steps"]))
    return _full(case["id"], secret, told=len(d["steps"]), accepted=d["accepted"], given=d["receipt"])


@app.post("/api/cases/{case_id}/came", dependencies=[Depends(costly)])
def answer_came(image: UploadFile = File(...), case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """A photo of the office's answer: which requests did it answer? The photo is not kept."""
    if not case["submitted"] or not case.get("letter"):
        raise HTTPException(409, "early")
    data = _upload(image)
    try:
        d = came.read(data, f"answer.{_kind(data)}", case, S)
    except HTTPException:
        raise
    except Exception as e:
        log.warning("answer failed: %s", type(e).__name__)
        d = None
    if not d:
        raise HTTPException(422, "unread")
    with store.change(secret, case["id"]) as c:
        c["came"] = d
    store.event(case["id"], "came")
    return _full(case["id"], secret)


@app.post("/api/cases/{case_id}/details", dependencies=[Depends(costly)])
def say_details(audio: UploadFile | None = File(None), text: str = Form("", max_length=1000), case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """Name, address and whatever else the letter still needs, said in one go. filled: how many blanks that was."""
    d = case.get("letter")
    if not d or case["submitted"]:
        raise HTTPException(409, "late")
    if not audio and not text.strip():
        raise HTTPException(422, "empty")
    if audio:
        data = _upload(audio)
        try:
            said, values = details.hear(data, audio.filename or "speech.webm", d, case["lang"], S)
        except Exception as e:
            log.warning("details failed: %s", type(e).__name__)
            raise HTTPException(502, "failed")
    else:
        said = translate.readable(check_input(text).text, case["lang"], S)
        values = details.given({k: v for k, (_, v) in details.blanks(d).items()}, said, S)
    if not said.strip():
        raise HTTPException(422, "empty")
    values = details.sure(values, {k: v for k, (_, v) in details.blanks(d).items()}, said, S)
    if values:
        new = details.fill(d, values, S)
        with store.change(secret, case["id"]) as c:
            if not c or c["letter"] != d:   # changed meanwhile: nothing is overwritten
                raise HTTPException(409, "late")
            c["letter"], c["words"] = new, [*c["words"][:1], *c["words"][1:][-10:], said]   # a later change writes the letter again from these
    return _full(case["id"], secret, filled=len(values), said=said)


@app.post("/api/cases/{case_id}/receipt", dependencies=[Depends(costly)])
def read_receipt(image: UploadFile = File(...), case: dict = Depends(mine)) -> dict:
    """The number and day on the office's receipt, for the person to check. Neither they nor the photo are saved here."""
    data = _upload(image)
    d = paper.read_receipt(data, _kind(data), S)
    if not d["date"] and not d["number"]:
        raise HTTPException(422, "unread")
    return d


class Submitted(BaseModel):
    date: date
    receipt: str = ""


@app.post("/api/cases/{case_id}/submitted")
def submitted(body: Submitted, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    if not timedelta(0) <= clock.today() - body.date <= timedelta(days=365):
        raise HTTPException(422, "no_date")
    receipt = check_input(body.receipt).text.replace("[removed]", "").strip()[:60]
    with store.change(secret, case["id"]) as c:
        c["submitted"], c["receipt"] = body.date.isoformat(), receipt
    store.event(case["id"], "submitted", on=body.date.isoformat(), receipt=receipt)
    return _full(case["id"], secret)


class Reply(BaseModel):
    result: str = Field(pattern="^(none|refused|done)$")


@app.post("/api/cases/{case_id}/reply")
def replied(body: Reply, request: Request, case: dict = Depends(mine), secret: str = Depends(me)) -> dict:
    """What came of it: settled, nothing, or an answer that does not settle it."""
    if body.result == "done":
        with store.change(secret, case["id"]) as c:
            c["closed"] = clock.today().isoformat()
        store.event(case["id"], "done")
        return _full(case["id"], secret)
    c = clock.view(case)
    if not case["submitted"] or not case.get("letter") or (body.result == "none" and c["official"] and not c["late"]):
        raise HTTPException(409, "early")
    costly(request)
    return _full(agent.next_case(case, body.result, S, store, secret)["id"], secret)


@app.get("/api/cases/{case_id}/reminder.ics")
def reminder(request: Request, case: dict = Depends(mine)) -> Response:
    """The planned steps, the notice's last date and the end of the office's time, as calendar alarms."""
    title, ten = agent.brief(case, S)["title"], lambda d: datetime.combine(d, clock_time(10), clock.IST)
    items = [(x["do"], datetime.fromisoformat(x["at"]), title) for x in case.get("steps") or [] if x.get("at") and not x.get("done")]
    c, n = clock.view(case), case.get("notice")
    if c["last"] and not case["closed"]:
        items.append((title, ten(date.fromisoformat(c["last"]) + timedelta(days=1)), c["last"]))
    if n and n["deadline"]:
        items.append((title, ten(date.fromisoformat(n["deadline"]) - timedelta(days=2)), n["deadline"]))
    items = [x for x in items if x[1] > datetime.now(clock.IST)] or items
    if not items:
        raise HTTPException(404, "no_time")
    return Response(reminders.ics(case["id"], items, f"{request.base_url}#/work/{case['id']}"), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="arzi-reminder.ics"'})


# speaking -------------------------------------------------------------------------------------------------

_voices: OrderedDict[str, bytes] = OrderedDict()   # a sentence heard twice is paid for once


def _voice(text: str, lang: str, request: Request) -> Response:
    if S.offline or not LANGS[lang].voice:
        raise HTTPException(404, "no_voice")
    key = hashlib.sha256(f"{lang}:{text}".encode()).hexdigest()
    if key in _voices:
        _voices.move_to_end(key)
        return Response(_voices[key], media_type="audio/mpeg")
    costly(request)
    parts = sc.speak_stream(text, lang, S)
    first = next(parts)   # a failure must be an error code, not half a sound

    def run() -> Iterator[bytes]:
        whole = [first]
        yield first
        for p in parts:
            whole.append(p)
            yield p
        _voices[key] = b"".join(whole)
        while len(_voices) > 200:
            _voices.popitem(last=False)
    return StreamingResponse(run(), media_type="audio/mpeg")


@app.get("/api/say/{token}")
def say(token: str, request: Request) -> Response:
    if token not in _said:
        raise HTTPException(404, "gone")
    return _voice(*_said[token], request)


@app.get("/api/cases/{case_id}/copies/{n}/say")
def read_aloud(n: int, request: Request, line: str = "", ahead: bool = False, case: dict = Depends(mine)) -> Response:
    """The whole copy, or one line of it, so that the page can show which line is being read. ahead: the next letter."""
    made = ((agent.ahead(case, S) if ahead else case.get("letter")) or {}).get("copies") or []
    if not 0 <= n < len(made):
        raise HTTPException(404, "no_copy")
    text = letters.spoken(made[n], line)
    if not text:
        raise HTTPException(404, "no_line")
    return _voice(text, made[n]["lang"], request)
