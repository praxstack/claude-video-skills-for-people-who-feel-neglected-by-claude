# Optional: swap the built-in Kokoro voice for a Microsoft edge-tts voice, on your laptop.
# Setup: pip install edge-tts   (and have ffmpeg on PATH)
# Run in this folder:
#   python add_edge_voice.py                      -> en-US-AndrewNeural
#   python add_edge_voice.py en-IN-PrabhatNeural
#   python add_edge_voice.py en-US-AndrewNeural source/out/draft.mp4 source/audio/music.wav source/timeline.json   (after a rebuild)
# Writes lc787-revideo-edge.mp4 (same video + music, new narration).
import asyncio, json, os, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AndrewNeural"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else "lc787-revideo.mp4"   # the delivered film by default
MUSIC = sys.argv[3] if len(sys.argv) > 3 else "music.m4a"
TIMELINE = sys.argv[4] if len(sys.argv) > 4 else "timeline.json"   # after a rebuild, the rebuilt timing
lines = json.load(open(TIMELINE))
os.makedirs("edge", exist_ok=True)

async def tts():
    for s in lines:
        await edge_tts.Communicate(s["text"], VOICE, rate="+4%").save(f"edge/{s['id']}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())

inputs, filters = ["-i", VIDEO, "-i", MUSIC], []
for i, s in enumerate(lines):
    f = f"edge/{s['id']}.mp3"
    inputs += ["-i", f]
    room = s["dur"] - 0.35
    speed = max(1.0, min(1.4, length(f) / room))   # speed up only if a line overruns its beat
    ms = int((s["start"] + 0.25) * 1000)
    filters.append(f"[{i+2}:a]atempo={speed:.3f},adelay={ms}|{ms}[a{i}]")
filters.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0[v]")
filters.append("[1:a][v]amix=inputs=2:normalize=0[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "lc787-revideo-edge.mp4"], check=True)
print("Wrote lc787-revideo-edge.mp4")
