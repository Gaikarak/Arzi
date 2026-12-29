"""Step 2c: film the voice line and the newest screens. Sarvam is blocked here, so this part costs nothing.

What Sarvam made in this part is real, but was made earlier, on 26 December 2026, and is shown again:
- the call: what the caller and the agent said, the letter that came out of it, and the caller's sound (a Bulbul voice).
  The agent's own voice was not recorded, so its answers are only seen. The captions say so.
- the dub of a video by Content Studio, with a shorter wait.
They are kept in demo/work, which is not in the repository. Without them this step is left out.
"""
from __future__ import annotations

import os
import secrets
import sqlite3
import sys
import time

from common import WORK, wav_seconds
from record import BASE, Take
from record_more import start_app   # which also takes the key away

os.environ.update(SAMVAAD_API_KEY="not-a-key", SAMVAAD_ORG_ID="film", SAMVAAD_WORKSPACE_ID="film", SAMVAAD_APP_ID="film")
CALL = [WORK / "call.db", *(WORK / f"call-{i}.wav" for i in (1, 2, 3))]
DUB = [WORK / x for x in ("dub-in.mp4", "dub-out.mp4", "dub-in.wav", "dub-out.wav")]


# The call as it went. (who, words, what it means in English, the caller's sound)
SAID = [
    ("bot", "नमस्ते, मैं अर्ज़ी सहायक हूँ। आपको किस सरकारी काम में मदद चाहिए?", "Arzi answers: “Which government work do you need help with?”", 0),
    ("user", "नमस्ते, मेरा नाम अनिल है। हमारे मोहल्ले में तीन महीने से कचरा नहीं उठाया गया है। मुझे शिकायत करनी है।", "The caller: “My name is Anil. Garbage hasn't been collected in our area for three months. I want to complain.”", 1),
    ("bot", "नमस्ते अनिल जी। यह तो वाकई परेशानी वाली बात है। क्या आप इस शिकायत के लिए किसी सरकारी office को पत्र लिखना चाहते हैं?", "Arzi: “That is a real problem. Do you want to write to a government office about it?”", 0),
    ("bot", "ठीक है। तो आप चेन्नई नगर निगम को शिकायत करना चाहते हैं। क्या आप मुझे बता सकते हैं कि कचरा कब से नहीं उठाया गया है और आप नगर निगम से क्या चाहते हैं?", "Arzi asks what he wants from the Chennai Corporation.", 0),
    ("user", "चेन्नई नगर निगम को, मैं 12 गांधी स्ट्रीट, अडयार, चेन्नई में रहता हूँ।", "The caller: “To the Chennai Corporation. I live at 12 Gandhi Street, Adyar, Chennai.”", 2),
    ("bot", "ठीक है अनिल जी। मतलब आप चेन्नई नगर निगम को पत्र लिखना चाहते हैं। क्या आप बता सकते हैं कि कचरा न उठने की वजह से वहां क्या-क्या दिक्कतें आ रही हैं?", "Arzi: “What trouble is it causing there?”", 0),
    ("user", "हाँ, बिल्कुल सही है। कृपया हर हफ़्ते कचरा उठवाया जाए।", "The caller: “Yes, that's right. Please have it collected every week.”", 3),
]
AGAIN = """export class BrowserAudioInterface {}
export class ConversationAgent {
  constructor(o) { this.o = o; window.line = this; }
  async start() {} async stop() {} async waitForConnect() { return true; } waitForDisconnect() { return new Promise(() => {}); } mute() {} unmute() {}
}"""


def call(t: Take) -> None:
    from app.store import _hash
    p = t.page
    p.route("**/vendor/samvaad-sdk.js", lambda r: r.fulfill(body=AGAIN, content_type="text/javascript"))
    p.goto(BASE + "/line", wait_until="domcontentloaded")
    p.wait_for_selector(".keys .btn")
    p.evaluate("document.fonts.ready.then(() => 1)")
    t.rest(1.5)
    t.roll()
    t.caption("The Sahayak Line: call Arzi and just talk. A real call from 26 December, shown again. The caller is a synthetic voice.")
    t.rest(3.2)
    t.press(".keys .btn")
    p.wait_for_selector(".keys .danger")
    for who, words, english, sound in SAID:
        t.caption(english + (" (Its voice was not recorded.)" if who == "bot" and words == SAID[0][1] else ""))
        long = max(3.0, len(english) / 21)
        if sound:
            clip = CALL[sound]
            long = wav_seconds(clip) + .3
            t.sounds.append({"at": time.time() + .1, "file": str(clip), "end": None})
        p.evaluate("([who, words]) => { line.o.stateCallback(who === 'bot' ? 'speaking' : 'listening'); line.o.transcriptCallback({role: who, content: words}); clearInterval(window.beat); window.beat = setInterval(() => line.o.audioLevelCallback({rms: .03 + Math.random() * .09}), 90); }", [who, words])
        t.rest(long)
    t.caption("He ends the call and presses one button.")
    t.press(".keys .danger")
    t.rest(.7)
    t.move(".after .btn")
    t.rest(1)
    secret = secrets.token_urlsafe(32)                                   # this browser's own
    t.context.add_cookies([{"name": "arzi", "value": secret, "url": BASE}])
    with sqlite3.connect(os.environ["ARZI_DB"]) as db:                    # the letter that this call became, opened in this browser
        db.execute("update cases set sid = ?", (_hash(secret),))
        (made,), = db.execute("select id from cases")
    p.goto(f"{BASE}/#/work/{made}/letter")
    p.wait_for_selector(".sheet .page .line")
    t.caption("The letter this call became, in under 5 seconds: Tamil for the office, Hindi for him. All from what he said.")
    t.rest(1.2)
    for line in p.evaluate("[...document.querySelectorAll('.page[data-copy=\"1\"] .line')].map(x => x.dataset.id)")[2:6]:
        t.move(f'.page[data-copy="1"] .line[data-id="{line}"]')
        t.rest(1)
    t.rest(1)
    t.cut()


