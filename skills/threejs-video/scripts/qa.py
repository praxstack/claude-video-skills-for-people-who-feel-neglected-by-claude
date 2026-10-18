#!/usr/bin/env python3
"""qa.py: check the finished video the way a picky viewer would, before anyone else sees it.

Hard checks (fail the qa gate):
  format      H.264, yuv420p, the planned resolution and frame rate, AAC audio at 48 kHz
  duration    matches the voice timing (scenes follow the voice; nothing cut off)
  loudness    integrated -16 LUFS +/- 2, true peak <= -0.5 dBTP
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
              characters) is on screen while it is due: the frame 0.15 s before the cue ends (and, if it is not there,
              the cue's middle) is read with OCR, and at least 60% of the cue's words must be in it. A caption clipped to
              two lines, never drawn, or drawn from other text than the script's is caught; qa/captions-on-screen.json
              lists each cue with what was read. Japanese and Hindi captions cannot be read by the OCR model: the
              check fails until you watch every cue against the voice and waive it with what you watched, or a
              --kind captions limit for the environment (two --tried) makes it a warning
  inputs-unchanged  the final, timing.json and timeline.json end the run as they started it (a mix or re-voice
              finishing meanwhile would leave the report vouching for a file the checks never saw)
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
    """(chapter, voiceAt, detail at voiceAt / detail 1 s later) for the first line of every chapter after the first."""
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
        out.append((ln["chapter"], ln["voiceAt"], round(a / b, 2) if b else (1.0 if a else 0.0)))
    return out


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
# words that change a number by their own: a caption must keep each one (qa.caption_seen)
SCALE_SPELT = {"half", "halves", "halved", "quarter", "quarters", "squared", "cubed", "twice", "double", "doubles", "doubled",
               "triple", "triples", "tripled", "thrice"}
# words that carry a count: "Check pointers" for the cue's "Check both pointers" has lost the two
COUNT_SPELT = {"both", "single", "pair", "pairs", "couple", "dozen", "dozens", "once", "dual", "twin", "twins", "trio"}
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


LOOK_ALIKE = str.maketrans("lI|Oo", "11100")  # what OCR reads for 1 and 0 next to digits


def fold_digits(text, ocr=False):
    """`text` with OCR's slips for 1 and 0 next to a digit read back ("1O" -> 10, "70O" -> 700, "l2" -> 12; "GPT-4o"
    and "H2O" fold alike in the cue and on screen); on screen (ocr) a lone l or | is also 1 ("Step l")."""
    if ocr:
        text = re.sub(r"(?<![^\W\d_])[l|](?![^\W\d_])", "1", text)
        text = re.sub(r"(?<![^\W\d_])[lI|](?=st\b)", "1", text)  # "lst" or "Ist" is 1st
    text = re.sub(r"(?<=\d):\s+(?=\d\d\b)", ":", text)  # "9: 41" is 9:41, on both sides alike
    return re.sub(r"[\dlI|Oo.,:]+", lambda m: m.group().translate(LOOK_ALIKE) if re.search(r"\d", m.group())
                  else m.group(), text)


def caption_numbers(text, ocr=False):
    """The numbers a caption shows, as digit strings ("700", "0.5", "9:41"). OCR's slips for 1 and 0 next to a
    digit are read back the same way on both sides ("1O" is 10, "70O" 700, "l2" 12, "5O%" 50, and "GPT-4o" or
    "H2O" fold alike in the cue and on screen); on screen a lone l or | is 1 ("Step l")."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", fold_digits(text, ocr).replace("−", "-").replace("–", "-"))  # 1,000
    # a sign is part of the number ("-5" is not 5); a hyphen after a word or number is not ("GPT-4", "10-20"). On
    # screen OCR runs words together ("to-10", "is-5"), so a minus stuck to a letter or comma there may be either:
    # "~5" stands for 5 or -5
    out = []
    # 0xff is one number, not 0 (on screen OCR may read its 0 as O)
    text = re.sub(r"(?<![\w.])[0Oo][xX]([0-9a-fA-F]+)\b", lambda m: f"0x{m.group(1).lower()}", text)
    for m in re.finditer(r"(-?)(0x[0-9a-f]+\b|(?:(?<![\d.])\.\d+|\d+(?:[.:]\d+)*)(?:[eE][-+]?\d+(?!\.\d))?)", text):  # .5 is not 5; 1e-3 is not 1e3
        before = text[:m.start()][-1:]
        # 5M is not 5B; on screen OCR may run the letter into the next word ("5Mafter"). Apart from the number only a
        # capital is a scale ("5 M"): "300 m tall" is metres, "Option 3 b" a label
        scale = re.match(r"(bn|[kmb])\b", text[m.end():], re.I) or re.match(r"\s(bn|[KMB])\b", text[m.end():]) \
            or (ocr and re.match(r"(bn|[KMB])(?=[a-z])", text[m.end():]))
        n = m.group(2).lower() + (scale.group(1).lower()[:1] if scale else "")
        if not m.group(1) or re.match(r"[\d.:)\]]", before):
            out.append(n)                                   # no sign, or a hyphen after a number ("10-20")
        elif re.match(r"[^\W\d_]", before) or (ocr and before == ","):
            out.append("~" + n)                             # either sign: "GPT-4", or on screen "to-10" for "to -10"
        else:
            out.append("-" + n)
    return out


def same_number(cue_n, seen_n):
    """Whether the number on screen is the cue's: "~N" (a minus stuck to a word, either sign) on screen is the cue's
    -N or ~N, never its plain N ("is-5" is not "is 5"); the cue's ~N ("GPT-4") takes any sign on screen. 5M is
    not 5B, and the cue's 5M is not a 5 on screen: its scale is lost (a thousand-fold change). A suffix on screen the
    cue lacks may be a unit run in ("5mins")."""
    if cue_n == seen_n:
        return True
    (cue_n, cs), (seen_n, ss) = [(n.rstrip("kmb"), n[len(n.rstrip("kmb")):]) for n in (cue_n, seen_n)]
    if cs and cs != ss:
        return False                                        # 5M on screen as 5B, or as 5
    if cue_n == seen_n:
        return True
    if cue_n.lstrip("-~") != seen_n.lstrip("-~"):
        return False
    return cue_n.startswith("~") or (cue_n.startswith("-") and seen_n.startswith("~"))


