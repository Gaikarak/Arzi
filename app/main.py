"""HTTP API and the mic page.

POST /api/talk   audio file  -> transcript, reply, steps, documents, sources, reply audio
POST /api/text   typed text  -> same, without transcription
POST /api/photo  image file  -> same, from a notice or letter read by Sarvam Vision
"""
from __future__ import annotations

import base64
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app import agent, samvaad_proxy, sarvam_client as sc
from app.config import ROOT, Settings
from app.lang import normalise

app = FastAPI(title="Arzi")
app.include_router(samvaad_proxy.router)


class Scripts(StaticFiles):
    """Windows can register .js as text/plain, and browsers refuse to run a module served that way."""

    def file_response(self, full_path, *args, **kwargs):
        r = super().file_response(full_path, *args, **kwargs)
        if str(full_path).endswith(".js"):
            r.headers["content-type"] = "text/javascript; charset=utf-8"
        return r


app.mount("/static", Scripts(directory=ROOT / "app" / "static"), name="static")
S = Settings()
MAX_UPLOAD = 10 * 1024 * 1024


def _with_audio(turn: agent.Turn) -> dict:
    d = turn.to_dict()
    d["form_url"] = f"/files/{Path(turn.form_path).parent.name}/{Path(turn.form_path).name}" if turn.form_path else None
    d["ics_url"] = f"/files/{Path(turn.ics_path).parent.name}/{Path(turn.ics_path).name}" if turn.ics_path else None
    d.pop("form_path", None)
    d.pop("ics_path", None)
    d["audio_b64"] = None
    if not S.offline and turn.reply:
        t = time.perf_counter()
        try:
            d["audio_b64"] = base64.b64encode(sc.speak(turn.reply, turn.lang, S)).decode()
        except Exception as e:  # text still works if speech fails
            d["notes"].append(f"speech failed: {type(e).__name__}")
        d["timings_ms"]["tts"] = int((time.perf_counter() - t) * 1000)
    return d


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/line", response_class=HTMLResponse)
def line() -> str:
    return (ROOT / "app" / "static" / "line.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "mode": "offline" if S.offline else "online"}


@app.post("/api/text")
def text(message: str = Form(...), session: str = Form("default"), lang: str = Form("auto")) -> dict:
    hint = None if lang == "auto" else normalise(lang, S.default_lang)
    return _with_audio(agent.handle_text(message[:2000], S, session=session, lang_hint=hint))


@app.post("/api/talk")
async def talk(audio: UploadFile = File(...), session: str = Form("default"), lang: str = Form("auto")) -> dict:
    data = await audio.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Audio too large")
    if S.offline:
        raise HTTPException(503, "Add SARVAM_API_KEY to .env to use voice. Typed text works offline.")
    t = time.perf_counter()
    hint = None if lang == "auto" else normalise(lang, S.default_lang)
    transcript, detected = sc.transcribe(data, audio.filename or "speech.webm", S, language=hint)
    stt_ms = int((time.perf_counter() - t) * 1000)
    turn = agent.handle_text(transcript, S, session=session, lang_hint=hint or normalise(detected, S.default_lang))
    turn.timings_ms["stt"] = stt_ms
    d = _with_audio(turn)
    d["transcript"] = turn.user_text  # after the guardrail, so a spoken ID number never reaches the page
    return d


@app.post("/api/photo")
async def photo(image: UploadFile = File(...), session: str = Form("default"), lang: str = Form("mr-IN")) -> dict:
    data = await image.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Image too large")
    if S.offline:
        raise HTTPException(503, "Add SARVAM_API_KEY to .env to read photos.")
    turn = agent.handle_photo(data, image.filename or "photo.jpg", S, session=session, lang=lang)
    return _with_audio(turn)


@app.get("/files/{session}/{name}")
def files(session: str, name: str):
    base = S.out_dir.resolve()
    path = (base / session / name).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)
