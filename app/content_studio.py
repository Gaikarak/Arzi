"""Sarvam Content Studio in Arzi: dubbing with instant voice cloning, so a video speaks the person's own language.

"Hear a video in your language" (video.py) uses it for a video that a person adds, and tools/howto.py used it for the film
"How to use Arzi". These are the calls, through Sarvam's SDK, in their order:

    client.dubbing.create             POST /dubbing/jobs                      the languages wanted -> a job and where to put the file
    client.dubbing.upload             PUT  <upload_url>                       the file itself
    client.dubbing.start              POST /dubbing/jobs/{job_id}/start
    client.dubbing.get_live_status    GET  /dubbing/jobs/{job_id}/live-status    how far it is
    client.dubbing.get_export_status  GET  /dubbing/jobs/{job_id}/export-status  where the finished file is

voice_cloning keeps the speaker's own voice in the new language. The page says that a machine made it.
Docs: https://docs.sarvam.ai/creative/api/dubbing/overview.md
"""
from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app import sarvam_client as sc
from app.config import Settings

MODEL = "sarvam-dubbing"
LANGS = ("hi-IN", "bn-IN", "mr-IN", "te-IN", "ta-IN", "gu-IN", "kn-IN", "od-IN", "ml-IN", "pa-IN", "as-IN", "en-IN")   # what the Studio can speak


def _code(lang: str) -> str:
    return "or-IN" if lang == "od-IN" else lang   # Dubbing has its own code for Odia


def send(film: Any, kind: str, langs: list[str], seconds: float, s: Settings, *, source: str = "auto", export: str = "video", name: str = "arzi-video") -> str:
    """Start a dubbing job: the same film, speaking `langs`. Returns the job, which takes some minutes.

    Priced at nothing, because store.dub() keeps it inside the account's free minutes."""
    dubbing = sc.client(s).dubbing

    def run() -> str:
        film.seek(0)
        job = dubbing.create(source_language_code=source, target_language_codes=[_code(x) for x in langs], export_options=[export], voice_cloning=True,
                             register="formal", editor_flow=False, job_name=name, request_options=sc._limits(30, 0)).data
        dubbing.upload(job.upload_url, film, content_type=kind, timeout=120)
        try:
            dubbing.start(job.job_id, request_options=sc._limits(30, 0))
        except ValidationError:   # it has started: sarvamai 0.1.52 expects a job_id that the answer does not have
            pass
        return job.job_id
    return sc._call("dub", MODEL, run, lambda _: (seconds, 0.0))


def look(job: str, s: Settings) -> tuple[str, int, str]:
    """How a dubbing job is doing: working, ready or failed, how far it is, and where the finished video is."""
    dubbing = sc.client(s).dubbing
    now = dubbing.get_live_status(job, request_options=sc._limits(15)).data
    if now.status in ("failed", "partial_failure", "deleted") or now.error_message:
        return "failed", now.progress, ""
    if now.progress >= 100 or now.status == "completed":   # the file can come a little after the job says that it is done
        made = [x for x in dubbing.get_export_status(job, limit=10, request_options=sc._limits(15)).data.exports if x.export_type == "video"]
        if done := next((x.download_url for x in made if x.status == "completed" and x.download_url), ""):
            return "ready", 100, done
        if made and all(x.status == "failed" for x in made):
            return "failed", 100, ""
    return "working", min(now.progress, 99), ""
