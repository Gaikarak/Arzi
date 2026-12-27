"""Every call to Sarvam lives here, over one shared connection.

Saaras hears, Sarvam 105B thinks, Sarvam Prism checks, Sarvam Translate and Mayura translate, Bulbul speaks and
Document AI reads photos. Dictate fills a form from speech, and a model on Token Factory
looks at a picture and says what it is. Each call has a time limit and one retry, and is timed and priced. Sarvam allows an account
so many requests a minute. When they are used up, a letter waits its turn for up to two minutes, because a person would rather
have the right letter a little later; anything that somebody is waiting to hear gives up after a few seconds. When Sarvam keeps failing, that service
is skipped for a short while, so a person gets the fallback at once instead of waiting.

Without SARVAM_API_KEY these raise OfflineError and the app answers from its own official facts.
"""
from __future__ import annotations

import base64
import contextvars
import io
import itertools
import json
import random
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from typing import Any, Callable, Iterator

from app.config import Settings
from app.lang import LANGS

FALLBACK_TTS_MODEL = "bulbul:v4-flash"
TRANSLATE, TRANSLATE_2, CHECK, EXTRACT = "sarvam-translate:v1", "mayura:v1", "sarvam-prism", "doc-ai-extract"
# Rupees, from docs.sarvam.ai on 25 Dec 2026: chat and checks per million tokens, text per 1,000 characters, speech per minute.
CHAT_IN, CHAT_CACHED, CHAT_OUT, CHECK_RATE, TEXT_RATE, HEAR_RATE, PAGE_RATE = 10.0, 0.25, 25.0, 4.0, 2.0, 0.49, 1.0
DICTATE_RATE, LOOK_IN, LOOK_CACHED, LOOK_OUT = 0.5, 35.0, 10.0, 90.0   # Dictate per minute; gemma4 on Token Factory per million tokens
TRIP, COOL = 3, 20.0   # after 3 failures in a row, wait 20 seconds before trying that service again
WAITS, LONGEST, ASKED = (0.6, 1.2, 2.4), 3.0, 20.0   # seconds, when Sarvam says "too many requests": its allowance refills all the time. ASKED: the longest pause taken from its Retry-After


class OfflineError(RuntimeError):
    """No key: the app runs on its own facts and templates."""


class Busy(RuntimeError):
    """This Sarvam service has just failed several times, so Arzi does not make the person wait for it."""


_trace: contextvars.ContextVar[list | None] = contextvars.ContextVar("trace", default=None)
_patience: contextvars.ContextVar[float] = contextvars.ContextVar("patience", default=0.0)   # seconds this piece of work may wait for its turn
_down: dict[str, tuple[int, float]] = {}
_full: dict[str, float] = {}   # until when each model has said "too many requests"
_lock = threading.Lock()
# These threads mostly wait for Sarvam, so there can be many. More of them than Sarvam allows requests does no harm: they take turns.
_leaves = ThreadPoolExecutor(128, "sarvam")   # single calls; nothing in this pool ever waits for the pool itself
_jobs = ThreadPoolExecutor(128, "work")       # longer pieces, such as a whole letter, which use the pool above
_searches = ThreadPoolExecutor(16, "search")  # searches of government websites take up to 75 seconds, so they never use the letters' places
meter: Callable[..., None] | None = None     # main.py points this at the store


@lru_cache(maxsize=4)
def _line(key: str):
    """Connections stay open between requests: measured from India, a call on a new one takes 135 ms and on an open one 58."""
    import httpx

    return httpx.Client(timeout=30, follow_redirects=True, limits=httpx.Limits(max_connections=300, max_keepalive_connections=60, keepalive_expiry=300))


@lru_cache(maxsize=4)
def _connect(key: str):
    from sarvamai import SarvamAI

    return SarvamAI(api_subscription_key=key, timeout=30, httpx_client=_line(key))


def warm(s: Settings, lines: int = 3) -> list[Future]:
    """Open connections while the person is still speaking. It asks Sarvam's front page, without the key, so it costs nothing."""
    return [] if s.offline else [_leaves.submit(_line(s.api_key).get, "https://api.sarvam.ai/") for _ in range(lines)]


def client(s: Settings):
    if s.offline:
        raise OfflineError("SARVAM_API_KEY is not set")
    return _connect(s.api_key)


def reset() -> None:
    _down.clear()
    _full.clear()


@contextmanager
def tracing() -> Iterator[list[dict]]:
    """Collect what each step did, how long it took and what it cost."""
    steps: list[dict] = []
    token = _trace.set(steps)
    try:
        yield steps
    finally:
        _trace.reset(token)


def _submit(pool: ThreadPoolExecutor, fn: Callable[[], Any], steps: list | None = None) -> Future:
    ctx = contextvars.copy_context()
    if steps is not None:
        ctx.run(_trace.set, steps)
    return pool.submit(ctx.run, fn)


