"""One command: python demo/run_demo.py  (records with your real Sarvam key from .env)."""
from __future__ import annotations

import json
import subprocess
import sys

from common import DEMO, OUT, WORK

for step in ("make_audio.py", "record.py", "record_more.py", "record_new.py", "stitch.py"):
    print(f"\n== {step} ==")
    r = subprocess.run([sys.executable, str(DEMO / step)])
    if r.returncode != 0:
        sys.exit(f"{step} failed; fix the message above and run again.")

probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(OUT)],
                       capture_output=True, text=True)
try:
    secs = float(json.loads(probe.stdout)["format"]["duration"])
    print(f"\nVideo ready: {OUT} ({secs:.0f} seconds)")
except Exception:
    print(f"\nVideo ready: {OUT}")
print("Check what Arzi heard and said in", WORK / "take.json")
