"""The service catalog: official facts per service, with sources. Answers may only use these."""
from __future__ import annotations

import json
from functools import lru_cache

from app import translate
from app.config import ROOT, Settings


@lru_cache(maxsize=1)
def services() -> dict[str, dict]:
    data = json.loads((ROOT / "kb" / "services.json").read_text(encoding="utf-8"))
    return {s["id"]: s for s in data["services"]}


@lru_cache(maxsize=1)
def offices() -> dict[str, dict]:
    """The office that usually deals with a request. Shown as a suggestion, when the person named none."""
    return {o["id"]: o for o in json.loads((ROOT / "kb" / "offices.json").read_text(encoding="utf-8"))["offices"]}


@lru_cache(maxsize=1)
def names() -> dict[str, dict]:
    """What well-known offices are called in each language, by the lower-case English name."""
    return {n["en-IN"].lower(): n for n in json.loads((ROOT / "kb" / "offices.json").read_text(encoding="utf-8"))["names"]}


def get(service_id: str) -> dict | None:
    return services().get(service_id)


def text(service: dict, field: str, lang: str, s: Settings) -> str:
    """A title, office or helpline sentence in any language: by hand in English, Marathi and Hindi, else translated once."""
    t = service[field]
    return t.get(lang) or translate.say([t["en-IN"]], lang, s)[0]


def by_hand(en: str, lang: str) -> str | None:
    """A title, office or helpline sentence as it was written by hand for this language."""
    for s in services().values():
        for field in ("title", "office", "elsewhere", "escalation"):
            if (s.get(field) or {}).get("en-IN") == en:
                return s[field].get(lang)
    return next((o["name"].get(lang) for o in offices().values() if o["name"]["en-IN"] == en), names().get(en.lower(), {}).get(lang))


def sentences(service: dict) -> list[str]:
    """What the page and the letters always need about this work, for the phrase book. The facts are translated when asked for."""
    named = [service[f]["en-IN"] for f in ("title", "office", "elsewhere", "escalation") if service.get(f)]
    return [*named, *service["documents"], *(service[f] for f in ("open", "end") if service.get(f)),
            *(service["clock"][f] for f in ("why", "appeal_to") if service.get("clock"))]


def covers(service: dict, state: str) -> bool:
    """Were the steps checked for this state? Unknown counts as yes, and the page then says which state they are for."""
    return not state or not service.get("states") or state in service["states"]


def office(service: dict, state: str) -> dict | None:
    return service["office"] if covers(service, state) else service["elsewhere"]


def catalog_for_prompt() -> str:
    return "\n".join(f"- {s['id']}: {s['when']}" for s in services().values())


def keyword_route(words: str) -> tuple[str | None, float]:
    """Offline router: count keyword hits per service. Returns (service_id, score 0..1)."""
    t = words.lower()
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
    return "\n".join(lines)
