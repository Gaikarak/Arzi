"""Every call to Sarvam lives here: Saaras (speech to text), Bulbul (text to speech),
Sarvam 105B (chat with tool calls) and Sarvam Vision (Document AI parse for photos).

Without SARVAM_API_KEY these raise OfflineError and the agent falls back to offline mode.
"""
from __future__ import annotations

import base64
import io
import json
import time
from typing import Any

from app.config import Settings


FALLBACK_TTS_MODEL = "bulbul:v4-flash"


class OfflineError(RuntimeError):
    pass


def _client(s: Settings):
    if s.offline:
        raise OfflineError("SARVAM_API_KEY is not set")
    from sarvamai import SarvamAI

    return SarvamAI(api_subscription_key=s.api_key)


def transcribe(audio: bytes, filename: str, s: Settings, language: str | None = None) -> tuple[str, str | None]:
    """Saaras v4. Returns (transcript, detected language code). mode=codemix keeps English words in Latin."""
    c = _client(s)
    f = io.BytesIO(audio)
    f.name = filename or "speech.webm"
    kwargs: dict[str, Any] = {"file": f, "model": s.stt_model, "mode": "codemix"}
    kwargs["language_code"] = language or "unknown"
    r = c.speech_to_text.transcribe(**kwargs)
    return r.transcript.strip(), r.language_code


def speak(text: str, lang: str, s: Settings) -> bytes:
    """Bulbul v4 Flash. Returns WAV bytes. Long replies are cut to keep cost down."""
    c = _client(s)
    kwargs: dict[str, Any] = {"text": text[:1500], "language_code": lang, "model": s.tts_model}
    if s.tts_speaker:
        kwargs["speaker"] = s.tts_speaker
    try:
        r = c.text_to_speech.convert(**kwargs)
    except Exception:
        # A preview TTS model set in SARVAM_TTS_MODEL may be unavailable: fall back to the public one.
        if kwargs["model"] == FALLBACK_TTS_MODEL:
            raise
        kwargs["model"] = FALLBACK_TTS_MODEL
        kwargs.pop("speaker", None)
        r = c.text_to_speech.convert(**kwargs)
    return b"".join(base64.b64decode(a) for a in r.audios)


def chat(messages: list[dict], s: Settings, tools: list[dict] | None = None,
         tool_choice: Any = None, json_mode: bool = False, max_tokens: int = 2000,
         reasoning_effort: str | None = "low") -> Any:
    """Sarvam 105B. Returns the first choice's message object."""
    c = _client(s)
    kwargs: dict[str, Any] = {"messages": messages, "model": s.chat_model, "temperature": 0.2, "max_tokens": max_tokens}
    if tools:
        kwargs["tools"] = tools
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if reasoning_effort:  # Sarvam 105B thinks before answering; keep it short for speed and cost
        kwargs["reasoning_effort"] = reasoning_effort
    r = c.chat.completions(**kwargs)
    return r.choices[0].message


def read_photo(image: bytes, filename: str, lang: str, s: Settings, timeout: float = 60) -> str:
    """Sarvam Vision through Document AI Parse. The job is async, so poll until it finishes."""
    c = _client(s)
    f = io.BytesIO(image)
    f.name = filename or "photo.jpg"
    job = c.doc_ai.parse(file=[f], language=lang, output_format="md", content_type="mixed", auto_orient=True)
    deadline = time.time() + timeout
    status = job.status
    while status not in ("completed", "partially_completed", "failed", "rejected"):
        if time.time() > deadline:
            raise TimeoutError("Document AI took too long")
        time.sleep(1.5)
        status = c.doc_ai.get_status(job.job_id).status
    if status in ("failed", "rejected"):
        raise RuntimeError(f"Document AI job {status}")
    res = c.doc_ai.get_results(job.job_id)
    return _collect_text(res.model_dump() if hasattr(res, "model_dump") else res)


def _collect_text(obj: Any) -> str:
    """Pull every 'text' or 'markdown' string out of the results, in order."""
    out: list[str] = []

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("text", "markdown", "content") and isinstance(v, str):
                    out.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(obj)
    return "\n".join(t for t in out if t.strip())


def parse_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`").split("\n", 1)[-1]
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1])
