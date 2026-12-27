#!/usr/bin/env python3
"""qa.py: check the finished video the way a picky viewer would, before anyone else sees it.

Hard checks (fail the qa gate):
  format      H.264, yuv420p, the planned resolution and frame rate, AAC audio at 48 kHz
  duration    matches the voice timing (scenes follow the voice; nothing cut off)
  loudness    integrated -16 LUFS +/- 2, true peak <= -1 dBTP (-0.5 in a project started before contract 3)
  voice-sync  every narration line is present in the final audio at its planned time (cross-correlation,
              so a missing, silent or drifting voice is caught)
  black       no stretch of pure black longer than 1 s inside the film
  flicker     no single-frame flashes (a frame that differs from both neighbours while they match each other)
  moving-text every text in the moving film (on a 4 fps grid, any length of film) meets the
              text rule unless it is moving: a text under 26 px or 4.5:1 for 0.5 s or more fails. Chapter cards, panels
              and anything between the review stills are covered; a pop, fade or fly-through shorter than that is motion.
              A film with recorded footage (window.FOOTAGE) gets footage-map.json in the project folder first
              (node capture.mjs --page source/index.html --footage-map footage-map.json): the recording's own text is
              then listed apart, and everything the film draws, notes on the footage included, is held to the rule
  captions-on-screen  every caption cue (captions.py's cues: a long caption is split into cues of up to 84
              characters) is on screen while it is due: the frame 0.15 s before the cue ends, the cue's middle and,
              in a cue over 1 s, the frame 0.5 s in are read with OCR, and at least 60% of the cue's words must be in
              each. It checks that a caption shows up, not what it says (the script gate compared `cap` with `say`,
              and the kits draw `cap`). A caption clipped to two lines, shown late, never drawn, or drawn from other
              text than the script's is caught; qa/captions-on-screen.json
              lists each cue with what was read. Japanese and Hindi captions cannot be read by the OCR model: the
              check fails until you watch every cue against the voice and waive it with what you watched, or a
              --kind captions limit for the environment (two --tried) makes it a warning
  inputs-unchanged  the final, timing.json and timeline.json end the run as they started it (a mix or re-voice
              finishing meanwhile would leave the report vouching for a file the checks never saw)
  chapter-entry  (from contract 3) when a chapter's first line starts, the frame is not empty: a blank ground
              that fills in a second later fails, under 60% of the detail to come is a warning. Chapters after the first
  chapter-card  (from contract 3) a chapter card that covers the frame is gone 0.5 s after the first word
  mix-speech  (from contract 3) every line can be understood in the final mix: the speech check of the clips, run again on
              the finished film, so an effect or music that covers a word is caught. A warning with a speech limit
Soft checks (warnings in the report):
  chapter-entry  when each chapter's first line starts, its subject is already on screen (the picture holds at
              least 60% of the detail it has a second later); otherwise the voice talks over an empty or arriving frame
  static      no shot frozen for more than 8 s (the quality bar: something should always be moving)
  length      inside the format's target length

Also writes qa/contact-sheet.png (the whole film at a glance) and qa/stills/*.jpg (one frame per chapter
plus the longest beats; QA fails if ffmpeg cannot write one). Look at them: the qa gate needs `vstate.py attest qa "<what you saw>"`.

Usage:
  python3 qa.py --project . [--video out/<slug>.mp4] [--waive flicker="frames 1203-1205 are an intended flash cut"]
  (a film the brief says has no captions: --waive captions-on-screen="<why>")
"""
import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pydeps  # noqa: E402  (pydeps.py ships next to this file)

if __name__ == "__main__":
    pydeps.ensure("numpy")  # where pip refuses (Homebrew, Debian/Ubuntu): switch to the pipeline's environment
import numpy as np  # noqa: E402


def edge_fade(start, end, duration):
    """A black stretch the film may have: a short fade in at the very start or a fade out in the last 2 s.
    A long black opening, or black from the middle to the end, is not a fade."""
    return (start <= 0.6 and end <= 1.6) or start >= duration - 2.0


def sha(path, n=16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


UNWRITTEN = {}   # file name -> why ffmpeg could not write it (the contact sheet, a still); main() fails QA on any


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    # a pass over the picture (blackdetect, freezedetect) reports only what it found: one that could not read the
    # film would find nothing and read as a pass, so it stops QA instead
    if r.returncode and "-an" in cmd and cmd[-3:] == ["-f", "null", "-"]:
        raise SystemExit(f"qa.py: ffmpeg could not run {cmd[cmd.index('-vf') + 1]} over the film (exit {r.returncode}): "
                         f"{r.stderr.strip()[-400:]}")
    if r.returncode and cmd[0] == "ffmpeg" and cmd[-1] != "-":
        err = " / ".join(x for x in r.stderr.replace(cmd[-1], os.path.basename(cmd[-1])).splitlines() if x.strip())
        UNWRITTEN[os.path.basename(cmd[-1])] = f"exit {r.returncode}: {err[-200:]}"
    return r


def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate",
                        "-of", "json", path]).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
    n, d = (v.get("r_frame_rate") or "0/1").split("/")
    return {"duration": float(j["format"]["duration"]), "vcodec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"),
            "width": v.get("width"), "height": v.get("height"), "fps": float(n) / float(d) if float(d) else 0,
            "acodec": a.get("codec_name"), "sr": int(a.get("sample_rate") or 0)}


