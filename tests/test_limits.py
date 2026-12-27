"""Fair and safe limits: the day is India's, each person has their own share, and a huge file is refused before it is read."""
import asyncio
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app import clock, finder, limits, main
from app.config import Settings

S = Settings(per_minute=3, daily_rupees=100, visitor_header="")
MB = 1024 * 1024


def visit(person: str = "", address: str = "1.1.1.1") -> Request:
    return Request({"type": "http", "headers": [(b"cookie", f"arzi={person * 43}".encode())] if person else [], "client": (address, 1)})


def allowed(n: int, *who) -> int:
    ok = 0
    for _ in range(n):
        try:
            limits.spend(visit(*who), S, 0)
            ok += 1
        except HTTPException as e:
            assert (e.status_code, e.detail) == (429, "slow")
    return ok


def at_utc(monkeypatch, *when):
    t = datetime(*when, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "now", lambda: t.astimezone(clock.IST))


def test_the_days_money_starts_again_at_midnight_in_india(fresh, monkeypatch):
    at_utc(monkeypatch, 2026, 12, 27, 18, 20)   # 11:50 at night in India
    fresh.meter("think", "m", 1, 40.0, 1, True)
    assert fresh.spent_today() == 40
    at_utc(monkeypatch, 2026, 12, 27, 18, 40)   # ten past twelve; in London it is still the same day
    assert fresh.spent_today() == 0


def test_the_days_searches_start_again_at_midnight_in_india_and_outlast_a_restart(fresh, monkeypatch):
    s = Settings(finds_per_day=1)
    at_utc(monkeypatch, 2026, 12, 27, 18, 20)
    assert finder._may_look(s) and not finder._may_look(s)
    at_utc(monkeypatch, 2026, 12, 27, 18, 40)
    assert finder._may_look(s) and not finder._may_look(s)


def test_people_on_one_network_do_not_use_up_each_others_share():
    assert allowed(5, "a") == 3
    assert allowed(5, "b") == 3


def test_one_network_still_has_a_limit():
    most = S.per_minute * limits.NETWORK
    assert sum(allowed(3, chr(97 + i)) for i in range(26)) == most
    assert allowed(1, "z", "2.2.2.2") == 1


def test_leaving_the_cookie_out_does_not_give_a_new_share():
    assert allowed(9) == 3


def send(headers, chunks, path="/api/ask"):
    """Talks to the app directly, and counts how much of the body it asked for."""
    read, out = [], []

    async def receive():
        if len(read) < len(chunks):
            read.append(1)
            return {"type": "http.request", "body": chunks[len(read) - 1], "more_body": len(read) < len(chunks)}
        await asyncio.sleep(3600)

    async def reply(m):
        out.append(m)
    scope = {"type": "http", "method": "POST", "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "", "scheme": "http", "http_version": "1.1",
             "headers": [(b"host", b"x"), (b"content-type", b"multipart/form-data; boundary=b"), *headers], "client": ("1.1.1.1", 1), "server": ("x", 80)}
    asyncio.run(asyncio.wait_for(main.app(scope, receive, reply), 20))
    return out[0]["status"], b"".join(m.get("body", b"") for m in out[1:]), len(read)


@pytest.mark.parametrize("path, size", [("/api/ask", 12 * MB), ("/api/notice", 300 * MB), ("/api/video", 90 * MB)])
def test_a_huge_file_is_refused_before_it_is_read(path, size):
    status, body, read = send([(b"content-length", str(size).encode())], [b"x"], path)
    assert (status, read) == (413, 0) and b"big" in body


def test_a_huge_file_that_hides_its_size_is_stopped_on_the_way():
    head = b'--b\r\nContent-Disposition: form-data; name="audio"; filename="a.wav"\r\n\r\n'
    status, body, read = send([], [head, *[b"x" * MB] * 40])
    assert status == 413 and b"big" in body and read < 15


def test_a_video_may_be_bigger_than_a_photo(online):
    head = b'--b\r\nContent-Disposition: form-data; name="film"; filename="a.mp4"\r\n\r\n'
    end = b'\r\n--b\r\nContent-Disposition: form-data; name="lang"\r\n\r\nhi-IN\r\n--b--\r\n'
    status, body, _ = send([], [head, *[b"x" * MB] * 20, end], "/api/video")
    assert (status, body) == (422, b'{"detail":"video_bad"}')
