"""One shared connection to Sarvam that counts its cost and gives up quickly when Sarvam is down."""
from types import SimpleNamespace

import pytest

from app import sarvam_client as sc
from app.config import Settings

S = Settings(api_key="k")


@pytest.fixture(autouse=True)
def clean():
    sc.reset()
    yield
    sc.reset()


def fake(monkeypatch, fn):
    monkeypatch.setattr(sc, "client", lambda s: SimpleNamespace(text=SimpleNamespace(translate=fn)))


def test_the_connection_is_shared():
    assert sc.client(S) is sc.client(Settings(api_key="k"))


def test_offline_is_said_plainly():
    with pytest.raises(sc.OfflineError):
        sc.translate("hello", "en-IN", "mr-IN", Settings(api_key=""))


def test_each_call_is_timed_and_priced(monkeypatch):
    fake(monkeypatch, lambda **k: SimpleNamespace(translated_text="नमस्कार"))
    with sc.tracing() as trace:
        assert sc.translate("x" * 500, "en-IN", "mr-IN", S) == "नमस्कार"
    assert trace[0]["model"] == "sarvam-translate:v1" and trace[0]["rupees"] == pytest.approx(1.0) and trace[0]["ok"]


def test_work_done_side_by_side_lands_in_the_same_trace(monkeypatch):
    fake(monkeypatch, lambda **k: SimpleNamespace(translated_text=k["input"].upper()))
    with sc.tracing() as trace:
        assert sc.together([lambda: sc.translate("a", "en-IN", "mr-IN", S), lambda: sc.translate("b", "en-IN", "ta-IN", S)]) == ["A", "B"]
    assert len(trace) == 2


def test_after_three_failures_arzi_stops_waiting(monkeypatch):
    calls = []
    def down(**k):
        calls.append(1)
        raise RuntimeError("503")
    fake(monkeypatch, down)
    for _ in range(3):
        with pytest.raises(RuntimeError):
            sc.translate("a", "en-IN", "mr-IN", S)
    with pytest.raises(sc.Busy):
        sc.translate("a", "en-IN", "mr-IN", S)
    assert len(calls) == 3
    monkeypatch.setattr(sc, "COOL", 0)
    with pytest.raises(RuntimeError):      # after a pause it tries again
        sc.translate("a", "en-IN", "mr-IN", S)
    assert len(calls) == 4


def test_a_bad_request_does_not_count_as_sarvam_being_down(monkeypatch):
    class Bad(Exception):
        status_code = 400
    def bad(**k):
        raise Bad()
    fake(monkeypatch, bad)
    for _ in range(5):
        with pytest.raises(Bad):
            sc.translate("a", "en-IN", "mr-IN", S)


class Slow(Exception):
    status_code = 429


def test_when_sarvam_asks_for_a_pause_arzi_waits_and_goes_on(monkeypatch):
    calls, slept = [], []
    monkeypatch.setattr(sc.time, "sleep", slept.append)
    def busy(**k):
        calls.append(1)
        if len(calls) < 3:
            raise Slow()
        return SimpleNamespace(translated_text="नमस्कार")
    fake(monkeypatch, busy)
    assert sc.translate("a", "en-IN", "mr-IN", S) == "नमस्कार" and len(calls) == 3 and len(slept) == 2 and all(0 < x < 4 for x in slept)


def test_too_many_requests_are_not_an_outage(monkeypatch):
    monkeypatch.setattr(sc.time, "sleep", lambda x: None)
    def busy(**k):
        raise Slow()
    fake(monkeypatch, busy)
    for _ in range(4):
        with pytest.raises(Slow):          # it says so after a few tries, and the next person is still tried
            sc.translate("a", "en-IN", "mr-IN", S)


def test_connections_are_opened_ahead_without_the_key(monkeypatch):
    asked = []
    monkeypatch.setattr(sc, "_line", lambda key: SimpleNamespace(get=lambda url, **k: asked.append((url, k))))
    for f in sc.warm(S):
        f.result()
    assert asked and all("k" not in str(k.get("headers", "")) and u == "https://api.sarvam.ai/" for u, k in asked)
    assert sc.warm(Settings(api_key="")) == []


