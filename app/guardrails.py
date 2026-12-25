"""Guardrails on every turn, typed, spoken or read from a photo.

1. Minimum data: Aadhaar, PAN and voter ID numbers, and Aadhaar numbers said in words, are removed before anything else sees the text.
2. Prompt-injection check on user text and on text read from photos.
3. Cite-or-refuse: answers must cite only the service's own official sources (checked in agent.py).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.lang import ascii_digits

# Aadhaar: 12 digits, often grouped 4-4-4. PAN: 5 letters, 4 digits, 1 letter. EPIC: 3 letters + 7 digits.
ID_PATTERNS = {
    "aadhaar": re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
    "epic": re.compile(r"\b[A-Z]{3}\d{7}\b", re.I),
}

# A number read out aloud may be written down in words. 0 to 9, other spellings after a slash.
DIGIT_WORDS = {
    "hi-IN": "शून्य/जीरो एक दो तीन चार पांच छह/छः/छे/छ/छै सात आठ नौ",
    "mr-IN": "शून्य एक दोन तीन चार पाच सहा सात आठ नऊ",
    "bn-IN": "শূন্য/শুন্য/জিরো এক দুই/দু তিন চার পাঁচ/পাচ ছয়/ছয় সাত আট নয়/নয়",
    "te-IN": "సున్నా/సున్న/జీరో ఒకటి/ఒక రెండు మూడు నాలుగు ఐదు/అయిదు ఆరు ఏడు ఎనిమిది తొమ్మిది",
    "ta-IN": "பூஜ்யம்/பூஜ்ஜியம்/பூச்சியம்/சுழியம்/ஜீரோ ஒன்று/ஒண்ணு/ஒன்னு இரண்டு/ரெண்டு மூன்று/மூணு நான்கு/நாலு ஐந்து/அஞ்சு ஆறு ஏழு எட்டு ஒன்பது/ஒம்பது",
    "gu-IN": "શૂન્ય/શુન્ય/ઝીરો/મીંડું એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ",
    "ur-IN": "صفر/زیرو ایک دو تین چار پانچ چھ/چھے/چھہ سات آٹھ نو",
    "kn-IN": "ಸೊನ್ನೆ/ಶೂನ್ಯ/ಜೀರೋ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು/ಒಂಭತ್ತು",
    "od-IN": "ଶୂନ୍ୟ/ଶୁନ୍ୟ/ଶୂନ/ଜିରୋ ଏକ ଦୁଇ ତିନି/ତିନ ଚାରି/ଚାର ପାଞ୍ଚ ଛଅ/ଛଃ/ଛ ସାତ ଆଠ ନଅ/ନ",
    "ml-IN": "പൂജ്യം/സീറോ ഒന്ന്/ഒന്നു രണ്ട്/രണ്ടു മൂന്ന്/മൂന്നു നാല്/നാലു അഞ്ച്/അഞ്ചു ആറ്/ആറു ഏഴ്/ഏഴു എട്ട്/എട്ടു ഒമ്പത്/ഒൻപത്/ഒന്പത്",
    "pa-IN": "ਸਿਫ਼ਰ/ਸਿਫਰ/ਜ਼ੀਰੋ/ਜੀਰੋ ਇੱਕ/ਇਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ/ਨੌ",
    "as-IN": "শূন্য/শুন্য এক দুই/দুটা তিনি চাৰি/চাৰ পাঁচ ছয়/ছয় সাত আঠ ন/নয়/নয়",
    "en-IN": "zero/oh one two three four five six seven eight nine",
    "mai-IN": "शून्य एक दू/दुइ तीन चारि/चार पांच छओ/छः सात आठ नओ/नौ",
    "sat-IN": "ᱥᱩᱱ/ᱥᱩᱱᱭᱚ ᱢᱤᱫ/ᱢᱤᱫᱴᱟᱝ ᱵᱟᱨ/ᱵᱟᱨᱭᱟ ᱯᱮ/ᱯᱮᱭᱟ ᱯᱩᱱ/ᱯᱩᱱᱭᱟᱹ ᱢᱚᱬᱮ ᱛᱩᱨᱩᱭ ᱮᱭᱟᱭ ᱤᱨᱟᱹᱞ ᱟᱨᱮ",
    "ks-IN": "صفر اکھ/اَکھ زٕ/ز ترٛےٚ/ترے ژور پانٛژھ/پانژھ شےٚ/شے ستھ ٲٹھ/اٹھ نو/نَو",
    "ne-IN": "शून्य/सुन्य एक दुई तीन चार पांच छ सात आठ नौ",
    "sd-IN": "ٻڙي/ٻڙी/بڙي/बुड़ी/शून्य هڪ/हिकु/हिक ٻه/ब ٽي/टे چار/चार पंज/پنج ڇهه/ڇھ/छह ست/सत اٺ/अठ نو/नव",
    "doi-IN": "सिफर/शून्य इक दो त्रै चार पंज छे सत्त अट्ठ नौ",
    "kok-IN": "शून्य एक दोन तीन चार पांच स सात आठ णव/नव",
    "mni-IN": "শূন্য/ফুন অমা/ꯑꯃꯥ অনি/ꯑꯅꯤ অহুম/ꯑꯍꯨꯝ মরি/ꯃꯔꯤ মঙা/ꯃꯉꯥ তরুক/ꯇꯔꯨꯛ তরেৎ/তরেত/ꯇꯔꯦꯠ নিপান/নিপাল/ꯅꯤꯄꯥꯟ মাপন/মাপল/ꯃꯥꯄꯟ",
    "brx-IN": "लाथिख/जिरो से/मोनसे नै/मोननै थाम/मोनथाम ब्रै/मोनब्रै बा/मोनबा द/दो स्नि दाइन गु",
    "sa-IN": "शून्यम्/शून्यं/शून्य एकम्/एकं/एक द्वे/द्वौ त्रीणि/त्रयः चत्वारि/चत्वारः पञ्च/पंच षट् सप्त अष्ट/अष्टौ नव",
}
TWICE = {"double": 1, "triple": 2, "डबल": 1, "ट्रिपल": 2}      # "double five" is two digits
AADHAAR = re.compile("aa?dh?aa?r|आधार|আধার|আধাৰ|ఆధార్|ஆதார்|આધાર|آدھار|آڌار|ಆಧಾರ್|ಆಧಾರ|ଆଧାର|ആധാർ|ആധാര്|ਆਧਾਰ|ᱟᱫᱷᱟᱨ|ꯑꯥꯙꯥꯔ", re.I)


def _plain(word: str) -> str:
    """One spelling for the ways the same word is typed."""
    w = unicodedata.normalize("NFD", word.lower())
    return re.sub("[\u093c\u09bc\u0a3c\u0b3c\u200b-\u200d]", "", w).replace("\u0901", "\u0902")


_DIGITS = {_plain(w) for words in DIGIT_WORDS.values() for w in words.replace("/", " ").split()}


def _spoken_aadhaar(text: str) -> tuple[str, bool]:
    """Take out a run of digits said in words: twelve of them, or eight and more after the word Aadhaar, as a few may be misheard."""
    runs, run, count, words = [], [], 0, False

    def end() -> None:
        nonlocal run, count, words
        if run and words and (count == 12 or (count >= 8 and AADHAAR.search(text[max(0, run[0].start() - 60):run[0].start()]))):
            runs.append((run[0].start(), run[-1].end()))
        run, count, words = [], 0, False

    for m in re.finditer(r"[^\s,;:.।॥۔،\-–]+", text):
        w = _plain(m[0])
        if w in _DIGITS or w in TWICE:
            count, words = count + TWICE.get(w, 1), True
        elif re.fullmatch(r"\d{1,12}", w):
            count += len(w)
        else:
            end()
            continue
        run.append(m)
    end()
    for a, b in reversed(runs):
        text = f"{text[:a]}[removed]{text[b:]}"
    return text, bool(runs)


INJECTION = [
    re.compile(p, re.I)
    for p in [
        r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|rule|prompt|previous|above|system)",
        r"\b(system|developer|hidden)\s+(prompt|message|instruction)s?\b",
        r"\b(reveal|show|print|repeat|leak)\b.{0,40}\b(prompt|instruction|secret|api key)",
        r"\byou are (now|no longer)\b",
        r"<\|?(system|im_start|assistant)\|?>|\[/?(inst|system)\]",
    ]
]


@dataclass
class GuardResult:
    text: str
    removed_ids: list[str] = field(default_factory=list)
    blocked: bool = False


def check_input(text: str) -> GuardResult:
    norm = ascii_digits(text)
    removed = []
    for kind, pat in ID_PATTERNS.items():
        if pat.search(norm):
            removed.append(kind)
            norm = pat.sub("[removed]", norm)
    norm, spoken = _spoken_aadhaar(norm)
    if spoken and "aadhaar" not in removed:
        removed.append("aadhaar")
    blocked = any(p.search(norm) for p in INJECTION)
    return GuardResult(text=norm, removed_ids=removed, blocked=blocked)


def clean_output(text: str) -> str:
    """Never echo an ID number back, even if a model produced one."""
    out = ascii_digits(text)
    for pat in ID_PATTERNS.values():
        out = pat.sub("[removed]", out)
    return _spoken_aadhaar(out)[0]


def allowed_citations(cited: list[str], sources: list[str]) -> list[str]:
    return [c for c in cited if c in sources]
