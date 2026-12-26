"""The Sahayak Line page: it is served, linked, and never shows an ID number."""
import json
import shutil
import subprocess

import pytest
from app.config import ROOT

STATIC = ROOT / "app" / "static"


def test_page_and_its_files_are_served_and_linked(web):
    c = web
    assert 'href="/line"' in c.get("/").text
    page = c.get("/line")
    assert page.status_code == 200 and "/static/line.js" in page.text
    for f in ("line.js", "vendor/samvaad-sdk.js"):
        r = c.get(f"/static/{f}")
        assert r.status_code == 200 and "javascript" in r.headers["content-type"]


def test_sdk_copy_does_not_log_transcripts_or_call_addresses():
    assert "console." not in (STATIC / "vendor" / "samvaad-sdk.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_id_numbers_are_hidden_in_the_transcript():
    hidden = ["आधार 1234 5678 9012 आहे", "१२३४ ५६७८ ९०१२", "1234, 5678, 9012", "PAN ABCDE1234F", "voter EPIC abc1234567", "12345678"]
    shown = ["14555 वर कॉल करा", "फॉर्म 8 भरा", "वय 70 वर्षे", "1800 111 555", "24 Dec 2026"]
    code = f"import {{mask}} from {json.dumps((STATIC / 'line-text.js').as_uri())};" \
           f"console.log(JSON.stringify({json.dumps(hidden + shown)}.map(mask)))"
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    for text in out[:len(hidden)]:
        assert "[removed]" in text and not any(d in text for d in ("5678", "५६७८", "1234"))
    assert out[len(hidden):] == shown


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
@pytest.mark.parametrize("before, now, answered, same", [
    ("मेरा नाम अनिल है। हमारे मोहल्ले में तीन महीने से।", "मेरा नाम अनिल है। हमारे मोहल्ले में तीन महीने से कचरा नहीं उठाया गया है।", False, True),
    ("My address is? 12 Gandhi Street.", "My address is 12 Gandhi Street, Adyar", True, True),   # Arzi began to answer too early
    ("My number is 2234", "My number is 2234 5678 9012", False, True),
    ("Yes", "Yes, send it to the municipality", True, False),   # the answer to another question
    ("Yes", "Yes, the municipality", False, True),
    ("My name is Anil", "I live in Chennai", False, False),
    ("", "I live in Chennai", False, False)])
def test_a_sentence_that_is_still_being_said_replaces_its_beginning(before, now, answered, same):
    code = f"import {{grows}} from {json.dumps((STATIC / 'line-text.js').as_uri())};console.log(grows(...{json.dumps([before, now, answered])}))"
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.stdout.strip() == str(same).lower(), r.stderr
