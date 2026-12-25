# Build plan for Claude Code: live interpreter call + Arzi Sahayak Line

Paste the prompt below into Claude Code, opened in your local `arzi` folder. Do one part per session and commit at the end of each day (Dec 26, 27, 28, 29) so the build streak keeps counting.

Keys live only in `.env` (already git-ignored). Never paste a key into code, a commit, an issue or a chat.

```
# .env (local only)
SARVAM_API_KEY=...          # already there
SAMVAAD_API_KEY=...         # if Samvaad gave you a separate key; else reuse SARVAM_API_KEY
SAMVAAD_ORG_ID=...
SAMVAAD_WORKSPACE_ID=...
SAMVAAD_APP_ID=...          # the Arzi agent you create in Samvaad
```

---

## Prompt to paste into Claude Code

You are working in the Arzi repo (FastAPI app in `app/`, service facts in `kb/services.json`, offline tests in `tests/`, CI in `.github/workflows/tests.yml`). Read README.md and app/*.py first. Keep every existing test passing and keep offline mode working when keys are missing. Read keys only from environment variables listed in `.env.example`; add any new names there with empty values. Never print or log key values.

### Part A (Dec 26): Live interpreter call

Goal: two people at a government counter, one speaking Marathi (or Hindi), the other English (or Hindi). Each speaks in turn; Arzi shows both transcripts and speaks the translation aloud to the other person within about 2 seconds.

1. New page `app/static/interpret.html` (linked from the main page): two big buttons, one per side, each with a language picker (mr-IN, hi-IN, en-IN). Hold to talk, release to send. Show a running transcript with the original and the translation for each turn.
2. New WebSocket route `/ws/interpret` in `app/main.py` (or a new `app/interpret.py`):
   - Receive audio chunks plus `{speaker, source_lang, target_lang}`.
   - Speech to text: Sarvam streaming STT (`client.speech_to_text_streaming.connect(language_code=..., model="saaras:v3" or v4 if supported)`), check the installed sarvamai SDK for exact parameters. Fall back to batch `speech_to_text.transcribe` (saaras:v4) on release if streaming is unreliable.
   - Run `guardrails.check_input` on every transcript so ID numbers are removed before translation.
   - Translate with `client.text.translate(input=..., source_language_code=..., target_language_code=..., model=...)` (Sarvam Translate / Mayura).
   - Speak with Bulbul: `text_to_speech.convert` first (simple), then switch to `text_to_speech_streaming` if latency is over 2 seconds.
   - Send back `{original, translation, audio_b64, timings_ms}`.
3. Measure and show latency per stage (STT, translate, TTS) on the page; log them for the README.
4. Tests in `tests/test_interpret.py` with the Sarvam client mocked: language routing, ID removal before translation, and the message shape. No network in tests.
5. Commit: "Add live interpreter call (Saaras, Sarvam Translate, Bulbul)".

### Part B (Dec 27): Arzi Sahayak Line on Samvaad

Goal: people talk to Arzi by voice in Marathi or Hindi without the app's screens. Demo on the web first (no phone number needed).

1. In the Samvaad dashboard (I do this by hand): create an agent "Arzi Sahayak", languages Marathi and Hindi, voice from Bulbul.
2. Write `scripts/samvaad_prompt.py` that turns `kb/services.json` into the agent's instructions: answer only from these facts, name the official source, never ask for Aadhaar, PAN or voter ID numbers, and give the escalation line when unsure. Save the output to `samvaad/agent_prompt.md` so I can paste it into the dashboard.
3. New page `app/static/line.html` using the Samvaad Web SDK (`@sarvam/voice-agents-sdk/browser`, `ConversationAgent` + `BrowserAudioInterface`, `interaction_type: CALL`). Never put the key in the browser: set `apiKey: ""` and `baseUrl: "/api/sarvam/"`.
4. Backend proxy route `/api/sarvam/...` in FastAPI that forwards the SDK's requests to Sarvam and adds the key from the environment server-side. Restrict it to the paths the SDK needs.
5. Optional, only if time allows: a Samvaad tool or webhook that calls Arzi's `/api/text` for grounded answers (needs a public URL, so skip for the demo).
6. Tests for the prompt builder (all services and safety rules included) and the proxy (key added server-side, never returned to the client).
7. Commit: "Add Arzi Sahayak Line on Samvaad (web)".

A real phone number on Samvaad costs money (from about Rs 3 a minute plus the number). Don't buy one; I'll decide. The web version is enough for the demo.

### Part C (Dec 28): Demo-ready

1. Main page gets three entries: Ask Arzi, Interpreter call, Sahayak Line.
2. Update README: what each part does, architecture diagram, Sarvam products used (Saaras, Sarvam 105B, Bulbul, Sarvam Translate, Document AI, Voice Agents), setup steps, latency and eval table, safety section.
3. Extend `eval/` with a few interpreter cases (text in, expected language out) and record latency numbers.
4. Run `pytest -q` and `python -m eval.run_eval`; fix anything red.
5. Commit: "Demo-ready: three modes, README, eval".

### Part D (Dec 29): Ship

Record the final demo video, then commit README tweaks and the video link. Final submission per Sarvam's Discord instructions.
