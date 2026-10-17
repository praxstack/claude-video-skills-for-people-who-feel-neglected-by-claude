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
  spoken("1/3 of x²")      -> "1 over 3 of x squared"

words(text) is the comparison form speechcheck.py and the script gate use: lower case, numbers as words,
no punctuation, so "0.5" and "zero point five" and "Zero point five." are the same three words.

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


# a decimal that is not part of a dotted chain (1.0.0, 192.168.0.1) or a longer word (v1.5 stays "v1.5")
DECIMAL = re.compile(r"(?<![\w.])([-−]?)(\d+)\.(\d+)(?![\d.]\d|\w)")
# a minus written straight onto a number: "-3", "(−2", "= -1"; not a hyphen in "x-1" or "2-3 times"
NEG = re.compile(r"(?:(?<=^)|(?<=[\s(=,\[]))[-−](?=\d)")


def spoken(text):
    """The words the voice engine should read for `text` (see the module docstring)."""
    t = str(text)
    t = re.sub(r"\blog2\s*\(", "log base two of (", t)
    t = re.sub(r"\blog2\b", "log base two", t)
    t = re.sub(r"\bO\(((?:[^()]|\([^()]*\))*)\)", lambda m: "order " + m.group(1), t)  # O(log n), O(n^(k+1))
    t = re.sub(r"(\b[A-Za-z]\w*)\[([^\[\]]+)\]", r"\1 of \2", t)              # a[i] -> a of i
    t = re.sub(r"(?<=[\w)])\s*\.\.(?=\s*[\w(-])(?!\.)", " to ", t)              # 0..7 -> 0 to 7 (an ellipsis stays)
    t = DECIMAL.sub(decimal_words, t)
    t = NEG.sub("minus ", t)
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
    # a slash between numbers or single letters is "over" (1/3, x/y); words with a slash (and/or) keep theirs
    t = re.sub(r"(?<![\w/])(\d+|[A-Za-z]|\))\s*/\s*(\d+|[A-Za-z]\b|\()", r"\1 over \2", t)
    t = re.sub(r"(?<=[\w)])\s*\+\s*(?=[\w(−-])", " plus ", t)
    t = re.sub(r"(?<=[\w)])\s+[-−]\s+(?=[\w(])", " minus ", t)                # a - b, with spaces round it
    t = re.sub(r"(?<=\d)\s*%", " percent", t)
    t = re.sub(r"(?<=\d)\s*°", " degrees", t)
    return re.sub(r"\s+", " ", t).strip()


HOMOPHONE = {"to": "two", "too": "two", "for": "four", "won": "one", "ate": "eight", "oh": "zero", "nought": "zero"}


def words(text):
    """Comparison form: spoken, lower case, every number as words, punctuation gone, homophones of digits folded."""
    t = spoken(text).lower()
    t = re.sub(r"(?<=\d)\s*[-\u2013]\s*(?=\d)", " to ", t)                         # whisper writes "2 to 7" as 2-7
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)                                   # 1,000,000
    t = re.sub(r"\d+", lambda m: " " + (number_words(int(m.group())) if len(m.group()) <= 15
                                        else " ".join(DIGIT[int(c)] for c in m.group())) + " ", t)
    t = t.replace("=", " equals ").replace("-", " ")
    t = re.sub(r"[^\w\s]", " ", t)
    return [HOMOPHONE.get(w, w) for w in t.split()]


NUMBER_WORDS = set(DIGIT + TEENS + TENS[2:] + ["hundred", "thousand", "million", "billion", "trillion", "point",
                                              "minus", "over", "squared", "cubed", "greater", "less", "half", "quarter"])


if __name__ == "__main__":
    for arg in sys.argv[1:] or [sys.stdin.read()]:
        print(spoken(arg))
        print(" ".join(words(arg)))
