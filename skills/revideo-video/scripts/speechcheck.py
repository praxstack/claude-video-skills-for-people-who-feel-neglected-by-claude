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
from spoken import AND_DOWN, AND_UP, ARTICLE, CURRENCY, DECIMAL_WORD, DIRECTION, NOT_IN_TEXT, SCALE_VALUE, TENS, UNIT_OF, english, opposite_words, spoken, tokens  # noqa: E402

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


# words whisper spells another way for the same sound (one key per sound)
PLURAL_NUMBER = {"zeros": 0, "zeroes": 0, "ones": 1, "twos": 2, "threes": 3, "fours": 4, "fives": 5, "sixes": 6,
                 "sevens": 7, "eights": 8, "nines": 9, "tens": 10, "twenties": 20, "thirties": 30, "forties": 40,
                 "fifties": 50, "sixties": 60, "seventies": 70, "eighties": 80, "nineties": 90, "hundreds": 100}
# the number a plural number word is the plural of, said with an apostrophe ("two's complement", "one's")
SINGULAR = {"zeros": "zero", "zeroes": "zero", "ones": "one", "twos": "two", "threes": "three", "fours": "four",
            "fives": "five", "sixes": "six", "sevens": "seven", "eights": "eight", "nines": "nine", "tens": "ten"}
SINGULAR_VALUE = {SINGULAR[w]: n for w, n in PLURAL_NUMBER.items() if w in SINGULAR}
SAME_SOUND = {"main": "main", "maine": "main", "mane": "main"}


