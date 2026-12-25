"""Saved work: private to one browser, survives a restart, and goes when the person says so."""
import time

import pytest

from app.store import Store


@pytest.fixture
def db(tmp_path):
    return Store(tmp_path / "a.db")


def test_a_case_survives_a_restart(tmp_path):
    a = Store(tmp_path / "a.db")
    c = a.new_case("secret-1", service="ration_card", lang="ta-IN", office_lang="mr-IN", state="MH")
    c["words"].append("add my daughter")
    a.save(c)
    a.event(c["id"], "said", text="add my daughter")
    a.close()
    b = Store(tmp_path / "a.db")
    got = b.case("secret-1", c["id"])
    assert got["words"] == ["add my daughter"] and got["office_lang"] == "mr-IN"
    assert [e["kind"] for e in b.events(c["id"])] == ["said"]


def test_nobody_else_can_open_it(db):
    c = db.new_case("secret-1", service="rti", lang="hi-IN", office_lang="hi-IN")
    assert db.case("secret-2", c["id"]) is None and db.cases("secret-2") == []


def test_the_browsers_secret_is_never_stored(tmp_path):
    db = Store(tmp_path / "a.db")
    db.new_case("very-secret-session", service="rti", lang="hi-IN", office_lang="hi-IN")
    db.close()
    assert b"very-secret-session" not in b"".join(p.read_bytes() for p in tmp_path.iterdir())


def test_forget_removes_every_trace(db):
    c = db.new_case("s", service="rti", lang="hi-IN", office_lang="hi-IN")
    db.event(c["id"], "said", text="x")
    keep = db.new_case("other", service="rti", lang="hi-IN", office_lang="hi-IN")
    assert db.forget("s") == 1
    assert db.cases("s") == [] and db.events(c["id"]) == [] and db.cases("other")[0]["id"] == keep["id"]


def test_old_work_is_cleared(db):
    c = db.new_case("s", service="rti", lang="hi-IN", office_lang="hi-IN")
    c["touched"] = time.time() - 100 * 86400
    db.save(c, touch=False)
    assert db.purge(days=90) == 1 and db.cases("s") == []


def test_spending_is_added_up_for_today(db):
    db.meter("translate", "sarvam-translate:v1", 1000, 2.0, 300, True)
    db.meter("check", "sarvam-prism", 500, 0.002, 90, True)
    assert db.spent_today() == pytest.approx(2.002)
