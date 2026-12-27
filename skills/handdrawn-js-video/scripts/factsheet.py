#!/usr/bin/env python3
"""factsheet.py: every real-world number in a film is cited, and the citation is checked against a saved page.

A film about the real world (a year, a percentage, a size, a speed) can state a number nobody checked, and the
mistake only shows when a viewer writes in. The fact sheet is one file, factsheet.json, beside script.json:

  {"sources": [{"id": "s1", "title": "...", "url": "https://...", "accessed": "2026-10-23",
                "snapshot": "sources/s1.txt", "sha256": "<of the snapshot file>"}],
   "claims":  [{"line": "h4", "number": "1969", "source": "s1", "quote": "the words on the page that say it"}]}

Commands (all but `fetch` work offline):
  init   script.json                    list the lines that state a real-world number and need a claim
  fetch  --id s1 --url URL [--title T]  save a page as sources/s1.txt (text only) and print its entry; URL may be
                                        an https address or a local file (a local file is
                                        recorded as file://, which `check` refuses as a citation); https needs network
  check  script.json [factsheet.json]   fail unless every such line has a claim, each claim's number is on its
                                        line and in its quote, and each quote is in the saved snapshot
  render script.json [factsheet.json]   write factsheet.md, a one-page table a reviewer can read in a minute

What counts as a real-world number on a line (`cap`): a year (1000 to 2100), a percentage, a number of 1000 or
more, or a number followed by a unit or scale word (ms, years, GB, km, million, ...; seconds and minutes are the film's own pacing, not facts). Small numbers in the film's own
worked example ("2 x 1.5 = 3") are not facts, and only `cap` is read: `say` spells the same numbers as words, and the
script gate fails a cap whose numbers differ from it. A number stated twice on a line needs two claims. A line that states such a number about the film's own example
carries "fact_ok": "<why>" in script.json and is listed, not failed.
"""
import argparse
import datetime
import hashlib
import html
import ipaddress
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from fractions import Fraction

UNITS = ("ms|years?|miles?|mph|kph|tib|meters?|metres?|kilometers?|kilometres?|feet|foot|inch(?:es)?|tons?|tonnes?|people|bytes?|kb|mb|gb|tb|kib|mib|gib|hz|khz|mhz|ghz|m|km|cm|mm|kg|g|mg|"
         "per\\s?cent|percent|degrees?|watts?|volts?|dollars?|bits?|fps|px|thousand|million|billion|trillion|bn|mn|(?-i:AD|BC|CE|BCE)")
