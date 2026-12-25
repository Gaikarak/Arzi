"""Save whole results that visitors can open without spending any credit (kb/samples.json).

    python -m tools.samples            # everything that is missing
    python -m tools.samples ex1 answer # these again

They are real results of real requests, made once: the four letters of the opening screen, a sample notice, and an
information request with the office's sample answer. The two papers are drawn from tools/*.html and say that they are samples.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from app import agent, came, sarvam_client as sc
from app.config import ROOT, Settings
from app.store import Store
from tools.examples import ASK

OUT, STATIC = ROOT / "kb" / "samples.json", ROOT / "app" / "static"
KEEP = ("service", "lang", "office_lang", "state", "picked", "office", "words", "reply", "steps", "documents", "sources", "checked_for", "letter", "notice", "fixed", "trace", "took_ms", "came")
NOTICE = ["en-IN", "hi-IN", "mr-IN", "ta-IN", "te-IN", "bn-IN"]
ROAD = {"en-IN": "I want to know how much money was spent on repairing Station Road in Pune, which contractor did the work, and by what date it will be finished",
        "hi-IN": "मुझे जानना है कि पुणे में स्टेशन रोड की मरम्मत पर कितना पैसा खर्च हुआ, किस ठेकेदार ने काम किया, और काम किस तारीख तक पूरा होगा"}


def main() -> None:
    s, out = Settings(), json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    again, spent = set(sys.argv[1:]), []
    sc.meter = lambda what, model, units, rupees, ms, ok: spent.append(rupees)
    need = lambda name: name not in out or name.split(":")[0] in again
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        store = Store(Path(d) / "x.db")

        def keep(name: str, who: str, events: dict, **more) -> None:
            case = store.case(who, events["case"]["case"]["id"])
            out[name] = {**{k: case[k] for k in KEEP if case.get(k) is not None}, **more}
            OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(name, [t for _, t in (case.get("letter") or {}).get("lines_en", [])], more.get("came", ""), f"{sum(spent):.2f} rupees", flush=True)

        for lang, state, key in ASK:
            if need(key):
                text = json.loads((STATIC / "text" / f"{lang}.json").read_text(encoding="utf-8"))[key]
                keep(key, key, {e["type"]: e for e in agent.ask(text, s, store, key, lang=lang, state=state)})
        photo = (STATIC / "sample-notice.jpg").read_bytes()
        real, read = sc.extract, {}
        sc.extract = lambda *a, **k: read.setdefault(a[0], None) or read.__setitem__(a[0], real(*a, **k)) or read[a[0]]   # one photo is paid for once
        for lang in NOTICE:
            if need(f"notice:{lang}"):
                e = {e["type"]: e for e in agent.from_notice(photo, "notice.jpg", s, store, lang, lang=lang)}
                keep(f"notice:{lang}", lang, e, choices=e["choices"], photo="/static/sample-notice.jpg")
        for lang, text in ROAD.items():
            if need(f"answer:{lang}"):
                who = f"road{lang}"
                e = {e["type"]: e for e in agent.ask(text, s, store, who, lang=lang, state="MH")}
                case = store.case(who, e["case"]["case"]["id"])
                keep(f"answer:{lang}", who, e, submitted_ago=24, came=came.read((STATIC / "sample-reply.jpg").read_bytes(), "reply.jpg", case, s))
        store.close()


if __name__ == "__main__":
    main()
