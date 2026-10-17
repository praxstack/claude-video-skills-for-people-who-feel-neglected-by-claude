# Optional: swap the baked-in Kokoro voice for a Microsoft edge-tts voice (run on your laptop).
# Setup: pip install edge-tts   (and install ffmpeg)
# Run in this folder:
#   python add_edge_voice.py                     -> en-US-AriaNeural
#   python add_edge_voice.py en-IN-PrabhatNeural
import asyncio, json, os, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
beats = json.load(open("timeline.json"))
os.makedirs("edge", exist_ok=True)

async def tts():
    for i, b in enumerate(beats):
        await edge_tts.Communicate(b["spoken"], VOICE).save(f"edge/v{i}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())

inputs, filters = ["-i", "lc787-manim.mp4"], []
for i, b in enumerate(beats):
    inputs += ["-i", f"edge/v{i}.mp3"]
    # the original voice's length plus most of the 0.25 s settle after it; a question's countdown comes after that
    # and stays silent
    speed = max(1.0, min(1.4, length(f"edge/v{i}.mp3") / (b["voice"] + 0.2)))  # speed up only if a line overruns
    ms = int(b["start"] * 1000) + 120
    filters.append(f"[{i+1}:a]atempo={speed:.3f},adelay={ms}|{ms}[a{i}]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append("".join(f"[a{i}]" for i in range(len(beats))) + f"amix=inputs={len(beats)}:normalize=0,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-shortest", "lc787-manim-edge-voice.mp4"], check=True)
print("Wrote lc787-manim-edge-voice.mp4")