def film(t: Take) -> None:
    p = t.page
    state = {"id": "saved", "lang": "hi-IN", "state": "working", "progress": 20}

    def video(route) -> None:                                            # what the app's server answered then, given again
        if route.request.url.endswith("/file"):
            return route.fulfill(body=DUB[1].read_bytes(), content_type="video/mp4")
        if route.request.url.endswith("/saved"):
            state.update(state="ready", progress=100)
        elif route.request.method == "GET":
            return route.fulfill(json=None)
        route.fulfill(json=state)
    p.route("**/api/video**", video)

    def watch(clip: int, seconds: float) -> None:
        p.evaluate("document.querySelector('.film2 video').play()")
        t.sounds.append({"at": time.time() + .05, "file": str(DUB[clip]), "end": time.time() + .05 + seconds})
        t.rest(seconds)
        p.evaluate("document.querySelector('.film2 video').pause()")

    p.goto(BASE + "/#/", wait_until="domcontentloaded")
    p.wait_for_selector(".glass header")
    p.evaluate("document.fonts.ready.then(() => 1)")
    t.rest(2)
    t.roll()
    t.caption("New: choose both languages beside the microphone. The one you speak, and the one the office gets.")
    t.rest(1.4)
    t.press("[data-do=mine]")
    t.rest(1.1)
    t.press("dialog .tongues button:has-text('Tamil')")
    p.wait_for_selector("dialog", state="detached")
    t.rest(1.2)
    t.press("[data-do=office]")
    t.rest(1)
    t.press(p.locator("dialog .tongues button").filter(has=p.locator("small[lang='gu-IN']")).first)
    p.wait_for_selector("dialog", state="detached")
    t.rest(2.2)
    p.evaluate("localStorage.setItem('arzi-lang', 'en-IN')")
    p.reload()
    p.wait_for_selector(".glass header")
    # a video in the person's language
    t.caption("New: an office explains a scheme in a video, in a language you don't speak. Hear it in yours.")
    t.press("a[href='#/video']")
    p.wait_for_selector(".film2 .btn.strong")
    t.rest(1.6)
    with p.expect_file_chooser() as f:
        t.press(".film2 .btn.strong")
    f.value.set_files(DUB[0])
    p.wait_for_selector(".film2 select")
    p.select_option(".film2 select", "hi-IN")
    t.caption("The original, in English.")
    t.rest(.6)
    watch(0, 2.8)
    t.rest(.4)
    t.caption("Sarvam's Content Studio gives it a Hindi voice, like the speaker's own. The wait is shortened here.")
    t.press(".film2 .btn.strong")
    p.wait_for_selector(".film2 progress")
    p.wait_for_selector(".film2 video", timeout=20000)
    t.rest(1)
    t.caption("The Hindi video. This is a real result, made on 26 December.")
    watch(1, 10.4)
    t.rest(.6)
    t.cut()


def main() -> None:
    if not all(x.exists() for x in [*CALL, *DUB]):
        sys.exit(print("The saved call and dub are not in demo/work, so this part is left out.") or 0)
    from playwright.sync_api import sync_playwright
    with sqlite3.connect(CALL[0]) as saved, sqlite3.connect(os.environ["ARZI_DB"]) as new:
        saved.backup(new)
    start_app()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio", "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        for name, lang, place, what in (("call", "hi-IN", "TN", call), ("new", "en-IN", "MH", film)):
            take = Take(browser, lang, place, name)
            what(take)
            print(f"{name}: {len(take.shots)} pictures in {take.shots[-1] - take.shots[0]:.0f} seconds, no call to Sarvam.", flush=True)
        browser.close()
    os._exit(0)


if __name__ == "__main__":
    main()
