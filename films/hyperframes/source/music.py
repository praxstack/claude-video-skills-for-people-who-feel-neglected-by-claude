# Writes audio/music.wav (calm synthesized pad + soft keys, deterministic) and audio/sfx.wav
# (soft whooshes on chapter fly-throughs), both 48 kHz stereo, lengths matched to timing.js.
import json, os
import numpy as np, soundfile as sf

here = os.path.dirname(os.path.abspath(__file__))
TM = json.loads(open(os.path.join(here, "timing.js")).read()[len("window.TIMING = "):-2])
SR = 48000
T = TM["total"]
n = int(T * SR)
t = np.arange(n) / SR
rng = np.random.default_rng(787)

def midi(m): return 440.0 * 2 ** ((m - 69) / 12)

def fft_convolve(x, h):
    L = len(x) + len(h) - 1
    N = 1 << (L - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(h, N), N)[:L]

def box(x, k):
    """np.convolve(x, np.ones(k) / k, mode="same") from a running sum: O(n), where the direct form is O(n*k)."""
    n = len(x); c = np.concatenate(([0.0], np.cumsum(x, dtype=np.float64)))
    j = np.arange(n) + (k - 1) // 2
    return (c[np.minimum(j + 1, n)] - c[np.maximum(j - k + 1, 0)]) / k

# Progression (bright, calm): Cmaj7, Am7, Fmaj7, G6 ; 76 bpm, 4 beats per chord
BPM = 76; beat = 60 / BPM; bar = 4 * beat
chords = [[48, 55, 59, 64], [45, 52, 55, 60], [41, 48, 52, 57], [43, 50, 52, 59]]
pad = np.zeros(n); keys = np.zeros(n); bass = np.zeros(n)
nb = int(np.ceil(T / bar)) + 1
for b in range(nb):
    ch = chords[b % 4]
    s0 = b * bar
    i0 = int(s0 * SR); i1 = min(n, int((s0 + bar + 1.6) * SR))
    if i0 >= n: break
    tt = t[i0:i1] - s0
    env = np.minimum(1, tt / 0.9) * np.where(tt > bar, np.exp(-(tt - bar) / 0.6), 1.0)
    for m in ch:
        for det in (-0.004, 0.0, 0.0045):
            f = midi(m + 12) * (1 + det)
            pad[i0:i1] += env * (np.sin(2 * np.pi * f * tt + det * 900) + 0.18 * np.sin(4 * np.pi * f * tt)) / 12
    fb = midi(ch[0] - 12)
    bass[i0:i1] += env * np.sin(2 * np.pi * fb * tt) * 0.22
    # soft keys: one note per beat, chord tones up an octave, felt-piano-ish decay
    pattern = [ch[1] + 24, ch[2] + 24, ch[3] + 24, ch[2] + 24]
    for k in range(4):
        if (b * 4 + k) % 8 in (3, 7) and b % 2: continue
        st = s0 + k * beat
        j0 = int(st * SR); j1 = min(n, int((st + 2.4) * SR))
        if j0 >= n: break
        u = t[j0:j1] - st
        f = midi(pattern[k])
        e = np.exp(-u / 0.55) * np.minimum(1, u / 0.006)
        vel = 0.55 + 0.25 * ((b * 4 + k) % 3 == 0)
        keys[j0:j1] += vel * e * (np.sin(2 * np.pi * f * u) + 0.32 * np.sin(4 * np.pi * f * u) * np.exp(-u / 0.25) + 0.08 * np.sin(6 * np.pi * f * u) * np.exp(-u / 0.12)) / 7

dry = pad * 0.55 + keys * 0.9 + bass * 0.8
# reverb: exponentially decaying noise IR (seeded)
ir_len = int(2.8 * SR)
irt = np.arange(ir_len) / SR
irL = rng.standard_normal(ir_len) * np.exp(-irt / 0.75); irR = rng.standard_normal(ir_len) * np.exp(-irt / 0.75)
irL /= np.sqrt((irL ** 2).sum()); irR /= np.sqrt((irR ** 2).sum())
wetL = fft_convolve(dry, irL)[:n]; wetR = fft_convolve(dry, irR)[:n]
music = np.stack([dry * 0.7 + wetL * 0.55, dry * 0.7 + wetR * 0.55], 1)

# arrangement: fuller on cards and the outro, thinner under the questions
g = np.full(n, 0.8)
def ramp(a, b, v, fade=1.0):
    i0, i1 = int(a * SR), int(min(T, b) * SR)
    seg = np.full(i1 - i0, v)
    f = int(fade * SR)
    g[i0:i1] = seg
for sid, sc in TM["scenes"].items():
    if sid.startswith("q"): ramp(sc["start"], sc["end"], 0.6)
# smooth the gain curve
g = box(g, int(0.8 * SR))
# fade in / out
g *= np.minimum(1, t / 1.5) * np.minimum(1, (T - t) / 2.5)
music *= g[:, None]

# duck under the narration
v, vsr = sf.read(os.path.join(here, "audio", "narration.wav"))
vi = np.interp(t, np.arange(len(v)) / vsr, np.abs(v))
w = int(0.05 * SR)
envv = np.sqrt(box(vi ** 2, w))
envv = envv / (envv.max() + 1e-9)
act = (envv > 0.04).astype(float)
act = box(act, int(0.35 * SR))
duck = 1 - 0.55 * np.clip(act, 0, 1)
music *= duck[:, None]
music /= np.abs(music).max() + 1e-9
sf.write(os.path.join(here, "audio", "music.wav"), (music * 0.9).astype(np.float32), SR)

# whooshes: filtered noise swell at each chapter fly-through
sfx = np.zeros((n, 2))
for sid, sc in TM["scenes"].items():
    if not sid.startswith("c") or sid == "code": continue
    st = sc["end"] - 0.75
    d = 0.95
    i0 = int(st * SR); m = int(d * SR)
    u = np.arange(m) / m
    noise = rng.standard_normal((m, 2))
    # crude band-limit: moving average (low-pass) minus heavier average (high-pass)
    def ma(x, w): return np.apply_along_axis(lambda c: np.convolve(c, np.ones(w) / w, mode="same"), 0, x)
    band = ma(noise, 6) - ma(noise, 60)
    env = np.sin(np.pi * np.clip(u, 0, 1)) ** 2 * (u ** 0.6)
    pan = np.stack([1 - 0.35 * u, 0.65 + 0.35 * u], 1)
    sfx[i0:i0 + m] += band * env[:, None] * pan * 0.6
sf.write(os.path.join(here, "audio", "sfx.wav"), sfx.astype(np.float32), SR)
print("ok", T)
