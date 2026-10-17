# Optional: swap the built-in Kokoro voice for a Microsoft edge-tts voice, on your own laptop.
# Setup: pip install edge-tts   (and install ffmpeg)
# Run next to the MP4, timeline.json and audio/bed.m4a:
#   python add_voice_edge.py                     -> en-US-AriaNeural
#   python add_voice_edge.py en-IN-NeerjaNeural
#   python add_voice_edge.py en-US-AriaNeural source/silent.mp4 source/audio/bed.m4a source/timeline.json   (after a rebuild)
# Each scripted line starts exactly where the animation expects it (timeline.json "lines").
import asyncio, json, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else "lc787-hyperframes.mp4"
BED = sys.argv[3] if len(sys.argv) > 3 else "audio/bed.m4a"
TIMELINE = sys.argv[4] if len(sys.argv) > 4 else "timeline.json"   # after a rebuild, the rebuilt timing
lines = [l for s in json.load(open(TIMELINE)) for l in s["lines"]]

async def tts():
    for i, l in enumerate(lines):
        await edge_tts.Communicate(l["text"], VOICE).save(f"v{i:03d}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())

END = length(VIDEO)   # -shortest stops at the video's end, so the last line must fit before it
inputs, filt = ["-i", VIDEO, "-i", BED], []
for i, l in enumerate(lines):
    inputs += ["-i", f"v{i:03d}.mp3"]
    room = (lines[i + 1]["start"] if i + 1 < len(lines) else END) - l["start"] - 0.15 - l.get("pause", 0)   # a question's think pause stays silent
    speed = max(1.0, min(1.4, length(f"v{i:03d}.mp3") / room))     # speed up only if a line would overlap the next
    ms = int(l["start"] * 1000)
    filt.append(f"[{i + 2}:a]atempo={speed:.3f},aresample=48000,adelay={ms}|{ms}[a{i}]")
filt.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,volume=2[v]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filt.append("[v][1:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad[out]")
out = VIDEO.replace(".mp4", f"-{VOICE}.mp4")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
print("wrote", out)
