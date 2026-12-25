"""Fill Arzi's own sentences and the page's words for every language, and check each one.

    python -m tools.phrases                 # only what is missing
    python -m tools.phrases ta-IN bn-IN     # only these languages
    python -m tools.phrases --check         # read every saved line again, and write the ones that fail once more

The English, Marathi and Hindi are written by hand, and so are the legal sentences and official terms in eleven more
languages (kb/by_hand.json, kb/ui.json).
Sarvam writes the rest: the 105B model with the official terms where it is strong, Sarvam Translate where that is
stronger. Sarvam Prism then compares each line with the English, and a line that fails, or that nobody could check, is
written again. What still fails is printed for a person to look at.

Writes kb/phrases.json and app/static/text/<language>.json.
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app import agent, clock, counter, kb, letter, sarvam_client as sc, translate
from app.config import ROOT, Settings
from app.lang import LANGS, SCRIPT, foreign
from app.letter import title

BOOK, HAND, UI, OUT = ROOT / "kb" / "phrases.json", ROOT / "kb" / "by_hand.json", ROOT / "kb" / "ui.json", ROOT / "app" / "static" / "text"
TRANSLATE_FIRST = {"sat-IN", "mni-IN", "ks-IN", "brx-IN"}   # their page words only: a letter's sentences are translated when first needed
AT_ONCE = {"chat": threading.Semaphore(4), "translate": threading.Semaphore(4), "check": threading.Semaphore(6)}
EVERY, _next, _turn = {"chat": 1.1, "translate": 1.1, "check": 0.6}, {}, threading.Lock()   # seconds between two calls, under Sarvam's limits
KEEP = re.compile(r"\{\w+\}")
NAMES = re.compile(r"\{\w+\}|\bhttps?://\S+|\b[\w-]+(?:\.[\w-]+)+\b|Aaple Sarkar|Arzi|Sarvam|WhatsApp")   # these stay in English letters
UNCHECKED = 0.9
PROMPT = """You are the {name} translator of Arzi, an app with which people in India speak and get an application or complaint letter to a government office.
Translate every value into natural, polite, everyday {name} in its own script. Letters use formal {name}. Buttons stay short.
Keep every {{word in curly brackets}} and every [[ ]] exactly where the {name} sentence needs it. Translate the words inside [[ ]] but keep the brackets. Keep numbers as 0-9.
{{arzi}} is the app's name: keep it as {{arzi}}, and treat it as a thing, not a man or a woman. Always use the polite word for "you". Never answer in English.
{terms}Return JSON with the same keys."""


def _patient(kind: str, fn):
    """This runs hundreds of calls, so it waits when Sarvam asks for a pause instead of giving up as the app does."""
    for wait in (3, 6, 12, 20, 25, None):
        with _turn:
            start = _next[kind] = max(time.monotonic(), _next.get(kind, 0) + EVERY[kind])
        time.sleep(max(0, start - time.monotonic()))
        try:
            with AT_ONCE[kind]:
                return fn()
        except Exception as e:
            code = getattr(e, "status_code", None)
            if wait is None or (code and 400 <= code < 500 and code not in (408, 429)):
                print(f"    {kind} gave up: {type(e).__name__} {code}", flush=True)
                raise
            time.sleep(wait)
            sc.reset()


def needed() -> list[str]:
    own = [*agent.FIXED, *letter.FIXED, *clock.FIXED, *counter.PHRASES, clock.APPEAL_CLOCK["why"], *(x for s in kb.services().values() for x in kb.sentences(s)), *(o["name"]["en-IN"] for o in kb.offices().values()), *(n["en-IN"] for n in kb.names().values())]
    return list(dict.fromkeys(own))


def _by_hand(en: str, lang: str, hand: dict) -> str | None:
    return hand.get(en, {}).get(lang) or kb.by_hand(en, lang)


def _fits(en: str, text: str, lang: str) -> bool:
    """The same {values}, blanks and numbers, the app's name, and the right script."""
    return bool(text) and not translate._numbers_differ(en, text) and ("Arzi" in en) == ("Arzi" in text) and sorted(KEEP.findall(en)) == sorted(KEEP.findall(text)) and en.count("[[") == text.count("[[") == text.count("]]") \
        and not foreign(text, lang) and (bool(re.search(f"[{SCRIPT[lang]}]", text)) or not re.search(r"[A-Za-z]{3}", NAMES.sub("", en)))


