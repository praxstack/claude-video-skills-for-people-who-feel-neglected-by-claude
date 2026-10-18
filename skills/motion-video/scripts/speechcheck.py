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
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pydeps  # noqa: E402
from spoken import ARTICLE, DECIMAL_WORD, NOT_IN_TEXT, UNIT_OF, english, opposite_words, spoken, tokens  # noqa: E402

# number words in es/fr/it/pt that are also everyday words: dropping one is not a lost number
SOFT_WORDS = {"un", "une", "una", "uno", "um", "uma", "sei", "neuf"}

PINS = {"faster-whisper": "faster-whisper==1.2.1", "soundfile": "soundfile==0.14.0", "numpy": "numpy>=1.24"}
REPORT = os.path.join("voice", "speech-check.json")
MAX_WER = 0.25  # the voice gate holds every line to this, whatever --max-wer a run was given
# Kokoro language -> whisper language
WHISPER_LANG = {"es": "es", "fr-fr": "fr", "it": "it", "pt-br": "pt", "ja": "ja", "cmn": "zh", "hi": "hi"}


def film_lang(root, script):
    """The language the clips were voiced in: what voice.py recorded in the first readable clip key (it honours
    --lang), else meta.lang. None means English."""
    for ln in script.get("lines", []):
        if isinstance(ln, dict):
            try:
                k = json.load(open(os.path.join(root, "voice", "lines", f"{ln.get('id')}.wav.key"), encoding="utf-8"))
                if isinstance(k, dict) and "lang" in k:
                    return k["lang"]
            except (OSError, ValueError):
                pass                                                    # a missing or broken key: try the next line
    meta = script.get("meta") if isinstance(script.get("meta"), dict) else {}
    return meta.get("lang")


