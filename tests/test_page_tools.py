"""The newer tools in a real browser: details said in one go, any paper from a photo, a receipt, and steps the agent found."""
import os
import re
import time
from dataclasses import replace

import pytest

from app import clock, finder, main
from tests.test_finder import GOT, SITE
from tests.test_pages import browser, site  # noqa: F401
from tests.test_notice import photo  # noqa: F401
from tests.test_video import dubbing  # noqa: F401

expect = pytest.importorskip("playwright.sync_api").expect
PIC = {"name": "p.jpg", "mimeType": "image/jpeg", "buffer": b"\xff\xd8x"}
WIDTHS = pytest.mark.parametrize("width", [1366, 375])


def shot(page, name):
    """Pictures of the screens for a person to look at, when ARZI_SHOTS names a folder."""
    if folder := os.getenv("ARZI_SHOTS"):
        page.screenshot(path=f"{folder}/{name}.png", full_page=True)


@pytest.fixture
def page(browser, site, width):
    p, wrong = browser.new_page(viewport={"width": width, "height": 780}, reduced_motion="reduce"), []
    p.on("pageerror", lambda e: wrong.append(str(e)))
    p.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    p.add_init_script("window.WebSocket = class { constructor() { window.live = (window.live ?? 0) + 1; setTimeout(() => this.onclose?.(), 5); } send() {} close() {} }")
    p.set_default_timeout(8000)
    p.goto(site)
    p.wait_for_selector(".hero .mic")
    yield p
    assert not wrong and p.evaluate("document.documentElement.scrollWidth <= innerWidth"), wrong or "scrolls sideways"
    p.close()


def write(page, text="add my son to the ration card"):
    page.locator(".other .quiet").first.click()
    page.locator(".typed textarea").fill(text)
    page.locator(".typed .go").click()
    page.wait_for_selector(".sheet .page .line .ink")
    page.wait_for_selector(".sheet .bar:not(.busy)")


@WIDTHS
def test_one_recording_fills_the_blanks_and_shows_which_lines_changed(site, online, page, width):
    online["dictated"] = ("I am Sunita Patil from Vadgaon", {"b0": "Sunita Patil", "b1": "Vadgaon village"}, "en-IN")
    write(page)
    assert page.locator(".empty li").count() == 2
    page.evaluate("window.live = 0")
    page.locator(".empty .btn").click()
    page.wait_for_selector(".empty.hearing")
    page.wait_for_timeout(600)
    page.locator(".empty .btn").click()
    page.wait_for_selector(".line.fresh")
    assert "Sunita Patil" in page.locator(".page").first.inner_text() and page.locator(".empty").count() == 0
    assert page.evaluate("window.live") == 0, "Dictate hears the recording, so the live words are not paid for as well"


@WIDTHS
def test_words_that_fill_nothing_wait_in_the_bar(site, online, page, width):
    online["dictated"] = ("make it two months", {}, "en-IN")
    write(page)
    page.locator(".empty .btn").click()
    page.wait_for_selector(".empty.hearing")
    page.wait_for_timeout(500)
    page.locator(".empty .btn").click()
    expect(page.locator(".bar input")).to_have_value("make it two months")


@WIDTHS
def test_a_receipts_photo_fills_the_dialog_and_the_person_saves(site, photo, page, width):
    write(page)
    photo["look"] = {"kind": "receipt", "date": clock.today().strftime("%d/%m/%Y"), "number": "MH-4471"}
    page.locator("aside > .btn.wide").click()
    with page.expect_file_chooser() as f:
        page.locator("dialog .btn.snapit").click()
    f.value.set_files(PIC)
    expect(page.locator("dialog .field input").first).to_have_value("MH-4471")
    assert page.locator("dialog .checkit").is_visible()
    page.locator("dialog .btn.strong").click()
    page.wait_for_selector(".page1 .big")


@WIDTHS
def test_a_receipt_on_the_first_page_finds_its_paperwork(site, photo, page, width):
    write(page)
    photo["look"] = {"kind": "receipt", "date": "", "number": "MH-4471"}
    page.goto(site + "/#/")
    page.wait_for_selector(".hero .mic")
    page.locator("#photo").set_input_files(PIC)
    page.locator("dialog .kinds button").first.click()
    expect(page.locator("dialog .field input").first).to_have_value("MH-4471")


