"""Step 2: record each scene in Chromium with Playwright, using the real Arzi app and real Sarvam calls.

Chromium's fake microphone plays demo/audio/NN.wav into the mic, so Arzi hears the request
exactly as a person would. Arzi's spoken reply comes back from the real /api/talk call and is
saved to demo/replies/NN.wav. Nothing in the video is made up.
"""
from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from common import AUDIO, DEMO, RAW, REPLIES, ROOT, WORK, scenes, wav_seconds

PORT = int(os.getenv("DEMO_PORT", "8000"))
BASE = f"http://127.0.0.1:{PORT}"


def start_app() -> subprocess.Popen:
    with socket.socket() as probe:  # another app here would answer /health and be filmed instead of Arzi
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"Port {PORT} is already in use by another app. Set DEMO_PORT to another port and run again.")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=1) as r:
                health = json.loads(r.read())
            if health.get("mode") != "online":
                proc.terminate()
                sys.exit("Arzi is in offline mode: add SARVAM_API_KEY to .env first.")
            return proc
        except OSError:
            time.sleep(0.5)
    proc.terminate()
    sys.exit("Arzi didn't start on port %d. Is something else using it? Set DEMO_PORT to another port." % PORT)


def record_scene(p, sc: dict) -> dict:
    sid = sc["id"]
    args = ["--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required",
            "--enable-gpu", "--ignore-gpu-blocklist"]   # the moving background needs the graphics chip
    req_wav = AUDIO / f"{sid}.wav"
    if sc["kind"] == "speech":
        args += ["--use-fake-device-for-media-stream",
                 f"--use-file-for-fake-audio-capture={req_wav.resolve().as_posix()}%noloop"]
    browser = p.chromium.launch(headless=True, args=args)
    vid_dir = RAW / sid
    vid_dir.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(viewport={"width": 1280, "height": 720},
                                  record_video_dir=str(vid_dir), record_video_size={"width": 1280, "height": 720},
                                  permissions=["microphone"])
    page = context.new_page()
    t0 = time.time()
    page.goto(BASE + "/")
    page.wait_for_selector("#mic")
    page.select_option("#lang", sc["lang"])
    time.sleep(1.2)

    if sc["kind"] == "speech":
        dur = wav_seconds(req_wav)
        with page.expect_response(lambda r: "/api/talk" in r.url, timeout=90_000) as info:
            page.click("#mic")
            t_req = time.time() - t0
            time.sleep(dur + 0.8)
            page.click("#mic")
        resp = info.value
    else:
        image = DEMO / sc["image"]
        if not image.exists():
            context.close(); browser.close()
            print(f"Scene {sid}: {image.name} not found, skipping the photo scene.")
            return {}
        with page.expect_response(lambda r: "/api/photo" in r.url, timeout=120_000) as info:
            page.set_input_files("#photo", str(image))
            t_req = time.time() - t0
        resp = info.value

    if resp.status != 200:
        detail = resp.text()[:300]
        context.close(); browser.close()
        sys.exit(f"Scene {sid}: Arzi returned {resp.status}: {detail}")
    data = resp.json()
    t_rep = time.time() - t0
    rep_wav = None
    rep_dur = 0.0
    if data.get("audio_b64"):
        REPLIES.mkdir(parents=True, exist_ok=True)
        rep_wav = REPLIES / f"{sid}.wav"
        rep_wav.write_bytes(base64.b64decode(data["audio_b64"]))
        rep_dur = wav_seconds(rep_wav)

    # Let the reply be heard while the card is on screen, scrolling once through steps and documents.
    page.wait_for_selector(".card")
    hold = max(rep_dur, 4.0)
    time.sleep(min(2.0, hold / 3))
    page.mouse.wheel(0, 250)
    time.sleep(max(0.0, hold - min(2.0, hold / 3)) + 0.8)
    if sc.get("show_draft") and data.get("form_url"):
        with page.expect_response(lambda r: "/api/letter" in r.url, timeout=60_000) as letter:
            page.click(".write")
        if letter.value.status != 200 or letter.value.json()["by"] != "llm":
            context.close(); browser.close()
            sys.exit(f"Scene {sid}: Sarvam didn't write the letter. Run it again.")
        page.wait_for_function("!document.querySelector('.letter').dataset.writing", timeout=20_000)
        time.sleep(2.5)
    t_end = time.time() - t0
    video = page.video.path() if page.video else None
    context.close()
    browser.close()
    return {"id": sid, "t_req": round(t_req, 2), "t_rep": round(t_rep, 2), "t_end": round(t_end, 2),
            "req_wav": str(req_wav) if sc["kind"] == "speech" else None,
            "rep_wav": str(rep_wav) if rep_wav else None, "video": str(video),
            "transcript": data.get("transcript"), "reply": data.get("reply"),
            "service_id": data.get("service_id"), "timings_ms": data.get("timings_ms")}


def main() -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright is missing: pip install playwright, then python -m playwright install chromium")
    WORK.mkdir(parents=True, exist_ok=True)
    app = start_app()
    timeline = []
    try:
        with sync_playwright() as p:
            for sc in scenes()["scenes"]:
                print(f"Recording scene {sc['id']} ({sc['caption']})...")
                row = record_scene(p, sc)
                if row:
                    timeline.append(row)
                    print(f"  heard: {row['transcript']}\n  replied in {row['t_rep'] - row['t_req']:.1f}s")
    finally:
        app.terminate()
    (WORK / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Recorded {len(timeline)} scenes.")


if __name__ == "__main__":
    main()