def line_ok(row, ln, lang=None):
    """Whether a report row passes, decided from its evidence (what was expected and heard, compared now, so a
    row from an older comparison is judged by the current one) and the line's current `speech_ok`, never from the
    row's own `ok` (a run with a looser --max-wer or a dropped excuse would carry over)."""
    excuse = str(ln.get("speech_ok") or "").strip() if isinstance(ln.get("speech_ok"), str) else ""
    try:
        if isinstance(row.get("expected"), str) and isinstance(row.get("heard"), str):
            wer, nums, _ = compare(row["expected"], row["heard"], lang)
        else:
            wer, nums = float(row.get("wer", 1)), row.get("number_errors")
        clean = not nums and wer <= MAX_WER
    except (TypeError, ValueError):
        clean = False
    return clean or bool(excuse), excuse


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def compare(expected, heard, lang=None):
    """Word-level diff of two texts in comparison form. Returns (wer, number_errors, diff) where diff lists the
    differing spans as 'said X, heard Y'. A span is a number error when a number, sign or comparison word sits in it
    on either side (spoken.tokens marks them; "to" heard as "wanna" is not one, "zero point five" as "zero five" is)."""
    code = str(lang).lower().split("-")[0]
    if code == "ja":  # whisper writes ない as 無い now and then: the same word
        expected, heard = (re.sub(r"無(?=[いく])", "な", str(s)) for s in (expected, heard))
    ta, tb = tokens(expected, lang, chars=True), tokens(heard, lang, chars=True)
    a, b = [w for w, _ in ta], [w for w, _ in tb]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    errs, nums, diff = 0, [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        errs += max(i2 - i1, j2 - j1)
        want, got = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        diff.append(f"said '{want}', heard '{got}'")
        # a small number word in another language ("tres", "sei") is a number when both sides hold one: "sei"
        # (you are) heard as "sai" is a word slip, "tres" heard as "dos" a number error
        hard = any(n is True for _, n in ta[i1:i2] + tb[j1:j2])
        # a logical "and" or "or" between one-letter names is an error when it is heard as the other one, or lost
        logic = [w for w, n in ta[i1:i2] + tb[j1:j2] if n == "logic"]
        hard = hard or bool(logic) and (op == "delete" or {"and", "or"} <= set(a[i1:i2] + b[j1:j2]))
        # a number word dropped altogether ("Hay cinco nodos" heard "Hay nodos") is lost, unless it is also a word
        # ("un", "una" are a; "sei" is you are; "neuf" is new)
        soft = any(n and n != "logic" for _, n in ta[i1:i2]) and (any(n and n != "logic" for _, n in tb[j1:j2]) or (
            op == "delete" and any(n and n != "logic" and w not in SOFT_WORDS for w, n in ta[i1:i2])))
        # a word heard as its opposite: minimum as maximum, invalid as valid, add as subtract
        opp = any(y in opposite_words(x) for x in a[i1:i2] for y in b[j1:j2]) if english(lang) else False
        # the same letters with a space more or less ("set up" heard as "setup", "unlock" as "un lock") are one word
        # written two ways
        if want.replace(" ", "") == got.replace(" ", ""):
            continue
        # and one unit said two ways: "6 ft" heard "6 feet", "5 kg" as "5 kilos", "3 hours" as "3 hour" ("5 seconds"
        # heard as "5 minutes" is still an error)
        unit = lambda ws: [UNIT_OF[w][1] if w in UNIT_OF else w for w in ws]  # noqa: E731
        if any(w in UNIT_OF for w in a[i1:i2] + b[j1:j2]) and unit(a[i1:i2]) == unit(b[j1:j2]):
            continue
        # a decimal said in words and written by whisper in digits: "tres coma ciento cuarenta y uno" heard "3,141"
        # (which whisper's mark makes 3141 here), "cero coma cero cero uno" heard "0,001"
        if not english(lang):
            dec = DECIMAL_WORD.get(str(lang).lower().split("-")[0], set())
            digits = lambda ws: "".join("1" if w in ARTICLE else w for w in ws if w not in dec)  # noqa: E731
            if (dec & set(a[i1:i2] + b[j1:j2])) and digits(a[i1:i2]).isdigit() and digits(a[i1:i2]) == digits(b[j1:j2]):
                continue
        if hard or soft or opp:
            nums.append(f"'{want}' heard as '{got}'")
    # a 'not' inside a word with no spaces round it (Japanese ない, ません) is lost or gained however the
    # characters around it line up: count it on each side (Chinese 不 and 没 are one character each, marked above)
    if code == "ja":
        x, y = (len(NOT_IN_TEXT[code].findall(str(s))) for s in (expected, heard))
        if x != y:
            nums.append(f"'not' said {x} times, heard {y}")
    return (errs / max(1, len(a))), nums, diff


def transcribe_all(paths, model_name, lang=None):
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
        code = "en" if english(lang) else WHISPER_LANG.get(str(lang).lower(), str(lang).split("-")[0].lower())
        segs, _ = model.transcribe(x, language=code, beam_size=5, condition_on_previous_text=False,
                                   without_timestamps=True)
        out[key] = " ".join(s.text.strip() for s in segs).strip()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--model", default=None, help="faster-whisper model (tiny.en, base.en, small.en ...; default "
                    "base.en, or the multilingual small for a film in another language)")
    ap.add_argument("--max-wer", type=float, default=MAX_WER, help="a looser value only reports: the voice gate holds "
                    f"every line to {MAX_WER}")
    ap.add_argument("--only", default="", help="comma-separated line ids (the rest keep their earlier result)")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    script = json.load(open(os.path.join(root, "script.json"), encoding="utf-8"))
    lines = [ln for ln in script.get("lines", []) if isinstance(ln, dict)]
    lang = film_lang(root, script)
    model = a.model or ("base.en" if english(lang) else "small")
    if not english(lang) and model.endswith(".en"):
        sys.exit(f"the film is narrated in {lang}: an English-only model ({model}) cannot hear it; use small or medium")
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
        fresh = (prev and prev.get("clip") == clips[ln["id"]] and prev.get("expected") == spoken(ln["say"], lang)
                 and prev.get("model") == model)
        # with --only, a line never heard before is heard too (there is no earlier result to keep)
        if (only and (ln["id"] in only or not prev)) or (not only and not fresh):
            todo[ln["id"]] = p
    heard = transcribe_all(todo, model, lang) if todo else {}
    rows, bad = [], []
    for ln in lines:
        i = ln["id"]
        expected = spoken(ln["say"], lang)
        if i in heard:
            wer, nums, diff = compare(expected, heard[i], lang)
            row = {"id": i, "clip": clips[i], "expected": expected, "heard": heard[i], "wer": round(wer, 3),
                   "number_errors": nums, "diff": diff[:6], "model": model}
        else:  # kept from an earlier run: compared again, so a fix to the comparison reaches it
            row = dict(old[i])
            if isinstance(row.get("heard"), str):
                wer, nums, diff = compare(expected, row["heard"], lang)
                row.update(wer=round(wer, 3), number_errors=nums, diff=diff[:6])
        row.pop("excused", None)
        excuse = str(ln.get("speech_ok") or "").strip() if isinstance(ln.get("speech_ok"), str) else ""
        row["ok"] = (not row["number_errors"] and row["wer"] <= a.max_wer) or bool(excuse)
        if excuse:
            row["excused"] = excuse
        rows.append(row)
        if not row["ok"]:
            bad.append(row)
        mark = "ok  " if row["ok"] and not excuse else ("ok* " if row["ok"] else "FAIL")
        print(f"{mark} {i:<14} wer {row['wer']:.2f}  {'; '.join(row['number_errors'] or row['diff'][:2])}"[:160])
    report = {"model": model, "lang": lang, "max_wer": a.max_wer, "ok": not bad, "lines": rows}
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
