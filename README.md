<img src="app/static/logo.svg" width="72" alt="Arzi logo: a sheet of paper that is also a speech bubble">

# Arzi (अर्जी)

![tests](https://github.com/Gaikarak/Arzi/actions/workflows/tests.yml/badge.svg)

**The office work you keep putting off, started in one minute.**

A pension that stopped. A name missing from the ration card. A complaint nobody answered. People leave these for months, because the form is in a language they don't read well and the first step isn't clear.

With Arzi (the word means "application") you say what is wrong, in any of 22 Indian languages or English. It gives you one small step for today, writes the application in the language the office works in, and shows you every line in your own language before you sign. Then it counts the office's days, and writes the next letter if the office doesn't answer.

**Or just call.** On the **Sahayak Line** a person talks to a live voice agent, as on the phone. It answers from the same official facts, asks what is missing, and when the call ends their own words become the letter. Nobody has to read a screen, fill a form or type.

Built for the Sarvam Year-End Hackathon, track **Stop Procrastinating**.

https://github.com/user-attachments/assets/fcf0f3ac-f224-4fc9-bbdf-2f2b3bafe1bb

**The demo video** (4 minutes, with sound and captions). The first part is one real take of the running app, with live Sarvam calls. The second part shows the helper's screens with the app's ready-made examples, and says so.

**The newest film** (5½ minutes) adds the live voice call, the choice of two languages and a video given a Hindi voice: [app/static/demo.mp4](app/static/demo.mp4). The call and the voice are real results from 26 December, shown again, and the captions say so.

[Try it in one minute](#try-it-in-one-minute) · [The main job](#the-main-job) · [How to use it](#how-to-use-it) · [What it can do](#what-it-can-do) · [Sarvam products](#sarvam-products-used) · [How it works](#how-it-works) · [Results](#how-well-it-works) · [Run it](#run-it) · [Code](#where-things-are) · [As a public service](#from-here-to-a-public-service) · [Limits](#limits)

## Try it in one minute

Open the live app given with our hackathon entry, or [run it](#run-it) on your computer. There is no account to make. The examples below open at once, need no key and use no credits, and nothing is sent to any office. Choose **English** at the top right first.

1. **See the point of Arzi.** On the first screen press **Open an example**, then **What the office answered**. A person asked an office three questions. Arzi shows the days left to answer, marks two questions as not answered, and has the next letter ready: press **Read the letter**.
2. **See the two copies.** Go back to the first screen, press **Open an example** and choose the widow pension. The letter is in Hindi for the office and in Punjabi for the person, line by line. Touch a line to light up its twin. **How Arzi did this**, at the bottom, lists the Sarvam models that made it and how long each took.
3. **See it help many people.** Press **Open an example**, then **Show an example day**: six invented people, with those who need something today first.

**Then try your own words.** On the live app choose a state under **Where is the office?**, press the yellow button and speak, or press **Type instead** and write "The street light near our house has not worked for two months". The letter arrives in that state's office language, with your copy in English beside it.

## The main job

Arzi takes away the reasons for putting office work off, from the first sentence to the office's answer:

| Why people put it off | What Arzi does |
|---|---|
| "I don't know where to start" | Turns one spoken sentence into short steps, with the first one for today |
| "It's too much for now" | *Make it smaller* splits a step into two or three of about five minutes each |
| "I can't write it in their language" | Writes the letter in the office's language, with the same letter in yours beside it |
| "I'll do it later" | Asks when. "Tomorrow at ten" is enough. The reminder rings while Arzi is open, and one press puts it in your calendar |
| "I won't understand the officer" | Translates between the two of you at the counter |
| "I submitted it, and nothing happened" | Counts the days the office has, checks its reply against what you asked, and writes the reminder or the appeal |

It is for anyone who has to deal with an office in a language that isn't their own, and for the neighbour, shopkeeper or volunteer who fills in forms for many people.

## How to use it

| | |
|---|---|
| ![The first screen: say it in English, submit it in Marathi](docs/start.jpg) | **1. Say it.** Press the yellow button and speak, type, or photograph any paper from an office. The two boxes above the button are the two languages: the one you speak, and the one the office gets. Choose the office's state and its usual language is filled in; you can pick another. |
| ![The Marathi letter beside the same letter in Tamil, with one pair of lines lit up](docs/letter.jpg) | **2. Check it.** The office's copy is on the left and yours is on the right. Touch a line to see its twin. Say your name, address and whatever else is still empty in one go, and both copies fill in. Then print, sign and submit. |
| ![The office's reply: one request answered, two not answered](docs/reply.jpg) | **3. Let it watch the office.** Press "I submitted it". Arzi counts the days. Photograph the reply, and it shows what was answered, what was left out, and the next letter. |
| ![The counter: Marathi for the officer, Tamil for the person](docs/counter.jpg) | **4. Take it to the counter.** Put the phone between you and the officer. Each of you speaks your own language, or taps a ready sentence. |
| ![Scanning a sample bill: four corners on the edges of the paper](docs/scan.jpg) | **5. Attach the papers.** Photograph each paper the office asks for. Arzi makes one PDF with the letter in front. |
| ![A helper's list: five people need something today](docs/list.jpg) | **6. Help other people.** Put a name on each person's papers. The list shows who needs something today. |

**To look around without a key or any cost:** press *Open an example* on the first screen, or open *My paperwork* and press *Show an example day*.

## What it can do

**On a call: the Sahayak Line**
- **A live conversation.** Open **Call Arzi**, press the button and talk. The agent, built on Sarvam's Samvaad, listens, asks one thing at a time and answers aloud. Both sides also appear as text.
- **The call becomes the letter.** In a real test call on 26 December, with a synthetic caller, a complaint told in Hindi became a letter in Tamil for the Chennai Corporation, with the Hindi copy beside it, 5 seconds after the call.
- **Safe by design.** The agent is told never to ask for ID numbers or an OTP, and long numbers are hidden in the text. A forgotten call ends by itself after 10 minutes.
- **Today it runs in the browser**, on a phone or a laptop. A phone number that any basic phone can dial is the next step, not something it has now.

**The letter**
- **Two linked copies.** The office's copy and yours sit side by side, line by line. Change either one, by voice or by typing, and both change.
- **Nothing invented.** Every sentence of a letter is checked against what you said. What you didn't say stays an empty space to fill in.
- **All the details in one go.** Arzi lists what the letter still needs. Say it once, up to 28 seconds, and each detail goes to its place in both copies. A detail you didn't say stays empty.
- **A photo of any paper.** Arzi first sees what kind of paper it is. For a notice, a bill or a refusal it says who it is from and by when to answer, and writes the reply that fits. For a form it lists what to write in each box. An identity paper is not needed, so it is not kept. No photo is.
- **Any request to an office.** It knows the official steps for fourteen kinds of work: voter ID address, PAN correction, Ayushman card, ration card, income certificate, domicile certificate, construction worker registration, old-age, widow and disability pension, provident fund, PM-KISAN, birth and death certificates, information requests (RTI), complaints about an office, and bank complaints.
- **Work it doesn't know.** An agent looks for the steps on government websites only. A step is shown only with the government page it came from, and marked as found just now. If the office publishes its own format, the letter includes what that format asks for, and links to it. If the agent finds nothing sure, Arzi says no more than it knows and writes a plain application.

**After you submit**
- **The office's clock.** Arzi counts the days the rules give the office. When they are over, or you are refused, it writes the reminder, the first appeal or the complaint to the next authority.
- **The receipt.** Photograph it or choose its PDF, and Arzi fills in its number and date for you to check.
- **What the office answered.** Photograph the reply. Arzi marks each request as answered or not, and writes the next letter about what was left out.
- **Small steps and reminders.** "Tomorrow at ten" is enough. Steps can be made smaller, and reminders ring.

**At the office**
- **At the counter.** Arzi shows and says what each of you says in the other's language. What the officer tells you to do becomes your next steps, with a reminder. The conversation is not kept.
- **Scan and submit.** Arzi straightens and whitens each photo, refuses a blurred one, and makes one PDF. The scans stay on the device; the server never gets them.

**For everyone**
- **Hear a video in your language.** Offices explain schemes in videos, often in a language the person does not speak. Add one of up to a minute, choose from 12 languages, and it comes back in that language, in the speaker's own voice, to watch, save or send. Arzi reads its length first, so nothing too long or without sound is sent, and it does not keep the video.
- **One person helping many.** Arzi sorts the list by who needs something today: a visit, a late office, an unanswered request. Give the papers to their own phone with a code that works once, or print a slip in their language that says when to come back.
- **Bigger and simpler.** One press makes the words and buttons large, for older people.
- **No ID numbers.** Aadhaar, PAN and voter ID numbers are removed before a language model sees the text.
- **A laptop app** (`desktop/`). Ctrl+Shift+Space opens Arzi from any program and starts listening. It lives beside the clock and rings after its window is closed.

## Sarvam products used

| Product | What it does here | Code |
|---|---|---|
| Saaras (realtime and file) | Live words while you speak, and the whole recording if the live line drops | [`live.py`](app/live.py) |
| Sarvam 105B | Understands the request, the steps, the letter's facts and changes to it, and what is said across the counter | [`agent.py`](app/agent.py), [`letter.py`](app/letter.py), [`counter.py`](app/counter.py) |
| Dictate | One recording fills every empty place in the letter, as a form | [`details.py`](app/details.py) |
| Prism | Quick yes/no decisions: which office suits the letter, and whether each sentence and each detail is supported by what was said | [`agent.py`](app/agent.py), [`letter.py`](app/letter.py), [`details.py`](app/details.py) |
| Mayura / Sarvam Translate | The second copy, and the app's own words in 22 languages | [`translate.py`](app/translate.py) |
| Bulbul | Reads the answer and either copy aloud, in 11 languages | [`main.py`](app/main.py) |
| Document AI | Reads photographed notices and the office's replies | [`notice.py`](app/notice.py), [`came.py`](app/came.py) |
| Token Factory (Gemma 4) | Looks at a photo and says what kind of paper it is, the boxes of a form, and the number on a receipt | [`paper.py`](app/paper.py) |
| Managed Agents | Searches government websites for work Arzi has no steps for, and for the office's own format | [`finder.py`](app/finder.py), [`tools/agent.py`](tools/agent.py) |
| **Content Studio** (Dubbing, instant voice cloning) | **Hear a video in your language**: a person adds a short video from an office and gets it back in one of 12 languages, in the speaker's own voice. [More below](#content-studio-in-arzi) | [`content_studio.py`](app/content_studio.py), [`video.py`](app/video.py) |
| Samvaad | The Sahayak Line on `/line`: a live voice call with an agent that knows Arzi's facts. The caller's words become the letter | [`samvaad_proxy.py`](app/samvaad_proxy.py) |

Dictate, the photo model and the agent are the newest parts. On 26 December each was tried a few times with real calls, on a synthetic recording and sample papers: Dictate filled the letter, the photo model told a notice, bill, form, receipt and refusal apart, and the agent found the steps and form for a caste certificate on a government website in about 20 seconds. That shows that they work, not how often they are right. The video screen was tried once with a real 13-second English video: it came back in Hindi in about a minute and a half, with the meaning right. The film speaks English and 11 Indian languages; their words and timing were checked by machine, not yet by native speakers. The agent needs `ARZI_AGENT_ID`; without it Arzi writes a plain application.

Except for the live microphone and the voice line, every call goes through one file, [`sarvam_client.py`](app/sarvam_client.py), which also counts what it costs.

### Content Studio in Arzi

Offices explain schemes in videos, and someone who doesn't speak that language puts the work off. On the first screen, **Hear a video in your language** takes an MP4 of up to a minute and gives it back in the language the person chooses.

| Step | Call to Content Studio | Code |
|---|---|---|
| Ask for a dub that keeps the speaker's voice | `client.dubbing.create(…, voice_cloning=True)` | [`content_studio.send`](app/content_studio.py) |
| Send the video, then start | `client.dubbing.upload`, `client.dubbing.start` | [`content_studio.send`](app/content_studio.py) |
| Show how far it is | `client.dubbing.get_live_status` | [`content_studio.look`](app/content_studio.py) |
| Play, save or send the finished video | `client.dubbing.get_export_status` | [`content_studio.look`](app/content_studio.py), [`video.fetch`](app/video.py) |

The page calls these through `/api/video` ([`main.py`](app/main.py), [`video.js`](app/static/video.js)), and [`tests/test_video.py`](tests/test_video.py) checks them. The page tells the person that a machine made the voice, and to check dates and amounts with the office.

The film "How to use Arzi" on the first page was dubbed the same way into 11 Indian languages, from Bulbul's English ([`tools/howto.py`](tools/howto.py)).

## How it works

```
 speech ──> Saaras live ─┐
 typing ─────────────────┼─> ID numbers removed ──> Sarvam 105B: what is this about?
 photo ──> which paper? ─┘                                   │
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

One request, from start to finish:

1. **Heard.** Speech becomes text while you are still speaking. ID numbers and hidden instructions are taken out first (`guardrails.py`).
2. **Understood.** Sarvam 105B decides which kind of work it is, or whether it belongs to work you already started (`agent.py`).
3. **Two things at once.** The steps come from the official facts in `kb/services.json`, each with its source page, or from a government page that the agent just opened (`finder.py`). The letter takes its facts only from your words, and Prism checks every one (`letter.py`).
4. **Two languages.** Legal sentences are not left to a translator: they are fixed per language. The rest is translated and checked by translating it back, and a line that may differ is marked for you to read (`translate.py`).
5. **Shown as it is made.** The answer streams to the page. Arzi has understood the request in about 2 seconds, and the whole letter is ready in about 5.
6. **Watched.** After you submit, `clock.py` knows how long the office has and which letter comes next.

The server is Python (FastAPI) with one SQLite file. The page is plain JavaScript, with no framework and no build step.

## How well it works

Measured with real Sarvam calls; run them yourself with the commands below.

| Check | Result |
|---|---|
| Invented sentences caught in letters (`eval.letters`) | 38 of 38, with no true sentence flagged |
| The right office suggested (`eval.offices`) | 40 of 40 |
| Requests in 23 languages sorted correctly (`eval.run_eval`), 27 December 2026 | 144 of 145 |
| Photos of papers recognised: licence, voter ID, passport, vehicle papers, ration card, certificates, traffic fine, tax bill, form, refusal, receipt, land notice (samples drawn for the test, 27 December 2026) | 14 of 14 |
| Wrong translations caught (`eval.translation`) | 11 of 11 |
| Requests marked answered or not answered correctly (`eval.answers`) | 56 of 57 |
| Spoken words that keep their day, paper and place in English (`eval.spoken`) | 13 of 14; a translator alone 8 of 14 |
| Questions of an information request kept or stopped correctly (`eval.questions`) | 23 of 23 |

These are small sets written for this project, not an independent benchmark. The others were measured before the five newest kinds of work and the tools named above were added.

### When many people ask at once

`python -m eval.load` starts Arzi with a pretend Sarvam that answers about as fast as the real one and refuses requests at the limits of Sarvam's pay-as-you-go plan, so it costs nothing. Measured on a laptop on 27 December 2026:

| At the same moment | Letters written properly | 19 of 20 had theirs after |
|---|---|---|
| 20 people | 20 of 20 | 5 seconds |
| 50 people | 50 of 50 | 3 minutes |

Sarvam's requests per minute set the pace, not Arzi's server. When they are used up, letters wait their turn, and the page may be closed meanwhile. Searches of government websites have their own 16 places: with 20 of them running, a new person's letter still comes in 5 seconds.

## Run it

You need Python 3.13 and a [Sarvam API key](https://indus.sarvam.ai/key-management). Without a key Arzi still starts, in offline mode: the examples, the scanner and the ready sentences at the counter all work, and a typed request gets the official facts as they are written.

**Windows (PowerShell)**

```powershell
git clone https://github.com/Gaikarak/Arzi.git
cd Arzi
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app
```

**Mac or Linux**

```bash
git clone https://github.com/Gaikarak/Arzi.git
cd Arzi
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app
```

Put your key in `.env` after `SARVAM_API_KEY=`, start it again, and open **http://localhost:8000** in Chrome or Edge. The microphone works on `localhost` or over HTTPS.

**Try this first:** press the yellow button and say *"The street light near our house has not worked for two months"* in your language. Then say your name and address, and watch both copies fill in.

### Settings

All are in `.env`, and only the key is needed.

| Name | What it does | If left alone |
|---|---|---|
| `SARVAM_API_KEY` | Your Sarvam key. It stays on the server | offline mode |
| `ARZI_AGENT_ID` | The agent that searches government websites. `python -m tools.agent` makes it and prints this line | no search |
| `ARZI_FINDS_PER_DAY` | How often the agent may search each day. All days here are India's | 40 |
| `ARZI_CALLS_PER_DAY` | How many Sahayak Line calls may start each day (a call costs ₹3.50 a minute) | 8 |
| `ARZI_DUBS_PER_DAY` | How many videos may get a new voice each day, for everyone together. 0 hides the screen | 4 |
| `ARZI_DUB_MINUTES` | Minutes of video in any 90 days. Keep it under the free minutes of your Sarvam account: longer use is paid and is not part of the daily limit below | 15 |
| `ARZI_DAILY_RUPEES` | Sarvam spending stops here each day | 250 |
| `ARZI_PER_MINUTE` | Costly requests one person may make each minute. Everyone on one network together may make six times as many | 40 |
| `ARZI_KEEP_DAYS` | Paperwork is deleted after this many days without use | 90 |
| `ARZI_DB` | Where paperwork is saved | `data/arzi.db` |
| `SAMVAAD_ORG_ID`, `SAMVAAD_WORKSPACE_ID`, `SAMVAAD_APP_ID` | Switch on the Sahayak Line | the line stays hidden |

[`.env.example`](.env.example) lists the rest.

### Tests

Inside the same environment (`.venv\Scripts\activate`, or `source .venv/bin/activate`):

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest -q                 # offline, free: the server and every page in a real browser
python -m eval.run_eval   # with a key this makes real calls
```

The other measurements are `eval.letters`, `eval.offices`, `eval.translation`, `eval.answers`, `eval.spoken` and `eval.questions`. They need the key. GitHub runs the offline tests, the laptop app's tests and the server image on every push.

### The laptop app

It needs Node 24 and the Python setup above.

```bash
cd desktop
npm install
npm start
```

### Put it online

The `Dockerfile` runs anywhere that gives a container a port and a disk. On Railway: create a project from this repository, add a volume at `/data`, set `SARVAM_API_KEY`, set the health check to `/health`, and generate a domain.

## Where things are

```
app/                 the server
  main.py            the pages, the API they use, and what guards both
  agent.py           one request from start to finish
  letter.py          the letter in two languages, line for line
  translate.py       both languages, checked by translating back
  clock.py           how long the office has, and the next letter
  details.py         what the letter still needs, said in one go
  paper.py           a photo of any paper: what kind is it?
  notice.py          a photo of a notice: who, what, by when
  finder.py          the agent that looks for steps on government websites
  came.py            the office's answer, compared with what was asked
  counter.py         the person and the officer, one phone
  helper.py          many people's papers: who needs something today
  jobs.py            goes on writing when the phone loses its connection
  live.py            words that appear while you speak
  video.py           a short video, back in the person's language
  content_studio.py  Sarvam Content Studio: dubbing that keeps the speaker's voice
  guardrails.py      ID numbers and hidden instructions
  sarvam_client.py   the calls to Sarvam, and what they cost
  store.py           saved paperwork, in one SQLite file
  limits.py          limits per visitor and per day
  kb.py, lang.py, reminders.py, samvaad_proxy.py, config.py
app/static/          the page
  talk.js            the first screen          sheet.js    the two copies
  clock.js           my paperwork              counter.js  at the counter
  scan.js            scanning, on the device   people.js   whose papers, and handing them over
  video.js           hear a video in your language
kb/                  official facts with their sources, offices, fixed sentences in every language
desktop/             the laptop app (Electron)
eval/                the measurements above
tests/               offline tests
tools/, scripts/     fill kb/, set up the agent, cut the short film, and write the Sahayak Line's instructions
samvaad/             those instructions
demo/                makes the demo video: python demo/run_demo.py
art/                 the four landscapes, modelled in code for Blender
docs/                the pictures on this page
```

The page talks to the server at `/api/ask` (say or type a request), `/api/notice` (a photo), `/api/live` (the live microphone), `/api/cases/…` (one piece of paperwork: its letter, steps, counter, reply and reminder) and `/health`.

## Privacy

- There are no accounts. A browser is known by a random secret, and the server saves only its hash.
- Sarvam hears your voice and reads your photo as they are. This holds for an identity paper photographed by mistake too: it is looked at once to see what it is, and nothing from it is saved. ID numbers are taken out of the words that come back, before those are saved or sent to a language model.
- Photos of papers, receipts and replies, sound, and what is said at the counter are not kept. Scans never leave the device.
- Paperwork is deleted after 90 days without use, or at once with *Delete everything*.

## From here to a public service

Arzi works today and anyone with the link can use it. It has no government partnership yet. This is what we would do to run it as a public service:

| Step | What it takes | How we would know it works |
|---|---|---|
| **1. Pilot** | One Common Service Centre or ward office, two languages, one trained helper | Letters finished, days saved, letters sent back by the office |
| **2. A number to dial** | The Sahayak Line on a phone number, for people without a smartphone | Calls that end in a letter |
| **3. State by state** | Officers check each state's steps, time limits and formats, and native speakers check the wording. A service is one entry with its sources in `kb/services.json`, so a new state means checked facts, not a new app | Every step has an official source and a date on which it was checked |
| **4. Many people at once** | A shared database such as PostgreSQL in place of the one SQLite file, several servers, and a larger Sarvam quota: today the quota sets the pace, not the server | The load test above, with thousands instead of 50 |
| **5. Trust** | An independent security review, a review under the Digital Personal Data Protection Act, 2023, and an accessibility check | Published results |
| **6. A direct link** | With permission, official grievance portals, so that a letter can be sent and followed from one place. The person still checks and sends it | Answers received within the office's own time limit |

What is already in place for that: every letter's sentences are checked against the person's words, ID numbers are removed before a language model sees them, scans stay on the device, paperwork deletes itself, spending has a daily limit, and every push is tested.

## Limits

- Arzi never submits anything. You check, sign and submit.
- Ration card, income and domicile certificates and the construction worker's form follow Maharashtra's rules only. The other kinds apply across India, though states add their own rules, such as a higher pension.
- Steps that the agent finds can be incomplete or out of date. Check them with the office.
- The app's words and legal sentences in most languages were written with AI help, and some by machine translation; those are marked in the app. Native speakers have not checked them all yet.
- What an officer says is translated by a machine. Ask for anything important in writing.
- Sarvam hears, translates and reads papers in all 22 Indian languages and English. Bulbul speaks 11 of them; the others are shown as text.
- Sarvam's chat model is made for 10 Indian languages and English. In ten smaller languages, such as Santali or Bodo, your words are first put into English by Sarvam Translate, and the letters there have been tested less.
- An Aadhaar number is recognised in digits, or read out digit by digit in any of the languages. Read out in pairs ("twenty-three forty-five") it can be missed.