# words a caption cannot lose without saying something else: scope, and order, place or direction
SCOPE_WORDS = {"all", "every", "each", "some", "only", "before", "after", "inside", "outside", "above", "below", "under",
               "ascending", "descending", "increasing", "decreasing", "left", "right", "first", "last", "except",
               "without", "until"}


def cue_ok(share, missing, cue=None):
    """A cue is on screen when CAPTION_SHARE of its words are read and every number it shows is read exactly
    (caption_seen lists a number not read as "#700")."""
    return share >= CAPTION_SHARE and not any(str(w).startswith("#") for w in missing)


SCI = r"\d+(?:\.\d+)?[eE][-+]?\d+"  # 1e-3, 2.5E+6: numbers


def _plain_word(t):
    """One on-screen word as extra_numbers counts it: a word with letters glued to its digits, decimals and all
    ("H2O", "0nly", "3.5mm", "5.5GB", "1.5x", "v3.12", "Qwen2.5", "0xff"), is a name, not a number; a number with
    its k, M or B ("900k", "2.5M") and 1e-3 stay numbers."""
    lead, core, tail = re.fullmatch(r"([(\[\"'$£€¥~+-]*)(.*?)([)\]\"'.,;:!?%]*)", t).groups()
    if not core or re.fullmatch(SCI, core) or re.fullmatch(r"[\d.,]*\d[kKmMbB]n?", core):
        return t
    if re.search(r"\d", core) and re.search(r"[^\W\d_]", core):
        return " "
    return t


def extra_numbers(cue, seen):
    """The whole numbers on screen (`seen`) that the cue does not show. Only a number standing as its own word
    counts: OCR's 0 for O inside a word ("0nly", "D0S") and a lone l read as 1 ("Length l") are letters here."""
    plain = " ".join(_plain_word(t) for t in str(seen).split())
    plain = re.sub(r"(?<=\d)\s?[kKmMbB]n?\b", "", plain)
    left = [n.lstrip("~") for n in caption_numbers(cue)]
    out = []
    for n in caption_numbers(plain):
        k = next((i for i, c in enumerate(left) if same_number(c, n) or c.rstrip("kmb") == n.lstrip("-~")), None)
        if k is None:
            out.append(n.lstrip("~"))
        else:
            left.pop(k)
    return out


def cue_span(cue, seen):
    """The part of the OCR text `seen` that reads as the cue: from the first to the last on-screen word that matches
    one of the cue's words in order, widened over numbers right next to it ("is 500 900") but not past a sentence's
    end. A kit that wraps a long caption whole puts the next cue's words in the same box ("...is not sorted yet, so
    we sort it next"): its 'not' and its numbers are not this cue's."""
    import difflib
    from spoken import words
    raw = str(seen).split()
    if not raw:
        return str(seen)
    flat, owner = [], []
    for i, t in enumerate(raw):
        for w in words(t):
            flat.append(w)
            owner.append(i)
    blocks = [b for b in difflib.SequenceMatcher(a=words(cue), b=flat, autojunk=False).get_matching_blocks() if b.size]
    if not blocks:
        return str(seen)
    lo, hi = owner[blocks[0].b], owner[blocks[-1].b + blocks[-1].size - 1]
    # a 'not' just before the match is this cue's, to start a sentence or not: "Not sorted", "Don't use a hash map"
    negs = NEGATION | {"don't", "doesn't", "isn't", "aren't", "can't", "won't", "dont", "doesnt", "isnt", "arent"}
    # (not one that ends a sentence before it: "Why not? Use a hash map")
    while lo > 0 and re.sub(r"[^\w']", "", raw[lo - 1].lower().replace("\u2019", "'")) in negs \
            and not re.search(r"[.!?]$", raw[lo - 1]):
        lo -= 1
    isnum = lambda t: re.fullmatch(r"[-+~$£€¥]?\d[\d.,]*[%kKmMbB]?[.,;:!?]?", t)  # noqa: E731
    while hi + 1 < len(raw) and isnum(raw[hi + 1]) and not re.search(r"[.!?]$", raw[hi]):
        hi += 1
    while lo > 0 and isnum(raw[lo - 1]) and not re.search(r"[.!?]$", raw[lo - 1]):
        lo -= 1
    return " ".join(raw[lo:hi + 1])


# letters OCR reads one for the other in the kits' fonts ("clty" for city, "seyen" for seven, "rn" for m), and the
# thin strokes it may add or drop ("Iist", "cty"); "Invert" for Insert, "short" for sort, "catch" for cache are
# other words, not a slip
OCR_PAIRS = {frozenset(p) for p in ("il", "i1", "l1", "l|", "ij", "tf", "lt", "o0", "oc", "ce", "uv", "vy", "nh", "nr",
                                    "s5", "z2", "g9", "gq", "b6", "bh", "ao", "eo",
                                    # in the handdrawn kit's Patrick Hand at caption size: "recalu", "stiul", "Dep+h"
                                    "lu", "t+")}
OCR_THIN = set("iltfjr.,'|-")


def ocr_slip(w, h):
    """Whether h may be OCR's misreading of the word w: each change is a lookalike letter (OCR_PAIRS), "rn"/"m",
    "vv"/"w", or a thin stroke added or dropped."""
    import difflib
    # the same length: letter by letter ("trce" for "tree": difflib would line the e's up and see a c added)
    if len(w) == len(h) and all(x == y or frozenset((x, y)) in OCR_PAIRS for x, y in zip(w, h)):
        return True
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, w, h, autojunk=False).get_opcodes():
        a, b = w[i1:i2], h[j1:j2]
        if op == "equal":
            continue
        if op == "replace" and len(a) == len(b) and all(x == y or frozenset((x, y)) in OCR_PAIRS for x, y in zip(a, b)):
            continue
        if op == "replace" and {a, b} in ({"m", "rn"}, {"w", "vv"}, {"m", "nn"}, {"d", "cl"}):
            continue
        if op in ("insert", "delete") and set(a + b) <= OCR_THIN:
            continue
        return False
    return True


