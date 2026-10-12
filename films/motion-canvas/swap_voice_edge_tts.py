# Optional: replace the built-in Kokoro voice with an edge-tts voice.
# The MP4 already has narration. Run this only if you prefer an edge-tts voice.
# Setup: pip install edge-tts   (and install ffmpeg)
# Run in the folder with the MP4 and timeline.json:
#   python swap_voice_edge_tts.py                     -> en-US-AriaNeural
#   python swap_voice_edge_tts.py en-IN-NeerjaNeural
#   python swap_voice_edge_tts.py en-US-AriaNeural <the MP4 the editor rendered under source/output/> source/src/timeline.json   (after a rebuild)
import asyncio, json, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else "cheapest-flights-motion-canvas.mp4"   # the delivered film by default
TIMELINE = sys.argv[3] if len(sys.argv) > 3 else "timeline.json"   # after a rebuild, the rebuilt timing (source/src/timeline.json)
lines = json.load(open(TIMELINE))

async def tts():
    for i, s in enumerate(lines):
        await edge_tts.Communicate(s["say"], VOICE).save(f"v{i}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())

END = length(VIDEO)   # -shortest stops at the video's end, so the last line must fit before it
inputs, filters = ["-i", VIDEO], []
for i, s in enumerate(lines):
    inputs += ["-i", f"v{i}.mp3"]
    room = (lines[i + 1]["start"] if i + 1 < len(lines) else END) - s["start"] - 0.15
    speed = max(1.0, min(1.5, length(f"v{i}.mp3") / room))   # speed up only if a line would overrun
    ms = int(s["start"] * 1000)
    filters.append(f"[{i+1}:a]atempo={speed:.3f},adelay={ms}|{ms}[a{i}]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append("".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                VIDEO.replace(".mp4", "-edge-tts.mp4")], check=True)
print("Wrote", VIDEO.replace(".mp4", "-edge-tts.mp4"))