def together(fns: list[Callable[[], Any]]) -> list[Any]:
    """Run single Sarvam calls side by side and give the answers back in order."""
    return [f.result() for f in [_submit(_leaves, fn) for fn in fns]]


def start(fn: Callable[[], Any], steps: list | None = None, search: bool = False) -> Future:
    """Run a longer piece of work in the background, adding what it does to `steps`."""
    return _submit(_searches if search else _jobs, fn, steps)


@contextmanager
def patient(seconds: float) -> Iterator[None]:
    """Work inside may wait this long for its turn, each time Sarvam's requests for the minute are used up."""
    token = _patience.set(seconds)
    try:
        yield
    finally:
        _patience.reset(token)


def _record(what: str, model: str, units: float, rupees: float, t: float, ok: bool) -> None:
    ms, steps = int((time.perf_counter() - t) * 1000), _trace.get()
    if steps is not None:
        steps.append({"what": what, "model": model, "ms": ms, "rupees": rupees, "ok": ok})
    if meter:
        meter(what, model, units, rupees, ms, ok)


def _guard(what: str) -> None:
    fails, since = _down.get(what, (0, 0.0))
    if fails >= TRIP and time.monotonic() - since < COOL:
        raise Busy(f"{what} is not answering")


def _mark(what: str, error: Exception | None) -> None:
    code = getattr(error, "status_code", None)
    with _lock:
        if error is None or (code and 400 <= code < 500 and code != 408):   # our mistake or a full minute, not an outage
            _down.pop(what, None)
        else:
            _down[what] = (_down.get(what, (0, 0.0))[0] + 1, time.monotonic())


def _pause(model: str, n: int, error: Exception) -> float:
    """Sarvam said "too many requests" for the nth time. Everybody who can wait now does, without asking again first."""
    try:
        said = float((getattr(error, "headers", None) or {}).get("retry-after") or 0)
    except (TypeError, ValueError, AttributeError):
        said = 0.0
    wait = min(said, ASKED) or (WAITS[n] if n < len(WAITS) else LONGEST)
    _full[model] = time.monotonic() + wait
    return wait


def _wait_turn(model: str, end: float) -> None:
    while (left := min(_full.get(model, 0.0), end) - time.monotonic()) > 0:
        time.sleep(min(left * random.uniform(1, 1.6), max(end - time.monotonic(), 0)) or .01)   # not all at the same moment


def _call(what: str, model: str, fn: Callable[[], Any], cost: Callable[[Any], tuple[float, float]]) -> Any:
    """cost(result) gives (units, rupees)."""
    _guard(what)
    t, patience = time.perf_counter(), _patience.get()
    end = time.monotonic() + patience
    for n in itertools.count():
        if patience:
            _wait_turn(model, end)
        try:
            r = fn()
            break
        except Exception as e:
            if getattr(e, "status_code", None) == 429:
                wait = _pause(model, n, e)
                if patience and time.monotonic() + wait <= end:
                    continue
                if not patience and n < len(WAITS):
                    time.sleep(min(wait, WAITS[n]) * random.uniform(0.7, 1.4))
                    continue
            _mark(what, e)
            _record(what, model, 0, 0.0, t, False)
            raise
    _mark(what, None)
    _record(what, model, *cost(r), t, True)
    return r


def _limits(seconds: int, retries: int = 1) -> dict:
    return {"timeout_in_seconds": seconds, "max_retries": retries}


def transcribe(audio: bytes, filename: str, s: Settings, language: str | None = None) -> tuple[str, str | None]:
    """Saaras V4. Returns the words and the language it heard."""
    c = client(s)
    f = io.BytesIO(audio)
    f.name = filename or "speech.webm"
    minutes = len(audio) / (32000 if f.name.endswith(".wav") else 4000) / 60   # near enough for a price
    r = _call("hear", s.stt_model,
              lambda: c.speech_to_text.transcribe(file=f, model=s.stt_model, mode="transcribe", language_code=language or "unknown", request_options=_limits(30)),
              lambda r: (minutes, minutes * HEAR_RATE))
    return r.transcript.strip(), r.language_code


def dictate(audio: bytes, filename: str, s: Settings, language: str, rules: str, reference: str = "") -> tuple[str, dict, str | None]:
    """Sarvam Dictate, up to 30 seconds. Returns the finished words, the form that `rules` describe, and the language."""
    c = client(s)
    f = io.BytesIO(audio)
    f.name = filename or "speech.webm"
    minutes = len(audio) / (32000 if f.name.endswith(".wav") else 4000) / 60
    code = {"od-IN": "or-IN"}   # Dictate's own code for Odia
    r = _call("dictate", "dictate",
              lambda: c.dictate.transcribe(file=(f.name, audio), language_code=code.get(language, language), output_rules=rules, request_options=_limits(45),
                                           **({"context": {"reference": reference}} if reference else {})),
              lambda r: (minutes, minutes * DICTATE_RATE))
    try:
        form = parse_json(getattr(r.output, "text", None) or "{}")
    except ValueError:
        form = {}
    return r.text.strip(), form, {v: k for k, v in code.items()}.get(r.language_code, r.language_code)