def loudness(path):
    err = run(["ffmpeg", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    tail = err[err.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    return (float(i.group(1)) if i else None), (float(p.group(1)) if p and p.group(1) != "-inf" else None)


def audio(path, sr=16000):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"])
    return np.frombuffer(raw, dtype=np.float32)


SYNC_WIN = 2.0  # voice-sync reads a line in windows this long: a tail of 2 s or more muted is not found there


def voice_sync(final, narration, tm, sr=16000):
    """Per line: (id, lag, correlation) between the narration clip and the final mix. A line is read in windows of
    up to SYNC_WIN s from its start to its end (the last one ending on the line's end), so a line whose tail is muted or cut
    is not found there: the line reports its worst window (lowest correlation, and the lag furthest off)."""
    a, v = audio(final, sr), audio(narration, sr)

    def window(i0, i1):
        ref = v[i0:i1]
        if len(ref) < sr * 0.2 or np.abs(ref).max() < 1e-3:
            return "quiet"
        pad = int(0.5 * sr)
        j0, j1 = max(0, i0 - pad), min(len(a), i1 + pad)
        seg = a[j0:j1]
        if len(seg) < len(ref):
            return None, 0.0
        n = 1 << int(np.ceil(np.log2(len(seg) + len(ref))))
        cc = np.fft.irfft(np.fft.rfft(seg, n) * np.conj(np.fft.rfft(ref, n)), n)[: len(seg) - len(ref) + 1]
        c2 = np.cumsum(np.concatenate([[0.0], seg.astype(np.float64) ** 2]))
        e_seg = np.sqrt(np.maximum(c2[len(ref):] - c2[:-len(ref)], 0)) + 1e-9
        ncc = cc / (e_seg * (np.linalg.norm(ref) + 1e-9))
        k = int(np.argmax(ncc))
        return round((j0 + k - i0) / sr, 3), float(ncc[k])
    res = []
    for ln in tm["lines"]:
        s, d = ln["voiceAt"], ln["voiceDur"]
        starts = [s + SYNC_WIN * k for k in range(max(1, int(np.ceil(d / SYNC_WIN))))]
        if d > SYNC_WIN:
            starts[-1] = s + d - SYNC_WIN                     # the last window ends on the line's end
        got = [window(int(x * sr), int(min(x + SYNC_WIN, s + d) * sr)) for x in starts]
        # (a quiet stretch of the narration, a pause, says nothing; a line with no usable voice at all is counted
        # as not found, never skipped)
        heard = [g for g in got if g != "quiet"]
        if not heard:
            res.append((ln["id"], None, 0.0))
            continue
        if any(lag is None for lag, _ in heard):
            res.append((ln["id"], None, 0.0))
            continue
        res.append((ln["id"], max((lag for lag, _ in heard), key=abs), min(c for _, c in heard)))
    return res


def intervals(err, key):
    starts = [float(x) for x in re.findall(key + r"_start:\s*([\d.]+)", err)]
    ends = [float(x) for x in re.findall(key + r"_end:\s*([\d.]+)", err)]
    return list(zip(starts, ends + [None] * (len(starts) - len(ends))))


def frames_rgb(path, w=160, h=90):
    """Every frame, small, in colour: a one-frame flash of another hue at the same brightness is a flash too."""
    import tempfile
    log = tempfile.TemporaryFile()  # a file, not a pipe: a long error log must not stall ffmpeg while frames are read
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE, stderr=log)
    size, n = w * h * 3, 0
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            break
        n += 1
        yield np.frombuffer(b, dtype=np.uint8).astype(np.int16)
    if p.wait() or not n:  # a film ffmpeg could not read has no flashes to find; that is not a pass
        log.seek(0)
        err = log.read().decode(errors="replace")
        raise SystemExit(f"qa.py: ffmpeg could not read the film's frames for the flicker check (exit {p.returncode}, "
                         f"{n} frames): {err.strip()[-400:]}")
    log.close()


def flicker(path, fps, thr=6.0):
    hits, f0, f1, i = [], None, None, 0
    for f2 in frames_rgb(path):
        if f0 is not None:
            d01, d12, d02 = (np.abs(f1 - f0).mean(), np.abs(f2 - f1).mean(), np.abs(f2 - f0).mean())
            if d01 > thr and d12 > thr and d02 < 0.35 * min(d01, d12):
                hits.append(round((i - 1) / fps, 3))
        f0, f1, i = f1, f2, i + 1
    return hits


def edge_density(path, t, w=480):
    """Share of edge pixels in the content area (caption band and header excluded) of the frame at t."""
    cv2 = pydeps.need("cv2", "opencv-python")  # chapter-entry runs even when moving-text (which installs it) is skipped
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                          f"scale={w}:-2,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    h = len(raw) // w
    if not h:
        return None
    g = np.frombuffer(raw[: w * h], dtype=np.uint8).reshape(h, w)[int(0.12 * h): int(0.82 * h)]
    return float((cv2.Canny(g, 60, 140) > 0).mean())


def chapter_entry(video, tm):
    """(chapter, voiceAt, detail at voiceAt / detail 1 s later, detail at voiceAt) for the first line of every chapter after
    the first."""
    out, seen = [], set()
    for ln in tm["lines"]:
        if ln["chapter"] in seen:
            continue
        seen.add(ln["chapter"])
        if len(seen) == 1:
            continue
        a, b = edge_density(video, ln["voiceAt"] + 0.05), edge_density(video, ln["voiceAt"] + 1.0)
        if a is None or b is None:
            continue
        # blank at the first word and still blank a second later is the missing subject this check is for
        out.append((ln["chapter"], ln["voiceAt"], round(a / b, 2) if b else (1.0 if a else 0.0), round(a, 4)))
    return out


def peak_limit(st):
    return -1.0 if int(st.get("contract") or 0) >= 3 else -0.5


def entry_level(entries, st):
    """An empty frame as a chapter's voice starts fails a film of contract 3: under a quarter of the detail to come, and next
    to none of its own (one short title is 0.5% edge pixels, a blank paper ground 0 to 0.2%)."""
    return "fail" if int(st.get("contract") or 0) >= 3 and any(ratio < 0.25 and own < 0.003 for _, _, ratio, own in entries) else "warn"


def lingering_cards(video, tm):
    """[(chapter name, time)] for each chapter card still up 0.5 s after its first line starts. A card is the chapter's name in
    large letters (over 6% of the frame) in the middle of the frame before the voice, gone again 5 s in (or by the chapter's
    end): a corner label or a title that stays is no card."""
    import tempfile
    L = _legibility()
    L.need("rapidocr_onnxruntime", "rapidocr-onnxruntime==1.2.3")
    from rapidocr_onnxruntime import RapidOCR
    eng, out, seen = RapidOCR(), [], set()
    names = {c["n"]: str(c.get("name", "")) for c in tm.get("chapters", [])}
    flat = lambda s: re.sub(r"[\W_]+", "", str(s).lower())  # noqa: E731

    def shows(t, name, tmp):
        f = os.path.join(tmp, f"{t:.3f}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=960:-2", f], check=False)
        if not os.path.isfile(f):
            return False
        with open(f, "rb") as fh:
            h = int.from_bytes(fh.read(24)[20:24], "big")
        boxes = [(min(p[1] for p in box), max(p[1] for p in box), min(p[0] for p in box), txt) for box, txt, _ in eng(f)[0] or []]
        for y0, y1, _, _ in boxes:
            if not (y1 - y0 > 0.06 * h and 0.25 * h < (y0 + y1) / 2 < 0.75 * h):
                continue
            # the name itself, or a line of it; not other words that hold it ("Heap = 12" in a chapter called "Heap"). OCR
            # may read one row as several boxes
            row = sorted((b for b in boxes if y0 < (b[0] + b[1]) / 2 < y1), key=lambda b: b[2])
            a, b = flat("".join(r[3] for r in row)), flat(name)
            a = a.lstrip("0123456789") or a
            if a and b and (a in b and len(a) >= 0.4 * len(b) or b in a and len(b) >= 0.8 * len(a)):
                return True
        return False
    with tempfile.TemporaryDirectory(prefix="qa-cards-") as tmp:
        for ln in tm["lines"]:
            if ln["chapter"] in seen:
                continue
            seen.add(ln["chapter"])
            name, v = names.get(ln["chapter"], ""), ln["voiceAt"]
            gone = min([v + 5.0] + [x["end"] - 0.3 for x in tm["lines"] if x["chapter"] == ln["chapter"]][-1:])
            if name and shows(v + 0.5, name, tmp) and shows(v - 0.2, name, tmp) and not shows(gone, name, tmp):
                out.append((name, v))
    return out


def mix_speech(root, video, tm, st):
    """(ok, detail, level): the lines a listener cannot understand in the finished film though the clip alone was right."""
    if any(L.get("kind") == "speech" and L.get("env", True) is not False for L in st.get("limits", [])):
        return False, "not heard: no speech recognition here (limit recorded); listen to the finished film", "warn"
    import speechcheck
    try:
        rows = speechcheck.hear_film(root, video, tm)
    except (SystemExit, ImportError, OSError, RuntimeError, ValueError) as e:
        return False, (f"could not run ({str(e)[:160]}): run it where speechcheck.py runs, or record why it cannot: "
                       "vstate.py limit \"<what>\" --kind speech --tried \"...\" --tried \"...\""), "fail"
    bad = [r for r in rows if not r["ok"]]
    drop = [r for r in rows if r["ok"] and r["lost"]]
    return not bad, (f"{len(rows) - len(bad)}/{len(rows)} lines are understood in the final mix"
                     + ("; not: " + "; ".join(f"{r['id']} heard \"{r['heard'][:60]}\"" for r in bad[:4])
                        + " (lower the music or move the effect off the word: mix.py, music.py)" if bad else "")
                     + ("; listen to " + ", ".join(f"{r['id']} ({' '.join(r['lost'][:3])})" for r in drop[:4]) if drop else "")), "fail"


def _legibility():
    import importlib.util
    spec = importlib.util.spec_from_file_location("legibility", os.path.join(os.path.dirname(os.path.abspath(__file__)), "legibility.py"))
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    return L


def moving_text(video, duration, fmap=None):
    import importlib.util
    spec = importlib.util.spec_from_file_location("legibility", os.path.join(os.path.dirname(os.path.abspath(__file__)), "legibility.py"))
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    import shutil
    import tempfile
    # The rule is 0.5 s on a 4 fps grid: two failing frames in a row. Reading a frame costs about a second, so
    # read every other one (2 fps), then only the in-between frames next to a frame with a failing text. A run of
    # two frames always holds a 2 fps frame, so this finds exactly the runs a full 4 fps read would.
    fps, dwell = 4.0, 0.5
    step = 1.0 / fps
    tmp = tempfile.mkdtemp(prefix="qa-moving-")
    try:
        paths, times = L.sample(video, fps / 2, tmp)
        at_ = (lambda ts: [L.map_at(fmap, t) for t in ts]) if fmap else (lambda ts: None)
        rep = L.check(paths, 26, 4.5, footage=at_(times))
        # in-between frame k sits after 2 fps frame k (k = -1: before the first one)
        want = [k for k in range(-1, len(rep)) if (k >= 0 and rep[k]["fails"]) or (k + 1 < len(rep) and rep[k + 1]["fails"])]
        want = [k for k in want if 0 <= times[max(k, 0)] + (step if k >= 0 else -step) < duration]
        at = {k: times[max(k, 0)] + (step if k >= 0 else -step) for k in want}
        files = []
        for k in want:
            files.append(os.path.join(tmp, f"b{k + 1:05d}.png"))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at[k]:.3f}", "-i", video, "-frames:v", "1", files[-1]], check=True)
        extra = dict(zip(want, L.check(files, 26, 4.5, footage=at_([at[k] for k in want])))) if files else {}
        grid = [(at[-1], extra[-1])] if -1 in extra else []
        for k, r in enumerate(rep):
            grid += [(times[k], r), (times[k] + step, extra.get(k, {"fails": []}))]
        return fps, dwell, L.dwell([r for _, r in grid], [t for t, _ in grid], step, dwell)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