GAPS = "\u00a0\u2009\u202f"   # a thin or no-break space groups thousands; a plain one only where a unit follows ("10 000 km")
NUM = r"(?:[1-9]\d{0,2}(?:[ " + GAPS + r"]\d{3})+|\d[\d,]*)(?:\.\d+)?"
SMALL = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                 "eighteen nineteen".split(), range(1, 20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
SCALE = {"thousand": 10**3, "million": 10**6, "mn": 10**6, "billion": 10**9, "bn": 10**9, "trillion": 10**12}
FACT_PATTERNS = [
    ("year", re.compile(r"(?<![\d.,])(1[0-9]{3}|20[0-9]{2}|2100)(?![\d.,]*\d)")),
    ("percent", re.compile(r"(?<![\w.])(" + NUM + r")\s*%")),
    ("large", re.compile(r"(?<![\w.,])((?:\d{1,3}(?:[," + GAPS + r"]\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d{4,})(?:\.\d+)?)(?![\d,]*\d)")),
    ("money", re.compile(r"[$\u20ac\u00a3\u20b9]\s?(" + NUM + r")")),
    ("degrees", re.compile(r"(?<![\w.,])(" + NUM + r")\s?\u00b0")),
    ("unit", re.compile(r"(?<![\w.,])(" + NUM + r")\s*(?:" + UNITS + r")\b", re.I)),
]
ISO = re.compile(r"\d{4}-\d{2}-\d{2}$")


def die(msg):
    """A plain message on stderr and exit 2: the input could not be read or judged (1 means a check failed)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


PRIVATE_SUFFIXES = (".localhost", ".internal", ".local", ".lan", ".invalid", ".test", ".example", ".home.arpa", ".corp")


def public_https(url):
    """True for an https address of a named public host: no IP literal, no localhost or internal-looking name."""
    try:
        u = urllib.parse.urlparse(url)
        host = (u.hostname or "").lower()
    except ValueError:
        return False
    if u.scheme != "https" or not host or host.endswith(".") or "." not in host:
        return False
    labels = host.split(".")
    if not host.isascii() or not re.fullmatch(r"[a-z]{2,63}", labels[-1]):  # shorthand IPs (127.1, 0x7f.1) end in a number
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return host != "localhost" and not host.endswith(PRIVATE_SUFFIXES)


def norm(s):
    s = html.unescape(s or "")
    s = re.sub(r"[‘’]", "'", s)
    s = re.sub(r"[“”]", '"', s)
    s = re.sub(r"[‐-―−]", "-", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def digits(s):
    return re.sub(r"[,\s]", "", s or "")


def number(s):
    """A number as claims and captions are compared: digits without commas, spaces or closing zeros (4.0 is 4), a worded
    one in lower case."""
    if not re.search(r"\d", s or "") or re.search(r"[^\W\d_]", s):
        return norm(s)
    d = digits(s)
    return d.rstrip("0").rstrip(".") if re.fullmatch(r"\d+\.\d+", d) else d


HYPHENS = ("-", "\u2010", "\u2011")
NUMBER_WORDS = {*SMALL, *TENS, *SCALE, "hundred"}


def word_numbers(text):
    """[(start, phrase, value)] of every number written in words, each read whole: "twenty-five million", "one hundred and
    fifty", "one and a half million", "half a million". "a" counts only before "hundred" or a scale word."""
    toks = [(m.start(), m.end(), m.group(0).lower()) for m in re.finditer(r"[^\W\d_]+", text or "")]
    word = lambda k: toks[k][2] if k < len(toks) and (k == 0 or re.fullmatch(r"[\s\u2010\u2011-]+", text[toks[k - 1][1]:toks[k][0]])) else ""  # noqa: E731
    out, i = [], 0
    while i < len(toks):
        w, k, total, now, last = toks[i][2], i, 0, 0, ""
        j = i + 1 if w in ("a", "an") else i
        if (toks[j][2] if j == i else word(j)) in ("half", "quarter"):   # "half a million", "a quarter of a million"
            part = Fraction(1, 2) if toks[j][2] == "half" else Fraction(1, 4)
            j += 1
            j += word(j) == "of"
            j += word(j) in ("a", "an")
            if word(j) in SCALE:
                out.append((toks[i][0], text[toks[i][0]:toks[j][1]], part * SCALE[word(j)]))
                i = j + 1
                continue
        elif j > i and (word(j) == "hundred" or word(j) in SCALE):
            now, k = 1, j
        while k < len(toks):
            w = toks[k][2] if k == i else word(k)
            # "three million five-star reviews": the five belongs to the star
            if last == "scale" and text[toks[k][1]:toks[k][1] + 1] in HYPHENS and word(k + 1) and word(k + 1) not in NUMBER_WORDS:
                break
            if w in SMALL and last in ("", "and", "hundred", "scale") or w in SMALL and SMALL[w] < 10 and last == "tens":
                now, last = now + SMALL[w], "small"
            elif w in TENS and last in ("", "and", "hundred", "scale"):
                now, last = now + TENS[w], "tens"
            elif w == "hundred" and now and last != "hundred":
                now, last = now * 100, "hundred"
            elif w in SCALE and now:
                total, now, last = total + now * SCALE[w], 0, "scale"
            elif w == "and" and last and word(k + 1) == "a" and word(k + 2) == "half":
                now, last, k = now + Fraction(1, 2), "half", k + 2
            elif w == "and" and last in ("hundred", "scale") and (word(k + 1) in SMALL or word(k + 1) in TENS):
                last = "and"
            else:
                break
            k += 1
        if k > i and total + now and last:
            out.append((toks[i][0], text[toks[i][0]:toks[k - 1][1]], Fraction(total + now)))
        i = max(k, i + 1)
    return out


DIGITS = r"\d[\d," + GAPS + r"]*(?:\.\d+)?"
SCALED = re.compile(r"(?<![\w.,])(" + DIGITS + r")[\s-]*(" + "|".join(SCALE) + r")\b", re.I)
SHORT = re.compile(r"(?<![\w.,])(" + DIGITS + r")([kKMB])\b")   # "$50k", "$5M": attached, and "5m" is metres


def amounts(text):
    """{number as number() writes it: its values with the scale word after it}: "3 billion", "three-billion" and "3bn"
    are all 3000000000."""
    out = {}
    for m in [*SCALED.finditer(text or ""), *SHORT.finditer(text or "")]:
        size, scale = m.group(1), m.group(2).lower()
        if len(size) <= 60:
            out.setdefault(number(size), set()).add(Fraction(digits(size)) * (SCALE.get(scale) or {"k": 10**3, "m": 10**6, "b": 10**9}[scale]))
    for _, phrase, value in word_numbers(text):
        out.setdefault(norm(phrase), set()).add(value)
    return out


def last_groups(cap, num):
    """What a number written with plain spaces may be instead: the "2 100" of "Step 2 100 ms" is also a 2 and a 100."""
    out = set()
    for m in re.finditer(r"(?<!\d)[1-9]\d{0,2}(?: \d{3})+(?!\d)(?:\.\d+)?", cap or ""):
        if number(m.group(0)) == num:
            parts = m.group(0).split(" ")
            out |= {number(" ".join(parts[i:])) for i in range(1, len(parts)) if parts[i][0] != "0"}
    return out


def states(text, num, cap=""):
    """Whether text states the number `num` of the caption `cap`: written the same, or the same amount in other words
    ("3 billion" for "three billion", "2,500,000" for "2.5 million")."""
    said, tokens = amounts(text), number_tokens(text)
    if num in tokens or num in said or last_groups(cap, num) & tokens:
        return True
    plain = {Fraction(num)} if re.fullmatch(r"\d{1,30}(?:\.\d{1,30})?", num) else set()
    want = amounts(cap).get(num) or set().union(*amounts(num).values()) or plain
    have = set().union(*said.values(), (Fraction(t) for t in tokens if len(t) <= 30))
    return bool(want & have)


def bare_quote(quote):
    """A quote that is little more than its number says nothing about what the number is. Two words more, or one of six
    letters ("Population: 8,804,190"), or three characters of a language written without spaces, say something."""
    said = re.findall(r"[^\W\d_]{2,}", quote)
    unspaced = re.findall(r"[\u0e00-\u0eff\u3040-\u30ff\u3400-\u9fff]", quote)
    return len(said) < 2 and len(unspaced) < 3 and not any(len(w) >= 6 for w in said if not unspaced)


def fact_numbers(cap):
    """The real-world looking numbers in a caption, as written (without commas), in order. A number stated twice is
    listed twice: each needs its claim."""
    found = {}
    for _, pat in FACT_PATTERNS:
        for m in pat.finditer(cap):
            found.setdefault(m.start(1), number(m.group(1)))
    for at, phrase, value in word_numbers(cap):   # "three billion"; "a million" and "a thousand items" are a film's own round numbers
        if value >= 10**5 and set(norm(phrase).split()) & set(SCALE) and not re.match(r"(?:an?|one)\s+\w+$", phrase, re.I):
            found.setdefault(at, norm(phrase))
    return [found[at] for at in sorted(found)]


def excused(ln, key):
    """Whether the line carries a written reason: at least two different letters or digits, so no blank, invisible
    character or "." stands in for one."""
    why = ln.get(key)
    return isinstance(why, str) and len({c for c in why if c.isalnum()}) >= 2


def load(path, default=None, what="file"):
    """A JSON object, or `default` when the file is absent; exit 2 with a plain message when unreadable."""
    if not os.path.exists(path):
        if default is None:
            die(f"factsheet: {path} does not exist")
        return default
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError) as e:
        die(f"factsheet: cannot read {path}: {e}")
    if not isinstance(d, dict):
        die(f"factsheet: {path} must hold a JSON object")
    return d


