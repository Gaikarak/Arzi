"""Every test gets its own empty database and no key, so nothing here can reach Sarvam or saved work."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import jobs, limits, main, sarvam_client as sc, translate
from app.config import Settings
from app.store import Store

ANSWER = {"reply": "First fill Form 8.", "steps": [{"do": "Fill Form 8", "why": "It adds a name", "minutes": 20}, {"do": "Go to the office", "why": "", "minutes": 30}]}
DRAFT = {"subject": "Addition of a name to the ration card", "request": ["My son was born in March.", "Please add my son to the ration card."],
         "name": "", "name_said": "", "address": "", "state": "Tamil Nadu", "office": ""}


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    s = Settings(api_key="", db_path=tmp_path / "arzi.db")
    store = Store(s.db_path)
    monkeypatch.setattr(main, "S", s)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(translate, "store", store)
    monkeypatch.setattr(limits, "store", store)
    monkeypatch.setattr(sc, "meter", store.meter)
    limits.reset()
    jobs.reset()
    sc.reset()
    yield store
    store.close()


@pytest.fixture
def web():
    return TestClient(main.app)


@pytest.fixture
def online(monkeypatch, fresh):
    """The app with a key, and a pretend Sarvam that answers at once. `log` changes what it says."""
    monkeypatch.setattr(main, "S", Settings(api_key="k", db_path=main.S.db_path))
    log = {"service": "ration_card", "answer": ANSWER, "draft": DRAFT, "json": {}, "heard": ("add my son to the ration card", "en-IN"), "wrong": [], "words": []}

    def chat(messages, s, **k):
        what = k.get("what")
        if what == "route":
            return SimpleNamespace(tool_calls=None, content=json.dumps({"kind": log["service"]}))
        log["words"].append((what, messages[-1]["content"]))
        return SimpleNamespace(tool_calls=None, content=json.dumps({"write": log["draft"], "answer": log["answer"]}.get(what, log["json"].get(what, {}))))
    monkeypatch.setattr(sc, "chat", chat)
    monkeypatch.setattr(sc, "translate", lambda text, a, b, s, model=sc.TRANSLATE: "\n".join(f"{b[:2]}:{l}" for l in text.split("\n")))
    monkeypatch.setattr(sc, "decide", lambda state, qs, s: {k: 0.9 if any(w in q for w in log["wrong"]) else 0.02 for k, q in qs.items()})
    monkeypatch.setattr(sc, "transcribe", lambda *a, **k: log["heard"])
    monkeypatch.setattr(sc, "look", lambda image, kind, ask, s: log.get("look", {}))
    monkeypatch.setattr(sc, "dictate", lambda audio, name, s, **k: log.setdefault("asked", []).append(k) or log["dictated"])
    monkeypatch.setattr(sc, "speak_stream", lambda text, lang, s: iter([b"ID3", text.encode()]))
    return log