TURN_WORDS = {"clockwise", "counterclockwise", "anticlockwise"}


def one_more_or_less(w, h):
    """Whether h is w with one letter added or dropped (not its first), in a word of 5 letters or more: OCR's
    "smaull" for small, "suare" for square, "stac" for stack, "sorte" for sorted, "clas" for class. A last s more or
    less is another word ("costs" for cost). A last d or r dropped can make another word too ("store" for stored):
    the caption is drawn from the cue's own text, so one letter off the end is OCR's, and another line's caption
    differs in more than one word. (One inside can be another word as well, "stale" for stable: only a dictionary
    tells.)"""
    if len(w) < 5 or abs(len(w) - len(h)) != 1:
        return False
    long_, short = (w, h) if len(w) > len(h) else (h, w)
    if long_[:-1] == short and long_[-1] != "s":
        return True
    # (a last s dropped is a slip only where the word has two of them: "class" read "clas", "process" "proces")
    return any(long_[:k] + long_[k + 1:] == short for k in range(1, len(long_) - 1))


def caption_seen(cue, seen, lang=None, extra=True):
    """(share of the cue's words found in the OCR text `seen`, what was not found). Words are compared in
    spoken.words form (numbers as words, punctuation gone) and in order, each on-screen word used once: a label
    elsewhere in the frame that shares a few words with the cue does not stand in for it. A word of 4 letters or more
    may carry one OCR slip (a ratio of CAPTION_FUZZ) or sit inside a word OCR ran together ("cheapestflights").
    Separately, every number the cue shows must be on screen as that number (caption_numbers): 700 for 900, 10 for
    1 or 2024 for 2 is the wrong caption, listed as "#900"."""
    import difflib
    if re.search("[\u3040-\u30ff\u4e00-\u9fff]", str(cue) + str(seen)):  # OCR's ニ for 二, ー for 一: folded alike on both sides
        cue, seen = str(cue).translate(HAN_LOOKALIKE), str(seen).translate(HAN_LOOKALIKE)
    # the OCR model has no ã, õ, ç, ñ, â, ê or ô ("não" is read "nao"): accents are dropped on both sides
    cue, seen = unaccent(cue), unaccent(seen)
    if "≠" in cue and "±" not in cue:  # OCR reads the kit's "≠" as "±" (Chromium, Patrick Hand at 28 px)
        seen = seen.replace("±", "≠")
    # OCR reads the micro sign µ as Greek μ, and "20°C" as "20'C", "20°c" or "20 C"
    cue, seen = str(cue).replace("\u03bc", "\u00b5"), str(seen).replace("\u03bc", "\u00b5")
    if re.search(r"\d\s*°\s*[CF]\b", cue):
        seen = re.sub(r"(?<=\d)\s*[°'’\"“”º*]?\s*([CFcf])\b", lambda m: "°" + m.group(1).upper(), seen)
    if "O(" in cue:  # OCR's 0 for O in "O(n log n)"
        seen = re.sub(r"(?<![\w.])0\((?=[^\W_])", "O(", seen)              # O(n), O(1)
    from spoken import english
    foreign = not english(lang)  # another language's number words and negations: "dos" in English is DOS
    # OCR drops the apostrophe ("dont", "isn t"): read it back so "don't" in the cue ("do not") is still found
    seen = re.sub(r"\b(do|does|did|is|are|was|were|has|have|had|could|would|should|must|need|ca|wo)n\s?t\b", r"\1n't",
                  str(seen), flags=re.I)
    # OCR may run a caption's words together, short ones too ("Itstopswhenoneitemisleft"): a run that is exactly
    # some of the cue's words in a row is those words (in the case it was read in)
    cue_ws = re.findall(r"[^\W_]+", cue.lower())

    from spoken import PAIRED

    def unglue(m):
        tok, low = m.group(), m.group().lower()
        if low in PAIRED:   # "acyclic" on screen is not the cue's "a cyclic"
            return tok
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
    from spoken import NUMBER_WORDS, ONE_NOT_AFTER, ONE_NOT_BEFORE, ORDINAL_VALUE, SCALE_VALUE, UNIT_VALUE, words
    # a number the cue spells out ("eight hundred") must be read as that number: "eighteen hundred" is not it, though
    # an OCR slip ("seyen") still is. "one" counts as a number only next to another number ("one hundred", "one 1"),
    # not in "each one"
    num = lambda t: t in UNIT_VALUE or t in SCALE_VALUE or (foreign and t in FOREIGN_NUMBER)  # noqa: E731
    toks = re.findall(r"[^\W\d_]+|\d+", cue.lower())
    # "one" is a count ("one stop"), not a thing ("each one", "one of these")
    spelt = {t for k, t in enumerate(toks) if num(t) and (t != "one" or not (
        toks[k - 1:k] and toks[k - 1] in ONE_NOT_AFTER or toks[k + 1:k + 2] and toks[k + 1] in ONE_NOT_BEFORE))}
    # so must an ordinal: "Select the second element" is the next cue's caption, not "Select the first element"
    spelt |= {t for t in toks if t in ORDINAL_VALUE or (t.endswith("th") and t in NUMBER_WORDS)}
    # and a word that scales a number: "Use the buffer" for "Use half the buffer", "n" for "n squared"
    spelt |= {t for t in toks if t in SCALE_SPELT | COUNT_SPELT} if not foreign else set()
    # and "percent": "Save fifty" is not "Save fifty percent" ("per cent" too)
    spelt |= {"percent", "cent"} & set(toks) | ({"percent"} if re.search(r"\bper\s+cent\b", cue, re.I) else set())

    def match(w, h):
        if w == h:
            return True
        if len(w) < 4 or (w in spelt and (num(h) or h in ORDINAL_VALUE or (h.endswith("th") and h in NUMBER_WORDS)
                                          or re.fullmatch(re.escape(w.rstrip("e")) + r"(?:e|i)?(?:th|teen|ty)", h))):
            return False
        if w in h:  # run together ("cheapestflights"), but "invalid" is not "valid" and "unsorted" is not "sorted"
            k = h.find(w)       # (nor "asynchronous" "synchronous", "acyclic" "cyclic", "deactivate" "activate")
            return not re.search(r"(?:un|in|im|il|ir|non|dis|mis|anti|counter)$", h[:k]) and h[:k] not in ("a", "de")
        # one OCR slip keeps the first letter ("clty" for "city"); "decrease" for "increase" is another word
        same = lambda c: "l" if c in "il" else c  # noqa: E731  ("Iist" for "list": OCR reads an l as I)
        return same(w[0]) == same(h[:1]) and difflib.SequenceMatcher(None, w, h, autojunk=False).ratio() >= CAPTION_FUZZ \
            and ocr_slip(w, h)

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
    # the words as written and as read, or both with digit slips folded ("1O-2O"): the numbers are checked below
    # an O read as 0 inside a word ("0ne", "n0de") is tried as a third read; the numbers below use the text as seen
    seen_o = re.sub(r"(?<![\w.])0(?=[a-z]{2,}\b)|(?<=[a-z])0(?=[a-z])", "o", seen)
    seen_o = re.sub(r"(?<=[a-z])1(?=[a-z])", "l", seen_o)                 # "stab1e" inside a word
    seen_o = re.sub(r"(?<=[a-z])\+(?=[a-z])", "t", seen_o)                # "Dep+h": a t read as a plus
    share, missing = max(score(words(cue), words(seen)),
                         score(words(fold_digits(cue)), words(fold_digits(seen, ocr=True))),
                         score(words(cue), words(seen_o)), key=lambda r: r[0])
    # the cue's numbers must be on screen in the cue's order: "city 2 for 1" swapped with the next cue's "city 1 for
    # 2" is the wrong caption
    shown, at, lost = caption_numbers(seen, ocr=True), 0, []
    for n in caption_numbers(cue):
        j = next((j for j in range(at, len(shown)) if same_number(n, shown[j])), None)
        if j is None:
            lost.append(n)
        else:
            at = j + 1
    # and no number the cue lacks: "The final cost is 500 900" is not the cue's "500" (a label elsewhere in the
    # frame is another OCR box: best_caption_read asks this only of the boxes that carry the caption's words)
    span = cue_span(cue, seen)
    if extra:
        lost += ["+" + n for n in extra_numbers(cue, span)]
    # a "not" (or never, no...) the cue says must be on screen: "is valid" for "is not valid" is the opposite caption.
    # OCR may run it into a neighbour ("isnot"): that counts when the rest of the run is the cue's own words
    cue_w, seen_w = set(words(cue)), words(seen)
    cue_all = words(cue)
    negs = NEGATION | (FOREIGN_NEGATION if foreign else set())

    def glued(w):  # how many runs on screen hold w with the cue's own words around it
        n = 0
        for t in seen_w:
            k = t.find(w)
            if t != w and k >= 0 and all(not x or x in cue_w for x in (t[:k], t[k + len(w):])):
                n += 1
        return n
    # each 'not' counts: the cue's "is not valid ... is not safe" with one "not" on screen has lost one
    # (in the best of the reads: "n0t" with its O read as 0 is a 'not')
    reads = (seen_w, words(seen_o), words(fold_digits(seen, ocr=True)))
    lost_not = [w for w in sorted({w for w in cue_all if w in negs})
                if cue_all.count(w) > max(r.count(w) for r in reads) + glued(w)]
    # and a 'not' on screen the cue does not say is the opposite caption ("is not valid" for the cue "is valid"):
    # the next or the last line's caption, shown at the wrong time. Only the part of the box that is this cue counts
    span_r = (words(span), words(re.sub(r"(?<![\w.])0(?=[a-z]{2,}\b)|(?<=[a-z])0(?=[a-z])", "o", span)))  # "n0t"
    lost_not += ["+" + w for w in sorted({w for r in span_r for w in r if w in negs})
                 if max(r.count(w) for r in span_r) > cue_all.count(w)]
    # a Chinese or Japanese negation sits inside a run of characters: the cue's 不 must be on screen as often
    lost_not += [c for c in HAN_NEGATION if str(cue).count(c) > str(seen).count(c)]
    # a comparison turned round on screen ("x < 5" for "x > 5", minimum for maximum, false for true) is the opposite
    # caption: the cue's word is missing and its opposite, which the cue does not say, is there
    lost_not += [w for w in missing if w not in TURN_WORDS and any(o in seen_w and o not in cue_w for o in opposites(w))]
    # and a turn the other way, read with "counter clockwise" in one word ("Turn it counterclockwise." for the cue's
    # "Turn it clockwise.")
    turn_w = set(words(re.sub(r"\b(counter|anti)[\s-]+(clockwise)\b", r"\1\2", str(seen), flags=re.I)))
    lost_not += [w for w in missing if w in TURN_WORDS and any(o in turn_w and o not in cue_w for o in opposites(w))]
    # a comparison on screen of another kind than the cue's: "i <= n" for "i < n" is an off-by-one loop. Only one that
    # is read counts: OCR drops "≤" and "≥" altogether in the kits' fonts, so a comparison not read is no news
    if not foreign:
        from spoken import meaning
        cmp_ = {"lt", "le", "gt", "ge", "cw", "ccw"}     # (and a turn the other way: "counter clockwise" for "clockwise")
        mc, ms = meaning(cue, lang) & cmp_, meaning(span, lang) & cmp_
        if mc and ms - mc and mc - ms:
            lost_not += [f"{x}->{y}" for x in sorted(mc - ms) for y in sorted(ms - mc)]
    # a bound on a number must be on screen: "Keep five items" for the cue's "Keep up to five items" drops the limit
    from spoken import SPEECH_BOUND, _bounded
    if not foreign and any(c not in ("percent", "near:both") for _, c in _bounded(cue, lang, True)):
        # (OCR's "rn" for "m" and a word run into the next are slips, not a lost bound: "rnost", "upto")
        def slip(w):
            return any(t.replace("rn", "m") == w or (t != w and w in t and all(
                not x or x in cue_w for x in t.split(w, 1))) for t in seen_w)
        lost_not += [w for w in missing if w in SPEECH_BOUND and w not in seen_w and not slip(w)]
    # code keeps its case: "O(N)" on screen for the cue's "O(n)", "SRC" for "src" (OCR reads case reliably in the
    # kits' fonts; its "×" for a small x is an x)
    lost_not += case_changes(cue, seen)
    # Chinese numerals must be on screen in the cue's order, as whole runs like digits: 五 for 六, 十 for 十五
    run = "[" + "".join(sorted(HAN_NUMBER)) + "]+"
    han, at = re.findall(run, seen), 0
    for c in re.findall(run, cue):
        j = next((j for j in range(at, len(han)) if han[j] == c), None)
        if j is None:
            lost.append(c)
        else:
            at = j + 1
    lost += caption_units(cue, seen)
    # the operators of a formula the cue shows must be on screen: "5 3 8" is not "5 + 3 = 8". OCR reads +, -, =, ×, *
    # and / in the kits' fonts (Patrick Hand, Caveat Brush, JetBrains Mono, Inter at 26 to 42 px); it may run them
    # into their numbers ("5+3=8", "9-4") or read the times sign as an x, so the signs on screen count as well as the
    # words. "÷" it drops, so that one is not asked
    if not foreign:
        # (a run of one sign counts once: "C++" read "C+", "==" read "="; a hyphen between letters, "well-known",
        # is no minus, but the minus sign is: "x−y" read "x/y" is another formula; OCR reads "2×" and "3×3" as "2x", "3x3")
        sign = {"plus": "[+＋]+", "minus": "(?:(?<![A-Za-z])-|-(?![A-Za-z])|[−–])+",
                "equals": "[=＝]+", "times": r"[×*＊]+|(?<![\w.])[xX](?![\w.])", "over": "/"}
        flat = str(seen).translate({0xFF0A: "*", 0xFF0B: "+", 0xFF1D: "="})
        for w, pat in sign.items():
            need = min(cue_all.count(w), len(re.findall(pat, str(cue))))
            got = len(re.findall(pat + (r"|(?<=\d)[xX](?=\d|\b)" if w == "times" else ""), flat))
            if w == "minus":   # (OCR reads the minus sign of "x−y" as a hyphen: one between letters more than the
                # cue's own hyphens, "well-known", stands in for it)
                got += min(len(re.findall(r"(?<=[A-Za-z])[−–](?=[A-Za-z])", str(cue))),
                           max(0, len(re.findall(r"(?<=[A-Za-z])-(?=[A-Za-z])", flat))
                               - len(re.findall(r"(?<=[A-Za-z])-(?=[A-Za-z])", str(cue)))))
            if need and need > max(max(r.count(w) for r in reads), got):
                lost_not.append(w)
    # a unit on a number the cue shows must be on screen: "Wait five after" is not "Wait five seconds after", "8 of
    # memory" not "8 GB of memory" (a unit read in another unit is caption_units'). And a word of scope: "Process node"
    # is not "Process every node" ("all" read "alul", one letter more or less, is OCR's slip)
    if not foreign:
        from spoken import UNIT_OF, _units
        cue_units = {u for _, _, u in _units(str(cue).lower())}
        # (only one not on screen at all: a box OCR split off, "Wait days" + "7", reads its words out of order)
        anywhere = set().union(*map(set, reads))
        # (read with a slip: "rns" for ms, "30S", "G8" for GB, a word split in two, "se conds", "e very")
        slipped = re.sub(r"(?<=\d)S\b", "s", re.sub(r"(?<=[A-Z])8\b", "B", str(seen))).replace("rn", "m")
        anywhere |= set(words(slipped))
        raw = re.findall(r"[^\W_]+", str(seen))
        anywhere |= {a.lower() + b.lower() for a, b in zip(raw, raw[1:])}
        lost_not += [w for w in missing if w in UNIT_OF and UNIT_OF[w][1] in cue_units and w not in anywhere]
        def near(w):  # a word on screen one letter off it, first letter kept ("alul", "aII", "evry")
            def one_off(h):
                if w == "all" and re.fullmatch(r"a(?:[l1|!][li1|!u]{0,2}|ul?)", h):   # Patrick Hand's "all": "au", "alu", "aul" ("ai" is AI)
                    # (read with a capital A only where the cue's "All" has one: "AI models" is read "Al models")
                    # (one for each of the cue's "All" not already on screen as it is: "Visit Al nodes. All edges")
                    caps = len(re.findall(r"\bA(?:ll|LL)\b", str(cue))) - len(re.findall(r"\bA(?:ll|LL)\b", str(seen)))
                    return any(h in words(r) and (r[0] == "a" or caps > 0) for r in re.findall(r"[^\W_]+", str(seen)))
                if abs(len(h) - len(w)) > 1 or h[:1] != w[:1] and {h[:1], w[:1]} != {"c", "e"}:   # "cvery", "cach"
                    return False
                return h.replace("i", "l") == w or h[1:] == w[1:] or difflib.SequenceMatcher(None, w, h, autojunk=False).ratio() >= 0.75 \
                    and sum(1 for op in difflib.SequenceMatcher(None, w, h, autojunk=False).get_opcodes() if op[0] != "equal") == 1
            return any(h not in cue_w and one_off(h) for h in seen_w)
        # (each time the cue says it: "Visit all nodes. All edges too." read "Visit Al nodes. All edges too.")
        # (a word of order, place or direction too: "Visit the parent the child" is not "Visit the parent before the
        # child", "Sort the keys in order" not "in ascending order")
        lost_not += [w for w in missing if w in SCOPE_WORDS and (
            w not in anywhere or cue_all.count(w) > max(r.count(w) for r in (*reads, words(slipped)))
            + [a.lower() + b.lower() for a, b in zip(raw, raw[1:])].count(w)) and not near(w)]
    # a word on screen in the cue word's place that reads alike but is another word ("Invert" for Insert, "short" for
    # sort, "catch" for cache) names something else: that miss counts in full
    # (a word read in one of the other reads, "stab1e" as "stable", is there; and one letter more or less inside a word
    # of five letters or more, "smaull", "suare", "Binry", is OCR losing a stroke, not another word)
    other = [w for w in missing if len(w) >= 4 and w not in spelt and w not in words(seen_o) and any(
        h not in cue_w and h[:1] == w[:1] and difflib.SequenceMatcher(None, w, h, autojunk=False).ratio() >= CAPTION_FUZZ
        and not ocr_slip(w, h) and not one_more_or_less(w, h) for h in seen_w)]
    return share, missing + ["#" + n for n in lost] + ["#" + w for w in missing if w in spelt] + ["#" + w for w in lost_not] \
        + ["#" + w for w in other]