@WIDTHS
def test_a_form_shows_what_to_write_in_each_box(site, photo, page, width):
    photo["look"] = {"kind": "form", "about": "Water connection", "from": "Municipal Council", "boxes": [{"box": "Name", "write": "Your full name"}, {"box": "Property number", "write": "From your tax bill"}]}
    page.locator("#photo").set_input_files(PIC)
    page.wait_for_selector(".all li")
    assert page.locator(".all li").count() == 3 and page.locator(".notice .by").count() == 0 and page.locator(".choices").count() == 0


@WIDTHS
def test_an_identity_paper_gets_an_answer_and_leaves_nothing(site, photo, page, width):
    photo["look"] = {"kind": "identity"}
    page.locator("#photo").set_input_files(PIC)
    page.wait_for_selector("dialog .told2")
    assert "identity paper" in page.locator("dialog .told2").inner_text() and page.locator(".scan img").count() == 0


@WIDTHS
def test_steps_from_the_agent_say_where_they_come_from(site, online, page, width, monkeypatch):
    monkeypatch.setattr(main, "S", replace(main.S, agent_id="agent-1"))
    monkeypatch.setattr(finder, "_turn", lambda words, s: (GOT, [SITE]))
    online["service"] = "application"
    page.reload()
    page.wait_for_selector(".hero .mic")
    write(page, "caste certificate")
    page.wait_for_selector(".foundnow")
    assert "mahadbt.maharashtra.gov.in" in page.locator(".follows").inner_text() and page.locator(".follows a").get_attribute("href") == SITE


@WIDTHS
def test_the_list_of_what_to_ask_for_starts_the_request(site, online, page, width):
    page.locator("[data-do=kinds]").click()
    page.wait_for_selector("dialog .kinds button")
    assert page.locator("dialog .kinds button").count() == len(main.kb.services())
    page.locator("dialog .kinds button", has_text="PM-KISAN").click()
    expect(page.locator(".typed textarea")).to_have_value(re.compile("PM-KISAN"))


@WIDTHS
def test_the_film_follows_with_a_line_in_the_persons_language(site, online, page, width):
    page.locator("#lang").click()
    page.locator(".tongues button", has_text="Marathi").click()
    page.wait_for_selector("html[lang=mr-IN] .hero .mic")
    page.locator("[data-do=kinds]").click()
    page.locator("dialog .film").click()
    expect(page.locator(".line2")).to_contain_text("बटण दाबा")
    page.evaluate("document.querySelector('.film1 video').currentTime = 30")
    expect(page.locator(".line2")).to_contain_text("कार्यालयाकडे उत्तर देण्यासाठी")


CALL = """export class BrowserAudioInterface {}
export class ConversationAgent {
  constructor(o) { this.o = o; } async waitForConnect() { return true; } waitForDisconnect() { return new Promise(() => {}); } async stop() {} mute() {} unmute() {}
  async start() { const say = (role, content) => this.o.transcriptCallback({role, content}); setTimeout(async () => { await this.o.stateCallback('listening');
    await say('user', 'Please add my son'); await say('assistant', 'Of course.'); await say('user', 'Please add my son to the ration card.'); }, 50); } }"""


@WIDTHS
def test_a_call_ends_in_a_letter_that_is_on_the_page(site, online, page, width, monkeypatch):
    from app import samvaad_proxy as sp
    from app import letter
    quick = letter.write
    monkeypatch.setattr(letter, "write", lambda *a, **k: (time.sleep(2.5), quick(*a, **k))[1])   # a real letter takes a few seconds
    monkeypatch.setattr(sp, "S", replace(sp.S, samvaad_key="k", samvaad_org="o", samvaad_workspace="w", samvaad_app="a"))
    page.route("**/vendor/samvaad-sdk.js", lambda r: r.fulfill(body=CALL, content_type="text/javascript"))
    page.add_init_script("navigator.mediaDevices.getUserMedia = async () => ({getTracks: () => []})")
    page.goto(site + "/line")
    page.locator(".keys .btn").click()
    expect(page.locator("#talk .you span")).to_have_text(["Please add my son to the ration card."])
    page.locator(".keys .danger").click()
    page.locator(".after .btn").click()
    page.wait_for_url("**/#/work/*")
    page.wait_for_selector(".sheet .page .line .ink")


