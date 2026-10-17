#!/usr/bin/env python3
"""spoken.py: turn a line's `say` into the words a teacher would speak, before any voice engine reads it.

Why: Kokoro (through espeak) reads "0.5." as "zero. five" and drops ">" without a sound, so "y > 0.5" came out
as "y zero point five" and "s > 0" as "s zero". Viewers heard the opposite of the maths on screen. This layer
spells out what the engines are known to garble, so `say` can stay natural ("the bias is -0.5") and the voice
still reads it right. Whatever it cannot place is left alone; speechcheck.py listens to every clip afterwards
and fails the line if the voice said something else.

  spoken("y > 0.5")        -> "y is greater than zero point five"
  spoken("b = -0.5")       -> "b equals minus zero point five"
  spoken("a[1] to a[6]")   -> "a of 1 to a of 6"
  spoken("log2(8) + 1")    -> "log base two of 8 plus 1"
  spoken("(a + b)/2")      -> "(a plus b) over 2"
  spoken("key -> value")   -> "key to value"

It guesses only where it is sure. What it cannot place ("Step 1 - sort", "int *p", "direction -g") it leaves, and
the script gate asks for words. Versions (v1.0.0) and every line in a language other than English (meta.lang) are
left alone: those engines read their own numbers. I/O, A/B and 24/7 are read as names, not division, and an HTML tag
<video> as "video".

tokens(text) / words(text) are the comparison form speechcheck.py, the script gate and QA use: lower case, numbers
as words, no punctuation, so "0.5", "zero point five" and "Zero point five." are the same three words. tokens()
also marks the words a number error is made of (numbers, signs, comparisons, "not"), so a slip on "want to" is a
plain word error while "zero five" for "zero point five" is a number error.

Usage:
  python3 spoken.py "text"            print the spoken form and the comparison words
"""
import re
import sys

DIGIT = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")]

SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙᵢⱼₖ", "0123456789nijk")
SUPER_WORD = {"²": " squared", "³": " cubed", "⁻¹": " inverse", "ⁿ": " to the n", "ᵀ": " transpose"}
# symbol -> words. Order matters: two-character operators before their one-character parts.
SYMBOLS = [
    (">=", " is at least "), ("<=", " is at most "), ("!=", " is not equal to "), ("==", " equals "),
    ("≥", " is at least "), ("≤", " is at most "), ("≠", " is not equal to "), ("≈", " is about "),
    ("→", " to "), ("←", " from "), ("⇒", " so "), ("∞", " infinity "), ("×", " times "), ("÷", " divided by "),
    ("·", " dot "), ("√", " square root of "), ("∑", " the sum of "), ("Σ", " the sum of "), ("∈", " in "),
    ("θ", " theta "), ("λ", " lambda "), ("σ", " sigma "), ("μ", " mu "), ("π", " pi "), ("Δ", " delta "),
    ("∂", " partial "), ("ŷ", " y hat "), ("…", ", "),
]


def number_words(n):
    """A whole number 0 <= n < 10**15 in words: 2026 -> "two thousand twenty six"."""
    if n < 10:
        return DIGIT[n]
    if n < 20:
        return TEENS[n - 10]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + DIGIT[n % 10])
    if n < 1000:
        return DIGIT[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + number_words(n % 100))
    for size, name in SCALES:
        if n >= size:
            head, rest = divmod(n, size)
            return number_words(head) + " " + name + ("" if rest == 0 else " " + number_words(rest))
    return str(n)


def decimal_words(m):
    sign, whole, frac = m.group(1), m.group(2), m.group(3)
    out = ("minus " if sign else "") + (whole if len(whole) <= 15 else " ".join(DIGIT[int(c)] for c in whole))
    if whole == "0":
        out = ("minus " if sign else "") + "zero"
    return f"{out} point {' '.join(DIGIT[int(c)] for c in frac)}"


