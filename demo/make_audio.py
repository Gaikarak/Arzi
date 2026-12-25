"""Step 1: make sure every spoken scene has a request clip in demo/audio/NN.wav.

If you recorded your own voice (best), put it there as NN.wav (16-bit PCM WAV) and this step keeps it.
Otherwise it asks Bulbul to voice the line, and the video says so in a caption.
"""
from __future__ import annotations

import hashlib
import json

from common import AUDIO, DEMO, scenes

from app import sarvam_client as sc
from app.config import Settings


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    AUDIO.mkdir(parents=True, exist_ok=True)
    s = Settings()
    # Which clips Bulbul made, by content: a later run must not take them for your own voice.
    made_path = AUDIO / "bulbul.json"
    made = json.loads(made_path.read_text(encoding="utf-8")) if made_path.exists() else {}
    voiced = {}
    for sc_ in scenes()["scenes"]:
        if sc_["kind"] != "speech":
            continue
        path = AUDIO / f"{sc_['id']}.wav"
        if path.exists() and made.get(sc_["id"]) == _sha(path.read_bytes()):
            voiced[sc_["id"]] = "bulbul"
            print(f"{path.name}: using the clip Bulbul voiced earlier")
            continue
        if path.exists():
            voiced[sc_["id"]] = "user"
            print(f"{path.name}: using your recording")
            continue
        if s.offline:
            raise SystemExit("SARVAM_API_KEY is not set in .env, and demo/audio has no recording for scene " + sc_["id"])
        clip = sc.speak(sc_["text"], sc_["lang"], s)
        path.write_bytes(clip)
        made[sc_["id"]] = _sha(clip)
        made_path.write_text(json.dumps(made, indent=2), encoding="utf-8")
        voiced[sc_["id"]] = "bulbul"
        print(f"{path.name}: voiced by Bulbul")
    (DEMO / "work").mkdir(exist_ok=True)
    (DEMO / "work" / "voiced.json").write_text(json.dumps(voiced, indent=2), encoding="utf-8")
    # Lines to read aloud if you'd rather record your own voice
    lines = "\n".join(f"{x['id']}.wav ({x['lang']}): {x['text']}" for x in scenes()["scenes"] if x["kind"] == "speech")
    (DEMO / "lines.md").write_text("# Lines to record (save as demo/audio/NN.wav)\n\n" + lines + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
