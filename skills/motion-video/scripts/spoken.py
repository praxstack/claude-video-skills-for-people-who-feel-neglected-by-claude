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

What it leaves alone: a dash in prose ("the trick - and it is a good one - is"), versions (v1.0.0), prices ($3.50)
and every line in a language other than English (meta.lang): those engines read their own numbers. I/O, A/B and
24/7 are read as names, not division, and an HTML tag <video> as "video". A "/", "<" or ">" still left over fails the script gate.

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
# a minus written straight onto a letter: "e −s" (the minus sign is only ever maths), "= -x", "(-b"; not "x-axis"
# and not a command-line flag ("ls -l", "grep -r")
NEG_LETTER = re.compile(r"−(?=[A-Za-z(])|(?:(?<=^)|(?<=[(=,\[])|(?<=[(=,\[]\s))-(?=[A-Za-z]\b|\()")
SPACED_DASH = re.compile(r"(?<=\S)\s+[-−]\s+(?=\S)")
# a word after which a spaced dash is prose: "the trick - and it is a good one - is simple"
PROSE_NEXT = set("""and the a an it its it's that this these those which who what when where how but or so then
there here we you i they he she is are was were be no not if as of for with to on in at by from just even only
like because maybe""".split())
# a left operand that makes a spaced dash maths: a number, one letter, a bracket, a power, an identifier with a digit
OPERAND = re.compile(r"\(*(?:\d+(?:\.\d+)?|[A-Za-z]|[A-Za-z_]*\d\w*|\w+_\w*|[\w()\[\]]*[)\]²³ⁿ])")
MATHY = re.compile(r"[=+*/^²³<>≤≥]|\b[A-Za-z]\(")


def dash(m):
    """A spaced dash: "minus" between operands or in a line with maths in it, an em dash (a pause) in prose."""
    t = m.string
    left = t[:m.start()].split()[-1] if t[:m.start()].split() else ""
    right = t[m.end():].split()[0] if t[m.end():].split() else ""
    word = re.sub(r"\W", "", right).lower()
    pronoun = len(left) == 1 and left in "aAI" and re.fullmatch(r"[a-z]{2,}\W*", right)  # "only I - can", "a - well"
    if OPERAND.fullmatch(left) and not pronoun:
        return " minus "
    if word in PROSE_NEXT or pronoun:
        return " — "
    if re.match(r"[-−]?\d|\(|[A-Za-z]\b", right) or MATHY.search(t):
        return " minus "
    return m.group(0)  # undecided: left as " - ", which the script gate fails ("write 'minus' or an em dash")
# slashes that are not division
SLASH_WORDS = [(r"\bI/O\b", "I O"), (r"\b[Aa]/[Bb](?=\s+test)", "A B"), (r"\bA/B\b", "A B"), (r"\b24/7\b", "24 7"), (r"\b[nN]/[aA]\b", "N A"),
               (r"\band/or\b", "and or"), (r"\bw/o\b", "without")]
UNIT_PER = re.compile(r"\b(k?m|cm|mm|kg|g|[KMGT]?B|bits?|bytes?|frames?|ops|req|tokens?|words?)\s*/\s*"
                      r"(s|sec|h|hr|min|ms|day)\b")
ARROWS = [("->", " to "), ("=>", " gives "), ("<-", " from ")]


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
    t = re.sub(r"(?<=\w)<(\w+)>", r" of \1", t)                                 # vector<int> -> vector of int
    t = re.sub(r"<(/?)([A-Za-z][\w-]*)\s*/?>", r"\2", t)                        # an HTML tag <video> is its name
    t = t.replace("<<", " shifted left by ").replace(">>", " shifted right by ")
    t = re.sub(r"\bis\s*<=", "is at most", t)
    t = re.sub(r"\bis\s*>=", "is at least", t)
    t = re.sub(r"\bis\s*<(?!=)", "is less than", t)
    t = re.sub(r"\bis\s*>(?!=)", "is greater than", t)
    t = re.sub(r"\$(\d+)\.(\d\d)\b", r"\1 dollars and \2 cents", t)               # prices, said as a person says them
    t = re.sub(r"£(\d+)\.(\d\d)\b", r"\1 pounds \2", t)
    t = re.sub(r"€(\d+)\.(\d\d)\b", r"\1 euros \2", t)
    t = re.sub(r"\$(\d+)\b", r"\1 dollars", t)
    for a, b in ARROWS:
        t = t.replace(a, b)
    t = re.sub(r"\blog2\s*\(([^()]+)\)", r"log base two of \1", t)
    t = re.sub(r"\blog2\s*\(", "log base two of (", t)
    t = re.sub(r"\blog2\b", "log base two", t)
    t = re.sub(r"\bO\(((?:[^()]|\([^()]*\))*)\)", lambda m: "order " + m.group(1), t)  # O(log n), O(n^(k+1))
    for _ in range(3):                                                          # a[i] -> a of i; dp[i][j] too
        t = re.sub(r"(\b[A-Za-z]\w*|\))\[([^\[\]]+)\]", r"\1 of \2", t)
    t = re.sub(r"(?<![\w.])(\d+|[A-Za-z])\.\.(?=[-−]?\d|[A-Za-z]\b)", r"\1 to ", t)  # 0..7 -> 0 to 7
    t = SPACED_DASH.sub(dash, t)
    t = DECIMAL.sub(lambda m: decimal_words(m) + " ", t)
    t = NEG.sub("minus ", t)
    t = NEG_LETTER.sub("minus ", t)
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
    t = re.sub(r"(?<=[\w)])\s*\*\s*(?=[\w(−-])", " times ", t)
    t = re.sub(r"(?<=\w)\s*%", " percent", t)
    t = re.sub(r"(?<=\d)\s*°", " degrees", t)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", t)


HOMOPHONE = {"to": "two", "too": "two", "for": "four", "won": "one", "ate": "eight", "oh": "zero", "nought": "zero"}
ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}
SCALE_WORDS = {"hundred", "thousand", "million", "billion", "trillion"}
# words whose loss or change alters the maths: a diff touching one is a number error, whatever the WER
NUMBER_WORDS = (set(DIGIT[:1] + DIGIT[2:] + TEENS + TENS[2:]) | SCALE_WORDS
                | {"half", "quarter", "squared", "cubed", "greater", "less", "least", "most", "not", "equal", "equals",
                   "minus", "plus", "times", "percent", "power", "positive", "negative", "infinity"})
# words that are maths only next to a number: "zero point five", "1 over 3", "one thousand" (not "key point",
# "move over", "each one of these")
NEAR_NUMBER = {"one", "point", "over"}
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
    return [(w, n) for w, n in out]


def words(text, lang=None):
    """Comparison form (see tokens): the words alone."""
    return [w for w, _ in tokens(text, lang)]


if __name__ == "__main__":
    for arg in sys.argv[1:] or [sys.stdin.read()]:
        print(spoken(arg))
        print(" ".join(words(arg)))
