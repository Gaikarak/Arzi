# Build plan for Claude Code: Arzi Sahayak Line

Arzi Sahayak Line lets people talk to Arzi by voice in Marathi or Hindi, like a phone call, powered by Samvaad (Sarvam Voice Agents). The demo runs as a web call page, so no phone number is needed.

Paste the prompt below into Claude Code, opened in your local `arzi` folder after `git pull`. Do one part per day and commit at the end of each day (Dec 26, 27, 28, 29) so the build streak keeps counting.

Keys live only in `.env` (already git-ignored). Never paste a key into code, a commit, an issue or a chat.

```
# .env (local only)
SARVAM_API_KEY=...          # already there
SAMVAAD_API_KEY=...         # if Samvaad gave you a separate key; else reuse SARVAM_API_KEY
SAMVAAD_ORG_ID=...
SAMVAAD_WORKSPACE_ID=...
SAMVAAD_APP_ID=...          # the Arzi Sahayak agent you create in Samvaad
```

A real phone number on Samvaad costs money (from about Rs 3 a minute plus the number). Don't buy one unless you decide to; the web call page is enough for the demo.

---

## Prompt to paste into Claude Code

You are working in the Arzi repo (FastAPI app in `app/`, service facts in `kb/services.json`, offline tests in `tests/`, CI in `.github/workflows/tests.yml`). Read README.md and app/*.py first. Keep every existing test passing and keep offline mode working when keys are missing. Read keys only from environment variables listed in `.env.example`; add any new names there with empty values. Never print or log key values. Build only the Arzi Sahayak Line described here.

### Part 1 (Dec 26): Agent instructions and the key proxy

1. Write `scripts/samvaad_prompt.py` that turns `kb/services.json` into the Samvaad agent's instructions: speak Marathi or Hindi to match the caller, answer only from these facts, name the official source, never ask for Aadhaar, PAN or voter ID numbers, say "not yet verified" for items under to_verify, and give each service's escalation line when unsure. Save the output to `samvaad/agent_prompt.md` so I can paste it into the Samvaad dashboard.
2. In the Samvaad dashboard (I do this by hand): create an agent "Arzi Sahayak", languages Marathi and Hindi, a Bulbul voice, and paste `samvaad/agent_prompt.md` as its instructions. I put the org, workspace and app IDs in `.env`.
3. Add a backend proxy route `/api/sarvam/...` in FastAPI (new file `app/samvaad_proxy.py`) that forwards the Web SDK's requests to Sarvam and adds the key from the environment server-side. Allow only the paths the SDK needs; never return the key to the client.
4. Tests: the prompt builder includes every service, its sources and all safety rules; the proxy adds the key server-side, rejects other paths, and never echoes the key. Mock all network calls.
5. Commit: "Add Sahayak Line agent prompt and Samvaad key proxy".

### Part 2 (Dec 27): Web call page

1. New page `app/static/line.html`, linked from the main page as "Sahayak Line", using the Samvaad Web SDK (`@sarvam/voice-agents-sdk/browser`: `ConversationAgent` + `BrowserAudioInterface`, `interaction_type: CALL`, 16000 Hz in and out). Set `apiKey: ""` and `baseUrl: "/api/sarvam/"` so the key stays on the server. Load the SDK from esm.sh or a small build step, whichever is simpler.
2. Big Call and End buttons, a state line (connecting, listening, speaking), a live transcript from `transcriptCallback`, and a mute toggle. Start the agent only from the button click.
3. Pass org, workspace and app IDs to the page from a small `/api/line-config` route that reads them from the environment (IDs only, never the key).
4. Test by hand in Chrome: a Marathi question about each of the three services, a Hindi question, and a caller who says an Aadhaar number (the agent must not repeat it or ask for it).
5. Commit: "Add Sahayak Line web call page".

### Part 3 (Dec 28): Demo-ready

1. Main page shows two entries: Ask Arzi (existing voice and photo flow) and Sahayak Line.
2. Add `eval/sahayak_cases.md`: 10 spoken test questions (Marathi and Hindi) with the expected answer points, and record pass or fail and rough reply latency from your manual calls.
3. Update README: what the Sahayak Line is and who it's for (people who can't use apps), architecture diagram, Sarvam products used (Saaras, Sarvam 105B, Bulbul, Document AI, Voice Agents), setup steps including the Samvaad IDs, safety section, and the eval table.
4. Run `pytest -q` and `python -m eval.run_eval`; fix anything red.
5. Commit: "Demo-ready: Sahayak Line, README, eval".

### Part 4 (Dec 29): Ship

1. Record the final demo video: a Sahayak Line call in Marathi, then Ask Arzi with the draft form and a photo of a notice.
2. Add the video link to README and commit.
3. Final submission per Sarvam's Discord instructions.
