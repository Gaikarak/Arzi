"""The pages open in a real browser without an error. Skipped where Playwright or its browser is not installed."""
import socket
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta

import pytest
import uvicorn

from app import clock, main

sync = pytest.importorskip("playwright.sync_api")
MIC = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"]   # a pretend microphone


@pytest.fixture(scope="module")
def browser():
    with sync.sync_playwright() as pw:
        try:
            b = pw.chromium.launch(args=MIC)
        except sync.Error:
            pytest.skip("no browser: python -m playwright install chromium")
        yield b
        b.close()


@pytest.fixture
def site(web):
    """The same app and fake Sarvam as the other tests, on a real port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(main.app, port=port, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


@pytest.mark.parametrize("path, shows", [("/", ".hero .mic"), ("/#/work", ".shelf"), ("/line", ".keys .btn")])
@pytest.mark.parametrize("width", [1366, 375])
def test_every_page_opens_without_an_error_and_fits_the_screen(browser, site, path, shows, width):
    page, wrong = browser.new_page(viewport={"width": width, "height": 760}, reduced_motion="reduce"), []
    page.on("pageerror", lambda e: wrong.append(str(e)))
    page.on("console", lambda m: wrong.append(m.text) if m.type == "error" and "fonts.g" not in m.text else None)
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.goto(site + path)
    page.wait_for_selector(shows, timeout=8000)
    page.wait_for_timeout(250)
    assert not wrong
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "scrolls sideways"
    page.close()


@pytest.mark.parametrize("width, agent, link", [(1366, "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "/releases/latest/download/Arzi-Setup.exe"), (1366, "Mozilla/5.0 (X11; Linux x86_64)", "/releases/latest"), (375, "Mozilla/5.0 (Linux; Android 15)", None)])
def test_a_laptop_is_offered_the_laptop_app_and_a_phone_is_not(browser, site, monkeypatch, width, agent, link):
    monkeypatch.setattr(main, "S", replace(main.S, app_link="https://github.com/x/y/releases/latest"))
    page = browser.new_page(viewport={"width": width, "height": 760}, reduced_motion="reduce", user_agent=agent)
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.goto(site)
    page.wait_for_selector(".hero .mic", timeout=8000)
    a = page.locator(".getapp")
    assert a.is_visible() == bool(link)
    assert not link or a.get_attribute("href").endswith(link)
    page.close()


def test_a_reminder_rings_once_at_its_time_and_opens_its_paperwork(browser, site):
    ctx = browser.new_context(reduced_motion="reduce")
    ctx.add_init_script("""window.rang = []; window.Notification = class { static permission = 'granted'; constructor(title, more) { rang.push([title, more.body]); window.last = this; } };""")
    page = ctx.new_page()
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    at = (datetime.now(clock.IST) - timedelta(minutes=2)).isoformat()
    later = (datetime.now(clock.IST) + timedelta(hours=2)).isoformat()
    case = {"id": "a1", "lang": "en-IN", "title": "Ration card", "clock": {"late": False, "official": False}, "submitted": None, "closed": None, "notice_by": None, "next": None,
            "next_do": "", "plans": [{"do": "Go to the office", "at": at}, {"do": "Sign it", "at": later}]}
    page.route("**/api/cases", lambda r: r.fulfill(json=[case]))
    page.goto(site)
    page.wait_for_selector(".hero .mic", timeout=8000)
    page.wait_for_timeout(4600)
    assert page.evaluate("rang") == [["Go to the office", "Ration card"]]
    page.evaluate("last.onclick()")
    assert page.evaluate("location.hash") == "#/work/a1"
    page.goto("about:blank")
    page.goto(site)
    page.wait_for_timeout(4800)
    assert page.evaluate("rang") == [], "it must not ring again"
    ctx.close()


def test_english_stands_in_the_first_row_of_languages_and_the_row_fits(browser, site):
    for wide in (1000, 1241, 1366, 1920):
        page = browser.new_page(viewport={"width": wide, "height": 768}, reduced_motion="reduce")
        page.goto(site)
        page.wait_for_selector(".langs button", timeout=8000)
        assert page.is_visible(".langs [lang=en-IN]"), wide
        assert page.evaluate("(() => { const r = document.querySelector('.langs'); return r.scrollWidth <= r.clientWidth; })()"), wide
        page.close()


def test_the_land_behind_the_first_page_plays_and_follows_the_language(browser, site):
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.goto(site)
    page.wait_for_selector(".land video", timeout=8000)
    page.wait_for_timeout(1500)
    assert page.evaluate("document.querySelector('.land video').currentTime") > .3
    page.click(".langs [lang=ta-IN]")
    page.wait_for_timeout(2600)
    assert page.evaluate("[...document.querySelectorAll('.land video')].map(v => v.getAttribute('src'))") == ["/static/land-3.mp4"], "the old place is taken away"
    page.goto(site + "/#/work")
    page.wait_for_timeout(300)
    page.goto(site + "/#/")
    page.wait_for_timeout(900)
    assert not page.evaluate("document.querySelector('.land video').paused"), "it goes on when they come back"
    page.close()


def test_with_reduced_motion_the_land_is_a_still_picture(browser, site):
    page = browser.new_page(reduced_motion="reduce")
    page.goto(site)
    page.wait_for_selector(".langs button", timeout=8000)
    page.wait_for_timeout(400)
    assert page.locator(".land video").count() == 0 and "land-" in page.evaluate("getComputedStyle(document.querySelector('.land .view')).backgroundImage")
    page.close()


def test_an_id_number_does_not_stay_on_the_screen_after_it_was_spoken(browser, site):
    page = browser.new_page()
    page.goto(site)
    seen = page.evaluate("""async () => {
        const {Ear} = await import('/static/voice.js'), seen = [];
        window.WebSocket = class { constructor() { window.sock = this; } send() {} };
        const ear = new Ear({words: x => seen.push(x)}); ear.live('hi-IN');
        for (const m of [{type: 'ready'}, {type: 'partial', text: 'आधार 2345 6789 01'}, {type: 'final', text: 'आधार [removed]'}]) window.sock.onmessage({data: JSON.stringify(m)});
        return seen; }""")
    page.close()
    assert seen[-1] == "आधार [removed]"


def opened(b, site, width, name, lang="hi-IN"):
    page, wrong = b.new_page(viewport={"width": width, "height": 780}, reduced_motion="reduce"), []
    page.on("pageerror", lambda e: wrong.append(str(e)))
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.add_init_script("window.WebSocket = class { constructor() { setTimeout(() => this.onclose?.(), 5); } send() {} close() {} }")   # no live words: the recording is sent
    page.goto(site)
    page.wait_for_selector(".hero .mic")
    cid = page.evaluate("([n, l]) => fetch(`/api/examples/${n}?lang=${l}`, {method: 'POST'}).then(r => r.json()).then(d => d.id)", [name, lang])
    return page, cid, wrong


@pytest.mark.parametrize("width", [1366, 375])
def test_two_people_talk_across_the_counter_and_the_officers_words_become_steps(browser, site, online, width):
    online["heard"] = ("आधारची प्रत घेऊन सोमवारी या", "mr-IN")
    online["json"]["told"] = {"steps": [{"do": "Bring a copy of the Aadhaar card", "day": "monday", "time": "11:00"}], "accepted": False, "receipt": ""}
    page, cid, wrong = opened(browser, site, width, "ex2")
    page.goto(f"{site}/#/work/{cid}/letter")
    page.locator(".does a[href$=counter]").click()
    page.wait_for_selector(".quick button")
    page.locator(".quick button").nth(4).click()
    assert page.locator(".desk li").last.inner_text() != page.locator(".me li").last.inner_text() and page.locator(".desk[lang=mr-IN]").count() == 1
    page.locator(".desk .talkkey").click()
    page.wait_for_selector(".desk[data-state=hearing]")
    page.wait_for_timeout(700)
    page.locator(".desk .talkkey").click()
    page.wait_for_selector(".me li:nth-child(2)")
    assert "आधारची" in page.locator(".desk li").last.inner_text() and page.locator(".me li").last.inner_text().startswith("ta:")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".counter header .sun").click()
    page.wait_for_selector(".told li")
    assert page.locator(".told li").count() == 1 and page.locator(".told small").count() == 1
    page.locator(".told .btn.strong").click()
    page.wait_for_selector(".sheet .page")
    assert not wrong


@pytest.mark.parametrize("width", [1366, 375])
def test_what_the_office_answered_and_the_next_letter(browser, site, width):
    page, cid, wrong = opened(browser, site, width, "answer")
    page.goto(f"{site}/#/work/{cid}")
    page.wait_for_selector(".came li")
    assert page.locator(".came .yes").count() == 1 and page.locator(".came .no").count() == 2 and page.locator(".sampled").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".came .btn.strong").click()
    page.wait_for_selector(".sheet .page")
    assert "NMP/MA/2026/342" in page.locator(".sheet").inner_text() and not wrong


def test_a_visitor_can_open_every_example(browser, site):
    page, _, wrong = opened(browser, site, 1366, "ex1")
    for n in range(6):
        page.goto(site + "/#/")
        page.locator(".other .quiet").last.click()
        page.locator(".shows button:not(.x)").nth(n).click()
        page.wait_for_selector(".sampled")
        page.wait_for_selector("dialog[open]", state="detached")
    assert not wrong
