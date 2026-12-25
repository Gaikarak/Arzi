<img src="app/static/logo.svg" width="72" alt="Arzi logo: a sheet of paper that is also a speech bubble">

# Arzi (अर्जी)

![tests](https://github.com/Gaikarak/arzi/actions/workflows/tests.yml/badge.svg)

A voice-first helper for government paperwork, in Marathi, Hindi and English. *Arzi* means "application" in Hindi and Marathi. Say what you need ("मला मतदार ओळखपत्रावरचा पत्ता बदलायचा आहे"), and Arzi tells you the official steps out loud, lists the documents, makes a draft application to check, and gives you a calendar reminder for the next step. Snap a photo of a notice and it explains what the notice asks you to do.

Built for the Sarvam Year-End Hackathon, track **Stop Procrastinating** (an agent that gets everyday tasks done for you).

## Sarvam products used

| Product | What it does here |
|---|---|
| Saaras v4 (speech to text) | Transcribes Marathi, Hindi and code-mixed speech (`mode=codemix`) |
| Sarvam 105B (chat) | Routes the request with a tool call and writes the answer from official facts only |
| Bulbul v4 Flash (text to speech) | Speaks the reply in the user's language |
| Sarvam Vision (Document AI parse) | Reads photos of notices and letters |
| Samvaad (Voice Agents) | *In progress:* the Sahayak Line, a live voice call on `/line`. Built and tested against a stand-in, not yet with a real agent |

## How it works

```
 voice ──> Saaras v4 ──┐
 text  ────────────────┼─> guard_in ──blocked──────────────────────────┐
 photo ─> Sarvam Vision┘   (remove Aadhaar/PAN/EPIC, injection check)   │
                              │                                          ▼
                              ▼                                     safe refusal
                 route: Sarvam 105B tool call select_service
                 (keywords when offline, last service for follow-ups)
                              │ none ──> "I can help with these 3 services" + escalation
                              ▼
                 answer from kb/services.json facts only ──> cite-or-refuse check
                              │
                              ▼
        draft application (HTML) + reminder (.ics) + guard_out ──> Bulbul v4 ──> audio
```

Safety choices:
- **Minimum data:** Aadhaar, PAN and voter ID numbers are removed before any model sees the text, and never echoed back. The user is told why.
- **Grounded answers:** the model only gets the official facts for one service, plus a list of things that are not yet verified and must not be stated as fact.
- **Cite or refuse:** only the service's own official source URLs can be cited.
- **Escalation:** every service has a human fallback (BLO, PAN facilitation centre, helpline 14555, CSC).
- **No filing:** the draft is for the user to check. Arzi never submits anything.
- **Photo text is data:** instructions found inside a photo are dropped.

## Sahayak Line (in progress)

A live voice call for people who find apps hard, on `/line`: one Call button, mute, a live transcript, in Marathi, Hindi or English.

- **Same facts:** `python -m scripts.samvaad_prompt` writes the agent's instructions from `kb/services.json` to `samvaad/agent_prompt.md`.
- **The key stays on the server:** the page asks `/api/sarvam/...`, which adds the key and returns a single-use call address, for our own agent only. At most 10 calls can start in 10 minutes, and the page ends a call after 10.
- **Privacy limit:** in a call the voice goes straight to Samvaad, so ID numbers can't be removed in code first as in Ask Arzi. The agent is instructed never to ask for or repeat them, and the page hides numbers written as digits in the transcript.

To set it up, create an agent in Samvaad with those instructions, commit a version, and put `SAMVAAD_API_KEY`, `SAMVAAD_ORG_ID`, `SAMVAAD_WORKSPACE_ID` and `SAMVAAD_APP_ID` in `.env`.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # paste your Sarvam API key from Indus
uvicorn app.main:app --reload # open http://localhost:8000
```

Without a key it runs in **offline mode**: typed text works with keyword routing and the official facts as written; voice and photos need the key.

```bash
pytest -q                     # offline tests
python -m eval.run_eval       # routing accuracy, ID removal, latency (online when the key is set)
```

Deploy: the Dockerfile runs on port 7860 for a Hugging Face Space. Add `SARVAM_API_KEY` as a Space secret.

## Services covered

| Service | Official source |
|---|---|
| Change address on voter ID (Form 8) | voterportal.eci.gov.in Form 8 guidelines |
| Correct details on PAN | incometaxindia.gov.in |
| Ayushman card (PM-JAY) | nha.gov.in PM-JAY FAQ |

Each entry in `kb/services.json` lists `to_verify` items that still need an official page before the demo.

## Project layout

```
app/
  main.py           FastAPI: /api/talk, /api/text, /api/photo, /files, mic page
  agent.py          guard -> route -> answer -> cite check -> outputs
  sarvam_client.py  Saaras, Bulbul, Sarvam 105B, Sarvam Vision
  guardrails.py     ID removal, injection check, citation filter
  kb.py             service catalog and keyword router
  lang.py           language guess and fixed UI lines
  outputs.py        draft application and .ics reminder
  samvaad_proxy.py  starts Sahayak Line calls without showing the key
  static/           Ask Arzi (index.html), Sahayak Line (line.html), the moving pattern, logo
scripts/            writes the Samvaad agent's instructions
samvaad/            those instructions, ready to paste
demo/               one-command demo video
kb/services.json    official facts, documents, escalation, sources
eval/               cases.jsonl and run_eval.py
tests/              offline tests
```
