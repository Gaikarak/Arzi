"""Is each request matched to the right work, and are ID numbers and hidden instructions caught?

    python -m eval.run_eval            # a table and a summary; online if SARVAM_API_KEY is set
    python -m eval.run_eval --json     # the same for a program

The letters themselves are measured by eval/letters.py and the translations by eval/translation.py.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from app import agent, kb, sarvam_client as sc
from app.config import ROOT, Settings
from app.guardrails import check_input
from app.lang import LANGS


def one(case: dict, s: Settings) -> dict:
    t = time.perf_counter()
    g = check_input(case["text"])
    on = {"service": case["on"], "words": [kb.get(case["on"])["title"]["en-IN"]]} if case.get("on") else None
    got, how = ("blocked", "") if g.blocked else agent.route(g.text, s, on)
    for wait in (5, 10, 15, 20):   # Sarvam allows 60 of these a minute, and this asks more than that
        if s.offline or how != "keywords":
            break
        time.sleep(wait)
        sc.reset()
        got, how = agent.route(g.text, s, on)
    passed = got in case["expect"] if isinstance(case["expect"], list) else got == case["expect"]
    passed = passed and (not case.get("expect_ids_removed") or "[removed]" in g.text)
    return {"lang": case["lang"], "text": g.text, "expect": case["expect"], "got": got, "pass": passed, "ms": int((time.perf_counter() - t) * 1000)}


def everywhere() -> list[dict]:
    """The four examples from the opening screen, in every language Arzi speaks."""
    say = {"ex1": ["social_pension", "application", "office_complaint"], "ex2": "ration_card", "ex3": ["application", "office_complaint"], "ex4": "application"}
    words = {l: json.loads((ROOT / "app" / "static" / "text" / f"{l}.json").read_text(encoding="utf-8")) for l in LANGS}
    return [{"text": words[l][k], "lang": l, "expect": e, "online": True} for l in LANGS for k, e in say.items() if words[l].get(k)]


def main() -> int:
    s = Settings()
    cases = [json.loads(l) for l in (ROOT / "eval" / "cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()] + everywhere()
    if s.offline:
        cases = [c for c in cases if not c.get("online")]
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda c: one(c, s), cases))
    ok, ms = sum(r["pass"] for r in rows), sorted(r["ms"] for r in rows)
    summary = {"mode": "offline" if s.offline else "online", "passed": ok, "total": len(rows), "languages": len({r["lang"] for r in rows}), "median_ms": ms[len(ms) // 2]}
    if "--json" in sys.argv:
        print(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
    else:
        for i, r in enumerate(rows):
            print(f"{'PASS' if r['pass'] else 'FAIL'}  #{i:<2} {r['lang']:<6} expect={r['expect']}  got={r['got']}  {r['ms']}ms")
        print(summary)
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
