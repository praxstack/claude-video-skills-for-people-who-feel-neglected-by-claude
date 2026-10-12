# Optional: swap the built-in Kokoro narration for a Microsoft edge-tts voice (run on your laptop;
# edge-tts is blocked in the cloud sandbox that rendered this film).
# Setup: pip install edge-tts ; ffmpeg on PATH
# Run in this folder:  python add_voice_edge.py [voice] [video] [bed] [timeline]     e.g. en-US-AriaNeural, en-IN-NeerjaNeural, en-GB-SoniaNeural
# Needs timeline.json, a silent or voiced video and the bed (music + sound effects, no voice). The defaults are the
# delivered pip-cheapest-flights.mp4, bed.m4a and timeline.json; after a rebuild pass
# source/build/video.mp4 source/build/bed.wav source/timeline.json so the new voice follows the rebuilt timing.
import asyncio, json, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else "pip-cheapest-flights.mp4"
BED = sys.argv[3] if len(sys.argv) > 3 else "bed.m4a"
TIMELINE = sys.argv[4] if len(sys.argv) > 4 else "timeline.json"   # after a rebuild, the rebuilt timing
scenes = json.load(open(TIMELINE))

async def tts():
    for i, s in enumerate(scenes):
        await edge_tts.Communicate(s["text"], VOICE).save(f"v{i}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())

inputs, filters = ["-i", VIDEO, "-i", BED], []
for i, s in enumerate(scenes):
    inputs += ["-i", f"v{i}.mp3"]
    room = s["dur"] - s.get("think", 0) - 0.6           # keep think-pauses silent
    speed = max(1.0, min(1.35, length(f"v{i}.mp3") / room))
    ms = int((s["start"] + 0.35) * 1000)
    filters.append(f"[{i+2}:a]atempo={speed:.3f},adelay={ms}|{ms},volume=1.6[a{i}]")
filters.append("".join(f"[a{i}]" for i in range(len(scenes))) + f"amix=inputs={len(scenes)}:normalize=0[voice]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append("[1:a][voice]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", f"pip-cheapest-flights-{VOICE}.mp4"], check=True)
print(f"Wrote pip-cheapest-flights-{VOICE}.mp4")
