# Voices script.json with Kokoro-82M (offline) and lays out the timeline from the real line lengths.
# Usage: python3 tts.py <kokoro-dir> [voice] [speed]
# Writes audio/narration.wav, timing.js (read by index.html) and timeline.json (for re-voicing).
import json, os, sys
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

KDIR = sys.argv[1]
VOICE = sys.argv[2] if len(sys.argv) > 2 else "af_heart"
SPEED = float(sys.argv[3]) if len(sys.argv) > 3 else 1.1   # the delivered film's speed
GAP = 0.32          # silence between lines of one scene
SR = 24000
here = os.path.dirname(os.path.abspath(__file__))
script = json.load(open(os.path.join(here, "script.json")))
k = Kokoro(os.path.join(KDIR, "kokoro-v1.0.onnx"), os.path.join(KDIR, "voices-v1.0.bin"))
# a cached line is reused only for the same model files (size and modification time), voice, speed and text
MODEL = "|".join(f"{os.path.getsize(f)}:{int(os.path.getmtime(f))}" for f in (os.path.join(KDIR, "kokoro-v1.0.onnx"), os.path.join(KDIR, "voices-v1.0.bin")))

def trim(x, thr=0.004):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(0.03 * SR)); b = min(len(x), idx[-1] + int(0.08 * SR))
    return x[a:b]

cache = os.path.join(here, "audio", "lines"); os.makedirs(cache, exist_ok=True)
t = 0.0
clips, scenes, lines, timeline = [], {}, {}, []
for sc in script:
    s0 = t
    t += sc.get("lead", 0.2)
    for i, ln in enumerate(sc["lines"]):
        path = os.path.join(cache, f"{ln['id']}.wav")
        key = f"{MODEL}|{VOICE}|{SPEED}|{ln['say']}"
        if os.path.exists(path) and os.path.exists(path + ".key") and open(path + ".key").read() == key:
            x, _ = sf.read(path)
        else:
            x, sr = k.create(ln["say"], voice=VOICE, speed=SPEED, lang="en-us")
            x = trim(np.asarray(x, dtype=np.float32))
            sf.write(path, x, SR); open(path + ".key", "w").write(key)
        d = len(x) / SR
        clips.append((t, x))
        lines[ln["id"]] = {"start": round(t, 3), "end": round(t + d, 3), "cap": ln["cap"], "scene": sc["id"]}
        t += d
        if ln.get("pause"):
            lines[ln["id"]]["pause"] = ln["pause"]
            t += ln["pause"]
        if i < len(sc["lines"]) - 1:
            t += GAP
    t += sc.get("tail", 0.4)
    if sc.get("card"):
        t = max(t, s0 + 2.6)
    scenes[sc["id"]] = {"start": round(s0, 3), "end": round(t, 3), "chapter": sc["chapter"]}
    timeline.append({"start": round(s0, 3), "dur": round(t - s0, 3), "chapter": sc["chapter"],
                     "text": " ".join(l["say"] for l in sc["lines"]),
                     "lines": [{"start": lines[l["id"]]["start"], "text": l["say"], **({"pause": l["pause"]} if l.get("pause") else {})}
                               for l in sc["lines"]]})
total = round(t, 3)
out = np.zeros(int(total * SR) + SR, dtype=np.float32)
for st, x in clips:
    a = int(st * SR); out[a:a + len(x)] += x
peak = np.max(np.abs(out)); out = out / peak * 0.89
sf.write(os.path.join(here, "audio", "narration.wav"), out[: int(total * SR)], SR)
with open(os.path.join(here, "timing.js"), "w") as f:
    f.write("window.TIMING = " + json.dumps({"total": total, "scenes": scenes, "lines": lines}) + ";\n")
json.dump(timeline, open(os.path.join(here, "timeline.json"), "w"), indent=1)
print("total", total)
for sid, s in scenes.items():
    print(f"{sid:8s} {s['start']:7.2f} {s['end']-s['start']:6.2f}")
