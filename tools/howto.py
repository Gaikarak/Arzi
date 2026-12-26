"""The short film "How to use Arzi" on the first page: real screens from the demo recording, with a line of text for each part.

    python -m tools.howto --cut    # cut the film from demo/work/take.mp4. Free: Sarvam is not called
    python -m tools.howto --dub hi-IN    # Bulbul speaks the lines in English and Sarvam Dubbing makes the languages named (about 26 rupees each)
    python -m tools.howto --get JOB 1      # fetch that many voices of a job that was already paid for

The lines are hw1 to hw5 in kb/ui.json, so the film can be followed in every language even without sound.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC, TAKE = ROOT / "app" / "static", ROOT / "demo" / "work" / "take.mp4"
FILM, FACTS = STATIC / "howto.mp4", STATIC / "howto.json"
PARTS = [[(6.5, 6)], [(17, 3), (36, 4.5)], [(47, 4), (62.5, 3.5)], [(123.5, 9)], [(99.3, 4), (104, 5)]]   # seconds in the recording: start and length
DUBBED = ["hi-IN", "bn-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "or-IN", "pa-IN", "ta-IN", "te-IN", "as-IN"]


def starts() -> list[float]:
    """The second at which each line begins."""
    out = [0.0]
    for part in PARTS:
        out.append(round(out[-1] + sum(n for _, n in part), 2))
    return out


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def facts(voices: list[str]) -> None:
    FACTS.write_text(json.dumps({"starts": starts()[:-1], "voices": voices}) + "\n", encoding="utf-8", newline="\n")


def cut() -> None:
    clips = [c for part in PARTS for c in part]
    pick = ";".join(f"[0:v]trim=start={a}:duration={n},setpts=PTS-STARTPTS,crop=1600:900:160:20,scale=1280:720[v{i}]" for i, (a, n) in enumerate(clips))
    ffmpeg("-i", str(TAKE), "-filter_complex", pick + ";" + "".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}[v]",
           "-map", "[v]", "-an", "-r", "25", "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(FILM))
    facts([])


def dub(langs: list[str]) -> None:
    from pydantic import ValidationError

    from app import sarvam_client as sc
    from app.config import Settings
    s, ui = Settings(), json.loads((ROOT / "kb" / "ui.json").read_text(encoding="utf-8"))
    if not langs or set(langs) - set(DUBBED):
        sys.exit(f"name the languages to pay for, from: {' '.join(DUBBED)}")
    if s.offline:
        sys.exit("SARVAM_API_KEY is not set")
    at, sound = starts(), io.BytesIO()
    with wave.open(sound, "wb") as out:
        for i in range(len(PARTS)):
            with wave.open(io.BytesIO(sc.speak(ui[f"hw{i + 1}"]["en-IN"], "en-IN", s))) as line:
                if not i:
                    out.setparams(line.getparams())
                rate, frame, said = line.getframerate(), line.getsampwidth() * line.getnchannels(), line.readframes(line.getnframes())
            room = int((at[i + 1] - at[i]) * rate) * frame
            if len(said) > room:
                sys.exit(f"hw{i + 1} takes longer to say than its part of the film")
            out.writeframes(said + b"\0" * (room - len(said)))
    with tempfile.TemporaryDirectory() as tmp:
        wav, film = Path(tmp, "en.wav"), Path(tmp, "en.mp4")
        wav.write_bytes(sound.getvalue())
        ffmpeg("-i", str(FILM), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-shortest", str(film))
        ffmpeg("-i", str(wav), "-c:a", "aac", "-b:a", "64k", str(STATIC / "howto-en-IN.m4a"))
        c = sc.client(s).dubbing
        job = c.create(source_language_code="en-IN", target_language_codes=langs, export_options=["audio"], register="formal", editor_flow=False, job_name="arzi-howto").data
        print(f"job {job.job_id}; if this stops: python -m tools.howto --get {job.job_id}", flush=True)
        c.upload(job.upload_url, str(film))
        try:
            c.start(job.job_id)
        except ValidationError:   # the job has started: sarvamai 0.1.52 expects a job_id that the answer does not have
            pass
    get(job.job_id, len(langs))


def get(job: str, count: int = 1) -> None:
    """Wait for a job and keep its voices. Asking again costs nothing."""
    import httpx

    from app import sarvam_client as sc
    from app.config import Settings
    c, end = sc.client(Settings()).dubbing, time.time() + 1800
    while (now := c.get_live_status(job).data).progress < 100:
        if now.error_message or time.time() > end:
            sys.exit(f"dubbing stopped: {now.error_message or 'too slow'} (job {job})")
        time.sleep(10)
    while len(made := [x for x in c.get_export_status(job, limit=50).data.exports if x.download_url and "audio" in str(x.export_type).lower()]) < count:
        if time.time() > end:   # the files can come a little after the job says that it is done
            sys.exit(f"only {len(made)} of {count} voices to download (job {job})")
        time.sleep(5)
    with tempfile.TemporaryDirectory() as tmp:
        for x in made:
            lang, raw = x.target_language.replace("or-IN", "od-IN"), Path(tmp, x.target_language)
            raw.write_bytes(httpx.get(x.download_url, timeout=120).raise_for_status().content)
            ffmpeg("-i", str(raw), "-vn", "-c:a", "aac", "-b:a", "64k", str(STATIC / f"howto-{lang}.m4a"))
    voices = sorted(p.stem[6:] for p in STATIC.glob("howto-*.m4a"))
    facts(voices)
    print("voices:", *voices)


if __name__ == "__main__":
    what, langs = (sys.argv[1:] or [""])[0], sys.argv[2:]
    dub(langs) if what == "--dub" else get(langs[0], int((langs[1:] or [1])[0])) if what == "--get" else cut() if what == "--cut" else print(__doc__)
