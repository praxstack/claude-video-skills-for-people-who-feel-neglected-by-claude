"""Generate narration WAVs with Kokoro-82M (offline neural TTS) and record durations.

usage: python make_voice.py <kokoro-v1.0.onnx> <voices-v1.0.bin> [voice] [speed]
Writes voice/<key>.wav and voice/durations.json next to this file.
"""
import json, os, sys
import soundfile as sf
from kokoro_onnx import Kokoro
from narration import LINES, spoken

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "voice")
os.makedirs(out, exist_ok=True)
model, voices = sys.argv[1], sys.argv[2]
voice = sys.argv[3] if len(sys.argv) > 3 else "am_michael"
speed = float(sys.argv[4]) if len(sys.argv) > 4 else 1.05
k = Kokoro(model, voices)
durs = {}
for key, text in LINES.items():
    samples, sr = k.create(spoken(text), voice=voice, speed=speed, lang="en-us")
    sf.write(os.path.join(out, f"{key}.wav"), samples, sr)
    durs[key] = round(len(samples) / sr, 3)
    print(key, durs[key])
json.dump(durs, open(os.path.join(out, "durations.json"), "w"), indent=1)
print("total", round(sum(durs.values()), 1))
