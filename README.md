<img src="app/static/logo.svg" width="72" alt="Arzi logo: a sheet of paper that is also a speech bubble">

# Arzi (अर्जी)

![tests](https://github.com/Gaikarak/Arzi/actions/workflows/tests.yml/badge.svg)

**Say it in your language. Submit it in the office's.**

*Arzi* means "application". You say what you need from a government office in any of 22 Indian languages or English. Arzi tells you what to do today, writes the application in the language the office works in, and shows you every line of it in your own language before you sign. Then it keeps the office's deadline for you, and writes the next letter if the office doesn't answer.

Built for the Sarvam Year-End Hackathon, track **Stop Procrastinating**.

## What it does

- **Two linked copies.** The office's copy and yours sit side by side, line by line. Touch a line and its twin lights up. Change either one, by voice or by typing, and both change.
- **Nothing invented.** Every sentence of a letter is checked against what you said. What you didn't say stays an empty space to fill in.
- **The office's clock.** Once you've submitted, Arzi counts the days the rules give the office. When they are over, or you are refused, it writes the reminder, the first appeal or the complaint to the next authority.
- **At the counter.** One phone between you and the officer: each of you speaks your own language, and Arzi shows and says it in the other's. What the officer tells you to do becomes your next steps, with a reminder. The conversation is not kept.
- **What the office answered.** Photograph the reply. Arzi sets it beside what you asked, marks each request as answered or not, and writes the next letter about what was left out.
- **A photo of a notice.** Arzi reads it, says who it is from and by when to answer, and writes your reply. The photo is not kept.
- **One person helping many.** Put a name on each person's papers, and Arzi sorts the list by who needs something today: a visit, a late office, an unanswered request. Give the papers to their own phone with a code that works once, or print a slip in their language that says when to come back.
- **Scan and submit.** Photograph each paper the office asks for. Arzi straightens and whitens it, refuses a blurred one, and makes one PDF with the letter in front. The scans stay on the device; the server never gets them.
- **Bigger and simpler.** One press makes the words and buttons large, for older people.
- **Examples to open.** Six finished results open at once, without using any credit.
- **Small steps and reminders.** "Tomorrow at ten" is enough. Steps can be made smaller, and reminders ring.
- **No ID numbers.** Aadhaar, PAN and voter ID numbers are removed before a language model sees the text.
- **A laptop app** (`desktop/`): Ctrl+Shift+Space opens Arzi from any program and starts listening; it lives beside the clock and rings after its window is closed.

## Sarvam products used

| Product | What it does here |
|---|---|
| Saaras (realtime and file) | Live words while you speak, and the whole recording if the live line drops |
| Sarvam 105B | Understands the request, the steps, the letter's facts and changes to it, and what is said across the counter |
| Prism | Quick yes/no decisions: which service, and whether each sentence is supported by what was said |
| Mayura / Sarvam Translate | The second copy, and the app's own words in 22 languages |
| Bulbul | Reads the answer and either copy aloud, in 11 languages |
| Document AI | Reads photographed notices and the office's replies |
| Samvaad | The Sahayak Line on `/line`: a live voice call. Built, not switched on yet |

## How it works

```
 speech ──> Saaras live ─┐
 typing ─────────────────┼─> ID numbers removed ──> Prism + 105B: what is this about?
 photo ──> Document AI ──┘                                   │
                                    ┌────────────────────────┴───────────────┐
                             official facts (kb/)                      facts of the letter
                             steps, documents, days                    checked by Prism against
                                    │                                  the person's own words
                                    ▼                                        ▼
                         answer, spoken by Bulbul                 fixed legal sentences + facts
                                                                  in the office's language and yours
                                                                             │
                                        submitted ──> the office's clock ──> the next letter
```

The answer streams to the page as it is made. Arzi has understood the request in about 2 seconds and the whole letter is ready in about 5. Legal sentences are not left to a translator: they are fixed per language, and machine translations of the rest are checked by translating them back.

## How well it works

Measured with real Sarvam calls; run them yourself with the commands below.

| Check | Result |
|---|---|
| Invented sentences caught in letters (`eval.letters`) | 38 of 38, with no true sentence flagged |
| The right office suggested (`eval.offices`) | 40 of 40 |
| Requests in 23 languages sorted correctly (`eval.run_eval`) | 134 of 135 |
| Wrong translations caught (`eval.translation`) | 11 of 11 |
| Requests marked answered or not answered correctly (`eval.answers`) | 56 of 57 |
| Spoken words that keep their day, paper and place in English (`eval.spoken`) | 13 of 14; a translator alone 8 of 14 |
| Questions of an information request kept or stopped correctly (`eval.questions`) | 23 of 23 |

These are small sets written for this project, not an independent benchmark.

## Limits

- Arzi never submits anything. You check, sign and submit.
- Voter ID, PAN, Ayushman card, information requests (RTI), complaints and bank complaints apply across India. Ration card, income and domicile certificates follow Maharashtra's rules only.
- The app's words and legal sentences in most languages were written with AI help, and some by machine translation; those are marked in the app. Native speakers have not checked them all yet.
- What an officer says is translated by a machine. Ask for anything important in writing.
- Bulbul speaks 11 of the 23 languages; the others are shown as text.
- An Aadhaar number is recognised in digits, or read out digit by digit in any of the languages. Read out in pairs ("twenty-three forty-five") it can be missed.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # put your Sarvam API key in it
uvicorn app.main:app --reload   # open http://localhost:8000
```

Without a key it runs in offline mode: typed requests get the official facts as they are written.

```bash
pip install -r requirements-dev.txt && python -m playwright install chromium
pytest -q                       # offline tests, including every page in a browser
python -m eval.run_eval         # and eval.letters, eval.offices, eval.translation, eval.answers, eval.spoken, eval.questions (these use the key)
```

The laptop app: `cd desktop && npm install && npm start`.

## Put it online

The `Dockerfile` runs anywhere that gives a container a port and a disk. On Railway: create a project from this repository, add a volume at `/data`, set `SARVAM_API_KEY`, set the health check to `/health`, and generate a domain. Arzi stops spending Sarvam credit at `ARZI_DAILY_RUPEES` a day. `.env.example` lists the other settings.

## Where things are

```
app/          FastAPI server: agent, letter, clock, notice, translate, guardrails, limits
app/static/   the page, without a framework or a build step
kb/           official facts and their sources, offices, phrases in every language
desktop/      the laptop app (Electron)
eval/         the measurements above
samvaad/      instructions for the Sahayak Line's agent
demo/         makes the demo video
art/          the four landscapes, modelled in code for Blender
tests/        offline tests
```
