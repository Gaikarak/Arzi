"""Does what is said across the counter keep its day, paper, place and number in English?

    python -m eval.spoken           # 14 spoken sentences in 9 languages, about 0.05 rupees
"""
from __future__ import annotations

import re

from app import counter, sarvam_client as sc
from app.config import Settings

AFTER = r"day after tomorrow"
SET = [
    ("mr-IN", "फोटो आणि आधारची प्रत घेऊन पुढच्या सोमवारी सकाळी 11 वाजता या.", [r"photo", r"aadha+r", r"(?<!meeting )next monday|on monday", r"11"], r"meeting"),
    ("mr-IN", "साहेब आज रजेवर आहेत, परवा या आणि दुसऱ्या खिडकीवर फॉर्म जमा करा.", [AFTER, r"window|counter", r"form"], ""),
    ("hi-IN", "ये फॉर्म अधूरा है, पीछे साइन करके कल दस बजे के बाद ले आना, फीस पचास रुपये लगेगी.", [r"back|behind|reverse", r"tomorrow", r"\b(10|ten)\b", r"fifty|50"], AFTER),
    ("ta-IN", "இந்த ஆவணம் போதாது, வருமானச் சான்றிதழ் வாங்கிட்டு அடுத்த வாரம் வாங்க.", [r"income certificate", r"come|return", r"next week"], ""),
    ("bn-IN", "আপনার আবেদন জমা নেওয়া হয়েছে, রসিদ নম্বর ৪৫২১, পনেরো দিন পরে খোঁজ নেবেন.", [r"4521", r"fifteen|15", r"check|inquire|enquire|ask|follow"], ""),
    ("te-IN", "ఈ కాగితం సరిపోదు, రేషన్ కార్డు జిరాక్స్ తీసుకుని సోమవారం మూడో గదికి రండి.", [r"ration card", r"monday", r"room (number )?3|third room|room no\.? 3"], ""),
    ("kn-IN", "ಅರ್ಜಿ ಇನ್ನೂ ಪರಿಶೀಲನೆಯಲ್ಲಿದೆ, ಎಂಟು ದಿನ ಬಿಟ್ಟು ಬನ್ನಿ.", [r"eight days|8 days", r"come"], ""),
    ("gu-IN", "આવકનો દાખલો જૂનો છે, નવો કઢાવીને શુક્રવારે આવજો.", [r"income certificate", r"friday"], ""),
    ("mr-IN", "हा अर्ज इथे नाही, तहसील कार्यालयात द्या. तिथे कुलकर्णी मॅडमना भेटा.", [r"tehsil|tahsil", r"kula?karni"], ""),
    ("hi-IN", "परसों छुट्टी है, आप सोमवार को आइए, और मूल राशन कार्ड ज़रूर लाइए.", [AFTER, r"holiday|closed|day off", r"monday", r"original"], ""),
    ("ta-IN", "நாளை மறுநாள் வாங்க, ரசீதை பத்திரமா வச்சுக்கோங்க.", [AFTER, r"receipt"], r"\bbuy\b"),
    ("bn-IN", "পরশু দিন এগারোটার মধ্যে আসবেন, সঙ্গে দুটো ছবি আনবেন.", [AFTER, r"eleven|11", r"two|2"], ""),
    ("pa-IN", "ਫਾਰਮ ਤੇ ਸਰਪੰਚ ਦੇ ਦਸਤਖ਼ਤ ਕਰਵਾ ਕੇ ਪਰਸੋਂ ਲੈ ਆਓ.", [AFTER, r"sarpanch", r"sign"], ""),
    ("ml-IN", "ഇത് ഇവിടെ എടുക്കില്ല, വില്ലേജ് ഓഫീസിൽ കൊടുക്കണം, നാളെ കഴിഞ്ഞ് പോയാൽ മതി.", [r"village office", r"after tomorrow"], ""),
]


def main() -> None:
    s, passed = Settings(), 0
    got = sc.together([lambda x=x: counter.english(x[1], x[0], s) for x in SET])
    for (lang, said, must, never), (en, doubt) in zip(SET, got):
        gone = [m for m in must if not re.search(m, en, re.I)] + ([f"not: {never}"] if never and re.search(never, en, re.I) else [])
        passed += not gone
        if gone:
            print(f"  {lang}{' (marked as doubtful)' if doubt else ''}: {en}  <- {gone}")
    print(f"{passed} of {len(SET)} right")


if __name__ == "__main__":
    main()