def test_every_voice_the_film_names_is_there():
    import json
    static = main.STATIC
    voices = json.loads((static / "howto.json").read_text(encoding="utf-8"))["voices"]
    assert len(voices) == 12 and all((static / f"howto-{v}.m4a").stat().st_size > 50_000 for v in voices)


@WIDTHS
def test_a_video_comes_back_speaking_the_persons_language(site, dubbing, page, width, monkeypatch):
    import httpx
    from types import SimpleNamespace as N
    from app import video
    from tests.test_video import film
    monkeypatch.setattr(video, "transport", httpx.MockTransport(lambda r: httpx.Response(200, content=b"new voice")))
    page.reload()
    page.locator(".other a[href='#/video']").click()
    page.locator(".film2 .strong").wait_for()
    shot(page, f"video-1-{width}")
    page.locator(".film2 input[type=file]").set_input_files({"name": "long.mp4", "mimeType": "video/mp4", "buffer": film(75)})
    page.locator(".film2 select").select_option("ta-IN")
    expect(page.locator(".film2 .strong")).to_contain_text("தமிழ்")
    page.locator(".film2 .strong").click()
    expect(page.locator("#toast.bad.on")).to_contain_text("1 minute")
    assert not dubbing.made
    page.locator(".film2 .row .btn", has_text="Back").click()
    page.locator(".film2 input[type=file]").set_input_files({"name": "office.mp4", "mimeType": "video/mp4", "buffer": film(20)})
    page.locator(".film2 select").select_option("ta-IN")
    shot(page, f"video-2-{width}")
    page.locator(".film2 .strong").click()
    page.locator(".film2 progress").wait_for()
    shot(page, f"video-3-{width}")
    page.goto(site + "/#/work")                                                # leaving does not lose it
    dubbing.now = N(status="completed", progress=100, error_message=None)
    dubbing.exports = [N(export_type="video", status="completed", download_url="https://store/out")]
    page.goto(site + "/#/video")
    expect(page.locator(".film2 video")).to_have_attribute("src", re.compile("^blob:"))
    expect(page.locator(".film2 a[download]")).to_have_attribute("download", "Arzi Tamil.mp4")
    shot(page, f"video-4-{width}")
    assert dubbing.made[0]["target_language_codes"] == ["ta-IN"] and len(dubbing.made) == 1


@pytest.mark.parametrize("width", [1366])
def test_a_video_dropped_on_the_page_opens_its_screen(site, dubbing, page, width):
    page.reload()
    page.wait_for_selector(".hero .mic")
    page.evaluate("""() => { const d = new DataTransfer(); d.items.add(new File(['x'], 'v.mp4', {type: 'video/mp4'})); dispatchEvent(new DragEvent('drop', {dataTransfer: d, cancelable: true})); }""")
    expect(page.locator(".film2 .field select")).to_be_visible()


@pytest.mark.parametrize("width", [1366])
def test_without_a_key_no_video_is_offered(page, width):
    assert page.locator(".other a[href='#/video']").count() == 0


def test_the_video_screens_words_are_there_in_every_language_written_by_hand():
    import json
    ui = json.loads((main.ROOT / "kb" / "ui.json").read_text(encoding="utf-8"))
    mine = {k: v for k, v in ui.items() if k.startswith("v_")}
    assert len(mine) == 14 and all(len(v) == 13 and all(v.values()) and all(("{lang}" in x) == (k == "v_go") for x in v.values()) for k, v in mine.items())


# a weak connection --------------------------------------------------------------------------------------------

@WIDTHS
def test_a_dropped_connection_comes_back_for_the_same_letter(site, online, page, width):
    n = []

    def cut(route):   # the request reaches Arzi, but its answer never reaches the page
        n.append(route.request.post_data)
        if len(n) == 1:
            route.fetch()
            return route.abort()
        route.continue_()
    page.route("**/api/ask", cut)
    write(page)
    assert len(n) == 2 and [w for w, _ in online["words"]].count("write") == 1, "the letter is paid for once"


@WIDTHS
def test_a_recording_that_could_not_be_sent_waits_for_try_again(site, online, page, width):
    page.route("**/api/ask", lambda r: r.abort())
    page.locator(".hero .mic").click()
    page.wait_for_selector("[data-state=hearing]")
    page.wait_for_timeout(500)
    page.locator(".hero .mic").click()
    again = page.locator(".hero .resend .btn")
    again.wait_for(timeout=20000)   # it tries by itself first
    shot(page, f"resend-{width}")
    page.unroute("**/api/ask")
    again.click()
    page.wait_for_selector(".sheet .page .line .ink")


