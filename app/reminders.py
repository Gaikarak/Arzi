"""Calendar files that ring on any phone or laptop, with no account and nothing sent to anybody."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    """The calendar format allows 75 bytes a line; longer ones continue after a space. Never cut inside a letter."""
    out, now = [], ""
    for ch in line:
        if len((now + ch).encode()) > 74:
            out.append(now)
            now = ""
        now += ch
    return "\r\n ".join([*out, now])


def ics(uid: str, items: list[tuple[str, datetime, str]], url: str = "") -> str:
    """items: (what, when, details)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    z = lambda t: t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Arzi//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for what, at, details in items:
        lines += ["BEGIN:VEVENT", f"UID:{uid}-{int(at.timestamp())}@arzi", f"DTSTAMP:{stamp}", f"DTSTART:{z(at)}", f"DTEND:{z(at + timedelta(minutes=30))}",
                  f"SUMMARY:{_escape(what)}", f"DESCRIPTION:{_escape(details)}", *([f"URL:{url}"] if url else []),
                  "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escape(what)}", "TRIGGER:-PT10M", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(map(_fold, [*lines, "END:VCALENDAR"])) + "\r\n"
