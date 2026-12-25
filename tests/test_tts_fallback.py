import base64

from app import sarvam_client as sc
from app.config import Settings


class _TTS:
    def __init__(self):
        self.calls = []

    def convert(self, **kw):
        self.calls.append(kw["model"])
        if kw["model"] != sc.FALLBACK_TTS_MODEL:
            raise RuntimeError("model not enabled")
        return type("R", (), {"audios": [base64.b64encode(b"wav").decode()]})()


def test_preview_tts_falls_back(monkeypatch):
    tts = _TTS()
    monkeypatch.setattr(sc, "_client", lambda s: type("C", (), {"text_to_speech": tts})())
    out = sc.speak("नमस्कार", "mr-IN", Settings(api_key="k", tts_model="preview-model"))
    assert out == b"wav" and tts.calls == ["preview-model", sc.FALLBACK_TTS_MODEL]
