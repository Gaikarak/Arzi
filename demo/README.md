# Arzi demo video, in one command

The first film is one real take of the running app: every answer in it is a live call to Sarvam (Saaras, Sarvam 105B, Prism, Translate, Bulbul, Document AI). The second film shows the helper's list, the office's answer, the slip, the scanner and the counter from the saved examples. Its page says so, and it calls nothing. The third shows a voice call, the two-language choice and a video with a new voice. The call and the voice are real results from 26 December, kept and shown again, and the captions say so. The narrator and the person speaking are Bulbul voices, the notice is a sample and says so, and the laptop app at the end is shown in still pictures.

## Once
```
pip install -r requirements.txt playwright
python -m playwright install chromium
winget install Gyan.FFmpeg        # then open a new terminal
```
Your `SARVAM_API_KEY` must be in `.env` (the app's own config).

## Run
```
python demo/run_demo.py
```
Output: `demo/arzi-demo.mp4`, about five and a half minutes, or four without the saved call and voice. Watch it once before you post it.

Steps it runs: `make_audio.py` (voices every line), `record.py` (starts the app, plays the spoken lines into Chromium's microphone and films the page), `record_more.py` (films the second part with Sarvam blocked), `record_new.py` (films the third part, also with Sarvam blocked; it is left out unless the saved call and voice are in `demo/work`), `stitch.py` (title, captions, sound, end card). If port 8000 is taken, set `DEMO_PORT` to another one.

The recorder stops, instead of filming something untrue, if the Aadhaar number is still on the screen or the request was not taken as a complaint.

## Optional
- **Your own voice:** every line and its number is in `demo/scenes.json`. Save a recording as `demo/audio/01.wav` and so on (16-bit WAV) and it is used in place of Bulbul.
- **The laptop app:** save two pictures of its window as `demo/work/laptop1.png` and `demo/work/laptop2.png`. Without them that scene is left out.
