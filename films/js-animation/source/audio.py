# audio.py: synthesized music bed + sound effects, mixed under the narration.
# Everything is generated here with numpy (no samples). Music ducks under the voice.
# Usage: python3 audio.py   (reads build/voice.wav, build/sfx.json, timeline.json; writes build/mix.wav)
import json, os
import numpy as np, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
rng = np.random.default_rng(7)
def box(x, k):
    """np.convolve(x, np.ones(k) / k, mode="same") from a running sum: O(n), where the direct form is O(n*k)."""
    n = len(x); c = np.concatenate(([0.0], np.cumsum(x, dtype=np.float64)))
    j = np.arange(n) + (k - 1) // 2
    return (c[np.minimum(j + 1, n)] - c[np.maximum(j - k + 1, 0)]) / k

tl = json.load(open(os.path.join(HERE, "timeline.json")))
TOTAL = tl[-1]["start"] + tl[-1]["dur"]
N = int(TOTAL * SR) + SR

def t_(d): return np.arange(int(d * SR)) / SR
def env_exp(d, tau): return np.exp(-t_(d) / tau)
def midi(m): return 440.0 * 2 ** ((m - 69) / 12)
def onepole(x, a, B=128):  # simple low-pass, a in (0,1): smaller = darker
    """y[n] = a*x[n] + (1-a)*y[n-1] (SciPy's lfilter([a], [1, a - 1], x)) in numpy alone: each block of B samples is
    solved with a cumulative sum, then the blocks are chained by their last value."""
    x = np.asarray(x, dtype=np.float64); n = len(x); r = 1 - a; m = -(-n // B)
    xb = np.zeros(m * B); xb[:n] = x; xb = xb.reshape(m, B)
    rp = r ** np.arange(B)                               # r^i; 1/r^(B-1) stays finite for any a below 0.99
    y = a * rp * np.cumsum(xb / rp, axis=1)              # each block's response from rest
    carry, rB = np.zeros(m), r ** B
    for b in range(1, m): carry[b] = y[b - 1, -1] + rB * carry[b - 1]   # the output just before each block
    y += np.outer(carry, r * rp)                         # plus that earlier output decaying into the block
    return y.ravel()[:n]
def bandnoise(d, f0, f1, q=6.0):  # resonant band-pass sweeping f0->f1
    n = int(d * SR); x = rng.standard_normal(n); y = np.zeros(n); y1 = y2 = 0.0
    f = np.linspace(f0, f1, n)
    for i in range(n):
        w = 2 * np.pi * f[i] / SR; r = 1 - w / q
        y0 = x[i] * (1 - r) + 2 * r * np.cos(w) * y1 - r * r * y2
        y[i] = y0; y2, y1 = y1, y0
    return y / (np.abs(y).max() + 1e-9)
def bell(freq, d=1.2, tau=0.5):
    t = t_(d)
    return (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t / (tau * 0.4)) + 0.15 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t / (tau * 0.2))) * np.exp(-t / tau) * np.minimum(1, t / 0.003)