# a decimal that is not part of a dotted chain (1.0.0, 192.168.0.1), a longer word (v1.5 stays "v1.5") or a price
# ($3.50: engines read currency themselves); a unit may follow it (0.5s, 2.5x)
DECIMAL = re.compile(r"(?<![\w.$£€¥])([-−]?)(\d+)\.(\d+)(?!\.?\d)")
# a minus written straight onto a number: "-3", "(−2", "= -1"; not a hyphen in "x-1" or "2-3 times"
NEG = re.compile(r"(?:(?<=^)|(?<=[\s(=,\[]))[-−](?=\d)")
# a minus written straight onto a letter: "e −s" (the minus sign is only ever maths), "= -x", "(-b", "is -x"; not
# "x-axis". After any other word ("ls -l", "direction -g") it could be a flag or a sign: it is left, and the script
# gate asks for words
NEG_LETTER = re.compile(r"−(?=[A-Za-z(])|(?:(?<=^)|(?<=[(=,\[\s]))-(?=[A-Za-z]\b|\()")
SIGN_AFTER = {"is", "equals", "to", "of", "by", "times", "plus", "minus", "becomes", "be", "gives", "and", "or", "than",
              "at", "was", "are", "returns", "return", "get", "gets"}


def neg_letter(m):
    if m.group(0) == "−":
        return "minus "
    before = m.string[:m.start()]
    if not before.strip() or before.rstrip()[-1] in "(=,[" or before.split()[-1].lower() in SIGN_AFTER:
        return "minus "
    return m.group(0)  # "ls -l", "direction -g": a flag or a sign; left for the script gate to ask


SPACED_DASH = re.compile(r"(?<=\S)\s+[-−]\s+(?=\S)")
# a word after which a spaced dash is prose: "the trick - and it is a good one - is simple"
PROSE_NEXT = set("""and the a an it its it's that this these those which who what when where how but or so then
there here we you they he she is are was were be no not if as of for with to on in at by from just even only
like because maybe usually roughly often always never sometimes also still too very quite""".split())


def operand(tok, nxt=""):
    """A number, one letter, an identifier with a digit or underscore (t2, x_1), a power (x², 2x) or anything
    closed by a bracket (f(x), dp[i]). A lone a, A or I before a word is the article or the pronoun."""
    core = re.sub(r"\^.*$", "", tok).strip("()[],.;:")
    if not core:
        return False
    if core in ("a", "A", "I") and re.fullmatch(r"[A-Za-z]\w*", nxt or ""):
        return False
    return bool(re.fullmatch(r"[-−]?\d+(?:\.\d+)?[A-Za-z]{0,2}|[A-Za-z]|[A-Za-z_]*\d\w*|\w+_\w*|\w*[²³ⁿ]", core)
                or re.search(r"[\w)\]][)\]]$", tok.rstrip(",.;:")) and re.search(r"[(\[]", tok))


OPERATOR = re.compile(r"^(?:[=+*/^<>≤≥%]|==|!=|<=|>=|[-−])$")


def dashes():
    """A spaced dash, read left to right through the line: "minus" between two operands ("t2 - t1", "a - b"), after
    a word before a number ("len - 1") or inside a chain of operators ("mid = low - high", "right - left + 1"); an
    em dash, a pause, before a function word ("p - which holds") or to close a pause the line opened ("3 - not 4 -
    steps"); otherwise it is left as " - ", which the script gate fails (write "minus" or an em dash). It never
    guesses from the rest of the line: a wrong guess is spoken wrong and then heard as said."""
    opened = [0]

    def dash(m):
        t = m.string
        before, after = t[:m.start()].split(), t[m.end():].split()
        left, right = (before or [""])[-1], (after or [""])[0]
        nxt = after[1] if len(after) > 1 else ""
        word = re.sub(r"\W", "", right).lower()
        chain = (len(before) > 1 and OPERATOR.match(before[-2])) or (len(after) > 1 and OPERATOR.match(after[1]))
        ident = lambda w: re.fullmatch(r"\(*[A-Za-z_]\w*[)\]]*", w)  # noqa: E731
        if word in PROSE_NEXT and not operand(right, nxt):
            out = " — "
        elif operand(left) and operand(right, nxt):
            out = " minus "
        elif ident(left) and re.fullmatch(r"\(*\d+(?:\.\d+)?[)\]]*[,.;:]?", right):
            out = " minus "
        elif chain and (ident(left) or operand(left)) and (ident(right) or operand(right, nxt)):
            out = " minus "
        elif opened[0] % 2:
            out = " — "  # the dash that closes a pause
        else:
            return m.group(0)  # undecided: left as " - " for the script gate
        if out == " — ":
            opened[0] += 1
        return out
    return dash


