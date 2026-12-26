"""The catalog: complete, from official pages, and honest about what was checked where."""
from urllib.parse import urlsplit

from app import kb
from app.lang import STATES

LANGS = ("en-IN", "mr-IN", "hi-IN")
OFFICIAL = (".gov.in", "mahabocw.in", "rbi.org.in", "s3waas.gov.in")


def test_every_service_is_complete_and_official():
    assert {"ration_card", "rti", "office_complaint", "bank_complaint", "application"} <= set(kb.services())
    for s in kb.services().values():
        for field in ("title", "escalation", *(["office"] if s["office"] else []), *(["elsewhere"] if s.get("states") else [])):
            assert all(s[field].get(l) for l in LANGS), (s["id"], field)
        assert s["to_verify"] and all(urlsplit(u).netloc.endswith(OFFICIAL) for u in s["sources"])
        assert set(s.get("states") or []) <= set(STATES)
        if s["id"] != "application":
            assert s["facts"] and s["documents"] and s["sources"], s["id"]


def test_a_time_limit_always_says_where_it_is_written():
    for s in kb.services().values():
        c = s.get("clock")
        assert not c or (c["days"] > 0 and c["why"] and urlsplit(c["source"]).netloc.endswith(OFFICIAL)), s["id"]


def test_an_office_is_named_for_the_state(web):
    assert "Tahsildar" in kb.office(kb.get("income_certificate"), "MH")["en-IN"] and "Revenue" in kb.office(kb.get("income_certificate"), "KA")["en-IN"]
    assert kb.office(kb.get("application"), "KA") is None


def test_app_can_be_installed(web):
    m = web.get("/static/manifest.webmanifest").json()
    assert all(web.get(i["src"]).status_code == 200 for i in m["icons"]) and 'rel="manifest"' in web.get("/").text


def test_the_model_is_told_when_each_kind_of_work_applies():
    lines = kb.catalog_for_prompt().splitlines()
    assert [l[2:].split(":")[0] for l in lines] == list(kb.services())
    assert all(len(s["when"]) > 20 for s in kb.services().values())


def test_the_usual_offices_are_named_in_the_three_checked_languages():
    assert {"ward", "electricity", "welfare", "labour", "school"} <= set(kb.offices())
    assert all(o["name"].get(l) and o["for"] for o in kb.offices().values() for l in LANGS)
    assert kb.by_hand("The Labour Officer", "hi-IN") == kb.offices()["labour"]["name"]["hi-IN"]


def test_the_kinds_people_ask_for_most_have_checked_steps_and_their_time_limits():
    wide = {"construction_card", "social_pension", "provident_fund", "pm_kisan", "birth_death"}
    assert wide <= set(kb.services())
    assert kb.get("social_pension")["clock"]["days"] == 60 and kb.get("provident_fund")["clock"]["days"] == 20
    for said, sid in (("Register my father as a construction worker", "construction_card"), ("बांधकाम कामगार नोंदणी करायची आहे", "construction_card"), ("विधवा पेंशन के लिए आवेदन", "social_pension"),
                      ("my PF claim money has not come", "provident_fund"), ("पीएम किसान की किस्त नहीं आई", "pm_kisan"), ("मुलाचा जन्म दाखला हवा आहे", "birth_death")):
        assert kb.keyword_route(said)[0] == sid, said