# ---------------- sound effects ----------------
def fx(kind):
    if kind == "pop":
        t = t_(0.14); f = 300 + 700 * np.exp(-t / 0.03)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.05) * 0.8
    if kind == "pops":
        out = np.zeros(int(0.5 * SR))
        for j, p in enumerate([1, 1.25, 1.5]):
            s = fx("pop"); s = np.interp(np.arange(0, len(s), p), np.arange(len(s)), s); i = int(j * 0.12 * SR); out[i:i + len(s)] += s[: len(out) - i]
        return out
    if kind in ("whoosh", "swish"):
        d = 0.6 if kind == "whoosh" else 0.35
        n = bandnoise(d, 350, 1800 if kind == "whoosh" else 2600, 5)
        e = np.sin(np.pi * np.linspace(0, 1, len(n))) ** 1.6
        return n * e * 0.45
    if kind == "stamp":
        t = t_(0.35); thump = np.sin(2 * np.pi * (70 + 60 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.09)
        nz = onepole(rng.standard_normal(len(t)), 0.25) * np.exp(-t / 0.03)
        return (thump * 0.9 + nz * 0.8)
    if kind == "write":
        d = 0.8; n = onepole(rng.standard_normal(int(d * SR)), 0.6); n = n - onepole(n, 0.05)
        t = t_(d); am = (0.5 + 0.5 * np.sin(2 * np.pi * 7 * t + rng.random() * 6)) ** 2 * np.sin(np.pi * t / d)
        return n * am * 0.18
    if kind == "type":
        out = np.zeros(int(2.0 * SR))
        for k in range(26):
            c = fx("tick") * (0.4 + 0.3 * rng.random()); i = int((k * 0.075 + rng.random() * 0.02) * SR); out[i:i + len(c)] += c[: len(out) - i]
        return out
    if kind == "tick":
        t = t_(0.05); return (np.sin(2 * np.pi * 2100 * t) * 0.5 + rng.standard_normal(len(t)) * 0.3) * np.exp(-t / 0.008)
    if kind == "flip":
        out = np.zeros(int(0.25 * SR)); c = fx("tick")
        out[: len(c)] += c * 0.7; i = int(0.11 * SR); out[i:i + len(c)] += c * 0.5
        sw = bandnoise(0.18, 1500, 3500, 4) * np.sin(np.pi * np.linspace(0, 1, int(0.18 * SR))) * 0.2; out[: len(sw)] += sw
        return out
    if kind == "flap":
        out = np.zeros(int(0.9 * SR))
        for k in range(16):
            c = fx("tick") * (0.35 + 0.3 * rng.random()); i = int((k * 0.045 + rng.random() * 0.01) * SR); out[i:i + len(c)] += c[: len(out) - i]
        return out
    if kind == "page":
        n = bandnoise(0.45, 2500, 4500, 3); return n * np.sin(np.pi * np.linspace(0, 1, len(n))) ** 0.7 * 0.3
    if kind == "boing":
        t = t_(0.45); f = 180 + 420 * (1 - np.exp(-t / 0.08)) + 30 * np.sin(2 * np.pi * 14 * t) * np.exp(-t / 0.15)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16) * 0.45
    if kind == "snip":
        out = np.zeros(int(0.4 * SR))
        for i0 in (0, int(0.16 * SR)):
            t = t_(0.08); s = (np.sin(2 * np.pi * 3200 * t) * 0.4 + rng.standard_normal(len(t)) * 0.5) * np.exp(-t / 0.012); out[i0:i0 + len(s)] += s
        return out
    if kind == "fall":
        t = t_(0.9); f = 1100 * np.exp(-t / 0.5) + 250
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.9) * 0.25
    if kind == "chime":
        return (bell(midi(88), 1.4, 0.45) + 0.7 * np.pad(bell(midi(95), 1.31, 0.4), (int(0.09 * SR), 0))[: int(1.4 * SR)]) * 0.35
    if kind == "tada":
        out = np.zeros(int(2.4 * SR))
        for j, m in enumerate([72, 76, 79, 84, 88]):
            b = bell(midi(m), 1.6, 0.6) * 0.35; i = int(j * 0.09 * SR); out[i:i + len(b)] += b[: len(out) - i]
        return out
    raise ValueError(kind)

GAIN = dict(pop=0.32, pops=0.3, whoosh=0.35, swish=0.25, stamp=0.55, write=0.5, type=0.45, tick=0.28, flip=0.35,
            flap=0.4, page=0.45, boing=0.3, snip=0.4, fall=0.3, chime=0.32, tada=0.5)
sfx_track = np.zeros(N)
cache = {}
for e in json.load(open(os.path.join(HERE, "build/sfx.json"))):
    k = e["type"]
    s = fx(k) if k in ("write", "type", "flap") else cache.setdefault(k, fx(k))
    i = int(e["t"] * SR); s = s * GAIN[k] * e.get("v", 1)
    sfx_track[i:i + len(s)] += s[: max(0, N - i)]

