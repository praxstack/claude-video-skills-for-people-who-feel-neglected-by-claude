# Builds the soundtrack: narration clips placed at their scene times, a synthesized ambient
# pad + soft plucks (written here, no samples), chapter chimes, and ducking under the voice.
# python3 tools/mix.py  -> build/narration.wav, build/music.wav, build/mix.wav
import json, os, numpy as np, soundfile as sf
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TL = json.load(open(os.path.join(root, 'src', 'timeline.json')))
SR = 48000
total = TL[-1]['start'] + TL[-1]['dur']
N = int(total * SR) + SR
t = np.arange(N) / SR
rng = np.random.default_rng(787)

# ---- narration ----
voice = np.zeros(N)
for s in TL:
    d, sr = sf.read(os.path.join(root, 'audio', s['id'] + '.wav'))
    if d.ndim > 1: d = d.mean(axis=1)
    x = np.interp(np.arange(int(len(d) * SR / sr)) * sr / SR, np.arange(len(d)), d)
    i = int(s['voiceAt'] * SR); voice[i:i + len(x)] += x[:N - i]
voice *= 0.78 / max(1e-6, np.abs(voice).max())

# ---- music ----
def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
# D major: Dmaj9, Bm9, Gmaj9, A6/9, eight seconds each
CH = [[50, 57, 61, 64, 66], [47, 54, 57, 61, 62], [43, 50, 54, 57, 59], [45, 52, 54, 57, 61]]
BAR = 8.0
padL = np.zeros(N); padR = np.zeros(N)
nb = int(total / BAR) + 2
for b in range(nb):
    t0 = b * BAR; i0 = int(t0 * SR); L = int((BAR + 3.0) * SR)
    if i0 >= N: break
    seg = np.arange(L) / SR
    env = np.minimum(1, seg / 2.5) * np.clip((BAR + 3.0 - seg) / 3.0, 0, 1)
    for k, m in enumerate(CH[b % 4]):
        f = hz(m + 12)
        for side, det in ((padL, 0.9985), (padR, 1.0015)):
            ph = 2 * np.pi * f * det * seg + 0.3 * np.sin(2 * np.pi * 0.2 * seg + k)
            w = (np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)) * env * (0.06 / (1 + 0.3 * k))
            e = min(N, i0 + L); side[i0:e] += w[:e - i0]
# one-pole low-pass for warmth
def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); k = (1 - a) * a ** np.arange(int(8 / (1 - a)))
    return np.convolve(x, k)[:len(x)]
padL, padR = lp(padL, 1800), lp(padR, 1800)
# soft plucks: sparse arpeggio notes from the current chord, an octave up
plL = np.zeros(N); plR = np.zeros(N)
step = 0.5
for n in range(int(total / step)):
    if rng.random() > 0.38: continue
    tt = n * step; chord = CH[int(tt / BAR) % 4]; m = chord[rng.integers(len(chord))] + 24
    f = hz(m); L = int(2.4 * SR); seg = np.arange(L) / SR
    env = np.exp(-seg / 0.7) * np.minimum(1, seg / 0.004)
    w = (np.sin(2 * np.pi * f * seg) + 0.35 * np.sin(4 * np.pi * f * seg) * np.exp(-seg / 0.25) + 0.12 * np.sin(6 * np.pi * f * seg) * np.exp(-seg / 0.15)) * env * 0.05
    pan = rng.random(); i0 = int(tt * SR); e = min(N, i0 + L)
    if i0 >= N: continue
    plL[i0:e] += w[:e - i0] * (1 - pan * 0.6); plR[i0:e] += w[:e - i0] * (0.4 + pan * 0.6)
# chapter chimes on the title cards
chL = np.zeros(N)
seen = set()
for s in TL:
    if s['ch'] in seen or s['ch'] == 0: continue
    seen.add(s['ch']); i0 = int((s['start'] + 0.05) * SR); L = int(3 * SR); seg = np.arange(L) / SR
    w = sum(a * np.sin(2 * np.pi * hz(m) * seg) for m, a in ((86, 0.05), (93, 0.03), (98, 0.018))) * np.exp(-seg / 0.9)
    e = min(N, i0 + L); chL[i0:e] += w[:e - i0]
musL = padL + plL + chL; musR = padR + plR + chL
# duck the music under the voice
w_ = int(0.25 * SR); cs = np.concatenate([[0], np.cumsum(np.abs(voice))])
lo = np.clip(np.arange(N) - w_ // 2, 0, N); hi = np.clip(np.arange(N) + w_ // 2, 0, N); env = (cs[hi] - cs[lo]) / w_
duck = 1 - 0.5 * np.clip(env / 0.04, 0, 1)
fade = np.clip(t / 2.5, 0, 1) * np.clip((total - t) / 4.0, 0, 1)
musL *= duck * fade; musR *= duck * fade
peak = max(np.abs(musL).max(), np.abs(musR).max()); g = 0.14 / peak
musL *= g; musR *= g
os.makedirs(os.path.join(root, 'build'), exist_ok=True)
sf.write(os.path.join(root, 'build', 'narration.wav'), voice.astype(np.float32), SR, subtype='PCM_16')
sf.write(os.path.join(root, 'build', 'music.wav'), np.stack([musL, musR], 1).astype(np.float32), SR, subtype='PCM_16')
mix = np.stack([voice + musL, voice + musR], 1)
mix *= 0.95 / max(0.95, np.abs(mix).max())
sf.write(os.path.join(root, 'build', 'mix.wav'), mix.astype(np.float32), SR, subtype='PCM_16')
print('total', round(total, 2), 's')