def number_tokens(text):
    """Every number written in text, as number() writes it: "2,500" -> 2500, "1,00,000" -> 100000, "19,69" -> 19 and 69;
    "10 000" is 10000, and also the 10 and the 000 it may be."""
    text = text or ""
    one = r"\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)?|\d{1,2}(?:,\d{2})+,\d{3}(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?"
    return {number(t) for t in re.findall(one, text) + re.findall(r"(?<!\d)\d{1,3}(?:[ " + GAPS + r"]\d{3})+(?!\d)(?:\.\d+)?", text)}


def sheet_path(script_path, given=None):
    return given or os.path.join(os.path.dirname(os.path.abspath(script_path)), "factsheet.json")


def line_id(ln):
    i = ln.get("id")
    return i if isinstance(i, str) else repr(i)


def needs(script, waived=None):
    """[(line id, cap, [numbers])] for every line that states a real-world number and is not excused.
    Excused lines are appended to `waived` as (line id, numbers, reason) when a list is given."""
    out = []
    for ln in script.get("lines", []):
        if isinstance(ln, dict) and isinstance(ln.get("cap"), str):
            nums = fact_numbers(ln["cap"])
            if not nums:
                continue
            if excused(ln, "fact_ok"):
                if waived is not None:
                    waived.append((line_id(ln), nums, ln["fact_ok"]))
            else:
                out.append((line_id(ln), ln["cap"], nums))
    return out