# the money and percent signs on a number: OCR reads "$" and "%" reliably in the kits' fonts (Patrick Hand at 26 to
# 42 px: every one read), "€" as "E", and often loses "£" and a small "¥", so those three are checked only against a
# different sign on screen
UNIT_SIGN = {"$": "$", "%": "%", "€": "€", "£": "£", "¥": "¥", "￥": "¥"}


def caption_units(cue, seen):
    """The cue's signed amounts ("$500", "50%") that are on screen with another sign or, for $ and %, none, and its
    measured amounts ("5 seconds", "8 GB") on screen in another unit."""
    def signed(text):
        out = []
        for m in re.finditer(r"([$€£¥￥]|(?<![A-Za-z])E(?=\d))?\s?(\d+(?:[.,]\d+)*)(\s?%)?", str(text)):
            out.append((m.group(2).replace(",", ""), "%" if m.group(3) else UNIT_SIGN.get(m.group(1) or "", m.group(1) or "")))
        return out
    lost, shown, at = [], signed(seen), 0
    for n, sign in signed(cue):
        j = next((j for j in range(at, len(shown)) if shown[j][0] == n), None)
        if j is None:
            continue                                    # a number not read at all is caption_seen's to report
        at = j + 1
        got = shown[j][1]
        if sign == "E" or got == "E":                   # OCR's "E" for "€"; a cue's own "E5" is a name
            got = "€" if got == "E" and sign == "€" else ("" if got == "E" else got)
            sign = "" if sign == "E" else sign
        if sign != got and (got or sign in ("$", "%")):
            lost.append(f"{sign if sign != '%' else ''}{n}{'%' if sign == '%' else ''} as {got or 'no sign'}")
    # and a unit of time, size, length or weight on a number: "5 seconds" on screen as "5 minutes", "8 GB" as "8 MB"
    # (in lower case: OCR may read a small b as B, so "Gb" and "GB" are not told apart on screen)
    from spoken import _units, unit_plural
    # Amounts pair up in order, like the signs above: "wait 5 seconds then 5 minutes" on screen as "wait 5 minutes
    # then 5 seconds" has both units, each on the wrong number
    shown_u, at = _units(str(seen).lower()), {}
    cue_u = _units(str(cue).lower())
    for v, fam, u in cue_u:
        j = next((j for j in range(at.get(fam, 0), len(shown_u)) if shown_u[j][1] == fam and v & shown_u[j][0]), None)
        if j is None:
            # the number on screen in a unit of another kind the cue does not give it: "5 seconds" as "5 meters"
            if not any(f2 == fam and v & v2 for v2, f2, _ in shown_u):
                alien = [u2 for v2, f2, u2 in shown_u if f2 != fam and v & v2
                         and not any(f3 == f2 and v2 & v3 for v3, f3, _ in cue_u)]
                if alien:
                    lost.append(f"{'/'.join(str(x) for x in sorted(v, key=str))} {unit_plural(u)} as {unit_plural(alien[0])}")
            continue                                    # not read, or read out of order: caption_seen's to report
        at[fam] = j + 1
        if shown_u[j][2] != u:
            lost.append(f"{'/'.join(str(x) for x in sorted(v, key=str))} {unit_plural(u)} as {unit_plural(shown_u[j][2])}")
    return lost


