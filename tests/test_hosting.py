"""What a public server needs: the visitor's real address, a disk that survives, and an image without anything private."""
import os
import subprocess
import sys

from starlette.requests import Request

from app import limits
from app.config import ROOT, Settings


def _from(**headers) -> Request:
    return Request({"type": "http", "headers": [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()], "client": ("10.0.0.7", 1)})


def test_a_forwarded_address_is_believed_only_in_the_header_that_this_host_sets_itself():
    r = _from(x_forwarded_for="9.9.9.9, 10.0.0.1", x_real_ip="8.8.8.8")
    assert limits.address(r, Settings(visitor_header="")) == "10.0.0.7"
    assert limits.address(r, Settings(visitor_header="x-forwarded-for")) == "10.0.0.1", "only the part that the proxy itself added"
    assert limits.address(r, Settings(visitor_header="x-real-ip")) == "8.8.8.8"
    assert limits.address(_from(), Settings(visitor_header="x-real-ip")) == "10.0.0.7"


def _settings(**env) -> str:
    code = "from app.config import Settings; s = Settings(); print(s.visitor_header, s.behind_proxy, s.db_path.as_posix())"
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("ARZI_", "RAILWAY_"))}
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**clean, **env}, capture_output=True, text=True, check=True).stdout.strip()


def test_on_railway_nothing_but_the_key_has_to_be_set():
    assert _settings(RAILWAY_ENVIRONMENT_NAME="production", RAILWAY_VOLUME_MOUNT_PATH="/data") == "x-real-ip True /data/arzi.db"
    assert _settings(ARZI_VISITOR_HEADER="X-Forwarded-For", ARZI_DB="/srv/a.db") == "x-forwarded-for True /srv/a.db"
    assert _settings().startswith("False")


def test_the_image_holds_only_the_app():
    rules = [x for x in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    assert rules[0] == "*", "everything is left out unless it is named, so a new private file cannot slip in"
    assert {x for x in rules if x.startswith("!")} == {"!app", "!kb", "!requirements.txt", "!start.sh"}


def test_the_start_script_runs_on_linux():
    assert b"\r" not in (ROOT / "start.sh").read_bytes()


def test_the_example_settings_can_be_used_as_they_are():
    lines = [x.split("=", 1) for x in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines() if "=" in x and not x.startswith("#")]
    assert _settings(**{k.strip(): v.strip() for k, v in lines})