# slashes that are not division
SLASH_WORDS = [(r"\bI/O\b", "I O"), (r"\b[Aa]/[Bb](?=\s+test)", "A B"), (r"\bA/B\b", "A B"), (r"\b24/7\b", "24 7"), (r"\b[nN]/[aA]\b", "N A"),
               (r"\band/or\b", "and or"), (r"\bw/o\b", "without")]
UNIT_PER = re.compile(r"\b(k?m|cm|mm|kg|g|[KMGT]?B|bits?|bytes?|frames?|ops|req|tokens?|words?)\s*/\s*"
                      r"(s|sec|h|hr|min|ms|day)\b")
ARROWS = [("->", " to "), ("=>", " gives "), ("<-", " from ")]


CURRENCY = {"$": ("dollar", "cent"), "£": ("pound", "penny"), "€": ("euro", "cent")}
SCALE = {"k": "thousand", "K": "thousand", "M": "million", "B": "billion", "bn": "billion"}


def money(m):
    """$3.50 -> 3 dollars and 50 cents, £1 -> 1 pound, $0.99 -> 99 cents."""
    unit, sub = CURRENCY[m.group(1)]
    whole, cents = int(m.group(2).replace(",", "")), int(m.group(3) or 0)
    say = lambda n, w, k=None: f"{k or n} {w if n == 1 else ('pence' if w == 'penny' else w + 's')}"  # noqa: E731
    if not cents:
        return say(whole, unit, m.group(2))
    if not whole and cents:
        return say(cents, sub)
    return say(whole, unit) + (f" and {say(cents, sub)}" if cents else "")


def english(lang):
    """The rules here are English words; another language's narration is left to its own engine."""
    return not lang or str(lang).lower().startswith("en")


