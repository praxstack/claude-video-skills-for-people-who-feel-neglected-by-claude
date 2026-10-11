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

inputs, filters = ["-i", "cheapest-flights-explainer.mp4"], []
for i, s in enumerate(starts):
    inputs += ["-i", f"scene{i}.mp3"]
    filters.append(f"[{i+1}:a]adelay={s}|{s}[a{i}]")
mix = "".join(f"[a{i}]" for i in range(len(caps)))
filters.append(f"{mix}amix=inputs={len(caps)}:normalize=0[out]")
subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
                "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac",
                "cheapest-flights-explainer-voiced.mp4"], check=True)
print("Wrote cheapest-flights-explainer-voiced.mp4")
