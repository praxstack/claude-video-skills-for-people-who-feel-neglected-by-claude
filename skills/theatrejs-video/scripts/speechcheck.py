#!/usr/bin/env python3
"""speechcheck.py: listen to every voiced line and fail the ones where the voice said something else.

Nobody in the pipeline can hear, so a misread went out unnoticed: "0.5." was read "zero. five", "y > 0.5" lost its
"greater than", "1 / (1 + e −s)" became "one slash one plus e minus s". This transcribes each clip in
voice/lines/ with faster-whisper (offline, CPU) and compares it, word by word, with what the voice was asked to
say (the spoken form of `say`, spoken.py). Numbers are compared as words, so "0.5" and "zero point five" match.

A line fails when
  - a number, sign or comparison word differs (zero point five vs zero five; greater than missing), or
  - more than --max-wer of its words differ (default 0.25; whisper's own slips on single letters stay under it).
A line whose clip is right but that whisper keeps mishearing can carry "speech_ok": "<why>" in script.json; it is
listed, not failed. The voice gate reads voice/speech-check.json and needs it to cover the current clips.

Usage:
  python3 speechcheck.py --project . [--model base.en] [--max-wer 0.25] [--only id1,id2]
Writes voice/speech-check.json; exit status 1 when any line fails.
"""
import argparse
import difflib
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pydeps  # noqa: E402
from spoken import NUMBER_WORDS, spoken, words  # noqa: E402

PINS = {"faster-whisper": "faster-whisper==1.2.1", "soundfile": "soundfile==0.14.0", "numpy": "numpy>=1.24"}
REPORT = os.path.join("voice", "speech-check.json")


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def compare(expected, heard):
    """Word-level diff of two texts in comparison form. Returns (wer, number_errors, diff) where diff lists the
    differing spans as 'said X, heard Y'."""
    a, b = words(expected), words(heard)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    errs, nums, diff = 0, [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        errs += max(i2 - i1, j2 - j1)
        want, got = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        diff.append(f"said '{want}', heard '{got}'")
        if any(w in NUMBER_WORDS for w in a[i1:i2] + b[j1:j2]):
            nums.append(f"'{want}' heard as '{got}'")
    return (errs / max(1, len(a))), nums, diff


def transcribe_all(paths, model_name):
    np = pydeps.need("numpy", PINS["numpy"])
    sf = pydeps.need("soundfile", PINS["soundfile"])
    pydeps.need("faster_whisper", PINS["faster-whisper"])
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    out = {}
    for key, p in paths.items():
        x, sr = sf.read(p, dtype="float32")
        if x.ndim > 1:
            x = x.mean(axis=1)
        if sr != 16000:  # whisper wants 16 kHz; linear resampling is plenty for recognition
            n = int(round(len(x) * 16000 / sr))
            x = np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)
        segs, _ = model.transcribe(x, language="en", beam_size=5, condition_on_previous_text=False,
                                   without_timestamps=True)
        out[key] = " ".join(s.text.strip() for s in segs).strip()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--model", default="base.en", help="faster-whisper model (tiny.en, base.en, small.en ...)")
    ap.add_argument("--max-wer", type=float, default=0.25)
    ap.add_argument("--only", default="", help="comma-separated line ids (the rest keep their earlier result)")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    script = json.load(open(os.path.join(root, "script.json"), encoding="utf-8"))
    lines = [ln for ln in script.get("lines", []) if isinstance(ln, dict)]
    only = {s for s in a.only.split(",") if s}
    rpath = os.path.join(root, REPORT)
    old = {}
    if os.path.exists(rpath):
        try:
            old = {r["id"]: r for r in json.load(open(rpath, encoding="utf-8")).get("lines", [])}
        except (OSError, ValueError, KeyError, TypeError):
            old = {}
    todo, clips = {}, {}
    for ln in lines:
        p = os.path.join(root, "voice", "lines", f"{ln['id']}.wav")
        if not os.path.exists(p):
            sys.exit(f"no clip for line {ln['id']}: run voice.py first")
        clips[ln["id"]] = sha_file(p)
        prev = old.get(ln["id"])
        # a line is heard again when asked to, or when its clip or its words changed since the last check
        fresh = prev and prev.get("clip") == clips[ln["id"]] and prev.get("expected") == spoken(ln["say"])
        if (only and ln["id"] in only) or (not only and not fresh):
            todo[ln["id"]] = p
    heard = transcribe_all(todo, a.model) if todo else {}
    rows, bad = [], []
    for ln in lines:
        i = ln["id"]
        expected = spoken(ln["say"])
        if i in heard:
            wer, nums, diff = compare(expected, heard[i])
            row = {"id": i, "clip": clips[i], "expected": expected, "heard": heard[i], "wer": round(wer, 3),
                   "number_errors": nums, "diff": diff[:6], "model": a.model}
        else:
            row = dict(old[i])
        excuse = str(ln.get("speech_ok") or "").strip()
        row["ok"] = (not row["number_errors"] and row["wer"] <= a.max_wer) or bool(excuse)
        if excuse:
            row["excused"] = excuse
        rows.append(row)
        if not row["ok"]:
            bad.append(row)
        mark = "ok  " if row["ok"] and not excuse else ("ok* " if row["ok"] else "FAIL")
        print(f"{mark} {i:<14} wer {row['wer']:.2f}  {'; '.join(row['number_errors'] or row['diff'][:2])}"[:160])
    report = {"model": a.model, "max_wer": a.max_wer, "ok": not bad, "lines": rows}
    tmp = rpath + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    os.replace(tmp, rpath)
    print(f"\n{len(rows) - len(bad)}/{len(rows)} lines say what the script says; wrote {REPORT}")
    if bad:
        print("Fix each failing line's `say` (spell the number or symbol out the way it should sound), re-run "
              "voice.py, then this. Only if the clip is right and whisper mishears it, add \"speech_ok\": \"<why>\".")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
