# Arzi demo video: scripts are ready

The scripts are already in `demo/`. In your `arzi` folder:

```
git pull
pip install -r requirements.txt playwright
python -m playwright install chromium
python demo/run_demo.py
```

Install ffmpeg first if you don't have it (`winget install Gyan.FFmpeg`, then a new terminal). Details and the optional own-voice and photo steps are in `demo/README.md`.

If anything fails, paste this to Claude Code: "Run `python demo/run_demo.py` in this repo, fix whatever stops it without faking any Sarvam output, and commit the fix."

---

The original build prompt is kept below for reference.

# Make the Arzi demo video with Claude Code (about 90 seconds)

This builds the demo video automatically on your laptop: a script opens Arzi in Chrome, "speaks" each request into the mic from a WAV file, records the screen, saves Arzi's spoken replies, and joins everything into an MP4 with captions.

## Before you start

1. `git pull` in your `arzi` folder.
2. Your Sarvam key is already in `.env`.
3. Install ffmpeg (Windows: `winget install Gyan.FFmpeg`, then open a new terminal).
4. Voice for the requests, pick one:
   - Best: record your own voice on your phone saying the 4 lines in `demo/lines.md` (created by the script), save them as `demo/audio/01.wav` to `04.wav`. Judges like a real voice.
   - Fast: let the script make them with Bulbul. The video then shows a caption "Request voiced by Bulbul" so it's honest.

## Prompt to paste into Claude Code

Build a script that makes a demo video of Arzi. Work in a new folder `demo/`. Don't change app code except where noted. Never print or log the Sarvam key.

1. `demo/lines.md` and `demo/scenes.json`: 4 scenes, each with a spoken request, its language and a caption:
   - mr-IN: "मला मतदार ओळखपत्रावरचा पत्ता बदलायचा आहे, आम्ही पुण्याला शिफ्ट झालो." Caption: "Voter ID address change, asked in Marathi"
   - hi-IN: "पैन कार्ड में जन्मतिथि गलत है, सुधार कैसे करूं?" Caption: "PAN correction, asked in Hindi"
   - mr-IN: "माझा आधार नंबर 1234 5678 9012 आहे, आजीसाठी आयुष्मान कार्ड हवे आहे." Caption: "Arzi removes the Aadhaar number and never asks for it"
   - photo scene: upload `demo/notice.jpg` (any printed notice; I'll provide it) through the photo button. Caption: "Photo of a notice, explained by Sarvam Vision"
2. `demo/make_audio.py`: if `demo/audio/NN.wav` is missing for a speech scene, generate it with Bulbul (`text_to_speech.convert`, the scene's language, 16 kHz mono WAV) and mark that scene `"voiced_by_bulbul": true`.
3. `demo/record.py` with Playwright (Python, Chromium):
   - Start the app (`uvicorn app.main:app --port 8000`) as a subprocess and wait for `/health`.
   - For each speech scene, launch Chromium with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream --use-file-for-fake-audio-capture=<that scene's wav>` and `record_video_dir="demo/raw"`, size 1280x720.
   - Open http://localhost:8000, set the language picker, click the mic, wait for the WAV length plus 0.5 s, click again to stop.
   - Wait for the reply card. Save the `/api/talk` JSON response (use `page.expect_response`) and write `audio_b64` to `demo/replies/NN.wav`. Then scroll the steps and open the draft form link in the same tab for 4 seconds, then go back.
   - Photo scene: use `set_input_files` on the photo input with `demo/notice.jpg`, wait for the reply.
   - Write `demo/timeline.json` with when each request started and when each reply arrived (seconds from the start of that scene's video).
4. `demo/stitch.py` with ffmpeg:
   - Title card 3 s: "Arzi (अर्जी): government paperwork by voice, in Marathi and Hindi. Built on Sarvam AI." End card 4 s: "Saaras · Sarvam 105B · Bulbul · Document AI · github.com/Gaikarak/Arzi".
   - For each scene: the screen video, with the request WAV mixed in at its start time and the reply WAV at its reply time. Trim dead time so the whole video is 80 to 100 seconds.
   - Burn captions (scene caption at the bottom; add "Request voiced by Bulbul" when that flag is set). Use a font that renders Devanagari (Noto Sans Devanagari; download it into `demo/fonts/` if needed).
   - Output `demo/arzi-demo.mp4` (H.264, AAC, 1280x720).
5. `demo/README.md` with the run order: `python demo/make_audio.py`, `python demo/record.py`, `python demo/stitch.py`.
6. Add `demo/raw/`, `demo/replies/`, `demo/audio/` and `demo/*.mp4` to `.gitignore` (videos and voice clips stay off GitHub). Commit the scripts: "Add demo video scripts".

Run all three steps and tell me the final video length and where the MP4 is. If any step fails, fix it and rerun.

## Upload and share

1. Watch `demo/arzi-demo.mp4` once.
2. Upload to YouTube as **Unlisted** (studio.youtube.com, Create, Upload videos), title "Arzi: government paperwork by voice (Sarvam Year-End Hackathon)". Copy the link.
3. Tell me the link. I'll add it as the Demo video in your next leaderboard update (Building, 15 points), and the clip can also go on X as a post.
