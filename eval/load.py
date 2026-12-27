"""How Arzi holds up when many people ask at once. It costs nothing: a pretend Sarvam answers about as fast as the real one,
and says "too many requests" at the same limits as Sarvam's pay-as-you-go plan (docs.sarvam.ai, read on 27 Dec 2026).

    python -m eval.load              20 people at the same moment, then 50 (about two and a half minutes)
    python -m eval.load 10 30        other numbers
    python -m eval.load --search 20  one new person, while that many searches of government websites are running
"""
from __future__ import annotations

import asyncio
import json
import re
import socket
import sys
import tempfile
import threading
import time
from collections import deque
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as N

import httpx
import uvicorn

from app import finder, main, sarvam_client as sc

A_MINUTE = {"think": 60, "translate": 60, "check": 120}
SECONDS = {"think": 1.0, "write": 2.5, "translate": .8, "check": .25, "search": 30}
DRAFT = {"subject": "Addition of a name to the ration card", "request": ["My son was born in March.", "Please add my son to the ration card."],
         "name": "", "name_said": "", "address": "", "state": "Tamil Nadu", "office": ""}
ANSWER = {"reply": "First fill Form 8.", "steps": [{"do": "Fill Form 8", "why": "It adds a name", "minutes": 20}, {"do": "Go to the office", "why": "", "minutes": 30}]}


class TooMany(Exception):
    status_code = 429


class Pretend:
    """The few parts of Sarvam's SDK that writing a letter needs."""

    def __init__(self):
        self.lock, self.recent, self.refused = threading.Lock(), {k: deque() for k in A_MINUTE}, 0
        self.chat, self.text, self.decisions = N(completions=self._think), N(translate=self._translate), N(create=self._check)

    def _count(self, what: str, seconds: float) -> None:
        with self.lock:
            q, now = self.recent[what], time.monotonic()
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= A_MINUTE[what]:
                self.refused += 1
                raise TooMany()
            q.append(now)
        time.sleep(seconds)

    def _think(self, messages, **_):
        first, last = messages[0]["content"], messages[-1]["content"]
        route = first.startswith("You sort")
        self._count("think", SECONDS["think" if route else "write"])
        d = {"kind": "application" if "SEARCH" in last else "ration_card"} if route else ANSWER if first.startswith("You help") else DRAFT
        return N(choices=[N(message=N(content=json.dumps(d), tool_calls=None))], usage=None)

    def _translate(self, input, target_language_code, **_):
        self._count("translate", SECONDS["translate"])
        return N(translated_text="\n".join(f"{target_language_code[:2]}:{l}" for l in input.split("\n")))

    def _check(self, questions, **_):
        self._count("check", SECONDS["check"])
        return N(answers={k: N(noul=.02) for k in questions}, usage=N(input_tokens=1, output_tokens=1))


def serve() -> tuple[str, Pretend]:
    fake = Pretend()
    sc._connect, sc.warm = lambda key: fake, lambda *a, **k: []
    finder._turn = lambda *a: time.sleep(SECONDS["search"])
    main.S = replace(main.S, api_key="pretend", agent_id="pretend", db_path=Path(tempfile.mkdtemp()) / "load.db", per_minute=10**6, daily_rupees=1e9, finds_per_day=10**6, visitor_header="")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(main.app, port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(.05)
    return f"http://127.0.0.1:{port}", fake


async def person(c: httpx.AsyncClient, words: str) -> dict:
    """One person's request: when each part came, and whether the letter is a real one, written from their words."""
    t, got = time.perf_counter(), {}
    async with c.stream("POST", "/api/ask", data={"text": words, "lang": "ta-IN", "state": "MH"}, headers={"Cookie": ""}) as r:
        async for l in r.aiter_lines():
            if l.strip():
                e = json.loads(l)
                got.setdefault(e["type"], time.perf_counter() - t)
                if e["type"] == "letter":
                    got["good"] = e["letter"]["by"] == "llm" and all(re.search(r"[a-z]{2}:", x["text"]) for k in e["letter"]["copies"] for x in k["lines"] if x["id"][:1] == "r")
    return got


async def page(c: httpx.AsyncClient, waits: list[float]) -> None:
    """Somebody else opens a page meanwhile."""
    while True:
        t = time.perf_counter()
        await c.get("/static/core.js")
        waits.append(time.perf_counter() - t)
        await asyncio.sleep(.2)


def at(xs: list[float], share: float) -> str:
    xs = sorted(xs)
    return f"{xs[min(len(xs) - 1, int(share * len(xs)))]:.1f} s" if xs else "never"


async def crowd(url: str, fake: Pretend, n: int) -> None:
    async with httpx.AsyncClient(base_url=url, timeout=240, limits=httpx.Limits(max_connections=n + 5)) as c:
        waits, fake.refused = [], 0
        for q in fake.recent.values():
            q.clear()
        sc.reset()
        other = asyncio.create_task(page(c, waits))
        got = await asyncio.gather(*[person(c, "add my son to the ration card") for _ in range(n)])
        other.cancel()
        letters = [g["letter"] for g in got if "letter" in g]
        print(f"{n} people at once: {sum(bool(g.get('good')) for g in got)} good letters; half had theirs after {at(letters, .5)}, 19 of 20 after {at(letters, .95)}; "
              f"slowest page {max(waits):.1f} s; Sarvam said too many {fake.refused} times", flush=True)


async def beside_searches(url: str, n: int) -> None:
    async with httpx.AsyncClient(base_url=url, timeout=240, limits=httpx.Limits(max_connections=n + 5)) as c:
        others = [asyncio.create_task(person(c, "SEARCH for this")) for _ in range(n)]
        await asyncio.sleep(12)
        print(f"{n} searches running: a new person's letter came after {(await person(c, 'add my son to the ration card'))['letter']:.1f} s", flush=True)
        for o in others:
            o.cancel()


if __name__ == "__main__":
    address, sarvam = serve()
    if sys.argv[1:2] == ["--search"]:
        A_MINUTE.update(dict.fromkeys(A_MINUTE, 10**6))   # only the waiting for searches is measured here
        asyncio.run(beside_searches(address, int(sys.argv[2])))
    else:
        for people in map(int, sys.argv[1:] or ("20", "50")):
            asyncio.run(crowd(address, sarvam, people))
