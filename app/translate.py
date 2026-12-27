"""English lines into the office's language and the person's, checked line by line.

Sarvam Translate goes first. Sarvam Prism then compares every line with the English, a letter at a time, and the
numbers must match. (eval/translation.py measures this: it finds every wrong line of the test, with no false alarm.)
A line that fails goes to the second translator and is checked again. If neither is right the line is marked, and
the page asks the person to look at it. (In our test the first translator turned "my son" into "my daughter".)

A blank is written [[label]]. It travels as [1], [2], and its label is translated on a line of its own.
"""
from __future__ import annotations

import json
import re
import textwrap
from collections import Counter
from typing import TYPE_CHECKING

from app import sarvam_client as sc
from app.config import ROOT, Settings
from app.lang import CHAT, LANGS, MAYURA, ascii_digits, foreign, guess

if TYPE_CHECKING:
    from app.store import Store

BLANK = re.compile(r"\[\[([^\[\]]+)\]\]")
WRONG, TOGETHER = 0.5, 12
_book = ROOT / "kb" / "phrases.json"
book: dict[str, dict[str, str]] = json.loads(_book.read_text(encoding="utf-8")) if _book.exists() else {}
store: Store | None = None   # main.py puts the database here


def _pack(texts: list[str]) -> tuple[list[str], list[str]]:
    labels: list[str] = []

    def mark(m: re.Match) -> str:
        labels.append(m[1].strip())
        return f"[{len(labels)}]"
    return [BLANK.sub(mark, re.sub(r"\s+", " ", t).strip()) for t in texts], labels


def _parts(texts: list[str], most: int = 1900) -> list[str]:
    """Whole lines, joined into as few requests as the translator's limit allows."""
    out = [""]
    for t in texts:
        if out[-1] and len(out[-1]) + len(t) + 1 > most:
            out.append("")
        out[-1] += ("\n" if out[-1] else "") + t
    return out


def _marks(text: str) -> Counter:
    return Counter(re.findall(r"\[(\d+)\]", ascii_digits(text)))


