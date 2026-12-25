"""The whole server, as the page uses it."""
import json

import pytest
from fastapi.testclient import TestClient

from app import limits, main, sarvam_client as sc
from app.config import Settings


def events(r):
    assert r.status_code == 200, r.text
    return {e["type"]: e for e in map(json.loads, r.text.strip().split("\n"))}


def ask(web, text="add my son to the ration card", **k):
    return events(web.post("/api/ask", data={"text": text, "lang": "en-IN", **k}))


def test_a_request_streams_its_parts_and_is_saved(web, online):
    e = ask(web)
    assert set(e) == {"heard", "case", "answer", "letter", "say", "done"}
    cid = e["case"]["case"]["id"]
    full = web.get(f"/api/cases/{cid}").json()
    assert full["letter"]["copies"][0]["lang"] == "ta-IN" and full["steps"][0]["do"] == "Fill Form 8" and full["clock"]["submitted"] is None
    assert [c["id"] for c in web.get("/api/cases").json()] == [cid]


def test_speech_goes_the_same_way(web, online):
    e = events(web.post("/api/ask", files={"audio": ("a.webm", b"x")}, data={"lang": "auto"}))
    assert e["heard"]["text"] == "add my son to the ration card" and e["heard"]["lang"] == "en-IN" and "letter" in e


def test_a_spoken_id_number_never_comes_back_or_is_saved(web, online, fresh):
    online["heard"] = ("माझा आधार नंबर 1234 5678 9012 आहे, मुलाचं नाव रेशन कार्डात घाला", "mr-IN")
    r = web.post("/api/ask", files={"audio": ("a.webm", b"x")}, data={"lang": "mr-IN"})
    assert "5678" not in r.text and events(r)["heard"]["note"] and "5678" not in main.S.db_path.read_bytes().decode("latin-1")


def test_silence_is_said_plainly(web, online):
    online["heard"] = ("  ", "en-IN")
    e = events(web.post("/api/ask", files={"audio": ("a.webm", b"x")}))
    assert set(e) == {"empty"}


def test_someone_else_cannot_open_or_change_my_paperwork(web, online):
    cid = ask(web)["case"]["case"]["id"]
    other = TestClient(main.app)
    assert other.get("/api/cases").json() == []
    for r in (other.get(f"/api/cases/{cid}"), other.post(f"/api/cases/{cid}/submitted", json={"date": "2026-12-26"}), other.delete(f"/api/cases/{cid}"),
              other.get(f"/api/cases/{cid}/reminder.ics"), other.post(f"/api/cases/{cid}/line", json={"copy": 0, "line": "r0", "text": "x"})):
        assert r.status_code == 404


def test_the_session_is_a_secret_the_page_cannot_read(web, online):
    r = web.post("/api/ask", data={"text": "hi", "lang": "en-IN"})
    c = r.headers["set-cookie"]
    assert "HttpOnly" in c and "SameSite=Lax" in c and len(c.split("arzi=")[1].split(";")[0]) >= 40


def test_other_websites_cannot_send_requests_for_me(web, online):
    r = web.post("/api/ask", data={"text": "hi"}, headers={"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"})
    assert r.status_code == 403


def test_tick_a_step_and_make_one_smaller(web, online):
    cid = ask(web)["case"]["case"]["id"]
    assert web.post(f"/api/cases/{cid}/steps/0", json={"done": True}).json()["steps"][0]["done"]
    online["json"]["smaller"] = {"steps": [{"do": "Find the birth certificate", "minutes": 5}, {"do": "Write the name on the form", "minutes": 5}]}
    steps = web.post(f"/api/cases/{cid}/steps/1/smaller").json()["steps"]
    assert [x["do"] for x in steps] == ["Fill Form 8", "Find the birth certificate", "Write the name on the form"] and steps[0]["done"]


def test_a_step_that_cannot_be_split_safely_stays(web, online):
    cid = ask(web)["case"]["case"]["id"]
    online["json"]["smaller"] = {"steps": [{"do": "Pay 500 rupees", "minutes": 5}, {"do": "Go", "minutes": 5}]}
    online["wrong"] = ["Pay 500"]
    r = web.post(f"/api/cases/{cid}/steps/1/smaller")
    assert r.status_code == 200 and len(r.json()["steps"]) == 2 and r.json()["same"] is True


