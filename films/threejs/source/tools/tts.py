# Generates one narration clip per scene with Kokoro (offline) and writes durations.json
import json, sys, os, soundfile as sf
from kokoro_onnx import Kokoro
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
model_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, 'kokoro')
voice = sys.argv[2] if len(sys.argv) > 2 else 'af_heart'
k = Kokoro(os.path.join(model_dir, 'kokoro-v1.0.onnx'), os.path.join(model_dir, 'voices-v1.0.bin'))
script = json.load(open(os.path.join(root, 'src', 'script.json')))
os.makedirs(os.path.join(root, 'audio'), exist_ok=True)
out = {}
for s in script:
    samples, sr = k.create(s.get('say', s['text']), voice=voice, speed=float(os.environ.get('SPEED','1.1')), lang='en-us')
    sf.write(os.path.join(root, 'audio', s['id'] + '.wav'), samples, sr)
    out[s['id']] = round(len(samples) / sr, 3)
    print(s['id'], out[s['id']], flush=True)
json.dump(out, open(os.path.join(root, 'src', 'durations.json'), 'w'), indent=1)
