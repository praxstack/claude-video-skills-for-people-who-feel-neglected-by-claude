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
    # the original voice's length plus 0.25 of the breath after it: a line's extra time (a question's thinking
    # pause, a chapter card's hold) comes after that and stays silent
    room = s["voice"] + 0.25
    speed = max(1.0, min(1.4, length(f) / room))   # speed up only if a line overruns its beat
    ms = int((s["start"] + 0.25) * 1000)
    filters.append(f"[{i+2}:a]atempo={speed:.3f},adelay={ms}|{ms}[a{i}]")
filters.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0[v]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append("[1:a][v]amix=inputs=2:normalize=0,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "lc787-revideo-edge.mp4"], check=True)
print("Wrote lc787-revideo-edge.mp4")
