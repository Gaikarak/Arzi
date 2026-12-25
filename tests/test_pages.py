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


@pytest.fixture(scope="module")
def browser():
    with sync.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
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
