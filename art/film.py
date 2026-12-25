"""Joins the pictures of one place, forward and back, into the loop that the first page plays, and its still picture.

    python art/film.py <0-3> <folder with the pictures>       (needs ffmpeg)
"""
import subprocess
import sys
from pathlib import Path

place, shots = sys.argv[1], sorted(Path(sys.argv[2]).glob("*.jpg"))
out = Path(__file__).resolve().parent.parent / "app" / "static"
order = shots + shots[-2:0:-1]
names = "".join(f"file '{p.resolve().as_posix()}'\nduration {(6 / len(shots)):.6f}\n" for p in order)
grade = "eq=saturation=1.14:contrast=1.03"
even = "fps=24" if len(shots) > 100 else "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:vsbmc=1"      # every second picture is enough, the rest is worked out
listed = shots[0].parent / "order.txt"
listed.write_text(names, encoding="utf-8")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listed), "-vf", f"scale=in_range=pc:out_range=tv,format=yuv420p,{grade},{even}", "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-movflags", "+faststart", "-an", str(out / f"land-{place}.mp4")], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(shots[0]), "-vf", grade, "-q:v", "5", str(out / f"land-{place}.jpg")], check=True)
print(place, len(order), "pictures,", (out / f"land-{place}.mp4").stat().st_size // 1024, "KB")
