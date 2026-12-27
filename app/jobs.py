"""Work that goes on when the phone is gone.

A request is done on a thread of its own, which saves each part as it is ready. The page only listens. When its connection
breaks, for example because the phone was locked, the letter is still written and saved, and the page can come back: with
the same key it joins the same work and hears everything from the start, so nothing is said, written or paid for twice.

Kept in memory for ten minutes, and only for the browser that asked. After a restart the page asks for what is missing.
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import AsyncIterator, Callable, Iterator

from app import sarvam_client as sc

log = logging.getLogger("arzi")
KEEP, MOST, BEAT = 600, 300, 15   # seconds a finished answer is kept, how many are, and seconds between signs of life
PATIENCE = 120   # seconds a letter may wait for its turn when Sarvam's requests for the minute are used up
_pool = ThreadPoolExecutor(128, "ask")   # nothing else runs here, so an answer never waits for a thread that waits for it
_jobs: dict[tuple[str, str], Job] = {}
_lock = threading.Lock()


class Job:
    def __init__(self, secret: str, case: str = ""):
        self.secret, self.case, self.lines, self.done, self.gone, self.ended = secret, case, [], False, False, 0.0
        self._lock, self._waiting = threading.Lock(), []

    def _tell(self, line: str | None) -> None:
        with self._lock:
            if line is None:
                self.done, self.ended = True, time.monotonic()
            else:
                self.lines.append(line)
            waiting, self._waiting = self._waiting, []
        for loop, more in waiting:
            try:
                loop.call_soon_threadsafe(more.set)
            except RuntimeError:   # that server is closing
                pass

    async def listen(self) -> AsyncIterator[str]:
        """Every line from the first, then each new one. No thread waits here, however many people do."""
        n = 0
        while True:
            more = asyncio.Event()
            with self._lock:
                new, done = self.lines[n:], self.done
                if not new and not done:
                    self._waiting.append((asyncio.get_running_loop(), more))
            for line in new:
                yield line
            n += len(new)
            if done:
                return
            if not new:
                try:
                    await asyncio.wait_for(more.wait(), BEAT)
                except TimeoutError:
                    yield "\n"   # an empty line keeps the connection open, and shows the page that Arzi is still there


def find(secret: str, key: str) -> Job | None:
    with _lock:
        return _jobs.get((secret, key)) if key else None


def start(secret: str, key: str, lines: Callable[[Job], Iterator[str]], after: Callable[[], object], case: str = "") -> Job:
    """`lines` does the work. `after` runs at the end if the person deleted everything meanwhile."""
    job, now = Job(secret, case), time.monotonic()
    with _lock:
        for k in [k for k, j in _jobs.items() if j.done and now - j.ended > KEEP] + [k for k, j in _jobs.items() if j.done][:max(0, len(_jobs) - MOST)]:
            _jobs.pop(k, None)
        name = (secret, key or f"#{id(job)}")
        _jobs[name] = job

    def run() -> None:
        failed = False
        try:
            with sc.patient(PATIENCE):
                for line in lines(job):
                    if job.gone:
                        break
                    job._tell(line)
        except Exception:
            failed = True
            log.exception("a request failed")
            job._tell('{"type": "error"}\n')
        finally:
            with _lock:
                gone = job.gone
                if failed or gone or not key:   # what broke is done anew when it is asked for again
                    for k in [k for k, j in _jobs.items() if j is job]:
                        del _jobs[k]
            if gone:
                after()
            job._tell(None)
    _pool.submit(run)
    return job


def writing(case_id: str) -> bool:
    with _lock:
        return any(j.case == case_id and not j.done for j in _jobs.values())


def forget(secret: str) -> None:
    """The answers this browser may still fetch are dropped, and work under way stops before it saves more."""
    with _lock:
        for k in [k for k in _jobs if k[0] == secret]:
            job = _jobs.pop(k)
            job.gone = True
            if not job.done:
                _jobs[(secret, f"#{id(job)}")] = job


def running() -> int:
    with _lock:
        return sum(not j.done for j in _jobs.values())


def kept() -> int:
    with _lock:
        return sum(not j.gone for j in _jobs.values())


def reset() -> None:
    with _lock:
        _jobs.clear()
