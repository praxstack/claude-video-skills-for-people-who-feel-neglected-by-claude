#!/usr/bin/env python3
"""edge_voice_swap.py: re-voice a finished video with a Microsoft neural voice, on your own laptop.

The video already has a natural offline voice (Kokoro) baked in. Use this only if you prefer an edge-tts
voice, for example an Indian English one. Every line starts exactly where the animation expects it.

Setup:  pip install edge-tts      (and have ffmpeg on your PATH)
Run, in the folder with the MP4, timeline.json and bed.m4a:
  python edge_voice_swap.py                         -> en-US-AriaNeural
  python edge_voice_swap.py en-IN-NeerjaNeural      (Indian English, female)
  python edge_voice_swap.py en-IN-PrabhatNeural     (Indian English, male)
  python edge_voice_swap.py en-GB-SoniaNeural my-video.mp4
List voices: edge-tts --list-voices
"""
import asyncio
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

import edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
mp4s = [f for f in glob.glob("*.mp4") if "-en-" not in f]
VIDEO = sys.argv[2] if len(sys.argv) > 2 else (mp4s[0] if mp4s else sys.exit("no .mp4 here"))
lines = json.load(open("timeline.json", encoding="utf-8"))
tmp = tempfile.mkdtemp()


# the same split voice.py makes: . ? ! (and closing quotes) before a space, or a full-width 。？！
SENTENCE_END = re.compile(r"[.?!][\"'\u201d\u2019)\]]*\s+(?=\S)|[\u3002\uff1f\uff01][\u300d\u300f\u201d\u2019\uff09\"']*\s*(?=\S)")


# a period after these is not a sentence end ("e.g. a list", "Dr. Rao", "J. K."), so the line is not cut there
ABBREV = {"mr", "mrs", "ms", "dr", "prof", "st", "jr", "sr", "vs", "etc", "e.g", "i.e", "cf", "approx", "fig", "eq"}


def _abbrev(text, end):
    word = re.search(r"(\S*)$", text[:end]).group(1).lstrip("\"'\u201c\u2018([")
    return word.lower() in ABBREV or (len(word) == 1 and word.isupper())


def sentences(text):
    out, at = [], 0
    for m in SENTENCE_END.finditer(text):
        if text[m.start()] == "." and _abbrev(text, m.start()):
            continue
        out.append(text[at:m.end()].strip())
        at = m.end()
    out.append(text[at:].strip())
    return [p for p in out if p]


async def tts():
    # one call per sentence, joined by the line's pause, so the pacing matches the film's own voice
    for i, ln in enumerate(lines):
        pause, text = float(ln.get("pause", 0)), (ln.get("say") or ln["text"]).strip()
        parts = sentences(text) if pause > 0 else [text]
        files = [os.path.join(tmp, f"v{i:03d}-{j:02d}.mp3") for j in range(len(parts))]
        for part, f in zip(parts, files):
            await edge_tts.Communicate(part, VOICE).save(f)
        pads = "".join(f"[{j}:a]aresample=48000,aformat=channel_layouts=mono" + (f",apad=pad_dur={pause}" if j < len(files) - 1 else "")
                       + f"[s{j}];" for j in range(len(files)))
        subprocess.run(["ffmpeg", "-y", "-v", "error", *sum((["-i", f] for f in files), []), "-filter_complex",
                        pads + "".join(f"[s{j}]" for j in range(len(files))) + f"concat=n={len(files)}:v=0:a=1",
                        os.path.join(tmp, f"v{i:03d}.wav")], check=True)
        print(f"{i + 1}/{len(lines)}", end="\r", flush=True)
asyncio.run(tts())


def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())


inputs, filt = ["-i", VIDEO, "-i", "bed.m4a"], []
for i, ln in enumerate(lines):
    f = os.path.join(tmp, f"v{i:03d}.wav")
    inputs += ["-i", f]
    room = (lines[i + 1]["start"] if i + 1 < len(lines) else ln["start"] + ln["dur"]) - ln["start"] - 0.12
    speed = max(1.0, min(1.35, length(f) / max(room, 0.5)))  # speed up only if a line would run into the next
    ms = int(ln["start"] * 1000)
    filt.append(f"[{i + 2}:a]atempo={speed:.3f},aresample=48000,adelay={ms}|{ms}[a{i}]")
filt.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,volume=1.6[v]")
filt.append("[v][1:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[out]")
out = os.path.splitext(VIDEO)[0] + f"-{VOICE}.mp4"
if os.path.islink(out) or os.path.isfile(out):  # -y would write through a link left there: replace the entry itself
    os.unlink(out)
subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
print("\nwrote", out)