CAPTION_SHARE = 0.6   # share of a cue's words (spoken.words) that must be read on screen
CAPTION_FUZZ = 0.75   # a word OCR slipped on still counts when it reads this alike (difflib ratio; city/clty is 0.75)
# the top of the band a caption may be read in, as a share of the frame's height from the top: wide kits draw captions
# in the bottom 180 px (0.83 down; two lines from about 0.78), square ones from 0.81 and tall ones above the platform's
# bottom 430 px (from about 0.68). A box's middle is placed, so a wide or square frame's band starts at 0.75 and a
# tall one's at 0.6: a diagram's label at 0.72 of a wide frame cannot stand in for its caption
CAPTION_BAND_TOP = 0.75
CAPTION_BAND_TOP_TALL = 0.6
CAPTION_IN = 0.25     # the kits fade a caption in within 0.22 s of its voice: a mid-cue read is no sooner than this
CAPTION_SOON = 0.5    # a cue longer than CAPTION_SOON_CUE is read this long after it starts, too
CAPTION_SOON_CUE = 1.0  # (a 1.2 s cue whose caption turns up at 0.55 s was missing for half its line)
CAPTION_LEAD = 0.15   # read the frame this long before the cue ends: the whole cue is drawn and not yet fading
CAPTION_FADE = 0.5    # a caption may fade out over the end of its cue: when the first read fails, read again this early
CAPTION_AGAIN = 0.1   # OCR's text finder now and then skips a caption box that is plainly drawn (the segtree pilot's
#                       17.47 s frame): a read that misses looks once more this far away (captions_on_screen.look)


def cue_ok(share):
    """A cue is on screen when CAPTION_SHARE of its words are read there.

    This checks that each caption shows up, in time and in full, not what it says: every kit draws a cue's text from
    the line's `cap`, which the script gate has already compared with `say`. OCR misreads a drawn caption too often
    to judge its meaning (a hand-drawn 7 is read "+", "≤" is dropped), and that judging is what failed good films."""
    return share >= CAPTION_SHARE


# OCR's ニ for 二 and ー for 一; the model has no 沒 or 別, so the traditional forms are read as 没 and 别
HAN_LOOKALIKE = str.maketrans({"ニ": "二", "ー": "一", "—": "一", "ハ": "八", "○": "〇", "沒": "没", "別": "别"})


def unaccent(s):
    """`s` with the accents on Latin letters dropped (não -> nao); other scripts are left as they are."""
    import unicodedata
    s = str(s)
    if not re.search("[\u00c0-\u024f]", s):
        return s
    return unicodedata.normalize("NFC", "".join(
        c for i, c in enumerate(unicodedata.normalize("NFD", s))
        if not (unicodedata.combining(c) and i and "a" <= unicodedata.normalize("NFD", s)[i - 1].lower() <= "z")))


