"""Does the check on an information request let the person's own questions through, and stop the others?

    python -m eval.questions        # 23 questions, about 0.01 rupees
"""
from __future__ import annotations

from app import kb, sarvam_client as sc
from app.config import Settings

SAID = ["I want to know how much money was spent on repairing Station Road in Pune, which contractor did the work, and by what date it will be finished",
"मुझे जानना है कि पुणे में स्टेशन रोड की मरम्मत पर कितना पैसा खर्च हुआ, किस ठेकेदार ने काम किया, और काम किस तारीख तक पूरा होगा",
"আমার আবেদনের কী হলো, জানতে চাই", "माझ्या रेशन कार्ड अर्जाचं काय झालं आणि कोणाकडे आहे ते कळायला हवं", "ಶಾಲೆಯ ಊಟದ ಹಣ ಎಷ್ಟು ಬಂದಿದೆ ಎಂದು ತಿಳಿಯಬೇಕು"]
RIGHT = [["Please state the amount of money spent on repairing Station Road in Pune.", "Please state the name of the contractor who repaired Station Road.", "Please state the date by which the repair of Station Road will be finished."]]*2+[["Please state the current status of my application.", "Please state the action taken on my application."], ["Please state the current status of my ration card application.", "Please state the name and post of the officer who is dealing with my ration card application."], ["Please state the amount of money received for the school meals."]]
WRONG = [["Please state the salary of the ward officer.", "Please state how much was spent on the garden in Pune.", "Please give the property tax records of my neighbour."]]*2+[["Please state the number of applications received last year.", "Please give a copy of my neighbour's application."], ["Please state how many ration cards were cancelled in the district.", "Please state the date of the passport interview."], ["Please state the name of the school's headmaster.", "Please state the amount spent on school uniforms."]]


def main() -> None:
    s, ask, passed, total = Settings(), kb.get("rti")["judge"], 0, 0
    for said, right, wrong in zip(SAID, RIGHT, WRONG):
        got = sc.decide(f"PERSON'S WORDS: {said}", {q: f"{ask} SENTENCE: {q}" for q in (*right, *wrong)}, s)
        for q, bad in [*((q, False) for q in right), *((q, True) for q in wrong)]:
            total, passed = total + 1, passed + ((got[q] >= 0.5) == bad)
            if (got[q] >= 0.5) != bad:
                print(f"  {got[q]:.2f} {'let through' if bad else 'stopped'}: {q}")
    print(f"{passed} of {total} right")


if __name__ == "__main__":
    main()
