"""A helper's day: whose papers need something first, and handing them over to the person they belong to."""
import json
import time
from dataclasses import replace
from datetime import date, timedelta

import pytest

from app import helper, limits, main, sarvam_client as sc
from app.store import Store

DAY = date(2026, 12, 28)
ago = lambda n: (DAY - timedelta(days=n)).isoformat()


def case(**k):
    return {"service": "rti", "state": "", "submitted": None, "closed": None, "steps": [], **k}


@pytest.mark.parametrize("given, kind, n", [
    (case(closed=ago(1)), "done", None),
    (case(submitted=ago(33)), "late", 3),
    (case(submitted=ago(30)), "wait", 0),
    (case(submitted=ago(33), next="other"), "moved", None),
    (case(submitted=ago(9), came={"points": [{"answered": True}, {"answered": False}, {"answered": False}]}), "reply", 2),
    (case(submitted=ago(33), came={"points": [{"answered": False}]}), "reply", 1),
    (case(submitted=ago(9), came={"points": [{"answered": True}]}), "check", None),
    (case(steps=[{"do": "Go", "at": "2026-12-28T11:00"}]), "go", None),
    (case(submitted=ago(33), steps=[{"do": "Go", "at": "2026-12-27T11:00"}]), "go", None),
    (case(steps=[{"do": "Go", "at": "2026-12-28T11:00", "done": True}]), "send", None),
    (case(steps=[{"do": "Go", "at": "2026-12-30T11:00"}]), "send", None),
    (case(notice={"deadline": "2027-01-02"}), "notice", 5),
    (case(notice={"deadline": "2026-12-26"}), "notice", -2),
    (case(notice={"deadline": "2027-01-20"}), "send", None),
    (case(service="application", submitted=ago(16)), "ask", None),
    (case(service="application", submitted=ago(6)), "wait", 9)])
def test_what_each_set_of_papers_needs_comes_from_its_dates(given, kind, n):
    got = helper.need(given, DAY)
    assert (got["kind"], got["n"]) == (kind, n)


def test_the_list_starts_with_what_cannot_wait():
    kinds = ["done", "wait", "send", "ask", "reply", "late", "notice", "go"]
    assert sorted(kinds, key=helper.ORDER.index) == ["go", "notice", "late", "reply", "ask", "send", "wait", "done"]


# names ----------------------------------------------------------------------------------------------------

def ask(web, text="add my son to the ration card", **k):
    r = web.post("/api/ask", data={"text": text, "lang": "en-IN", **k})
    return next(e["case"]["id"] for e in map(json.loads, r.text.splitlines()) if e["type"] == "case")


def test_papers_carry_the_name_of_the_person_they_are_for(web, online):
    cid = ask(web, who="  Sunita   Pawar ")
    assert web.get("/api/cases").json()[0]["who"] == "Sunita Pawar"
    assert web.post(f"/api/cases/{cid}/who", json={"who": "Sunita P."}).json()["who"] == "Sunita P."
    assert web.post(f"/api/cases/{cid}/who", json={"who": "x" * 61}).status_code == 422


def test_a_name_never_reaches_sarvam_and_holds_no_id_number(web, online):
    ask(web, who="Sunita 2345 6789 0124")
    who = web.get("/api/cases").json()[0]["who"]
    assert who.startswith("Sunita") and "6789" not in who
    assert online["words"] and not [w for w in online["words"] if "Sunita" in w[1]]


def test_two_people_who_ask_for_the_same_thing_keep_separate_papers(web, online):
    a, b, c = ask(web, who="Sunita"), ask(web, who="Farida"), ask(web)
    assert len({a, b, c}) == 3
    assert ask(web, who="Sunita") == a


def test_what_i_ask_is_never_added_to_an_example(web, online):
    shown = web.post("/api/examples/ex2").json()["id"]
    assert ask(web) != shown


def test_the_next_letter_keeps_the_name(web, online, fresh):
    cid = ask(web, who="Ramesh")
    web.post(f"/api/cases/{cid}/submitted", json={"date": (main.clock.today() - timedelta(days=40)).isoformat()})
    new = web.post(f"/api/cases/{cid}/reply", json={"result": "none"}).json()
    assert new["who"] == "Ramesh" and new["id"] != cid


# handing over ---------------------------------------------------------------------------------------------

@pytest.fixture
def other(web):
    """A second person's phone."""
    from fastapi.testclient import TestClient
    return TestClient(main.app)


def hand(web, cid):
    d = web.post(f"/api/cases/{cid}/hand", headers={"origin": "http://testserver"}).json()
    return d, d["link"].rsplit("/", 1)[-1]


