"""Step 3: put the films, their captions and every sound together, with a title, the laptop app and the end card."""
from __future__ import annotations

import html
import json
import sys

from common import AUDIO, DEMO, OUT, RAW, ROOT, WORK, need, run, scenes, wav_seconds

STATIC = ROOT / "app" / "static"
CSS = """*{margin:0;box-sizing:border-box}body{width:1920px;height:1080px;font-family:'Anek Latin','Anek Devanagari','Nirmala UI',sans-serif;color:#fff;overflow:hidden}
.frame{background:#14163a}.cap{position:absolute;left:160px;right:160px;top:932px;height:148px;display:flex;align-items:center;gap:30px;font-size:35px;line-height:1.28;font-weight:480;text-wrap:balance}.cap img{width:58px}
.card{background:linear-gradient(90deg,#0f1036eb,#0f1036b0 55%,#0f103640)}.in{position:absolute;left:150px;top:0;bottom:0;width:1300px;display:flex;flex-direction:column;justify-content:center}
.logo{display:flex;align-items:center;gap:26px;font-size:76px;font-weight:600}.logo img{width:112px}h1{font-size:88px;line-height:1.1;font-weight:570;margin-top:44px;text-wrap:balance}
.made{font-size:52px;font-weight:570;margin-top:52px;color:#ffc64d}.small{font-size:32px;line-height:1.5;margin-top:30px;color:#e9e7ff}
.lap{background:#14163a}.lap .pic{position:absolute;left:0;right:0;top:32px;height:900px;display:grid;place-items:center}.lap .pic img{height:880px;border-radius:12px;box-shadow:0 30px 70px #0009}"""


def end_card(cfg: dict) -> str:
    return (f"<div class=logo><img src='{(STATIC / 'logo.svg').as_uri()}'>Arzi</div><h1>{html.escape(cfg['promise'])}</h1><p class=made>{html.escape(cfg['credit'])}</p>"
            f"<p class=small>Built on Sarvam AI: Saaras, Sarvam 105B, Prism, Translate, Bulbul, Dictate, Document AI, Token Factory, Managed Agents, Samvaad and Content Studio<br>{html.escape(cfg['code'])}</p>")


def captions(marks: list, start: float, end: float) -> list[tuple[str, float]]:
    """What stands under the picture, and for how long."""
    out = [("", marks[0][0] - start)] if marks[0][0] > start else []
    return out + [(text, max(.05, (marks[i + 1][0] if i + 1 < len(marks) else end) - at)) for i, (at, text) in enumerate(marks)]


def pictures(cards: dict[str, tuple[str, str]]) -> None:
    from playwright.sync_api import sync_playwright
    (WORK / "cards").mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page(viewport={"width": 1920, "height": 1080})
        page = WORK / "card.html"
        for name, (kind, body) in cards.items():
            page.write_text(f"<!doctype html><meta charset=utf-8><link rel=stylesheet href='https://fonts.googleapis.com/css2?family=Anek+Latin:wght@400..700&family=Anek+Devanagari:wght@400..700&display=block'><style>{CSS}</style><body class={kind}>{body}", encoding="utf-8")
            g.goto(page.as_uri())
            g.evaluate("document.fonts.ready.then(() => 1)")
            g.screenshot(path=str(WORK / "cards" / f"{name}.png"), omit_background=True)
        b.close()


def listed(name: str, rows: list[tuple[str, float]]) -> str:
    f = WORK / f"{name}.txt"
    f.write_text("".join(f"file '{p}'\nduration {d:.4f}\n" for p, d in [*rows, (rows[-1][0], .04)]), encoding="utf-8")
    return str(f)