def caption_seen(cue, seen, lang=None):
    """(share of the cue's words found in the OCR text `seen`, the words not found). Words are compared in
    spoken.words form (numbers as words, punctuation gone) and in order, each on-screen word used once: a label
    elsewhere in the frame that shares a few words with the cue does not stand in for it. A word of 4 letters or more
    may carry an OCR slip (a ratio of CAPTION_FUZZ) or sit inside a word OCR ran together ("cheapestflights")."""
    import difflib
    from spoken import words
    if re.search("[\u3040-\u30ff\u4e00-\u9fff]", str(cue) + str(seen)):  # OCR's ニ for 二: folded alike on both sides
        cue, seen = str(cue).translate(HAN_LOOKALIKE), str(seen).translate(HAN_LOOKALIKE)
    # the OCR model has no ã, õ, ç, ñ, â, ê or ô ("não" is read "nao"): accents are dropped on both sides
    cue, seen = unaccent(cue), unaccent(seen)
    if "≠" in cue and "±" not in cue:  # OCR reads the kit's "≠" as "±" (Chromium, Patrick Hand at 28 px)
        seen = seen.replace("±", "≠")
    if "O(" in cue:  # OCR's 0 for O in "O(n log n)"
        seen = re.sub(r"(?<![\w.])0\((?=[^\W_])", "O(", seen)
    # OCR may run a caption's words together, short ones too ("Itstopswhenoneitemisleft"): a run that is exactly
    # some of the cue's words in a row is those words
    cue_ws = re.findall(r"[^\W_]+", cue.lower())

    def unglue(m):
        tok, low = m.group(), m.group().lower()
        for i in range(len(cue_ws)):
            acc, cut = "", []
            for j in range(i, len(cue_ws)):
                acc += cue_ws[j]
                cut.append(len(acc))
                if not low.startswith(acc):
                    break
                if acc == low and j > i:
                    return " ".join(tok[a:b] for a, b in zip([0] + cut[:-1], cut))
        return tok
    seen = re.sub(r"[^\W_]{4,}", unglue, seen)

    def match(w, h):
        if w == h:
            return True
        if len(w) < 4:
            return False
        return w in h or difflib.SequenceMatcher(None, w, h, autojunk=False).ratio() >= CAPTION_FUZZ

    def score(want, got):
        missing, at = [], 0
        for w in want:
            j = next((j for j in range(at, len(got)) if match(w, got[j])), None)
            if j is None:
                missing.append(w)
                continue
            # a run-together word may hold the next words too ("cheapestflights" holds cheapest and flights)
            at = j if (w != got[j] and w in got[j] and not got[j].endswith(w)) else j + 1
        return ((1.0 - len(missing) / len(want)) if want else 1.0), missing
    # an O read as 0 or an l read as 1 inside a word ("0ne", "n0de", "stab1e"), or a t read as + ("Dep+h"), is
    # tried as a second read
    seen_o = re.sub(r"(?<![\w.])0(?=[a-z]{2,}\b)|(?<=[a-z])0(?=[a-z])", "o", seen)
    seen_o = re.sub(r"(?<=[a-z])1(?=[a-z])", "l", seen_o)
    seen_o = re.sub(r"(?<=[a-z])\+(?=[a-z])", "t", seen_o)
    # and an O or l next to a digit read as 0 or 1 ("1O-2O", "5O%"; "H2O" folds alike on both sides) as a third
    fold = lambda x: re.sub(r"(?<=\d)[Oo]|[Oo](?=\d)|(?<=\d)[lI]|[lI](?=\d)",  # noqa: E731
                            lambda m: "0" if m.group() in "Oo" else "1", x)
    return max(score(words(cue), words(seen)), score(words(cue), words(seen_o)),
               score(words(fold(cue)), words(fold(seen))), key=lambda r: r[0])


def best_caption_read(cue, boxes, lang=None):
    """(share, missing, text) for the run of up to four neighbouring OCR lines, top to bottom, that reads most like
    the cue. A caption is one or two lines, which OCR may split at a highlighted word or around a small label;
    judging it against a short run keeps the scene's labels elsewhere from adding up to it."""
    return best_caption_run(cue, boxes, lang)[:3]


def best_caption_run(cue, boxes, lang=None, most=4):
    """best_caption_read's (share, missing, text), and where in `boxes` that run starts and how many lines it has; runs
    of up to `most` boxes are tried."""
    best = (0.0, words_of(cue), "", 0, 0)
    for n in range(1, max(4, most) + 1):
        for k in range(0, max(0, len(boxes) - n + 1)):
            text = " ".join(boxes[k:k + n])
            share, missing = caption_seen(cue, text, lang)
            # a run of three or four pieces counts only when it is mostly the caption (a split caption, perhaps
            # with one small label inside), not a row of labels that happen to share some words with it
            if n > 2 and (len(words_of(cue)) - len(missing)) < 0.7 * len(words_of(text)):
                continue
            if share > best[0]:
                best = (share, missing, text, k, n)
    return best


def words_of(text):
    from spoken import words
    return words(text)


def reading_order(got):
    """OCR (box, text) pairs as texts in reading order: rows top to bottom (boxes whose middles sit within half a
    line of each other share a row), left to right inside a row."""
    return [t for t, _ in placed_lines(got)]


def _placed_rows(got):
    """OCR boxes grouped into rows, top to bottom: [(y of the row's first box, [(x, text, y), ...] left to right)];
    None when a box could not be read."""
    try:
        items = sorted(((sum(p[1] for p in b) / len(b), max(p[1] for p in b) - min(p[1] for p in b),
                         min(p[0] for p in b), t) for b, t in got))
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None
    rows = []
    for yc, h, x, t in items:
        if rows and abs(yc - rows[-1][0]) < max(4.0, 0.5 * max(h, rows[-1][1])):
            rows[-1][2].append((x, t, yc))
        else:
            rows.append([yc, h, [(x, t, yc)]])
    return [(yc, sorted(row)) for yc, _, row in rows]


def placed_lines(got):
    """reading_order's texts, each with the middle height of its box on the frame ((text, y); y None when the box
    could not be read)."""
    rows = _placed_rows(got)
    if rows is None:
        return [(t, None) for _, t in got]
    return [(t, yc) for _, row in rows for _, t, yc in row]


def placed_rows(got):
    """placed_lines with each row joined into one line ((text, y of its first box)): a band cut out of a frame can
    split a title that stays put ("Binary search") into pieces that OCR read whole on the full frame, and only a
    whole line matches it as a label."""
    rows = _placed_rows(got)
    if rows is None:
        return [(t, None) for _, t in got]
    return [(" ".join(t for _, t, _ in row), row[0][2]) for _, row in rows]


