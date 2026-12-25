"""The saved examples: whole results that open at once, cost nothing, and still work when the day's credit is gone."""
import json
from dataclasses import replace

import pytest

from app import limits, main, sarvam_client as sc
from app.config import ROOT


@pytest.fixture
def no_sarvam(online, monkeypatch):
    for name in ("chat", "translate", "decide", "extract", "transcribe"):
        monkeypatch.setattr(sc, name, lambda *a, **k: pytest.fail("an example must not call Sarvam"))


@pytest.mark.parametrize("name", ["ex1", "ex2", "ex3", "ex4", "notice", "answer"])
def test_an_example_opens_without_sarvam_and_without_credit(web, no_sarvam, fresh, monkeypatch, name):
    monkeypatch.setattr(main, "S", replace(main.S, daily_rupees=1))
    fresh.meter("write", "m", 1, 5.0, 1, True)
    d = web.post(f"/api/examples/{name}?lang=hi-IN").json()
    assert d["sample"] is True and d["steps"] and d["events"] and web.get(f"/api/cases/{d['id']}").json()["title"]
    if name == "notice":
        assert d["notice"]["deadline"] and d["choices"]["items"] and d["photo"].startswith("/static/")
    else:
        assert len(d["letter"]["copies"]) == 2
    if name == "answer":
        assert {p["answered"] for p in d["came"]["points"]} == {True, False} and d["submitted"] < d["came"]["date"] and d["lang"] == "hi-IN"


def test_an_example_is_mine_and_there_is_no_other(web, online):
    cid = web.post("/api/examples/ex1").json()["id"]
    web.cookies.clear()
    assert web.get(f"/api/cases/{cid}").status_code == 404 and web.post("/api/examples/nothing").status_code == 404


def test_examples_are_slowed_down_like_everything_else(web, online, monkeypatch):
    monkeypatch.setattr(main, "S", replace(main.S, per_minute=2))
    limits.reset()
    assert [web.post("/api/examples/ex1").status_code for _ in range(3)] == [200, 200, 429]


def test_the_saved_examples_hold_no_id_number_and_no_doubtful_line():
    from app.guardrails import check_input
    text = (ROOT / "kb" / "samples.json").read_text(encoding="utf-8")
    assert not check_input(text).removed_ids
    for name, c in json.loads(text).items():
        assert not [l for x in (c.get("letter") or {}).get("copies", []) for l in x["lines"] if l["doubt"]], name
