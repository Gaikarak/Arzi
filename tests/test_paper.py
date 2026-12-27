"""A photo of any paper: what kind it is decides what Arzi does with it."""
import json
from datetime import date

import pytest

from app import clock, main, sarvam_client as sc
from tests.test_api import ask, events
from tests.test_notice import FOUND, READ, photo, send  # noqa: F401


def test_a_bill_offers_the_answers_that_fit_a_bill(web, photo):
    photo["look"] = {"kind": "bill"}
    e = events(send(web, "en-IN"))
    assert e["notice"]["notice"]["kind"] == "bill" and any("in parts" in x for x in e["choices"]["items"])


def test_a_refusal_offers_to_ask_for_the_reason(web, photo):
    photo["look"] = {"kind": "refusal"}
    assert any("reason" in x for x in events(send(web, "en-IN"))["choices"]["items"])


def test_a_form_becomes_a_list_of_what_to_write_in_each_box(web, photo, monkeypatch):
    monkeypatch.setattr(sc, "extract", lambda *a, **k: pytest.fail("a form needs no second reading"))
    photo["look"] = {"kind": "form", "about": "Application for a water connection", "from": "Municipal Council", "boxes": [
        {"box": "Name of applicant", "write": "Your full name"}, {"box": "Property number", "write": "The number on your tax bill"}, {"box": "", "write": ""}, "junk"]}
    e = events(send(web, "en-IN"))
    steps = [x["do"] for x in e["answer"]["steps"]]
    assert steps[:2] == ["Name of applicant: Your full name", "Property number: The number on your tax bill"] and len(steps) == 3 and "choices" not in e
    full = web.get(f"/api/cases/{e['case']['case']['id']}").json()
    assert full["title"] == "Application for a water connection" and full["notice"]["kind"] == "form" and len(web.get("/api/cases").json()) == 1


def test_an_identity_paper_is_not_kept(web, photo, monkeypatch):
    monkeypatch.setattr(sc, "extract", lambda *a, **k: pytest.fail("an identity paper is not read"))
    photo["look"] = {"kind": "identity", "about": "Aadhaar card of 1234 5678 9012"}
    r = send(web, "en-IN")
    assert "identity paper" in events(r)["reply"]["text"] and "5678" not in r.text and web.get("/api/cases").json() == []
    assert "Tell me what you need an office to do" in events(r)["reply"]["text"], "a licence that is lost or wrong is why they are here: say what comes next"


def test_a_receipt_on_the_first_page_asks_which_paperwork_it_belongs_to(web, photo):
    cid = ask(web)["case"]["case"]["id"]
    photo["look"] = {"kind": "receipt", "date": "24/12/2026", "number": "MH-4471"}
    e = events(send(web, "en-IN"))["receipt"]
    assert e["date"] == "2026-12-24" and e["number"] == "MH-4471" and [c["id"] for c in e["cases"]] == [cid]


def snap(web, cid):
    return web.post(f"/api/cases/{cid}/receipt", files={"image": ("r.jpg", b"\xff\xd8x")})


def test_the_receipts_number_and_date_are_read_but_not_saved_before_the_person_agrees(web, photo):
    cid = ask(web)["case"]["case"]["id"]
    photo["look"] = {"kind": "receipt", "date": "दि. २४/१२/२०२६", "number": "MH-4471"}
    assert snap(web, cid).json() == {"date": "2026-12-24", "number": "MH-4471"}
    assert web.get(f"/api/cases/{cid}").json()["submitted"] is None


@pytest.mark.parametrize("printed", ["24/12/2027", "24/12/2020", "tomorrow", ""])
def test_a_date_that_cannot_be_the_day_of_submitting_is_left_out(web, photo, printed):
    cid = ask(web)["case"]["case"]["id"]
    photo["look"] = {"kind": "receipt", "date": printed, "number": "A1"}
    assert snap(web, cid).json() == {"date": None, "number": "A1"}


def test_a_receipt_with_nothing_on_it_says_so(web, photo):
    cid = ask(web)["case"]["case"]["id"]
    photo["look"] = {"kind": "receipt", "number": "1234 5678 9012"}
    assert snap(web, cid).status_code == 422


def test_when_the_picture_model_is_down_a_notice_is_read_as_before(web, photo, monkeypatch):
    monkeypatch.setattr(sc, "look", lambda *a, **k: (_ for _ in ()).throw(sc.Busy("look")))
    assert events(send(web, "en-IN"))["notice"]["notice"]["deadline"] == "2027-01-10"


@pytest.mark.parametrize("odd", [{"kind": "poem"}, {"kind": "form", "boxes": []}, {"kind": 7}, [], None])
def test_an_answer_that_makes_no_sense_is_read_as_a_notice(web, photo, odd):
    photo["look"] = odd
    assert "notice" in events(send(web, "en-IN"))


def test_a_box_without_an_explanation_is_still_listed(web, photo):
    photo["look"] = {"kind": "form", "about": "Water connection", "from": "", "boxes": [{"box": "Mobile number", "write": ""}]}
    assert events(send(web, "en-IN"))["answer"]["steps"][0]["do"] == "Mobile number"


def _receipt(web, data=b"\xff\xd8photo", name="r.jpg"):
    cid = ask(web)["case"]["case"]["id"]
    return web.post(f"/api/cases/{cid}/receipt", files={"image": (name, data)})


def test_a_receipt_can_be_a_pdf(web, photo):
    photo["found"] = ({"number": "MH-4471", "date": "24/12/2026"}, {})
    r = _receipt(web, b"%PDF-1.7 receipt", "r.pdf")
    assert (r.status_code, r.json()) == (200, {"date": "2026-12-24", "number": "MH-4471"})


@pytest.mark.parametrize("look", [{}, {"kind": "letter"}, {"kind": "receipt", "date": "", "number": ""}])
def test_a_photo_that_the_first_model_cannot_read_is_read_word_for_word(web, photo, look):
    photo["look"], photo["found"] = look, ({"number": "MH-4471", "date": ""}, {})
    r = _receipt(web)
    assert (r.status_code, r.json()) == (200, {"date": None, "number": "MH-4471"})


def test_an_identity_paper_given_as_a_receipt_is_not_read_further(web, photo, monkeypatch):
    monkeypatch.setattr(sc, "extract", lambda *a, **k: pytest.fail("an identity paper is not read"))
    photo["look"] = {"kind": "identity"}
    assert _receipt(web).status_code == 422


def test_a_receipt_never_brings_an_id_number(web, photo):
    photo["found"] = ({"number": "2345 6789 0124", "date": "24/12/2026"}, {})
    assert _receipt(web, b"%PDF-1.7", "r.pdf").json() == {"date": "2026-12-24", "number": ""}