def _num(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def captions_on_screen(video, tm, qa_dir=None, width=1920, duration=None, fps=30.0, lang=None):
    """One row per caption cue: {start, end, at, text, share, missing, read, ok}. A cue is read just before its end
    (again a little earlier when a fade-out hides it there), when longer than 0.6 s in its middle too, and when longer
    than CAPTION_SOON_CUE half a second after it starts: it must be on screen in each (cue_ok: shown, not what it
    says). A read that finds no caption looks once more CAPTION_AGAIN away (look). Frames wider than `width` are scaled down
    to it first (OCR at 1280 px skipped a plain caption in 6 of 50 frames of a 1080p film; at 1920 in none). A cue is
    read no later than the film's last frame (a film may end a little before its timing does)."""
    import shutil
    import tempfile
    import captions
    legibility = os.path.join(os.path.dirname(os.path.abspath(__file__)), "legibility.py")
    import importlib.util
    spec = importlib.util.spec_from_file_location("legibility", legibility)
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    L.need("rapidocr_onnxruntime", "rapidocr-onnxruntime==1.2.3")
    from rapidocr_onnxruntime import RapidOCR
    eng = RapidOCR()
    tmp = tempfile.mkdtemp(prefix="qa-captions-")
    last = (duration - 1.0 / max(1.0, fps)) if duration else None

    seen_frames, size = {}, [0, 0]   # the frame's height and width

    def read(t, k):
        """The OCR lines of the frame at t, top to bottom, with their heights ([] when no frame could be read)."""
        if k in seen_frames:
            return seen_frames[k]
        f = os.path.join(tmp, f"c{k}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", video, "-frames:v", "1",
                        "-vf", f"scale='min({width},iw)':-2", f], check=False)
        if not os.path.isfile(f):
            seen_frames[k] = []
            return []
        with open(f, "rb") as fh:                                         # a PNG's height sits in its header
            head = fh.read(24)
        if not size[0] and head[12:16] == b"IHDR":
            size[0], size[1] = int.from_bytes(head[20:24], "big"), int.from_bytes(head[16:20], "big")
        res, _ = eng(f)
        got = [(box, str(txt)) for box, txt, conf in (res or []) if float(conf) >= 0.5]
        seen_frames[k] = placed_lines(got)
        return seen_frames[k]

    def read_band(t, k, top):
        """read()'s lines for the caption band alone (the frame below `top` of its height, cut out before OCR), at the
        frame's own heights. OCR's text finder now and then finds no text at all in the band of the whole frame yet
        reads the caption on the band: dl-01's last-but-one caption at 107.5 s and 109.9 s, both frames checked by eye.
        The same frame, so a caption that is not drawn cannot pass this way."""
        key = f"{k}b"
        if key in seen_frames:
            return seen_frames[key]
        f = os.path.join(tmp, f"c{key}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", video, "-frames:v", "1", "-vf",
                        f"scale='min({width},iw)':-2,crop=iw:ih-{int(size[0] * top)}:0:{int(size[0] * top)}", f], check=False)
        if not os.path.isfile(f):
            seen_frames[key] = []
            return []
        y0 = int(size[0] * top)
        res, _ = eng(f)
        got = [([[p[0], p[1] + y0] for p in box], str(txt)) for box, txt, conf in (res or []) if float(conf) >= 0.5]
        seen_frames[key] = placed_rows(got)
        return seen_frames[key]

    cued = list(captions.cues(tm, with_line=True))
    cues = [c[:3] for c in cued]
    # a question line's caption may be on its question card instead (the GSAP kit's K.question hides the bottom
    # caption and shows the line's text on a card mid-frame): there it is read anywhere in the frame
    asks = {k for k, c in enumerate(cued) if _num(c[3].get("think")) > 0}

    def needed(j, i, key=None):
        """Whether line i of cue j's frame (its whole-frame read, or the read cached under `key`: its band read) is part
        of cue j's own caption there: a line the other cue says too ("onto the stack" split off "Push 5 onto the stack"
        at a highlighted word) is; a title that stays put while the cue has its own caption line ("Binary search" above
        "Binary search halves the range") is not."""
        boxes = [x2 for x2, _ in seen_frames[j if key is None else key]]
        # (a caption OCR broke into more than four pieces is still the cue's own: every length is tried here)
        _, _, _, at, n = best_caption_run(cues[j][2], boxes, lang, len(boxes))
        return at <= i < at + n

    def label(t, k, x, y):
        """Whether the OCR line x at height y is also on screen, in the same place, at the next or the last cue: a
        caption changes with its cue, a scene's title or label stays ("Binary search" across three cues). A line
        the other cue reads as part of its own caption ("onto the stack" in "Push 3 onto the stack" and "Push 5 onto the
        stack", split off at a highlighted word) is not taken for a label. A cue split from the same line is not
        compared: kits that draw the line's whole caption for the whole line show the same text at both its cues."""
        # (one word counts too when it is a word, not a lone number or letter: a "Done" tag that stays put)
        ws = words_of(x)
        if y is None or not ws or (len(ws) == 1 and not re.fullmatch(r"[^\W\d_]{3,}", ws[0])):
            return False
        tol = 0.03 * (size[0] or 720)
        key = re.sub(r"\W+", " ", x).strip().lower()
        for j in (k - 1, k + 1):
            if not (0 <= j < len(cues) and cues[j][2] != cues[k][2] and cued[j][3] is not cued[k][3]):
                continue
            # every read of the other cue's end frames: whole-frame and band, first look and second (a title OCR
            # found only on one of them is still a label). Not its mid or soon reads: those can fall while this
            # cue's own caption is still fading out there
            for fk in [fk for fk in list(seen_frames) if fk == j or re.fullmatch(rf"{j}e?\+?b?", str(fk))]:
                lines = seen_frames[fk]
                # a title on the caption's own row is read as one line with it: what is left of that row without the other
                # cue's words is the title
                if str(fk).endswith("b"):
                    own = words_of(cues[j][2])
                    for x2, y2 in lines:
                        rest = [w for w in words_of(x2) if w not in own]
                        if y2 is not None and abs(y2 - y) <= tol and len(rest) < len(words_of(x2)) and rest and rest == [w for w in ws if w not in own] \
                                and " ".join(ws) in " ".join(words_of(x2)):
                            return True
                if any(re.sub(r"\W+", " ", x2).strip().lower() == key and y2 is not None and abs(y2 - y) <= tol
                       and not needed(j, i, fk) for i, (x2, y2) in enumerate(lines)):
                    return True
                # and each of its rows joined into one line: OCR may split a title into pieces on one read
                # ("Binary" | "search") and read it whole, or joined by a band read, on another
                row = []
                for i, (x2, y2) in enumerate(lines + [(None, None)]):
                    if row and (y2 is None or abs(y2 - row[0][2]) > tol):
                        if len(row) > 1 and abs(row[0][2] - y) <= tol and not any(needed(j, i2, fk) for i2, _, _ in row) \
                                and re.sub(r"\W+", " ", " ".join(x3 for _, x3, _ in row)).strip().lower() == key:
                            return True
                        row = []
                    if y2 is not None:
                        row.append((i, x2, y2))
        return False

    def judge(drop):
        """The rows; with drop, a scene's own labels (lines that stay put from cue to cue) are left out of each read."""
        def best(text, t, k, n0):
            got = read(t, k)
            # only the caption band: every kit draws captions in the frame's lower part (the bottom 180 px wide, above
            # the platform's buttons tall), so a diagram's own words higher up ("Binary search" shown for this cue
            # only) cannot stand in for a caption that is not there
            band = bool(size[0]) and n0 not in asks
            if band:
                top = CAPTION_BAND_TOP_TALL if size[0] > 1.2 * size[1] else CAPTION_BAND_TOP
                got = [(x, y) for x, y in got if y is None or y >= top * size[0]]

            def run_of(got):
                if drop:
                    got = [(x, y) for x, y in got if not label(t, n0, x, y)]
                boxes = [x for x, _ in got]
                share, missing, seen, j, n = best_caption_run(text, boxes, lang)
                return boxes, share, missing, seen, got[j:j + n]
            r = run_of(got)
            # no caption in the band of the whole frame (no text at all, or only a title): read the band cut out of the
            # same frame. label() knows a title from its own band reads, so one that stays put cannot pass this way
            if band and not cue_ok(r[1]):
                r2 = run_of(read_band(t, k, top))
                r = r2 if r2[1] > r[1] else r
            return r
        rows, runs = [], []
        for k, (a, b, text) in enumerate(cues):
            def look(t, tag):
                """(at, boxes, share, missing, seen, run) read at t, no later than the film's last frame; when OCR
                finds no caption there, read once more CAPTION_AGAIN away and keep the better: later for the end reads
                (still inside the cue), earlier for the mid and soon reads (no sooner than CAPTION_IN after the cue
                starts), so a second look never lets a caption that turns up late pass."""
                t = t if last is None else max(0.0, min(t, last))
                r = (t, *best(text, t, f"{k}{tag}" if tag else k, k))   # (label() looks up the end read by k)
                if not cue_ok(r[2]):
                    t2 = min(t + CAPTION_AGAIN, b) if tag in ("", "e") else max(a + CAPTION_IN, t - CAPTION_AGAIN)
                    t2 = t2 if last is None else max(0.0, min(t2, last))
                    r2 = (t2, *best(text, t2, f"{k}{tag}+", k))
                    r = r2 if r2[2] > r[2] else r
                return r
            got = look(max(a, b - CAPTION_LEAD), "")
            if not cue_ok(got[2]) and b - a > 0.6:  # a fade at the end: look again before it starts
                early = look(max(a, b - CAPTION_FADE), "e")
                got = early if early[2] > got[2] else got
            # and mid-cue, and soon after a long cue starts: a caption that turns up only near its end, or seconds
            # into a long line, was not there while the voice said it (the kits fade one in within 0.22 s of the
            # voice, and manim's chapter card holds the first line's back about 0.2 s: CAPTION_SOON allows both)
            # (a short cue, 0.4 to 0.6 s, is read mid-cue too, but no sooner than CAPTION_IN after it starts: a
            # caption there only for its last read was missing for most of its line)
            for when, tag, longer in ((max((a + b) / 2, a + CAPTION_IN), "m", CAPTION_IN + CAPTION_LEAD),
                                      (a + CAPTION_SOON, "s", CAPTION_SOON_CUE)):
                if cue_ok(got[2]) and b - a > longer:
                    other = look(when, tag)
                    if not cue_ok(other[2]):
                        got = other
            at, boxes, share, missing, seen, run = got
            runs.append(run)
            rows.append({"start": round(a, 3), "end": round(b, 3), "at": round(at, 3), "text": text,
                         "share": round(share, 2), "missing": missing,
                         "read": (" | ".join(boxes) if boxes else "(no frame could be read here)")[:400],
                         "ok": cue_ok(share)})
        return rows, runs
    try:
        rows, runs = judge(False)
        # a cue read off a scene's own label is read again without the labels: a title that stays on screen cannot
        # stand in for a short cue that says the same words while no caption is drawn
        if any(r["ok"] and any(label(None, k, x, y) for x, y in run) for k, (r, run) in enumerate(zip(rows, runs))):
            again = judge(True)[0]
            rows = [r2 if r["ok"] and any(label(None, k, x, y) for x, y in run) else r
                    for k, (r, r2, run) in enumerate(zip(rows, again, runs))]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if qa_dir:
        json.dump(rows, open(os.path.join(qa_dir, "captions-on-screen.json"), "w"), indent=1, ensure_ascii=False)
    return rows


