# Composes a soft piano bed (plus a two-tone airport chime on every "leg" card), then mixes it
# under the narration clips at the times in timeline.json and muxes the result onto the silent video.
# Usage: python3 mix.py [video-silent.mp4] [out.mp4]
import json, os, subprocess, sys
import numpy as np
import soundfile as sf

here = os.path.dirname(os.path.abspath(__file__))
video = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "video-silent.mp4")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "cheapest-flights-gsap.mp4")
SR = 48000
scenes = json.load(open(os.path.join(here, "timeline.json")))
TOTAL = scenes[-1]["start"] + scenes[-1]["dur"]
N = int(TOTAL * SR) + SR
rng = np.random.default_rng(787)

def box(x, k):
    """np.convolve(x, np.ones(k) / k, mode="same") from a running sum: O(n), where the direct form is O(n*k)."""
    n = len(x); c = np.concatenate(([0.0], np.cumsum(x, dtype=np.float64)))
    j = np.arange(n) + (k - 1) // 2
    return (c[np.minimum(j + 1, n)] - c[np.maximum(j - k + 1, 0)]) / k

def midi(m): return 440.0 * 2 ** ((m - 69) / 12)

def piano(f, dur, vel):
    n = int(dur * SR); t = np.arange(n) / SR
    amps = [1, .42, .22, .11, .06, .035]
    y = np.zeros(n)
    for h, a in enumerate(amps, 1):
        fh = f * h * (1 + 0.0004 * h * h)          # slight string stiffness
        y += a * np.sin(2 * np.pi * fh * t + rng.uniform(0, 6.28)) * np.exp(-t * (0.9 + 0.55 * h + f / 900))
    y *= 1 - np.exp(-t / 0.004)
    y[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
    return vel * y

def bell(f, dur, vel):
    n = int(dur * SR); t = np.arange(n) / SR
    y = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, a, d in [(1, 1, 1.6), (2.0, .35, 2.4), (2.76, .25, 3.5), (5.4, .1, 6)])
    return vel * y * (1 - np.exp(-t / 0.002))

L = np.zeros(N); Rr = np.zeros(N)
def add(sig, at, pan=0.0):
    i = max(0, int(at * SR)); j = min(N, i + len(sig))
    if j <= i:  # starts past the end (the closing chord can land after the 1 s tail)
        return
    sig = sig[: j - i]
    L[i:j] += sig * np.sqrt(0.5 * (1 - pan)); Rr[i:j] += sig * np.sqrt(0.5 * (1 + pan))

# D major: Dmaj9 - Bm7 - Gmaj7 - A7sus4, one bar each at 72 bpm
beat = 60 / 72
bars = [(38, [62, 66, 69, 73, 76]), (35, [59, 62, 66, 69, 74]), (43, [62, 66, 67, 71, 74]), (45, [62, 64, 67, 69, 74])]
pattern = [0, 2, 1, 3, 2, 4, 3, 1]
t = 0.0; b = 0
while t < TOTAL - 2:
    bass, chord = bars[b % 4]
    add(piano(midi(bass), 3.5, 0.55), t, -0.2)
    add(piano(midi(bass + 12), 3.0, 0.22), t + 2 * beat, -0.2)
    for i, idx in enumerate(pattern):
        m = chord[idx]
        jitter = rng.normal(0, 0.008)
        vel = (0.30 if i % 2 == 0 else 0.22) * rng.uniform(0.85, 1.1)
        add(piano(midi(m), 2.6, vel), t + i * beat / 2 + jitter, (m - 66) / 14)
    t += 4 * beat; b += 1
# last chord rings out
add(piano(midi(38), 5, .5), t, -.2)
for m in [62, 66, 69, 73, 76]: add(piano(midi(m), 5, .18), t + rng.uniform(0, .05), (m - 66) / 14)

# simple room reverb: convolve with decaying noise
ir_n = int(2.2 * SR); ti = np.arange(ir_n) / SR
ir = rng.normal(0, 1, ir_n) * np.exp(-ti / 0.45)
ir = np.convolve(ir, np.ones(24) / 24, mode="same"); ir /= np.abs(ir).sum() / 6
def conv(x):
    m = 1 << int(np.ceil(np.log2(len(x) + ir_n)))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[: len(x)]
L = 0.75 * L + 0.25 * conv(L); Rr = 0.75 * Rr + 0.25 * conv(Rr)

# airport chime on each chapter card (A5 then F#5), dry so it stays crisp
for s in scenes:
    if s["id"].startswith("leg"):
        add(bell(midi(81), 2.5, .16), s["start"] + .15, .25)
        add(bell(midi(78), 2.8, .16), s["start"] + .6, -.25)

music = np.stack([L, Rr], 1)
music /= np.abs(music).max()

# narration
voice = np.zeros(N)
for s in scenes:
    y, sr = sf.read(os.path.join(here, "voice", s["id"] + ".wav"))
    if y.ndim > 1: y = y.mean(1)
    y = np.interp(np.arange(int(len(y) * SR / sr)) * sr / SR, np.arange(len(y)), y)
    i = int(s["voiceAt"] * SR); voice[i:i + len(y)] += y[: N - i]
voice *= 0.89 / np.abs(voice).max()

# duck the music while someone is talking
env = box(np.abs(voice), SR // 5)
env = np.clip(env / (env.max() * 0.25), 0, 1)
env = box(env, SR // 3)
gain = 0.20 * (1 - 0.5 * env)
fade = np.ones(N); fade[: SR] = np.linspace(0, 1, SR); fade[-3 * SR:] = np.linspace(1, 0, 3 * SR)
mix = music * (gain * fade)[:, None] + voice[:, None]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write(os.path.join(here, "music.wav"), (music * 0.2 * fade[:, None]).astype(np.float32), SR)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(here, "music.wav"), "-c:a", "aac", "-b:a", "160k", os.path.join(here, "music.m4a")], check=True)
sf.write(os.path.join(here, "mix.wav"), mix.astype(np.float32), SR)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", os.path.join(here, "mix.wav"), "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
print("wrote", out)