def case_changes(cue, seen):
    """The cue's words that are on screen with every letter's case turned ("n" as "N", "src" as "SRC", "MAX" as
    "max"), as "src->SRC". A word in mixed case ("The", "maxHeap") and "a", "I" are left out: OCR and sentence starts
    vary there."""
    import difflib
    # (letters on a number are its suffix or exponent: 10k as 10K, 2.5e+6 as 2.5E+6, H2O)
    lex = lambda t: re.findall(r"[A-Za-z]+", re.sub(r"(?<=\d)[A-Za-z]+|[A-Za-z]+(?=\d)", " 0 ",  # noqa: E731
                                                   str(t).replace("\u00d7", "x")))
    a, b = lex(cue), lex(seen)
    # the cue's words in code: inside a call's or index's brackets ("O(n)", "a[i]") or joined to an operator
    # ("n-1", "x=5"); a capital there is a different name, whatever the caption's style
    code = set()
    for m in re.finditer(r"(?<=\w)\(([^()]*)\)|(?<=[\w\]])\[([^\[\]]*)\]", str(cue)):
        code.update(re.findall(r"[A-Za-z]+", m.group(1) or m.group(2) or ""))
    # (a hyphen only onto a number, "n-1": "p-value", "k-means" and "top-k" are words; a slash only between single
    # letters or a letter and a number, "x/y", "n/2": "read/write" and "and/or" are words)
    code.update(re.findall(r"(?<![A-Za-z])[A-Za-z]+(?=[=+*^<>%]\w)|(?<=\w[=+*^<>%])[A-Za-z]+(?![A-Za-z])", str(cue)))
    code.update(re.findall(r"(?<![A-Za-z])[A-Za-z]+(?=-\d)|(?<=\d-)[A-Za-z]+(?![A-Za-z])", str(cue)))
    code.update(re.findall(r"(?<![A-Za-z])[A-Za-z](?=/(?:[A-Za-z](?![A-Za-z])|\d))|(?<![A-Za-z]{2}/)(?<=[A-Za-z]/)"
                           r"[A-Za-z](?![A-Za-z])|(?<=\d/)[A-Za-z](?![A-Za-z])", str(cue)))
    code -= {w for w in code if len(w) > 1 and not re.search(r"[=+*/^<>%(\[]", str(cue))}
    out, prose = [], []
    for blk in difflib.SequenceMatcher(a=[w.lower() for w in a], b=[w.lower() for w in b], autojunk=False).get_matching_blocks():
        for x, y in zip(a[blk.a:blk.a + blk.size], b[blk.b:blk.b + blk.size]):
            if len(x) >= 3 and x.islower():
                prose.append(x != y)
            # a capitalised word ("Use", "The") drawn in capitals says the same about the style
            elif len(x) >= 2 and x[0].isupper() and x[1:].islower() and y.isupper():
                prose.append(True)
            # (c, o, s, v, w, x and z look the same in either case: OCR read the kit's "x" as "X" at 28 px, and a
            # short word of them only ("vs", "ox") is no news either)
            if x != y and x.lower() not in ("a", "i") and not (len(x) <= 3 and set(x.lower()) <= set("cosvwxz")) \
                    and (x.islower() or x.isupper()) and x.swapcase() == y:
                out.append(f"{x}->{y}")
    # a caption drawn in capitals ("THE PATH IS VALID" for "The path is valid") is the style, not a case change:
    # every plain word of the cue came out turned, so case says nothing here
    # (a short one with one plain word, "X IS SORTED" for "x is sorted", when nothing on screen is lower case)
    if (len(prose) >= 2 or (prose and not re.search(r"[a-z]", str(seen)))) and all(prose):
        return [c for c in out if c.split("->")[0] in code]
    return out