def _trim(en: str, text: str | None) -> str | None:
    """No full stop where the English has none: a button or a subject is not a sentence. And a plain | is not a full stop."""
    text = re.sub(r"\s*\|", "।", text or "")
    return (text if en.endswith((".", ":", "?")) else title(text)) or None


def leftover(en: str, text: str) -> bool:
    """An English word that should have been translated. Short forms such as RTI may stay."""
    return any(not (w.isupper() and w in en) for w in re.findall(r"[A-Za-z]{3,}", NAMES.sub("", text)))


def _big(items: dict[str, str], lang: str, s: Settings, terms: str) -> dict[str, str]:
    try:
        m = _patient("chat", lambda: sc.chat([{"role": "system", "content": PROMPT.format(name=LANGS[lang].en, terms=terms)},
                                              {"role": "user", "content": json.dumps(items, ensure_ascii=False)}], s, json_mode=True, max_tokens=6000, what="phrases"))
        return {k: re.sub(r"\s+", " ", str(v)).strip() for k, v in sc.parse_json(m.content or "{}").items() if k in items}
    except Exception:
        return {}


def _small(items: dict[str, str], lang: str, s: Settings) -> dict[str, str]:
    """Sarvam Translate, with {values} travelling as numbered marks like the blanks do."""
    names = {k: KEEP.findall(v) for k, v in items.items()}
    sent = {}
    for k, v in items.items():
        for i, n in enumerate(names[k]):
            v = v.replace(n, f"[{90 + i}]", 1)
        sent[k] = v
    texts, out = list(sent.values()), {}
    packed, labels = translate._pack(texts)
    got: list[str] = []
    for part in translate._parts(packed + labels, 900):
        got += _patient("translate", lambda: translate._all(part, lang, s, sc.TRANSLATE)) or [""] * (part.count("\n") + 1)
    for i, k in enumerate(items):
        t = translate._unpack(packed[i], re.sub(r"\[(9\d)\]", lambda m: names[k][int(translate.ascii_digits(m[1])) - 90] if int(translate.ascii_digits(m[1])) - 90 < len(names[k]) else "", translate.ascii_digits(got[i])), got[len(packed):])
        out[k] = re.sub(r"\s+", " ", t).strip()
    return out


def _judge(items: dict[str, str], got: dict[str, str], lang: str, s: Settings) -> dict[str, float]:
    """How likely each line is to be wrong. A line that could not be checked counts as wrong."""
    out = {k: UNCHECKED if _fits(items[k], got.get(k, ""), lang) else 1.0 for k in items}
    good = [k for k in items if out[k] < 1]
    for part in (good[a:a + 10] for a in range(0, len(good), 10)):
        try:
            for k, w in zip(part, _patient("check", lambda: translate.judge([(items[k], got[k]) for k in part], lang, s))):
                out[k] = max(w, 0.5 if leftover(items[k], got[k]) else 0)
        except Exception:
            pass
    return out


def fill(texts: dict[str, str], lang: str, s: Settings, hand: dict, plain_first: bool = False) -> tuple[dict[str, str], list[str]]:
    """{key: English} -> {key: translation}, and the keys that a person should look at. The app's name travels as {arzi}."""
    texts = {k: v.replace("Arzi", "{arzi}") for k, v in texts.items()}
    terms = [f'"{en}" = "{v[lang]}"' for en, v in hand.items() if v.get(lang) and len(en) < 60]
    terms = "Use these official terms: " + "; ".join(terms) + ".\n" if terms else ""
    keys, out, score = list(texts), {}, {}

    def part(a: int) -> tuple[dict, dict, dict]:
        items = {k: texts[k] for k in keys[a:a + 20]}
        first, second = (_small, _big) if plain_first or lang in TRANSLATE_FIRST else (_big, _small)
        call = lambda f, x: f(x, lang, s, terms) if f is _big else f(x, lang, s)
        got = call(first, items)
        bad = _judge(items, got, lang, s)
        for writer in (first, second):                                # the same model once more, on just the lines that failed, then the other one
            redo = {k: items[k] for k in items if bad[k] >= 0.5}
            if not redo:
                break
            again = call(writer, redo)
            for k, w in _judge(redo, again, lang, s).items():
                if w < bad[k]:
                    got[k], bad[k] = again[k], w
        return items, got, bad
    with ThreadPoolExecutor(6) as pool:
        for items, got, bad in pool.map(part, range(0, len(keys), 20)):
            out.update({k: v.replace("{arzi}", "Arzi") for k, v in got.items() if _fits(items[k], v, lang)})
            score.update(bad)
    return {k: v for k, v in out.items() if score[k] < 0.8}, [k for k in keys if score[k] > 0.5 or k not in out]