def uncited(script, sheet):
    """[(line id, [numbers with no claim])] for the lines that state a real-world number and are not excused."""
    claimed = {}
    for c in claims_of(sheet or {}):
        if isinstance(c, dict) and isinstance(c.get("line"), str):
            claimed.setdefault(c["line"], []).append(number(str(c.get("number", ""))))
    out = []
    for lid, cap, nums in needs(script):
        left, missing = list(claimed.get(lid, [])), []
        for n in nums:
            same = n if n in left else next((c for c in left if c in last_groups(cap, n) or c and c not in nums and states(c, n, cap)), None)
            left.remove(same) if same is not None else missing.append(n)
        if missing:
            out.append((lid, missing))
    return out


def check(script, sheet, base):
    """List of problem strings; empty means the fact sheet holds."""
    return sheet_problems(script, sheet, base) + [
        f"line {lid} states {', '.join(missing)} with no claim: cite it, or add "
        f"\"fact_ok\": \"<why>\" if it is the film's own example" for lid, missing in uncited(script, sheet)]


def sheet_problems(script, sheet, base):
    """What is wrong with the sources and claims that are there (check adds the numbers with no claim)."""
    problems = []
    sheet = sheet or {}
    sources = {}
    srcs, claims = sheet.get("sources", []), sheet.get("claims", [])
    if not isinstance(srcs, list) or not all(isinstance(x, dict) for x in srcs):
        return ["'sources' must be a list of objects"]
    if not isinstance(claims, list) or not all(isinstance(x, dict) for x in claims):
        return ["'claims' must be a list of objects"]
    for s in srcs:
        sid = s.get("id")
        if not isinstance(sid, str) or not sid or sid in sources:
            problems.append(f"source id {sid!r} is missing or repeated")
            continue
        sources[sid] = s
        if not public_https(str(s.get("url", ""))):
            problems.append(f"source {sid}: url must be a public https:// address")
        if not ISO.match(str(s.get("accessed", ""))):
            problems.append(f"source {sid}: 'accessed' must be a date like 2026-10-23")
        if not isinstance(s.get("title"), str) or not s["title"].strip():
            problems.append(f"source {sid}: title is missing")
    text = {}
    for sid, s in sources.items():
        snap = s.get("snapshot")
        if snap is not None and not isinstance(snap, str):
            problems.append(f"source {sid}: snapshot must be a path")
            continue
        if not snap:
            problems.append(f"source {sid}: no snapshot saved (run fetch), so its quotes cannot be checked")
            continue
        if not os.path.normpath(snap).replace("\\", "/").startswith("sources/"):
            problems.append(f"source {sid}: snapshot {snap} must be a file under sources/")
            continue
        p = os.path.join(base, snap)
        try:
            real_snap = os.path.realpath(p)
        except ValueError:
            problems.append(f"source {sid}: snapshot path is not a valid path")
            continue
        if not real_snap.startswith(os.path.realpath(os.path.join(base, "sources")) + os.sep):
            problems.append(f"source {sid}: snapshot {snap} does not resolve to a file under sources/")
            continue
        if not os.path.isfile(p):
            problems.append(f"source {sid}: snapshot {snap} is missing")
            continue
        raw = open(p, "rb").read()
        if not s.get("sha256"):
            problems.append(f"source {sid}: sha256 is missing, so an edit to {snap} would go unseen (run fetch)")
        elif hashlib.sha256(raw).hexdigest() != str(s["sha256"]).lower():
            problems.append(f"source {sid}: snapshot {snap} changed since it was saved (sha256 differs)")
        text[sid] = norm(raw.decode("utf-8", "replace"))
    lines = {ln["id"]: ln for ln in script.get("lines", []) if isinstance(ln, dict) and isinstance(ln.get("id"), str)}
    for c in claims:
        if not all(isinstance(c.get(k), str) for k in ("line", "source")):
            problems.append("a claim needs string 'line' and 'source' fields")
            continue
        lid, num, sid, quote = c.get("line"), number(str(c.get("number", ""))), c.get("source"), str(c.get("quote", ""))
        tag = f"claim on line {lid}"
        if lid not in lines:
            problems.append(f"{tag}: no such line in the script")
            continue
        if sid not in sources:
            problems.append(f"{tag}: source {sid!r} is not in sources")
            continue
        if not num or not states(str(lines[lid].get("cap", "")), num):
            problems.append(f"{tag}: number {c.get('number')!r} is not in the line's caption")
        if not norm(quote):
            problems.append(f"{tag}: quote is empty")
        else:
            if num and not states(quote, num, str(lines[lid].get("cap", ""))):
                problems.append(f"{tag}: the quote does not contain {c.get('number')!r}")
            elif bare_quote(quote):
                problems.append(f"{tag}: the quote is only the number: copy the words round it that say what it is")
            if sid in text and norm(quote) not in text[sid]:
                problems.append(f"{tag}: the quote is not in the saved page for {sid}")
    return problems


