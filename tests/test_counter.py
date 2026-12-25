"""At the counter: two languages, one phone, and what the officer said becomes the next step."""
from datetime import datetime

import pytest

from app import clock, counter, main, sarvam_client as sc
from tests.test_api import ask


@pytest.fixture
def case(web, online, monkeypatch):
    online["heard"] = ("கிழமை ரேஷன் கார்டு நகல் கொண்டு வாருங்கள்", "ta-IN")
    return ask(web, "add my son to the ration card", lang="hi-IN", state="TN")["case"]["case"]["id"]


def talk(web, cid, **k):
    return web.post(f"/api/cases/{cid}/counter", data=k)


def test_my_words_reach_the_officer_in_the_offices_language(web, case):
    d = talk(web, case, who="me", desk="ta-IN", text="यह अर्ज़ी ले लीजिए").json()
    assert d["shown"].startswith("ta:en:") and d["said"] == "यह अर्ज़ी ले लीजिए" and d["en"].startswith("en:") and d["say"]
    assert web.get(f"/api/say/{d['say']}").content.endswith(d["shown"].encode())


def test_the_officers_voice_reaches_me_in_mine(web, case):
    d = web.post(f"/api/cases/{case}/counter", data={"who": "desk", "desk": "ta-IN"}, files={"audio": ("a.webm", b"x")}).json()
    assert d["shown"].startswith("hi:en:") and "ரேஷன்" in d["said"]


def test_two_people_with_one_language_need_no_translator(web, case, monkeypatch):
    monkeypatch.setattr(sc, "translate", lambda *a, **k: pytest.fail("nothing to translate"))
    assert counter.cross("Bring one photo", "en-IN", "en-IN", main.S) == {"said": "Bring one photo", "shown": "Bring one photo", "en": "Bring one photo", "doubt": False}


def test_an_id_number_said_at_the_counter_is_not_passed_on(web, case):
    d = talk(web, case, who="me", desk="en-IN", text="mera aadhaar 2345 6789 0124 hai").json()
    assert "6789" not in str(d)


def test_silence_and_nonsense_are_refused(web, case):
    assert talk(web, case, who="me", desk="ta-IN", text=" ").json()["detail"] == "empty"
    assert talk(web, case, who="nobody", desk="ta-IN", text="x").status_code == 422 and talk(web, case, who="me", desk="xx", text="x").status_code == 422


def test_the_usual_questions_are_ready_in_both_languages_and_cost_nothing(web, case, monkeypatch):
    monkeypatch.setattr(sc, "translate", lambda *a, **k: pytest.fail("the phrase book has these"))
    d = web.get(f"/api/cases/{case}/counter?desk=ta-IN").json()
    assert len(d["phrases"]) == len(counter.PHRASES) and all(p["mine"] != p["theirs"] and p["say"] and p["en"] in counter.PHRASES for p in d["phrases"])


def test_what_the_officer_said_becomes_the_next_step_with_a_reminder(web, case, online, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 25, 12, 0, tzinfo=clock.IST))      # a Friday
    online["json"]["told"] = {"steps": [{"do": "Come back with a copy of the ration card", "day": "monday", "time": ""}, {"do": "Pay 500 rupees", "day": "", "time": ""}], "receipt": ""}
    online["wrong"] = ["Pay 500", "take the application"]
    d = web.post(f"/api/cases/{case}/counter/done", json={"talk": [{"who": "me", "en": "Please accept this application."}, {"who": "desk", "en": "Come on Monday with a copy of the ration card."}]}).json()
    assert d["told"] == 1 and d["steps"][0]["en"] == "Come back with a copy of the ration card" and d["steps"][0]["do"].startswith("hi:")
    assert d["steps"][0]["at"] == "2026-12-28T10:00:00+05:30" and d["steps"][0]["desk"] is True and len(d["steps"]) == 3
    assert d["events"][-1]["kind"] == "counter" and "ration card" not in str(d["events"][-1])      # the conversation is not kept


def test_an_accepted_application_brings_its_receipt_number(web, case, online):
    online["json"]["told"] = {"steps": [], "receipt": "TN/4471"}
    online["wrong"] = ["take the application"]        # the checker says yes to this question
    said = [{"who": "desk", "en": "I have taken it. Your number is TN/4471."}]
    d = web.post(f"/api/cases/{case}/counter/done", json={"talk": said}).json()
    assert d["accepted"] is True and d["given"] == "TN/4471" and d["told"] == 0
    online["json"]["told"]["receipt"] = "TN/9999"      # not what was said
    assert web.post(f"/api/cases/{case}/counter/done", json={"talk": said}).json()["given"] == ""


def test_when_the_officer_said_nothing_nothing_is_asked(web, case, monkeypatch):
    monkeypatch.setattr(sc, "chat", lambda *a, **k: pytest.fail("nothing to read"))
    d = web.post(f"/api/cases/{case}/counter/done", json={"talk": [{"who": "me", "en": "Hello"}]}).json()
    assert d["told"] == 0 and d["accepted"] is False


def test_a_strangers_paperwork_has_no_counter(web, case):
    web.cookies.clear()
    assert talk(web, case, who="me", desk="ta-IN", text="x").status_code == 404


def test_spoken_words_are_understood_by_the_language_model_first(web, case, online):
    """A plain translator turns 'the day after tomorrow' into 'tomorrow'. The person would come on the wrong day."""
    online["json"]["cross"] = {"english": "Come the day after tomorrow."}
    d = talk(web, case, who="desk", desk="mr-IN", text="परवा या.").json()
    assert d["en"] == "Come the day after tomorrow." and d["shown"] == "hi:Come the day after tomorrow." and not d["doubt"]


@pytest.mark.parametrize("answer", [{}, {"english": "..."}, {"english": "Come on monday."}])
def test_a_missing_or_wrong_understanding_is_replaced_by_a_translator(web, case, online, answer):
    online["json"]["cross"], online["wrong"] = answer, []
    was = sc.decide
    try:
        sc.decide = lambda state, qs, s: {k: 0.9 if "Come on monday." in state else 0.02 for k in qs}
        d = talk(web, case, who="desk", desk="mr-IN", text="परवा या.").json()
    finally:
        sc.decide = was
    assert d["en"] == "en:परवा या." and not d["doubt"]


def test_a_doubtful_understanding_is_marked(web, case, online, monkeypatch):
    monkeypatch.setattr(sc, "decide", lambda state, qs, s: {k: 0.9 if "MARATHI" in state else 0.02 for k in qs})
    assert talk(web, case, who="desk", desk="mr-IN", text="परवा या.").json()["doubt"] is True
