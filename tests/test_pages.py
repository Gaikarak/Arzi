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
    sync.expect(page.locator(".land video[src='/static/land-3.mp4']")).to_have_count(1, timeout=10000)
    sync.expect(page.locator(".land video")).to_have_count(1, timeout=10000)   # the old place is taken away when the flight ends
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


# a helper's day -------------------------------------------------------------------------------------------

def visit(b, width):
    """A new visitor: their own browser, with nothing saved."""
    page = b.new_page(viewport={"width": width, "height": 780}, reduced_motion="reduce")
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.add_init_script("window.print = () => { document.body.dataset.printed = 1 }")
    page.set_default_timeout(9000)
    return page


@pytest.mark.parametrize("width", [1366, 375])
def test_the_list_says_who_needs_something_first(browser, site, web, width):
    page = visit(browser, width)
    page.goto(site + "/#/work")
    page.click(".shelf [data-do=day]")
    page.wait_for_selector(".need li")
    first = page.locator(".need").first
    assert [x.split("\n")[0] for x in first.locator("li").all_inner_texts()] == ["Murugan", "Sunita", "Ramesh", "Harpreet", "Farida"]
    assert "3 days late" in first.locator("li").nth(1).inner_text() and "2 requests" in first.locator("li").nth(2).inner_text()
    assert page.locator(".need").nth(1).locator("li").all_inner_texts()[0].startswith("Anita")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "scrolls sideways"
    page.click("text=Sunita")
    page.wait_for_selector(".ahead")
    assert "Sunita" in page.locator(".whose").inner_text()
    page.close()


def test_a_named_person_is_named_until_their_papers_are_made(browser, site, online):
    page = visit(browser, 1366)
    page.goto(site + "/#/work")
    page.click(".shelf [data-do=add]")
    page.fill("dialog input", "Farida")
    page.click("dialog .btn.strong")
    page.wait_for_selector(".forwho")
    assert "Farida" in page.locator(".forwho").inner_text()
    page.click(".other .quiet >> nth=0")
    page.fill("textarea", "add my son to the ration card")
    page.click(".typed .go")
    page.wait_for_selector(".whose")
    assert "Farida" in page.locator(".whose").inner_text()
    page.goto(site + "/#/")
    page.wait_for_selector(".hero .mic")
    assert not page.locator(".forwho").count(), "the next person's papers must not get this name"
    page.close()


def test_going_back_closes_an_open_window(browser, site):
    """A phone's Back button changes the page. The window must not stay on top of the next one."""
    page = visit(browser, 375)
    page.goto(site + "/#/work")
    page.click(".shelf [data-do=day]")
    page.click("text=Sunita")
    page.click(".whose [data-do=give]")
    page.wait_for_selector("dialog[open] svg.qr")
    page.go_back()
    page.wait_for_selector(".need")
    page.wait_for_selector("dialog[open]", state="detached", timeout=2000)


def test_the_code_opens_the_papers_on_another_phone(browser, site):
    zxing, image = pytest.importorskip("zxingcpp"), pytest.importorskip("PIL.Image")
    from io import BytesIO
    page = visit(browser, 1366)
    page.goto(site + "/#/work")
    page.click(".shelf [data-do=day]")
    page.click("text=Sunita")
    page.click(".whose [data-do=give]")
    code = page.wait_for_selector(".give svg.qr")
    read = zxing.read_barcodes(image.open(BytesIO(code.screenshot())))
    assert len(read) == 1 and read[0].text.startswith(site + "/#/take/")
    phone = visit(browser, 375)
    phone.goto(read[0].text)
    phone.click(".take .btn")
    phone.wait_for_selector(".page1 .ahead")
    assert "/take/" not in phone.url
    phone.goto(read[0].text)
    phone.click(".take .btn")
    phone.wait_for_selector("#toast.bad.on")
    page.close()
    phone.close()


def test_a_date_is_written_in_every_language_the_browser_does_not_know(browser, site):
    """Chrome writes "M12 25, Fri" in Punjabi and Nepali, and English in Odia and Assamese."""
    from app.lang import foreign
    page = visit(browser, 1366)
    page.goto(site + "/#/work")
    page.wait_for_selector(".shelf [data-do=day]")
    said = page.evaluate("""async () => { const {day, S} = await import('/static/core.js');
        return Object.fromEntries(S.setup.langs.map(l => [l.code, day('2026-12-25', {weekday: 'long', day: 'numeric', month: 'long'}, l.code)])) }""")
    assert len(said) == 23
    for code, words in said.items():
        assert "25" in words and "M12" not in words, (code, words)
        assert not foreign(words, code), (code, words)
        assert "December" not in words or code in ("en-IN", "mni-IN"), (code, words)


def test_the_slip_says_when_to_come_back_in_the_persons_language(browser, site):
    page = visit(browser, 1366)
    page.goto(site + "/#/work")
    page.click(".shelf [data-do=day]")
    page.click("text=Anita")
    page.wait_for_selector(".whose")
    page.click(".whose [data-do=slip]")
    page.wait_for_selector("body[data-printed]")
    slip = page.locator("#paper .slip")
    assert slip.get_attribute("lang") == "hi-IN" and "Anita" in slip.text_content()
    back = clock.today() + timedelta(days=9)
    back += timedelta(days=back.weekday() == 6)   # offices are closed on Sunday
    assert str(back.day) in slip.locator(".back1").text_content()
    page.close()


