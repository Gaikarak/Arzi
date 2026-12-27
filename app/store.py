"""Saved work, in one SQLite file.

A browser is known only by a random secret; the file holds its hash, so a stolen copy opens nobody's account.
ID numbers never get here: the guardrail removes them from every message first.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases(
  id TEXT PRIMARY KEY, sid TEXT NOT NULL, service TEXT NOT NULL, lang TEXT NOT NULL, office_lang TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT '', submitted TEXT, closed TEXT, body TEXT NOT NULL, created REAL NOT NULL, touched REAL NOT NULL);
CREATE INDEX IF NOT EXISTS cases_by_sid ON cases(sid, touched DESC);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE, at REAL NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_by_case ON events(case_id, at);
CREATE TABLE IF NOT EXISTS usage(
  day TEXT NOT NULL, at REAL NOT NULL, what TEXT NOT NULL, model TEXT NOT NULL, units REAL NOT NULL, rupees REAL NOT NULL, ms INTEGER NOT NULL, ok INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS usage_by_day ON usage(day);
CREATE TABLE IF NOT EXISTS hands(token TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS dubs(id TEXT PRIMARY KEY, sid TEXT NOT NULL, job TEXT NOT NULL DEFAULT '', lang TEXT NOT NULL, seconds REAL NOT NULL, day TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS phrases(src TEXT NOT NULL, lang TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY(src, lang));
CREATE TABLE IF NOT EXISTS places(day TEXT NOT NULL, what TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY(day, what));
PRAGMA user_version = 1;
"""
HAND_HOURS = 24
DUB_HOURS = 24   # Sarvam keeps a finished video ready to download for about a day
COLUMNS = ("id", "service", "lang", "office_lang", "state", "submitted", "closed", "created", "touched")


def _hash(secret: str) -> str:
    return hashlib.sha256(b"arzi:" + secret.encode()).hexdigest()


