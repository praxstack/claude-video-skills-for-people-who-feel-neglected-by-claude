# Generates one WAV per narration line with Kokoro (offline) and writes durations.json
import json, sys, soundfile as sf
from kokoro_onnx import Kokoro
K = sys.argv[1]  # folder with kokoro-v1.0.onnx and voices-v1.0.bin
voice = sys.argv[2] if len(sys.argv) > 2 else "af_heart"
speed = float(sys.argv[3]) if len(sys.argv) > 3 else 1.05
k = Kokoro(f"{K}/kokoro-v1.0.onnx", f"{K}/voices-v1.0.bin")
lines = json.load(open("script.json"))
out = {}
for l in lines:
    s, sr = k.create(l["say"], voice=voice, speed=speed, lang="en-us")
    sf.write(f"voice/{l['id']}.wav", s, sr)
    out[l["id"]] = round(len(s) / sr, 3)
    print(l["id"], out[l["id"]], flush=True)
json.dump(out, open("voice/durations.json", "w"), indent=1)
