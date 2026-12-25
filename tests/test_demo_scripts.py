"""The demo video must say truthfully who voiced each request and must film Arzi, not another app."""
import io
import json
import socket
import sys
import wave
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))

import common  # noqa: E402
import make_audio  # noqa: E402
import record  # noqa: E402


def _wav(value: int) -> bytes:
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(bytes([value, 0]) * 1600)
    return f.getvalue()


@pytest.fixture
def studio(monkeypatch, tmp_path):
    monkeypatch.setattr(make_audio, "AUDIO", tmp_path / "audio")
    monkeypatch.setattr(make_audio, "DEMO", tmp_path)
    monkeypatch.setattr(make_audio, "Settings", lambda: type("S", (), {"offline": False})())
    monkeypatch.setattr(make_audio.sc, "speak", lambda *a, **k: _wav(1))
    return tmp_path


def _voiced(studio) -> dict:
    make_audio.main()
    return json.loads((studio / "work" / "voiced.json").read_text(encoding="utf-8"))


def test_second_run_still_says_bulbul_voiced_the_request(studio):
    assert set(_voiced(studio).values()) == {"bulbul"}
    assert set(_voiced(studio).values()) == {"bulbul"}


def test_own_recording_replaces_the_bulbul_label(studio):
    _voiced(studio)
    (studio / "audio" / "01.wav").write_bytes(_wav(7))
    v = _voiced(studio)
    assert v["01"] == "user" and v["02"] == "bulbul"


def test_recorder_refuses_a_port_another_app_is_using(monkeypatch):
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        monkeypatch.setattr(record, "PORT", other.getsockname()[1])
        monkeypatch.setattr(record.subprocess, "Popen", lambda *a, **k: pytest.fail("started on a busy port"))
        with pytest.raises(SystemExit, match="DEMO_PORT"):
            record.start_app()


def test_marathi_can_be_printed_when_output_is_not_utf8():
    import subprocess
    code = f"import sys; sys.path.insert(0, {str(common.DEMO)!r}); import common; print('मराठी')"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       env={**__import__("os").environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
    assert r.returncode == 0, r.stderr.decode(errors="replace")[-300:]


def test_each_caption_stands_until_the_next_one():
    import stitch
    assert stitch.captions([(10.5, "a"), (12.0, "b")], 10.0, 15.0) == [("", .5), ("a", 1.5), ("b", 3.0)]


def test_the_end_card_says_who_made_it():
    import stitch
    card = stitch.end_card(common.scenes())
    assert "Designed and developed by AK" in card and "github.com/Gaikarak/Arzi" in card


def test_the_narrator_is_not_shown_as_a_person_speaking():
    assert all(("caption" in x) == (x["kind"] == "speech") for x in common.scenes()["scenes"])
