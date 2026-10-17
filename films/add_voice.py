# Adds a natural Microsoft neural voice (free, via edge-tts) to the explainer MP4.
# Setup:  pip install edge-tts     and install ffmpeg
# Run:    python add_voice.py              (default voice en-US-AriaNeural)
#         python add_voice.py en-IN-NeerjaNeural
# Other good voices: en-US-JennyNeural, en-US-GuyNeural, en-GB-SoniaNeural, en-IN-PrabhatNeural
import asyncio, json, subprocess, sys, edge_tts

VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AriaNeural"
caps = json.load(open("captions.json"))

async def main():
    for i, c in enumerate(caps):
        await edge_tts.Communicate(c, VOICE, rate="+5%").save(f"scene{i}.mp3")
asyncio.run(main())

# Scene start times match the page's timing: each scene lasts max(4.5s, 55ms per caption character).
starts, t = [], 0
for c in caps:
    starts.append(t)
    t += max(4500, len(c) * 55)

def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())

# Those scenes are shorter than their spoken lines (the captions were timed for reading), so each scene's picture is
# held on its last frame until its line has been said, plus a breath, and the next scene and line start after that:
# lines never overlap, and the voiced film runs longer than the silent one.
VIDEO = "cheapest-flights-explainer.mp4"
END = length(VIDEO)
inputs, filters, at = ["-i", VIDEO], [], 0.0
for i, s in enumerate(starts):
    a, b = s / 1000, (starts[i + 1] / 1000 if i + 1 < len(starts) else END)
    hold = max(0.0, length(f"scene{i}.mp3") + 0.4 - (b - a))
    inputs += ["-i", f"scene{i}.mp3"]
    filters.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={hold:.3f}[v{i}]")
    ms = int(at * 1000)
    filters.append(f"[{i+1}:a]adelay={ms}|{ms}[a{i}]")
    at += b - a + hold
n = len(caps)
filters.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]")
# padded with silence to the retimed film's length, so it never ends with the last line (resampled first, as in the
# other swap scripts; -shortest is not used, since apad and the picture come from the same graph here)
filters.append("".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,aresample=48000,apad=whole_dur={at:.3f}[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
                "-map", "[v]", "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                "cheapest-flights-explainer-voiced.mp4"], check=True)
print("Wrote cheapest-flights-explainer-voiced.mp4")