def unglue(expected, heard):
    """The heard text with each run whisper wrote together split where the line says it as separate words: "LD" for
    "L D", "GDB" for "G D B", "libc" for "lib C", "x8664" for "x 86 64", "0x1149" for "0 x 1 1 4 9". Only a run
    that is exactly two or more of the line's words in a row is split, so nothing but the spacing changes."""
    # (a number written with its thousands mark is one number: "2,500" heard "2500" is not "2 500")
    ews = re.findall(r"[^\W_]+", re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", expected.lower()))

    def split(m):
        low = m.group().lower()
        for i in range(len(ews)):
            acc = ""
            for j in range(i, len(ews)):
                acc += ews[j]
                if not low.startswith(acc):
                    break
                if acc == low and j > i:
                    return " ".join(ews[i:j + 1])
        return m.group()
    return re.sub(r"[^\W_]{2,}", split, heard)


def digits_as_said(expected, heard):
    """The heard text with each number whisper wrote in digits put back in the words the line says it in, when the
    value is one those words can mean: "1,576" for "fifteen hundred and seventy six", "1200" for "twelve hundred",
    "787" for "seven eighty seven" (comparison form spells a digit number one way only, "one thousand five
    hundred..."). Another value is left as heard, to fail as a number."""
    from spoken import SCALE_VALUE, UNIT_VALUE, _run_values
    ws = re.findall(r"[^\W_]+", expected.lower())
    runs, k = [], 0
    while k < len(ws):
        j = k
        # (with one "point" between number words: "two point five thousand" is 2,500 as whisper may write it)
        while j < len(ws) and (ws[j] in UNIT_VALUE or ws[j] in SCALE_VALUE or (
                ws[j] == "and" and j > k and ws[j - 1] in SCALE_VALUE and j + 1 < len(ws) and ws[j + 1] in UNIT_VALUE) or (
                ws[j] == "point" and j > k and ws[j - 1] in UNIT_VALUE and j + 1 < len(ws) and ws[j + 1] in UNIT_VALUE
                and "point" not in ws[k:j])):
            j += 1
        if j - k >= 2:
            run = [w for w in ws[k:j] if w != "and"]
            try:
                vals = {int(v) for v in _run_values(run) if not isinstance(v, str) and v == int(v)}
            except (ValueError, TypeError):
                vals = set()
            vals = {max(vals)} if vals else vals  # the words read in groups: "seven eighty seven" is 787, not 94
            runs.append((vals, " ".join(ws[k:j])))
        k = max(j, k + 1)
    # and a count in digits with its scale said as a word ("2.5 thousand", from "2.5k"): whisper may write 2,500
    from decimal import Decimal
    # (spoken.py writes "2.5k" as "2 point five thousand": a digit, then the decimal in words)
    dig = "|".join(f"{d}" for d in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"))
    for m in re.finditer(rf"(?<![\w.,])(\d+)(?:\.(\d+)|\s+point((?:\s+(?:{dig}))+))?\s+(hundred|thousand|million|billion|trillion)\b",
                         expected.lower()):
        frac = m.group(2) or "".join(str(UNIT_VALUE[w]) for w in (m.group(3) or "").split())
        v = Decimal(m.group(1) + ("." + frac if frac else "")) * SCALE_VALUE[m.group(4)]
        if v == int(v):
            runs.append(({int(v)}, m.group()))
    used = set()

    def back(m):
        v = int(m.group().replace(",", ""))
        for n, (vals, text) in enumerate(runs):
            if n not in used and v in vals:
                used.add(n)
                return text
        return m.group()
    # (not after a currency sign: "US$500" is read with its dollars)
    return re.sub(r"(?<![\w.,$£€¥₹])(?:\d{1,3}(?:,\d{3})+|\d{2,})(?![\w.,]\d)", back, heard)


def compare(expected, heard, lang=None):
    """Word-level diff of two texts in comparison form. Returns (wer, number_errors, diff) where diff lists the
    differing spans that count as 'said X, heard Y' (not one written two ways, such as "set up" and "setup"). A span
    is a number error when a number, sign or comparison word sits in it on either side (spoken.tokens marks them;
    "to" heard as "wanna" is not one, "zero point five" as "zero five" is)."""
    code = str(lang).lower().split("-")[0]
    expected, heard = str(expected), str(heard)
    if code == "ja":  # whisper writes ない as 無い now and then: the same word
        expected, heard = (re.sub(r"無(?=[いく])", "な", s) for s in (expected, heard))
    heard = unglue(expected, heard)
    if english(lang):
        # a prefix respelt for the voice ("ay-cyclic") is the word whisper writes ("acyclic")
        expected = re.sub(r"\ba[yh]?-(?=(?:cyclic|synchronous|synchronously|symmetric)\b)", "a", expected, flags=re.I)
        heard = digits_as_said(expected, heard)
        # a clock time the line leaves as written ("at 9:30"): whisper writes it "9.30"
        for hh, mm in set(re.findall(r"(?<![\d:.])(\d{1,2}):(\d\d)(?![\d:])", expected)):
            heard = re.sub(rf"(?<![\d.:]){hh}\.{mm}(?!\d|\.\d)", f"{hh}:{mm}", heard)
        # a range of money said with its word once ("10 to 20 dollars"): whisper writes "$10 to $20"
        def one_sign(m):
            word = CURRENCY[m.group(1)][0]
            if re.search(rf"\d\s+to\s+\d[\d,.]*\s+{word}s?\b", expected, re.I):
                return f"{m.group(2)} to {m.group(3)} {word}s"
            return m.group()
        heard = re.sub(r"([$£€])(\d[\d,.]*\d|\d)\s+to\s+\1?(\d[\d,.]*\d|\d)(?![\d,.]?\d)", one_sign, heard)
        # "modulo" is said "MAH-joo-low", and whisper, which does not know the word, writes "majulo" or "medullo"
        if re.search(r"\bmodulo\b", expected, re.I):
            # (a word the line says itself is that word: "The medulla ... 5 modulo 3")
            heard = re.sub(r"\bm(?!odules?\b)[aeiou]h?(?:d|dj|dg|j)[aeiouy]{0,2}ll?[aeiou]h?w?\b",
                           lambda m: m.group() if re.search(rf"\b{m.group()}\b", expected, re.I) else "modulo", heard, flags=re.I)
        # a sign whisper adds from context ("We raised 5 million" written "$5 million"): the voice says only the
        # line, so a sign whose word the line never says was not heard
        for sign, (word, _) in CURRENCY.items():
            if sign in heard and not re.search(rf"\b{word}s?\b|{re.escape(sign)}", expected, re.I):
                heard = re.sub(re.escape(sign) + r"(?=\d)", "", heard)
        # a count of a digit said as its plural ("1s and 0s" heard "ones and zeros", "10s of hours" as "tens of")
        # (only a run the line counts with: "The timeout is 30s" heard "thirties" is not a count)
        from spoken import GLUED_S, count_s
        glued = {int(g.group(2)) for g in GLUED_S.finditer(expected) if count_s(expected, g.start(), g.end())}
        if glued:
            # ("2s complement" heard "two's complement": whisper's apostrophe is the same plural, before the word the
            # count has after it; "each one's index" is no count)
            nexts = {m.group(1).lower() for g in GLUED_S.finditer(expected) if count_s(expected, g.start(), g.end())
                     for m in [re.match(r"\s+([A-Za-z]+)", expected[g.end():])] if m}
            # (or at the end of a clause, as the count is: "Flip the 0s." heard "Flip the zero's.")
            ends = any(count_s(expected, g.start(), g.end()) and re.match(r"\s*(?:[.,;:!?)]|$)", expected[g.end():])
                       for g in GLUED_S.finditer(expected))
            heard = re.sub(r"\b(" + "|".join(sorted({SINGULAR.get(w, w) for w in PLURAL_NUMBER})) + r"|\d+)['\u2019]s\b"
                           r"(?=\s+(?:" + ("|".join(map(re.escape, sorted(nexts))) or "(?!)") + r")\b"
                           + (r"|\s*(?:[.,;:!?)]|$)" if ends else "") + ")",
                           lambda m: (f"{int(m.group(1))} plural_s" if m.group(1).isdigit() and int(m.group(1)) in glued else
                                      f"{SINGULAR_VALUE[m.group(1).lower()]} plural_s"
                                      if SINGULAR_VALUE.get(m.group(1).lower()) in glued else m.group()), heard, flags=re.I)
            heard = re.sub(r"\b(" + "|".join(PLURAL_NUMBER) + r")\b",
                           lambda m: f"{PLURAL_NUMBER[m.group(1).lower()]} plural_s" if PLURAL_NUMBER[m.group(1).lower()] in glued
                           else m.group(), heard, flags=re.I)
    # a file name said with its dot ("main dot o", "stdio dot h"): whisper writes main.o, or base.en main.0, whose
    # zero then runs into the next number
    said = " " + " ".join(re.findall(r"[^\W_]+", expected.lower())) + " "

    def dotted(m):
        name, ext = m.group(1), m.group(2)
        for e in (ext.lower(), "o" if ext == "0" else None):
            if e and f" {name.lower()} dot {e} " in said:
                return f"{name} dot {e}"
        return m.group()
    heard = re.sub(r"\b([A-Za-z_]\w*)\.([A-Za-z0-9]{1,4})\b", dotted, heard)
    # "O 2" (gcc's -O2, said "oh two"): base.en writes the letter as a zero, "0-2" or "0-0"
    if re.search(r"(?<![\w.])O\s+(?:zero|\d)\b", expected):
        heard = re.sub(r"(?<![\w.])0-?(?=\d\b)", "O ", heard)
    ta, tb = tokens(expected, lang, chars=True), tokens(heard, lang, chars=True)
    a, b = [w for w, _ in ta], [w for w, _ in tb]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    errs, nums, diff = 0, [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        want, got = " ".join(a[i1:i2]), " ".join(b[j1:j2])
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
        if want.replace(" ", "") == got.replace(" ", "") or (want in SAME_SOUND and SAME_SOUND[want] == SAME_SOUND.get(got)):
            continue
        # "1 hour" heard "an hour", "a hundred" heard "one hundred": one said as the article before a unit or a scale
        # one direction said in two words: "anticlockwise" heard "counterclockwise", "forwards" as "forward"
        if english(lang) and want in DIRECTION and got in DIRECTION and DIRECTION[want] == DIRECTION[got]:
            continue
        # (the "one" alone, not the end of a number: "21 hours" heard "20 an hours" is an error; "On day 2, 1 hour"
        # heard "an hour" is not, so only a tens or a scale word before it joins it)
        joins = lambda tk, k: k > 0 and tk[k - 1][0] in TENS[2:] + sorted(SCALE_VALUE)   # noqa: E731
        if {want, got} in ({"one", "an"}, {"one", "a"}) and i2 < len(a) and j2 < len(b) and a[i2] == b[j2] \
                and (a[i2] in UNIT_OF or a[i2] in SCALE_VALUE) and not joins(ta, i1) and not joins(tb, j1):
            continue
        # and one unit said two ways: "6 ft" heard "6 feet", "5 kg" as "5 kilos", "3 hours" as "3 hour" ("5 seconds"
        # heard as "5 minutes" is still an error)
        # (spoken() says a short unit after a number in full, so a "min" left in the line is a minimum: "The min
        # is 3" heard "The minute is 3" is a slip)
        unit = lambda ws: [UNIT_OF[w][1] if w in UNIT_OF else w for w in ws]  # noqa: E731
        if any(w in UNIT_OF for w in a[i1:i2] + b[j1:j2]) and unit(a[i1:i2]) == unit(b[j1:j2]) \
                and not {"min", "mins"} & set(a[i1:i2]):
            continue
        # a bound said one way and heard another the same way round: "ninety and above" heard "ninety and up"
        # (only right after "<number> and" or "or": "Stop after 5 steps" heard "Stop over 5 steps" is an error)
        if len(a[i1:i2]) == len(b[j1:j2]) == 1 and a[i1] != b[j1] and i1 >= 2 and a[i1 - 1] in ("and", "or") \
                and (ta[i1 - 2][1] or a[i1 - 2][:1].isdigit()) and any(
                a[i1] in d and b[j1] in d for d in (AND_UP, AND_DOWN)):
            continue
        # a decimal said in words and written by whisper in digits: "tres coma ciento cuarenta y uno" heard "3,141"
        # (which whisper's mark makes 3141 here), "cero coma cero cero uno" heard "0,001"
        if not english(lang):
            dec = DECIMAL_WORD.get(str(lang).lower().split("-")[0], set())
            digits = lambda ws: "".join("1" if w in ARTICLE else w for w in ws if w not in dec)  # noqa: E731
            # (only a fraction of three digits, or six: whisper's mark there reads as thousands and is lost; "tres
            # coma cinco" heard "35" is another number)
            frac = lambda ws: digits(ws[next((k for k, w in enumerate(ws) if w in dec), len(ws)) + 1:])  # noqa: E731
            if (dec & set(a[i1:i2] + b[j1:j2])) and digits(a[i1:i2]).isdigit() and digits(a[i1:i2]) == digits(b[j1:j2]) \
                    and len(frac(a[i1:i2])) % 3 == 0 and frac(a[i1:i2]):
                continue
            # and "tres coma cinco" heard "3,5": the mark between the digits is the decimal word
            # (whisper wrote the mark: "2, 5" or "2 5" heard is two numbers, not two point five)
            if op == "delete" and set(a[i1:i2]) <= dec and 0 < i1 and i2 < len(a) and a[i1 - 1][:1].isdigit() \
                    and a[i2][:1].isdigit():
                if 0 < j1 < len(b) and re.search(
                        rf"(?<![\d.,]){re.escape(b[j1 - 1])}[,.]{re.escape(b[j1])}(?![\d])", str(heard)):
                    continue
                hard = True
        errs += max(i2 - i1, j2 - j1)
        diff.append(f"said '{want}', heard '{got}'")
        if hard or soft or opp:
            nums.append(f"'{want}' heard as '{got}'")
    # a 'not' inside a word with no spaces round it (Japanese ない, ません) is lost or gained however the
    # characters around it line up: count it on each side (Chinese 不 and 没 are one character each, marked above)
    if code == "ja":
        x, y = (len(NOT_IN_TEXT[code].findall(str(s))) for s in (expected, heard))
        if x != y:
            nums.append(f"'not' said {x} times, heard {y}")
    return (errs / max(1, len(a))), nums, diff


def hear_film(root, video, tm):
    """Each line cut out of the finished film's sound, heard and held to the same rule as its clip. `lost`: words heard in the
    clip and not in the film (the likely place of an effect that covers one)."""
    import subprocess
    np = pydeps.need("numpy", PINS["numpy"])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=False).stdout
    film = np.frombuffer(raw[: len(raw) // 4 * 4], dtype=np.float32)
    with open(os.path.join(root, "script.json"), encoding="utf-8-sig") as f:
        script = json.load(f)
    lines = {ln["id"]: ln for ln in script["lines"]}
    lang = film_lang(root, script)
    try:
        with open(os.path.join(root, REPORT), encoding="utf-8") as f:
            clips = {r["id"]: r for r in json.load(f)["lines"]}
    except (OSError, ValueError, KeyError, TypeError):
        clips = {}
    model = next((r["model"] for r in clips.values() if r.get("model")), None) or ("base.en" if english(lang) else "small")
    cut = {ln["id"]: film[int(max(0.0, ln["voiceAt"] - 0.1) * 16000): int((ln["voiceAt"] + ln["voiceDur"] + 0.15) * 16000)] for ln in tm["lines"]}
    heard = transcribe_all(cut, model, lang)
    rows = []
    for i, said in heard.items():
        ln = lines.get(i, {})
        wer, nums, diff = compare(spoken(ln.get("say", ""), lang), said, lang)
        words = lambda s: {w for w in re.findall(r"[^\W\d_]{3,}", spoken(str(s), lang).lower())}  # noqa: E731
        lost = sorted((words(clips.get(i, {}).get("heard", "")) & words(spoken(ln.get("say", ""), lang))) - words(said))
        excuse = isinstance(ln.get("speech_ok"), str) and ln["speech_ok"].strip()
        rows.append({"id": i, "heard": said, "wer": round(wer, 3), "number_errors": nums, "lost": lost,
                     "ok": bool(excuse) or (not nums and wer <= MAX_WER)})
    return rows


def transcribe_all(paths, model_name, lang=None):
    """{key: what whisper heard}, for wav files or for sound already read (a 16 kHz mono array)."""
    np = pydeps.need("numpy", PINS["numpy"])
    sf = pydeps.need("soundfile", PINS["soundfile"])
    pydeps.need("faster_whisper", PINS["faster-whisper"])
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    out = {}
    for key, p in paths.items():
        x, sr = sf.read(p, dtype="float32") if isinstance(p, (str, os.PathLike)) else (p, 16000)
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
