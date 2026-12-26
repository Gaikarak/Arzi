"""Two translators and a checker: a wrong line is caught and redone, and never slips through quietly."""
import re

import json
import pytest

from app import sarvam_client as sc, translate
from app.config import Settings

S = Settings(api_key="k")


@pytest.fixture
def sarvam(monkeypatch):
    """A stand-in translator that tags each line with its language, plus a checker that knows which lines are wrong."""
    log = {"calls": [], "first": {}, "second": {}, "wrong": set(), "checks": 0}

    def decide(state, questions, s):
        log["checks"] += 1
        part = dict(re.findall(r"LINE (\d+)\n(.*?)(?=\n\nLINE |\Z)", state, re.S))
        return {k: 0.97 if any(w in part[k[1:]] for w in log["wrong"]) else 0.02 for k in questions}

    def tr(text, source, target, s, model=sc.TRANSLATE):
        log["calls"].append((model, target, text))
        swap = log["first"] if model == sc.TRANSLATE else log["second"]
        return "\n".join(swap.get(l, f"{target[:2]}:{l}") for l in text.split("\n"))
    monkeypatch.setattr(sc, "translate", tr)
    monkeypatch.setattr(sc, "decide", decide)
    return log


def test_each_language_takes_one_call_and_keeps_the_order(sarvam):
    out = translate.lines(["First.", "Second."], ["mr-IN", "ta-IN"], S)
    assert [l["text"] for l in out["mr-IN"]] == ["mr:First.", "mr:Second."] and [l["text"] for l in out["ta-IN"]] == ["ta:First.", "ta:Second."]
    assert len(sarvam["calls"]) == 2 and not any(l["doubt"] for l in out["ta-IN"])


def test_a_whole_letter_is_checked_in_one_call_for_each_language(sarvam):
    texts = [f"Sentence {w}." for w in ("one", "two", "three", "four", "five", "six")]
    sarvam["wrong"].add("ta:Sentence four.")
    out = translate.lines(texts, ["mr-IN", "ta-IN"], S)
    assert [l["doubt"] for l in out["ta-IN"]] == [False, False, False, True, False, False] and not any(l["doubt"] for l in out["mr-IN"])
    assert sarvam["checks"] == 3                    # one for each language, and one for the line that was written again


def test_english_needs_no_call(sarvam):
    assert translate.lines(["First."], ["en-IN"], S)["en-IN"] == [{"text": "First.", "doubt": False}] and not sarvam["calls"]


def test_son_turned_into_daughter_is_caught_and_redone(sarvam):
    sarvam["first"]["Please add my son's name."] = "कृपया माझ्या मुलीचे नाव जोडा."
    sarvam["second"]["Please add my son's name."] = "कृपया माझ्या मुलाचे नाव जोडा."
    sarvam["wrong"].add("मुलीचे")
    out = translate.lines(["Please add my son's name."], ["mr-IN"], S)["mr-IN"][0]
    assert out == {"text": "कृपया माझ्या मुलाचे नाव जोडा.", "doubt": False}
    assert [c[0] for c in sarvam["calls"]] == [sc.TRANSLATE, sc.TRANSLATE_2]


def test_a_changed_year_is_caught_even_when_the_checker_is_down(sarvam, monkeypatch):
    def down(*a):
        raise sc.Busy("check")
    monkeypatch.setattr(sc, "decide", down)
    sarvam["first"]["He died on 12 March 2025."] = "12 मार्च 2022 रोजी निधन झाले."
    sarvam["second"]["He died on 12 March 2025."] = "१२ मार्च २०२५ रोजी निधन झाले."
    assert translate.lines(["He died on 12 March 2025."], ["mr-IN"], S)["mr-IN"][0]["text"].startswith("१२ मार्च २०२५")


def test_a_word_in_another_script_is_written_again(sarvam):
    line = "The Ward Officer, Municipal Corporation"
    sarvam["first"][line], sarvam["second"][line] = "म्युनिसिপল কর্পোরেশনের ওয়ার্ড অফিসার", "পৌরসভার ওয়ার্ড অফিসার"
    assert translate.lines([line], ["bn-IN"], S)["bn-IN"][0] == {"text": "পৌরসভার ওয়ার্ড অফিসার", "doubt": False}


def test_a_line_nobody_got_right_is_marked(sarvam):
    sarvam["wrong"].update({"mr:Pay 50.", "ur:Pay 50."})
    out = translate.lines(["Pay 50."], ["mr-IN", "ur-IN"], S)
    assert out["mr-IN"][0]["doubt"] and out["ur-IN"][0]["doubt"]
    assert (sc.TRANSLATE_2, "ur-IN", "Pay 50.") not in sarvam["calls"]      # Mayura does not write Urdu


def test_blanks_stay_blanks_and_their_labels_are_translated_too(sarvam):
    line = "[[amount]] rupees were taken on [[date]]."
    sarvam["first"]["[1] rupees were taken on [2]."] = "[2] रोजी [1] रुपये काढले."     # the order may change
    sarvam["first"].update({"amount": "रक्कम", "date": "तारीख"})
    assert translate.lines([line], ["mr-IN"], S)["mr-IN"][0]["text"] == "[[तारीख]] रोजी [[रक्कम]] रुपये काढले."


def test_a_lost_blank_is_not_accepted(sarvam):
    sarvam["first"]["Please add my son [1]."] = "कृपया माझ्या मुलाचा समावेश करा."
    out = translate.lines(["Please add my son [[son's name]]."], ["mr-IN"], S)["mr-IN"][0]
    assert out["text"] == "mr:Please add my son [[mr:son's name]]."


