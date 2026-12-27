#!/usr/bin/env python3
"""numcheck.py: check the arithmetic a script writes on screen before anything is voiced or rendered.

A film that shows "2 x 1.5 = 4" teaches the wrong thing, and nobody sees it until a person watches the finished
cut. This reads every `cap` in script.json (what the viewer reads), finds each "expression = value" and recomputes
it with exact fractions. Offline, stdlib only, a second to run.

Understood: + - x * × · / ÷ ^ ( ), "N% of M", "-0.5", "1,000", "1 000", "1,00,000", a chain "3 - 1 - 0.5 = 1.5", a
value that is itself an expression ("1 + 1 = 3 - 1"), and one unit or currency carried through ("2 km + 3 km = 5 km",
"$2 x 3 = $6", "2 million + 3 million = 5 million"). "≈" or "~=" allows 2% of the computed value, or the value rounded
to the decimals written. A plain "=" must match exactly when the answer has an exact decimal form ("7/2 = 3.5"; "7/2 =
3" and "3 - 1 - 0.5 = 2" fail); only an endless decimal may be written rounded, with at least one decimal ("1/3 =
0.33" passes, "1/3 = 0" and "2/3 = 1" need ≈). A value that is itself an expression must match exactly, so a running
total ("3 + 4 = 7 x 2 = 14") fails: 3 + 4 is not 7 x 2. A segment that is not pure arithmetic ("x = 3", "f(x) = 2x"),
mixes units, writes a decimal comma ("1,5") or a range ("2020-2025 = 5 years") is skipped and counted, never failed.
Only `cap` is read: `say` is plain words, and the script gate already fails a cap whose numbers differ from it.

A line whose arithmetic is rightly unusual can carry "math_ok": "<why>" in script.json; it is listed, not failed.

Usage:
  python3 numcheck.py script.json [--json]
Exit status 1 when any equation is wrong.
"""
import argparse
import json
import re
import sys
from fractions import Fraction

MINUS = "\u2212\u2013\u2012\u2014-"   # the hyphen last: these go into [character classes], where it would make a range
TIMES = "x*\u00d7\u00b7\u22c5\u2217\u2715\u2716"
DIVIDE = "/\u00f7"
GAP = " \u00a0\u2009\u202f"   # a space that may group thousands ("1 000")
NUM = re.compile(r"[0-9]{1,3}(?:[" + GAP + r"][0-9]{3})+(?![0-9,])(?:\.[0-9]+)?|[0-9][0-9,]*(?:\.[0-9]+)?|\.[0-9]+")
# a comma groups thousands ("1,000") or lakhs ("1,00,000"); anywhere else ("1,5", "1,2") it is not one we can read
GROUPED = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}")
# after an answer: what the arithmetic cannot see ("= 9 of 10", "= 3 (rounded down)")
UNITY = re.compile(r"\s*(?:%|out of\b|of\b|in\b|with\b)|[\s,;(]*rounded\b", re.I)
# what may follow the whole part of a division: "= 3 remainder 1", "= 3. One left over.", "= 3 whole, 1 extra"
REMAINDER = re.compile(r"\b(?:rem(?:ainder|ain|ains|aining)?|r\s?\d+|left|leaving|leaves|over|whole|full|extra|rounded)\b", re.I)
# counting in another base, said in the equation's own clause: "in base 2 we get 1 + 1 = 10", "1 + 1 = 10 (binary)"
_BASE = r"(?:binary|octal|hex(?:adecimal)?|base[\s-]?(?:\d+|two|three|eight|sixteen)|mod(?:ulo)?\s?\d+)\b"
BASE_BEFORE = re.compile(r"\bin\s+" + _BASE + r"[^.:;!?]*$|\bmod(?:ulo)?\s\d+,[^.:;!?]*$", re.I)
BASE_AFTER = re.compile(r"[\s,(]*(?:in\s+)?" + _BASE, re.I)
SCALES = ("thousand", "million", "billion", "trillion", "k", "m", "b", "bn", "mn")
APPROX = re.compile(r"\u2248|~=|=~")
CURRENCY = "$\u20ac\u00a3\u20b9\u00a5"
UNIT = re.compile(r"[" + GAP + r"]?(km|cm|mm|kg|mg|ms|kb|mb|gb|tb|k?hz|mhz|ghz|m|g|k|bn?|mn|mile|met(?:er|re)|feet|foot|inch|"
                  r"ton|hour|minute|second|day|week|month|year|dollar|rupee|euro|pound|point|byte|bit|degree|"
                  r"thousand|million|billion|trillion)(?:s|es)?\b", re.I)