def opposites(w):
    """The words that say the opposite of `w` ("less" for "greater", "minimum" for "maximum", "right" for "left",
    "invalid" for "valid", "pop" for "push"): spoken.opposite_words, shared with the script gate and speech check."""
    from spoken import opposite_words
    return opposite_words(w)


HAN_NUMBER = set("零〇一二三四五六七八九十百千万亿两")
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

NEGATION = {"not", "never", "no", "none", "nothing", "nobody", "neither", "nor"}
# the same for Kokoro's other Latin-letter languages (es, fr, it, pt), checked only in a film in one of them, and
# written without accents as caption_seen compares them. "un", "uno", "una", "um", "uma" are also "a", so they are out
FOREIGN_NUMBER = {"cero", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "cien", "mil",
                  "zero", "deux", "trois", "quatre", "cinq", "sept", "huit", "neuf", "dix", "cent", "mille",
                  "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "cento",
                  "dois", "duas", "sete", "oito", "dez", "cem"}


def _foreign_numbers():
    """Every one-word spelling of 0 to 999 in es, fr, pt and it (veinte, vingt, venti, vinte, doscientos,
    ventitre), the words of their longer ones (cuarenta y dos: cuarenta, dos), and their thousands and millions;
    not the articles, nor the "and" that joins them (y, e, et)."""
    from spoken import ARTICLE, LIST_JOIN, _forms
    out = set()
    for code in ("es", "fr", "pt", "it"):
        for spellings in _forms(code).values():
            for sp in spellings:
                out.update(sp.split())
    return (out | {"mil", "mille", "mila", "millon", "millones", "million", "millions", "milliard", "milliards",
                   "milione", "milioni", "miliardo", "miliardi", "milhao", "milhoes", "bilhao"}) - ARTICLE - LIST_JOIN


