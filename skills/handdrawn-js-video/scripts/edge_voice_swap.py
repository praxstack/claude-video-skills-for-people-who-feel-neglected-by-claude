#!/usr/bin/env python3
"""edge_voice_swap.py: re-voice a finished video with a Microsoft neural voice, on your own laptop.

The video already has a natural offline voice (Kokoro) baked in. Use this only if you prefer an edge-tts
voice, for example an Indian English one. Every line starts exactly where the animation expects it. A line the new
voice says too slowly for its slot is spoken again up to 25% faster; if one still cannot fit, nothing is written.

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
import math
import os
import subprocess
import sys
import tempfile

import edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
mp4s = [f for f in glob.glob("*.mp4") if "-en-" not in f]
VIDEO = sys.argv[2] if len(sys.argv) > 2 else (mp4s[0] if mp4s else sys.exit("no .mp4 here"))
lines = json.load(open("timeline.json", encoding="utf-8"))
tmp = tempfile.mkdtemp()
TEMPO = 1.35  # the most a spoken line is sped up to fit its slot; faster than this sounds rushed
RATE = 25     # how much faster (percent) the voice itself may speak a line that is still too long


async def say(i, rate=0):
    ln = lines[i]
    await edge_tts.Communicate(ln.get("say") or ln["text"], VOICE, rate=f"+{rate}%").save(os.path.join(tmp, f"v{i:03d}.mp3"))


async def tts():
    for i in range(len(lines)):
        await say(i)
        print(f"{i + 1}/{len(lines)}", end="\r", flush=True)
asyncio.run(tts())


def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())


def room(i):
    """The seconds line i has before the next line starts (or the film ends)."""
    ln = lines[i]
    return max((lines[i + 1]["start"] if i + 1 < len(lines) else ln["start"] + ln["dur"]) - ln["start"] - 0.12, 0.5)


# how much each line must be sped up to end before the next one starts. A line that needs more than TEMPO is
# spoken again, faster, by the voice itself; one that still cannot fit stops the swap, since it would overlap the next
need = [length(os.path.join(tmp, f"v{i:03d}.mp3")) / room(i) for i in range(len(lines))]
for i in [i for i, x in enumerate(need) if x > TEMPO]:
    rate = min(RATE, math.ceil((need[i] / TEMPO - 1) * 100) + 3)
    asyncio.run(say(i, rate))
    need[i] = length(os.path.join(tmp, f"v{i:03d}.mp3")) / room(i)
    if need[i] > TEMPO and rate < RATE:  # pauses and padding do not shrink with the rate: try the most allowed
        asyncio.run(say(i, RATE))
        need[i] = length(os.path.join(tmp, f"v{i:03d}.mp3")) / room(i)
tight = [i for i, x in enumerate(need) if x > TEMPO]
if tight:
    sys.exit(f"{VOICE} speaks too slowly for {len(tight)} line(s): even {RATE}% faster and sped up {TEMPO}x they would run "
             "into the next line, so nothing was written. Try a faster voice. "
             + "; ".join(f"line {i + 1} at {lines[i]['start']:.1f} s (\"{(lines[i].get('say') or lines[i]['text'])[:40]}\") "
                         f"takes {need[i] * room(i):.1f} s of a {room(i):.1f} s slot" for i in tight))

inputs, filt = ["-i", VIDEO, "-i", "bed.m4a"], []
for i, ln in enumerate(lines):
    f = os.path.join(tmp, f"v{i:03d}.mp3")
    inputs += ["-i", f]
    speed = max(1.0, need[i])  # speed up only if a line would run into the next (at most TEMPO, checked above)
    ms = int(ln["start"] * 1000)
    filt.append(f"[{i + 2}:a]atempo={speed:.3f},aresample=48000,adelay={ms}|{ms}[a{i}]")
filt.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,volume=1.6[v]")
filt.append("[v][1:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[out]")
out = VIDEO.replace(".mp4", f"-{VOICE}.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
print("\nwrote", out)