def claims_of(sheet):
    return sheet.get("claims") if isinstance(sheet.get("claims"), list) else []


def sources_of(sheet):
    return sheet.get("sources") if isinstance(sheet.get("sources"), list) else []


def cell(v):
    return str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")


def render(script, sheet):
    lines = {ln["id"]: ln for ln in script.get("lines", []) if isinstance(ln, dict) and isinstance(ln.get("id"), str)}
    """The fact sheet as a table; entries of the wrong shape are left out (`check` names them)."""
    src = {s["id"]: s for s in sources_of(sheet) if isinstance(s, dict) and isinstance(s.get("id"), str)}
    meta = script.get("meta") if isinstance(script.get("meta"), dict) else {}
    out = [f"# Fact sheet: {cell(meta.get('title', ''))}", "",
           "| Line | Number | Caption | Source | Quote |", "|---|---|---|---|---|"]
    for c in claims_of(sheet):
        if not isinstance(c, dict) or not isinstance(c.get("source"), str) or not isinstance(c.get("line"), str):
            continue
        s = src.get(c["source"], {})
        cap = lines.get(c.get("line"), {}).get("cap", "")
        out.append(f"| {cell(c.get('line'))} | {cell(c.get('number'))} | {cell(cap)} | "
                   f"[{cell(s.get('title', c.get('source')))}]({cell(s.get('url', ''))}) ({cell(s.get('accessed', ''))}) | "
                   f"\"{cell(c.get('quote', ''))}\" |")
    return "\n".join(out) + "\n"