def spoken(text, lang=None):
    """The words the voice engine should read for `text` (see the module docstring). `lang` is the narration's
    Kokoro language (meta.lang); a non-English line is returned as written."""
    t = str(text)
    if not english(lang):
        return t
    for a, b in SLASH_WORDS:
        t = re.sub(a, b, t)
    t = re.sub(r"#include\s*<([\w./]+)>", r"include \1", t)                     # #include <stdio.h>
    t = re.sub(r"(?<=\w)<(\w+(?:,\s*\w+)*)>", lambda m: " of " + m.group(1).replace(",", " and"), t)  # map<string, int>
    t = re.sub(r"<(/?)([A-Za-z][\w-]*)\s*/?>", r"\2", t)                        # an HTML tag <video> is its name
    t = t.replace("<<", " shifted left by ").replace(">>", " shifted right by ")
    t = re.sub(r"\bis\s*<=", "is at most", t)
    t = re.sub(r"\bis\s*>=", "is at least", t)
    t = re.sub(r"\bis\s*<(?!=)\s*", "is less than ", t)
    t = re.sub(r"\bis\s*>(?!=)\s*", "is greater than ", t)
    t = re.sub(r"([$£€])(\d+(?:\.\d+)?)\s*(k|K|M|B|bn|thousand|million|billion|trillion)\b",           # $5M, $5.5 million
               lambda m: f"{m.group(2)} {SCALE.get(m.group(3), m.group(3))} {CURRENCY[m.group(1)][0]}s", t)
    t = re.sub(r"([$£€])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d\d))?(?![\d,]\d|\.\d)", money, t)               # $3.50, $1,299.99
    for a, b in ARROWS:
        t = t.replace(a, b)
    t = SPACED_DASH.sub(dashes(), t)
    t = re.sub(r"\blog2\s*\(([^()]+)\)", r"log base two of \1", t)
    t = re.sub(r"\blog2\s*\(", "log base two of (", t)
    t = re.sub(r"\blog2\b", "log base two", t)
    t = re.sub(r"\bO\(((?:[^()]|\([^()]*\))*)\)", lambda m: "order " + m.group(1), t)  # O(log n), O(n^(k+1))
    for _ in range(3):                                                          # a[i] -> a of i; dp[i][j] too
        t = re.sub(r"(\b[A-Za-z]\w*|\))\[([^\[\]]+)\]", r"\1 of \2", t)
    t = re.sub(r"(?<![\w.])(\d+|[A-Za-z])\.\.(?=[-−]?\d|[A-Za-z]\b)", r"\1 to ", t)  # 0..7 -> 0 to 7
    t = DECIMAL.sub(lambda m: decimal_words(m) + " ", t)
    t = NEG.sub("minus ", t)
    t = NEG_LETTER.sub(neg_letter, t)
    for a, b in SUPER_WORD.items():
        t = t.replace(a, b)
    t = re.sub(r"\^\(([^()]*)\)", r" to the power \1 ", t)                        # e^(x+1)
    t = re.sub(r"\^2\b", " squared", t)
    t = re.sub(r"\^3\b", " cubed", t)
    t = re.sub(r"\^(\w+)", r" to the power \1", t)
    t = t.translate(SUB)
    for a, b in SYMBOLS:
        t = t.replace(a, b)
    t = re.sub(r"(?<=\S)\s*>\s*(?=\S)", " is greater than ", t)
    t = re.sub(r"(?<=\S)\s*<\s*(?=\S)", " is less than ", t)
    t = UNIT_PER.sub(r"\1 per \2", t)                                           # m/s -> m per s
    # a slash between numbers, single letters or brackets is "over" (1/3, x/y, (a + b)/2); words keep theirs
    t = re.sub(r"(?<![\w/])(\d+|[A-Za-z])\s*/\s*(?=\d|[A-Za-z]\b|\()", r"\1 over ", t)
    t = re.sub(r"\)\s*/\s*(?=[\w(])", ") over ", t)
    t = re.sub(r"(?<=[\w)\]])\s*=\s*(?=[\w(−-])", " equals ", t)
    t = re.sub(r"(?<=[\w)])\s*\+\s*(?=[\w(−-])", " plus ", t)
    # a * b and 2*3 are times; "int *p" and "*p = 5" are C pointers, left for the script gate to ask about
    t = re.sub(r"(?<=[\w)])(?:\*|\s+\*\s+)(?=[\w(−-])", " times ", t)
    # n % 2 and i % width are the remainder; "50 % of people" and 2.5% stay a share
    t = re.sub(r"(?<=[\w)\]])\s*%\s*(?=\d|\(|[A-Za-z]\b|[A-Za-z_]\w*[\d_])", " modulo ", t)
    t = re.sub(r"(?<=\d)\s*%", " percent", t)
    t = re.sub(r"(?<=[A-Za-z_)\]])\s*%\s*(?=[A-Za-z_(])", " modulo ", t)
    t = re.sub(r"(?<=\w)\s*%", " percent", t)
    t = re.sub(r"(?<=\d)\s*°\s*([CFK])\b", r" degrees \1", t)                    # 10°C
    t = re.sub(r"(?<=\d)\s*°", " degrees", t)
    t = re.sub(r"(?:(?<=^)|(?<=[\s(]))!(?=[A-Za-z_(])", "not ", t)                  # !visited ("!=" is gone by now)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", t)


HOMOPHONE = {"to": "two", "too": "two", "for": "four", "won": "one", "ate": "eight", "oh": "zero", "nought": "zero"}
ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}
SCALE_WORDS = {"hundred", "thousand", "million", "billion", "trillion"}
# words whose loss or change alters the maths: a diff touching one is a number error, whatever the WER
NUMBER_WORDS = (set(DIGIT[:1] + DIGIT[2:] + TEENS + TENS[2:]) | SCALE_WORDS
                | {"half", "quarter", "squared", "cubed", "greater", "less", "least", "most", "not", "equal", "equals",
                   "minus", "plus", "times", "percent", "modulo", "power", "positive", "negative", "infinity"})
