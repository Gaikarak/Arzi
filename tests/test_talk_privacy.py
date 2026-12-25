"""What /api/talk sends back to the page must not hold an ID number the person said aloud."""
from fastapi.testclient import TestClient

from app import main, sarvam_client as sc
from app.config import Settings


def test_spoken_aadhaar_number_is_not_sent_back(monkeypatch, tmp_path):
    def no_model(*a, **k):
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(main, "S", Settings(api_key="test", out_dir=tmp_path))
    monkeypatch.setattr(sc, "chat", no_model)
    monkeypatch.setattr(sc, "speak", lambda *a, **k: b"RIFF")
    monkeypatch.setattr(sc, "transcribe",
                        lambda *a, **k: ("माझा आधार नंबर 1234 5678 9012 आहे, आयुष्मान कार्ड हवे आहे", "mr-IN"))
    r = TestClient(main.app).post("/api/talk", files={"audio": ("speech.webm", b"x")}, data={"lang": "mr-IN"})
    assert r.status_code == 200
    assert "आयुष्मान" in r.json()["transcript"]
    assert "5678" not in r.text
