"""A photo of a notice becomes work with a deadline and a reply."""
import json
from datetime import date

import pytest

from app import clock, notice, sarvam_client as sc

FOUND = ({"from_office": "Municipal Corporation, Pune", "subject": "Property tax due", "asks": "Pay the tax or show the receipt", "deadline": "10/01/2027",
          "notice_date": "20/12/2026", "reference": "PT/2026/118", "amount": "4,200"}, {})
READ = {"from": "Municipal Corporation, Pune", "about": "Property tax due", "asks": ["Pay the tax of 4,200 rupees", "Or show the receipt"],
        "deadline": "2027-01-10", "date": "2026-12-20", "reference": "PT/2026/118"}


def events(r):
    assert r.status_code == 200, r.text
    return {e["type"]: e for e in map(json.loads, r.text.strip().split("\n"))}


@pytest.fixture
def photo(online, monkeypatch):
    monkeypatch.setattr(sc, "extract", lambda *a, **k: online.get("found", FOUND))
    monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 25))
    online["json"]["notice"] = READ
    online["draft"] = {**online["draft"], "subject": "Reply to notice PT/2026/118", "request": ["Please accept the receipt."], "office": "", "state": ""}
    return online


def send(web, lang="hi-IN", **k):
    return web.post("/api/notice", files={"image": ("n.jpg", b"\xff\xd8x")}, data={"lang": lang, **k})


def test_a_notice_becomes_work_with_a_deadline_and_a_reply(web, photo):
    e = events(send(web))
    n = e["notice"]["notice"]
    assert n["deadline"] == "2027-01-10" and n["left"] == 16 and [a["do"] for a in e["answer"]["steps"]][0].startswith("hi:Pay the tax")
    assert "letter" not in e and len(e["choices"]["items"]) == 3      # Arzi asks what to say before it writes a reply
    cid = e["case"]["case"]["id"]
    r = events(web.post("/api/ask", data={"text": "I have already paid it", "lang": "en-IN", "case": cid}))
    assert r["case"]["case"]["id"] == cid and r["letter"]["letter"]["to_en"] == "Municipal Corporation, Pune"
    assert "PT/2026/118" in dict(photo["words"])["write"] and "already paid" in dict(photo["words"])["write"]
    full = web.get(f"/api/cases/{cid}").json()
    assert full["letter"]["lines_en"][1][1] == "This is a reply to your notice number PT/2026/118, dated 20 December 2026." and full["notice"]["reference"] == "PT/2026/118"
    assert full["steps"][0]["do"].endswith("4,200 rupees")      # what the notice asks stays on the list


def test_days_instead_of_a_date_are_counted_from_the_notice(web, photo):
    photo["found"] = ({**FOUND[0], "deadline": "within 15 days"}, {})
    photo["json"]["notice"] = {**READ, "deadline": "", "days": 15}
    n = events(send(web))["notice"]["notice"]
    assert n["deadline"] == "2027-01-04" and n["counted"] is True


def test_the_page_can_show_where_it_was_read(web, photo):
    where = {"deadline": {"confidence": 0.98, "sources": [{"page_num": 1, "region_norm": [0.1, 0.4, 0.5, 0.45]}]}}
    photo["found"] = (FOUND[0], where)
    assert events(send(web))["notice"]["notice"]["boxes"] == [{"field": "deadline", "box": [0.1, 0.4, 0.5, 0.45], "sure": 0.98}]


def test_a_deadline_that_is_not_on_the_paper_is_dropped(web, photo):
    photo["json"]["notice"] = {**READ, "deadline": "2027-03-31"}
    assert events(send(web))["notice"]["notice"]["deadline"] == "2027-01-10"      # the printed date wins
    photo["found"] = ({**FOUND[0], "deadline": ""}, {})
    n = events(send(web))["notice"]["notice"]
    assert n["deadline"] is None and n["left"] is None


def test_a_printed_date_does_not_depend_on_the_model(web, photo):
    photo["json"]["notice"] = {**READ, "deadline": "", "date": "2022-12-20"}
    n = events(send(web))["notice"]["notice"]
    assert n["deadline"] == "2027-01-10" and n["date"] == "2026-12-20"


@pytest.mark.parametrize("bad", [{"from_office": "नमुना नगरपालिका", "asks": "सदर रक्कम भरावी. पावती सादर करावी."}, {**READ, "about": "...", "asks": ["...", "..."]},
                                 {**READ, "from": "नमुना नगरपालिका, with the place"}, {}])
def test_when_the_model_answers_badly_the_printed_words_are_translated(web, photo, bad):
    photo["found"] = ({**FOUND[0], "from_office": "नमुना नगरपालिका", "subject": "मालमत्ता कराबाबत", "asks": "Pay the tax. Show the receipt."}, {})
    photo["json"]["notice"] = bad
    e = events(send(web))
    assert [x["en"] for x in e["answer"]["steps"]][:2] == ["en:Pay the tax", "Show the receipt"] and e["notice"]["notice"]["from"] == "en:नमुना नगरपालिका"


def test_one_long_ask_is_still_a_sentence(web, photo):
    photo["json"]["notice"] = {**READ, "asks": "Pay the tax of 4,200 rupees. Or show the receipt."}
    assert [x["en"] for x in events(send(web))["answer"]["steps"]][:2] == ["Pay the tax of 4,200 rupees", "Or show the receipt"]


@pytest.mark.parametrize("written,iso", [("10/01/2027", "2027-01-10"), ("दि. १०-०१-२७ पर्यंत", "2027-01-10"), ("on or before 10th January, 2027", "2027-01-10"), ("01/01/2027 to 10.1.2027", "2027-01-10"),
                                         ("within 15 days", None), ("31/02/2027", None), ("", None)])
def test_a_date_is_read_by_the_code(written, iso):
    assert notice.printed_date(written) == iso


@pytest.mark.parametrize("written,iso", [("10/01/2027", "2027-01-10"), ("10-1-27", "2027-01-10"), ("१०/०१/२०२७", "2027-01-10"), ("10 January 2027", "2027-01-10"), ("10.01.2027", "2027-01-10")])
def test_the_ways_a_date_is_written(written, iso):
    assert notice.on_paper(iso, written)


def test_advice_the_paper_does_not_give_is_dropped(web, photo):
    photo["wrong"] = ["Or show the receipt"]
    assert not any("receipt" in x["en"] and "show" in x["en"] for x in events(send(web))["answer"]["steps"])


def test_id_numbers_on_the_paper_are_removed(web, photo):
    photo["found"] = ({**FOUND[0], "asks": "Aadhaar 1234 5678 9012 pay"}, {})
    photo["json"]["notice"] = {**READ, "asks": ["Bring Aadhaar 1234 5678 9012"]}
    assert "5678" not in send(web).text and "5678" not in json.dumps(photo["words"])


def test_a_photo_that_cannot_be_read_says_what_to_do(web, photo, monkeypatch):
    for found in (({}, {}), None):
        monkeypatch.setattr(sc, "extract", (lambda *a, **k: found) if found else (lambda *a, **k: (_ for _ in ()).throw(TimeoutError())))
        assert set(events(send(web))) == {"unread"}


def test_only_pictures_and_pdfs(web, photo):
    r = web.post("/api/notice", files={"image": ("n.exe", b"MZ")}, data={"lang": "hi-IN"})
    assert r.status_code == 415