def main() -> None:
    ff, cfg = need("ffmpeg"), scenes()
    words, logo = {x["id"]: x["text"] for x in cfg["scenes"]}, f"<img src='{(STATIC / 'logo.svg').as_uri()}'>"
    cap = lambda text: f"<div class=cap>{logo}<p>{html.escape(text)}</p></div>"
    films = {}                                                             # the live take, then the screens filmed from the examples
    for name in ("take", "call", "more", "new"):
        if (RAW / name).is_dir():
            film = json.loads((WORK / f"{name}.json").read_text(encoding="utf-8"))
            films[name] = {**film, "start": film["shots"][0], "caps": captions(film["captions"], film["shots"][0], film["end"])}
    laptop = [p for p in (WORK / "laptop1.png", WORK / "laptop2.png") if p.exists()]
    pictures({"title": ("card", f"<div class=in><div class=logo>{logo}Arzi</div><h1>{html.escape(cfg['title'])}</h1></div>"), "end": ("card", f"<div class=in>{end_card(cfg)}</div>"),
              **{f"{name}{i:02d}": ("frame", cap(text)) for name, f in films.items() for i, (text, _) in enumerate(f["caps"])},
              **{f"lap{i}": ("lap", f"<div class=pic><img src='{p.as_uri()}'></div>" + cap(words["n11"] + (" The application shown is a sample." if i else ""))) for i, p in enumerate(laptop)}})
    out = ["-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-video_track_timescale", "30000", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    cards, parts = (WORK / "cards").as_posix(), []

    def card(name: str, land: int, line: str, secs: float) -> None:
        run([ff, "-v", "error", "-y", "-stream_loop", "-1", "-i", str(STATIC / f"land-{land}.mp4"), "-loop", "1", "-i", f"{cards}/{name}.png", "-i", str(AUDIO / f"{line}.wav"),
             "-filter_complex", f"[0:v]scale=1920:1080,setsar=1[a];[a][1:v]overlay,fade=in:0:15,fade=out:st={secs - .5}:d=0.5[v];[2:a]adelay=500:all=1,apad=whole_dur={secs}[s]", "-map", "[v]", "-map", "[s]", "-t", str(secs), *out, str(WORK / f"{name}.mp4")])
        parts.append(f"{name}.mp4")
    card("title", 1, "n0", wav_seconds(AUDIO / "n0.wav") + 1.2)

    def join(name: str) -> None:
        """One film with its captions and sounds. A film whose pictures are gone stays as it was joined before."""
        if name not in films:
            if (WORK / f"{name}.mp4").exists():
                parts.append(f"{name}.mp4")
            return
        f = films[name]
        shots, start, end = f["shots"], f["start"], f["end"]
        long = end - start
        film = listed(f"{name}-shots", [((RAW / name / f"{i:05d}.jpg").as_posix(), (shots[i + 1] if i + 1 < len(shots) else end) - at) for i, at in enumerate(shots)])
        strip = listed(f"{name}-caps", [(f"{cards}/{name}{i:02d}.png", d) for i, (_, d) in enumerate(f["caps"])])
        sounds = sorted(f["sounds"], key=lambda x: x["at"])
        each = [f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo" + (f",atrim=0:{max(.1, x['end'] - x['at']):.3f}" if x["end"] else "") + f",adelay={max(0, int((x['at'] - start) * 1000))}:all=1[s{i}]" for i, x in enumerate(sounds)]
        mix = ";".join(each) + ";" + "".join(f"[s{i}]" for i in range(len(sounds))) + f"amix={len(sounds)}:normalize=0:dropout_transition=0,apad=whole_dur={long:.3f}[s]"
        run([ff, "-v", "error", "-y", *[a for x in sounds for a in ("-i", x["file"])], "-filter_complex", mix, "-map", "[s]", "-t", f"{long:.3f}", str(WORK / f"{name}.wav")])   # the sound first: both at once fill the memory
        run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", strip, "-vf", "fps=30,setsar=1", "-t", f"{long:.3f}", *out[:8], str(WORK / f"{name}-strip.mp4")])   # then the captions, as an even stream
        run([ff, "-v", "error", "-y", "-i", str(WORK / f"{name}-strip.mp4"), "-f", "concat", "-safe", "0", "-i", film, "-i", str(WORK / f"{name}.wav"),
             "-filter_complex", "[0:v]fps=30,setsar=1[a];[1:v]fps=30,scale=in_range=pc:out_range=tv,format=yuv420p,setsar=1[b];[a][b]overlay=160:20:eof_action=repeat[v]", "-map", "[v]", "-map", "2:a", "-t", f"{long:.3f}", *out, str(WORK / f"{name}.mp4")])
        parts.append(f"{name}.mp4")
    join("take")
    join("call")
    join("more")
    join("new")
    if laptop:
        secs = wav_seconds(AUDIO / "n11.wav") + 1.0
        rows = listed("laps", [(f"{cards}/lap{i}.png", secs / len(laptop)) for i in range(len(laptop))])
        run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", rows, "-i", str(AUDIO / "n11.wav"), "-filter_complex", f"[0:v]fps=30,setsar=1[v];[1:a]adelay=300:all=1,apad=whole_dur={secs}[s]", "-map", "[v]", "-map", "[s]", "-t", str(secs), *out, str(WORK / "laptop.mp4")])
        parts.append("laptop.mp4")
    card("end", 3, "n12", wav_seconds(AUDIO / "n12.wav") + 3.6)
    (WORK / "parts.txt").write_text("".join(f"file '{(WORK / x).as_posix()}'\n" for x in parts), encoding="utf-8")
    run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "parts.txt"), "-c", "copy", "-movflags", "+faststart", str(OUT)])
    print("Joined:", ", ".join(parts))


if __name__ == "__main__":
    main()
