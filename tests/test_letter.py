"""The letter: from the person's own words, in the office's language and in theirs, line for line."""
import json
from types import SimpleNamespace

import pytest

from app import kb, letter, sarvam_client as sc
from app.config import Settings

ON, OFF = Settings(api_key="k"), Settings(api_key="")
DRAFT = {"subject": "Addition of daughter's name", "request": ["My daughter Kavitha was born in March.", "Please add her name to our ration card."],
         "name": "Murugan Selvam", "name_said": "முருகன் செல்வம்", "address": "Kothrud, Pune", "state": "Maharashtra", "office": ""}
WORDS = ["என் பெயர் முருகன் செல்வம். புனே கோத்ரூட். என் மகள் கவிதா பெயரை ரேஷன் கார்டில் சேர்க்கணும், மார்ச் மாதம் பிறந்தாள்"]


@pytest.fixture
def sarvam(monkeypatch):
    log = {"drafts": [DRAFT], "asked": [], "wrong": [], "missing": 0.0}

    def chat(messages, s, **k):
        log["asked"].append(messages)
        d = log["drafts"][min(len(log["asked"]), len(log["drafts"])) - 1]
        return SimpleNamespace(content=d if isinstance(d, str) else json.dumps(d, ensure_ascii=False))
    monkeypatch.setattr(sc, "chat", chat)
    monkeypatch.setattr(sc, "translate", lambda text, a, b, s, model=sc.TRANSLATE: "\n".join(f"{b[:2]}:{l}" for l in text.split("\n")))
    monkeypatch.setattr(sc, "decide", lambda state, qs, s: {k: log["missing"] if k == "missing" else 0.9 if any(w in q for w in log["wrong"]) else 0.02 for k, q in qs.items()})
    return log


def write(words=WORDS, sid="ration_card", lang="ta-IN", s=ON, **k):
    return letter.write(list(words), kb.get(sid), lang, s, **k)


def text(d, n=0):
    return " ".join(l["text"] for l in d["copies"][n]["lines"])


def test_two_copies_that_match_line_for_line(sarvam):
    d = write()
    office, mine = d["copies"]
    assert (office["lang"], mine["lang"]) == ("mr-IN", "ta-IN") and d["state"] == "MH"       # Pune is in Maharashtra
    assert [l["id"] for l in office["lines"]] == [l["id"] for l in mine["lines"]] == ["me", "r0", "r1", "end"]
    assert "Please add her name" in office["lines"][2]["text"] and "Please add her name" in mine["lines"][2]["text"]
    assert office["to"] == kb.get("ration_card")["office"]["mr-IN"]


def test_one_copy_is_enough_when_the_office_uses_your_language(sarvam):
    assert [c["lang"] for c in write(lang="mr-IN")["copies"]] == ["mr-IN"]


def test_the_person_can_choose_the_office_language(sarvam):
    assert write(office="hi-IN")["copies"][0]["lang"] == "hi-IN"
    assert write(state="KA")["copies"][0]["lang"] == "kn-IN"      # their own choice of state beats a guess from the address


def test_offline_letter_leaves_blanks_for_the_person():
    for lang in ("mr-IN", "hi-IN", "en-IN"):
        for s in kb.services().values():
            d = letter.write([], s, lang, OFF)
            c = d["copies"][0]
            assert d["by"] == "template" and c["to"] and c["subject"] and "[[" in " ".join(l["text"] for l in c["lines"]), s["id"]


def test_name_and_address_are_used_only_if_the_person_said_them(sarvam, monkeypatch):
    sarvam["drafts"] = [{**DRAFT, "name": "Sunita Patil", "name_said": "सुनीता पाटील", "address": ""}]
    monkeypatch.setattr(sc, "decide", lambda *a: (_ for _ in ()).throw(sc.Busy("check")))    # even with the checker down
    assert "Sunita" not in text(write()) and "[[पूर्ण नाव]]" in text(write()) and "[[पूर्ण पत्ता]]" in text(write())


def test_an_address_they_never_gave_becomes_a_blank(sarvam):
    sarvam["wrong"] = ["PLACE: Kothrud"]
    assert "Kothrud" not in text(write()) and "Murugan Selvam" in text(write())


def test_an_invented_fact_is_sent_back_once(sarvam):
    bad = {**DRAFT, "request": ["My daughter broke her arm.", "Please add her name to our ration card."]}
    sarvam["drafts"], sarvam["wrong"] = [bad, DRAFT], ["broke her arm"]
    d = write()
    assert d["by"] == "llm" and "broke" not in text(d) and "Kavitha" in text(d)
    assert len(sarvam["asked"]) == 2 and "broke her arm" in sarvam["asked"][1][-1]["content"]


