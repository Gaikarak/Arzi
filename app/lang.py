"""The languages Arzi works in, the language each state's offices usually use, and a few script helpers.

Saaras hears all 22 scheduled languages and English, Sarvam Translate writes them all, and Bulbul speaks eleven.
The office language is only a starting point: the person can change it, since one office can use several.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Lang:
    en: str
    native: str
    voice: str = ""   # the Bulbul voice, picked by listening tests: speech was transcribed back and compared
    rtl: bool = False


LANGS = {
    "hi-IN": Lang("Hindi", "हिन्दी", "aparna_hi_customer"),
    "bn-IN": Lang("Bengali", "বাংলা", "roopa_bn_conversational"),
    "mr-IN": Lang("Marathi", "मराठी", "neha_mr_narration"),
    "te-IN": Lang("Telugu", "తెలుగు", "kavitha_te_conversation"),
    "ta-IN": Lang("Tamil", "தமிழ்", "nila_ta_customer"),
    "gu-IN": Lang("Gujarati", "ગુજરાતી", "pooja_gu_customer"),
    "ur-IN": Lang("Urdu", "اردو", rtl=True),
    "kn-IN": Lang("Kannada", "ಕನ್ನಡ", "spoorthi_kn_customer"),
    "od-IN": Lang("Odia", "ଓଡ଼ିଆ", "ipsita_or_customer"),
    "ml-IN": Lang("Malayalam", "മലയാളം", "anagha_ml_companion"),
    "pa-IN": Lang("Punjabi", "ਪੰਜਾਬੀ", "anand_pa_customer"),
    "as-IN": Lang("Assamese", "অসমীয়া"),
    "en-IN": Lang("English", "English", "aparna_en_companion"),
    "mai-IN": Lang("Maithili", "मैथिली"),
    "sat-IN": Lang("Santali", "ᱥᱟᱱᱛᱟᱲᱤ"),
    "ks-IN": Lang("Kashmiri", "کٲشُر", rtl=True),
    "ne-IN": Lang("Nepali", "नेपाली"),
    "sd-IN": Lang("Sindhi", "सिन्धी"),
    "doi-IN": Lang("Dogri", "डोगरी"),
    "kok-IN": Lang("Konkani", "कोंकणी"),
    "mni-IN": Lang("Manipuri", "ꯃꯤꯇꯩꯂꯣꯟ"),
    "brx-IN": Lang("Bodo", "बर'"),
    "sa-IN": Lang("Sanskrit", "संस्कृतम्"),
}
CHAT = {"hi-IN", "bn-IN", "mr-IN", "te-IN", "ta-IN", "gu-IN", "kn-IN", "od-IN", "ml-IN", "pa-IN", "en-IN",   # Sarvam 105B is made for ten Indian languages and English
        "ur-IN", "as-IN"}   # and these two did as well in eval/letters.py. The other ten reach it in English (translate.readable)
MAYURA = {"bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"}   # the second translator

STATES = {
    "AN": ("Andaman and Nicobar Islands", "en-IN"), "AP": ("Andhra Pradesh", "te-IN"), "AR": ("Arunachal Pradesh", "en-IN"),
    "AS": ("Assam", "as-IN"), "BR": ("Bihar", "hi-IN"), "CH": ("Chandigarh", "en-IN"), "CG": ("Chhattisgarh", "hi-IN"),
    "DH": ("Dadra and Nagar Haveli and Daman and Diu", "gu-IN"), "DL": ("Delhi", "hi-IN"), "GA": ("Goa", "kok-IN"),
    "GJ": ("Gujarat", "gu-IN"), "HR": ("Haryana", "hi-IN"), "HP": ("Himachal Pradesh", "hi-IN"), "JK": ("Jammu and Kashmir", "en-IN"),
    "JH": ("Jharkhand", "hi-IN"), "KA": ("Karnataka", "kn-IN"), "KL": ("Kerala", "ml-IN"), "LA": ("Ladakh", "en-IN"),
    "LD": ("Lakshadweep", "ml-IN"), "MP": ("Madhya Pradesh", "hi-IN"), "MH": ("Maharashtra", "mr-IN"), "MN": ("Manipur", "mni-IN"),
    "ML": ("Meghalaya", "en-IN"), "MZ": ("Mizoram", "en-IN"), "NL": ("Nagaland", "en-IN"), "OD": ("Odisha", "od-IN"),
    "PY": ("Puducherry", "ta-IN"), "PB": ("Punjab", "pa-IN"), "RJ": ("Rajasthan", "hi-IN"), "SK": ("Sikkim", "en-IN"),
    "TN": ("Tamil Nadu", "ta-IN"), "TS": ("Telangana", "te-IN"), "TR": ("Tripura", "bn-IN"), "UP": ("Uttar Pradesh", "hi-IN"),
    "UK": ("Uttarakhand", "hi-IN"), "WB": ("West Bengal", "bn-IN"),
}
_BY_NAME = {name.lower(): code for code, (name, _) in STATES.items()}
_OFFICE = {code for _, code in STATES.values()}


def state_code(name: str) -> str:
    n = re.sub(r"\s+", " ", str(name or "")).strip().lower()
    return n.upper() if n.upper() in STATES else _BY_NAME.get(n, "")


def office_lang(state: str, spoken: str = "") -> str:
    """The state's usual office language. Before the state is known, the person's own language if offices use it."""
    if state in STATES:
        return STATES[state][1]
    return spoken if spoken in _OFFICE else "en-IN"


_SCRIPTS = [("[\u0980-\u09FF]", "bn-IN"), ("[\u0A00-\u0A7F]", "pa-IN"), ("[\u0A80-\u0AFF]", "gu-IN"), ("[\u0B00-\u0B7F]", "od-IN"),
            ("[\u0B80-\u0BFF]", "ta-IN"), ("[\u0C00-\u0C7F]", "te-IN"), ("[\u0C80-\u0CFF]", "kn-IN"), ("[\u0D00-\u0D7F]", "ml-IN"),
            ("[\u0600-\u06FF]", "ur-IN"), ("[\u1C50-\u1C7F]", "sat-IN"), ("[\uABC0-\uABFF]", "mni-IN")]
_DEVANAGARI = re.compile("[\u0900-\u097F]")
_MR = ["आहे", "मला", "माझ", "करायच", "कसा", "कसे", "पाहिजे", "हवा", "आणि", "नाही", "ला ", "चा ", "ची ", "चे "]
_HI = ["है", "मुझे", "मेरा", "मेरी", "करना", "कैसे", "चाहिए", "और", "नहीं", " का ", " की ", " के "]


_DEVA, _BENG, _ARAB = "\u0900-\u097F", "\u0980-\u09FF", "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
SCRIPT = {**dict.fromkeys("hi-IN mr-IN mai-IN ne-IN sd-IN doi-IN kok-IN brx-IN sa-IN".split(), _DEVA), "bn-IN": _BENG, "as-IN": _BENG, "ur-IN": _ARAB, "ks-IN": _ARAB,
          "pa-IN": "\u0A00-\u0A7F", "gu-IN": "\u0A80-\u0AFF", "od-IN": "\u0B00-\u0B7F", "ta-IN": "\u0B80-\u0BFF", "te-IN": "\u0C00-\u0C7F", "kn-IN": "\u0C80-\u0CFF",
          "ml-IN": "\u0D00-\u0D7F", "sat-IN": "\u1C50-\u1C7F", "mni-IN": "\uABC0-\uABFF\uAAE0-\uAAFF", "en-IN": "A-Za-z"}


def foreign(text: str, lang: str) -> bool:
    """Does a letter of another script stand in it? A model sometimes slips a Hindi word into Bengali. English letters are allowed."""
    return any(ord(c) > 0x24F and unicodedata.category(c)[0] in "LM" and not re.match(f"[{SCRIPT[lang]}]", c) for c in text)


def guess(text: str, default: str = "mr-IN") -> str:
    if _DEVANAGARI.search(text):
        mr, hi = sum(text.count(m) for m in _MR), sum(text.count(m) for m in _HI)
        if mr != hi:
            return "mr-IN" if mr > hi else "hi-IN"
        return default if default in ("mr-IN", "hi-IN") else "mr-IN"
    for pattern, code in _SCRIPTS:
        if re.search(pattern, text):
            return "as-IN" if code == "bn-IN" and re.search("[ৰৱ]", text) else code
    return "en-IN"


def normalise(code: str | None, fallback: str) -> str:
    return code if code in LANGS else fallback


def ascii_digits(text: str) -> str:
    """१२३, ১২৩ and ௧௨௩ all become 123, so one rule finds a number in any script."""
    return re.sub(r"\d", lambda m: str(unicodedata.decimal(m[0])), text)


def say_date(d: date | str, lang: str = "en-IN") -> str:
    """26 December 2026 in English. Elsewhere 26/12/2026, which every office in India reads the same way."""
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d.day} {d:%B %Y}" if lang == "en-IN" else f"{d:%d/%m/%Y}"
