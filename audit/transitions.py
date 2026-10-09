#!/usr/bin/env python3
"""transitions.py <tool> <mp4> [--runs DIR] [--out DIR]: one contact strip per chapter change, 12 frames at 5 fps
from 1.2 s before the first line of the chapter to 1.2 s after it, so a card covering content or a one-frame pop
shows up. Chapter starts come from deliver/timeline.json (first line per chapter).

Chapter names and times are read from JSON and passed to ffmpeg as argument-list values, never through a shell or
an interpolated program: a chapter name is data from the script author, not code."""
import argparse
import json
import os
import subprocess
import sys


def chapters(timeline):
    seen = []
    for ln in timeline:
        if not any(c["name"] == ln["chapter"] for c in seen):
            seen.append({"n": len(seen), "name": str(ln["chapter"]), "start": float(ln["start"])})
    return seen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool")
    ap.add_argument("mp4")
    ap.add_argument("--runs", default="/home/claude/work/runs")
    ap.add_argument("--out", default=os.environ.get("OUT", "/home/claude/work/audit/transitions"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tl = os.path.join(a.runs, a.tool, "deliver", "timeline.json")
    if not os.path.isfile(tl):
        tl = os.path.join(a.runs, a.tool, "timeline.json")
    with open(tl, encoding="utf-8") as f:
        chs = chapters(json.load(f))
    for c in chs:
        if c["n"] == 0:
            continue
        start = max(0.0, c["start"] - 1.2)
        out = os.path.join(a.out, f"{a.tool}-ch{c['n']}.jpg")
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-t", "2.4", "-i", a.mp4,
               "-vf", "fps=5,scale=480:270,tile=6x2:padding=4:margin=4", "-frames:v", "1", out]
        r = subprocess.run(cmd)
        if r.returncode != 0:
            sys.exit(f"ffmpeg failed for chapter {c['n']} ({c['name']!r})")
        print(f"{out}  ({c['name']!r} at {c['start']:.2f}s, frames from {start:.2f}s)")


if __name__ == "__main__":
    main()