FOREIGN_NUMBER |= _foreign_numbers()
FOREIGN_NEGATION = {"pas", "jamais", "rien", "aucun", "aucune", "non", "nunca", "nada", "nadie", "ninguno", "ninguna",
                    "ningun", "tampoco", "niente", "nessuno", "nessuna", "mai", "nao", "nenhum", "nenhuma", "nem"}
HAN_NEGATION = "不没沒无無未非别別"


def _number_talk():
    from spoken import NUMBER_WORDS
    return set(NUMBER_WORDS) | {"one", "point", "over"}


NUMBER_TALK = None


def best_caption_read(cue, boxes, lang=None):
    """(share, missing, text) for the run of up to four neighbouring OCR lines, top to bottom, that reads most like
    the cue. A caption is one or two lines, which OCR may split at a highlighted word or around a small label;
    judging it against a short run keeps the scene's labels elsewhere from adding up to it."""
    return best_caption_run(cue, boxes, lang)[:3]


def best_caption_run(cue, boxes, lang=None):
    """best_caption_read's (share, missing, text), and where in `boxes` that run starts and how many lines it has."""
    global NUMBER_TALK
    NUMBER_TALK = NUMBER_TALK or _number_talk()
    best, rank = (0.0, words_of(cue), "", 0, 0), (-1.0, False)
    for n in (1, 2, 3, 4):
        for k in range(0, max(0, len(boxes) - n + 1)):
            text = " ".join(boxes[k:k + n])
            share, missing = caption_seen(cue, text, lang, extra=n == 1)
            if n > 1:  # a neighbouring label adds no number the cue lacks: "It costs 900 now" + "700" is not "700"
                said = set(words_of(cue)) - NUMBER_TALK
                # only a box that carries the cue's words counts: a "k = 3" label between two lines is not the caption
                carried = " ".join(box for box in boxes[k:k + n] if set(words_of(box)) & said)
                missing = missing + ["#+" + x for x in sorted(set(extra_numbers(cue, cue_span(cue, carried))))]
            # a run of three or four pieces counts only when it is mostly the caption (a split caption, perhaps
            # with one small label inside), not a row of labels that happen to share some words with it
            if n > 2 and (len(words_of(cue)) - len(missing)) < 0.7 * len(words_of(text)):
                continue
            # the higher share wins; on a tie a read that passes (the window that holds the number) does. A label
            # next to a wrong caption does not lift it ("It costs 900 now" + "700" shares no more than the caption)
            if (share, cue_ok(share, missing)) > rank:
                best, rank = (share, missing, text, k, n), (share, cue_ok(share, missing))
    return best


def words_of(text):
    from spoken import words
    return words(text)