# scanning -------------------------------------------------------------------------------------------------

def photo_of_paper(blur=0):
    """A sheet lying at an angle on a dark table, as a phone would see it."""
    image, draw = pytest.importorskip("PIL.Image"), pytest.importorskip("PIL.ImageDraw")
    from io import BytesIO
    from PIL import ImageFilter
    pic = image.new("RGB", (1500, 2000), (74, 58, 44))
    d = draw.Draw(pic)
    d.polygon([(260, 240), (1290, 330), (1220, 1750), (170, 1640)], fill=(214, 209, 196))
    for i in range(26):
        y = 430 + i * 44
        d.line([(400, y), (1120, y + 62)], fill=(40, 40, 60), width=7)
    if blur:
        pic = pic.filter(ImageFilter.GaussianBlur(blur))
    out = BytesIO()
    pic.save(out, "JPEG", quality=88)
    return out.getvalue()


def test_a_photo_of_a_paper_becomes_a_straight_white_page(browser, site):
    import base64
    page = visit(browser, 1366)
    page.goto(site)
    page.wait_for_selector(".hero .mic")
    look = """async b64 => { const s = await import('/static/scan.js'), blob = new Blob([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], {type: 'image/jpeg'});
        const pic = await s.load(blob), q = s.edges(pic), out = s.flatten(pic, q), d = out.getContext('2d').getImageData(0, 0, out.width, out.height).data;
        const at = (x, y) => d[4 * (Math.round(y * out.height) * out.width + Math.round(x * out.width))];
        const ground = [0, 1, 2].map(n => d[4 * (Math.round(.05 * out.height) * out.width + (out.width >> 1)) + n]);
        return {ground, q, w: out.width, h: out.height, edge: Math.min(...Array.from({length: 40}, (_, i) => Math.min(at(i / 40, .001), at(.001, i / 40), at(i / 40, .998), at(.998, i / 40)))), corners: [at(.03, .03), at(.97, .03), at(.97, .97), at(.03, .97)], clear: s.clear(pic, q)}; }"""
    got = page.evaluate(look, base64.b64encode(photo_of_paper()).decode())
    want = [(260, 240), (1290, 330), (1220, 1750), (170, 1640)]
    assert all(abs(x * 1500 - a) < 30 and abs(y * 2000 - b) < 30 for (x, y), (a, b) in zip(got["q"], want)), got["q"]
    assert max(got["ground"]) - min(got["ground"]) <= 4, "cream paper must come out white"
    assert got["edge"] > 200, "a line of the table is left at the edge"
    assert min(got["corners"]) > 235 and 1.3 < got["h"] / got["w"] < 1.5 and got["clear"]
    assert not page.evaluate(look, base64.b64encode(photo_of_paper(9)).decode())["clear"]
    page.close()


@pytest.mark.parametrize("width", [1366, 375])
def test_the_letter_and_the_scans_become_one_file_and_no_scan_leaves_the_device(browser, site, width):
    from io import BytesIO
    pypdf = pytest.importorskip("pypdf")
    page, sent = visit(browser, width), []
    page.goto(site)
    page.wait_for_selector(".hero .mic")
    page.on("request", lambda r: sent.append(r) if r.method == "POST" else None)
    cid = page.evaluate("async () => (await (await fetch('/api/examples/ex2', {method: 'POST'})).json()).id")
    page.goto(f"{site}/#/work/{cid}")
    page.wait_for_selector(".papers li")
    sent.clear()
    with page.expect_file_chooser() as pick:
        page.locator(".papers li [data-do=scan]").first.click()
    pick.value.set_files({"name": "p.jpg", "mimeType": "image/jpeg", "buffer": photo_of_paper()})
    page.wait_for_selector(".scanner .corner")
    page.click(".scanner .btn.strong")
    page.wait_for_selector(".papers .thumb")
    page.reload()
    page.wait_for_selector(".papers .thumb")
    page.click(".papers [data-do=file]")
    with page.expect_download() as got:
        page.click(".ready [download]")
    pdf = pypdf.PdfReader(BytesIO(open(got.value.path(), "rb").read()))
    assert len(pdf.pages) == 2 and abs(float(pdf.pages[0].mediabox.width) - 595) < 1 and all(len(p.images) == 1 for p in pdf.pages)
    assert not sent
    page.evaluate("document.querySelector('dialog').close()")
    page.goto(site + "/#/work")
    page.wait_for_selector(".need li")
    page.click(".shelf [data-do=clear]")
    page.wait_for_selector(".none")
    page.goto(f"{site}/#/scan")
    page.wait_for_selector(".papers")
    assert page.evaluate("async () => (await (await import('/static/scan.js')).scans()).length") == 0, "deleted papers take their scans with them"
    page.close()


def test_the_bigger_and_simpler_screen_stays_on_and_fits_a_phone(browser, site):
    page = visit(browser, 375)
    page.goto(site)
    page.click("[data-do=big]")
    page.wait_for_selector(":root[data-big]")
    page.reload()
    page.wait_for_selector(":root[data-big] .hero .mic")
    assert page.locator(".hero .mic").bounding_box()["height"] >= 110 and not page.locator(".stagebox").is_visible()
    tall = [b["height"] for b in (x.bounding_box() for x in page.locator(".other > *").all()) if b]   # there is no key here, so the big button itself is for typing
    assert len(tall) == 3 and min(tall) >= 64 and page.locator("[data-do=big]").bounding_box()["height"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()