def test_a_link_opens_the_papers_on_the_persons_own_phone_once(web, other, online):
    cid = ask(web, who="Farida")
    d, token = hand(web, cid)
    assert d["link"] == f"http://testserver/#/take/{token}" and len(token) >= 22
    assert len(d["qr"]) == len(d["qr"][0]) >= 21 and set("".join(d["qr"])) == {"0", "1"}
    got = other.post("/api/take", json={"token": token}).json()
    mine = web.get(f"/api/cases/{cid}").json()
    assert got["id"] != cid and got["letter"] == mine["letter"] and got["steps"] == mine["steps"] and got["who"] == ""
    assert [e["kind"] for e in got["events"]] == ["said", "written"]
    assert mine["events"][-1]["kind"] == "handed" and mine["who"] == "Farida"
    assert other.get(f"/api/cases/{got['id']}").status_code == 200 and web.get(f"/api/cases/{got['id']}").status_code == 404
    assert other.post("/api/take", json={"token": token}).status_code == 410


def test_deleting_one_copy_leaves_the_other(web, other, online):
    cid = ask(web)
    got = other.post("/api/take", json={"token": hand(web, cid)[1]}).json()["id"]
    web.delete(f"/api/cases/{cid}")
    assert other.get(f"/api/cases/{got}").status_code == 200


def test_opening_my_own_link_does_not_use_it_up(web, other, online):
    cid = ask(web)
    token = hand(web, cid)[1]
    assert web.post("/api/take", json={"token": token}).json()["id"] == cid and len(web.get("/api/cases").json()) == 1
    assert other.post("/api/take", json={"token": token}).status_code == 200


def test_a_link_dies_with_time_with_a_newer_link_and_with_the_papers(web, other, online, fresh, monkeypatch):
    cid = ask(web)
    first, second = hand(web, cid)[1], hand(web, cid)[1]
    assert other.post("/api/take", json={"token": first}).status_code == 410
    now = time.time()
    monkeypatch.setattr("app.store.time.time", lambda: now + 25 * 3600)
    assert other.post("/api/take", json={"token": second}).status_code == 410
    monkeypatch.undo()


def test_a_link_to_deleted_papers_is_dead(web, other, online):
    cid = ask(web)
    token = hand(web, cid)[1]
    web.delete(f"/api/cases/{cid}")
    assert other.post("/api/take", json={"token": token}).status_code == 410


def test_only_the_owner_can_hand_papers_over_and_guessing_is_slowed_down(web, other, online, monkeypatch):
    cid = ask(web)
    assert other.post(f"/api/cases/{cid}/hand").status_code == 404
    monkeypatch.setattr(main, "S", replace(main.S, per_minute=2))
    limits.reset()
    assert [other.post("/api/take", json={"token": "guess"}).status_code for _ in range(3)] == [410, 410, 429]


def test_the_saved_file_holds_no_working_link(web, online, fresh):
    token = hand(web, ask(web))[1]
    assert not [r for r in fresh._all("SELECT * FROM hands") if token in map(str, tuple(r))]


def test_an_older_database_gains_the_new_table(tmp_path):
    import sqlite3
    from app.store import SCHEMA
    old = sqlite3.connect(tmp_path / "old.db")
    old.executescript(SCHEMA)
    old.execute("DROP TABLE hands")
    old.close()
    store = Store(tmp_path / "old.db")
    assert store.hand("secret", store.new_case("secret", "rti", "en-IN", "en-IN")["id"])
    store.close()


# an example day -------------------------------------------------------------------------------------------

def test_an_example_day_shows_every_kind_of_need_without_sarvam(web, online, monkeypatch):
    for name in ("chat", "translate", "decide", "extract", "transcribe"):
        monkeypatch.setattr(sc, name, lambda *a, **k: pytest.fail("an example must not call Sarvam"))
    mine = web.post("/api/examples/ex3").json()["id"]
    got = web.post("/api/examples/day?lang=hi-IN").json()
    assert {"go", "late", "reply", "ask", "wait"} <= {c["need"]["kind"] for c in got}
    named = [c for c in got if c["who"]]
    assert len({c["who"] for c in named}) == len(named) == 6 and all(c["sample"] for c in got)
    assert next(c for c in named if c["need"]["kind"] == "late")["need"]["n"] == 3
    assert len(web.post("/api/examples/day").json()) == len(got), "pressing it twice must not double the list"
    assert web.delete("/api/examples").json() == [] and web.get(f"/api/cases/{mine}").status_code == 404


def test_removing_the_examples_keeps_my_own_papers(web, online):
    cid = ask(web, who="Farida")
    web.post("/api/examples/day")
    assert [c["id"] for c in web.delete("/api/examples").json()] == [cid]