def reading_order(got):
    """OCR (box, text) pairs as texts in reading order: rows top to bottom (boxes whose middles sit within half a
    line of each other share a row), left to right inside a row."""
    return [t for t, _ in placed_lines(got)]


def placed_lines(got):
    """reading_order's texts, each with the middle height of its box on the frame ((text, y); y None when the box
    could not be read)."""
    try:
        items = sorted(((sum(p[1] for p in b) / len(b), max(p[1] for p in b) - min(p[1] for p in b),
                         min(p[0] for p in b), t) for b, t in got))
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return [(t, None) for _, t in got]
    rows = []
    for yc, h, x, t in items:
        if rows and abs(yc - rows[-1][0]) < max(4.0, 0.5 * max(h, rows[-1][1])):
            rows[-1][2].append((x, t, yc))
        else:
            rows.append([yc, h, [(x, t, yc)]])
    return [(t, yc) for _, _, row in rows for _, t, yc in sorted(row)]


def _num(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def captions_on_screen(video, tm, qa_dir=None, width=1280, duration=None, fps=30.0, lang=None):
    """One row per caption cue: {start, end, at, text, share, missing, read, ok}. A cue is read just before its end
    (again a little earlier when a fade-out hides it there), when longer than 0.6 s in its middle too, and when longer
    than CAPTION_SOON_CUE half a second after it starts: it must be on screen in each. Frames wider than `width` are scaled down to it first.
    A cue is read no later than the film's last frame (a film may end a little before its timing does)."""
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

    cued = list(captions.cues(tm, with_line=True))
    cues = [c[:3] for c in cued]
    # a question line's caption may be on its question card instead (the GSAP kit's K.question hides the bottom
    # caption and shows the line's text on a card mid-frame): there it is read anywhere in the frame
    asks = {k for k, c in enumerate(cued) if _num(c[3].get("think")) > 0}

    def needed(j, i):
        """Whether line i of cue j's frame is part of cue j's own caption there: a line the other cue says too ("onto
        the stack" split off "Push 5 onto the stack" at a highlighted word) is; a title that stays put while the cue
        has its own caption line ("Binary search" above "Binary search halves the range") is not."""
        boxes = [x2 for x2, _ in seen_frames[j]]
        _, _, _, at, n = best_caption_run(cues[j][2], boxes, lang)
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
            if 0 <= j < len(cues) and cues[j][2] != cues[k][2] and cued[j][3] is not cued[k][3] and j in seen_frames \
                    and any(re.sub(r"\W+", " ", x2).strip().lower() == key and y2 is not None and abs(y2 - y) <= tol
                            and not needed(j, i) for i, (x2, y2) in enumerate(seen_frames[j])):
                return True
        return False

    def judge(drop):
        """The rows; with drop, a scene's own labels (lines that stay put from cue to cue) are left out of each read."""
        def best(text, t, k, n0):
            got = read(t, k)
            # only the caption band: every kit draws captions in the frame's lower part (the bottom 180 px wide, above
            # the platform's buttons tall), so a diagram's own words higher up ("Binary search" shown for this cue
            # only) cannot stand in for a caption that is not there
            if size[0] and n0 not in asks:
                top = CAPTION_BAND_TOP_TALL if size[0] > 1.2 * size[1] else CAPTION_BAND_TOP
                got = [(x, y) for x, y in got if y is None or y >= top * size[0]]
            if drop:
                got = [(x, y) for x, y in got if not label(t, n0, x, y)]
            boxes = [x for x, _ in got]
            share, missing, seen, j, n = best_caption_run(text, boxes, lang)
            return boxes, share, missing, seen, got[j:j + n]
        rows, runs = [], []
        for k, (a, b, text) in enumerate(cues):
            at = max(a, b - CAPTION_LEAD)
            if last is not None:
                at = max(0.0, min(at, last))
            boxes, share, missing, seen, run = best(text, at, k, k)
            if not cue_ok(share, missing, text) and b - a > 0.6:  # a fade at the end: look again before it starts
                early = max(a, b - CAPTION_FADE) if last is None else max(0.0, min(max(a, b - CAPTION_FADE), last))
                boxes2, share2, missing2, seen2, run2 = best(text, early, f"{k}e", k)
                if (cue_ok(share2, missing2, text), share2) > (cue_ok(share, missing, text), share):
                    at, boxes, share, missing, seen, run = early, boxes2, share2, missing2, seen2, run2
            # and mid-cue, and soon after a long cue starts: a caption that turns up only near its end, or seconds
            # into a long line, was not there while the voice said it (the kits fade one in within 0.22 s of the
            # voice, and manim's chapter card holds the first line's back about 0.2 s: CAPTION_SOON allows both)
            # (a short cue, 0.4 to 0.6 s, is read mid-cue too, but no sooner than CAPTION_IN after it starts: a
            # caption there only for its last read was missing for most of its line)
            for when, tag, longer in ((max((a + b) / 2, a + CAPTION_IN), "m", CAPTION_IN + CAPTION_LEAD),
                                      (a + CAPTION_SOON, "s", CAPTION_SOON_CUE)):
                if cue_ok(share, missing, text) and b - a > longer:
                    when = when if last is None else max(0.0, min(when, last))
                    boxes2, share2, missing2, seen2, run2 = best(text, when, f"{k}{tag}", k)
                    if not cue_ok(share2, missing2, text):
                        at, boxes, share, missing, seen, run = when, boxes2, share2, missing2, seen2, run2
            runs.append(run)
            rows.append({"start": round(a, 3), "end": round(b, 3), "at": round(at, 3), "text": text,
                         "share": round(share, 2), "missing": missing,
                         "read": (" | ".join(boxes) if boxes else "(no frame could be read here)")[:400],
                         "ok": cue_ok(share, missing, text)})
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
    check("loudness", I is not None and -18 <= I <= -14 and (peak is None or peak <= -0.5),
          f"integrated {I} LUFS, true peak {peak} dBTP (target -16 LUFS; peak must be <= -0.5, mix aims for -1.5)")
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
          + (f"; arriving late (chapter, voice at, detail ratio): {late}" if late else ""), level="warn")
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
