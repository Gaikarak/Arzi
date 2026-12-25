# Arzi demo video, in one command

Every answer in the video is a real call to Sarvam (Saaras, Sarvam 105B, Bulbul, Document AI) made by the running app. Nothing is edited in.

## Once
```
pip install -r requirements.txt playwright
python -m playwright install chromium
winget install Gyan.FFmpeg        # then open a new terminal
```
Your `SARVAM_API_KEY` must be in `.env` (the app's own config).

## Optional, makes it better
- **Your own voice:** record each line in `demo/lines.md` (made on the first run) and save as `demo/audio/01.wav`, `02.wav`, `03.wav` (16-bit WAV). Without them, Bulbul voices the request and the caption says so.
- **Photo scene:** put a photo of a real notice or letter at `demo/notice.jpg`. Without it, that scene is skipped.

## Run
```
python demo/run_demo.py
```
Output: `demo/arzi-demo.mp4` (1280x720). What Arzi heard and replied for each scene is in `demo/work/timeline.json`; watch the video once before you post it.

Steps it runs: `make_audio.py` (request clips), `record.py` (starts the app, plays each clip into Chromium's microphone, saves Arzi's spoken reply), `stitch.py` (title card, scenes with captions and both voices, end card).

Scenes and captions are in `demo/scenes.json`.
