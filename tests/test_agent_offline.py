from pathlib import Path

from fastapi.testclient import TestClient

from app import agent, kb
from app.config import Settings

S = Settings(api_key="")


def test_keyword_routes():
    assert kb.keyword_route("माझ्या पॅन कार्डवर नाव चुकले आहे")[0] == "pan_correction"
    assert kb.keyword_route("आयुष्मान कार्ड कसे काढायचे")[0] == "ayushman_card"
    assert kb.keyword_route("मतदार ओळखपत्र पत्ता बदल")[0] == "voter_address_change"
    assert kb.keyword_route("passport chahiye")[0] is None


def test_offline_turn_makes_form_and_reminder(tmp_path):
    s = Settings(api_key="", out_dir=tmp_path)
    t = agent.handle_text("मला मतदार ओळखपत्रावरचा पत्ता बदलायचा आहे", s, session="t1")
    assert t.service_id == "voter_address_change" and t.lang == "mr-IN"
    assert t.citations == kb.get("voter_address_change")["sources"]
    assert Path(t.form_path).read_text(encoding="utf-8").count("<tr>") == len(kb.get("voter_address_change")["form_fields"])
    assert "BEGIN:VEVENT" in Path(t.ics_path).read_text(encoding="utf-8")


def test_ids_removed_and_user_told(tmp_path):
    s = Settings(api_key="", out_dir=tmp_path)
    t = agent.handle_text("माझा आधार 1234 5678 9012 आहे, आयुष्मान कार्ड हवे", s, session="t2")
    assert "[removed]" in t.user_text and "1234" not in t.reply
    assert t.reply.startswith("मला तुमचा आधार")


def test_unknown_request_offers_services(tmp_path):
    s = Settings(api_key="", out_dir=tmp_path)
    t = agent.handle_text("मला पासपोर्ट काढायचा आहे", s, session="t3")
    assert t.service_id is None and "तीन" in t.reply


def test_follow_up_uses_last_service(tmp_path):
    s = Settings(api_key="", out_dir=tmp_path)
    agent.handle_text("पैन कार्ड में नाम गलत है", s, session="t4")
    t = agent.handle_text("और क्या चाहिए?", s, session="t4")
    assert t.service_id == "pan_correction"


def test_api_text_and_file_guard(monkeypatch, tmp_path):
    from app import main
    monkeypatch.setattr(main, "S", Settings(api_key="", out_dir=tmp_path))
    c = TestClient(main.app)
    r = c.post("/api/text", data={"message": "PAN card correction", "session": "api1", "lang": "en-IN"})
    assert r.status_code == 200 and r.json()["service_id"] == "pan_correction"
    assert c.get(r.json()["form_url"]).status_code == 200
    assert c.get("/files/..%2F..%2Fapp/config.py").status_code == 404
    assert c.post("/api/talk", files={"audio": ("a.webm", b"x")}).status_code == 503