def test_a_blank_filled_in_one_language_appears_in_the_other(web, online):
    cid = ask(web, lang="hi-IN")["case"]["case"]["id"]
    d = web.post(f"/api/cases/{cid}/line", json={"copy": 1, "line": "me", "text": "मेरा नाम सलीम अंसारी है। मेरा पता [[पूरा पता]] है।"}).json()
    office, mine = d["letter"]["copies"]
    assert mine["lines"][0]["text"] == "मेरा नाम सलीम अंसारी है। मेरा पता [[पूरा पता]] है।"
    assert office["lines"][0]["text"].startswith("ta:") and "[[" in office["lines"][0]["text"]


def test_an_edited_line_never_keeps_an_id_number(web, online):
    cid = ask(web)["case"]["case"]["id"]
    d = web.post(f"/api/cases/{cid}/line", json={"copy": 1, "line": "me", "text": "My Aadhaar is 1234 5678 9012"}).json()
    assert "5678" not in json.dumps(d)


def test_the_office_language_can_be_changed(web, online):
    cid = ask(web)["case"]["case"]["id"]
    d = web.post(f"/api/cases/{cid}/office", json={"lang": "hi-IN"}).json()
    assert [c["lang"] for c in d["letter"]["copies"]] == ["hi-IN", "en-IN"] and d["office_lang"] == "hi-IN"


def test_submitting_starts_the_clock_and_silence_writes_the_appeal(web, online, monkeypatch):
    from datetime import date
    from app import clock
    online["service"] = "rti"
    cid = ask(web, "how much was spent on our road")["case"]["case"]["id"]
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 7))
    d = web.post(f"/api/cases/{cid}/submitted", json={"date": "2026-12-26", "receipt": "RTI/22"}).json()
    assert d["clock"]["left"] == 18 and d["receipt"] == "RTI/22" and [e["kind"] for e in d["events"]][-1] == "submitted"
    assert web.post(f"/api/cases/{cid}/reply", json={"result": "none"}).status_code == 409      # the office still has 18 days
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 27))
    n = web.post(f"/api/cases/{cid}/reply", json={"result": "none"}).json()
    assert n["id"] != cid and "First appeal" in n["letter"]["subject_en"] and n["parent"] == cid and n["steps"]
    assert web.get(f"/api/cases/{cid}").json()["next"] == n["id"]


def test_the_next_letter_can_be_read_while_the_office_still_has_time(web, online, monkeypatch):
    from datetime import date
    from app import clock
    online["service"] = "rti"
    cid = ask(web, "how much was spent on our road", lang="hi-IN", state="KA")["case"]["case"]["id"]
    assert web.get(f"/api/cases/{cid}").json()["ahead"] is None                                # nothing was submitted yet
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 7))
    d = web.post(f"/api/cases/{cid}/submitted", json={"date": "2026-12-26"}).json()
    assert [c["lang"] for c in d["ahead"]["copies"]] == ["kn-IN", "hi-IN"] and "19(1)" in d["ahead"]["copies"][1]["subject"]
    assert b"19(1)" in web.get(f"/api/cases/{cid}/copies/1/say?ahead=1").content                # and heard
    assert web.post(f"/api/cases/{cid}/reply", json={"result": "done"}).json()["ahead"] is None
    assert web.get(f"/api/cases/{cid}/copies/1/say?ahead=1").status_code == 404


