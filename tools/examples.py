"""Write the example letters on the opening screen, by giving Arzi four real requests.

    python -m tools.examples

One for each land that the opening screen flies over. Writes app/static/examples.json; read them before publishing.
"""
from __future__ import annotations

import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import agent
from app.config import ROOT, Settings
from app.store import Store

# who speaks, where the office is, and which sentence of the page's words (kb/ui.json) they say
ASK = [("pa-IN", "HP", "ex1"), ("hi-IN", "WB", "ex3"), ("ta-IN", "MH", "ex2"), ("od-IN", "KL", "ex4")]


def main() -> None:
    s = Settings()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        store = Store(Path(d) / "x.db")

        def one(n: int) -> dict:
            lang, state, key = ASK[n]
            text = json.loads((ROOT / "app" / "static" / "text" / f"{lang}.json").read_text(encoding="utf-8"))[key]
            got = {e["type"]: e for e in agent.ask(text, s, store, f"visitor{n}", lang=lang, state=state)}
            copy = got["letter"]["letter"]["copies"][0]
            lines = [l["text"] for l in copy["lines"] if "[[" not in l["text"] and l["id"] != "me"][:3]
            print(lang, "->", copy["lang"], got["case"]["case"]["service"], got["done"]["ms"], "ms", [l for i, l in got["letter"]["letter"]["lines_en"]])
            return {"place": n, "key": key, "said": {"lang": lang, "text": text}, "office_lang": copy["lang"], "to": copy["to"], "subject": f"{copy['labels']['subject']}: {copy['subject']}", "lines": lines, "mark": 0}
        with ThreadPoolExecutor(2) as pool:
            out = list(pool.map(one, range(len(ASK))))
        store.close()
    (ROOT / "app" / "static" / "examples.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