def test_dictate_sends_the_form_and_reads_its_answer(monkeypatch):
    sent = {}
    r = SimpleNamespace(text="मैं सुनीता", transcript="उम मैं सुनीता", language_code="or-IN", output=SimpleNamespace(text='{"b0": "Sunita"}'))
    monkeypatch.setattr(sc, "client", lambda s: SimpleNamespace(dictate=SimpleNamespace(transcribe=lambda **k: sent.update(k) or r)))
    with sc.tracing() as trace:
        assert sc.dictate(b"x" * 4000 * 60, "a.webm", S, language="od-IN", rules="R", reference="Sunita Patil") == ("मैं सुनीता", {"b0": "Sunita"}, "od-IN")
    assert sent["output_rules"] == "R" and sent["language_code"] == "or-IN" and sent["context"] == {"reference": "Sunita Patil"}
    assert trace[0]["what"] == "dictate" and trace[0]["rupees"] == pytest.approx(0.5)


def test_a_picture_goes_to_token_factory_and_comes_back_as_facts(monkeypatch):
    sent = {}
    r = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=100, prompt_tokens_details=None), choices=[SimpleNamespace(message=SimpleNamespace(content='```json\n{"kind": "bill"}\n```'))])
    monkeypatch.setattr(sc, "client", lambda s: SimpleNamespace(chat=SimpleNamespace(completions_v2=lambda **k: sent.update(k) or r)))
    with sc.tracing() as trace:
        assert sc.look(b"\xff\xd8", "jpg", "What is this?", S) == {"kind": "bill"}
    part = sent["messages"][-1]["content"][-1]
    assert part["type"] == "image_url" and part["image_url"]["url"].startswith("data:image/jpeg;base64,") and sent["model"] == S.vision_model
    assert trace[0]["what"] == "look" and trace[0]["rupees"] == pytest.approx(0.044)


# many people at once: Sarvam allows only so many requests a minute --------------------------------------

def test_work_that_goes_on_without_the_page_waits_its_turn(monkeypatch):
    calls, now = [], [0.0]
    monkeypatch.setattr(sc.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(sc.time, "sleep", lambda x: now.__setitem__(0, now[0] + x))
    def full(**k):
        calls.append(1)
        if now[0] < 50:
            raise Slow()
        return SimpleNamespace(translated_text="नमस्कार")
    fake(monkeypatch, full)
    with sc.patient(120):
        assert sc.translate("a", "en-IN", "mr-IN", S) == "नमस्कार"
    assert 50 <= now[0] < 60 and len(calls) < 25


def test_even_patience_ends(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(sc.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(sc.time, "sleep", lambda x: now.__setitem__(0, now[0] + x))
    def full(**k):
        raise Slow()
    fake(monkeypatch, full)
    with sc.patient(20), pytest.raises(Slow):
        sc.translate("a", "en-IN", "mr-IN", S)
    assert 14 < now[0] <= 20


def test_one_refusal_is_enough_for_everybody_who_can_wait(monkeypatch):
    calls, now = [], [0.0]
    monkeypatch.setattr(sc.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(sc.time, "sleep", lambda x: now.__setitem__(0, now[0] + x))
    def full(**k):
        calls.append(now[0])
        raise Slow()
    fake(monkeypatch, full)
    with pytest.raises(Slow):
        sc.translate("a", "en-IN", "mr-IN", S)
    was, n = now[0], len(calls)
    with sc.patient(20), pytest.raises(Slow):
        sc.translate("b", "en-IN", "mr-IN", S)
    assert calls[n] > was, "it did not ask before the pause was over"


def test_the_pause_that_sarvam_names_is_kept(monkeypatch):
    calls, now = [], [0.0]
    monkeypatch.setattr(sc.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(sc.time, "sleep", lambda x: now.__setitem__(0, now[0] + x))
    class Named(Slow):
        headers = {"retry-after": "9"}
    def full(**k):
        calls.append(now[0])
        if len(calls) == 1:
            raise Named()
        return SimpleNamespace(translated_text="नमस्कार")
    fake(monkeypatch, full)
    with sc.patient(60):
        sc.translate("a", "en-IN", "mr-IN", S)
    assert len(calls) == 2 and calls[1] >= 9