def look(image: bytes, kind: str, ask: str, s: Settings) -> dict:
    """A model on Sarvam Token Factory looks at a picture and answers in JSON."""
    c = client(s)
    url = f"data:image/{'jpeg' if kind == 'jpg' else kind};base64,{base64.b64encode(image).decode()}"

    def price(r: Any) -> tuple[float, float]:
        u = getattr(r, "usage", None)
        tin, tout = getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0
        old = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        return tin + tout, ((tin - old) * LOOK_IN + old * LOOK_CACHED + tout * LOOK_OUT) / 1e6
    r = _call("look", s.vision_model,
              lambda: c.chat.completions_v2(model=s.vision_model, temperature=0.1, max_tokens=1500, request_options=_limits(30),
                                            messages=[{"role": "user", "content": [{"type": "text", "text": ask}, {"type": "image_url", "image_url": {"url": url}}]}]), price)
    return parse_json(r.choices[0].message.content or "{}")


def _voice(text: str, lang: str, s: Settings) -> dict[str, Any]:
    speaker = s.tts_speaker or LANGS[lang].voice
    return {"text": text[:2400], "language_code": lang, "model": s.tts_model, **({"speaker": speaker} if speaker else {})}


def speak(text: str, lang: str, s: Settings) -> bytes:
    """Bulbul V4 Flash. Returns WAV bytes."""
    c, kwargs = client(s), _voice(text, lang, s)
    price = lambda r: (len(kwargs["text"]), len(kwargs["text"]) / 1000 * TEXT_RATE)
    try:
        r = _call("speak", kwargs["model"], lambda: c.text_to_speech.convert(**kwargs, request_options=_limits(30)), price)
    except Busy:
        raise
    except Exception:
        # A preview model set in SARVAM_TTS_MODEL may be unavailable: fall back to the public one.
        if kwargs["model"] == FALLBACK_TTS_MODEL:
            raise
        kwargs["model"] = FALLBACK_TTS_MODEL
        kwargs.pop("speaker", None)
        r = _call("speak", kwargs["model"], lambda: c.text_to_speech.convert(**kwargs, request_options=_limits(30)), price)
    return b"".join(base64.b64decode(a) for a in r.audios)


def speak_stream(text: str, lang: str, s: Settings) -> Iterator[bytes]:
    """The same voice as MP3, sent on while Bulbul is still making it, so speech starts sooner."""
    c, kwargs = client(s), _voice(text, lang, s)
    parts = _call("speak", kwargs["model"],
                  lambda: _first(c.text_to_speech.convert_stream(**kwargs, output_audio_codec="mp3", request_options=_limits(40))),
                  lambda r: (len(kwargs["text"]), len(kwargs["text"]) / 1000 * TEXT_RATE))
    yield from parts


def _first(parts: Iterator[bytes]) -> Iterator[bytes]:
    """Wait for the first bytes, so a failure shows up before the page is told that audio is coming."""
    head = next(parts, b"")
    if not head:
        raise RuntimeError("no audio")

    def rest() -> Iterator[bytes]:
        yield head
        yield from parts
    return rest()


def chat(messages: list[dict], s: Settings, tools: list[dict] | None = None, tool_choice: Any = None, json_mode: bool = False,
         max_tokens: int = 2000, reasoning_effort: str | None = "medium", what: str = "think") -> Any:
    """Sarvam 105B. Returns the first choice's message."""
    c = client(s)
    kwargs: dict[str, Any] = {"messages": messages, "model": s.chat_model, "temperature": 0.1, "max_tokens": max_tokens}
    if tools:
        kwargs["tools"] = tools
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if reasoning_effort:
        kwargs["reasoning_effort"] = reasoning_effort

    def price(r: Any) -> tuple[float, float]:
        u = getattr(r, "usage", None)
        tin, tout = getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0
        old = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        return tin + tout, ((tin - old) * CHAT_IN + old * CHAT_CACHED + tout * CHAT_OUT) / 1e6
    return _call(what, s.chat_model, lambda: c.chat.completions(**kwargs, request_options=_limits(25)), price).choices[0].message


def translate(text: str, source: str, target: str, s: Settings, model: str = TRANSLATE) -> str:
    c = client(s)
    extra = {"mode": "formal"} if model == TRANSLATE_2 else {}
    r = _call("translate", model,
              lambda: c.text.translate(input=text, source_language_code=source, target_language_code=target, model=model, request_options=_limits(12), **extra),
              lambda r: (len(text), len(text) / 1000 * TEXT_RATE))
    return r.translated_text


