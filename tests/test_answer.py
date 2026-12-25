"""The office's answer, compared with what was asked, and the next letter that says what is still open."""
from datetime import date

import pytest

from app import clock, sarvam_client as sc
from tests.test_api import ask

CAME = ({"from_office": "Municipal Corporation, Pune", "answer": "12,40,000 rupees were spent on the road.", "date": "15/01/2027", "reference": "RTI/88"}, {})


@pytest.fixture
def sent(web, online, monkeypatch):
    online["service"] = "rti"
    online["draft"] = {**online["draft"], "subject": "Work on our road", "request": ["Please state how much was spent on the road.", "Please state the name of the contractor."], "state": "Maharashtra"}
    cid = ask(web, "how much was spent on our road and who was the contractor", lang="hi-IN", state="MH")["case"]["case"]["id"]
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 18))
    web.post(f"/api/cases/{cid}/submitted", json={"date": "2026-12-26"})
    monkeypatch.setattr(sc, "extract", lambda *a, **k: online.get("found", CAME))
    online["json"]["came"] = {"says": ["12,40,000 rupees were spent on the road", ""]}
    online["wrong"] = ["REQUEST: Please state how much"]      # the checker says yes: this one is answered
    return cid


def photo(web, cid):
    return web.post(f"/api/cases/{cid}/came", files={"image": ("a.jpg", b"\xff\xd8x")})


def test_each_request_is_marked_answered_or_not(web, sent):
    d = photo(web, sent).json()
    came = d["came"]
    assert [p["answered"] for p in came["points"]] == [True, False] and came["date"] == "2027-01-15" and came["reference"] == "RTI/88"
    assert came["points"][0]["says"].startswith("hi:") and came["points"][1]["says"] == ""
    mine = {l["id"]: l["text"] for l in d["letter"]["copies"][-1]["lines"]}
    assert "contractor" in mine[came["points"][1]["id"]] and d["events"][-1]["kind"] == "came" and not d["closed"]


def test_the_appeal_names_the_reply_and_what_it_left_out(web, sent):
    photo(web, sent)
    n = web.post(f"/api/cases/{sent}/reply", json={"result": "refused"}).json()
    en = " ".join(t for _, t in n["letter"]["lines_en"])
    assert "RTI/88" in en and "15 January 2027" in en and "not answered: Please state the name of the contractor." in en and "how much was spent" not in en
    for c in n["letter"]["copies"]:      # the person's own sentence, as it already stands in each copy
        assert any("contractor" in l["text"] and l["text"].count(c["lang"][:2] + ":") <= 1 for l in c["lines"])


def test_without_a_photo_the_appeal_is_as_before(web, sent):
    n = web.post(f"/api/cases/{sent}/reply", json={"result": "refused"}).json()
    assert clock.CAME in [t for _, t in n["letter"]["lines_en"]]


def test_an_office_without_a_time_limit_is_asked_for_its_reason(web, sent, online):
    online["service"] = "application"
    online["draft"] = {**online["draft"], "request": ["Please repair the street light."]}
    cid = ask(web, "repair the street light", lang="hi-IN", state="MH")["case"]["case"]["id"]
    web.post(f"/api/cases/{cid}/submitted", json={"date": "2027-01-10"})
    online["wrong"] = []
    photo(web, cid)
    n = web.post(f"/api/cases/{cid}/reply", json={"result": "refused"}).json()
    assert n["service"] == "rti" and "Please state the reason recorded for not doing this: Please repair the street light." in [t for _, t in n["letter"]["lines_en"]]


def test_what_the_letter_does_not_say_is_not_shown(web, sent, online):
    online["wrong"] = [*online["wrong"], "SENTENCE: 12,40,000"]
    assert photo(web, sent).json()["came"]["points"][0]["says"] == ""


def test_an_id_number_in_the_answer_is_not_kept(web, sent, online):
    online["found"] = ({**CAME[0], "answer": "Aadhaar 2345 6789 0124. 12,40,000 rupees were spent."}, {})
    assert "6789" not in str(photo(web, sent).json())


def test_a_photo_without_words_and_paperwork_not_yet_submitted(web, sent, online):
    online["found"] = ({}, {})
    assert photo(web, sent).json()["detail"] == "unread"
    cid = ask(web, "another road", lang="hi-IN", state="KA")["case"]["case"]["id"]
    assert cid != sent and photo(web, cid).json()["detail"] == "early"


def test_a_file_that_is_no_photo(web, sent):
    assert web.post(f"/api/cases/{sent}/came", files={"image": ("a.txt", b"hello")}).status_code == 415


def test_the_letter_waiting_on_the_clock_page_follows_the_answer(web, online):
    """Once an answer has come, the page must not show a letter that says no reply was received."""
    from app import agent
    d = web.post("/api/examples/answer?lang=en-IN").json()
    text = " ".join(x["text"] for x in d["ahead"]["copies"][-1]["lines"])
    asked = {x["id"]: x["text"] for x in d["letter"]["copies"][-1]["lines"]}
    assert "no reply has been received" not in text
    for p in d["came"]["points"]:
        assert (f"This request was not answered: {asked[p['id']]}" in text) is not p["answered"]
    assert agent.ahead({**d, "came": {**d["came"], "points": [{**p, "answered": True} for p in d["came"]["points"]]}}, None) is None


def test_an_example_happened_in_order(web, online):
    d = web.post("/api/examples/answer?lang=en-IN").json()
    days = [e["on"] for e in d["events"]]
    assert days == sorted(days) and d["events"][-1]["on"] == d["came"]["date"] and "about information" not in d["letter"]["subject_en"].lower()