@WIDTHS
def test_a_sheet_without_its_letter_offers_to_write_it(site, online, page, width, monkeypatch):
    real = main.letters.write
    monkeypatch.setattr(main.letters, "write", lambda *a, **k: 1 / 0)
    page.locator(".other .quiet").first.click()
    page.locator(".typed textarea").fill("add my son to the ration card")
    page.locator(".typed .go").click()
    again = page.locator(".sheet .unwritten .btn")
    again.wait_for()
    shot(page, f"unwritten-{width}")
    monkeypatch.setattr(main.letters, "write", real)
    again.click()
    page.wait_for_selector(".sheet .page .line .ink")
    assert page.locator(".unwritten").count() == 0


@WIDTHS
def test_a_page_opened_while_arzi_writes_waits_for_the_letter(site, online, page, width, monkeypatch):
    import threading
    go, real = threading.Event(), main.letters.write
    monkeypatch.setattr(main.letters, "write", lambda *a, **k: go.wait(8) and real(*a, **k))
    page.locator(".other .quiet").first.click()
    page.locator(".typed textarea").fill("add my son to the ration card")
    page.locator(".typed .go").click()
    page.wait_for_selector(".sheet .bones")
    page.reload()
    page.wait_for_selector(".sheet .bones")
    go.set()
    page.wait_for_selector(".sheet .page .line .ink")


@WIDTHS
def test_signs_of_life_do_not_disturb_the_page(site, online, page, width, monkeypatch):
    real = main.letters.write
    monkeypatch.setattr(main.jobs, "BEAT", .1)
    monkeypatch.setattr(main.letters, "write", lambda *a, **k: time.sleep(1) or real(*a, **k))
    write(page)


@WIDTHS
def test_a_file_that_is_too_big_is_not_sent_at_all(site, page, width):
    page.goto(site)
    sent = []
    page.on("request", lambda r: r.method == "POST" and sent.append(r.url))
    code = page.evaluate("""async () => { const {api} = await import('/static/core.js'), f = new FormData();
        f.set('image', new Blob([new Uint8Array(11 * 1024 * 1024)]), 'a.jpg'); try { await api('/api/notice', f); } catch (e) { return e.code; } }""")
    assert code == "big" and sent == []


@WIDTHS
def test_a_receipt_can_be_a_pdf(site, photo, page, width):
    write(page)
    photo["found"] = ({"number": "MH-4471", "date": clock.today().strftime("%d/%m/%Y")}, {})
    page.locator("aside > .btn.wide").click()
    with page.expect_file_chooser() as f:
        page.locator("dialog .btn.snapit").click()
    f.value.set_files({"name": "receipt.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7 receipt"})
    expect(page.locator("dialog .field input").first).to_have_value("MH-4471")
    shot(page, f"receipt-{width}")


@WIDTHS
def test_what_went_wrong_is_shown_in_front_of_an_open_dialog(site, photo, page, width):
    write(page)
    photo["look"], photo["found"] = {}, ({}, {})
    page.locator("aside > .btn.wide").click()
    with page.expect_file_chooser() as f:
        page.locator("dialog .btn.snapit").click()
    f.value.set_files(PIC)
    page.wait_for_selector("#toast.bad.on")
    page.wait_for_timeout(400)
    shot(page, f"unread-{width}")
    assert page.evaluate("document.querySelector('#toast').matches(':popover-open')"), "the dialog hides everything that is not in the top layer"
    assert page.locator("dialog .snapit").is_enabled() and page.locator("dialog .btn.strong").is_enabled(), "the number can still be typed"


@WIDTHS
def test_both_languages_are_chosen_beside_the_microphone_and_the_headline_says_them(site, online, page, width):
    mine, office = page.locator(".ways [data-do=mine]"), page.locator(".ways [data-do=office]")
    expect(mine).to_contain_text("English")
    expect(page.locator(".hero h1 span").first).to_contain_text("English")   # never a language that nobody chose
    expect(office).to_have_text("Where is the office?")
    assert office.bounding_box()["y"] < page.locator(".hero .mic").bounding_box()["y"] < 780
    shot(page, f"ways-{width}-before")
    office.click()
    shot(page, f"ways-{width}-states")
    page.locator(".tongues button", has_text="Tamil Nadu").click()
    expect(office).to_contain_text("Tamil Nadu")
    expect(office).to_contain_text("தமிழ்")
    expect(page.locator(".hero h1 span").nth(1)).to_contain_text("தமிழ்")
    mine.click()
    page.locator(".tongues button", has_text="Marathi").click()
    expect(page.locator(".hero h1 span").first).to_contain_text("मराठी")
    shot(page, f"ways-{width}-after")
    page.reload()
    expect(page.locator(".ways [data-do=office]")).to_contain_text("தமிழ்")


