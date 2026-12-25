"""Things the user takes away: a printable mock application and a calendar reminder.

The mock application is a draft to check by hand. It never holds ID numbers and is not
submitted anywhere: the user submits the real form themselves.
"""
from __future__ import annotations

import html
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.lang import ui

LABELS = {
    "title": {"en-IN": "Draft application (check before you use it)", "mr-IN": "अर्जाचा मसुदा (वापरण्यापूर्वी तपासा)", "hi-IN": "आवेदन का मसौदा (इस्तेमाल से पहले जांचें)"},
    "note": {
        "en-IN": "This is only a draft from Arzi. Fill the official form yourself and submit it at the official office or portal.",
        "mr-IN": "हा फक्त अर्जीने तयार केलेला मसुदा आहे. अधिकृत फॉर्म स्वतः भरा आणि अधिकृत कार्यालयात किंवा पोर्टलवर जमा करा.",
        "hi-IN": "यह अर्जी का बनाया सिर्फ़ मसौदा है। आधिकारिक फ़ॉर्म खुद भरें और आधिकारिक कार्यालय या पोर्टल पर जमा करें।",
    },
    "source": {"en-IN": "Official source", "mr-IN": "अधिकृत स्रोत", "hi-IN": "आधिकारिक स्रोत"},
    "reminder": {"en-IN": "Next step", "mr-IN": "पुढची पायरी", "hi-IN": "अगला कदम"},
}


def _l(key: str, lang: str) -> str:
    return LABELS[key].get(lang, LABELS[key]["en-IN"])


def mock_form(service: dict, lang: str, steps: list[str], documents: list[str], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    title = service["title"].get(lang, service["title"]["en-IN"])
    rows = "".join(
        f"<tr><th>{html.escape(f)}</th><td class='blank'></td></tr>" for f in service["form_fields"]
    )
    steps_li = "".join(f"<li>{html.escape(s)}</li>" for s in steps)
    docs_li = "".join(f"<li>&#9744; {html.escape(d)}</li>" for d in documents)
    src = "".join(f"<li><a href='{html.escape(u)}'>{html.escape(u)}</a></li>" for u in service["sources"])
    page = f"""<!doctype html><html lang="{lang[:2]}"><meta charset="utf-8">
<title>{html.escape(title)}</title><link rel="icon" href="/static/logo.svg">
<style>body{{font-family:system-ui,'Noto Sans Devanagari',sans-serif;max-width:760px;margin:2rem auto;padding:2.2rem;line-height:1.5;color:#1a1d4d;background:#fff;border:1px solid #a9b0f5;outline:5px double #2b2f9e;outline-offset:6px}}
html{{background:#eef3ee}}h1{{line-height:1.3;margin:.6rem 0 0}}a{{color:#2b2f9e;overflow-wrap:anywhere}}.logo{{width:48px}}
table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #999;padding:.6rem;text-align:left}}td.blank{{height:2.2rem;width:60%}}
.note{{background:#fff4d6;padding:.7rem;border-radius:6px}}@media(max-width:600px){{body{{margin:1rem;padding:1.1rem}}}}@media print{{html{{background:none}}.note{{border:1px solid #999}}}}</style>
<img class="logo" src="/static/logo.svg" alt="Arzi"><h1>{html.escape(title)}</h1><p><b>{html.escape(_l('title', lang))}</b></p>
<p class="note">{html.escape(_l('note', lang))}</p>
<table>{rows}</table>
<h2>{html.escape(ui('documents', lang))}</h2><ul style="list-style:none;padding:0">{docs_li}</ul>
<h2>{html.escape(ui('steps', lang))}</h2><ol>{steps_li}</ol>
<h3>{html.escape(_l('source', lang))}</h3><ul>{src}</ul>
</html>"""
    path = out_dir / f"{service['id']}-draft.html"
    path.write_text(page, encoding="utf-8")
    return path


def reminder_ics(service: dict, lang: str, out_dir: Path, days: int = 2, now: datetime | None = None) -> Path:
    """An all-day calendar reminder `days` from now. Works with Google Calendar, Outlook and phones."""
    out_dir.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    day = (now + timedelta(days=days)).date()
    title = f"{_l('reminder', lang)}: {service['title'].get(lang, service['title']['en-IN'])}"
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Arzi//EN", "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@arzi", f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}",
        f"SUMMARY:{_ics_escape(title)}",
        f"DESCRIPTION:{_ics_escape(' '.join(service['sources']))}",
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    path = out_dir / f"{service['id']}-reminder.ics"
    path.write_text(body, encoding="utf-8")
    return path


def _ics_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
