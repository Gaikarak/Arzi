"""Arzi hears and writes 22 Indian languages and English, and speaks eleven of them."""
import json
import re

from app import lang
from app.config import ROOT
from app.guardrails import check_input


def test_every_language_has_its_own_name_and_eleven_have_a_voice():
    assert len(lang.LANGS) == 23 and all(x.en and x.native for x in lang.LANGS.values())
    assert sum(1 for x in lang.LANGS.values() if x.voice) == 11
    assert lang.LANGS["ta-IN"].native == "தமிழ்" and not lang.LANGS["ur-IN"].voice


def test_every_state_has_a_usual_office_language_arzi_can_write():
    assert len(lang.STATES) == 36
    assert all(code in lang.LANGS for _, code in lang.STATES.values())
    assert lang.office_lang("MH") == "mr-IN" and lang.office_lang("TN") == "ta-IN" and lang.office_lang("") == "en-IN"
    assert lang.state_code("Maharashtra") == "MH" and lang.state_code("tamil nadu ") == "TN" and lang.state_code("Mars") == ""


def test_script_tells_the_language():
    for text, code in {"ரேஷன் கார்டு": "ta-IN", "রেশন কার্ড": "bn-IN", "రేషన్": "te-IN", "રેશન": "gu-IN", "راشن کارڈ": "ur-IN",
                       "ᱨᱮᱥᱚᱱ": "sat-IN", "मला रेशन कार्ड हवे आहे": "mr-IN", "मुझे राशन कार्ड चाहिए": "hi-IN", "ration card": "en-IN"}.items():
        assert lang.guess(text) == code, text


def test_a_letter_of_another_script_is_noticed():
    for text, code, yes in [("म्युनিসিপল CORPORATION", "bn-IN", True), ("ওয়ার্ড অফিসার, PAN 49A", "bn-IN", False), ("ಜಿಲ್ಲಾ কল্যাণ", "bn-IN", True), ("उपोषण।", "mr-IN", False),
                            ("தயவுசெய்து درخواست", "ur-IN", True), ("کٲشُر", "ks-IN", False), ("ରାସନ କାର୍ଡ।", "od-IN", False)]:
        assert lang.foreign(text, code) is yes, text


def test_id_numbers_are_removed_in_any_script_digits():
    for text in ("ஆதார் ௧௨௩௪ ௫௬௭௮ ௯௦௧௨", "আধার ১২৩৪ ৫৬৭৮ ৯০১২", "ਆਧਾਰ ੧੨੩੪ ੫੬੭੮ ੯੦੧੨", "আমার আধার ১২৩৪-৫৬৭৮-৯০১২"):
        g = check_input(text)
        assert g.removed_ids == ["aadhaar"] and "[removed]" in g.text, text
    assert check_input("বিল ১৮০০০ টাকা").text == "বিল 18000 টাকা"


def test_every_state_is_named_in_every_language():
    """The list of states is the first thing people choose from, so nobody should have to read it in English."""
    for code, l in lang.LANGS.items():
        words = json.loads((ROOT / "app" / "static" / "text" / f"{code}.json").read_text(encoding="utf-8"))
        names = [words.get(f"state_{s}", "") for s in lang.STATES]
        assert all(names) and len(set(names)) == len(names), (code, [s for s, n in zip(lang.STATES, names) if not n])
        assert code == "en-IN" or not any(re.search("[A-Za-z]", n) or lang.foreign(n, code) for n in names), code
    assert [n for n, _ in lang.STATES.values()] == [json.loads((ROOT / "kb" / "ui.json").read_text(encoding="utf-8"))[f"state_{s}"]["en-IN"] for s in lang.STATES]