@WIDTHS
def test_the_letter_can_be_asked_for_in_another_language_than_the_states(site, online, page, width):
    sent = []
    page.on("request", lambda r: sent.append(r.post_data or "") if r.url.endswith("/api/ask") else None)
    page.locator(".ways [data-do=office]").click()
    page.locator(".tongues button", has_text="Tamil Nadu").click()
    page.locator(".ways [data-do=office]").click()
    page.locator(".tongues select").select_option("en-IN")
    expect(page.locator(".ways [data-do=office]")).to_contain_text("English")
    page.locator(".other .quiet").first.click()
    page.locator(".typed textarea").fill("add my son to the ration card")
    page.locator(".typed .go").click()
    page.wait_for_selector(".sheet .page .line .ink")
    assert 'name="state"\r\n\r\nTN' in sent[0] and 'name="office"\r\n\r\nen-IN' in sent[0]
    page.goto(site + "/#/")
    page.locator(".ways [data-do=office]").click()
    page.locator(".tongues button", has_text="Kerala").click()
    expect(page.locator(".ways [data-do=office]")).to_contain_text("മലയാളം")   # a new state starts with its own language


@pytest.mark.parametrize("width", [1366])
def test_without_a_key_typing_is_offered_once(site, page, width):
    expect(page.locator(".hero .mic")).to_contain_text("Type instead")
    assert page.locator(".hero").get_by_text("Type instead").locator("visible=true").count() == 1


# quick hands and slow answers ---------------------------------------------------------------------------------

SLOW_MIC = """{ const real = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices); window.mics = [];
  navigator.mediaDevices.getUserMedia = async x => { if (window.hold) await new Promise(ok => { (window.waiting ??= []).push(ok); }); const m = await real(x); mics.push(m); return m; };
  window.allow = () => { window.hold = false; (window.waiting ?? []).splice(0).forEach(ok => ok()); }; }"""


def until(page, js, seconds=3):
    """The page's own rules do not let Playwright's wait_for_function run."""
    end = time.monotonic() + seconds
    while not page.evaluate(js):
        assert time.monotonic() < end, js
        page.wait_for_timeout(50)


OPEN_MICS = "mics.flatMap(m => m.getTracks()).filter(x => x.readyState === 'live').length"


@WIDTHS
def test_a_second_blank_can_be_typed_while_the_first_is_being_saved(site, online, page, width, monkeypatch):
    write(page)
    quick = main.sc.translate
    monkeypatch.setattr(main.sc, "translate", lambda *a, **k: time.sleep(.8) or quick(*a, **k))
    line = page.locator(".page").first.locator("[data-id=me]")
    line.locator(".blank").first.click()
    page.keyboard.type("Sunita Patil")
    line.locator(".blank").first.click()   # the address, at once
    page.keyboard.type("Vadgaon", delay=250)
    page.keyboard.type(" village")
    page.keyboard.press("Enter")
    expect(line.locator(".blank, .fill")).to_have_count(0)
    assert "Sunita Patil" in line.inner_text() and "Vadgaon village" in line.inner_text()


@WIDTHS
def test_closing_the_question_when_turns_the_microphone_off(site, online, page, width):
    page.evaluate(SLOW_MIC)
    write(page)
    page.locator(".today .btn.line").nth(1).click()
    page.locator("dialog .btn.sun").click()
    expect(page.locator("dialog .btn.sun span")).to_have_text("Listening")
    assert page.evaluate(OPEN_MICS) == 1
    page.locator("dialog .x").click()
    until(page, f"{OPEN_MICS} === 0")