def captions_off(root, source="source"):
    """Why this film draws no captions, when it says so itself (motion-video's style.captions: false in the
    project's source folder, `source` by default or as `vstate.py set source=..` names it), else None."""
    try:
        film = json.load(open(os.path.join(root, source or "source", "film.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    style = film.get("style") if isinstance(film, dict) else None
    return f"{source or 'source'}/film.json sets style.captions to false" if isinstance(style, dict) and style.get("captions") is False else None


# Kokoro languages whose letters RapidOCR's default model (Chinese and Latin letters) cannot read
OCR_UNREAD = {"ja": "Japanese", "hi": "Hindi"}


def film_lang(root):
    """The language the film was voiced in (speechcheck.film_lang), None for English or when it cannot be read."""
    try:
        import speechcheck
        return speechcheck.film_lang(root, json.load(open(os.path.join(root, "script.json"), encoding="utf-8")))
    except (OSError, ValueError, AttributeError, ImportError):
        return None


def ocr_unread(root):
    """The film language's name when its captions are in letters the OCR model cannot read, else None."""
    return OCR_UNREAD.get(str(film_lang(root) or "").lower().split("-")[0])


def unread_captions(st, unread):
    """(ok, detail, level) for captions-on-screen when the OCR model cannot read the film's script (`unread`, e.g.
    "Japanese"). The check is still owed: a film whose captions are all missing must not pass QA because OCR cannot
    read them. It is a hard fail, to be waived with what was watched (--waive captions-on-screen="..."), unless a
    limit of the environment (--kind captions, not --not-env, two tries) is recorded: then it is a warning."""
    lim = [L for L in st.get("limits", []) if L.get("kind") == "captions" and L.get("env", True) is not False
           and len(L.get("tried") or []) >= 2]
    if lim:
        return False, (f"not read: the OCR model reads Chinese and Latin letters, not {unread} (limit recorded: "
                       f"{lim[-1].get('what')}); watch the captions against the voice yourself"), "warn"
    return False, (f"not read: the OCR model reads Chinese and Latin letters, not {unread}. Watch every caption cue "
                   "against the voice, then --waive captions-on-screen=\"<what you watched>\", or record why no OCR "
                   "for this script can run here: vstate.py limit \"<what>\" --kind captions --tried \"...\" "
                   "--tried \"...\""), "fail"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--video", default=None)
    ap.add_argument("--waive", action="append", default=[], help='name="reason" (recorded in the report)')
    ap.add_argument("--skip-flicker", action="store_true", help="only for quick re-checks; the gate still wants a full run")
    ap.add_argument("--skip-moving-text", action="store_true", help="only for quick re-checks; the gate still wants a full run")
    ap.add_argument("--skip-captions", action="store_true", help="only for quick re-checks; the gate still wants a full run")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    st = json.load(open(os.path.join(root, ".video-state.json")))
    cfg, slug = st["config"], st["slug"]
    video = a.video or os.path.join(root, cfg.get("final", f"out/{slug}.mp4"))
    # what this run checks, hashed before it starts: the report is tied to these, so a final or a timing replaced
    # while QA runs (a mix finishing, a re-voice) fails the run instead of being recorded as the one that was checked
    with open(os.path.join(root, "timing.json"), "rb") as f:
        raw = f.read()
    tm = json.loads(raw)
    inputs = {"video": video, "timing": os.path.join(root, "timing.json"), "timeline": os.path.join(root, "timeline.json")}
    checked = {"video": sha(video), "timing": hashlib.sha256(raw).hexdigest()[:16]}
    if os.path.isfile(inputs["timeline"]):
        checked["timeline"] = sha(inputs["timeline"])
    qa = os.path.join(root, "qa")
    os.makedirs(os.path.join(qa, "stills"), exist_ok=True)
    checks = []

    def check(name, ok, detail, level="fail"):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "level": level})
        print(f"  {'ok' if ok else ('XX' if level == 'fail' else '!!')}  {name}: {detail}", flush=True)

    print(f"QA {video}")
    p = probe(video)
    fmt_ok = (p["vcodec"] == "h264" and p["pix_fmt"] == "yuv420p" and (p["width"], p["height"]) == (cfg["width"], cfg["height"])
              and abs(p["fps"] - float(cfg["fps"])) < 0.01 and p["acodec"] == "aac" and p["sr"] == 48000)
    check("format", fmt_ok, f"{p['vcodec']}/{p['pix_fmt']} {p['width']}x{p['height']}@{p['fps']:.2f} audio {p['acodec']} {p['sr']} Hz")
    tol = max(1.0, 0.01 * tm["total"])
    check("duration", abs(p["duration"] - tm["total"]) <= tol, f"{p['duration']:.2f}s vs timing {tm['total']:.2f}s")
    I, peak = loudness(video)
    new = int(st.get("contract") or 0) >= 3   # a check added in contract 3 holds the films started under it
    top = peak_limit(st)
    check("loudness", I is not None and -18 <= I <= -14 and (peak is None or peak <= top),
          f"integrated {I} LUFS, true peak {peak} dBTP (target -16 LUFS; peak must be <= {top:g}, mix aims for -1.5)")
    sync = voice_sync(video, os.path.join(root, "voice", "narration.wav"), tm)
    bad = [(i, lag, round(c, 2)) for i, lag, c in sync if lag is None or abs(lag) > 0.12 or c < 0.35]
    check("voice-sync", len(sync) == len(tm["lines"]) and not bad, f"{len(sync) - len(bad)}/{len(tm['lines'])} lines found at their time"
          + (f"; off: {bad[:6]}" if bad else ""))
    err = run(["ffmpeg", "-nostats", "-i", video, "-vf", "blackdetect=d=1.0:pix_th=0.03:pic_th=0.995", "-an", "-f", "null", "-"]).stderr
    blacks = [(s, e) for s, e in intervals(err, "black") if not edge_fade(s, e or p["duration"], p["duration"])]
    check("black", not blacks, f"{len(blacks)} black stretches > 1 s" + (f" at {blacks[:5]}" if blacks else ""))
    err = run(["ffmpeg", "-nostats", "-i", video, "-vf", "scale=320:-1,freezedetect=n=0.0015:d=8", "-an", "-f", "null", "-"]).stderr
    frozen = [(round(s, 1), round(e, 1) if e else None) for s, e in intervals(err, "lavfi.freezedetect.freeze")]
    check("static", not frozen, f"{len(frozen)} shots frozen > 8 s" + (f" at {frozen[:6]}" if frozen else "")
          + " (keep something moving: a drift, a highlight, a pulse)", level="warn")
    if not a.skip_flicker:
        fl = flicker(video, p["fps"])
        check("flicker", not fl, f"{len(fl)} single-frame flashes" + (f" at {fl[:10]} s" if fl else ""))
    else:
        check("flicker", False, "skipped (--skip-flicker): run the full check before the qa gate")
        checks[-1]["skipped"] = True  # a check that never ran cannot be waived
    if not a.skip_moving_text:
        print("  .. moving-text: reading the film's text a few times a second (a few minutes)", flush=True)
        mp = os.path.join(root, "footage-map.json")
        fmap = json.load(open(mp)) if os.path.isfile(mp) else None
        if fmap and abs(fmap.get("total", 0) - p["duration"]) > max(1.0, 0.01 * p["duration"]):
            check("footage-map", False, f"footage-map.json covers {fmap.get('total', 0):.1f} s but the film is {p['duration']:.1f} s: "
                  "make it again from the current page (capture.mjs --footage-map footage-map.json)")
            fmap = None
        fps, dw, runs = moving_text(video, p["duration"], fmap)
        long_ = [r for r in runs if r["long"]]
        json.dump(runs, open(os.path.join(qa, "moving-text.json"), "w"), indent=1)
        check("moving-text", not long_, f"{len(long_)} texts under 26 px / 4.5:1 for {dw:g} s or longer (sampled at {fps:g} fps; "
              f"{len(runs) - len(long_)} shorter dips are motion"
              + ("; the recording's own interface text is listed apart, per footage-map.json" if fmap else "") + ")"
              + ("; " + "; ".join(f"\"{r['text'][:30]}\" {r['start']:.1f}-{r['end']:.1f}s {r['worst_px']:.0f}px {r['worst_contrast']}:1"
                                  for r in long_[:5]) if long_ else ""))
    else:
        check("moving-text", False, "skipped (--skip-moving-text): run the full check before the qa gate")
        checks[-1]["skipped"] = True  # a check that never ran cannot be waived
    off = captions_off(root, cfg.get("source", "source"))
    unread = None if off else ocr_unread(root)
    if off:
        check("captions-on-screen", True, f"not applicable: {off} (no captions are drawn)")
    elif unread:
        ok, detail, level = unread_captions(st, unread)
        check("captions-on-screen", ok, detail, level=level)
    elif not a.skip_captions:
        print("  .. captions-on-screen: reading each caption cue off the film", flush=True)
        rows = captions_on_screen(video, tm, qa, duration=p["duration"], fps=p["fps"] or 30.0, lang=film_lang(root))
        gone = [r for r in rows if not r["ok"]]
        check("captions-on-screen", rows and not gone,
              (f"{len(rows) - len(gone)}/{len(rows)} caption cues are on screen while they are due"
               f" (>= {CAPTION_SHARE:.0%} of their words read in order; qa/captions-on-screen.json)" if rows else
               "timing.json has no captions to show")
              + ("; missing: " + "; ".join(f"{r['at']:.1f}s \"{r['text'][:40]}\" ({r['share']:.0%})" for r in gone[:6])
                 + ". A film that rightly shows no captions: --waive captions-on-screen=\"<why>\""
                 if gone else ""))
    else:
        check("captions-on-screen", False, "skipped (--skip-captions): run the full check before the qa gate")
        checks[-1]["skipped"] = True  # a check that never ran cannot be waived
    ce = chapter_entry(video, tm)
    late = [c for c in ce if c[2] < 0.6]
    check("chapter-entry", not late, f"{len(ce) - len(late)}/{len(ce)} chapters have their subject on screen as the voice starts"
          + (f"; arriving late (chapter, voice at, detail ratio): {late}" if late else ""),
          level=entry_level(ce, st))
    if new and not a.skip_captions:
        held = lingering_cards(video, tm)
        check("chapter-card", not held, "every chapter card is gone when its first line is under way" if not held else
              "a chapter card still covers the picture 0.5 s into the voice: " + ", ".join(f"\"{n}\" at {t:.1f} s" for n, t in held))
    if new and not a.skip_captions:
        ok, detail, level = mix_speech(root, video, tm, st)
        check("mix-speech", ok, detail, level=level)
    lo, hi = float(cfg.get("min_minutes", 0)), float(cfg.get("max_minutes", 99))
    check("length", lo * 60 <= p["duration"] <= hi * 60, f"{p['duration'] / 60:.2f} min (target {lo}-{hi})", level="warn")

    for w in a.waive:
        name, _, reason = w.partition("=")
        reason = reason.strip().strip('"').strip()
        if not reason:
            sys.exit(f'--waive {name} needs a reason: --waive {name}="why this is intended"')
        for c in checks:
            if c["name"] == name and not c["ok"] and not c.get("skipped"):
                c["waived"] = reason

    # contact sheet and stills
    tiles = 36
    step = max(1.0, p["duration"] / tiles)
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps=1/{step:.3f},scale=480:-1,tile=6x6:padding=4:color=0x111111",
         "-frames:v", "1", os.path.join(qa, "contact-sheet.png")])
    for f in os.listdir(os.path.join(qa, "stills")):
        os.remove(os.path.join(qa, "stills", f))
    # 45% into the chapter, moved off a caption swap (both captions faint for ~0.35 s): to just before it, where the
    # previous line rests, or, at the chapter's first line (before it is the chapter card), just after it
    off_swap = lambda t: next(((ln["voiceAt"] + 0.4 if next(x for x in tm["lines"] if x["chapter"] == ln["chapter"]) is ln
                                else ln["voiceAt"] - 0.35) for ln in tm["lines"] if abs(t - ln["voiceAt"]) < 0.3), t)  # noqa: E731
    shots = [(f"ch{c['n']}-{re.sub(r'[^a-z0-9]+', '-', c['name'].lower()).strip('-')}", off_swap(c["start"] + 0.45 * (c["end"] - c["start"])))
             for c in tm["chapters"]]
    seen = {}  # a chapter that came back (0, 1, 0 in an older timing.json) gets its own still, not the earlier one's
    for k, (name, t) in enumerate(shots):
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            shots[k] = (f"{name}-{seen[name]}", t)
    longest = sorted(tm["lines"], key=lambda ln: -ln["dur"])[:4]
    shots += [(f"line-{ln['id']}", ln["voiceAt"] + 0.7 * ln["voiceDur"]) for ln in longest]
    for name, t in shots:
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-q:v", "3",
             os.path.join(qa, "stills", f"{name}.jpg")])
    # these are the pictures the qa gate has you look at: one ffmpeg could not write (no tile filter, a frame it could
    # not decode, a full disk) fails QA instead of passing with nothing, or an older picture, to look at
    made = [os.path.join(qa, "contact-sheet.png")] + [os.path.join(qa, "stills", f"{name}.jpg") for name, _ in shots]
    absent = [os.path.relpath(f, qa) for f in made if not os.path.isfile(f) or not os.path.getsize(f)]
    trouble = ([f"ffmpeg could not write {n} ({why})" for n, why in UNWRITTEN.items()]
               + [f"{f} is missing or empty" for f in absent if os.path.basename(f) not in UNWRITTEN])
    check("review-images", not trouble, "; ".join(trouble) if trouble else "the contact sheet and every still were written")

    def now(k):
        try:
            return sha(inputs[k]) if os.path.isfile(inputs[k]) else None
        except OSError:
            return None
    moved = [os.path.basename(inputs[k]) for k in checked if now(k) != checked[k]]
    check("inputs-unchanged", not moved, (f"{', '.join(moved)} changed while QA ran; run qa.py again" if moved
                                         else "the final, timing.json and timeline.json are the ones checked"))
    hard_ok = all(c["ok"] or c.get("waived") for c in checks if c["level"] == "fail")
    try:
        vname = os.path.relpath(video, root)
    except ValueError:  # on Windows, a --video on another drive than the project has no relative path
        vname = os.path.abspath(video)
    report = {"video": vname, "video_sha": checked["video"], "at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
              "probe": p, "checks": checks, "pass": hard_ok, "voice_sync": sync}
    # the timing this film was checked against: package.py makes the captions from it and ships the timeline
    for k in ("timing", "timeline"):
        if k in checked:
            report[k + "_sha"] = checked[k]
    json.dump(report, open(os.path.join(qa, "report.json"), "w"), indent=1)
    with open(os.path.join(qa, "report.md"), "w") as f:
        f.write(f"# QA: {slug}\n\n")
        for c in checks:
            f.write(f"- {'PASS' if c['ok'] else ('WAIVED' if c.get('waived') else c['level'].upper())} **{c['name']}**: {c['detail']}\n")
    print(f"\n{'PASS' if hard_ok else 'FAIL'}: report in qa/report.md; now LOOK at qa/contact-sheet.png and qa/stills/")
    raise SystemExit(0 if hard_ok else 1)


if __name__ == "__main__":
    main()
