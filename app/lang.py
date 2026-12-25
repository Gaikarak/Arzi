"""Small language helpers for Marathi, Hindi and English."""
from __future__ import annotations

import re

from app.config import SUPPORTED_LANGS

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_MR_MARKERS = ["आहे", "मला", "माझ", "करायच", "कसा", "कसे", "पाहिजे", "हवा", "आणि", "नाही", "ला ", "चा ", "ची ", "चे "]
_HI_MARKERS = ["है", "मुझे", "मेरा", "मेरी", "करना", "कैसे", "चाहिए", "और", "नहीं", " का ", " की ", " के "]


def guess(text: str, default: str = "mr-IN") -> str:
    if not _DEVANAGARI.search(text):
        return "en-IN"
    mr = sum(text.count(m) for m in _MR_MARKERS)
    hi = sum(text.count(m) for m in _HI_MARKERS)
    if mr > hi:
        return "mr-IN"
    if hi > mr:
        return "hi-IN"
    return default if default in ("mr-IN", "hi-IN") else "mr-IN"


def normalise(code: str | None, fallback: str) -> str:
    if code in SUPPORTED_LANGS:
        return code
    return fallback


UI = {
    "no_ids": {
        "en-IN": "I don't need your Aadhaar, PAN or voter ID numbers, so I removed them. Please don't share them here.",
        "mr-IN": "मला तुमचा आधार, पॅन किंवा मतदार ओळखपत्र क्रमांक लागत नाही, म्हणून मी तो काढून टाकला. कृपया तो इथे सांगू नका.",
        "hi-IN": "मुझे आपका आधार, पैन या वोटर आईडी नंबर नहीं चाहिए, इसलिए मैंने उसे हटा दिया। कृपया उसे यहां न बताएं।",
    },
    "unknown": {
        "en-IN": "I can help with three things for now: changing the address on a voter ID, correcting PAN details, and the Ayushman card. Which one do you need?",
        "mr-IN": "सध्या मी तीन कामांत मदत करू शकतो: मतदार ओळखपत्रावरील पत्ता बदलणे, पॅन कार्डवरील माहिती दुरुस्त करणे आणि आयुष्मान कार्ड. तुम्हाला कोणते काम आहे?",
        "hi-IN": "अभी मैं तीन कामों में मदद कर सकता हूं: वोटर आईडी पर पता बदलना, पैन कार्ड में सुधार और आयुष्मान कार्ड। आपको कौन सा काम है?",
    },
    "blocked": {
        "en-IN": "I can only help with government paperwork steps from official sources.",
        "mr-IN": "मी फक्त अधिकृत माहितीवरून सरकारी कागदपत्रांच्या कामात मदत करू शकतो.",
        "hi-IN": "मैं सिर्फ़ आधिकारिक जानकारी से सरकारी कागज़ी काम में मदद कर सकता हूं।",
    },
    "steps": {"en-IN": "Steps", "mr-IN": "पायऱ्या", "hi-IN": "चरण"},
    "documents": {"en-IN": "Documents", "mr-IN": "कागदपत्रे", "hi-IN": "दस्तावेज़"},
}


def ui(key: str, lang: str) -> str:
    return UI[key].get(lang, UI[key]["en-IN"])
