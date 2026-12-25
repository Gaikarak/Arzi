"""Words appearing while the person speaks: the page talks to Arzi, and only Arzi talks to Sarvam."""
import asyncio
import json

import pytest
from starlette.websockets import WebSocketDisconnect

from app import live, main


class Upstream:
    """A pretend Saaras: answers each piece of sound with a partial and the end with the final words."""
    def __init__(self):
        self.sent, self.q, self.closed = [], asyncio.Queue(), False
        self.q.put_nowait({"event": "session.begin"})

    async def send(self, text):
        m = json.loads(text)
        self.sent.append(m)
        if m["event"] == "audio_input":
            await self.q.put({"event": "transcript.partial", "utterance_idx": 0, "text": "मुझे"})
        else:
            await self.q.put({"event": "transcript.final", "utterance_idx": 0, "text": "मुझे राशन कार्ड 1234 5678 9012"})
            await self.q.put({"event": "session.end"})

    def __aiter__(self):
        return self

    async def __anext__(self):
        return json.dumps(await self.q.get())

    async def close(self):
        self.closed = True


@pytest.fixture
def saaras(online, monkeypatch):
    made = []

    async def connect(url, key):
        assert key == "k" and "language_code=hi-IN" in url and "k" not in url.split("?")[0].split("/")
        made.append(Upstream())
        return made[-1]
    monkeypatch.setattr(live, "connect", connect)
    return made


def test_words_arrive_while_speaking_and_id_numbers_do_not(web, saaras, fresh):
    with web.websocket_connect("/api/live?lang=hi-IN") as ws:
        assert ws.receive_json() == {"type": "ready"}
        ws.send_bytes(b"\0\1" * 1600)
        assert ws.receive_json() == {"type": "partial", "text": "मुझे"}
        ws.send_text("end")
        final = ws.receive_json()
    assert final["type"] == "final" and "[removed]" in final["text"] and "5678" not in final["text"]
    assert saaras[0].sent[0]["event"] == "audio_input" and saaras[0].closed and fresh.spent_today() > 0


def test_other_websites_cannot_open_it(web, saaras):
    with pytest.raises(WebSocketDisconnect):
        with web.websocket_connect("/api/live?lang=hi-IN", headers={"Origin": "https://evil.example"}):
            pass
    assert not saaras


def test_without_a_key_the_page_is_told_to_upload_instead(web):
    with web.websocket_connect("/api/live?lang=hi-IN") as ws:
        assert ws.receive_json() == {"type": "off"}


def test_a_dead_upstream_is_reported_not_hidden(web, online, monkeypatch):
    async def connect(url, key):
        raise OSError("down")
    monkeypatch.setattr(live, "connect", connect)
    with web.websocket_connect("/api/live?lang=hi-IN") as ws:
        assert ws.receive_json() == {"type": "off"}


def test_audio_is_capped(web, saaras, monkeypatch):
    monkeypatch.setattr(live, "MAX_BYTES", 5000)
    with web.websocket_connect("/api/live?lang=hi-IN") as ws:
        ws.receive_json()
        for _ in range(4):
            ws.send_bytes(b"\0" * 3000)
        kinds = []
        while "final" not in kinds:
            kinds.append(ws.receive_json()["type"])
    assert sum(m["event"] == "audio_input" for m in saaras[0].sent) <= 2 and main.S.api_key == "k"
