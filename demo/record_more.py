"""Step 2b: film the helper's screens from the saved examples. Sarvam is blocked here, so this part costs nothing.

The six people are invented and the page says that they are examples. The electricity bill is drawn here and says SAMPLE.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time

os.environ.update(SARVAM_API_KEY="not-a-key", SAMVAAD_API_KEY="", ARZI_PER_MINUTE="300", ARZI_DB=os.path.join(tempfile.mkdtemp(prefix="arzi-demo-"), "arzi.db"))

from common import WORK
from record import BASE, PORT, Take

BILL = """<style>*{box-sizing:border-box}body{margin:0;width:1200px;height:1500px;overflow:hidden;background:repeating-linear-gradient(92deg,#5b3d27 0 46px,#543722 46px 49px,#61422b 49px 120px,#583a25 120px 123px)}
.p{position:absolute;left:215px;top:150px;width:770px;height:1130px;padding:56px 60px;background:linear-gradient(115deg,#f6efdc,#e9dfc4);color:#23252e;font:25px/1.5 Arial;transform:perspective(2100px) rotateX(13deg) rotateZ(-5deg);box-shadow:0 30px 50px #0009}
h1{font-size:42px;margin:0 0 4px}.s{color:#a3262f;font-weight:700;letter-spacing:1px}table{width:100%;border-collapse:collapse;margin:34px 0}td{border:2px solid #6b6a66;padding:13px 16px}td+td{text-align:right}b{font-size:30px}</style>
<div class=p><h1>Electricity bill</h1><div class=s>SAMPLE, not a real bill</div><p>Name: Murugan<br>Address: 12 Market Road, Pune<br>Month: November 2026</p>
<table><tr><td>Units used<td>84<tr><td>Energy charge<td>Rs 412<tr><td>Fixed charge<td>Rs 120<tr><td>Duty<td>Rs 38<tr><td><b>To pay</b><td><b>Rs 570</b></table><p>Pay by 15 December 2026 at any collection centre or online.<br>Keep this bill as proof of address.</p></div>"""


def start_app() -> None:
    import uvicorn

    from app import main, sarvam_client

    def blocked(*_, **__):
        raise RuntimeError("this part of the film never calls Sarvam")
    sarvam_client.client, sarvam_client.warm = blocked, lambda *_, **__: []
    server = uvicorn.Server(uvicorn.Config(main.app, port=PORT, log_level="critical"))
    threading.Thread(target=server.run, daemon=True).start()
    end = time.time() + 20
    while not server.started:
        if time.time() > end:
            sys.exit(f"Arzi didn't start. Is port {PORT} in use? Set DEMO_PORT to another one.")
        time.sleep(.05)


def film(t: Take, bill: bytes) -> None:
    p = t.page

    def glide(what: str) -> None:
        p.locator(what).first.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
        t.rest(.8)

    def person(name: str, shows: str) -> None:
        t.press(f".need a:has-text('{name}')")
        p.wait_for_selector(shows)

    def back() -> None:
        p.evaluate("location.hash = '#/work'")
        p.wait_for_selector(".need li")
        t.rest(.5)
    p.goto(BASE + "/#/work", wait_until="domcontentloaded")
    p.wait_for_selector("[data-do=day]")
    p.evaluate("document.fonts.ready.then(() => 1)")
    p.click("[data-do=day]")
    p.wait_for_selector(".need li")
    t.rest(2)
    t.roll()
    t.rest(.5)
    # who needs something today
    took, begun = t.tell("m1", wait=False), time.time()
    for name in ("Murugan", "Sunita", "Ramesh", "Harpreet", "Farida"):
        t.move(f".need a:has-text('{name}')")
        t.rest(.75)
    t.rest(max(.2, took - (time.time() - begun)))
    # what the office answered
    person("Ramesh", ".page1 .big")
    t.rest(.3)
    took, begun = t.tell("m2", wait=False), time.time()
    t.rest(2.2)
    for row in ("Please state how much", "Please state the name", "Please state by what"):
        t.move(f".page1 li:has-text('{row}')")
        t.rest(.8)
    t.move(".page1 .btn:has-text('Write the next letter')")
    t.rest(max(.3, took - (time.time() - begun)))
    back()
    # the person's own phone, or a slip
    person("Anita", ".whose")
    took, begun = t.tell("m3", wait=False), time.time()
    t.rest(.4)
    t.press(".whose [data-do=give]")
    p.wait_for_selector(".give svg.qr")
    t.rest(max(.5, 4.7 - (time.time() - begun)))
    t.press(".give .btn:has-text('Print a slip')")
    p.wait_for_selector("#paper .slip", state="attached")
    p.add_style_tag(content="@media print{html{background:#dfe3ec}body{background:#dfe3ec!important}#paper{width:900px;margin:60px auto;padding:56px 64px 30px;background:#fff;box-shadow:0 20px 60px #0003;zoom:1.05}}")
    p.emulate_media(media="print")                                       # the printed page, as the printer gets it
    t.rest(.2)
    t.still()
    t.rest(max(3.4, took - (time.time() - begun)) + .6)
    p.emulate_media(media="screen")
    p.keyboard.press("Escape")
    back()
    # scan the papers, and make one file
    person("Murugan", ".sheet .page")
    took, begun = t.tell("m4", wait=False), time.time()
    glide(".papers")
    with p.expect_file_chooser() as f:
        t.press(p.locator(".papers [data-do=scan]").nth(1))
    f.value.set_files({"name": "bill.jpg", "mimeType": "image/jpeg", "buffer": bill})
    p.wait_for_selector(".corner")
    t.rest(1.7)
    t.press(".scanner .btn.strong")
    p.wait_for_selector(".papers .thumb")
    t.rest(.9)
    t.press("[data-do=file]")
    p.wait_for_selector(".ready")
    t.rest(max(2.6, took - (time.time() - begun)))
    p.keyboard.press("Escape")
    t.rest(.4)
    # at the counter
    glide(".does")
    t.press(".does a[href$=counter]")
    p.wait_for_selector(".quick button")
    took, begun = t.tell("m5", wait=False), time.time()
    t.rest(1.6)
    t.press(p.locator(".quick button").nth(1))
    t.rest(2.2)
    t.press(p.locator(".quick button").nth(4))
    t.rest(max(1.2, took - (time.time() - begun)))
    # bigger and simpler
    p.evaluate("location.hash = '#/'")
    p.wait_for_selector("[data-do=big]")
    t.rest(.5)
    took, begun = t.tell("m6", wait=False), time.time()
    t.rest(1)
    t.press("[data-do=big]")
    t.rest(max(3.2, took - (time.time() - begun)))
    t.cut()


def main() -> None:
    from playwright.sync_api import sync_playwright
    WORK.mkdir(parents=True, exist_ok=True)
    start_app()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio", "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        desk = browser.new_page(viewport={"width": 1200, "height": 1500})
        desk.set_content(BILL)
        bill = desk.screenshot(type="jpeg", quality=88, path=str(WORK / "bill.jpg"))
        desk.close()
        take = Take(browser, "en-IN", "MH", "more")
        take.page.add_init_script("window.print = () => {}")
        film(take, bill)
        browser.close()
    print(f"Filmed {len(take.shots)} pictures in {take.shots[-1] - take.shots[0]:.0f} seconds, {len(take.sounds)} sounds, no call to Sarvam.", flush=True)
    os._exit(0)                                                          # the server thread has nothing left to save


if __name__ == "__main__":
    main()
