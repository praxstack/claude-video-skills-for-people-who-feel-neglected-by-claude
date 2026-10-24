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
worked example ("2 x 1.5 = 3") are not facts. A line that states such a number about the film's own example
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

UNITS = ("ms|years?|miles?|mph|kph|tib|meters?|metres?|kilometers?|kilometres?|feet|foot|inch(?:es)?|tons?|tonnes?|people|bytes?|kb|mb|gb|tb|kib|mib|gib|hz|khz|mhz|ghz|m|km|cm|mm|kg|g|mg|"
         "percent|degrees?|watts?|volts?|dollars?|bits?|fps|px|thousand|million|billion|trillion")
NUM = r"\d[\d,]*(?:\.\d+)?"
FACT_PATTERNS = [
    ("year", re.compile(r"(?<![\d.,])(1[0-9]{3}|20[0-9]{2}|2100)(?![\d.,]*\d)")),
    ("percent", re.compile(r"(?<![\w.])(" + NUM + r")\s*%")),
    ("large", re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d{4,})(?![\d,]*\d)")),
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


def fact_numbers(cap):
    """The real-world looking numbers in a caption, as written (without commas), in order."""
    found = []
    for _, pat in FACT_PATTERNS:
        for m in pat.finditer(cap):
            found.append((m.start(), digits(m.group(1))))
    seen, out = set(), []
    for _, n in sorted(found):
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def excused(ln, key):
    why = ln.get(key)
    return isinstance(why, str) and bool(re.sub(r"[\s\u200b-\u200f\u2060\ufeff]", "", why))


def load(path, default=None, what="file"):
    """A JSON object, or `default` when the file is absent; exit 2 with a plain message when unreadable."""
    if not os.path.exists(path):
        if default is None:
            die(f"factsheet: {path} does not exist")
        return default
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        die(f"factsheet: cannot read {path}: {e}")
    if not isinstance(d, dict):
        die(f"factsheet: {path} must hold a JSON object")
    return d


def number_tokens(text):
    """Every number written in text, without thousands commas: "2,500" -> 2500, "19,69" -> 19 and 69."""
    return {t.replace(",", "") for t in re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", text or "")}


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


def check(script, sheet, base):
    """List of problem strings; empty means the fact sheet holds."""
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
    claimed = {}
    for c in claims:
        if not all(isinstance(c.get(k), str) for k in ("line", "source")):
            problems.append("a claim needs string 'line' and 'source' fields")
            continue
        lid, num, sid, quote = c.get("line"), digits(str(c.get("number", ""))), c.get("source"), str(c.get("quote", ""))
        tag = f"claim on line {lid}"
        if lid not in lines:
            problems.append(f"{tag}: no such line in the script")
            continue
        if sid not in sources:
            problems.append(f"{tag}: source {sid!r} is not in sources")
            continue
        if not num or num not in number_tokens(str(lines[lid].get("cap", ""))):
            problems.append(f"{tag}: number {c.get('number')!r} is not in the line's caption")
        if not norm(quote):
            problems.append(f"{tag}: quote is empty")
        else:
            if num and num not in number_tokens(quote):
                problems.append(f"{tag}: the quote does not contain {c.get('number')!r}")
            if sid in text and norm(quote) not in text[sid]:
                problems.append(f"{tag}: the quote is not in the saved page for {sid}")
        claimed.setdefault(lid, set()).add(num)
    for lid, cap, nums in needs(script):
        missing = [n for n in nums if n not in claimed.get(lid, set())]
        if missing:
            problems.append(f"line {lid} states {', '.join(missing)} with no claim: cite it, or add "
                            f"\"fact_ok\": \"<why>\" if it is the film's own example")
    return problems


def claims_of(sheet):
    return sheet.get("claims") if isinstance(sheet.get("claims"), list) else []


def sources_of(sheet):
    return sheet.get("sources") if isinstance(sheet.get("sources"), list) else []


def cell(v):
    return str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")


def render(script, sheet):
    lines = {ln["id"]: ln for ln in script.get("lines", []) if isinstance(ln, dict) and isinstance(ln.get("id"), str)}
    src = {s.get("id"): s for s in sheet.get("sources", [])}
    meta = script.get("meta") if isinstance(script.get("meta"), dict) else {}
    out = [f"# Fact sheet: {cell(meta.get('title', ''))}", "",
           "| Line | Number | Caption | Source | Quote |", "|---|---|---|---|---|"]
    for c in sheet.get("claims", []):
        s = src.get(c.get("source"), {})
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
    os.makedirs(os.path.join(out_dir, "sources"), exist_ok=True)
    rel = os.path.join("sources", sid + ".txt")
    safe_target(out_dir, rel)
    with open(os.path.join(out_dir, rel), "wb") as f:
        f.write(body)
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
        open(out, "w", encoding="utf-8").write(render(script, sheet))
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