def test_the_list_says_what_is_next_and_when(web, online):
    from datetime import datetime, timedelta
    cid = ask(web)["case"]["case"]["id"]
    web.post(f"/api/cases/{cid}/steps/0", json={"done": True})
    at = (datetime.now() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    web.post(f"/api/cases/{cid}/plan", data={"step": 1, "at": at.isoformat()})
    b = web.get("/api/cases").json()[0]
    assert b["next_do"] == "Go to the office" and [(x["do"], x["at"][:16]) for x in b["plans"]] == [("Go to the office", at.isoformat()[:16])]


def test_the_reason_for_the_time_limit_is_in_my_language(web, online):
    online["service"] = "rti"
    c = ask(web, "how much was spent on our road", lang="hi-IN")["case"]["case"]["clock"]
    assert c["days"] == 30 and "धारा 7(1)" in c["why"]


def test_a_date_that_makes_no_sense_is_refused(web, online):
    cid = ask(web)["case"]["case"]["id"]
    for bad in ("2031-01-01", "1999-01-01", "tomorrow"):
        assert web.post(f"/api/cases/{cid}/submitted", json={"date": bad}).status_code == 422


def test_a_reply_that_settles_it_closes_the_case(web, online):
    cid = ask(web)["case"]["case"]["id"]
    assert web.post(f"/api/cases/{cid}/reply", json={"result": "done"}).json()["closed"]


def test_a_reminder_for_a_step_rings_on_the_phone(web, online):
    cid = ask(web)["case"]["case"]["id"]
    online["json"]["when"] = {"at": __import__("datetime").datetime.now().replace(microsecond=0).isoformat()[:10] + "T23:59"}
    r = web.post(f"/api/cases/{cid}/plan", data={"text": "tonight", "step": 0})
    assert r.status_code == 200 and r.json()["steps"][0]["at"].endswith("+05:30")
    ics = web.get(f"/api/cases/{cid}/reminder.ics")
    assert ics.headers["content-type"].startswith("text/calendar") and "BEGIN:VALARM" in ics.text and "Fill Form 8" in ics.text
    online["json"]["when"] = {"at": ""}
    assert web.post(f"/api/cases/{cid}/plan", data={"text": "hm", "step": 0}).status_code == 422


def test_only_arzis_own_words_are_spoken(web, online):
    e = ask(web)
    r = web.get(f"/api/say/{e['say']['id']}")
    assert r.headers["content-type"] == "audio/mpeg" and r.content.startswith(b"ID3") and b"Form 8" in r.content
    assert web.get("/api/say/abc").status_code == 404
    cid = e["case"]["case"]["id"]
    assert b"ration card" in web.get(f"/api/cases/{cid}/copies/1/say").content and web.get(f"/api/cases/{cid}/copies/0/say").status_code == 200
    assert web.get(f"/api/cases/{cid}/copies/7/say").status_code == 404


def test_languages_without_a_voice_say_so_instead_of_failing(web, online):
    e = ask(web, lang="sat-IN")
    assert "say" not in e and web.get(f"/api/cases/{e['case']['case']['id']}/copies/1/say").status_code == 404


def test_delete_one_and_delete_everything(web, online):
    a = ask(web)["case"]["case"]["id"]
    assert web.delete(f"/api/cases/{a}").status_code == 204 and web.get("/api/cases").json() == []
    ask(web)
    assert web.delete("/api/me").json() == {"deleted": 1} and web.get("/api/cases").json() == []


def test_too_many_requests_are_slowed_down(web, online, monkeypatch):
    monkeypatch.setattr(main, "S", Settings(api_key="k", db_path=main.S.db_path, per_minute=3))
    codes = [web.post("/api/ask", data={"text": "hi", "lang": "en-IN"}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_spending_stops_at_the_daily_limit(web, online, fresh, monkeypatch):
    monkeypatch.setattr(main, "S", Settings(api_key="k", db_path=main.S.db_path, daily_rupees=5))
    fresh.meter("think", "x", 1, 5.01, 10, True)
    r = web.post("/api/ask", data={"text": "hi", "lang": "en-IN"})
    assert r.status_code == 429 and r.json()["detail"] == "budget"


def test_big_and_empty_uploads(web, online):
    assert web.post("/api/ask", files={"audio": ("a.webm", b"x" * (main.MAX_UPLOAD + 1))}).status_code == 413
    assert web.post("/api/ask", data={"text": "  "}).status_code == 422
    assert web.post("/api/ask", data={}).status_code == 422


def test_without_a_key_typed_text_still_works_and_voice_says_why(web):
    e = ask(web, "PAN card correction")
    assert e["case"]["case"]["service"] == "pan_correction" and e["letter"]["letter"]["by"] == "template"
    assert web.post("/api/ask", files={"audio": ("a.webm", b"x")}).json()["detail"] == "no_key"


def test_pages_carry_security_headers(web):
    h = web.get("/").headers
    assert "default-src 'self'" in h["content-security-policy"] and "unsafe-eval" not in h["content-security-policy"].replace("wasm-unsafe-eval", "")
    assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "same-origin" and "microphone=(self)" in h["permissions-policy"]
    assert web.get("/api/cases").headers["cache-control"] == "no-store"


def test_setup_tells_the_page_what_exists(web):
    d = web.get("/api/setup").json()
    assert len(d["langs"]) == 23 and len(d["states"]) == 36 and d["online"] is False
    assert {"id": "rti", "title": "Ask an office for information (RTI)"} in [{"id": x["id"], "title": x["title"]} for x in d["services"]]


def test_an_unexpected_failure_is_not_a_blank_page(web, online, monkeypatch):
    from app import agent
    monkeypatch.setattr(agent, "ask", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret detail")))
    r = web.post("/api/ask", data={"text": "hi", "lang": "en-IN"})
    assert "secret detail" not in r.text and events(r)["error"]
