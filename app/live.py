"""Words that appear while the person is still speaking.

The page sends sound (16 kHz, 16 bit, one channel) to Arzi, and Arzi passes it to Saaras V4 realtime, so the key stays
on the server and ID numbers are removed on the way back. When this is not available the page is told so, and uploads
the whole recording instead.
"""
from __future__ import annotations

import asyncio
import base64
import json
import time
from typing import Callable

import websockets
from fastapi import WebSocket, WebSocketDisconnect

from app.config import Settings
from app.guardrails import clean_output
from app.sarvam_client import HEAR_RATE

URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
SECOND = 32000
MAX_BYTES = 120 * SECOND


async def connect(url: str, key: str):
    return await websockets.connect(url, additional_headers={"API-SUBSCRIPTION-KEY": key}, open_timeout=4, close_timeout=2)


async def serve(ws: WebSocket, lang: str, s: Settings, meter: Callable[..., None]) -> None:
    code = {"od-IN": "or-IN"}.get(lang, lang)
    try:
        up = await connect(f"{URL}?language_code={code}&model={s.stt_model}&stream_type=fast&mode=transcribe", s.api_key)
    except Exception:
        await ws.send_json({"type": "off"})
        return
    t, heard, ended, said = time.perf_counter(), 0, False, {}
    text = lambda: clean_output(" ".join(said[k] for k in sorted(said) if said[k]).strip())

    async def sound() -> None:
        nonlocal heard, ended
        try:
            while not ended:
                m = await ws.receive()
                if m["type"] == "websocket.disconnect":
                    raise WebSocketDisconnect
                data = m.get("bytes")
                if data and heard + len(data) <= MAX_BYTES:
                    heard += len(data)
                    await up.send(json.dumps({"event": "audio_input", "audio": base64.b64encode(data).decode()}))
                elif data or m.get("text") == "end":   # finished, or two minutes are up
                    ended = True
                    await up.send(json.dumps({"event": "end"}))
        except Exception:
            await up.close()

    pump = asyncio.create_task(sound())
    try:
        await ws.send_json({"type": "ready"})
        async for raw in up:
            m = json.loads(raw)
            if m.get("event") in ("transcript.partial", "transcript.final"):
                said[m.get("utterance_idx", 0)] = m.get("text") or ""
                if not ended or m["event"] == "transcript.partial":
                    await ws.send_json({"type": "partial", "text": text()})
            elif m.get("event") == "session.end":
                break
        await ws.send_json({"type": "final", "text": text()})
    except (WebSocketDisconnect, websockets.WebSocketException, RuntimeError):
        pass   # the page left, or uploads the recording because no final words came
    finally:
        pump.cancel()
        await up.close()
        minutes = heard / SECOND / 60
        meter("hear", f"{s.stt_model} realtime", minutes, minutes * HEAR_RATE, int((time.perf_counter() - t) * 1000), True)
