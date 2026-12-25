"""Settings read from the environment (.env is loaded if present)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("SARVAM_API_KEY", "")
    chat_model: str = os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b")
    stt_model: str = os.getenv("SARVAM_STT_MODEL", "saaras:v4")
    tts_model: str = os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    tts_speaker: str = os.getenv("SARVAM_TTS_SPEAKER", "")
    default_lang: str = os.getenv("DEFAULT_LANG", "mr-IN")
    samvaad_key: str = os.getenv("SAMVAAD_API_KEY", "") or os.getenv("SARVAM_API_KEY", "")
    samvaad_org: str = os.getenv("SAMVAAD_ORG_ID", "")
    samvaad_workspace: str = os.getenv("SAMVAAD_WORKSPACE_ID", "")
    samvaad_app: str = os.getenv("SAMVAAD_APP_ID", "")
    out_dir: Path = ROOT / "out"

    @property
    def offline(self) -> bool:
        """No key means offline mode: keyword routing and template answers, no audio."""
        return not self.api_key


SUPPORTED_LANGS = {"mr-IN": "Marathi", "hi-IN": "Hindi", "en-IN": "English"}
