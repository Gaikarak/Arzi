"""Set up the agent that looks for steps on government websites (app/finder.py), on Sarvam Managed Agents.

    python -m tools.agent             # makes it and prints the line for .env
    python -m tools.agent <agent id>  # brings an agent that exists up to date
    python -m tools.agent --try "caste certificate in Karnataka"   # one real question

It uses SARVAM_API_KEY from .env. Making the agent asks no model; a question does.
"""
from __future__ import annotations

import json
import sys

from app import finder
from app.config import Settings


def main() -> int:
    s, args = Settings(), sys.argv[1:]
    if s.offline:
        print("SARVAM_API_KEY is not set")
        return 1
    if args[:1] == ["--try"]:
        print(json.dumps(finder.find(" ".join(args[1:]), "", s), ensure_ascii=False, indent=1))
        return 0
    if args:
        agent = args[0]
        finder.ask(s, "PATCH", f"/v1/agents/{agent}/settings", {k: v for k, v in finder.SETTINGS.items() if k != "version"})
    else:
        agent = finder.ask(s, "POST", "/v2/agents", {"name": "arzi-finder", "instructions": finder.INSTRUCTIONS, "settings": finder.SETTINGS})["id"]
    finder.ask(s, "POST", f"/v2/agents/{agent}/versions", {"note": "Steps from government websites"})
    finder.ask(s, "POST", f"/v2/agents/{agent}/deploy", {})
    print(f"ARZI_AGENT_ID={agent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