# ---------------- music bed ----------------
BEAT = 60 / 84
CHORDS = [[53, 57, 60, 64], [55, 59, 62, 67], [52, 55, 59, 62], [57, 60, 64, 67]]  # Fmaj7 G Em7 Am7
music = np.zeros((N, 2))
bar = 4 * BEAT
nbars = int(TOTAL / bar) + 2
pat = [0, 2, 3, 1, 2, 3, 1, 2]
for b in range(nbars):
    ch = CHORDS[b % 4]; t0 = b * bar; i0 = int(t0 * SR)
    # pad
    d = bar + 1.2; t = t_(d)
    pad = sum(np.sin(2 * np.pi * midi(m) * t + j) + 0.25 * np.sin(4 * np.pi * midi(m) * t) for j, m in enumerate(ch))
    pad *= np.minimum(1, t / 0.9) * np.minimum(1, np.maximum(0, (d - t) / 1.2)) * 0.035
    seg = music[i0:i0 + len(pad)]; L = len(seg)
    seg[:, 0] += pad[:L]; seg[:, 1] += np.roll(pad, int(0.012 * SR))[:L]
    # bass on beats 1 and 3
    for k in (0, 2):
        bt = t_(BEAT * 1.8); bs = np.sin(2 * np.pi * midi(ch[0] - 12) * bt) * np.exp(-bt / 0.55) * np.minimum(1, bt / 0.01) * 0.11
        j0 = i0 + int(k * BEAT * SR); seg2 = music[j0:j0 + len(bs)]; seg2 += bs[: len(seg2), None]
    # music-box arpeggio, eighth notes, some rests for air
    for k in range(8):
        if rng.random() < 0.22: continue
        m = ch[pat[k]] + 12 + (12 if (k == 5 and b % 2) else 0)
        nb = bell(midi(m), 1.2, 0.42) * 0.07 * (1 if k % 2 == 0 else 0.75)
        j0 = i0 + int(k * BEAT / 2 * SR); pan = 0.5 + 0.35 * np.sin(k + b)
        seg3 = music[j0:j0 + len(nb)]; Ln = len(seg3)
        seg3[:, 0] += nb[:Ln] * (1 - pan) * 2 * 0.6; seg3[:, 1] += nb[:Ln] * pan * 2 * 0.6
music[:, 0] = onepole(music[:, 0], 0.35); music[:, 1] = onepole(music[:, 1], 0.35)

# ---------------- voice + ducking ----------------
v, vsr = sf.read(os.path.join(HERE, "build/voice.wav"))
if v.ndim > 1: v = v.mean(axis=1)
v = np.interp(np.arange(0, len(v), vsr / SR), np.arange(len(v)), v)
voice = np.zeros(N); voice[: min(N, len(v))] = v[:N]
speech = np.abs(voice) > 0.01
rms = np.sqrt(np.mean(voice[speech] ** 2)) if speech.any() else 1
voice *= 0.11 / rms                                     # speech RMS about -19 dBFS
lvl = box(np.abs(voice), int(0.05 * SR))
duck = np.zeros(N); a_up, a_dn, acc = 1 / (0.05 * SR), 1 / (0.5 * SR), 0.0
target = np.clip(lvl / 0.05, 0, 1)
for i in range(0, N, 64):  # coarse envelope follower
    tg = target[i]; acc += (tg - acc) * (64 * (a_up if tg > acc else a_dn)); duck[i:i + 64] = min(1, max(0, acc))
mgain = 1.0 - 0.6 * duck
fade = np.minimum(1, np.arange(N) / (1.5 * SR)) * np.minimum(1, np.maximum(0, (TOTAL - np.arange(N) / SR) / 2.5))
mix = music * (mgain * fade)[:, None] * 1.0 + (voice + sfx_track)[:, None]
peak = np.abs(mix).max()
if peak > 0.95: mix *= 0.95 / peak
sf.write(os.path.join(HERE, "build/mix.wav"), mix[: int(TOTAL * SR)].astype(np.float32), SR)
bed = music * (mgain * fade)[:, None] + sfx_track[:, None]   # everything but the voice, for add_voice_edge.py
sf.write(os.path.join(HERE, "build/bed.wav"), (bed[: int(TOTAL * SR)] * min(1, 0.95 / peak)).astype(np.float32), SR)
print("mix written", round(TOTAL, 2), "s, peak", round(float(peak), 3))