def test_if_it_is_invented_twice_the_sentence_is_dropped(sarvam):
    sarvam["drafts"], sarvam["wrong"] = [{**DRAFT, "request": ["My daughter broke her arm.", "Please add her name to our ration card."]}], ["broke her arm"]
    assert "broke" not in text(write()) and "Please add her name" in text(write())


def test_when_the_request_itself_is_wrong_their_own_words_are_used(sarvam):
    sarvam["drafts"], sarvam["wrong"] = [{**DRAFT, "request": ["Please give my daughter a job."]}], ["job"]
    d = write()
    assert d["by"] == "words" and "job" not in text(d) and "முருகன்" in text(d)


def test_the_letter_is_never_evidence_for_itself(sarvam, monkeypatch):
    """A checker that is shown the draft next to the person's words takes the draft's inventions as said."""
    seen = []
    monkeypatch.setattr(sc, "decide", lambda state, qs, s: seen.append((state, qs)) or {k: 0.02 for k in qs})
    write()
    facts = [state for state, qs in seen if any("SENTENCE: My daughter Kavitha was born" in q for q in qs.values())]
    assert facts and not any("born in March" in state for state in facts)


def test_a_reply_to_a_notice_keeps_the_office_as_printed_and_does_not_repeat_the_notice(sarvam):
    sarvam["drafts"] = [{**DRAFT, "request": ["The tax has already been paid.", "Please correct your records."], "office": "Nashik Municipal Corporation"}]
    d = write(["NOTICE THE PERSON RECEIVED. From: Sample Municipal Council.", "आधीच भरलाय"], "application", "ta-IN", office="mr-IN",
              fixed={"to": "Sample Municipal Council", "printed": {"mr-IN": "नमुना नगरपालिका"}, "open": "This is a reply to your notice number {number}.", "values": {"number": "KAR/118"}})
    assert d["copies"][0]["to"] == "नमुना नगरपालिका" and d["copies"][1]["to"] == "ta:Sample Municipal Council"
    assert "already names the notice" in sarvam["asked"][0][0]["content"]


def test_a_letter_that_misses_the_point_is_not_used(sarvam):
    sarvam["missing"] = 0.95
    assert write()["by"] == "words"


def test_a_broken_reply_from_the_model_still_gives_a_letter(sarvam):
    for bad in ("not json", "{}", json.dumps({**DRAFT, "request": [".", "."]}), json.dumps({**DRAFT, "request": []})):
        sarvam["drafts"] = [bad]
        assert write()["by"] == "words", bad


def test_without_the_checker_a_number_nobody_said_is_refused(sarvam, monkeypatch):
    def down(*a):
        raise sc.Busy("check")
    monkeypatch.setattr(sc, "decide", down)
    sarvam["drafts"] = [{**DRAFT, "request": ["My daughter was born on 13 October 1924.", "Please add her name to our ration card."]}]
    assert "1924" not in text(write())
    sarvam["drafts"] = [{**DRAFT, "request": ["The bill is 18,000 rupees.", "Please correct it."]}]
    assert "18,000" in text(write(["বিল ১৮০০০ টাকা এসেছে"], "ration_card", "bn-IN"))


def test_id_numbers_never_reach_the_letter(sarvam):
    sarvam["drafts"] = [{**DRAFT, "request": ["My Aadhaar is 1234 5678 9012 and PAN ABCDE1234F.", "Please add her."]}]
    d = write(["ஆதார் ௧௨௩௪ ௫௬௭௮ ௯௦௧௨ PAN ABCDE1234F"])
    assert "5678" not in json.dumps(d) and "ABCDE" not in json.dumps(d) and "5678" not in json.dumps(sarvam["asked"])


def test_no_blank_asks_for_an_id_number(sarvam):
    sarvam["drafts"] = [{**DRAFT, "request": ["My Aadhaar number is [[Aadhaar number]].", "Please add my son [[son's name]]."]}]
    assert "Aadhaar" not in text(write()) and "[[mr:son's name]]" in text(write())


def test_hurry_words_nobody_said_are_removed(sarvam):
    sarvam["drafts"] = [{**DRAFT, "request": ["Please repair the light immediately.", "Please issue it as soon as possible."]}]
    assert "immediately" not in text(write()) and "as soon as" not in text(write())


def test_an_application_to_any_office_names_the_office_they_named(sarvam):
    sarvam["drafts"] = [{**DRAFT, "office": "MSEDCL, Pune"}]
    assert write(sid="application")["copies"][0]["to"] == "mr:MSEDCL, Pune"
    sarvam["drafts"] = [DRAFT]
    assert write(sid="application")["copies"][0]["to"].startswith("[[")


