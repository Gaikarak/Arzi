"""Hear a video in your language: a short video from an office comes back speaking the person's own language.

Sarvam's Content Studio dubs it and keeps the speaker's voice (content_studio.py). It is paid by the minute, so the length is read here
from the file itself, before anything is sent, and not taken from the page. Arzi passes the video on without keeping it.

POST /api/video             a video and a language -> its id
GET  /api/video[/{id}]      how far it is; without an id, this browser's last video of the past day
GET  /api/video/{id}/file   the finished video
"""
from __future__ import annotations

import logging
import struct
from typing import Any, BinaryIO, Iterator

import httpx

from app import clock, content_studio
from app.config import Settings
from app.store import Store

log = logging.getLogger("arzi")
MOST_SECONDS, MOST_BYTES, HEAD = 60, 80 * 1024 * 1024, 16 * 1024 * 1024
SLACK = 1.0   # a phone that cuts at one minute can leave a few frames more
transport: httpx.BaseTransport | None = None   # tests put a fake download here


class Refused(ValueError):
    """The code of a sentence that tells the person what to do."""


def _boxes(data: bytes, at: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    """The parts of an MP4: their name, and where their contents start and stop."""
    end = len(data) if end is None else end
    while at + 8 <= end:
        size, kind = struct.unpack_from(">I4s", data, at)
        head = 8
        if size == 1 and at + 16 <= end:
            size, head = struct.unpack_from(">Q", data, at + 8)[0], 16
        size = size or end - at
        if size < head or at + size > end:
            return
        yield kind, at + head, at + size
        at += size


def _length(data: bytes, a: int, b: int) -> float:
    """Seconds, from a movie's or a track's header."""
    new = b - a >= 32 and data[a] == 1
    if b - a < (32 if new else 20):
        return 0.0
    scale, long = struct.unpack_from(">IQ", data, a + 20) if new else struct.unpack_from(">II", data, a + 12)
    return long / scale if scale else 0.0


def _header(f: BinaryIO) -> bytes:
    """The part of the file that describes it, wherever it stands. The pictures themselves are skipped."""
    f.seek(0, 2)
    end, at = f.tell(), 0
    while at + 8 <= end:
        f.seek(at)
        head = f.read(16)
        size, kind = struct.unpack_from(">I4s", head)
        skip = 8
        if size == 1 and len(head) == 16:
            size, skip = struct.unpack_from(">Q", head, 8)[0], 16
        size = size or end - at
        if (at == 0 and kind != b"ftyp") or size < skip:
            break
        if kind == b"moov":
            if size > HEAD:
                break
            f.seek(at + skip)
            return f.read(size - skip)
        at += size
    return b""


def measure(f: BinaryIO) -> tuple[float, bool]:
    """How many seconds a video lasts, by its longest track, and whether it has both pictures and sound."""
    data, longest, tracks = _header(f), 0.0, set()
    for kind, a, b in _boxes(data):
        if kind == b"mvhd":
            longest = max(longest, _length(data, a, b))
        elif kind == b"trak":
            for kind2, a2, b2 in _boxes(data, a, b):
                if kind2 != b"mdia":
                    continue
                for kind3, a3, b3 in _boxes(data, a2, b2):
                    if kind3 == b"mdhd":
                        longest = max(longest, _length(data, a3, b3))
                    elif kind3 == b"hdlr":
                        tracks.add(data[a3 + 8:a3 + 12])
    f.seek(0)
    return longest, {b"vide", b"soun"} <= tracks


def begin(f: BinaryIO, lang: str, secret: str, s: Settings, store: Store) -> dict:
    f.seek(0, 2)
    if f.tell() > MOST_BYTES:
        raise Refused("video_long")
    seconds, whole = measure(f)
    if not seconds or not whole:
        raise Refused("video_bad")
    if seconds > MOST_SECONDS + SLACK:
        raise Refused("video_long")
    token = store.dub(secret, lang, seconds, clock.today().isoformat(), s.dubs_per_day, s.dub_minutes)
    if not token:
        raise Refused("video_limit")
    job = None
    try:
        job = content_studio.send(f, "video/mp4", [lang], seconds, s)
    finally:
        store.dub_job(token, job)
    return {"id": token, "state": "working", "progress": 0, "lang": lang}


def look(mine: dict, s: Settings) -> tuple[dict, str]:
    """What the page is told about a video, and the address of the finished one, which stays on the server."""
    state, progress, url = content_studio.look(mine["job"], s)
    return {"id": mine["id"], "state": state, "progress": progress, "lang": mine["lang"]}, url


def fetch(url: str) -> tuple[Iterator[bytes], dict[str, str]]:
    """The finished video, passed on piece by piece."""
    client = httpx.Client(transport=transport, timeout=60, follow_redirects=True)
    try:
        r: Any = client.send(client.build_request("GET", url), stream=True)
        r.raise_for_status()
    except httpx.HTTPError:
        client.close()
        raise

    def run() -> Iterator[bytes]:
        try:
            yield from r.iter_bytes(64 * 1024)
        finally:
            r.close()
            client.close()
    return run(), {k: r.headers[k] for k in ("content-length",) if k in r.headers and "content-encoding" not in r.headers}
