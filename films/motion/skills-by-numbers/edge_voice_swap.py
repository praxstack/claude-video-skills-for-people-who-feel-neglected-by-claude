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
  python edge_voice_swap.py en-IN-NeerjaNeural source/out/video.mp4 source/audio/bed.m4a   (after a re-render)
List voices: edge-tts --list-voices
"""
import asyncio
import glob
import json
import os
import subprocess
import sys
import tempfile

import edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
mp4s = [f for f in glob.glob("*.mp4") if "-en-" not in f]
VIDEO = sys.argv[2] if len(sys.argv) > 2 else (mp4s[0] if mp4s else sys.exit("no .mp4 here"))
BED = sys.argv[3] if len(sys.argv) > 3 else "bed.m4a"   # the music and effects without the voice
lines = json.load(open("timeline.json", encoding="utf-8"))
tmp = tempfile.mkdtemp()


async def tts():
    for i, ln in enumerate(lines):
        await edge_tts.Communicate(ln.get("say") or ln["text"], VOICE).save(os.path.join(tmp, f"v{i:03d}.mp3"))
        print(f"{i + 1}/{len(lines)}", end="\r", flush=True)
asyncio.run(tts())


def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())


inputs, filt = ["-i", VIDEO, "-i", BED], []
for i, ln in enumerate(lines):
    f = os.path.join(tmp, f"v{i:03d}.mp3")
    inputs += ["-i", f]
    room = (lines[i + 1]["start"] if i + 1 < len(lines) else ln["start"] + ln["dur"]) - ln["start"] - 0.12
    if ln.get("think"):  # a question's countdown starts where its voice ended (start + voiceDur) and stays silent
        room = min(room, ln["voiceDur"])
    speed = max(1.0, min(1.35, length(f) / max(room, 0.5)))  # speed up only if a line would run into the next
    ms = int(ln["start"] * 1000)
    filt.append(f"[{i + 2}:a]atempo={speed:.3f},aresample=48000,adelay={ms}|{ms}[a{i}]")
filt.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,volume=1.6[v]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filt.append("[v][1:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[out]")
out = VIDEO.replace(".mp4", f"-{VOICE}.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
print("\nwrote", out)
