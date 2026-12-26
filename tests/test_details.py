"""Name, address and office said in one go: Dictate fills every blank, and nothing that was not said."""
import pytest

from app import main, sarvam_client as sc
from tests.test_api import ask, events


@pytest.fixture
def letter(web, online):
    online["draft"] = {**online["draft"], "request": ["Please repair the pipe since [[month]]."]}
    return ask(web)["case"]["case"]["id"]


def say(web, cid, **k):
    return web.post(f"/api/cases/{cid}/details", files={"audio": ("a.webm", b"x")}, **k)


def test_one_recording_fills_every_blank_in_both_copies(web, online, letter):
    online["dictated"] = ("मैं सुनीता पाटिल, गाँव वडगाव, मार्च से", {"b0": "Sunita Patil", "b1": "Vadgaon village", "b2": "March"}, "hi-IN")
    d = say(web, letter).json()
    en = dict(d["letter"]["lines_en"])
    assert d["filled"] == 3 and en["me"] == "My name is Sunita Patil. My address is Vadgaon village." and en["r0"].endswith("since March.")
    assert all("[[" not in l["text"] and l["text"] for c in d["letter"]["copies"] for l in c["lines"]) and len(d["letter"]["copies"]) == 2
    rules = online["asked"][0]["rules"]
    assert "full name" in rules and "month" in rules, "Dictate is asked for exactly what the letter still needs"


def test_what_was_not_said_stays_a_blank(web, online, letter):
    online["dictated"] = ("Sunita Patil", {"b0": "Sunita Patil", "b1": None, "b2": ""}, "en-IN")
    d = say(web, letter).json()
    assert d["filled"] == 1 and "[[full address]]" in dict(d["letter"]["lines_en"])["me"]


def test_an_invented_value_is_not_written(web, online, letter):
    online["wrong"] = ["Mumbai"]
    online["dictated"] = ("Sunita", {"b0": "Sunita", "b1": "Mumbai"}, "en-IN")
    assert "Mumbai" not in str(say(web, letter).json()["letter"])


def test_an_id_number_said_by_mistake_is_never_written_or_sent_back(web, online, letter):
    online["dictated"] = ("Sunita, Aadhaar 1234 5678 9012", {"b0": "Sunita 1234 5678 9012", "b1": "1234 5678 9012"}, "en-IN")
    r = say(web, letter)
    assert "5678" not in r.text and "5678" not in main.S.db_path.read_bytes().decode("latin-1")


def test_when_dictate_is_down_the_other_way_still_works(web, online, letter, monkeypatch):
    monkeypatch.setattr(sc, "dictate", lambda *a, **k: (_ for _ in ()).throw(sc.Busy("dictate")))
    online["heard"], online["json"]["details"] = ("I am Sunita Patil", "en-IN"), {"b0": "Sunita Patil"}
    assert say(web, letter).json()["filled"] == 1


def test_words_that_fill_nothing_come_back_so_the_letter_can_be_changed(web, online, letter):
    online["json"]["details"] = {}
    d = web.post(f"/api/cases/{letter}/details", data={"text": "make it two months"}).json()
    assert d["filled"] == 0 and d["said"] == "make it two months"


def test_a_submitted_letter_is_not_filled_any_more(web, online, letter):
    from app import clock
    web.post(f"/api/cases/{letter}/submitted", json={"date": clock.today().isoformat()})
    assert say(web, letter).status_code == 409


def test_what_was_dictated_is_still_there_after_a_later_change(web, online, letter):
    online["dictated"] = ("I am Sunita Patil from Vadgaon", {"b0": "Sunita Patil"}, "en-IN")
    say(web, letter)
    ask(web, "make it two months", case=letter)
    assert "Sunita Patil from Vadgaon" in dict(online["words"])["write"]


def test_when_nothing_can_hear_the_person_is_told_and_the_letter_stays(web, online, letter, monkeypatch):
    def down(*a, **k):
        raise ConnectionError
    monkeypatch.setattr(sc, "dictate", down)
    monkeypatch.setattr(sc, "transcribe", down)
    before = web.get(f"/api/cases/{letter}").json()["letter"]
    r = web.post(f"/api/cases/{letter}/details", files={"audio": ("a.wav", b"RIFF" + b"0" * 60)})
    assert r.status_code == 502 and web.get(f"/api/cases/{letter}").json()["letter"] == before
