# Optional: swap the built-in Kokoro narration for a Microsoft edge-tts voice (run on your laptop;
# edge-tts was blocked in the cloud sandbox where the video was made).
# Setup: pip install edge-tts   (and have ffmpeg on PATH)
# Run in this folder:
#   python add_voice_edge.py                     -> en-US-AndrewNeural
#   python add_voice_edge.py en-IN-PrabhatNeural
# Other voices: en-US-AriaNeural, en-US-GuyNeural, en-GB-RyanNeural, en-IN-NeerjaNeural
import asyncio, json, os, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AndrewNeural"
scenes = json.load(open("timeline.json"))
os.makedirs("edge", exist_ok=True)

async def tts():
    for s in scenes:
        await edge_tts.Communicate(s["text"], VOICE).save(f"edge/{s['id']}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())

inputs = ["-i", "cheapest-flights-gsap.mp4", "-i", "music.m4a"]
filters = []
for i, s in enumerate(scenes):
    inputs += ["-i", f"edge/{s['id']}.mp3"]
    room = s["start"] + s["dur"] - s["voiceAt"] - 0.25
    speed = max(1.0, min(1.35, length(f"edge/{s['id']}.mp3") / room))   # speed up only if a line overruns its scene
    ms = int(s["voiceAt"] * 1000)
    filters.append(f"[{i + 2}:a]atempo={speed:.3f},adelay={ms}|{ms}[v{i}]")
n = len(scenes)
filters.append("".join(f"[v{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,volume=1.0[vo]")
filters.append("[1:a]volume=0.7[mu]")
filters.append("[vo][mu]amix=inputs=2:normalize=0[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", f"cheapest-flights-gsap-{VOICE}.mp4"], check=True)
print(f"Wrote cheapest-flights-gsap-{VOICE}.mp4")
