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
    vision_model: str = os.getenv("SARVAM_VISION_MODEL", "gemma4")           # looks at photos, on Token Factory
    agent_id: str = os.getenv("ARZI_AGENT_ID", "")                          # the agent that searches government websites; tools/agent.py makes it
    finds_per_day: int = int(os.getenv("ARZI_FINDS_PER_DAY", "40"))
    calls_per_day: int = int(os.getenv("ARZI_CALLS_PER_DAY", "8"))
    dubs_per_day: int = int(os.getenv("ARZI_DUBS_PER_DAY", "4"))             # videos given a new voice each day, for everyone together
    dub_minutes: float = float(os.getenv("ARZI_DUB_MINUTES", "15"))         # and in 90 days: keep this under the account's free dubbing minutes
    default_lang: str = os.getenv("DEFAULT_LANG", "mr-IN")
    samvaad_key: str = os.getenv("SAMVAAD_API_KEY", "") or os.getenv("SARVAM_API_KEY", "")
    samvaad_org: str = os.getenv("SAMVAAD_ORG_ID", "")
    samvaad_workspace: str = os.getenv("SAMVAAD_WORKSPACE_ID", "")
    samvaad_app: str = os.getenv("SAMVAAD_APP_ID", "")
    app_link: str = os.getenv("ARZI_APP_LINK", "")                           # where the laptop app is downloaded; empty hides the link
    db_path: Path = Path(os.getenv("ARZI_DB", "") or Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "") or ROOT / "data") / "arzi.db")
    keep_days: int = int(os.getenv("ARZI_KEEP_DAYS", "90"))                 # saved work is deleted after this
    daily_rupees: float = float(os.getenv("ARZI_DAILY_RUPEES", "250"))      # Sarvam spending stops here each day
    per_minute: int = int(os.getenv("ARZI_PER_MINUTE", "40"))               # costly requests from one address
    # Behind a host's proxy: the header in which that proxy puts the visitor's address. Without it no such header is believed.
    visitor_header: str = (os.getenv("ARZI_VISITOR_HEADER", "") or ("x-real-ip" if os.getenv("RAILWAY_ENVIRONMENT_NAME") else "")).lower()

    @property
    def behind_proxy(self) -> bool:
        return bool(self.visitor_header)

    @property
    def offline(self) -> bool:
        """No key means offline mode: keyword routing and template answers, no audio."""
        return not self.api_key