def test_when_no_translator_answers_the_language_is_left_out(monkeypatch):
    def down(*a, **k):
        raise sc.Busy("translate")
    monkeypatch.setattr(sc, "translate", down)
    assert translate.lines(["First."], ["mr-IN", "en-IN"], S) == {"mr-IN": None, "en-IN": [{"text": "First.", "doubt": False}]}


def test_fixed_sentences_are_translated_once(sarvam, tmp_path, monkeypatch):
    from app.store import Store
    monkeypatch.setattr(translate, "book", {"Signature": {"mr-IN": "सही"}})
    monkeypatch.setattr(translate, "store", Store(tmp_path / "a.db"))
    assert translate.say(["Signature", "Date"], "mr-IN", S) == ["सही", "mr:Date"]
    assert translate.say(["Date"], "mr-IN", S) == ["mr:Date"] and len(sarvam["calls"]) == 1
    assert translate.say(["Date"], "ta-IN", Settings(api_key="")) == ["Date"]


def test_a_small_number_may_be_spelled_out(sarvam, monkeypatch):
    sarvam["first"]["Take 2 photos."] = "दोन फोटो घ्या."
    assert translate.lines(["Take 2 photos."], ["mr-IN"], S)["mr-IN"][0] == {"text": "दोन फोटो घ्या.", "doubt": False}


def test_the_label_of_a_blank_is_checked_too(sarvam):
    sarvam["first"]["son's name"] = "मुलीचे नाव"
    sarvam["second"]["son's name"] = "मुलाचे नाव"
    sarvam["wrong"].add("मुलीचे")
    assert "[[मुलाचे नाव]]" in translate.lines(["Please add [[son's name]]."], ["mr-IN"], S)["mr-IN"][0]["text"]


def test_long_text_is_sent_in_parts_the_translator_accepts(sarvam):
    long = [f"Step {i} " + "x" * 700 for i in range(5)]
    out = translate.lines(long, ["mr-IN"], S)["mr-IN"]
    assert [l["text"] for l in out] == [f"mr:{x}" for x in long] and all(len(c[2]) <= 1900 for c in sarvam["calls"]) and len(sarvam["calls"]) == 3


def test_a_fixed_sentence_takes_its_values_in_every_language(monkeypatch):
    monkeypatch.setitem(translate.book, "Sent on {date} about {what}.", {"hi-IN": "{what} के बारे में {date} को भेजा।"})
    assert translate.fill("Sent on {date} about {what}.", "hi-IN", S, date="26/12/2026", what="सड़क {x}") == "सड़क {x} के बारे में 26/12/2026 को भेजा।"
    assert translate.fill("Sent on {date} about {what}.", "en-IN", S, date="26 December 2026", what="the road") == "Sent on 26 December 2026 about the road."


def test_the_phrase_book_keeps_every_blank_and_value():
    import re
    from app.lang import LANGS
    marks = lambda x: sorted(re.findall(r"\{\w+\}", x) + ["[["] * x.count("[["))
    for en, langs in translate.book.items():
        for lang, text in langs.items():
            assert lang in LANGS and marks(text) == marks(en), (en, lang, text)


def test_every_sentence_arzi_says_itself_is_in_the_book_for_every_language():
    from app import agent, clock, kb, letter
    from app.lang import LANGS
    from tools.phrases import TRANSLATE_FIRST, needed
    assert {*agent.FIXED, *letter.FIXED, *clock.FIXED, *(x for s in kb.services().values() for x in kb.sentences(s))} <= set(needed())
    from tools.phrases import HAND
    by_hand = json.loads(HAND.read_text(encoding="utf-8"))
    small = {"ne-IN", "mai-IN", "sa-IN", "kok-IN", "doi-IN", "sd-IN"}   # a sentence written by hand in the 12 larger ones is translated for these when first needed
    missing = {(l, t) for t in needed() for l in LANGS if l != "en-IN" and l not in TRANSLATE_FIRST and not translate.book.get(t, {}).get(l) and not (l in small and len(by_hand.get(t, {})) >= 12)}
    assert not missing, (len(missing), sorted(missing)[:3])


def test_the_phrase_book_keeps_every_number_and_blank():
    """An Act of another year or a lost date would go straight into a legal letter."""
    from app import clock, kb, letter
    from app.lang import LANGS
    slips = []
    for en, words in translate.book.items():
        for lang, text in words.items():
            if translate._numbers_differ(en, text):
                slips.append((lang, "number", en[:60], text[:60]))
            for shape in (r"\{\w+\}", r"\[\[[^\]]+\]\]"):
                a, b = re.findall(shape, en), re.findall(shape, text)
                if (sorted(a) != sorted(b)) if shape[1] == "{" else len(a) != len(b):
                    slips.append((lang, "blank", en[:60], text[:60]))
            if "|" in text or (not en.endswith((".", ":", ",")) and letter.title(text) != text):
                slips.append((lang, "end", en[:60], text[:60]))
    titles = [n["subject"] for n in clock.NEXT.values()] + [kb.get("rti")["office"]["en-IN"]]
    later = {"en-IN", "sat-IN", "ks-IN", "mni-IN", "brx-IN"}                                  # these four are translated when first needed
    slips += [(lang, "missing", t, "") for t in titles for lang in LANGS if lang not in later and not translate.book[t].get(lang) and not kb.by_hand(t, lang)]
    assert not slips, f"{len(slips)} lines: {slips[:12]}"