def _numbers(text: str) -> Counter:
    return Counter(int(n) for n in re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", re.sub(r"\[\d+\]", "", ascii_digits(text)))))


def _numbers_differ(a: str, b: str) -> bool:
    """'2 photos' may become 'two photos', so small numbers are left to the checker."""
    x, y = _numbers(a), _numbers(b)
    return any(n > 12 for n in (x - y) + (y - x))


def _all(text: str, lang: str, s: Settings, model: str) -> list[str] | None:
    try:
        out = [l.strip() for l in sc.translate(text, "en-IN", lang, s, model).strip().split("\n")]
    except sc.OfflineError:
        return None
    except Exception:
        return None
    return out if len(out) == text.count("\n") + 1 and all(out) else None


def judge(pairs: list[tuple[str, str]], lang: str, s: Settings) -> list[float]:
    """How likely it is that each (English, translation) pair says two different things. One call for up to 12 pairs."""
    name = LANGS[lang].en
    r = sc.decide("\n\n".join(f"LINE {i}\nENGLISH: {en}\n{name.upper()}: {text}" for i, (en, text) in enumerate(pairs, 1)),
                  {f"l{i}": f"In LINE {i}, does the {name} text say something different from the English text, such as another person, relation, name, date, amount or request?"
                   for i in range(1, len(pairs) + 1)}, s)
    return [r[f"l{i}"] for i in range(1, len(pairs) + 1)]


def _wrong(rows: list[tuple[str, str, str]], s: Settings) -> list[float]:
    """The same for (language, English, translation) rows. The numbers, blanks and script are compared here, not judged."""
    out = [1.0 if _marks(en) != _marks(text) or _numbers_differ(en, text) or foreign(text, l) else 0.0 for l, en, text in rows]
    todo = {l: [i for i, r in enumerate(rows) if r[0] == l and not out[i]] for l in dict.fromkeys(r[0] for r in rows)}
    packs = [(l, ids[a:a + TOGETHER]) for l, ids in todo.items() for a in range(0, len(ids), TOGETHER)]

    def one(lang: str, ids: list[int]) -> list[float]:
        try:
            return judge([rows[i][1:] for i in ids], lang, s)
        except Exception:
            return [0.0] * len(ids)   # the checker is down; the numbers and blanks above still had to match
    for (_, ids), scores in zip(packs, sc.together([lambda p=p: one(*p) for p in packs])):
        for i, w in zip(ids, scores):
            out[i] = w
    return out


def lines(texts: list[str], langs: list[str], s: Settings) -> dict[str, list[dict] | None]:
    """{language: [{"text", "doubt"}]}. None means no translator answered for that language."""
    out: dict[str, list[dict] | None] = {l: [{"text": t, "doubt": False} for t in texts] for l in langs if l == "en-IN"}
    todo = [l for l in dict.fromkeys(langs) if l != "en-IN"]
    if s.offline or not todo or not texts:
        return {**{l: None for l in todo}, **out}
    packed, labels = _pack(texts)
    parts = _parts(packed + labels)
    done = iter(sc.together([lambda l=l, p=p: _all(p, l, s, sc.TRANSLATE) for l in todo for p in parts]))
    got = {l: (sum(r, []) if all(r) else None) for l in todo for r in [[next(done) for _ in parts]]}
    # A translator that merges or drops lines is asked again, one line at a time.
    split = [(l, i, t) for l in todo if got[l] is None for i, t in enumerate(packed + labels)]
    one = sc.together([lambda l=l, t=t: _all(t, l, s, sc.TRANSLATE) for l, _, t in split]) if split else []
    for l in todo:
        if got[l] is None:
            each = [o for (x, _, _), o in zip(split, one) if x == l]
            got[l] = [e[0] for e in each] if all(each) else None
    ready = [l for l in todo if got[l]]
    n, every = len(packed), packed + labels
    pairs = [(l, i) for l in ready for i in range(len(every))]
    bad = dict(zip(pairs, _wrong([(l, every[i], got[l][i]) for l, i in pairs], s)))
    redo = [p for p in pairs if bad[p] >= WRONG]
    if redo:
        again = sc.together([lambda l=l, i=i: _all(every[i], l, s, sc.TRANSLATE_2 if l in MAYURA else sc.TRANSLATE) for l, i in redo])
        tried = [(p, a[0]) for p, a in zip(redo, again) if a]
        for ((l, i), text), w in zip(tried, _wrong([(l, every[i], t) for (l, i), t in tried], s)):
            if w < bad[(l, i)]:
                got[l][i], bad[(l, i)] = text, w
    for l in todo:
        names = got[l][n:] if got[l] else []
        out[l] = [{"text": _unpack(packed[i], got[l][i], names), "doubt": bad[(l, i)] >= WRONG} for i in range(n)] if got[l] else None
    return out


def readable(text: str, lang: str, s: Settings) -> str:
    """A person's words as the chat model can read them: as they are, or in English when it is not made for that language."""
    if lang in CHAT or s.offline or guess(text) == "en-IN":
        return text
    try:
        return "\n".join(sc.together([lambda t=t: sc.translate(t, lang, "en-IN", s).strip() for t in textwrap.wrap(text, 1900)])) or text
    except Exception:   # the model still understands a good part of it
        return text


def to_english(text: str, lang: str, s: Settings) -> str:
    """What the person typed, with its blanks still blanks."""
    packed, labels = _pack([text])
    out = [l.strip() for l in sc.translate("\n".join(packed + labels), lang, "en-IN", s).strip().split("\n")]
    if len(out) != 1 + len(labels):
        out = [sc.translate(packed[0], lang, "en-IN", s).strip(), *labels]
    return _unpack(packed[0], out[0], out[1:])


def _unpack(en: str, text: str, names: list[str]) -> str:
    text = re.sub(r"\[(\d+)\]", lambda m: f"[{ascii_digits(m[1])}]", text)
    lost = [k for k in _marks(en) if f"[{k}]" not in text]
    text = re.sub(r"\[(\d+)\]", lambda m: f"[[{names[int(m[1]) - 1]}]]" if 0 < int(m[1]) <= len(names) else "", text)
    return text + "".join(f" [[{names[int(k) - 1]}]]" for k in lost if int(k) <= len(names))


def say(texts: list[str], lang: str, s: Settings) -> list[str]:
    """Arzi's own fixed sentences: from the phrase book, else translated once and kept."""
    if lang == "en-IN":
        return list(texts)
    known = {t: book.get(t, {}).get(lang) or (store.phrase(t, lang) if store else None) for t in texts}
    missing = [t for t, v in known.items() if not v]
    if missing and not s.offline:
        got = lines(missing, [lang], s)[lang]
        for t, g in zip(missing, got or []):
            known[t] = g["text"]
            if store and not g["doubt"]:
                store.keep_phrase(t, lang, g["text"])
    return [known[t] or t for t in texts]


def fill(text: str, lang: str, s: Settings, **values: str) -> str:
    """One of Arzi's own sentences with its {values} put in."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m[1], m[0])), say([text], lang, s)[0])