def page_text(raw):
    s = raw.decode("utf-8", "replace")
    s = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", s)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def safe_target(base, rel):
    """Refuse to write through a symlink or to a path that leaves base."""
    p = os.path.join(base, rel)
    real_base, real_dir = os.path.realpath(base), os.path.realpath(os.path.dirname(p))
    inside = real_dir == real_base or real_dir.startswith(real_base + os.sep)
    if os.path.islink(p) or not inside:
        die(f"factsheet: {rel} is a link or leaves the film folder; refusing to write it")


def write_new(path, data):
    """Write a file beside the target and move it into place, so a hard link to another file is replaced, not emptied."""
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "xb") as f:
        f.write(data)
    os.replace(tmp, path)


def fetch(sid, url, title, out_dir):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", sid or ""):
        die("--id must be 1 to 32 letters, digits, - or _")
    parsed = urllib.parse.urlparse(url)
    try:
        if parsed.scheme == "https":
            req = urllib.request.Request(url, headers={"User-Agent": "kai-mori-factsheet/1"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read(5_000_000)
            shown = url
        elif parsed.scheme in ("", "file"):
            path = parsed.path if parsed.scheme == "file" else url
            raw = open(path, "rb").read()
        else:
            die(f"factsheet: {parsed.scheme}: is not supported; use https:// or a local file")
    except OSError as e:
        die(f"factsheet: cannot fetch {url}: {e}")
    if parsed.scheme != "https":
        shown = "file://" + os.path.abspath(path)  # check refuses it: a citation must be https
    body = page_text(raw).encode("utf-8")
    try:
        os.makedirs(os.path.join(out_dir, "sources"), exist_ok=True)
    except OSError as e:   # a file or a dangling link is in the way
        die(f"factsheet: cannot make the sources folder: {e}")
    rel = os.path.join("sources", sid + ".txt")
    safe_target(out_dir, rel)
    write_new(os.path.join(out_dir, rel), body)
    return {"id": sid, "title": title or sid, "url": shown, "accessed": datetime.date.today().isoformat(),
            "snapshot": rel.replace(os.sep, "/"), "sha256": hashlib.sha256(body).hexdigest()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "check", "render"):
        p = sub.add_parser(name)
        p.add_argument("script")
        if name != "init":
            p.add_argument("sheet", nargs="?")
    f = sub.add_parser("fetch")
    f.add_argument("--id", required=True)
    f.add_argument("--url", required=True)
    f.add_argument("--title")
    f.add_argument("--out", default=".")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        print(json.dumps(fetch(a.id, a.url, a.title, a.out), indent=1))
        return 0
    script = load(a.script, what="script")
    if not isinstance(script.get("lines"), list):
        die(f"factsheet: {a.script} is not a script.json (needs a lines list)")
    if a.cmd == "init":
        waived = []
        rows = needs(script, waived)
        for lid, cap, nums in rows:
            print(f"{lid}: {', '.join(nums)}  <- {cap}")
        for lid, nums, why in waived:
            print(f"waived {lid}: {', '.join(nums)} ({why})")
        print(f"factsheet: {len(rows)} line(s) state a real-world number, {len(waived)} waived")
        return 0
    sp = sheet_path(a.script, a.sheet)
    sheet = load(sp, {})
    base = os.path.dirname(os.path.abspath(sp))
    if a.cmd == "render":
        bad = check(script, sheet, base)
        if any("must be a list" in p for p in bad):
            die("factsheet: " + bad[0])
        out = os.path.join(base, "factsheet.md")
        safe_target(base, "factsheet.md")
        write_new(out, render(script, sheet).encode("utf-8"))
        print(out)
        return 0
    problems = check(script, sheet, base)
    print(f"factsheet: {len(claims_of(sheet))} claim(s), {len(sources_of(sheet))} source(s), "
          f"{len(problems)} problem(s)")
    waived = []
    needs(script, waived)
    for lid, nums, why in waived:
        print(f"  waived line {lid}: {', '.join(nums)} ({why})")
    for p in problems:
        print("  FAIL " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