def test_rti_asks_questions_under_the_act(sarvam):
    d = write(sid="rti", lang="en-IN", office="en-IN")
    assert "Right to Information Act, 2005" in text(d) and [l["id"] for l in d["copies"][0]["lines"]][:3] == ["me", "open", "r0"]


def test_the_officers_title_is_never_left_to_the_translator(sarvam):
    """Sarvam's translator once turned the Public Information Officer into a public relations officer."""
    sarvam["drafts"] = [{**DRAFT, "office": "Pune Municipal Corporation"}]
    d = write(sid="rti")
    pio = kb.get("rti")["office"]
    assert d["to_en"] == f"{pio['en-IN']}, Pune Municipal Corporation" and d["copies"][0]["to"] == f"{pio['mr-IN']}, mr:Pune Municipal Corporation"
    moved = letter.readdress(d, kb.get("rti"), "hi-IN", "ta-IN", ON)
    assert moved["copies"][0]["to"] == f"{pio['hi-IN']}, hi:Pune Municipal Corporation" and moved["copies"][0]["named"] == "hi:Pune Municipal Corporation"
    mine = letter.edit(d, 0, "to", "मा. जन माहिती अधिकारी, पुणे", ON)
    assert not mine.get("named_en") and not any(c.get("named") for c in mine["copies"])


def test_a_subject_never_ends_with_a_full_stop(sarvam, monkeypatch):
    """The translator likes to finish a subject like a sentence."""
    monkeypatch.setattr(sc, "translate", lambda text, a, b, s, model=sc.TRANSLATE: "\n".join(f"{b[:2]}:{l.rstrip('.')}" + ("।" if b == "mr-IN" else ".") for l in text.split("\n")))
    d = write()
    assert [c["subject"] for c in d["copies"]] == ["mr:Addition of daughter's name", "ta:Addition of daughter's name"]
    assert d["copies"][0]["lines"][1]["text"].endswith("।")                                  # the sentences keep theirs
    d = letter.edit(d, 0, "subject", "मुलीचे नाव जोडणे।", ON)
    assert d["copies"][1]["subject"] == "ta:en:मुलीचे नाव जोडणे"


def test_a_well_known_office_is_called_what_it_is_called(sarvam):
    sarvam["drafts"] = [{**DRAFT, "office": "municipal corporation"}]
    assert write(sid="rti")["copies"][0]["to"] == f"{kb.get('rti')['office']['mr-IN']}, महानगरपालिका"
    assert write(sid="application")["copies"][0]["to"] == "महानगरपालिका" and write(sid="application")["to_en"] == "Municipal Corporation"


def test_the_subject_follows_when_an_edit_makes_it_wrong(sarvam, monkeypatch):
    d = write()
    sarvam["wrong"], sarvam["drafts"] = ["SUBJECT: Addition of daughter's name"], [{"subject": "Addition of son's name"}]
    new = letter.edit(d, 1, "r0", "என் மகன் கவின் மார்ச் மாதம் பிறந்தான்", ON)
    assert new["subject_en"] == "Addition of son's name" and [c["subject"] for c in new["copies"]] == ["mr:Addition of son's name", "ta:Addition of son's name"]
    sarvam["wrong"], before = [], len(sarvam["asked"])
    assert letter.edit(d, 1, "r0", "என் மகள் கவிதா ஏப்ரல் மாதம் பிறந்தாள்", ON)["subject_en"] == "Addition of daughter's name"
    assert len(sarvam["asked"]) == before                                                    # nothing is rewritten when it still fits


def test_the_letter_can_be_read_aloud(sarvam):
    said = letter.spoken(write()["copies"][0])
    assert "Addition of daughter's name" in said and "[" not in said


def test_their_name_is_kept_when_the_checker_agrees_they_said_it(sarvam):
    sarvam["drafts"] = [{**DRAFT, "name_said": ""}]
    assert "Murugan Selvam" in text(write())
    sarvam["wrong"] = ["Is Murugan Selvam somebody other"]
    assert "Murugan" not in text(write())


def test_own_words_still_go_to_the_right_state(sarvam):
    sarvam["missing"] = 0.95
    d = write(sid="application")
    assert d["by"] == "words" and d["copies"][0]["lang"] == "mr-IN" and "Murugan Selvam" in text(d)
    assert d["subject_en"] == "Addition of daughter's name"


LABOUR = "the Labour Officer, who"


