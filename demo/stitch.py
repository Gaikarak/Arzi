"""Step 3: join the recorded scenes into demo/arzi-demo.mp4 with the request and reply audio and captions."""
from __future__ import annotations

import json

from common import OUT, WORK, ff_path, font_file, need, run, scenes

W, H, FPS, AR = 1280, 720, 30, 44100
BAND = 90  # caption strip under the screen, so captions never cover what Arzi shows
NAVY = "0x1b1f3b"
ENC = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-ar", str(AR), "-ac", "2", "-b:a", "160k"]


def text_filter(text, name, size, middle, font) -> str:
    """Draw each line on its own, centred around `middle`. ffmpeg picks one script per line, so a Devanagari
    line must not share a line with Latin text or its joined letters come apart."""
    lines = text.splitlines()
    step = int(size * 1.5)
    top = middle - step * len(lines) // 2
    out = []
    for i, line in enumerate(lines):
        tf = WORK / f"{name}_{i}.txt"
        tf.write_bytes(line.encode("utf-8"))
        f = f"drawtext=textfile='{ff_path(tf)}':fontsize={size}:fontcolor=white:x=(w-text_w)/2:y={top + i * step}:y_align=font"
        if font:
            f += f":fontfile='{ff_path(font)}'"
        out.append(f)
    return ",".join(out)


def card(ffmpeg, text, secs, name, font) -> str:
    out = WORK / f"{name}.mp4"
    run([ffmpeg, "-y", "-f", "lavfi", "-i", f"color=c={NAVY}:s={W}x{H}:d={secs}:r={FPS}",
         "-f", "lavfi", "-i", f"anullsrc=r={AR}:cl=stereo", "-t", str(secs),
         "-vf", text_filter(text, name, 40, H // 2, font), *ENC, "-shortest", str(out)])
    return str(out)


def scene_clip(ffmpeg, row, sc, voiced, font) -> str:
    start = max(0.0, row["t_req"] - 1.0)
    end = row["t_end"]
    length = end - start
    inputs = ["-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", row["video"]]
    tracks, n = [], 1
    for wav, t in ((row.get("req_wav"), row["t_req"]), (row.get("rep_wav"), row["t_rep"])):
        if wav:
            inputs += ["-i", wav]
            ms = int(max(0.0, t - start) * 1000)
            tracks.append(f"[{n}:a]aresample={AR},aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{n}]")
            n += 1
    caption = sc["caption"]
    if voiced.get(sc["id"]) == "bulbul":
        caption += "\n(request voiced by Bulbul)"
    vf = (f"[0:v]scale=-2:{H - BAND},pad={W}:{H}:(ow-iw)/2:0:color={NAVY},setsar=1,fps={FPS},"
          f"{text_filter(caption, 'cap_' + sc['id'], 26, H - BAND // 2, font)}[v]")
    if tracks:
        labels = "".join(f"[a{i}]" for i in range(1, n))
        af = ";".join(tracks) + f";{labels}amix=inputs={n - 1}:normalize=0:duration=longest,apad[a]"
    else:
        af = f"anullsrc=r={AR}:cl=stereo[a]"
    out = WORK / f"scene_{sc['id']}.mp4"
    run([ffmpeg, "-y", *inputs, "-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[a]",
         "-t", f"{length:.2f}", *ENC, str(out)])
    return str(out)


def end_text(cfg, timeline) -> str:
    """The end card names only what the video shows: no photo scene, no Document AI."""
    filmed = {row["id"] for row in timeline}
    if any(s["kind"] == "photo" and s["id"] in filmed for s in cfg["scenes"]):
        return cfg["end"]
    return cfg["end"].replace(" · Document AI", "")


def main() -> None:
    ffmpeg = need("ffmpeg")
    timeline = json.loads((WORK / "timeline.json").read_text(encoding="utf-8"))
    voiced_path = WORK / "voiced.json"
    voiced = json.loads(voiced_path.read_text(encoding="utf-8")) if voiced_path.exists() else {}
    cfg = scenes()
    by_id = {s["id"]: s for s in cfg["scenes"]}
    font = font_file()
    parts = [card(ffmpeg, cfg["title"], 3, "title", font)]
    parts += [scene_clip(ffmpeg, row, by_id[row["id"]], voiced, font) for row in timeline]
    parts.append(card(ffmpeg, end_text(cfg, timeline), 4, "end", font))
    lst = WORK / "parts.txt"
    lst.write_text("".join(f"file '{p.replace(chr(92), '/')}'\n" for p in parts), encoding="utf-8")
    run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(OUT)])
    print(f"Done: {OUT}")


if __name__ == "__main__":
    main()