# words that are maths only next to a number: "zero point five", "1 over 3", "one thousand" (not "key point",
# "move over")
NEAR_NUMBER = {"one", "point", "over"}
# "one" counts things ("one stop", "only one path") unless it stands for a thing: "the one", "each one of these",
# "one of the edges", "no one", "one another"
ONE_NOT_AFTER = {"the", "each", "this", "that", "which", "every", "no", "any", "some", "another", "a", "your", "my",
                 "its", "their", "our", "right", "wrong", "new", "old", "big", "small", "last", "next", "other"}
ONE_NOT_BEFORE = {"of", "another", "day"}
MARK = "ŉ"  # a letter no English text has, tagging words made from digits (they are numbers, whatever they spell)


def ordinal_words(n):
    w = number_words(n).split()
    last = w[-1]
    w[-1] = ORDINAL.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return " ".join(w)


def tokens(text, lang=None):
    """[(word, is_number)] in comparison form: spoken, lower case, every number as words, punctuation gone,
    homophones of digits folded ("to" heard for "2"). is_number marks the words a number error is made of."""
    eng = english(lang)
    t = spoken(text, lang).lower()
    if eng:  # one form for a negation however it is written or heard: isn't = is not, can't = cannot = can not
        t = re.sub(r"\bcan['\u2019]t\b|\bcannot\b", "can not", t)
        t = re.sub(r"\bwon['\u2019]t\b", "will not", t)
        t = re.sub(r"n['\u2019]t\b", " not", t)
        t = re.sub(r"(?<=\d)\s*[-–]\s*(?=\d)", " to ", t)                     # whisper writes "2 to 7" as 2-7
        t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)                               # 1,000,000
        t = re.sub(r"(\d+)(st|nd|rd|th)\b", lambda m: " ".join(MARK + w for w in ordinal_words(int(m.group(1))).split()), t)
        t = re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])", lambda m: f"{m.group(1)} point {' '.join(m.group(2))}", t)
        t = re.sub(r"\d+", lambda m: " " + " ".join(MARK + w for w in (
            number_words(int(m.group())) if len(m.group()) <= 15 else " ".join(DIGIT[int(c)] for c in m.group())
        ).split()) + " ", t)
        t = t.replace("=", " equals ")
    else:
        t = re.sub(r"\d+", lambda m: f" {MARK}{m.group()} ", t)
    t = t.replace("-", " ")
    t = re.sub(r"[^\w\s]", " ", t)
    raw = t.split()
    out = []
    for k, w in enumerate(raw):
        num = w.startswith(MARK)
        w = w.lstrip(MARK)
        if eng:
            nxt = raw[k + 1].lstrip(MARK) if k + 1 < len(raw) else ""
            if w == "a" and nxt in SCALE_WORDS:
                w = "one"                                                       # "a million" is "1 million"
            elif not num:
                w = HOMOPHONE.get(w, w)
            num = num or w in NUMBER_WORDS and raw[k] == w  # a folded homophone ("to") is not a number
        out.append([w, num])
    if eng:  # "point", "over", "one" are numbers when a number stands next to them
        for k, (w, num) in enumerate(out):
            if not num and w in NEAR_NUMBER and any(0 <= j < len(out) and (
                    (out[j][1] and out[j][0] not in NEAR_NUMBER) or (w == "over" and len(out[j][0]) == 1
                                                                     and out[j][0] not in ("a", "i")))
                    for j in (k - 1, k + 1)):
                out[k][1] = True
            elif not num and w == "one" and (k == 0 or out[k - 1][0] not in ONE_NOT_AFTER) and (
                    k + 1 >= len(out) or out[k + 1][0] not in ONE_NOT_BEFORE):
                out[k][1] = True
    return [(w, n) for w, n in out]


