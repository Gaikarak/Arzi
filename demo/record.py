"""Step 2: film the real app, in one take, with real Sarvam calls.

The request clips are played into the page's microphone, so Arzi hears them as it would hear a person. Everything that
Arzi says or writes comes from the running app; what is heard and when is noted down for step 3.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date, timedelta

from common import AUDIO, RAW, REPLIES, ROOT, WORK, scenes, wav_seconds

PORT = int(os.getenv("DEMO_PORT", "8000"))
BASE = f"http://127.0.0.1:{PORT}"
SIZE = {"width": 1600, "height": 900}
EARS = r"""
window.heard = []; window.clip = null;
const bytes = x => Uint8Array.from(atob(x), c => c.charCodeAt(0)).buffer;
navigator.mediaDevices.getUserMedia = async () => {
  const c = new AudioContext(), to = c.createMediaStreamDestination(); await c.resume();
  if (window.clip) { const s = c.createBufferSource(); s.buffer = await c.decodeAudioData(bytes(window.clip)); s.connect(to); s.start(c.currentTime + .5); window.spoke = Date.now() / 1000 + .5; window.clip = null; }
  return to.stream;
};
const play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () {
  if (this instanceof HTMLAudioElement) {
    const x = {at: Date.now() / 1000, end: null, data: null}; window.heard.push(x);
    fetch(this.src).then(r => r.blob()).then(b => { const f = new FileReader(); f.onload = () => { x.data = f.result.split(',')[1]; }; f.readAsDataURL(b); });
    for (const k of ['pause', 'ended']) this.addEventListener(k, () => { x.end ??= Date.now() / 1000; });
  }
  return play.call(this);
};
addEventListener('DOMContentLoaded', () => {                                   // a pointer, because the filmed page has none
  const p = document.createElement('div'); p.style.cssText = 'position:fixed;left:0;top:0;width:28px;height:28px;z-index:99999;pointer-events:none;transform:translate(900px,960px);filter:drop-shadow(0 2px 3px #0008)';
  p.innerHTML = '<svg viewBox="0 0 24 24" width="28" height="28"><path d="M4 2l15 11.500-6.800.9 3.900 7.200-3 1.600-3.800-7.300L4 20.500z" fill="#fff" stroke="#14162e" stroke-width="1.500"/></svg>';
  (document.documentElement).append(p); const up = () => { const d = document.querySelector('dialog[open]'); (d ?? document.documentElement).append(p); };
  addEventListener('mousemove', e => { up(); p.style.transform = `translate(${e.clientX - 5}px,${e.clientY - 3}px)`; }, true);
  addEventListener('mousedown', () => p.firstChild.animate([{transform: 'scale(1)'}, {transform: 'scale(.72)'}, {transform: 'scale(1)'}], 260), true);
});
"""


def start_app() -> subprocess.Popen:
    with socket.socket() as probe:  # another app here would answer /health and be filmed instead of Arzi
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"Port {PORT} is already in use by another app. Set DEMO_PORT to another port and run again.")
    env = {**os.environ, "ARZI_DB": os.path.join(tempfile.mkdtemp(prefix="arzi-demo-"), "arzi.db"), "ARZI_PER_MINUTE": "200"}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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


class Take:
    """One continuous film of the page, with a note of every sound and caption."""

    def __init__(self, browser, lang="hi-IN", place="TN", name="take"):
        self.name = name
        self.lines = {x["id"]: x for x in scenes()["scenes"]}
        self.context = browser.new_context(viewport=SIZE)
        self.context.add_init_script(EARS + f"if (!localStorage.getItem('arzi-lang')) {{ localStorage.setItem('arzi-lang', '{lang}'); localStorage.setItem('arzi-picked', '1'); localStorage.setItem('arzi-place', '{place}'); }}")
        self.page = self.context.new_page()
        self.page.on("dialog", lambda d: d.dismiss())
        self.shots, self.sounds, self.captions = [], [], []
        self.words = json.loads((ROOT / f"app/static/text/{lang}.json").read_text(encoding="utf-8"))
        self.spot = (900, 700)

    def roll(self):
        shutil.rmtree(RAW / self.name, ignore_errors=True)
        (RAW / self.name).mkdir(parents=True)
        cdp = self.cdp = self.context.new_cdp_session(self.page)

        def shot(e):
            (RAW / self.name / f"{len(self.shots):05d}.jpg").write_bytes(base64.b64decode(e["data"]))
            self.shots.append(e["metadata"]["timestamp"])
            cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
        cdp.on("Page.screencastFrame", shot)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 90, "everyNthFrame": 2})

    def still(self):
        """A picture of the page as it is now: the film leaves out a change that is drawn only once."""
        self.page.screenshot(type="jpeg", quality=90, path=str(RAW / self.name / f"{len(self.shots):05d}.jpg"))
        self.shots.append(time.time())

    def rest(self, seconds):
        self.page.wait_for_timeout(int(seconds * 1000))

    def until(self, js, limit=40, why=""):
        end = time.time() + limit
        while not self.page.evaluate(js):
            if time.time() > end:
                self.page.screenshot(path=str(WORK / "stuck.png"))
                sys.exit(f"The demo is stuck waiting for: {why or js}. See demo/work/stuck.png")
            self.page.wait_for_timeout(60)

    def caption(self, text):
        self.captions.append((time.time(), text))

    def tell(self, line, wait=True):
        """The narrator says a line, which is also the caption."""
        x = AUDIO / f"{line}.wav"
        self.caption(self.lines[line]["text"])
        self.sounds.append({"at": time.time() + .1, "file": str(x), "end": None})
        if wait:
            self.rest(wav_seconds(x) + .35)
        return wav_seconds(x) + .45

    def move(self, what):
        el = self.page.locator(what).first if isinstance(what, str) else what
        el.scroll_into_view_if_needed()
        b = el.bounding_box()
        x, y = b["x"] + min(b["width"] / 2, 240), b["y"] + b["height"] / 2
        (a, c), n = self.spot, 26
        for i in range(1, n + 1):
            t = i / n
            t = t * t * (3 - 2 * t)
            self.page.mouse.move(a + (x - a) * t, c + (y - c) * t)
            self.page.wait_for_timeout(14)
        self.spot = (x, y)

    def press(self, what):
        self.move(what)
        self.rest(.15)
        self.page.mouse.down()
        self.page.mouse.up()

    def speak(self, line, mic, done=None):
        """A person speaks into the page's microphone and presses the button again when they have finished."""
        x = AUDIO / f"{line}.wav"
        self.page.evaluate("d => { window.clip = d; window.spoke = null; }", base64.b64encode(x.read_bytes()).decode())
        self.caption(self.lines[line]["caption"])
        self.press(mic)
        self.until("window.spoke", 10, "the microphone")
        at = self.page.evaluate("window.spoke")
        self.sounds.append({"at": at, "file": str(x), "end": None})
        self.rest(max(0, at + wav_seconds(x) + .45 - time.time()))
        (done or (lambda: self.press(mic)))()

    def silence(self, limit=30):
        self.until("window.heard.length && window.heard.every(x => x.end)", limit, "Arzi to finish speaking")

    def button(self, key, inside=""):
        return self.page.locator(f'{inside} button:has-text("{self.words[key]}")').first

    def cut(self):
        self.cdp.send("Page.stopScreencast")
        REPLIES.mkdir(exist_ok=True)
        for i, x in enumerate(self.page.evaluate("window.heard") if self.name == "take" else []):
            if x["data"]:
                f = REPLIES / f"{i:02d}.audio"
                f.write_bytes(base64.b64decode(x["data"]))
                self.sounds.append({"at": x["at"], "file": str(f), "end": x["end"]})
        (WORK / f"{self.name}.json").write_text(json.dumps({"shots": self.shots, "sounds": self.sounds, "captions": self.captions, "end": time.time()}, ensure_ascii=False, indent=1), encoding="utf-8")


