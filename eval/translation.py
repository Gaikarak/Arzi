"""Does Arzi notice a translation that says something else?

    python -m eval.translation

78 lines that Sarvam's two translators really wrote on 25 December 2026, from six English sentences into seven
languages. Read by hand: 11 are wrong ("my son" became "my daughter", 2025 became 2022). Sarvam Prism gets them the way
the app sends them, a dozen lines in one call.
"""
from __future__ import annotations

import json
import time

from app import translate
from app.config import ROOT, Settings


def main() -> int:
    s = Settings()
    if s.offline:
        print("This needs SARVAM_API_KEY.")
        return 0
    rows = [json.loads(l) for l in (ROOT / "eval" / "translation.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    t = time.perf_counter()
    flagged = [w >= translate.WRONG for w in translate._wrong([(r["lang"], r["en"], r["text"]) for r in rows], s)]
    missed = [r for r, f in zip(rows, flagged) if r["wrong"] and not f]
    false = [r for r, f in zip(rows, flagged) if f and not r["wrong"]]
    print(f"{len(rows)} lines, {sum(r['wrong'] for r in rows)} wrong: {sum(r['wrong'] and f for r, f in zip(rows, flagged))} caught, {len(missed)} missed, {len(false)} false alarms, {time.perf_counter() - t:.2f} s")
    for r in [*missed, *false]:
        print("  ", "missed" if r["wrong"] else "false alarm", r["lang"], r["en"], "=>", r["text"])
    return 1 if missed or false else 0


if __name__ == "__main__":
    raise SystemExit(main())
