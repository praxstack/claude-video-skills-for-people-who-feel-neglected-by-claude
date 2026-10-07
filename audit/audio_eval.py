#!/usr/bin/env python3
"""audio_eval.py: independent audio checks for a finished explainer film (auditor tool).

  intelligibility  ASR round trip (Whisper base.en via sherpa-onnx, offline): per-line word error rate of the
                   final mix against the line's `say` text, cut at the line's planned time
  signal quality   DNSMOS P.835 (SIG/BAK/OVRL) on the clean narration track
  pacing           words per minute per line and overall; longest silence inside the film
  balance          voice vs bed (music + effects) loudness while the voice speaks

Usage: python3 audio_eval.py <project dir> [--video out/x.mp4]    or    python3 audio_eval.py --film x.mp4 (ASR only)
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np

M = "/home/claude/work/models"
SR = 16000


def pcm(path, sr=SR, start=None, dur=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{start:.3f}"] if start is not None else []) + ["-i", path]
    cmd += (["-t", f"{dur:.3f}"] if dur is not None else []) + ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.check_output(cmd), dtype=np.float32)


def recognizer():
    import sherpa_onnx
    d = os.path.join(M, "sherpa-onnx-whisper-base.en")
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=os.path.join(d, "base.en-encoder.int8.onnx"), decoder=os.path.join(d, "base.en-decoder.int8.onnx"),
        tokens=os.path.join(d, "base.en-tokens.txt"), language="en", task="transcribe", num_threads=4)


def asr(rec, x):
    s = rec.create_stream()
    s.accept_waveform(SR, x)
    rec.decode_stream(s)
    return s.result.text.strip()


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def say_int(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    for v, w in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred")):
        if n >= v:
            return say_int(n // v) + " " + w + ("" if n % v == 0 else " " + say_int(n % v))


def words(t):
    t = t.lower().replace("-", " ").replace("+", " plus ")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    t = re.sub(r"\d+", lambda m: " " + say_int(int(m.group())) + " ", t)
    t = re.sub(r"[^a-z' ]+", " ", t)
    return t.split()


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r))


def dnsmos(x):
    import onnxruntime as ort
    sess = ort.InferenceSession(os.path.join(M, "sig_bak_ovr.onnx"), providers=["CPUExecutionProvider"])
    L = int(9.01 * SR)
    if len(x) < L:
        x = np.pad(x, (0, L - len(x)))
    p_ovr = np.poly1d([-0.06766283, 1.11546468, 0.04602535])
    p_sig = np.poly1d([-0.08397278, 1.22083953, 0.0052439])
    p_bak = np.poly1d([-0.13166888, 1.60915514, -0.39604546])
    out = []
    for s in range(0, len(x) - L + 1, SR * 3):
        seg = x[s:s + L].astype(np.float32)[None, :]
        name = sess.get_inputs()[0].name
        sig, bak, ovr = sess.run(None, {name: seg})[0][0]
        out.append((p_sig(sig), p_bak(bak), p_ovr(ovr)))
    a = np.array(out)
    return {"SIG": round(float(a[:, 0].mean()), 2), "BAK": round(float(a[:, 1].mean()), 2), "OVRL": round(float(a[:, 2].mean()), 2), "segments": len(a)}


def lufs_of(x, sr=SR):
    # simple K-weight-free RMS dBFS (relative comparison only)
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", nargs="?")
    ap.add_argument("--video")
    ap.add_argument("--film", help="ASR-only mode on a film without its project")
    ap.add_argument("--chunk", type=float, default=20.0)
    a = ap.parse_args()
    rec = recognizer()
    if a.film:
        x = pcm(a.film)
        out = []
        for s in range(0, len(x), int(a.chunk * SR)):
            out.append(f"[{s / SR:6.1f}] " + asr(rec, x[s:s + int(a.chunk * SR)]))
        print("\n".join(out))
        return
    root = os.path.abspath(a.project)
    st = json.load(open(os.path.join(root, ".video-state.json")))
    video = a.video or os.path.join(root, st["config"].get("final", f"out/{st['slug']}.mp4"))
    tm = json.load(open(os.path.join(root, "timing.json")))
    mix = pcm(video)
    res, tot_w, tot_t = [], 0, 0.0
    for ln in tm["lines"]:
        s, d = ln["voiceAt"] - 0.15, ln["voiceDur"] + 0.3
        seg = mix[int(max(0, s) * SR):int((s + d) * SR)]
        hyp = asr(rec, seg)
        w = wer(ln["say"], hyp)
        n = len(ln["say"].split())
        tot_w += n
        tot_t += ln["voiceDur"]
        res.append({"id": ln["id"], "wer": round(w, 3), "wpm": round(60 * n / max(0.1, ln["voiceDur"]), 0), "say": ln["say"], "heard": hyp})
    bad = [r for r in res if r["wer"] > 0.15]
    mean_wer = sum(r["wer"] * len(r["say"].split()) for r in res) / max(1, tot_w)
    nar = pcm(os.path.join(root, "voice", "narration.wav"))
    mos = dnsmos(nar)
    # balance: bed vs voice during speech
    bed_p = os.path.join(root, "audio", "bed.wav")
    bal = None
    if os.path.exists(bed_p):
        import soundfile as sf
        bed, bsr = sf.read(bed_p, always_2d=True)          # per-channel power (a mono downmix hides decorrelated reverb)
        vv, vsr = sf.read(os.path.join(root, "voice", "narration.wav"), always_2d=True)
        v, b = [], []
        for ln in tm["lines"]:
            v.append(vv[int(ln["voiceAt"] * vsr):int((ln["voiceAt"] + ln["voiceDur"]) * vsr)].ravel())
            b.append(bed[int(ln["voiceAt"] * bsr):int((ln["voiceAt"] + ln["voiceDur"]) * bsr)].ravel())
        bal = round(float(lufs_of(np.concatenate(v)) - lufs_of(np.concatenate(b))), 1)
    # longest silence in the final mix (50 ms RMS below -50 dBFS)
    fr = int(0.05 * SR)
    rms = np.sqrt(np.mean(mix[: len(mix) // fr * fr].reshape(-1, fr) ** 2, axis=1))
    quiet = rms < 10 ** (-50 / 20)
    run = best = 0
    for q in quiet:
        run = run + 1 if q else 0
        best = max(best, run)
    report = {"lines": len(res), "mean_wer": round(mean_wer, 3), "lines_wer_over_15pct": len(bad),
              "wpm_overall": round(60 * tot_w / max(0.1, tot_t)), "dnsmos": mos,
              "voice_minus_bed_db_during_speech": bal, "longest_silence_s": round(best * 0.05, 2),
              "worst": sorted(res, key=lambda r: -r["wer"])[:6]}
    print(json.dumps(report, indent=1))
    json.dump({"summary": report, "per_line": res}, open(os.path.join(root, "audio-eval.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
