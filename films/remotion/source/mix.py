# Builds the soundtrack: Kokoro voice clips placed at timeline times + a soft synthesized pad that ducks under the voice.
import json, numpy as np, soundfile as sf
SR = 48000
tl = json.load(open("out/timeline.json"))
total = tl[-1]["start"] + tl[-1]["dur"]
N = int(round(total * SR))   # exactly the composition's length, so the muxed MP4 has no silent tail
voice = np.zeros(N)
for e in tl:
    s, sr = sf.read(f"public/vo/{e['key']}.wav")
    if s.ndim > 1: s = s.mean(1)
    s = np.interp(np.arange(0, len(s) * SR / sr) * sr / SR, np.arange(len(s)), s)  # resample to 48k
    i = int((e["start"] + 0.05) * SR)
    voice[i:i + len(s)] += s[: N - i]
voice *= 0.9 / max(1e-6, np.abs(voice).max())

# ── music: slow pad over Am - F - C - G, 8 s per chord, plus a quiet pluck arpeggio
t = np.arange(N) / SR
def midi(m): return 440 * 2 ** ((m - 69) / 12)
chords = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
pad = np.zeros(N); arp = np.zeros(N)
L = 8.0
for c0 in range(int(total / L) + 2):
    ch = chords[c0 % 4]
    a, b = int(c0 * L * SR), int(min(N, (c0 * L + L + 2.5) * SR))
    if a >= N: break
    tt = t[a:b] - c0 * L
    env = np.minimum(1, tt / 2.5) * np.minimum(1, np.maximum(0, (L + 2.5 - tt) / 2.5))
    for m in ch:
        f = midi(m)
        for det in (-0.12, 0.12):
            pad[a:b] += env * (np.sin(2 * np.pi * f * (1 + det / 100) * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)) / 8
    for k in range(16):  # eighth-note arpeggio, very soft
        m = ch[[0, 1, 2, 3, 2, 1, 2, 3][k % 8]] + 12
        s0 = int((c0 * L + k * 0.5) * SR)
        if s0 >= N: break
        n = min(int(1.6 * SR), N - s0)
        u = np.arange(n) / SR
        arp[s0:s0 + n] += np.sin(2 * np.pi * midi(m) * u) * np.exp(-u * 3.2) * 0.12
# simple feedback-delay "room"
for d, g in ((0.29, 0.35), (0.47, 0.25), (0.71, 0.18)):
    k = int(d * SR); arp[k:] += g * arp[:-k].copy()
music = pad + arp
def smooth(x, w):  # moving average via cumulative sum
    c = np.cumsum(np.concatenate([[0.0], x])); h = w // 2
    lo = np.clip(np.arange(len(x)) - h, 0, len(x)); hi = np.clip(np.arange(len(x)) + h + 1, 0, len(x))
    return (c[hi] - c[lo]) / (hi - lo)
music = smooth(music, 24)  # gentle lowpass
music /= np.abs(music).max()
# fade in/out
fade = np.minimum(1, t / 3) * np.minimum(1, np.maximum(0, (total - t) / 3))
music *= fade
# ducking from voice envelope
env = smooth(np.abs(voice), int(0.05 * SR))
env = smooth((env > 0.01).astype(float), int(0.6 * SR))
gain = 0.16 * (1 - 0.6 * np.clip(env, 0, 1))
mix = voice + music * gain
mix /= max(1.0, np.abs(mix).max() / 0.95)
sf.write("out/soundtrack.wav", np.stack([mix, mix], 1).astype(np.float32), SR)
sf.write("out/music.wav", np.stack([music * 0.16, music * 0.16], 1).astype(np.float32), SR)
print("wrote", total, "s")
