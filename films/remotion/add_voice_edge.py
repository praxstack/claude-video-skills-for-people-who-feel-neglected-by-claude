# Swap the built-in Kokoro narration for a Microsoft edge-tts voice.
# Needs: pip install edge-tts, and ffmpeg on PATH.
# Run in this folder:
#   python add_voice_edge.py                     -> en-US-AriaNeural
#   python add_voice_edge.py en-IN-NeerjaNeural  (also: en-US-GuyNeural, en-GB-SoniaNeural, en-IN-PrabhatNeural)
#   python add_voice_edge.py en-US-AriaNeural source/out/video.mp4 source/out/music.wav source/out/timeline.json   (after a rebuild)
# Uses timeline.json (one line per caption, with start time) and music.m4a (the music bed).
import asyncio, json, os, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else "cheapest-flights-remotion.mp4"   # the delivered film by default
MUSIC = sys.argv[3] if len(sys.argv) > 3 else "music.m4a"
TIMELINE = sys.argv[4] if len(sys.argv) > 4 else "timeline.json"   # after a rebuild, the rebuilt timing
lines = json.load(open(TIMELINE))
os.makedirs("edge_vo", exist_ok=True)

async def tts():
    for i, l in enumerate(lines):
        await edge_tts.Communicate(l["say"], VOICE).save(f"edge_vo/{i:03d}.mp3")
asyncio.run(tts())

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))

inputs, filt = ["-i", VIDEO, "-i", MUSIC], []
for i, l in enumerate(lines):
    f = f"edge_vo/{i:03d}.mp3"
    inputs += ["-i", f]
    # fit the line's speech slot, not its whole duration: a question's thinking gap follows the speech and stays silent
    speed = max(1.0, min(1.35, length(f) / max(0.5, l["speech"] - 0.25)))  # only speed up if a line overruns
    ms = int(l["start"] * 1000) + 50
    filt.append(f"[{i+2}:a]atempo={speed:.3f},adelay={ms}|{ms},aresample=48000[v{i}]")
n = len(lines)
filt.append("".join(f"[v{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,asplit=2[voice][sc]")
filt.append("[1:a][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[duck]")
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filt.append("[voice][duck]amix=inputs=2:normalize=0,alimiter=limit=0.95,aresample=48000,apad[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", f"cheapest-flights-remotion-{VOICE}.mp4"], check=True)
print("Wrote", f"cheapest-flights-remotion-{VOICE}.mp4")