@WIDTHS
@pytest.mark.parametrize("key", [".bar .mic", ".empty .btn", "counter"])
def test_leaving_before_the_microphone_is_allowed_leaves_it_off(site, online, page, width, key):
    page.evaluate(SLOW_MIC)
    write(page)
    if key == "counter":
        page.locator(".head a[href$=counter]").click()
        key = ".side.me .talkkey"
    page.evaluate("window.hold = true")
    page.locator(key).click()
    until(page, "window.waiting?.length === 1")
    page.evaluate("location.hash = '#/work'")
    page.wait_for_selector(".shelf")
    page.evaluate("allow()")
    until(page, "mics.length === 1")
    page.wait_for_timeout(400)
    assert page.evaluate(OPEN_MICS) == 0


@WIDTHS
def test_two_quick_taps_open_one_microphone(site, online, page, width):
    page.evaluate(SLOW_MIC)
    write(page)
    page.evaluate("window.hold = true")
    page.locator(".empty .btn").click()
    page.locator(".empty .btn").click()
    page.evaluate("allow()")
    page.wait_for_selector(".empty.hearing")
    page.wait_for_timeout(300)
    assert page.evaluate(OPEN_MICS) == 1


@WIDTHS
def test_a_microphone_that_stops_by_itself_still_sends_what_was_heard(site, online, page, width):
    page.evaluate(SLOW_MIC)
    write(page)
    page.locator(".bar .mic").click()
    page.wait_for_selector(".bar.hearing")
    page.wait_for_timeout(900)
    page.evaluate("mics.forEach(m => m.getTracks().forEach(x => x.stop()))")   # a phone call, or a headset pulled out
    page.wait_for_timeout(300)
    with page.expect_request("**/api/ask") as sent:
        page.locator(".bar .mic").click()
    assert b'name="audio"' in sent.value.post_data_buffer
    page.wait_for_selector(".sheet .bar:not(.busy)")


@WIDTHS
def test_a_line_can_be_changed_in_a_browser_without_plain_text_editing(site, online, page, width):
    page.evaluate("""{ const d = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'contentEditable');
        Object.defineProperty(HTMLElement.prototype, 'contentEditable', {...d, set(v) { if (v === 'plaintext-only') throw new DOMException('no', 'SyntaxError'); d.set.call(this, v); }}); }""")
    write(page)
    line = page.locator(".page").first.locator("[data-id=r1]")
    line.click(position={"x": 6, "y": 8})
    if width < 1080:
        line.click(position={"x": 6, "y": 8})
    page.wait_for_selector(".tools")
    page.keyboard.type(" Thank you")
    page.keyboard.press("Enter")
    expect(line).to_contain_text("Thank you")


@pytest.mark.parametrize("lang", ["ta-IN", "ml-IN", "kn-IN", "te-IN"])
def test_long_words_fit_a_small_phone(browser, site, lang):
    page = browser.new_page(viewport={"width": 360, "height": 740}, reduced_motion="reduce")
    page.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.add_init_script(f"localStorage.setItem('arzi-lang', '{lang}'); localStorage.setItem('arzi-picked', '1')")
    cut = "[...document.querySelectorAll('.today .btn, .shows button')].filter(b => b.scrollWidth > b.clientWidth + 1 || b.getBoundingClientRect().right > innerWidth).map(b => b.innerText)"
    broken = """[...document.querySelectorAll('.today .btn span, .shows b')].flatMap(e => [...(e.firstChild?.data ?? '').matchAll(/\\S+/g)].filter(m => {
        const r = document.createRange(); r.setStart(e.firstChild, m.index); r.setEnd(e.firstChild, m.index + m[0].length); return new Set([...r.getClientRects()].map(x => Math.round(x.top / 8))).size > 1; }).map(m => m[0]))"""
    page.goto(site)
    page.locator(".other .quiet").last.click()
    page.wait_for_selector(".shows button")
    assert page.evaluate(cut) == [] and page.evaluate(broken) == []
    made = page.evaluate(f"fetch('/api/examples/notice?lang={lang}', {{method: 'POST'}}).then(r => r.json()).then(c => c.id)")
    page.goto(f"{site}/#/work/{made}/letter")
    page.reload()
    page.wait_for_selector(".today .btn")
    assert page.evaluate(cut) == [] and page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate(broken) == [], "a word is cut in two"
    letter = page.evaluate(f"fetch('/api/examples/ex1?lang={lang}', {{method: 'POST'}}).then(r => r.json()).then(c => c.id)")
    page.goto(f"{site}/#/work/{letter}/counter")
    assert page.locator(".counter .turn").get_attribute("aria-label")
    page.close()
