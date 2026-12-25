"""Does Arzi find the office that usually deals with a request, when the person names none?

    python -m eval.offices

40 requests in 13 languages (eval/offices.jsonl). For 5 of them no office on Arzi's list fits, and the letter must leave
a blank instead of guessing. This runs the same check as the app.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from app import kb, letter, sarvam_client as sc
from app.config import Settings


def main() -> int:
    s, rows = Settings(), [json.loads(l) for l in (Path(__file__).parent / "offices.jsonl").read_text(encoding="utf-8").splitlines()]
    names, t = {k: o["name"]["en-IN"] for k, o in kb.offices().items()} | {"": ""}, time.perf_counter()
    got = sc.together([lambda r=r: letter.usual_office(r["said"], s) for r in rows])
    for r, g in zip(rows, got):
        if g != names[r["kind"]]:
            print("WRONG", r["lang"], r["said"], "->", g or "a blank", "| should be", names[r["kind"]] or "a blank")
    print({"requests": len(rows), "right": sum(g == names[r["kind"]] for r, g in zip(rows, got)), "seconds": round(time.perf_counter() - t, 2)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