# "2020-2025", written without spaces; years also with ("1939 \u2013 1945")
RANGE = re.compile(r"([0-9]{1,15})[" + MINUS + r"]([0-9]{1,15})|([12][0-9]{3})\s*[" + MINUS + r"]\s*([12][0-9]{3})")
STARTS = "(.+" + MINUS + CURRENCY   # what an expression may begin with, besides a digit
LEAD_WORD = re.compile(r"(?:^|[^\w^+*/=.-])([^\W\d_]{2,})$")
# only these words may stand right before an equation ("So 2 + 2 = 5"): any other may change what it means ("binary 1 + 1
# = 10", "log 8 + 1 = 4", "Row 3 100 + 200 = 300"), so it is skipped
LEAD_WORDS = set("so then now next here first finally again thus hence therefore because since that is are we get have "
                 "gives means makes compute check answer total but yes indeed simply just".split())
MAX_BITS = 4096   # a power bigger than this is no number a caption means: skipped, not computed


class Skip(Exception):
    """The text is not pure arithmetic."""


def die(msg):
    """A plain message on stderr and exit 2: the input could not be read or judged (1 means a check failed)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


def times_x(text, i, out):
    """An "x" is a times sign only between numbers: "2 x 3", "2 x -1", never "2x + 2" or "max"."""
    if not out or out[-1][0] not in ("num", "pct", "unit", ")"):
        return False
    if i == 0 or not text[i - 1].isspace():  # "2x -3" is algebra: a times sign stands apart from its numbers
        return False
    rest = text[i + 1:].lstrip()
    return bool(rest) and (rest[0] in "0123456789(." or (rest[0] in MINUS and rest[1:2] in tuple("0123456789.")))


def tokens(text):
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        m = NUM.match(text, i)
        if m and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            lit = re.sub("[" + GAP + "]", "", m.group(0))
            if "," in lit and not GROUPED.fullmatch(lit.split(".")[0]):
                raise Skip
            out.append(("num", lit))
            i = m.end()
            if i < n and text[i] == "%":
                out.append(("pct", "%"))
                i += 1
                continue
            u = UNIT.match(text, i)
            if u:
                out.append(("unit", u.group(1).lower()))
                i = u.end()
            continue
        if c in CURRENCY and NUM.match(text[i + 1:].lstrip()):
            out.append(("cur", c))
            i += 1
            continue
        if text.startswith("of", i) and out and out[-1][0] == "pct":
            out.append(("of", "of"))
            i += 2
            continue
        if c == "+":
            out.append(("op", "+"))
        elif c in MINUS:
            out.append(("op", "-"))
        elif c in TIMES:
            if c == "x" and not times_x(text, i, out):
                raise Skip
            out.append(("op", "*"))
        elif c in DIVIDE:
            out.append(("op", "/"))
        elif c == "^":
            out.append(("op", "^"))
        elif c in "()":
            out.append((c, c))
        else:
            raise Skip
        i += 1
    return out


def literal(lit):
    """A written number as an exact fraction, plus how many decimals it shows."""
    s = re.sub("[," + GAP + "]", "", lit)
    dec = len(s.split(".")[1]) if "." in s else 0
    return Fraction(s), dec


def same_unit(a, b):
    """The unit of a sum: both sides must carry the same one ("2 km + 3" cannot be added up)."""
    if a != b:
        raise Skip
    return a


class Parser:
    """Recursive descent over tokens(); every step returns (exact value, its unit or None)."""

    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expr(self):
        v, u = self.term()
        while self.peek()[0] == "op" and self.peek()[1] in "+-":
            op = self.take()[1]
            r, ru = self.term()
            v, u = (v + r if op == "+" else v - r), same_unit(u, ru)
        return v, u

    def term(self):
        v, u = self.unary()
        while self.peek()[0] == "op" and self.peek()[1] in "*/":
            op = self.take()[1]
            r, ru = self.unary()
            if op == "*":
                if u and ru:          # km x km is an area
                    raise Skip
                v, u = v * r, u or ru
            else:
                if r == 0:
                    raise ZeroDivisionError
                if ru and ru != u:    # km per hour is a speed
                    raise Skip
                v, u = v / r, None if ru else u
        return v, u

    def unary(self):
        if self.peek() == ("op", "-"):
            self.take()
            v, u = self.unary()
            return -v, u
        if self.peek() == ("op", "+"):
            self.take()
            return self.unary()
        return self.power()

    def power(self):
        base, u = self.atom()
        if self.peek() == ("op", "^"):
            self.take()
            e, eu = self.unary()
            if u or eu or e.denominator != 1 or abs(e) > 64:
                raise Skip
            if max(base.numerator.bit_length(), base.denominator.bit_length()) * abs(e) > MAX_BITS:
                raise Skip
            return base ** int(e), None
        return base, u

    def atom(self):
        kind, val = self.take()
        if kind == "cur":
            v, u = self.atom()
            if u:                     # "$2 million"
                raise Skip
            return v, val
        if kind == "num":
            v, _ = literal(val)
            if self.peek()[0] == "pct":
                self.take()
                v = v / 100
                if self.peek()[0] == "of":
                    self.take()
                    r, u = self.atom()
                    return v * r, u
            elif self.peek()[0] == "unit":
                return v, self.take()[1]
            return v, None
        if kind == "(":
            v = self.expr()
            if self.take()[0] != ")":
                raise Skip
            return v
        raise Skip


def parse_all(text):
    p = Parser(tokens(text))
    try:
        v = p.expr()
    except (RecursionError, ValueError, OverflowError):   # hundreds of nested brackets, a number thousands of digits long
        raise Skip from None
    if max(v[0].numerator.bit_length(), v[0].denominator.bit_length()) > 2 * MAX_BITS:
        raise Skip
    if p.i != len(p.t):
        raise Skip
    return v


def has_operator(text):
    toks = tokens(text)
    nums = sum(1 for k, _ in toks if k == "num")
    return nums >= 2 or any(k in ("pct", "op") for k, _ in toks[1:]) and nums >= 1


def left_value(seg):
    """(text, value, unit) of the longest tail of seg that is pure arithmetic with at least one operator, or None."""
    seg = seg.rstrip()
    for i in range(len(seg)):
        before = seg[:i].rstrip()
        if before and (before[-1].isalnum() or before[-1] in "_.^+*/=(" + MINUS + TIMES + DIVIDE + CURRENCY):
            # a plain word may lead in ("So 2 + 2 = 5"); a digit, a one-letter name or a maths word goes on into the
            # expression ("a 2 x 3", "log 8 + 1 = 4", "half of 8 + 2")
            word = LEAD_WORD.search(before)
            if not word or i == len(before) or word.group(1).lower() not in LEAD_WORDS:
                continue
        if seg[i - 1:i] == "," and seg[i].isdigit():   # the "5" of "1,5"
            continue
        tail = seg[i:].strip()
        if not tail or not (tail[0].isdigit() or tail[0] in STARTS):
            continue
        if before and re.match(r"[\u2012-\u2014-]\s", tail):   # "So \u2014 3 + 2 = 5": a dash after a word is punctuation
            continue
        r = RANGE.fullmatch(tail)
        if r and int(r.group(1) or r.group(3)) < int(r.group(2) or r.group(4)):   # the years 2020-2025, not a subtraction
            return None
        try:
            if not has_operator(tail):
                continue
            return (tail, *parse_all(tail))
        except (Skip, ZeroDivisionError):
            continue
    return None


def right_value(seg):
    """(text, value, unit, decimals-if-a-single-literal, what follows) for the longest arithmetic head of seg, or None."""
    seg = seg.lstrip()
    for j in range(len(seg), 0, -1):
        head = seg[:j].rstrip()
        if not head or not (head[0].isdigit() or head[0] in STARTS):
            continue
        if j < len(seg) and (seg[j - 1].isalnum() and seg[j].isalnum()):
            continue
        if re.match(r"[.,][0-9]", seg[j:]):   # the "3" of "3,5"
            return None
        try:
            v, unit = parse_all(head)
        except (Skip, ZeroDivisionError):
            continue
        lit = re.fullmatch(r"[+" + MINUS + r"]?\s*(" + NUM.pattern + r")(?:" + UNIT.pattern + r")?", re.sub("[" + CURRENCY + r"]\s?", "", head), re.I)
        dec = literal(lit.group(1))[1] if lit else None
        return head, v, unit, dec, seg[j:]
    return None


def whole_part(lv, rv):
    """Whether an equation is a whole-number division answered with its true whole part, and the caption then speaks of
    the rest: "10 / 3 = 3 remainder 1". A wrong whole part, or any other sum, is still compared."""
    m = re.fullmatch(r"\D*?([0-9][0-9,]*)\D*[" + DIVIDE + r"]\D*([0-9][0-9,]*)\D*", lv[0])
    if not m or lv[1].denominator == 1 or rv[1] != lv[1].numerator // lv[1].denominator:
        return False
    return REMAINDER.search(rv[4]) is not None


def equations(cap):
    """Yield (left text, left value, right text, right value, approx) for every checkable "a op b = c"."""
    text = re.sub(r"={2,}", "=", APPROX.sub("\u2248", cap))
    segs = re.split(r"(=|≈)", text)
    for k in range(1, len(segs) - 1, 2):
        sign, before, after = segs[k], segs[k - 1], segs[k + 1]
        lv = None
        if k >= 3:
            # a chain "a = b = c": the whole segment between two signs is b
            try:
                whole = before.strip()
                if whole and (whole[0].isdigit() or whole[0] in STARTS):
                    lv = (whole, *parse_all(whole))
            except (Skip, ZeroDivisionError):
                lv = None
        lv = lv or left_value(before)
        if not lv:
            yield None
            continue
        rv = right_value(after)
        # "= 2.07 million", "= 9 of 10": the arithmetic cannot see the scale word or the "of"; and an answer in another
        # unit ("60 minutes + 60 minutes = 2 hours", or none at all, which algebra like "3m x 2 = 12" looks like)
        if (not rv or UNITY.match(rv[4]) or whole_part(lv, rv)
                or BASE_BEFORE.search(before) or BASE_AFTER.match(rv[4]) or rv[0].rstrip().endswith("%") or (lv[2] and lv[2] != rv[2])
                or (not lv[2] and rv[2] and (rv[2] in SCALES or rv[2] in CURRENCY))):
            yield None
            continue
        yield lv[0], lv[1], rv[0], rv[1], rv[3], sign == "≈"


def check_cap(cap):
    """List of problems and a count of skipped segments for one caption."""
    bad, skipped = [], 0
    for eq in equations(cap):
        if eq is None:
            skipped += 1
            continue
        ltext, lval, rtext, rval, dec, approx = eq
        if approx:
            ok = abs(lval - rval) <= abs(lval) * Fraction(2, 100) or (dec is not None and rounded(lval, dec) == rval)
        elif dec is not None:
            ok = lval == rval or (dec > 0 and not terminating(lval) and rounded(lval, dec) == rval)
        else:
            ok = lval == rval
        if not ok:
            bad.append({"left": ltext, "computes": fmt(lval), "written": rtext.strip(), "approx": approx})
    return bad, skipped


def terminating(v):
    """True when v has an exact decimal form (a quarter, 1.5), false for 1/3 and the like."""
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def rounded(v, dec):
    """v rounded half away from zero to dec decimals, as an exact fraction."""
    scale = 10 ** dec
    n = abs(v) * scale + Fraction(1, 2)
    return (1 if v >= 0 else -1) * Fraction(n.numerator // n.denominator, scale)


def fmt(v):
    if v.denominator == 1 and abs(v) >= 10 ** 30 or abs(v) >= 10 ** 300:
        return f"a {len(str(abs(v.numerator // v.denominator)))}-digit number"
    if v.denominator == 1:
        return str(v.numerator)
    s = f"{float(v):.6f}".rstrip("0").rstrip(".")
    return s if Fraction(s) == v else f"{s}..."


def excused(ln):
    """Whether the line carries a written reason: at least two different letters or digits, so no blank, invisible
    character or "." stands in for one."""
    why = ln.get("math_ok")
    return isinstance(why, str) and len({c for c in why if c.isalnum()}) >= 2


def run(script):
    problems, skipped, checked, waived = [], 0, 0, []
    for ln in script.get("lines", []):
        if not isinstance(ln, dict) or not isinstance(ln.get("cap"), str):
            continue
        bad, sk = check_cap(ln["cap"])
        skipped += sk
        checked += sum(1 for _ in equations(ln["cap"])) - sk
        if bad and excused(ln):
            waived.append({"line": ln.get("id"), "why": ln["math_ok"], "wrong": bad})
        for b in bad if not excused(ln) else []:
            problems.append({"line": ln.get("id"), "cap": ln["cap"], **b})
    return {"checked": checked, "skipped": skipped, "wrong": problems, "waived": waived}


def load_script(path):
    """The script as a dict, or exit 2 with a plain message (never a traceback)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError) as e:
        die(f"numcheck: cannot read {path}: {e}")
    if not isinstance(d, dict) or not isinstance(d.get("lines"), list):
        die(f"numcheck: {path} is not a script.json (an object with a lines list)")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("script")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = run(load_script(a.script))
    if a.json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    else:
        print(f"numcheck: {res['checked']} equations checked, {res['skipped']} skipped, {len(res['wrong'])} wrong")
        for p in res["wrong"]:
            print(f"  FAIL {p['line']}: {p['left']} computes {p['computes']}, caption writes {p['written']}")
        for w in res["waived"]:
            print(f"  waived {w['line']}: {w['why']}")
    return 1 if res["wrong"] else 0


if __name__ == "__main__":
    sys.exit(main())
