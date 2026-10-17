# Builds the soundtrack: Kokoro narration placed on the beat timeline, a soft synthesized
# music bed that ducks under the voice, and a whoosh on each chapter wipe.
# Usage: python3 voice/mix.py timeline.json voice_dir out_dir
import json, os, sys, numpy as np, soundfile as sf

SR = 48000
tl = json.load(open(sys.argv[1]))
vdir, out = sys.argv[2], sys.argv[3]
LEAD = 0.25
total = tl[-1]["start"] + tl[-1]["dur"] + 0.4   # the film ends 0.4 s after the last beat (the closing HUD fade in main.tsx)
N = int(total * SR)

def box(x, k):
    """np.convolve(x, np.ones(k) / k, mode="same") from a running sum: O(n), where the direct form is O(n*k)."""
    n = len(x); c = np.concatenate(([0.0], np.cumsum(x, dtype=np.float64)))
    j = np.arange(n) + (k - 1) // 2
    return (c[np.minimum(j + 1, n)] - c[np.maximum(j - k + 1, 0)]) / k

def load(path):
    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    if sr != SR:  # linear resample (Kokoro is 24 kHz)
        t = np.arange(int(len(x) * SR / sr)) * sr / SR
        x = np.interp(t, np.arange(len(x)), x).astype("float32")
    return x

# ---------- narration ----------
voice = np.zeros(N, "float32")
for s in tl:
    x = load(f"{vdir}/{s['id']}.wav")
    i = int((s["start"] + LEAD) * SR)
    voice[i:i + len(x)] += x[: N - i]
voice *= 0.89 / (np.abs(voice).max() + 1e-9)

# ---------- music bed ----------
t = np.arange(N) / SR
def hz(m): return 440 * 2 ** ((m - 69) / 12)
# Am9, Fmaj7, Cadd9, G6 : 8 s each, slow and warm
chords = [[45, 57, 60, 64, 71], [41, 57, 60, 64, 69], [48, 55, 62, 64, 67], [43, 55, 59, 62, 64]]
CH = 8.0
pad = np.zeros(N, "float32")
for ci in range(int(total / CH) + 2):
    notes = chords[ci % 4]
    a, b = ci * CH - 1.5, (ci + 1) * CH + 1.5
    ia, ib = max(0, int(a * SR)), min(N, int(b * SR))
    if ia >= ib: continue
    tt = t[ia:ib]
    env = np.clip(np.minimum((tt - a) / 2.0, (b - tt) / 2.0), 0, 1) ** 1.5
    seg = np.zeros(ib - ia, "float32")
    for j, m in enumerate(notes):
        f = hz(m)
        amp = 0.5 if j == 0 else 0.22
        seg += amp * (np.sin(2 * np.pi * f * tt) + 0.6 * np.sin(2 * np.pi * f * 1.004 * tt + j)
                      + 0.12 * np.sin(2 * np.pi * 2 * f * tt))
    pad[ia:ib] += seg * env
# soft plucked arpeggio, 8th notes at 84 bpm
step = 60 / 84 / 2
pl = np.zeros(N, "float32")
L = int(1.2 * SR); dec = np.exp(-np.arange(L) / SR * 5.0).astype("float32")
for k in range(int(total / step)):
    ts = k * step
    notes = chords[int(ts / CH) % 4][1:]
    m = notes[[0, 2, 1, 3, 2, 1, 3, 2][k % 8]] + 12
    i = int(ts * SR); n = min(L, N - i)
    if n <= 0: break
    tone = np.sin(2 * np.pi * hz(m) * np.arange(n) / SR) + 0.25 * np.sin(2 * np.pi * 2 * hz(m) * np.arange(n) / SR)
    pl[i:i + n] += (0.16 if k % 2 == 0 else 0.1) * tone * dec[:n]
music = pad / (np.abs(pad).max() + 1e-9) * 0.6 + pl
# fade in/out
fade = np.clip(np.minimum(t / 3.0, (total - t) / 3.5), 0, 1)
music *= fade

# duck under voice (smoothed envelope)
env = np.abs(voice)
w = int(0.25 * SR)
env = box(env, w).astype("float32")
env = np.clip(env / 0.05, 0, 1)
duck = 1.0 - 0.55 * env
music *= duck

# ---------- whooshes on chapter wipes ----------
rng = np.random.default_rng(7)
wh = np.zeros(N, "float32")
for s in tl:
    if s["id"] in ("p1", "b1", "q1", "a1", "c1"):
        L = int(1.0 * SR); i = int(s["start"] * SR)
        noise = rng.standard_normal(L).astype("float32")
        # one-pole low-pass with a rising then falling cutoff
        y = np.zeros(L, "float32"); acc = 0.0
        cut = np.concatenate([np.linspace(0.01, 0.25, L // 2), np.linspace(0.25, 0.02, L - L // 2)])
        for n in range(L):
            acc += cut[n] * (noise[n] - acc); y[n] = acc
        e = np.sin(np.linspace(0, np.pi, L)) ** 2
        n = min(L, N - i)
        wh[i:i + n] += (y * e)[:n] * 0.9

music_only = music * (10 ** (-20 / 20)) / (np.abs(music).max() + 1e-9) + wh * 0.2
mix = voice + music_only
mix *= 0.95 / max(1.0, np.abs(mix).max())

os.makedirs(out, exist_ok=True)
sf.write(f"{out}/narration.wav", voice, SR)
sf.write(f"{out}/music.wav", music_only.astype("float32"), SR)
sf.write(f"{out}/mix.wav", mix.astype("float32"), SR)
print("wrote", out, f"{total:.1f}s")