def decide(state: str, questions: dict[str, str], s: Settings) -> dict[str, float]:
    """Sarvam Prism. Each question is answered with how likely 'yes' is, from 0 to 1."""
    c = client(s)
    r = _call("check", CHECK,
              lambda: c.decisions.create(model=CHECK, state=state, questions={k: {"type": "noul", "instructions": q} for k, q in questions.items()}, request_options=_limits(8)),
              lambda r: ((n := (getattr(r.usage, "input_tokens", 0) or 0) + (getattr(r.usage, "output_tokens", 0) or 0)), n * CHECK_RATE / 1e6))
    return {k: float(r.answers[k].noul) for k in questions}


def extract(image: bytes, filename: str, schema: dict, lang: str, s: Settings, instructions: str = "", timeout: float = 60) -> tuple[dict, dict]:
    """Document AI. Returns the fields it found and, for each, how sure it is and where it read it."""
    c = client(s)

    def run() -> Any:
        f = io.BytesIO(image)
        f.name = filename or "photo.jpg"
        job = c.doc_ai.extract(file=[f], schema=json.dumps(schema), language=lang, mode="basic", auto_orient=True,
                               request_options=_limits(30), **({"instructions": instructions} if instructions else {}))
        status, end = job.status, time.monotonic() + timeout
        while status not in ("completed", "partially_completed", "failed", "rejected"):
            if time.monotonic() > end:
                raise TimeoutError("Document AI took too long")
            time.sleep(0.8)
            status = c.doc_ai.get_status(job.job_id).status
        if status in ("failed", "rejected"):
            raise RuntimeError(f"Document AI job {status}")
        r = c.doc_ai.get_results(job.job_id)
        return r.model_dump() if hasattr(r, "model_dump") else r
    found = _find(_call("read", EXTRACT, run, lambda r: (1, PAGE_RATE)), "result")
    return found.get("result") or {}, found.get("annotations") or {}


def _find(obj: Any, key: str) -> dict:
    """The first object that holds `key`, however deep the results nest it."""
    todo = [obj]
    while todo:
        o = todo.pop(0)
        if isinstance(o, dict):
            if isinstance(o.get(key), dict):
                return o
            todo += o.values()
        elif isinstance(o, list):
            todo += o
    return {}


DUB_LANGS = ("hi-IN", "bn-IN", "mr-IN", "te-IN", "ta-IN", "gu-IN", "kn-IN", "od-IN", "ml-IN", "pa-IN", "as-IN", "en-IN")   # what Sarvam Dubbing speaks
DUB = "sarvam-dubbing"


def _dub_code(lang: str) -> str:
    return "or-IN" if lang == "od-IN" else lang   # Dubbing has its own code for Odia


def dub(film: Any, name: str, kind: str, lang: str, seconds: float, s: Settings) -> str:
    """Sarvam Dubbing, the API behind Content Studio: the same video, speaking `lang`. Returns the job, which takes some minutes.

    Priced at nothing, because store.dub() keeps it inside the account's free minutes."""
    from pydantic import ValidationError

    c = client(s).dubbing

    def run() -> str:
        film.seek(0)
        job = c.create(source_language_code="auto", target_language_codes=[_dub_code(lang)], export_options=["video"], register="formal",
                       editor_flow=False, job_name="arzi-video", request_options=_limits(30, 0)).data
        c.upload(job.upload_url, film, content_type=kind, timeout=120)
        try:
            c.start(job.job_id, request_options=_limits(30, 0))
        except ValidationError:   # it has started: sarvamai 0.1.52 expects a job_id that the answer does not have
            pass
        return job.job_id
    return _call("dub", DUB, run, lambda _: (seconds, 0.0))


def dubbed(job: str, s: Settings) -> tuple[str, int, str]:
    """How a dubbing job is doing: working, ready or failed, how far it is, and where the finished video is."""
    c = client(s).dubbing
    now = c.get_live_status(job, request_options=_limits(15)).data
    if now.status in ("failed", "partial_failure", "deleted") or now.error_message:
        return "failed", now.progress, ""
    if now.progress >= 100 or now.status == "completed":   # the file can come a little after the job says that it is done
        made = [x for x in c.get_export_status(job, limit=10, request_options=_limits(15)).data.exports if x.export_type == "video"]
        if done := next((x.download_url for x in made if x.status == "completed" and x.download_url), ""):
            return "ready", 100, done
        if made and all(x.status == "failed" for x in made):
            return "failed", 100, ""
    return "working", min(now.progress, 99), ""


def parse_json(content: str) -> dict:
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1])
