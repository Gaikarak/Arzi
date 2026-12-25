"""Does Arzi notice a detail that the person never gave?

    python -m eval.letters

70 sentences about what 14 people said in 13 languages (eval/letters.jsonl): 38 add or change something, such as a date,
a place, a reason or a relation. This runs the same check as the app, one draft at a time.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from app import kb, letter, sarvam_client as sc
from app.config import Settings


def main() -> int:
    s, rows = Settings(), [json.loads(l) for l in (Path(__file__).parent / "letters.jsonl").read_text(encoding="utf-8").splitlines()]
    drafts: dict[str, list[dict]] = {}
    for r in rows:
        drafts.setdefault(r["said"], []).append(r)
    t = time.perf_counter()
    found = sc.together([lambda said=said, rs=rs: letter._judge({"request": [r["sentence"] for r in rs], "name": "", "address": ""}, said, kb.get("application"), s)[0] for said, rs in drafts.items()])
    missed, false = [], []
    for rs, bad in zip(drafts.values(), found):
        for i, r in enumerate(rs):
            if r["wrong"] != (i in bad):
                (missed if r["wrong"] else false).append(r)
    for name, rs in (("MISSED", missed), ("FALSE ALARM", false)):
        for r in rs:
            print(name, r["lang"], r["sentence"])
    wrong = sum(r["wrong"] for r in rows)
    print({"sentences": len(rows), "invented": wrong, "found": wrong - len(missed), "false_alarms": len(false), "seconds": round(time.perf_counter() - t, 2)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
