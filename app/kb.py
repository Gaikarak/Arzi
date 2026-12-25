"""The service catalog: official facts per service, with sources. Answers may only use these."""
from __future__ import annotations

import json
from functools import lru_cache

from app.config import ROOT


@lru_cache(maxsize=1)
def services() -> dict[str, dict]:
    data = json.loads((ROOT / "kb" / "services.json").read_text(encoding="utf-8"))
    return {s["id"]: s for s in data["services"]}


def get(service_id: str) -> dict | None:
    return services().get(service_id)


def catalog_for_prompt() -> str:
    return "\n".join(f"- {s['id']}: {s['title']['en-IN']}" for s in services().values())


def keyword_route(text: str) -> tuple[str | None, float]:
    """Offline router: count keyword hits per service. Returns (service_id, score 0..1)."""
    t = text.lower()
    best, best_hits = None, 0
    for s in services().values():
        hits = sum(1 for k in s["keywords"] if k.lower() in t)
        if hits > best_hits:
            best, best_hits = s["id"], hits
    if best_hits == 0:
        return None, 0.0
    return best, min(1.0, best_hits / 2)


def facts_block(s: dict) -> str:
    lines = [f"SERVICE: {s['title']['en-IN']}", "FACTS (official):"]
    lines += [f"{i + 1}. {f}" for i, f in enumerate(s["facts"])]
    lines.append("DOCUMENTS: " + "; ".join(s["documents"]))
    lines.append("NOT YET VERIFIED (do not state as fact): " + "; ".join(s.get("to_verify", [])))
    lines.append("SOURCES: " + " ".join(s["sources"]))
    return "\n".join(lines)
