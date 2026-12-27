"""What keeps a public Arzi affordable and fair: a limit per person each minute, a wider one per network, and limits on what
may be spent, searched and called each day. A day is India's, from midnight to midnight."""
from __future__ import annotations

import hashlib
import re
import threading
import time
from collections import deque
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fastapi import HTTPException
from starlette.requests import HTTPConnection

from app import clock
from app.config import Settings

if TYPE_CHECKING:
    from app.store import Store

WINDOW = 60
NETWORK = 6   # people in one office, village or hall share an address, so it may ask for this many people's share
SECRET = re.compile(r"[\w-]{43}")   # the cookie by which a browser is known
store: Store | None = None   # main.py puts the database here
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
    now, where, me = time.monotonic(), address(conn, s), conn.cookies.get("arzi", "")
    # A browser without its cookie shares one place with the others on its network: leaving it out must not give a new share.
    known = bool(SECRET.fullmatch(me))
    me = me if known else getattr(conn.state, "secret", "")   # the one that it is given with this answer
    shares = [(f"at {where}", s.per_minute * NETWORK), *([(hashlib.sha256(me.encode()).hexdigest(), s.per_minute)] if me else []), *([] if known else [(f"new {where}", s.per_minute)])]
    with _lock:
        if len(_seen) > 5000:
            for k in [k for k, q in _seen.items() if not q or now - q[-1] > WINDOW]:
                del _seen[k]
        queues = [(_seen.setdefault(k, deque()), most) for k, most in shares]
        for q, most in queues:
            while q and now - q[0] > WINDOW:
                q.popleft()
            if len(q) >= most:
                raise HTTPException(429, "slow")
        for q, _ in queues:
            q.append(now)
    if spent >= s.daily_rupees:
        raise HTTPException(429, "budget")


def take(what: str, most: int) -> str | None:
    """One of today's places, counted in the database so that a restart does not give them out again. Returns the day, or None."""
    day = clock.today().isoformat()
    return day if store is None or store.take_place(day, what, most) else None


def give_back(what: str, day: str) -> None:
    if store:
        store.give_place_back(day, what)
