"""Shared paths and helpers for the demo scripts."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent
AUDIO = DEMO / "audio"        # request voice clips (yours or Bulbul's)
REPLIES = DEMO / "replies"    # Arzi's spoken replies, saved from the real API
RAW = DEMO / "raw"            # screen recordings
WORK = DEMO / "work"          # intermediate clips
OUT = DEMO / "arzi-demo.mp4"

sys.path.insert(0, str(ROOT))

for stream in (sys.stdout, sys.stderr):  # Marathi in the log must not stop a run on Windows
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")


def scenes() -> dict:
    return json.loads((DEMO / "scenes.json").read_text(encoding="utf-8"))


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def need(cmd: str) -> str:
    exe = shutil.which(cmd)
    if not exe:
        sys.exit(f"{cmd} not found. Install it first (Windows: winget install Gyan.FFmpeg) and open a new terminal.")
    return exe


def run(args: list[str]) -> None:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("Command failed:\n" + " ".join(args) + "\n" + r.stderr[-2000:])


def font_file() -> str:
    """A font that shows Devanagari: Nirmala UI on Windows, Noto or DejaVu elsewhere."""
    for p in [
        "C:/Windows/Fonts/Nirmala.ttc", "C:/Windows/Fonts/Nirmala.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]:
        if os.path.exists(p):
            return p
    return ""


def ff_path(p: str | Path) -> str:
    """Escape a path for use inside an ffmpeg filter (Windows drive colons too)."""
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
