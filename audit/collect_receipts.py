#!/usr/bin/env python3
"""Copy each starter film's evidence from its run project into audit/receipts/<tool>/ so the report's numbers can be
checked from the repository alone.

    python3 audit/collect_receipts.py /path/to/runs [tool ...]

Per tool it copies the strict legibility report, the pipeline state, the QA report, the audio evaluation and the
delivery notes, writes a small JPEG of the QA contact sheet, and records the delivered MP4's size and SHA-256 (the
MP4s themselves are too large for git; they are kept beside the repo, see README.md)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "receipts")
TOOLS = ["gsap", "manim", "hyperframes", "remotion", "theatrejs", "threejs", "revideo", "motion-canvas", "handdrawn"]
FILES = {"stills/legibility.json": "legibility.json", ".video-state.json": "video-state.json",
         "qa/report.json": "qa-report.json", "audio-eval.json": "audio-eval.json", "deliver/NOTES.md": "NOTES.md"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def collect(runs, tool):
    src, dst = os.path.join(runs, tool), os.path.join(OUT, tool)
    os.makedirs(dst, exist_ok=True)
    missing = []
    for rel, name in FILES.items():
        p = os.path.join(src, rel)
        if os.path.isfile(p) and not os.path.islink(p):
            shutil.copyfile(p, os.path.join(dst, name))
        else:
            missing.append(rel)
    sheet = os.path.join(src, "qa", "contact-sheet.png")
    if os.path.isfile(sheet):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", sheet, "-vf", "scale=1600:-2", "-q:v", "4",
                        os.path.join(dst, "contact-sheet.jpg")], check=True)
    deliver = os.path.join(src, "deliver")
    films = sorted(f for f in os.listdir(deliver) if f.endswith(".mp4")) if os.path.isdir(deliver) else []
    film = [{"file": f, "bytes": os.path.getsize(os.path.join(deliver, f)), "sha256": sha256(os.path.join(deliver, f))}
            for f in films]
    json.dump({"tool": tool, "films": film, "missing": missing}, open(os.path.join(dst, "film.json"), "w"), indent=1)
    return missing, film


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    runs = sys.argv[1]
    for t in sys.argv[2:] or TOOLS:
        missing, film = collect(runs, t)
        print(f"{t}: {len(film)} film(s)" + (f", missing {missing}" if missing else ""))
