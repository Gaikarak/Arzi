"""One helper, many people's papers: which of them need something today, and an example day to try it with.

Every answer comes from dates and rules that the paperwork already holds, so the list costs nothing and is never a guess.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from app import clock
from app.guardrails import check_input

# What a set of papers can need, the most urgent first.
ORDER = ["go", "notice", "late", "reply", "check", "ask", "send", "wait", "moved", "done"]
NEAR = 7   # days before the last date of a notice


def need(case: dict, today: date | None = None) -> dict:
    """{"kind": one of ORDER, "on": the date it is about, "n": days or open requests}."""
    today = today or clock.today()
    out = lambda kind, on=None, n=None: {"kind": kind, "on": on, "n": n}
    if case["closed"]:
        return out("done", case["closed"])
    if case.get("next"):   # the next letter carries it on
        return out("moved")
    planned = min((x["at"] for x in case.get("steps") or [] if x.get("at") and not x.get("done")), default=None)
    if planned and date.fromisoformat(planned[:10]) <= today:
        return out("go", planned)
    if not case["submitted"]:
        last = (case.get("notice") or {}).get("deadline")
        left = (date.fromisoformat(last) - today).days if last else None
        return out("notice", last, left) if last and left <= NEAR else out("send", last or planned)
    came, c = case.get("came"), clock.view(case, today)
    if came:
        left_out = sum(not p["answered"] for p in came["points"])
        return out("reply", came.get("date"), left_out) if left_out else out("check", came.get("date"))
    if c["late"]:
        return out("late", c["last"], (today - date.fromisoformat(c["last"])).days) if c["official"] else out("ask", c["last"])
    return out("wait", c["last"], c["left"])


def name(text: str) -> str:
    """The name that a helper gives a set of papers. It stays in the list and is never sent to a model."""
    return re.sub(r"\s+", " ", check_input(text).text.replace("[removed]", "")).strip()[:60]


# Six invented people. Their papers are the saved examples, dated from today: (name, example, submitted days ago, answered, visit today).
DAY = [("Murugan", "ex2", None, False, "11:00"), ("Sunita", "answer", 33, False, ""), ("Ramesh", "answer", 24, True, ""),
       ("Harpreet", "ex1", 17, False, ""), ("Farida", "notice", None, False, ""), ("Anita", "ex3", 6, False, "")]


def example_day(samples: dict[str, dict], lang: str) -> list[dict]:
    """Copies of the saved examples, one for each invented person."""
    out = []
    for who, key, sent, came, at in DAY:
        d = next(json.loads(json.dumps(samples[k])) for k in (key, f"{key}:{lang}", f"{key}:en-IN") if k in samples)
        d.pop("submitted_ago", None)
        if not came:
            d.pop("came", None)
        if at:
            d["steps"][0]["at"] = datetime.fromisoformat(f"{clock.today().isoformat()}T{at}").isoformat(timespec="minutes")
        out.append({**d, "who": who, "submitted_ago": sent})
    return out
