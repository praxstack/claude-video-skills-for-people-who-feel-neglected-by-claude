# Generates one narration clip per scene with Kokoro-82M (offline neural TTS) and writes audio.js
# with each clip's length, which the GSAP timeline uses to size its scenes.
# Usage: python3 voice.py <dir with kokoro-v1.0.onnx and voices-v1.0.bin> [voice] [speed]
import json, os, subprocess, sys
import soundfile as sf
from kokoro_onnx import Kokoro

model_dir = sys.argv[1]
voice = sys.argv[2] if len(sys.argv) > 2 else "am_michael"
speed = float(sys.argv[3]) if len(sys.argv) > 3 else 1.1
here = os.path.dirname(os.path.abspath(__file__))
# script.js is plain JS, so let node turn it into JSON
scenes = json.loads(subprocess.check_output(["node", "-e",
    "global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify(window.SCRIPT))",
    os.path.join(here, "script.js")]))
k = Kokoro(os.path.join(model_dir, "kokoro-v1.0.onnx"), os.path.join(model_dir, "voices-v1.0.bin"))
os.makedirs(os.path.join(here, "voice"), exist_ok=True)
lens = {}
for s in scenes:
    text = s.get("say", s["cap"])
    samples, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
    sf.write(os.path.join(here, "voice", s["id"] + ".wav"), samples, sr)
    lens[s["id"]] = round(len(samples) / sr, 3)
    print(s["id"], lens[s["id"]], flush=True)
open(os.path.join(here, "audio.js"), "w").write("window.AUDIO = " + json.dumps(lens) + ";\n")
print("total speech", round(sum(lens.values()), 1))
