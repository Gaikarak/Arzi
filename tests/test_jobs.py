"""A phone that loses its connection must not lose its letter: the server goes on writing, and the page can come back for it."""
import json
import threading
import time

import httpx
import pytest

from app import jobs, main, sarvam_client as sc
from tests.test_api import ask, events
from tests.test_pages import site  # noqa: F401

KEY = "k" * 22


@pytest.fixture
def slow(online, monkeypatch):
    """Sarvam answers only when the test says so."""
    go, chat = threading.Event(), sc.chat

    def wait(messages, s, **k):
        if k.get("what") in ("write", "answer"):
            assert go.wait(10)
        return chat(messages, s, **k)
    monkeypatch.setattr(sc, "chat", wait)
    yield go
    go.set()


def until(true, seconds=6):
    end = time.monotonic() + seconds
    while not (r := true()):
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(.03)
    return r


def leave_after(c, site, kind, **data):
    """Send a request, and hang up once an event of this kind has come."""
    with c.stream("POST", f"{site}/api/ask", data={"text": "add my son", "lang": "en-IN", **data}) as r:
        for l in r.iter_lines():
            if (e := json.loads(l))["type"] == kind:
                return e


def test_the_letter_is_written_and_saved_after_the_phone_is_gone(site, slow):
    with httpx.Client() as c:
        cid = leave_after(c, site, "case")["case"]["id"]
        one = lambda: c.get(f"{site}/api/cases/{cid}").json()
        assert one()["writing"] and not one()["letter"]
        slow.set()
        full = until(lambda: (d := one())["letter"] and not d["writing"] and d)
        assert full["steps"][0]["do"] == "Fill Form 8" and not full["missing"]


def test_coming_back_with_the_same_key_joins_the_same_work(site, slow, online):
    with httpx.Client() as c:
        cid = leave_after(c, site, "case", key=KEY)["case"]["id"]
        threading.Timer(.2, slow.set).start()
        r = c.post(f"{site}/api/ask", data={"text": "add my son", "lang": "en-IN", "key": KEY})
        e = events(r)
        assert r.headers["x-arzi-again"] == "1" and e["case"]["case"]["id"] == cid and "letter" in e and "done" in e
        assert len(c.get(f"{site}/api/cases").json()) == 1
        assert [w for w, _ in online["words"]].count("write") == 1, "the letter is paid for once"


def test_a_finished_answer_can_still_be_fetched_and_costs_nothing(web, online, monkeypatch):
    first = web.post("/api/ask", data={"text": "add my son", "lang": "en-IN", "key": KEY})
    monkeypatch.setattr(main.limits, "spend", lambda *a: pytest.fail("asked for money again"))
    again = web.post("/api/ask", data={"text": "add my son", "lang": "en-IN", "key": KEY})
    assert again.text == first.text and "x-arzi-again" not in first.headers


def test_a_key_opens_nothing_for_another_browser(web, online):
    from fastapi.testclient import TestClient
    mine = ask(web, key=KEY)["case"]["case"]["id"]
    assert ask(TestClient(main.app), key=KEY)["case"]["case"]["id"] != mine


def test_work_that_broke_is_done_anew(web, online, monkeypatch):
    real = main.agent.ask
    monkeypatch.setattr(main.agent, "ask", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert set(ask(web, key=KEY)) == {"error"}
    monkeypatch.setattr(main.agent, "ask", real)
    assert "letter" in ask(web, key=KEY)


def test_a_letter_that_failed_can_be_asked_for_again(web, online, monkeypatch):
    real = main.letters.write
    monkeypatch.setattr(main.letters, "write", lambda *a, **k: 1 / 0)
    e = ask(web)
    cid = e["case"]["case"]["id"]
    full = web.get(f"/api/cases/{cid}").json()
    assert e["failed"]["part"] == "letter" and full["missing"] and not full["writing"]
    monkeypatch.setattr(main.letters, "write", real)
    assert "letter" in events(web.post(f"/api/cases/{cid}/again"))
    full = web.get(f"/api/cases/{cid}").json()
    assert full["letter"] and not full["missing"] and full["words"] == ["add my son to the ration card"], "what they said is not added twice"


def test_nothing_is_written_again_when_nothing_is_missing(web, online):
    cid = ask(web)["case"]["case"]["id"]
    assert web.post(f"/api/cases/{cid}/again").status_code == 409


def test_deleting_everything_also_stops_work_that_is_under_way(site, slow, fresh):
    with httpx.Client() as c:
        leave_after(c, site, "case", key=KEY)
        c.delete(f"{site}/api/me")
        slow.set()
        until(lambda: not jobs.running())
        assert not fresh._all("SELECT id FROM cases") and not jobs.kept()


def test_a_long_wait_sends_signs_of_life_and_the_answer_still_comes(site, slow, monkeypatch):
    monkeypatch.setattr(jobs, "BEAT", .1)
    with httpx.Client() as c:
        threading.Timer(.6, slow.set).start()
        lines = c.post(f"{site}/api/ask", data={"text": "add my son", "lang": "en-IN"}).text.split("\n")
        assert lines.count("") > 3 and [json.loads(l)["type"] for l in lines if l][-1] == "done"


def test_a_request_is_patient_with_sarvams_limits():
    seen = []
    def lines(job):
        seen.append(sc.start(lambda: sc._patience.get()).result())
        yield "{}\n"
    job = jobs.start("s", "", lines, lambda: None)
    for _ in range(100):
        if job.done:
            break
        time.sleep(.02)
    assert seen == [jobs.PATIENCE] and jobs.PATIENCE >= 60
