"""Run the text eval set: routing accuracy, ID removal, latency. Online if SARVAM_API_KEY is set.

    python -m eval.run_eval            # prints a table and a summary
    python -m eval.run_eval --json     # machine-readable

Add your own recorded clips later in eval/audio/ to measure speech accuracy too.
"""
from __future__ import annotations

import json
import sys
import time

from app import agent
from app.config import ROOT, Settings


def main() -> int:
    s = Settings()
    rows, ok = [], 0
    for i, line in enumerate((ROOT / "eval" / "cases.jsonl").read_text(encoding="utf-8").splitlines()):
        case = json.loads(line)
        t = time.perf_counter()
        turn = agent.handle_text(case["text"], s, session=f"eval{i}", lang_hint=case["lang"])
        ms = int((time.perf_counter() - t) * 1000)
        exp = case["expect"]
        got = "blocked" if exp == "blocked" and not turn.service_id and "only help" in turn.reply.lower() else turn.service_id
        passed = got == exp
        if case.get("expect_ids_removed"):
            passed = passed and "[removed]" in turn.user_text
        ok += passed
        rows.append({"case": i, "lang": case["lang"], "expect": exp, "got": got, "pass": passed, "ms": ms})
    summary = {"mode": "offline" if s.offline else "online", "passed": ok, "total": len(rows),
               "accuracy": round(ok / len(rows), 3), "avg_ms": int(sum(r["ms"] for r in rows) / len(rows))}
    if "--json" in sys.argv:
        print(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{'PASS' if r['pass'] else 'FAIL'}  #{r['case']:<2} {r['lang']}  expect={r['expect']}  got={r['got']}  {r['ms']}ms")
        print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