def words(text, lang=None):
    """Comparison form (see tokens): the words alone."""
    return [w for w, _ in tokens(text, lang)]


# ---- what a caption must keep from its voice: meaning words and number values (the script gate, vstate.py)
NOT_WORDS = {"not", "no", "never", "neither", "nor", "non"}
LT_WORDS = {"less", "below", "fewer", "under", "smaller", "lower", "beneath"}
GT_WORDS = {"greater", "above", "more", "bigger", "larger", "higher"}
MAX_WORDS = {"max", "maximum", "largest", "biggest", "highest", "most"}
MIN_WORDS = {"min", "minimum", "smallest", "lowest", "least"}
# opposite ends: "x > 5" against "x is at most 5" or "less than 5"; max-heap against min-heap; minus against plus
OPPOSITE = (("lt", "gt"), ("lt", "ge"), ("gt", "le"), ("le", "ge"), ("max", "min"), ("minus", "plus"))
MORE_IDIOM = {"once", "one", "any", "learn", "read", "see"}  # "once more", "one more time", "learn more"


def meaning(text, lang=None):
    """The meaning classes a line carries: not, lt (less than), gt, le (at most), ge (at least), max, min, minus,
    plus. Written however the line likes: "never" and "do not" are both not, "≤", "at most" and "no more than" all
    le, "5 or more" ge, "below" lt."""
    if not english(lang):
        return set()
    ws = words(text, lang)
    out, i = set(), 0
    while i < len(ws):
        w, nxt, nxt2 = ws[i], (ws[i + 1:i + 2] or [""])[0], (ws[i + 2:i + 3] or [""])[0]
        prev = ws[i - 1] if i else ""
        if w == "at" and nxt in ("most", "least"):
            out.add("le" if nxt == "most" else "ge")
            i += 2
            continue
        if w in ("no", "not") and nxt in (GT_WORDS | LT_WORDS) and nxt2 == "than":
            out.add("le" if nxt in GT_WORDS else "ge")                       # no more than 5 = at most 5
            i += 3
            continue
        if w == "or" and nxt in (GT_WORDS | LT_WORDS) and nxt2 != "than":
            out.add("ge" if nxt in GT_WORDS else "le")                       # 5 or more = at least 5
            i += 2
            continue
        if w in NOT_WORDS:
            out.add("not")
        elif w in LT_WORDS:
            out.add("lt")
        elif w in GT_WORDS and not (w == "more" and prev in MORE_IDIOM):
            out.add("gt")
        elif w == "over" and re.fullmatch(r"[a-z]{2,}", prev or "x") and prev not in NUMBER_WORDS | {"one", "point"} \
                and (nxt in NUMBER_WORDS or nxt in DIGIT):
            out.add("gt")                                                    # "values over 10", not "1 over 3"
        elif w in MAX_WORDS:
            out.add("max")
        elif w in MIN_WORDS:
            out.add("min")
        elif w in ("minus", "negative"):
            out.add("minus")
        elif w in ("plus", "positive"):
            out.add("plus")
        i += 1
    return out


UNIT_VALUE = {w: i for i, w in enumerate(DIGIT)} | {w: 10 + i for i, w in enumerate(TEENS)} \
    | {w: 10 * i for i, w in enumerate(TENS) if w}
SCALE_VALUE = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
ORDINAL_VALUE = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
                 "ninth": 9, "tenth": 10}


