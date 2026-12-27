"""The office's clock: how many days it has, how many are left, and the letter to send if nobody answers."""
import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app import clock, kb, reminders, sarvam_client as sc
from app.config import Settings

ON, OFF = Settings(api_key="k"), Settings(api_key="")


def case(service="rti", submitted="2026-12-26", **k):
    return {"id": "c1", "service": service, "lang": "hi-IN", "office_lang": "hi-IN", "state": "UP", "submitted": submitted, "closed": None, "words": ["x"],
            "letter": {"subject_en": "Reason for the stopped widow pension", "to_en": "The Public Information Officer",
                                                               "copies": [{"lang": "hi-IN", "subject": "रुकी हुई विधवा पेंशन का कारण", "to": "जन सूचना अधिकारी"}]}, **k}


@pytest.fixture
def tr(monkeypatch):
    """The legal sentences come from the phrase book, so nothing here may call a translator."""
    def no(*a, **k):
        raise AssertionError("no Sarvam call is needed for this")
    for f in ("translate", "decide", "chat"):
        monkeypatch.setattr(sc, f, no)


def lines(d):
    return " ".join(t for _, t in d["lines_en"])


def test_rti_gives_the_office_thirty_days():
    c = clock.view(case(), today=date(2027, 1, 7))
    assert (c["days"], c["gone"], c["left"], c["last"], c["late"]) == (30, 12, 18, "2027-01-25", False)
    assert c["official"] and c["source"].endswith(".pdf") and "7(1)" in c["why"]


def test_the_day_after_the_last_day_it_is_late():
    assert not clock.view(case(), today=date(2027, 1, 25))["late"]
    late = clock.view(case(), today=date(2027, 1, 26))
    assert late["late"] and late["left"] == 0 and late["file_by"] == "2027-02-24"


def test_every_official_clock_names_its_source():
    for sid, days in {"rti": 30, "office_complaint": 21, "bank_complaint": 30, "income_certificate": 15}.items():
        c = clock.view(case(sid, state="MH"), today=date(2026, 12, 26))
        assert c["days"] == days and c["official"] and c["source"].startswith("https://") and c["source"] in " ".join(kb.get(sid)["sources"] + [c["source"]])


def test_without_a_checked_time_limit_arzi_says_so_and_only_reminds():
    for sid, state in (("application", "KA"), ("income_certificate", "TN")):      # Maharashtra's 15 days do not bind Tamil Nadu
        c = clock.view(case(sid, state=state), today=date(2026, 12, 26))
        assert not c["official"] and c["source"] == "" and c["days"] == clock.CHECK_BACK


def test_no_clock_before_it_is_submitted():
    c = clock.view(case(submitted=None), today=date(2026, 12, 26))
    assert c["last"] is None and c["days"] == 30


def test_first_appeal_names_the_dates_and_the_sections(tr):
    d = clock.next_letter(case(), "none", ON, today=date(2027, 1, 26))
    t = lines(d)
    assert "26 December 2026" in t and "25 January 2027" in t and "7(6)" in t and "19(1)" in d["subject_en"]
    hindi = d["copies"][0]
    assert hindi["to"] == "प्रथम अपीलीय प्राधिकारी" and d["service"] == "rti" and d["kind"] == "appeal"
    assert "26/12/2026" in hindi["lines"][1]["text"] and "विधवा पेंशन" in hindi["lines"][1]["text"]       # their own subject, in their own language


def test_a_refusal_is_not_described_as_silence(tr):
    t = lines(clock.next_letter(case(), "refused", ON, today=date(2027, 1, 10)))
    assert "no reply" not in t.lower() and "does not settle" in t and "free of charge" not in t


def test_an_office_with_no_time_limit_is_asked_under_the_rti_act(tr):
    d = clock.next_letter(case("application", letter={"subject_en": "Street light repair", "to_en": "Chennai Corporation", "copies": []}), "none", ON, today=date(2027, 1, 12))
    assert d["service"] == "rti" and "Street light repair" in lines(d) and "Chennai Corporation" in lines(d) and "name and post" in lines(d)


def test_the_second_appeal_goes_to_the_commission(tr):
    c = case(kind="appeal")
    assert clock.view(c, today=date(2026, 12, 26))["days"] == 30 and "19(6)" in clock.view(c, today=date(2026, 12, 26))["why"]
    d = clock.next_letter(c, "none", ON, today=date(2027, 2, 1))
    assert "Information Commission" in d["to_en"] and "19(3)" in d["subject_en"] and d["kind"] == "second"


