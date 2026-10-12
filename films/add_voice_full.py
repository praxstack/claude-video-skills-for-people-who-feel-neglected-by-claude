# Adds a natural edge-tts voice to cheapest-flights-full.mp4.
# Setup: pip install edge-tts   (and install ffmpeg)
# Run in the folder with the MP4 and full-timeline.json:
#   python add_voice_full.py                    -> en-US-AriaNeural
#   python add_voice_full.py en-IN-NeerjaNeural
# Other voices: en-US-JennyNeural, en-US-GuyNeural, en-GB-SoniaNeural, en-IN-PrabhatNeural
import asyncio, json, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
scenes = json.load(open("full-timeline.json"))

async def tts():
    for i, s in enumerate(scenes):
        await edge_tts.Communicate(s["text"], VOICE, rate="+5%").save(f"v{i}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())

inputs, filters = ["-i", "cheapest-flights-full.mp4"], []
for i, s in enumerate(scenes):
    inputs += ["-i", f"v{i}.mp3"]
    room = s["dur"] - 0.3
    speed = max(1.0, min(1.5, length(f"v{i}.mp3") / room))   # speed up only if a line overruns its scene
    ms = int(s["start"] * 1000) + 150
    filters.append(f"[{i+1}:a]atempo={speed:.3f},adelay={ms}|{ms}[a{i}]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append("".join(f"[a{i}]" for i in range(len(scenes))) + f"amix=inputs={len(scenes)}:normalize=0,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-shortest", "cheapest-flights-full-voiced.mp4"], check=True)
print("Wrote cheapest-flights-full-voiced.mp4")