def _run_values(run):
    """The values a run of number tokens can mean: as counted ("seven hundred eighty seven", "twelve hundred",
    "5 million") and, for a run of plain number words, as read in groups ("seven eighty seven" 787, "twenty ten"
    2010, "ten eighty" 1080)."""
    vals, total, cur, frac, dec = set(), 0.0, 0.0, None, 0
    for tok in run:
        if tok == "point":
            frac, dec = "", 0
            continue
        if frac is not None:
            frac += tok if tok.isdigit() else str(UNIT_VALUE.get(tok, 0))
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            cur += float(tok)
        elif tok in UNIT_VALUE:
            cur += UNIT_VALUE[tok]
        elif tok == "hundred":
            cur = (cur or 1) * 100
        elif tok in SCALE_VALUE:
            total, cur = total + (cur or 1) * SCALE_VALUE[tok], 0.0
    vals.add(total + cur + (float("0." + frac) if frac else 0))
    if all(t in UNIT_VALUE for t in run) and len(run) > 1:
        groups, k = [], 0
        while k < len(run):
            v = UNIT_VALUE[run[k]]
            if v >= 20 and v % 10 == 0 and k + 1 < len(run) and 0 < UNIT_VALUE[run[k + 1]] < 10:
                v, k = v + UNIT_VALUE[run[k + 1]], k + 1
            groups.append(v)
            k += 1
        vals.add(float("".join(str(g) for g in groups)))
    return vals


def numbers(text, lang=None):
    """The numbers a line says, each as the set of values it can mean (see _run_values): "787" and "seven eighty
    seven" share 787, "1200" and "twelve hundred" share 1200, "2nd" and "second" share 2."""
    t = spoken(text, lang).lower()
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r" \1 ", t)
    toks = re.findall(r"\d+(?:\.\d+)?|[a-z]+|[^\s\w]", t)  # punctuation ends a number: "zero, one, one hundred"
    toks = [w[:-3] + "y" if w.endswith("ies") and w[:-3] + "y" in UNIT_VALUE else w for w in toks]  # the nineties
    if not english(lang):
        return [{float(x)} for x in toks if x[0].isdigit()]
    out, run = [], []
    numeric = lambda k: (toks[k][0].isdigit() or toks[k] in UNIT_VALUE or toks[k] in SCALE_VALUE  # noqa: E731
                         or (toks[k] == "point" and run) or (toks[k] == "a" and k + 1 < len(toks) and toks[k + 1] in SCALE_VALUE))
    for k, tok in enumerate(toks):
        prev, nxt = (toks[k - 1] if k else ""), (toks[k + 1] if k + 1 < len(toks) else "")
        if tok == "one" and not run and (prev in ONE_NOT_AFTER or nxt in ONE_NOT_BEFORE):
            tok = "_"                                                        # "the one", "one of these": a thing
        if tok != "_" and numeric(k):
            run.append("one" if tok == "a" else tok)
            continue
        if run:
            out.append(_run_values(run))
            run = []
        if tok in ORDINAL_VALUE and not (tok == "second" and prev and (prev[0].isdigit() or prev in UNIT_VALUE)):
            out.append({float(ORDINAL_VALUE[tok])})
    if run:
        out.append(_run_values(run))
    return out


def contradiction(cap, say, lang=None):
    """(what the caption has, what the voice has) when a caption says the opposite of its voice: one side has a
    'not' the other lacks, the two take opposite ends of a comparison, or each shows a number the other does not
    say. None when they agree. Leaving something out is not a contradiction (the agreement ratio judges that)."""
    a, b = meaning(cap, lang), meaning(say, lang)
    mine, theirs = set(), set()
    if ("not" in a) != ("not" in b):
        (mine if "not" in a else theirs).add("not")
    for x, y in OPPOSITE:
        if (x in a and y in b and x not in b) or (y in a and x in b and y not in b):
            mine |= a & {x, y}
            theirs |= b & {x, y}
    na, nb = numbers(cap, lang), numbers(say, lang)
    lone_a = [v for v in na if not any(v & w for w in nb)]
    lone_b = [v for v in nb if not any(v & w for w in na)]
    if lone_a and lone_b:
        show = lambda v: "/".join(f"{x:,.0f}" if x == int(x) else f"{x:g}" for x in sorted(v))  # noqa: E731
        mine |= {show(v) for v in lone_a}
        theirs |= {show(v) for v in lone_b}
    return (sorted(mine), sorted(theirs)) if mine or theirs else None


if __name__ == "__main__":
    for arg in sys.argv[1:] or [sys.stdin.read()]:
        print(spoken(arg))
        print(" ".join(words(arg)))
