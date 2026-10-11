# Generate one Kokoro clip per beat and record durations.
import json, sys, os, soundfile as sf
from kokoro_onnx import Kokoro
KD = sys.argv[1]; voice = sys.argv[2] if len(sys.argv) > 2 else "af_heart"
k = Kokoro(f"{KD}/kokoro-v1.0.onnx", f"{KD}/voices-v1.0.bin")
beats = json.load(open("voice/beats.json"))
os.makedirs("public/vo", exist_ok=True)
durs = {}
for b in beats:
    s, sr = k.create(b["say"], voice=voice, speed=1.0, lang="en-us")
    sf.write(f"public/vo/{b['key']}.wav", s, sr)
    durs[b["key"]] = round(len(s) / sr, 3)
    print(b["key"], durs[b["key"]], flush=True)
json.dump(durs, open("src/durations.json", "w"), indent=1)
