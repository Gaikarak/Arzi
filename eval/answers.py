"""When an office answers, does Arzi know which requests were answered and which were left out?

    python -m eval.answers          # 57 requests in 14 office answers, about 0.03 rupees
"""
from __future__ import annotations

from app import came
from app.config import Settings

# (the office's answer, {request: was it answered})
SET = [
    ("With reference to your application, it is informed that an expenditure of Rs. 12,40,000/- has been incurred on the repair of the station road so far. The remaining information will be communicated to you after it is received from the concerned department.",
     {"Please state the amount of money spent on repairing Station Road in Pune.": True, "Please state the total amount of money spent on the repair of Station Road in Pune.": True, "Please state how much was spent on the road.": True,
      "Please state the name of the contractor who did the work.": False, "Please state the date by which the repair work will be completed.": False, "Please give a copy of the work order for the repair.": False}),
    ("The widow pension of your mother has been restarted from November 2026. The arrears for three months will be credited in the next payment.",
     {"Please restart my mother's widow pension from the month it stopped.": True, "Please state the reason why the pension stopped.": False, "Please state who stopped the pension.": False}),
    ("Your complaint about the street light has been forwarded to the electrical department for necessary action.",
     {"Please repair the broken street light near our house.": False, "Please state the date by which the light will be repaired.": False, "Please state which department is responsible for the street lights.": True}),
    ("The street light near house number 14 was replaced on 12 December 2026. The complaint is closed.",
     {"Please repair the broken street light near our house.": True, "Please state the date on which the light was repaired.": True, "Please state the name of the contractor for street lights.": False}),
    ("The information sought cannot be provided as it is exempt under section 8(1)(j) of the Act.",
     {"Please give a copy of the inspection report.": False, "Please state the date of the inspection.": False, "Please state the name of the officer who did the inspection.": False}),
    ("Your application for a ration card is under process. The verification was done on 3 December 2026 by the supply inspector, Kothrud zone. Three documents are pending from your side.",
     {"Please state the current status of my ration card application.": True, "Please state the date of the verification.": True, "Please state the name and post of the officer who is dealing with my application.": False, "Please issue my ration card.": False, "Please state the reason for the delay.": True}),
    ("In 2025-26 the school received Rs. 3,18,500 for mid-day meals, of which Rs. 2,96,200 was spent. The accounts are enclosed.",
     {"Please state the amount received for school meals in 2025-26.": True, "Please state how much of it was spent.": True, "Please give a copy of the accounts.": True, "Please state the number of children who were given meals.": False}),
    ("You are requested to visit this office on 5 January 2027 at 11 am with your original documents for the correction of your name.",
     {"Please correct the spelling of my name in the record.": False, "Please state which documents are needed for the correction.": False, "Please state the date on which I should visit the office.": True}),
    ("Water supply in Ward 7 is given for one hour each day from 6 am to 7 am. The new pipeline was sanctioned at a cost of Rs. 48 lakh and the work order was issued to M/s Shree Constructions on 1 October 2026.",
     {"Please state the hours of water supply in Ward 7.": True, "Please state the cost of the new pipeline.": True, "Please state the name of the contractor for the new pipeline.": True, "Please state the date by which the pipeline will be completed.": False, "Please give water for two hours each day.": False, "Please state the name of the engineer in charge.": False}),
    # the questions were chosen on the answers above; these were only used to check them
    ("Your mutation application No. 4471 was sanctioned on 20 November 2026 and the name has been entered in the 7/12 extract. The extract can be downloaded from the website.",
     {"Please enter my name in the 7/12 extract.": True, "Please state the status of my mutation application.": True, "Please give me a certified copy of the extract.": False, "Please state the name of the talathi who made the entry.": False}),
    ("There are 14 sanctioned posts of doctors in the taluka hospital, of which 9 are filled. The process for filling the vacant posts is going on.",
     {"Please state the number of sanctioned posts of doctors.": True, "Please state how many posts of doctors are vacant.": True, "Please state the date by which the vacant posts will be filled.": False, "Please give the names of the doctors on duty.": False, "Please appoint a doctor for children in the hospital.": False}),
    ("Your request for a new electricity connection is rejected because the building does not have an occupancy certificate.",
     {"Please give me a new electricity connection.": False, "Please state the reason why my application was not approved.": True, "Please state the fee for the connection.": False, "Please state the name of the officer who rejected my application.": False}),
    ("The drain near the market will be cleaned within 15 days. The sanitary inspector, Shri R. Patil, has been instructed.",
     {"Please clean the drain near the market.": False, "Please state by when the drain will be cleaned.": True, "Please state the name of the officer responsible for cleaning the drain.": True, "Please state how much was spent on cleaning the drain last year.": False}),
    ("The scholarship of Rs. 8,000 was credited to the student's account on 2 December 2026.",
     {"Please pay the scholarship of my daughter.": True, "Please state the total amount of the scholarship paid.": True, "Please state the date of payment.": True, "Please state the reason why it was delayed.": False}),
]


def main() -> int:
    s, passed, total = Settings(), 0, 0
    for answer, asks in SET:
        got, _ = came.judge(answer, list(asks), [], s)
        for q, said, right in zip(asks, got, asks.values()):
            total, passed = total + 1, passed + (said == right)
            if said != right:
                print(f"  {'missed' if right else 'wrongly counted as answered'}: {q}")
    print(f"{passed} of {total} right")
    return passed


if __name__ == "__main__":
    main()