def film(t: Take):
    p = t.page
    p.goto(BASE + "/")
    p.wait_for_selector(".glass header")
    t.rest(2)
    t.roll()
    t.rest(.6)
    # say it
    t.tell("n1")
    t.speak("01", ".mic")
    p.wait_for_selector(".sheet", timeout=30000)
    t.caption("Arzi says in Hindi what to do today, and writes the application while it speaks.")
    t.until("document.querySelectorAll('.page .line').length > 6 && !document.querySelector('.bones')", 40, "the letter")
    t.silence()
    # two linked copies
    took = t.tell("n2", wait=False)
    begun = time.time()
    for line in p.evaluate("[...document.querySelectorAll('.page[data-copy=\"1\"] .line')].map(x => x.dataset.id)"):
        if time.time() - begun < took:
            t.move(f'.page[data-copy="1"] .line[data-id="{line}"]')
            t.rest(.75)
    t.rest(max(.2, took - (time.time() - begun)))
    # filled in by voice, without the ID number
    t.speak("02", ".bar .mic")
    t.until("!document.querySelector('.bar.busy') && !document.querySelector('.bar.hearing') && !document.querySelector('.page .blank')", 40, "the address")
    if "[removed]" not in p.evaluate("(b => b.innerText + [...b.querySelectorAll('input,textarea')].map(x => x.value).join(' '))(document.querySelector('.bar'))"):   # the narrator says so
        sys.exit("The Aadhaar number was not removed, so the narrator would be wrong. Film it again.")
    t.rest(.5)
    t.tell("n3")
    # read aloud in the office's language
    t.tell("n4")
    before = p.evaluate("window.heard.length")
    t.press(".btn.listen")
    t.until(f"window.heard.length > {before + 1} && window.heard.at(-1).data", 25, "the reading")
    t.rest(4.2)
    t.press(".btn.listen")
    t.rest(.4)
    # a reminder
    t.tell("n5")
    t.press(p.locator(".today .btn.line").nth(1))
    p.wait_for_selector("dialog.ask")
    t.rest(.4)
    t.speak("03", "dialog .btn.sun")
    t.until("!document.querySelector('dialog form')", 25, "the reminder")
    t.rest(2)
    p.keyboard.press("Escape")
    t.rest(.4)
    # the office's clock
    t.press(t.button("i_submitted"))
    p.wait_for_selector("dialog.ask")
    t.caption("He marks it as submitted, with the date and the receipt number.")
    t.rest(.6)
    p.fill("dialog input[type=date]", (date.today() - timedelta(days=30)).isoformat())
    t.rest(.7)
    t.move("dialog input[type=text]")
    p.locator("dialog input[type=text]").press_sequentially("2026/4471", delay=60)
    t.rest(.4)
    t.press("dialog button.strong")
    p.wait_for_selector(".page1 .big", timeout=15000)
    if p.locator(".strip li").count() != 21:                          # the narrator says so
        sys.exit("Arzi took the request for something other than a complaint, so the narrator would be wrong. Film it again.")
    t.rest(.5)
    t.tell("n6")
    t.move(".ahead .btn.strong")
    took = t.tell("n7", wait=False)
    t.rest(1.2)
    t.press(".ahead .btn.strong")
    p.wait_for_selector(".sheet .page .line", timeout=20000)
    t.rest(max(2.8, took - 1))
    # a notice
    p.goto(BASE + "/#/")
    p.wait_for_selector(".glass header")
    t.tell("n8", wait=False)
    t.rest(1.4)
    with p.expect_file_chooser() as f:
        t.press(p.locator(".other .quiet").nth(1))
    f.value.set_files(ROOT / "app/static/sample-notice.jpg")
    p.wait_for_selector(".choices button", timeout=45000)
    t.rest(.8)
    t.tell("n9")
    t.press(".choices button")
    t.until("document.querySelectorAll('.page .line').length > 6 && !document.querySelector('.bones')", 40, "the reply")
    t.rest(.6)
    t.move(".page[data-copy='1'] .line[data-id='r0']")
    t.caption("The reply, ready to check and sign: Marathi for the office, Hindi for him.")
    t.rest(3.6)
    # the whole country
    p.goto(BASE + "/#/")
    p.wait_for_selector(".langs button")
    t.tell("n10", wait=False)
    for code in ("ta-IN", "mr-IN", "pa-IN", "en-IN"):
        t.press(f'.langs [lang="{code}"]')
        t.rest(2.1)
    t.cut()


def main() -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright is missing: pip install playwright, then python -m playwright install chromium")
    WORK.mkdir(parents=True, exist_ok=True)
    app = start_app()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio", "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
            take = Take(browser)
            film(take)
            browser.close()
    finally:
        app.terminate()
    print(f"Filmed {len(take.shots)} pictures in {take.shots[-1] - take.shots[0]:.0f} seconds, {len(take.sounds)} sounds.")


if __name__ == "__main__":
    main()