class Store:
    def __init__(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute("PRAGMA secure_delete=ON")   # deleted words are overwritten, not only unlinked
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _run(self, sql: str, *args) -> sqlite3.Cursor:
        with self._lock:
            return self._db.execute(sql, args)

    def _all(self, sql: str, *args) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # cases ------------------------------------------------------------------------------------------------
    def new_case(self, secret: str, service: str, lang: str, office_lang: str, state: str = "", **body) -> dict:
        now = time.time()
        case = {"id": uuid.uuid4().hex, "service": service, "lang": lang, "office_lang": office_lang, "state": state,
                "submitted": None, "closed": None, "created": now, "touched": now, "words": [], **body}
        self._run("INSERT INTO cases VALUES(?,?,?,?,?,?,?,?,?,?,?)", case["id"], _hash(secret), service, lang, office_lang, state,
                  None, None, self._body(case), now, now)
        return case

    @staticmethod
    def _body(case: dict) -> str:
        return json.dumps({k: v for k, v in case.items() if k not in COLUMNS}, ensure_ascii=False)

    @staticmethod
    def _case(row: sqlite3.Row) -> dict:
        return {**{k: row[k] for k in COLUMNS}, **json.loads(row["body"])}

    def case(self, secret: str, case_id: str) -> dict | None:
        rows = self._all("SELECT * FROM cases WHERE id=? AND sid=?", case_id, _hash(secret))
        return self._case(rows[0]) if rows else None

    def cases(self, secret: str) -> list[dict]:
        return [self._case(r) for r in self._all("SELECT * FROM cases WHERE sid=? ORDER BY touched DESC LIMIT 500", _hash(secret))]

    def save(self, case: dict, touch: bool = True) -> None:
        if touch:
            case["touched"] = time.time()
        self._run("UPDATE cases SET service=?, lang=?, office_lang=?, state=?, submitted=?, closed=?, body=?, touched=? WHERE id=?",
                  case["service"], case["lang"], case["office_lang"], case["state"], case["submitted"], case["closed"], self._body(case), case["touched"], case["id"])

    @contextmanager
    def change(self, secret: str, case_id: str) -> Iterator[dict | None]:
        """Read, change and save one case with nothing else getting in between. Keep the work inside short."""
        with self._lock:
            case = self.case(secret, case_id)
            yield case
            if case:
                self.save(case)

    def event(self, case_id: str, kind: str, **body) -> None:
        self._run("INSERT INTO events(case_id, at, kind, body) VALUES(?,?,?,?)", case_id, time.time(), kind, json.dumps(body, ensure_ascii=False))

    def events(self, case_id: str) -> list[dict]:
        return [{"at": r["at"], "kind": r["kind"], **json.loads(r["body"])} for r in self._all("SELECT * FROM events WHERE case_id=? ORDER BY id", case_id)]

    # handing over: a link that works once, for one day. The file holds its hash, like that of a browser's secret ----
    def hand(self, secret: str, case_id: str) -> tuple[str, float] | None:
        """A new link to one set of papers. An older link to the same papers stops working."""
        with self._lock:
            if not self.case(secret, case_id):
                return None
            token, until = secrets.token_urlsafe(18), time.time() + HAND_HOURS * 3600
            self._run("DELETE FROM hands WHERE case_id=? OR until < ?", case_id, time.time())
            self._run("INSERT INTO hands VALUES(?,?,?)", _hash(token), case_id, until)
            return token, until

    def take(self, secret: str, token: str) -> dict | None:
        """The papers behind a link, copied to whoever opens it first. Opening one's own link does not use it up."""
        with self._lock:
            rows = self._all("SELECT cases.* FROM hands JOIN cases ON cases.id = hands.case_id WHERE token=? AND until > ?", _hash(token), time.time())
            if not rows:
                return None
            case = self._case(rows[0])
            if rows[0]["sid"] == _hash(secret):
                return case
            self._run("DELETE FROM hands WHERE token=?", _hash(token))
            body = {k: v for k, v in case.items() if k not in (*COLUMNS, "who", "next", "parent")}   # the other letters stay with the helper
            new = self.new_case(secret, case["service"], case["lang"], case["office_lang"], case["state"], **body)
            new.update(submitted=case["submitted"], closed=case["closed"])
            self.save(new)
            for e in self._all("SELECT * FROM events WHERE case_id=? AND kind != 'handed' ORDER BY id", case["id"]):
                self._run("INSERT INTO events(case_id, at, kind, body) VALUES(?,?,?,?)", new["id"], e["at"], e["kind"], e["body"])
            self.event(case["id"], "handed")
            return new

    def drop(self, secret: str, case_id: str) -> bool:
        return self._run("DELETE FROM cases WHERE id=? AND sid=?", case_id, _hash(secret)).rowcount > 0

    def forget(self, secret: str) -> int:
        """Delete everything this browser saved. A video's length stays, without its owner, so that the limits still hold."""
        self._run("UPDATE dubs SET sid='', job='' WHERE sid=?", _hash(secret))
        return self._run("DELETE FROM cases WHERE sid=?", _hash(secret)).rowcount

    def purge(self, days: int) -> int:
        self._run("DELETE FROM hands WHERE until < ?", time.time())
        self._run("DELETE FROM usage WHERE at < ?", time.time() - days * 86400)
        self._run("UPDATE dubs SET sid='', job='' WHERE at < ?", time.time() - DUB_HOURS * 3600)
        self._run("DELETE FROM dubs WHERE at < ?", time.time() - 90 * 86400)
        return self._run("DELETE FROM cases WHERE touched < ?", time.time() - days * 86400).rowcount

    # videos given a new voice: which job belongs to whom, and how much was used. The video itself is never here ------
    def dub(self, secret: str, lang: str, seconds: float, day: str, per_day: int, minutes: float) -> str | None:
        """Take one of the day's places before anything is paid for, or None when they are used up."""
        with self._lock:
            used = self._all("SELECT COALESCE(SUM(day=?), 0) AS n, COALESCE(SUM(seconds), 0) AS s FROM dubs", day)[0]
            if used["n"] >= per_day or used["s"] + seconds > minutes * 60:
                return None
            token = secrets.token_urlsafe(12)
            self._run("INSERT INTO dubs VALUES(?,?,'',?,?,?,?)", token, _hash(secret), lang, seconds, day, time.time())
            return token

    def dub_job(self, token: str, job: str | None) -> None:
        """The job has started; without one nothing was paid, and the place is free again."""
        if job:
            self._run("UPDATE dubs SET job=? WHERE id=?", job, token)
        else:
            self._run("DELETE FROM dubs WHERE id=?", token)

    def my_dub(self, secret: str, token: str = "") -> dict | None:
        """One video of this browser: the one named, or the last."""
        rows = self._all("SELECT * FROM dubs WHERE sid=? AND job!='' AND at > ? AND (?='' OR id=?) ORDER BY at DESC LIMIT 1",
                         _hash(secret), time.time() - DUB_HOURS * 3600, token, token)
        return dict(rows[0]) if rows else None

    # spending ---------------------------------------------------------------------------------------------
    def meter(self, what: str, model: str, units: float, rupees: float, ms: int, ok: bool) -> None:
        self._run("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?)", clock.today().isoformat(), time.time(), what, model, units, rupees, ms, int(ok))

    def spent_today(self) -> float:
        return self._all("SELECT COALESCE(SUM(rupees), 0) AS r FROM usage WHERE day=?", clock.today().isoformat())[0]["r"]

    # how many searches and calls started on a day ----------------------------------------------------------
    def take_place(self, day: str, what: str, most: int) -> bool:
        with self._lock:
            self._run("DELETE FROM places WHERE day < ?", day)
            rows = self._all("SELECT n FROM places WHERE day=? AND what=?", day, what)
            if (rows[0]["n"] if rows else 0) >= most:
                return False
            self._run("INSERT INTO places VALUES(?,?,1) ON CONFLICT(day, what) DO UPDATE SET n = n + 1", day, what)
            return True

    def give_place_back(self, day: str, what: str) -> None:
        self._run("UPDATE places SET n = n - 1 WHERE day=? AND what=? AND n > 0", day, what)

    # translations of Arzi's own fixed sentences, never of anything a person said ----------------------------
    def phrase(self, src: str, lang: str) -> str | None:
        rows = self._all("SELECT text FROM phrases WHERE src=? AND lang=?", src, lang)
        return rows[0]["text"] if rows else None

    def keep_phrase(self, src: str, lang: str, text: str) -> None:
        self._run("INSERT OR REPLACE INTO phrases VALUES(?,?,?)", src, lang, text)