def test_the_usual_office_is_suggested_when_they_named_none(sarvam):
    sarvam["wrong"] = [LABOUR]                                                               # yes to this question only
    d = write(sid="application")
    assert d["copies"][0]["to"] == kb.offices()["labour"]["name"]["mr-IN"] and d["to_en"] == "The Labour Officer" and d["guess"] is True
    assert "The Labour Officer" in sarvam["asked"][0][0]["content"]                          # the writer knows whom it is writing to
    assert letter.edit(d, 0, "to", "मा. कामगार आयुक्त, पुणे", ON)["guess"] is False       # once they have written it, it is theirs


def test_a_suggested_office_never_replaces_the_one_they_named_or_the_official_one(sarvam):
    sarvam["wrong"], sarvam["drafts"] = [LABOUR], [{**DRAFT, "office": "MSEDCL, Pune"}]
    assert write(sid="application")["to_en"] == "MSEDCL, Pune" and not write(sid="application").get("guess")
    sarvam["drafts"] = [DRAFT]
    assert write()["to_en"] == "The Rationing Officer" and not write().get("guess")
    sarvam["wrong"] = []
    assert write(sid="application")["to_en"].startswith("[[")                                # nothing on Arzi's list fits: a blank


def test_the_likeliest_office_is_suggested(monkeypatch, sarvam):
    likely = {"ward": 0.8, "village": 0.9}
    monkeypatch.setattr(sc, "decide", lambda state, qs, s: {k: likely.get(k, 0.02) for k in qs})
    assert write(sid="application")["to_en"].startswith("The Village Development Officer")
    monkeypatch.setattr(sc, "decide", lambda *a: (_ for _ in ()).throw(sc.Busy("check")))
    assert write(sid="application")["to_en"].startswith("[[")


@pytest.mark.parametrize("place", ["our neighbourhood", "Our village", "my house, near the lane"])
def test_an_address_without_a_place_name_stays_a_blank(sarvam, place):
    sarvam["drafts"] = [{**DRAFT, "address": place}]
    assert "[[full address]]" in write(lang="en-IN", office="en-IN")["lines_en"][0][1]


def test_an_information_request_puts_each_question_in_a_sentence_of_its_own(sarvam):
    """An office can answer one and leave out another, so each has to stand alone; a bare question becomes a request."""
    assert "Never join two questions" in kb.get("rti")["write"]
    d = letter._clean({"subject": "Repair of the road", "request": ["How much was spent on the road.", "Which contractor did the work?", "Please state the date."]}, "x", kb.get("rti"))
    assert d["request"] == ["Please state how much was spent on the road.", "Please state which contractor did the work.", "Please state the date."]
    for was in ("Information regarding Station Road repairs", "Inquiry about the Station Road repairs", "Request for information about Station Road repairs"):
        assert letter._clean({"subject": was, "request": ["Please state the cost."]}, "x", kb.get("rti"))["subject"] == "Station Road repairs"
    assert letter._clean({"subject": "Street light", "request": ["The light is broken."]}, "x", kb.get("application"))["request"] == ["The light is broken."]


def test_the_letter_speaks_as_the_person_not_about_them(sarvam):
    sarvam["drafts"] = [{**DRAFT, "request": ["Garbage has not been collected in the person's neighbourhood for three months.", "Please collect the applicant's garbage."]}]
    lines = dict(write(sid="application", lang="en-IN", office="en-IN")["lines_en"])
    assert lines["r0"] == "Garbage has not been collected in our neighbourhood for three months." and lines["r1"] == "Please collect our garbage."


def test_a_pension_letter_goes_to_the_office_the_person_named(sarvam):
    sarvam["drafts"] = [{**DRAFT, "office": "Tehsil Office, Maval"}]
    assert write(sid="social_pension")["to_en"] == "Tehsil Office, Maval"
    sarvam["asked"].clear(); sarvam["drafts"] = [DRAFT]
    assert "Welfare Officer" in write(sid="social_pension")["to_en"]


def test_nobody_is_called_eligible_and_the_name_is_not_said_twice(sarvam):
    sarvam["drafts"] = [{**DRAFT, "name": "Sunita Patil", "office": "Tehsil Office", "request": [
        "I am Sunita Patil and I live in Vadgaon, Pune. My husband passed away 2 years ago.", "Please grant me the widow pension as I am eligible."]}]
    d = write(sid="social_pension", lang="mr-IN")
    lines = dict(d["lines_en"])
    assert lines["r0"] == "My husband passed away 2 years ago." and lines["r1"] == "Please grant me the widow pension."
    assert d["to_en"] == "Tahsil Office" and d["copies"][0]["to"] == "तहसील कार्यालय", "called what it is called, however it is spelled"
