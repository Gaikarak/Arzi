"""What keeps a public Arzi affordable: a limit per visitor each minute and a limit on Sarvam spending each day."""
from __future__ import annotations

import threading
import time
from collections import deque
from urllib.parse import urlsplit

from fastapi import HTTPException
from starlette.requests import HTTPConnection

from app.config import Settings

WINDOW = 60
_seen: dict[str, deque[float]] = {}
_lock = threading.Lock()


def reset() -> None:
    _seen.clear()


def address(conn: HTTPConnection, s: Settings) -> str:
    """The visitor's address. A forwarded one is believed only in the header that this host's proxy sets, and only the part it added."""
    if s.visitor_header:
        added = (conn.headers.get(s.visitor_header) or "").split(",")[-1].strip()
        if added:
            return added
    return conn.client.host if conn.client else "?"


def own_page(conn: HTTPConnection) -> bool:
    """Did Arzi's own page send this? Another website must not be able to use a visitor's session."""
    site, origin = conn.headers.get("sec-fetch-site"), conn.headers.get("origin")
    if site and site not in ("same-origin", "none"):
        return False
    return not origin or urlsplit(origin).netloc == conn.headers.get("host")


def spend(conn: HTTPConnection, s: Settings, spent: float) -> None:
    """Called before anything that costs money."""
    now, who = time.monotonic(), address(conn, s)
    with _lock:
        if len(_seen) > 5000:
            for k in [k for k, q in _seen.items() if not q or now - q[-1] > WINDOW]:
                del _seen[k]
        q = _seen.setdefault(who, deque())
        while q and now - q[0] > WINDOW:
            q.popleft()
        if len(q) >= s.per_minute:
            raise HTTPException(429, "slow")
        q.append(now)
    if spent >= s.daily_rupees:
        raise HTTPException(429, "budget")