def main() -> int:
    s = Settings()
    hand, ui = (json.loads(p.read_text(encoding="utf-8")) for p in (HAND, UI))
    book = json.loads(BOOK.read_text(encoding="utf-8")) if BOOK.exists() else {}
    check, want = "--check" in sys.argv, needed()
    langs = [l for l in ([a for a in sys.argv[1:] if a in LANGS] or LANGS) if l != "en-IN"]
    OUT.mkdir(exist_ok=True)

    def one(lang: str) -> tuple[str, dict, dict, list]:
        old_ui = json.loads(p.read_text(encoding="utf-8")) if (p := OUT / f"{lang}.json").exists() else {}
        good = lambda en, text: text if text and _fits(en, text, lang) else None
        words = {k: v.get(lang) or good(v.get("mean", v["en-IN"]), old_ui.get(k)) for k, v in ui.items()}   # the same English that it was translated from
        lines = {t: _by_hand(t, lang, hand) or good(t, book.get(t, {}).get(lang)) for t in want}
        later = lang in TRANSLATE_FIRST
        if check:                                                     # what Sarvam wrote is read again; what people wrote is not
            mine = {**{f"u:{k}": (ui[k].get("mean", ui[k]["en-IN"]), v) for k, v in words.items() if v and not ui[k].get(lang)},
                    **{f"b:{i}": (t, lines[t]) for i, t in enumerate(want) if lines[t] and not _by_hand(t, lang, hand)}}
            for k, w in _judge({k: en for k, (en, _) in mine.items()}, {k: v for k, (_, v) in mine.items()}, lang, s).items():
                if w >= 0.5:
                    print(f"    {lang} {w:.2f} {mine[k][0][:70]} => {mine[k][1][:90]}", flush=True)
                    if k[0] == "u":
                        words[k[2:]] = None
                    else:
                        lines[want[int(k[2:])]] = None
        gaps = {**{f"u:{k}": ui[k].get("mean", ui[k]["en-IN"]) for k, v in words.items() if not v}, **{f"b:{i}": t for i, t in enumerate(want) if not lines[t] and not later}}
        got, look = fill(gaps, lang, s, hand, check) if gaps and not s.offline else ({}, list(gaps))
        for k, v in got.items():
            if k[0] == "u":
                words[k[2:]] = v
            else:
                lines[want[int(k[2:])]] = v
        return lang, {k: _trim(ui[k]["en-IN"], v) for k, v in words.items()}, {t: _trim(t, v) for t, v in lines.items()}, [(gaps[k], got.get(k)) for k in look]
    spent: list[float] = []
    sc.meter = lambda what, model, units, rupees, ms, ok: spent.append(rupees)
    for lang, words, lines, look in ThreadPoolExecutor(3).map(one, langs):   # each language is saved as soon as it is done
        for t, v in lines.items():
            book.setdefault(t, {}).pop(lang, None)
            if v:
                book[t][lang] = v
        machine = [k for k in words if not ui[k].get(lang)]
        (OUT / f"{lang}.json").write_text(json.dumps({**{k: v for k, v in words.items() if v}, "_machine": bool(machine)}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        BOOK.write_text(json.dumps({t: dict(sorted(book[t].items())) for t in want if t in book}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{lang}: {len(look)} to look at, {sum(spent):.2f} rupees so far", flush=True)
        for en, v in look:
            print("   ", en, "=>", v, flush=True)
    (OUT / "en-IN.json").write_text(json.dumps({k: v["en-IN"] for k, v in ui.items()}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(want)} sentences, {len(ui)} page words, {sum(spent):.2f} rupees")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