def test_the_next_letter_names_the_same_office(tr):
    one = case()
    one["letter"].update(to_en="The Public Information Officer, Agra Municipal Corporation", named_en="Agra Municipal Corporation")
    one["letter"]["copies"][0].update(to="जन सूचना अधिकारी, आगरा नगर निगम", named="आगरा नगर निगम")
    d = clock.next_letter(one, "none", ON, today=date(2027, 1, 26))
    assert d["to_en"] == "The First Appellate Authority, Agra Municipal Corporation" and d["copies"][0]["to"] == "प्रथम अपीलीय प्राधिकारी, आगरा नगर निगम"
    ward = case("application")
    ward["letter"].update(to_en="The Ward Officer, Municipal Corporation")
    ward["letter"]["copies"][0]["to"] = "वार्ड अधिकारी, नगर निगम"
    d = clock.next_letter(ward, "none", ON, today=date(2027, 1, 26))
    assert d["to_en"] == "The Public Information Officer (The Ward Officer, Municipal Corporation)" and d["copies"][0]["to"] == "जन सूचना अधिकारी (वार्ड अधिकारी, नगर निगम)"


def test_offline_the_appeal_is_still_written():
    d = clock.next_letter(case(), "none", OFF, today=date(2027, 1, 26))
    assert "26 December 2026" in lines(d)


def test_a_reminder_rings_on_any_calendar():
    text = reminders.ics("c1", [("Fill Form 8; today, please", datetime(2026, 12, 27, 10, 0, tzinfo=clock.IST), "why\nnow")], url="https://x.test/#/c/c1")
    assert "DTSTART:20261227T043000Z" in text and "BEGIN:VALARM" in text and "SUMMARY:Fill Form 8\\; today\\, please" in text
    assert text.endswith("END:VCALENDAR\r\n") and all(len(l.encode()) <= 75 for l in text.split("\r\n"))


def test_a_spoken_time_becomes_a_date(monkeypatch):
    now = datetime(2026, 12, 25, 18, 0, tzinfo=clock.IST)      # a Friday
    def says(*answers):
        left = [json.dumps({"day": d, "time": t}) for d, t in answers]
        monkeypatch.setattr(sc, "chat", lambda *a, **k: SimpleNamespace(content=left.pop(0) if left else "{}"))
        at = clock.when("उद्या सकाळी दहा वाजता", now, ON)
        return at and at.isoformat()[:16]
    assert says(("tomorrow", "10:00")) == "2026-12-26T10:00"
    assert says(("day after tomorrow", "evening")) == "2026-12-27T18:00"
    assert says(("Monday", "")) == "2026-12-28T10:00"
    assert says(("friday", "9:30")) == "2027-01-01T09:30"
    assert says(("5 January", "")) == "2027-01-05T10:00"
    assert says(("in 2 hours", "")) == "2026-12-25T20:00"
    assert says(("in 3 days", "morning")) == "2026-12-28T09:00"
    assert says(("", "20:15")) == "2026-12-25T20:15" and says(("", "07:00")) == "2026-12-26T07:00"
    assert says(("today", "10:00")) is None and says(("", "")) is None and says(("soon", "")) is None
    assert says(("tomorrow", "25:00")) is None and says(("31 february", "")) is None and says(("in 90 days", "")) is None


def test_a_time_the_model_missed_is_asked_for_once_more(monkeypatch):
    now, answers = datetime(2026, 12, 25, 18, 0, tzinfo=clock.IST), ['{"day": "", "time": ""}', '{"day": "tomorrow", "time": "10:00"}']
    monkeypatch.setattr(sc, "chat", lambda *a, **k: SimpleNamespace(content=answers.pop(0)))
    assert clock.when("दो घंटे बाद", now, ON).day == 26


@pytest.mark.parametrize("day, date_", [
    ("monday", "2026-12-28"), ("next monday", "2026-12-28"), ("on coming Monday", "2026-12-28"), ("this friday", "2027-01-01"), ("next week", "2027-01-01"),
    ("after 8 days", "2027-01-02"), ("8 days later", "2027-01-02"), ("in a week", "2027-01-01"), ("in two weeks", "2027-01-08"), ("within 15 days", "2027-01-09"),
    ("5th january", "2027-01-05"), ("January 5", "2027-01-05"), ("5 jan", "2027-01-05"), ("the 5th", "2027-01-05"), ("28", "2026-12-28"), ("5 january 2027", "2027-01-05"),
    ("the day after tomorrow", "2026-12-27")])
def test_a_day_as_people_name_it(day, date_):
    """Today is Friday, 25 December 2026."""
    at = clock.reckon(day.lower(), "11:00", datetime(2026, 12, 25, 19, 0, tzinfo=clock.IST))
    assert at.date().isoformat() == date_ and at.hour == 11


@pytest.mark.parametrize("day", ["when the file is ready", "31 february", "someday", "the 45th"])
def test_a_day_that_is_no_day_is_not_guessed(day):
    with pytest.raises(ValueError):
        clock.reckon(day, "", datetime(2026, 12, 25, 19, 0, tzinfo=clock.IST))


def test_a_subject_that_already_says_inquiry_does_not_say_it_twice(tr):
    c = case(lang="en-IN")
    c["letter"]["copies"].append({"lang": "en-IN", "subject": "Inquiry about Station Road repair works in Pune", "to": "The Public Information Officer"})
    d = clock.next_letter(c, "", ON, today=date(2027, 1, 26))
    text = lines(d) + " ".join(l["text"] for copy in d["copies"] for l in copy["lines"])
    assert "information about Station Road repair works in Pune was" in text and "Inquiry" not in text
