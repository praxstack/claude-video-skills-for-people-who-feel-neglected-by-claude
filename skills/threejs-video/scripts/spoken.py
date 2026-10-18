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
import bisect
import re
import collections
import difflib
import sys
import unicodedata

DIGIT = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")]

SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙᵢⱼₖ", "0123456789nijk")
SUPER_WORD = {"²": " squared", "³": " cubed", "⁻¹": " inverse", "ⁿ": " to the n", "ᵀ": " transpose"}
# symbol -> words. Order matters: two-character operators before their one-character parts.
SYMBOLS = [
    ("&&", " and "), ("||", " or "), (" & ", " and "), ("!==", " is not equal to "), ("===", " equals "),
    (">=", " is at least "), ("<=", " is at most "), ("!=", " is not equal to "), ("==", " equals "),
    ("≥", " is at least "), ("≤", " is at most "), ("≠", " is not equal to "), ("≈", " is about "),
    ("→", " to "), ("←", " from "), ("⇒", " so "), ("∞", " infinity "), ("×", " times "), ("÷", " divided by "),
    ("·", " dot "), ("√", " square root of "), ("∑", " the sum of "), ("Σ", " the sum of "), ("∈", " in "),
    ("θ", " theta "), ("λ", " lambda "), ("σ", " sigma "), ("μ", " mu "), ("π", " pi "), ("Δ", " delta "),
    ("∂", " partial "), ("ŷ", " y hat "), ("…", ", "), ("±", " plus or minus "), ("∓", " minus or plus "),
    ("∪", " union "), ("∩", " intersect "), ("⊆", " is a subset of "), ("⊇", " is a superset of "),
    ("⊂", " is a proper subset of "), ("⊃", " is a proper superset of "),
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
# a decimal written without its zero: ".5" is "point five"
LEAD_DECIMAL = re.compile(r"(?:(?<=^)|(?<=[\s(=,\[]))([-−]?)\.(\d+)\b(?!\.\d)")
# a minus written straight onto a number: "-3", "(−2", "= -1"; not a hyphen in "x-1" or "2-3 times"
NEG = re.compile(r"(?:(?<=^)|(?<=[\s(=,\[]))[-−](?=\d)")
# a minus written straight onto a letter: "e −s" (the minus sign is only ever maths), "= -x", "(-b", "times -x";
# not "x-axis". At the start of a line or after a word ("-a shows hidden files", "ls -l", "direction -g") it could be
# a flag or a sign: it is left, and the script gate asks for words
NEG_LETTER = re.compile(r"−(?=[^\W\d_]|\()|(?:(?<=^)|(?<=[(=,\[\s]))-(?=[^\W\d_]\b|\()")
SIGN_AFTER = {"equals", "times", "plus", "minus", "than", "by", "over"}


def neg_letter(m):
    if m.group(0) == "−":
        return " minus "  # spaced on both sides: "x−y" is "x minus y"
    before = m.string[:m.start()]
    if before.strip() and (before.rstrip()[-1] in "(=,[*+/" or before.split()[-1].lower() in SIGN_AFTER):
        return "minus "
    return m.group(0)  # "ls -l", "direction -g": a flag or a sign; left for the script gate to ask


SPACED_DASH = re.compile(r"(?<=\S)\s+[-−]\s+(?=\S)")
# a word after which a spaced dash is prose: "the trick - and it is a good one - is simple"
PROSE_NEXT = set("""and the a an it its it's that this these those which who what when where how but or so then
there here we you they he she is are was were be no not if as of for with to on in at by from just even only
like because maybe usually roughly often always never sometimes also still too very quite""".split())


def atom(tok):
    """A maths atom on one side of a dash: a lowercase letter (x, n), an identifier with a digit or underscore
    (t2, x_1), a power (x²) or something closed by a bracket (f(x), dp[i]). Inside a bracket only what follows
    the last opening one counts ("f(n" is n). Plain words, capitals and a number with a unit are not: "answer - 42",
    "Q1 - Q2", "A - B", "2x - 3x", "5s - 10s"."""
    tok = tok.rstrip(",.;:")
    if re.search(r"[)\]]$", tok) and re.search(r"[(\[]", tok):
        return True
    core = re.sub(r"\^.*$", "", re.split(r"[(\[]", tok)[-1]).rstrip(")]")
    return bool(re.fullmatch(r"[a-z]|[a-z_]+\d\w*|[a-z]\w*_\w*|\d*[a-z]?[²³ⁿ]|[^\W\d_A-Z]", core))


def number(tok):
    core = re.split(r"[(\[]", tok.rstrip(",.;:"))[-1].rstrip(")]")
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", core))


OPERATOR = re.compile(r"^(?:[=+*/^<>≤≥%]|==|!=|<=|>=|[-−])$")  # symbols only: "2 - 3 times a week" is a range


UNIT_SAID = {"second", "seconds", "millisecond", "milliseconds", "minute", "minutes", "hour", "hours", "foot", "feet",
             "yard", "yards", "mile", "miles", "s", "ms", "min", "h", "ft", "yd", "mi", "kg", "km", "cm", "mm", "m", "g"}


def dash(m):
    """A spaced dash. "minus" between a maths atom and an atom, a number or a term ("x - 1", "t2 - t1",
    "dp[i] - dp[j]", "f(n - 1)", "x² - 2x", "5 - x"), or between names in a written formula ("mid = low - high",
    "right - left + 1", "n = len - 1"); an em dash, a pause, before a function word ("p - which holds", "3 - not 4").
    Anything else ("18 - 25", "2 - 3 times", "Step 1 - sort", "answer - 42", "lr = 0.01 - small") is left as " - ",
    which the script gate fails: write "minus", "to" or an em dash. It never guesses from the rest of the line,
    because a wrong guess is spoken wrong and then heard as said."""
    t = m.string
    before, after = t[:m.start()].split(), t[m.end():].split()
    left, right = (before or [""])[-1], (after or [""])[0]
    nxt = after[1] if len(after) > 1 else ""
    word = re.sub(r"\W", "", right).lower()
    if word in PROSE_NEXT and len(word) > 1:
        return " — "
    if word == "a" and nxt and not OPERATOR.match(nxt):  # "Part 2 - a quick recap"; "n - a power of two" is left
        return m.group(0) if atom(left) else " — "
    term = lambda w: atom(w) or number(w) or bool(re.fullmatch(r"\d+[a-z]", w.rstrip(",.;:)]")))  # noqa: E731
    lead = len(before) > 1 and OPERATOR.match(before[-2])
    if atom(left) and term(right) and not (left == "a" and not lead):
        return " minus "
    if number(left) and atom(right):
        return " minus "
    said_unit = lambda w: w.rstrip(",.;:") in UNIT_SAID  # noqa: E731
    # "10 seconds - 3 seconds = 7 seconds" (with its result: "5 ms - 10 ms" alone is a range, for the gate)
    if said_unit(left) and len(before) > 1 and number(before[-2]) and number(right) and said_unit(nxt) \
            and len(after) > 2 and OPERATOR.match(after[2]):
        return " minus "
    if number(left) and number(right) and nxt and OPERATOR.match(nxt) and not lead:
        return " minus "                                                     # 5 - 3 = 2 ("x = 18 - 25" is left)
    name = lambda w: bool(re.fullmatch(r"\(*[a-z_]\w*[)\]]*[,.;:]?", w))  # noqa: E731
    ends = not nxt or OPERATOR.match(nxt) or bool(re.search(r"[,.;:)\]]$", right))
    if (lead or (nxt and OPERATOR.match(nxt))) and name(left) and (name(right) or number(right)) and ends:
        return " minus "
    return m.group(0)  # undecided: left as " - " for the script gate


# slashes that are not division
SLASH_WORDS = [(r"\bI/O\b", "I O"), (r"\b[Aa]/[Bb](?=\s+test)", "A B"), (r"\bA/B\b", "A B"), (r"\b24/7\b", "24 7"), (r"\b[nN]/[aA]\b", "N A"),
               (r"\band/or\b", "and or"), (r"\bw/o\b", "without"), (r"\b50/50\b", "fifty fifty"),
               (r"\b80/20\b", "eighty twenty")]
UNIT_PER = re.compile(r"\b(k?m|cm|mm|kg|g|[KMGT]?B|bits?|bytes?|frames?|ops|req|tokens?|words?)\s*/\s*"
                      r"(s|sec|h|hr|min|ms|day)\b")
INDEX_NAMES = {"idx", "index", "len", "length", "size", "count", "cnt", "mid", "hi", "lo", "high", "low", "end", "start",
               "pos", "cur", "curr", "num", "total", "depth", "level", "offset", "step", "row", "col", "left", "right",
               "head", "tail", "top", "bottom", "width", "height", "n", "m", "k"}
MATH_NAMES = {"sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh", "tanh", "arcsin", "arccos", "arctan", "log", "exp"}
ARROWS = [("->", " to "), ("=>", " gives "), ("<-", " from ")]


CURRENCY = {"$": ("dollar", "cent"), "£": ("pound", "penny"), "€": ("euro", "cent"), "¥": ("yen", None)}  # ¥ read as yen; a letter before the sign (CN¥, US$) is left for the gate
PLURAL = {"penny": "pence", "yen": "yen", "sen": "sen"}
SCALE = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "b": "billion", "B": "billion",
         "bn": "billion"}


def plural(w):
    return PLURAL.get(w, w + "s")


def money(m):
    """$3.50 -> 3 dollars and 50 cents, £1 -> 1 pound, $0.99 -> 99 cents."""
    unit, sub = CURRENCY[m.group(1)]
    whole, cents = int(m.group(2).replace(",", "")), int(m.group(3) or 0)
    say = lambda n, w, k=None: f"{k or n} {w if n == 1 else plural(w)}"  # noqa: E731
    if not sub and cents:
        return m.group()  # ¥3.50: yen have no hundredths in use; left for the gate
    if not cents:
        return say(whole, unit, m.group(2))
    if not whole and cents:
        return say(cents, sub)
    return say(whole, unit) + (f" and {say(cents, sub)}" if cents else "")


def voice_lang(voice):
    """The language a named voice speaks, in Kokoro's codes ("es", "fr-fr", "pt-br", "cmn", ...), or None for English
    or a name that says none: Edge's "es-ES-ElviraNeural", Piper's "es_ES-davefx-medium", Kokoro's "ef_dora". A voice
    in another language reads `say` its own way, so English number words ("greater than") must not be put in."""
    v = str(voice or "")
    m = re.fullmatch(r"([a-z]{2,3})[-_](?:[A-Z]{2}|[A-Z][a-z]{3})[-_].+", v)   # (not a name like "my_new_voice")
    if m:
        code = m.group(1).lower()
        return None if code == "en" else {"fr": "fr-fr", "pt": "pt-br", "zh": "cmn"}.get(code, code)
    m = re.fullmatch(r"([a-z])[fm]_[a-z]+", v)
    if m:
        return {"e": "es", "f": "fr-fr", "h": "hi", "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}.get(m.group(1))
    return None


def english(lang):
    """The rules here are English words; another language's narration is left to its own engine."""
    return not lang or str(lang).lower().startswith("en")


LONE_MINUS = re.compile(r"(?:(?<=\s)|^)\u2212(?=\s*(?:$|[.,;:!?)])|\s+(?:or|and|o|y|ou|et|e|to|key|button|sign)\b)"  # "Press − to zoom out"
                        r"|(?<=\bor )-(?=\s*(?:$|[.,;:!?)]))|(?<=\band )-(?=\s*(?:$|[.,;:!?)]))")  # "+ or −": the sign itself


# a unit after a number, short or in full (spoken's unit pass)
UNIT_WORDS = (r"s|sec|secs|ms|min|mins|h|hr|hrs|ft|yd|yds|mi|kg|g|km|m|cm|mm|mb|gb|kb|tb|seconds?|milliseconds?|minutes?|"
              r"hours?|days?|weeks?|months?|years?|feet|foot|yards?|miles?|metres?|meters?|grams?|kilos?|bytes?|bits?")
# what "3 min" counts when it is a minimum, not minutes: "the 3 min values"
MIN_NOUN = r"values?|elements?|items?|nodes?|entries|entry|numbers?|keys?|costs?|scores?|distances?|weights?|heaps?"
# words of a sentence about a day, where "1/3" may be a date
# the words a short range ("3-5") sits after or before: what it counts or spans
_COUNTED = ("indices indexes index pages page rows row columns column cols lines line items elements cells steps levels "
            "ages years days weeks months hours minutes mins seconds secs chapters chapter sections section slots "
            "positions values numbers nodes bits bytes digits characters chars letters words players people users "
            "terms rounds epochs layers samples tests cases slides frames lessons iterations entries keys runs passes "
            "points questions problems tries attempts times percent pct sizes grades scores games sets reps nights "
            "weeks hrs ms min h s km m cm mm kg g mb gb kb tb ft feet miles meters metres inches lbs").split()
RANGE_BEFORE = {w for w in _COUNTED if len(w) > 1} | {"intervals", "interval", "from", "between", "ranging", "range", "ranges", "about", "around", "roughly",
                                "approximately", "nearly", "typically", "usually", "often", "every", "aged", "age",
                                "takes", "take", "lasts", "last", "within"}
# (a counted noun before it wins over a structure after it, "Chapters 3-5 cover trees"; a spanning word does not,
# "Every 2-3 tree", "From 2-3 trees")
RANGE_COUNTED = {w for w in _COUNTED if len(w) > 1} | {"intervals", "interval"}
RANGE_AFTER = set(_COUNTED) | {"%", "year", "day", "week", "month", "hour", "minute", "second", "step", "item",
                               "element", "node", "person", "time", "level", "round"}
# a verb a sum is the subject of ("3-7 gives negative 4"): not a counted noun after a range
RESULT_VERBS = {"gives", "equals", "makes", "yields", "becomes", "means", "leaves", "returns", "is", "produces", "results",
                "comes", "goes", "gets", "evaluates", "reduces", "simplifies", "outputs", "prints"}
# a structure named by a range of counts: "a 2-3 tree", "2-3-4 trees", "the 0-1 knapsack"
RANGE_NAME = {"tree", "trees", "heap", "heaps", "knapsack", "knapsacks", "bfs", "split", "splits"}
# a fraction that may be a date ("The deadline is 1/3": the 1st of March, or January the 3rd): in a sentence that
# names a day ("deadline", "tomorrow", a month or a weekday), or right after "on", "due" or "starting". A
# sentence that only has "on", "from" or "may" elsewhere ("The probability on each roll is 1/6") is about a fraction,
# and so is one with "today" ("Today 1/3 of users churn"). After "until" or "since" it is a date only where it ends
# its clause ("kept until 1/5.", but "Wait until 1/3 remains")
DATE_CONTEXT = re.compile(r"\b(?:deadlines?|dated?|dates|birthdays?|calendar|appointments?|holidays?|tomorrow|"
                          r"yesterday|january|february|march|april|june|july|august|september|october|november|"
                          r"december|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
                          r"\b(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b\.?", re.I)
DATE_CONTEXT_CASE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b")
SHARE_WORDS = re.compile(r"\b(?:halv\w*|shrink\w*|shrank|drain\w*|fraction\w*|remain\w*|divid\w*|probabilit\w*)\b",
                         re.I)   # (not "half price", "cut", "grew", "full": "Tickets are half price until 1/8" is a day)
DATE_BEFORE = re.compile(r"\b(?:on|due|starting|starts|ending|ends|by\s+(?:the\s+)?end\s+of)\s*$", re.I)
# "10s" run together: seconds after a word that only times things ("wait 10s", "every 2s", "after 5s"), or
# before one ("a 30s timeout"). A word that also counts ("took 10s of hours", "just 1s and 0s", "under 18s") is
# SECONDS_WEAK: there the run is left, and the script gate asks the writer
SECONDS_BEFORE = {"wait", "waits", "waited", "waiting", "sleep", "sleeps", "slept", "every", "after", "timeout", "delay",
                  "pause", "retry", "retries", "ttl", "expires", "expire", "within"}
SECONDS_WEAK = {"takes", "take", "took", "lasts", "last", "lasted", "for", "about", "under", "over", "than", "nearly",
                "almost", "roughly", "around", "only", "just", "runs", "ran", "in"}
SECONDS_AFTER = {"timeout", "timeouts", "later", "delay", "delays", "pause", "wait", "ago", "left", "long", "each",
                 "per", "interval", "window", "backoff", "cooldown", "mark", "ttl", "timer", "budget", "clip", "clips",
                 "video", "ad", "spot", "segment", "intro", "countdown", "gap", "lag", "latency", "limit", "burst",
                 "sleep", "poll", "heartbeat", "deadline", "slot", "rest", "break", "warmup", "warm-up"}
# the ones that only time things: "the 30s timeout" is a time even after "the"; "the 80s video game" may be a decade,
# so there the run is left and the script gate asks
SECONDS_STRONG = {"timeout", "timeouts", "later", "delay", "delays", "pause", "wait", "ago", "interval", "window",
                  "backoff", "cooldown", "mark", "ttl", "timer", "countdown", "latency", "heartbeat", "deadline",
                  "warmup", "warm-up"}
# a glued "Ns" that counts rather than times ("10s of hours", "1s and 0s", "the 80s", "two 6s", "Boeing 747s"):
# left as written and heard as a plural. Any other one left is asked about by the script gate
GLUED_S = re.compile(r"(?<![\w.$£€¥'’-])(?:(\d{1,3}(?:\.\d+)?)\s*[-–]\s*)?(\d{1,3}(?:\.\d+)?)s\b(?![\w'\u2019-]|\.\w)")
NOT_MAKER = {"the", "a", "an", "these", "those", "all", "some", "each", "every", "is", "was", "are", "were", "and", "or",
             "then", "now", "so", "but", "before", "until", "since", "at", "by", "to", "from", "of", "on", "with", "it",
             "its", "this", "that", "set", "use", "try", "give", "allow", "add", "keep", "hold"}
DECADE_BEFORE = {"the", "his", "her", "their", "my", "your", "our", "its", "early", "late", "mid"}
COUNT_WORDS = {"two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "both",
               "pair", "double", "triple"}   # (not "all", "few": "Wait for all 30s" is a time)
# a line about bits: its "0s" and "1s" are digits ("Flip the 0s to 1s", "Count the 1s in the array")
BINARY_WORDS = re.compile(r"\b(?:bits?|binary|flip\w*|count(?:s|ed|ing)?|sum|fill\w*|pad\w*|arrays?|matrix|matrices|masks?|"
                          r"strings?|bitstrings?|bytes?|zeros|ones|digits?|grid|row|rows|columns?|complement)\b", re.I)


BIT_TIME_BEFORE = {"every", "sleep", "sleeps", "slept", "wait", "waits", "waited", "waiting", "retry", "retries",
                   "timeout", "delay", "pause", "ttl", "expires", "expire"}


MARK_OBJECT = {"a", "an", "the", "each", "every", "this", "that", "it", "them", "its", "their", "where", "when"}
# a word before "the 1s mark" that makes it a time ("At the 1s mark the bits flip", "By the 1s mark")
MARK_AT = {"at", "by", "past", "until", "till", "before", "after", "around", "near", "from", "to", "on", "reaches",
           "reach", "hits", "hit"}
# what a 1s and 0s do when one comes "after" the other as a place ("all 1s come after 0s"); a change of state says
# when ("Set all 0s to 1s after 1s", "The 0s settle after 1s"), so there it is asked
ORDER_VERB = re.compile(r"\b(?:come|comes|came|coming|go|goes|went|sit|sits|sat|appear|appears|appeared|follow|follows|"
                        r"followed|precede|precedes|preceded|lie|lies|stand|stands|sorted|placed|moved|move|moves|end|ends|"
                        r"stay\s+(?:before|after)|land|lands|end\s+up)\b", re.I)
SEARCH_VERB = re.compile(r"\b(?:scan\w*|look\w*|search\w*|check\w*|hunt\w*|find\w*|fill\w*|count\w*|test\w*|probe\w*|"
                         r"seek\w*|query\w*|queries)\b", re.I)
ORDER_AUX = {"are", "is", "be", "to", "all", "always", "must", "should", "will", "still", "then", "up", "were", "was",
             "get", "got", "stay", "stays"}
# what is searched, by its shape: a search verb, then nothing or a container of digits ("Scan the grid for 1s", "Check
# the high byte for 1s", "Search the left half of the array for 1s"). A verb in its place gives "for" to that verb
# ("Check the bits stay set for 1s", "Check the bit persists for 1s", "Test that each bit holds for 1s")
_CONTAINER = (r"(?:grids?|rows?|columns?|cols?|cells?|arrays?|lists?|masks?|bits?|bytes?|words?|registers?|strings?|"
              r"bitstrings?|matrix|matrices|boards?|images?|bitmaps?|vectors?|buffers?|inputs?|outputs?|lines?|half|"
              r"halves|windows?|segments?|ranges?|tables?|bus|fields?|integers?|numbers?|values?|blocks?|pages?|nodes?|"
              r"data|sequences?|bitsets?|bitfields?|flags?|digits?|positions?|slots?|entries|entry|tape|stream|region)")
_DET = r"(?:the|a|an|each|every|this|that|its|their|our|your|all|any)"
# (a word of state before it reads as a time over a live signal: "Count the live values for 1s", "the high lines";
# "high" and "low" name a part only of bits and bytes: "the high byte")
_STATE = (r"(?:live|running|stable|held|on|off|lit|active|idle|steady|settled|set|cleared|open|closed|enabled|"
          r"disabled|busy|ready|pending|current|stuck|\w+ing|(?:high|low)(?!\s+(?:bytes?|bits?|words?|half|halves|"
          r"nibbles?)\b))\b")
_HOLDER = rf"(?:\s+{_DET})?(?:\s+(?!{_STATE})[\w-]+)?\s+{_CONTAINER}"
SEARCH_FOR = re.compile(r"\b(?:look|looks|looking|search|searches|searching|scan|scans|scanning|hunt|hunts|hunting|check|"
                        r"checks|checking|test|tests|testing|probe|probes|probing|seek|seeks|seeking|query|queries|count|"
                        rf"counts|counting)(?:(?:\s+(?:through|across|down|along|in|inside|within))?{_HOLDER}(?:\s+of{_HOLDER})?)?"
                        r"\s+for\s*$", re.I)
FILL_IN = re.compile(r"(?:^|[,;:]|\b(?:then|now|so|next|first|and|we|you|please))\s*fill\s+in\s*$", re.I)
TIME_CUE = re.compile(r"\b(?:pause\w*|wait\w*|times?\s+out|timeout|timer|takes?|took|lasts?|seconds?|delay\w*|sleep\w*|"
                      r"later|before\s+it)\b", re.I)
# a next step or an end may say how long it lasts, after the digit ("check the bit for 1s, then latch the value",
# "Check the bits for 1s until the watchdog fires", "Scan the grid for 1s, then stop") or before it ("When the reset
# completes, check the bits for 1s", "Hold reset, then check the bits for 1s"), unless the step is done to the digits
# or goes on searching ("then flip them", "then return the count", "and then the column.", "until the end", "until
# the row is full", "until you find one"); a "then" that opens the sentence only joins it to the last one ("Then scan the grid for 1s")
_ENDS = r"(?=\s*(?:[.!?,;]|$))"
THEN_CUE = re.compile(r"\b(?:(?:stop|finish|complete)(?:s|es|ed|d|ing|ping|ped)?(?=\s*(?:[.!?,;]|$))|"
                      r"then(?!\s+(?:(?:count|sum|flip|toggle|clear|swap|replace|invert|mark|total|add)\s+(?:them|those|"
                      r"these|all|the\s+(?:[01]s|zeros|ones|bits?))|return\s+(?:the\s+|their\s+|its\s+)?(?:count|sum|total|"
                      rf"number|index|indices|positions?)|(?:{_DET}\s+(?:next\s+)?|next\s+){_CONTAINER}"
                      rf"(?=\s*(?:[.!?,;]|$|of\b|too\b|as\s+well\b)))\b)|"
                      rf"until(?!\s+(?:the\s+)?(?:end|edge|border|boundary|last(?:\s+(?:one|{_CONTAINER}))?)"
                      rf"(?:\s+of\s+(?:the\s+)?{_CONTAINER})?{_ENDS}|"
                      rf"\s+(?:the\s+|each\s+|every\s+)?{_CONTAINER}\s+(?:is|are)\s+(?:full|empty|done|filled){_ENDS}|"
                      r"\s+(?:you|we|it|they)\s+(?:find|finds|hit|hits|reach|"
                      r"reaches|see|sees)\s+(?:one|another|any|a\s+(?:1|one|set\s+bit)|the\s+(?:1|one|end|first\s+(?:1|one)))"
                      rf"{_ENDS}))\b", re.I)
CHANGE_VERB = re.compile(r"\b(?:set|sets|become|becomes|became|flip|flips|flipped|turn|turns|turned|settle|settles|"
                         r"settled|stay|stays|stayed|reset|resets|switch|switches|switched|change|changes|changed|"
                         r"clear|clears|cleared|decay|decays|fade|fades|is|are|was|were|reads|read)\b", re.I)
TIME_NOUN = re.compile(r"\b(?:delay|delays|timeout|timeouts|latency|duration|durations|interval|intervals|seconds?|"
                       r"backoff|timer|ttl|cooldown|ramp\w*)\b", re.I)


def bits_reading(t, start, end):
    """How a glued "0s" or "1s" at t[start:end] reads: "count" (the digits: "Flip the 0s to 1s", "all 1s come after
    0s", "more 1s than 0s"), "time" ("Wait 1s", "the 1s timeout", "Just 1s later"), "ask" (either, so the script gate
    asks: "After 1s, all 0s become 1s", "Memset writes zeros for 1s", "The zeros settle within 1s"), or None (not a
    digit's case: the other rules decide, "It takes 1s")."""
    m = GLUED_S.fullmatch(t[start:end])
    if not m or m.group(1) or m.group(2) not in ("0", "1"):
        return None
    d, rest, before = m.group(2), t[end:], t[max(0, start - 40):start]
    nxt = re.match(r"\s+([A-Za-z-]+)(\s+[A-Za-z]+)?", rest)
    ws = re.findall(r"[A-Za-z]+", before)
    w1, w2 = (ws[-1].lower() if ws else ""), (ws[-2].lower() if len(ws) > 1 else "")
    if not re.search(r"[A-Za-z]+\s+$", before):
        w1 = w2 = ""                                    # "After 1s, ..." has "After" right before; "(1s)" has none
    # a noun that only times comes first ("the 1s timeout", "a 1s delay", "Just 1s later"); "mark" before "a" or
    # "the" is a verb ("1s after 0s mark a rising edge")
    n1 = nxt.group(1).lower() if nxt else ""
    n2 = nxt.group(2).strip().lower() if nxt and nxt.group(2) else ""
    partner_ = any(x.start() != start for x in re.finditer(rf"(?<![\w.]){'1' if d == '0' else '0'}s\b", t))
    bits_ = bool(BINARY_WORDS.search(t))
    if n1 == "mark":
        # "At the 1s mark", "By the 1s mark", "past the 1s mark": the time; "1s after 0s mark a rising edge" and
        # "1s mark cells we have seen" are the digits marking. "The 1s mark the set bits" may be either: asked
        if w1 in ("the", "a") and w2 in MARK_AT or w1 in ("at", "by", "past", "until", "till", "around", "near") \
                or not (partner_ or bits_):
            return "time"
        if w1 in ("the", "these", "those", "all") or n2 not in MARK_OBJECT:
            return "ask"
    # a noun that only times comes first ("the 1s timeout", "a 1s delay", "Just 1s later"); "the 1s later" is the
    # digits ("the zeros come first and the 1s later")
    elif n1 in SECONDS_STRONG and not (n1 in ("later", "earlier") and w1 in ("the", "these", "those", "all", "its",
                                                                             "their") and (partner_ or bits_)):
        return "time"
    if w1 in BIT_TIME_BEFORE:                           # "Wait 1s then flip the 0s to 1s", "every 1s"
        return "time"
    other = "1" if d == "0" else "0"
    # joined to the other digit, glued or as a word: "0s and 1s", "the zeros and 1s", "Swap 1s for 0s"
    # ("for" only after a word of swapping: "Swap 1s for 0s"; "Memset writes zeros for 1s" may be a time)
    swap = re.search(r"\b(?:swap\w*|trad\w+|exchang\w+|replac\w+|substitut\w+|switch\w*)\b", re.split(r"[,;:.!?()]", t[:start])[-1], re.I)
    join = r"\s*(?:and|or|&|,|to|with|into|than|from" + ("|for" if swap else "") + r")\s*"
    jn = re.match(join + r"(?:[01]s\b|zeros\b|ones\b)", rest, re.I) or re.search(r"(?:\b[01]s|\bzeros|\bones)" + join + "$",
                                                                               before, re.I)
    if jn:
        # (a range of times: "Ramp the delay from 0s to 1s" may be seconds, so it is asked)
        # (in its own clause: "Ramp the delay from 0s to 1s, then flip the bit")
        # (or in the sentence, when its own clause says nothing of bits: "For the timeout, try values from 0s to 1s")
        own = re.split(r"[,;:.!?()]", t[:start])[-1] + re.split(r"[,;:.!?()]", t[start:])[0]
        whole = re.split(r"[.!?]\s", t[:start])[-1] + re.split(r"[.!?](?:\s|$)", t[start:])[0]
        if re.search(r"\b(?:to|from)\b", jn.group(), re.I) and (
                TIME_NOUN.search(own) or TIME_NOUN.search(whole) and not BINARY_WORDS.search(own) and not re.search(
                    r"\b(?:change\w*|map\w*|convert\w*|turn\w*|swap\w*|replac\w+|flip\w*|set|sets|rewrite\w*)\s+"
                    r"(?:all\s+)?(?:the\s+|every\s+|each\s+)?(?:[01]s|zeros|ones)\b", own, re.I)):
            return "ask"
        return "count"
    partner = any(x.start() != start for x in re.finditer(rf"(?<![\w.]){other}s\b", t))
    bits = bool(BINARY_WORDS.search(t))
    if w1 in SECONDS_WEAK | {"after", "within", "before"}:
        # a place, not a time, when the other digit comes earlier in the same clause: "1s come after 0s", "more 1s
        # than 0s"; "only" or "just" alone is no time word ("Pad the mask with just 0s"), after one it is ("in just 1s")
        clause = re.split(r"[,;:.!?()]", t[:start])[-1]
        later = re.split(r"[,;:.!?()]", t[end:])[0]
        if w1 == "than" and re.search(rf"(?<![\w.]){other}s\b", clause):
            return "count"                                # "more 1s than 0s"
        # "1s come after 0s", "Sort so 0s go before 1s", "1s after 0s mark a rising edge": a place. "Set all 0s to
        # 1s after 1s", "The 0s settle after 1s" say when: asked. "After 0s come the 1s" has the other digit after
        # (only the digit's own verb between them counts: "all 0s are before 1s", "0s end before 1s", "We want all 0s
        # to be before 1s"; "At 0s the dots appear and move after 1s" is a time)
        if w1 in ("after", "before"):
            o = list(re.finditer(rf"(?<![\w.]){other}s\b", clause))
            between = clause[o[-1].end():].rstrip()[:-len(w1)] if o else ""
            bw = re.findall(r"[a-z]+", between.lower())
            if o and (bw and all(x in ORDER_AUX or ORDER_VERB.fullmatch(x) for x in bw) and any(
                    ORDER_VERB.fullmatch(x) or x in ("are", "is", "be") for x in bw)
                      or not bw and not CHANGE_VERB.search(clause)) \
                    or re.match(rf"\s*{ORDER_VERB.pattern}\s+(?:the\s+|all\s+)?{other}s\b", later, re.I):
                return "count"
        # "Scan the grid for 1s", "Look for 1s in the mask", "Fill in 1s along the diagonal": what is looked for,
        # by a word of searching right before it ("Binary search finds the target in 1s", "The grid fills in 1s",
        # "Scan the grid for 1s, then pause" may be a time)
        if w1 in ("for", "in") and (partner or bits) and (
                w1 == "for" and SEARCH_FOR.search(clause) or w1 == "in" and FILL_IN.search(clause)) \
                and not TIME_CUE.search(re.split(r"[.!?;]\s", t[:start])[-1] + t[start:].split(". ")[0]) \
                and not THEN_CUE.search(re.sub(r"^\s*then\b", "", re.split(r"[.!?;]\s", t[:start])[-1], flags=re.I)) \
                and not THEN_CUE.search(t[end:].split(". ")[0]):
            return "count"
        if not (w1 in ("only", "just") and w2 not in SECONDS_BEFORE | SECONDS_WEAK):
            return "ask" if partner or bits else None
    return "count" if partner or bits else None


def bits_unclear(t, start, end):
    """A 0s or 1s that may be a time or the digit, left for the script gate ("After 1s the mask resets")."""
    return bits_reading(t, start, end) == "ask"


def count_s(t, start, end):
    """Whether the glued "Ns" at t[start:end] (a GLUED_S match) counts something rather than timing it: tens or
    hundreds of things ("10s of hours", "100s of users"; "10s of video" is ten seconds of it), ones and zeros, a
    decade ("the 80s", "in his 20s", "the 80s and 90s"), a count of a digit ("two 6s") or a model after its maker
    ("Boeing 747s"). Before a word that only times things it is a time ("the 30s timeout"); before one that may
    ("the 80s video game", "two 6s each turn") it is neither, and is left for the script gate to ask about."""
    m = GLUED_S.fullmatch(t[start:end])
    if m is None or m.group(1) or "." in m.group(2):
        return False
    nxt = re.match(r"\s+([A-Za-z-]+)", t[end:])
    nxt = nxt.group(1).lower() if nxt else ""
    r = bits_reading(t, start, end)                # the digits 0 and 1 have their own reading
    if r:
        return r == "count"
    if nxt in SECONDS_STRONG:                      # "the 30s timeout", "the 10s delay", "Exactly 5s later"
        return False
    return count_reading(t, start, end) and nxt not in SECONDS_AFTER


def count_reading(t, start, end):
    """Whether the glued "Ns" at t[start:end] reads as a count by what comes before it and after ("the 80s", "two
    6s", "10s of hours"), whatever word follows it (count_s weighs that)."""
    m = GLUED_S.fullmatch(t[start:end])
    if m is None or m.group(1) or "." in m.group(2):
        return False
    n, before, rest = m.group(2), t[max(0, start - 40):start], t[end:]
    w = re.search(r"([A-Za-z]+)\s+$", before)
    if n in ("10", "100") and re.match(r"\s+of\s+(?:[a-z]{2,}[^s\W']s\b|people\b|them\b|us\b)", rest, re.I):
        return True
    r = bits_reading(t, start, end)                     # 0s and 1s: the digits, a time, or asked (bits_reading)
    if r:
        return r == "count"
    if re.match(r"\s+(?:and\s+\d+s\s+)?complement\b", rest):            # "2s complement"
        return True
    if re.fullmatch(r"[1-9]0", n) and re.search(r"\b(?:" + "|".join(DECADE_BEFORE) + r")[\s-]+(?:[1-9]0s\s*(?:,|and|or|to|-|–)\s*)*$",
                                                before, re.I):
        return True
    if w and w.group(1).lower() in COUNT_WORDS:
        return True
    # (a maker's name before a model number of three digits, not a word that opens a sentence about time or size:
    # "Under 18s", "Exactly 5s later", "Give Chrome 5s"; a round number may be a time, "Give Kafka 120s", "Spend
    # 120s on it", so it is asked about: "Airbus 320s")
    if w and len(n) == 3 and n[-1] not in "05" and re.fullmatch(r"[A-Z][a-z]+", w.group(1)) \
            and w.group(1).lower() not in SECONDS_BEFORE | SECONDS_WEAK | NOT_MAKER:
        return True                                         # "Boeing 747s", "the Cessna 172s"
    return False


SECONDS_ADVERB = {"later", "ago", "left", "long", "each", "per", "rest", "break"}
# words after a run that a list of times goes on through ("after 1s, 2s, 4s before giving up", "wait 5s or 10s then")
CHAIN_GOES_ON = {"before", "then", "and", "or", "to", "until", "till", "if", "when", "unless", "so", "but", "while",
                 "between", "at", "in", "on", "for", "of", "the", "a", "an", "it", "we", "you", "they", "is", "are",
                 "was", "were", "max", "maximum", "min", "minimum", "total", "apart", "each", "per"}
SHORT_UNIT = {"s": "second", "sec": "second", "secs": "second", "ms": "millisecond", "min": "minute", "mins": "minute",
              "h": "hour", "hr": "hour", "hrs": "hour", "ft": "foot", "yd": "yard", "yds": "yard", "mi": "mile"}


# the words a label sits after ("page 5B", "Fig. 3B", "room 2M"): what follows is a name, not a count
SCALE_LABEL = {"page", "pages", "p", "pp", "fig", "figure", "section", "sec", "room", "seat", "gate", "apartment", "apt",
               "unit", "chapter", "table", "exhibit", "platform", "bay", "suite", "floor", "flat", "box", "no", "model",
               "step", "question", "lesson", "exercise", "problem", "stage", "phase", "part", "option", "options",
               "answer", "choice", "version", "lane", "row", "column", "cell", "seat", "type", "size", "grade",
               "level", "terminal", "block", "zone", "building", "hall", "wing", "ward", "bed", "desk", "locker",
               "track", "pier", "berth", "dock", "stand", "court", "studio", "office", "lot", "spot", "slot", "aisle",
               "car", "coach", "carriage", "cabin", "deck", "tower", "sector", "area", "route", "bus", "line", "site"}
# a count a "B" or "T" glued to a number plainly is ("a 7B model", "1.8T parameters", "worth 5B"): before what it
# counts, or after a word of size or money. Anywhere else "64B" may be bytes and "1T" a terabyte: left, and the
# script gate asks
SCALE_THING = {"model", "models", "parameter", "parameters", "param", "params", "token", "tokens", "llm", "llms",
               "dollar", "dollars", "user", "users", "people", "budget", "valuation", "deal", "fund", "company",
               "market", "record", "records", "request", "requests", "dataset", "corpus", "network", "rows", "views",
               "downloads", "visits", "transactions", "weights", "neurons", "examples", "images", "documents"}
# a word that names many of a thing, which counts even in a line about memory ("7B parameters in 14 GB of memory")
SCALE_MANY = {w for w in SCALE_THING if w.endswith("s")} | {"model", "llm", "people"}
# money: "raised 5B", "worth 2T" count whatever else the line is about
SCALE_MONEY = {"raised", "raise", "raising", "raises", "worth", "valued", "revenue", "revenues", "funding", "earned",
               "earns"}   # (not "costs": "Each pointer costs 8B of memory" is bytes)
SCALE_SIZE = {"about", "over", "nearly", "around", "roughly", "almost", "than", "approximately", "raised", "raise",
              "raising", "raises", "worth", "cost", "costs", "valued", "revenue", "revenues", "funding", "spent", "spend",
              "spends", "earned", "earns", "lost", "loses", "budget", "reached", "hit", "hits", "passed", "topped",
              "exceeds", "exceeded", "trained", "serves", "serve", "served"}
MEMORY_WORDS = re.compile(r"\b(?:bytes?|bits?|cache|caches|pointers?|memory|ram|rom|structs?|headers?|packets?|align\w*|"
                          r"integers?|ints?|longs?|floats?|doubles?|blocks?|ssds?|hdds?|disks?|drives?|storage|heap|"
                          r"stack|pages?|buffers?|payloads?|uuids?|registers?|alloc\w*|vram|l[123])\b", re.I)
# the units memory comes in: "4K sectors", "1M chunks" are sizes of one
MEMORY_UNITS = {"sectors", "chunks", "slabs", "segments", "clusters", "extents", "regions", "arenas", "volumes", "pages",
                "blocks", "buffers", "stacks", "heaps", "frames", "allocations"}
# (and for a B or T only: "Keys over 32B are hashed"; "1M keys in the hash table" counts them)
MEMORY_WORDS_B = re.compile(r"\b(?:keys?|hash\w*|values?|fields?|records?\s+of)\b", re.I)
# a run with "K" after a word of running ("I ran a 5K", "a 10K race"): the race, said as written
SCALE_RACE = re.compile(r"\b(?:ran|run|runs|running|jog|jogged|jogging|walk|walked|walking|race|raced|racing|finished|"
                        r"won|win|wins|completed|entered|train(?:ed|ing)?\s+for)\s+(?:a|an|the|my|her|his|their|our|your)?\s*$",
                        re.I)


def scale_kind(t, start, end):
    """What a scale letter glued to a number at t[start:end] is ("5M", "7B", "2B", "10k"): "label" when it names
    something (after a label word, "page 5B"; beside a label of a near letter, "2B and 2C"; before a thing it names,
    "a 2B pencil", "3M tape"; a chess square), "race" for a run ("ran a 5K"), "count" where it plainly counts
    ("10M users", "a 7B model", "worth 5B", "10k"), and "unclear" for a B or T elsewhere ("64B" may be bytes, "1T" a
    terabyte), which is left for the script gate to ask about."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(k|K|M|B|T|bn)", t[start:end])
    if m is None:
        return "unclear"
    num, letter = m.group(1), m.group(2)
    before = re.search(r"\b([A-Za-z]+)\.?\s*$", t[max(0, start - 20):start])     # ("Fig. 3B")
    if before is not None and before.group(1).lower() in SCALE_LABEL:    # "page 5B and 10k users"
        return "label"
    if letter == "k" or letter == "bn":     # a small k on a number is a thousand: "2.5k per month"; "5bn" a billion
        return "count"
    # another label of a near letter within a few words ("2B and 2C", "rows 3B, 3C"); a far one is a name of its own
    # ("5G networks serve 10M users", "The 3D model has 1M vertices")
    for o in re.finditer(r"(?<![\w.])\d+([A-JLN-SU-Z])\b", t[max(0, start - 16):end + 16]):   # (not "10K and 2M")
        if o.group(1) != letter and abs(ord(o.group(1)) - ord(letter)) <= 2 and letter not in "MT":
            return "label"
    if re.match(r"\s+(?:pencils?|tape|tapes|lead|grade|knights?|bishops?|pawns?|squares?)\b", t[end:], re.I):
        return "label"
    # "4K video", "a 4K monitor", "4K TVs", "8K videos", "2K textures": a resolution ("Upload 10K videos" counts)
    if letter == "K" and (num in ("2", "4", "5", "6", "8", "16") or num == "1" and re.match(r"\s+textures?\b", t[end:], re.I)) \
            and re.match(r"\s+(?:videos?|displays?|screens?|monitors?|tvs?|resolutions?|footage|streams?|streaming|textures?|"
                         r"cameras?|panels?|projectors?|webcams?)\b", t[end:], re.I):
        # (a plural after 2K, 5K or 6K may count as often: "We sold 2K TVs", "The fleet has 5K cameras": asked)
        if num in ("2", "5", "6") and re.match(r"\s+(?:videos|displays|screens|monitors|tvs|streams|textures|cameras|panels|"
                                              r"projectors|webcams)\b", t[end:], re.I):
            return "unclear"
        return "label"
    # (a chess square: a B after 1 to 8 in a line about chess, "the knight to 3B"; "after 44M games" counts)
    if letter == "B" and num in "12345678" and re.search(r"\b(?:knight|bishop|rook|pawn|chess|chessboard)s?\b", t, re.I):
        return "label"
    if letter == "K" and SCALE_RACE.search(t[max(0, start - 30):start]):
        return "race"
    # (what it counts named after it wins: "7B parameters in 14 GB of memory")
    thing = re.match(r"(?:(?:\s*,\s*(?:(?:and|or)\s+)?|\s+(?:and|or|to)\s+|\s*[-–]\s*)\d+(?:\.\d+)?(?:B|T|bn|K|M)\b)*"
                     r"\s+([A-Za-z]+)(?:[\s-]+([A-Za-z]+))?", t[end:])
    memory = MEMORY_WORDS.search(t) or letter in "BT" and MEMORY_WORDS_B.search(t)
    # (in a line about memory only a count that plainly counts, many of a thing or a model: "64B user record" and
    # "64K per token" may be bytes)
    if thing and any(w and w.lower() in SCALE_THING and (not memory or w.lower() in SCALE_MANY) for w in thing.groups()):
        return "count"
    first = re.search(r"\b([A-Za-z]+)\s+(?:(?:at|of|about|over|nearly|around|roughly|almost)\s+)?"
                      r"(?:\d+(?:\.\d+)?(?:B|T|bn)\s*(?:,\s*(?:(?:and|or)\s+)?|\s(?:and|or|to)\s|[-–])\s*)*$",
                      t[max(0, start - 60):start])
    if first and first.group(1).lower() in SCALE_MONEY:        # "The company raised 5B and stores data on disks"
        return "count"
    # a line about memory or storage: "64B" may be bytes, "4K" a page, "2T" a drive ("64K of RAM", "the 1T SSD")
    if memory:
        # (a plural after an M or K is what it counts, "10M integers in the array", "1M nodes on the heap"; after a
        # B or T it may be a size, "8B pointers")
        # ("4K pages", "8K buffers", "4K sectors", "1M chunks" are sizes of a unit of memory, a power of two: asked;
        # "10K chunks", "10K lines of code", "1M words" count)
        many = re.match(r"\s+([a-z]{2,}[^s\W']s)\b", t[end:])
        if letter in "MK" and many and many.group(1) not in RESULT_VERBS | {"is", "was", "has", "does", "goes"} \
                and not (many.group(1) in MEMORY_UNITS and num in ("1", "2", "4", "8", "16", "32", "64", "128", "256", "512")
                         and not (num == "1" and many.group(1) in ("frames", "allocations"))):   # "1M allocations per second"
            return "count"
        return "unclear"
    if letter in "MK":
        return "count"
    # a B or T: before what it counts, after a word of size or money, or in a list with one that does
    # ("7B, 13B and 70B models")
    nxt = re.match(r"(?:(?:\s*,\s*(?:(?:and|or)\s+)?|\s+(?:and|or|to)\s+|\s*[-–]\s*)\d+(?:\.\d+)?(?:B|T|bn)\b)*"
                   r"\s+([A-Za-z]+)(?:[\s-]+([A-Za-z]+))?", t[end:])
    if nxt and any(w and w.lower() in SCALE_THING for w in nxt.groups()):    # "a 7B model", "7B open models"
        return "count"
    nxt1 = re.match(r"(?:(?:\s*,\s*(?:(?:and|or)\s+)?|\s+(?:and|or|to)\s+|\s*[-–]\s*)\d+(?:\.\d+)?(?:B|T|bn)\b)*"
                    r"\s+([a-z]{2,}[^s\W']s)\b", t[end:])
    if nxt1 and nxt1.group(1) not in RESULT_VERBS and nxt1.group(1) not in ("is", "was", "has", "does", "goes") \
            and not re.search(r"\b(?:the|this|that|our|its|their|your|my)\s+$", t[max(0, start - 8):start], re.I):
        return "count"                                          # "13B weights", "2B rows", "1T tokens"
    first = re.search(r"\b([A-Za-z]+)\s+(?:\d+(?:\.\d+)?(?:B|T|bn)\s*(?:,\s*(?:(?:and|or)\s+)?|\s(?:and|or|to)\s|[-–])\s*)*$",
                      t[max(0, start - 60):start])
    if first and first.group(1).lower() in SCALE_SIZE or re.search(r"[~≈]\s*$", t[:start]):
        return "count"
    return "unclear"
# names that make "a ** b" a power whichever side they are on ("base ** exp", "x ** power")
POWER_NAMES = {"base", "exponent", "power", "pow", "rate", "growth", "factor", "ratio"}
# a tree's traversal orders: each is another order than the other two
TRAVERSAL = {"preorder": "preord", "postorder": "postord", "inorder": "inord"}
C_TYPE_BEFORE = re.compile(r"\b(?:char|int|void|float|double|long|short|unsigned|signed|const|bool|size_t|"
                           r"struct\s+\w+|[A-Z]\w*_t|\w+_t)\s*$")


def _day_named(text):
    """Whether a sentence names a day: a deadline, tomorrow, a month or a weekday (a short month only in its capital:
    "Mar", not "mar")."""
    m = DATE_CONTEXT.search(text)
    while m:
        w = m.group().rstrip(".")
        if len(w) > 4 or w.lower() in ("date", "dates", "dated", "june", "july") or DATE_CONTEXT_CASE.fullmatch(w):
            return True
        m = DATE_CONTEXT.search(text, m.end())
    return False


def spoken(text, lang=None):
    """The words the voice engine should read for `text` (see the module docstring). `lang` is the narration's
    Kokoro language (meta.lang); a non-English line is returned as written."""
    t = str(text)
    if not english(lang):
        return t
    for a, b in SLASH_WORDS:
        t = re.sub(a, b, t)
    t = LONE_MINUS.sub("minus", t)
    # a short unit after a number, which the voice reads as letters or another word ("5 s" as "five S", "6 ft" as
    # "six F D", "30 min" as "thirty men", "2 mi" as "two my"): its full name. ("min" beside "max" is a minimum;
    # "5s" run together may be the fives, and "12 in" may be "in": both are left)
    # ("2 h - 1" may be a height, "3 min values" the minimum ones: left; "a 5 s timeout" is a 5 second one, and
    # "the 5 min. mark" keeps no full stop mid-sentence)
    def unit_name(m):
        n, u, dot = m.group(1), m.group(2), m.group(3)
        rest, before = m.string[m.end():], m.string[:m.start()]
        if u.lower().startswith("min") and (re.search(r"\bmax\b", m.string, re.I) or re.match(r"\s+(?:" + MIN_NOUN + r")\b", rest)):
            return m.group()
        # an operator then a bare number or one letter ("2 h - 1", "5 s * k"): a sum with a name, not a time; another
        # amount with its unit ("2 h + 30 min", "5 mi / 2 h"), a word ("200 ms / request") or a pause ("5 s - then")
        # keeps the unit
        if re.match(r"\s*[-−+*/^=]\s*[-+−]?(?:\d+(?:[.,]\d+)*|[A-Za-z])(?![\w.,])(?!\s*(?:" + UNIT_WORDS + r")\b)", rest):
            return m.group()
        name = SHORT_UNIT[u.lower()]
        one = re.fullmatch(r"[-+−]?1(?:\.0+)?", n) or (re.search(r"\b(?:a|an)\s+$", before, re.I)
                                                       and re.match(r"\s+[a-z]", rest))   # "a 6 ft wall"
        return f"{n} {name if one else (name + 's' if name != 'foot' else 'feet')}"
    t = re.sub(r"(?<![\w.])([-+−]?\d+(?:[.,]\d+)*)(?:\s+|(?<=\d)(?=(?:ms|min|mins|hrs?|h|ft|yds?|mi|sec|secs)\b))"
               r"(s|sec|secs|ms|min|mins|h|hr|hrs|ft|yd|yds|mi)\b(\.(?=\s+[a-z]))?(?![\w'\u2019-]|\.\w)", unit_name, t)
    # "10s" run together is seconds where a time is plainly meant (SECONDS_BEFORE, SECONDS_AFTER) and with a
    # decimal ("1.5s"); a range ("5-10s") and a list after a time word ("after 2s, 4s, 8s") are seconds throughout.
    # A count is left: "10s of hours", "1s and 0s", "the 1990s", "in his 20s", "under 18s", "two 6s"
    def glued_s(m):
        lo, n = m.group(1), m.group(2)
        rest = t[m.end():]
        if count_s(t, m.start(), m.end()):           # "10s of hours", "1s and 0s", "the 80s", "two 6s"
            return m.group()
        before = re.search(r"([A-Za-z]+)\s+$", t[max(0, m.start() - 20):m.start()])
        after = re.match(r"\s+([A-Za-z]+)", rest)
        # (later ones in a list or a range after a time word: "after 2s, 4s, 8s", "wait 5s or 10s")
        # (", 4s and 8s", ", 4s, or 8s": a comma, a word or both between them)
        sep = r"(?:\s*,\s*(?:(?:and|or|to|then)\s+)?|\s*[-–]\s*|\s+(?:to|or|and|then)\s+)"
        chain = re.search(r"\b([A-Za-z]+)\s+\d+(?:\.\d+)?s(?:" + sep + r"\d+(?:\.\d+)?s)*" + sep + "$",
                          t[max(0, m.start() - 60):m.start()])
        # (a list stops at a run before a thing it may count: "Wait 5s, then 80s music kicks in" is asked about)
        # (a word of manner goes on: "Retry after 1s, 2s, 4s doubling each time", "Wait 1s, 2s, 4s respectively")
        chain = chain is not None and chain.group(1).lower() in SECONDS_BEFORE and not (
            after and after.group(1).lower() not in SECONDS_AFTER | CHAIN_GOES_ON and re.match(r"\s+[a-z]", rest)
            and not re.fullmatch(r"[a-z]{3,}(?:ing|ly)", after.group(1)))
        if after and after.group(1).lower() in SECONDS_AFTER - SECONDS_STRONG and count_reading(t, m.start(), m.end()):
            return m.group()                         # "the 80s video game", "two 6s each": a decade or a time
        if bits_unclear(t, m.start(), m.end()):
            return m.group()                         # "After 1s the mask resets": a time or the digit
        if "." in n or (lo and "." in lo) or (before and before.group(1).lower() in SECONDS_BEFORE) or chain \
                or (after and after.group(1).lower() in SECONDS_AFTER):
            # (one second, and before what it times: "a 30s timeout", "the 10s delay" are a 30 second timeout and a 10
            # second delay; "5s later", "10s ago", "5s each" stay seconds)
            one = n == "1" and not lo or (re.search(r"\b(?:a|an)\s+$", t[max(0, m.start() - 4):m.start()], re.I)
                                           and re.match(r"\s+[a-z]", rest)) \
                or (after and after.group(1).lower() in SECONDS_AFTER - SECONDS_ADVERB
                    and not (before and before.group(1).lower() in SECONDS_BEFORE
                             and after.group(1).lower() not in SECONDS_STRONG))   # "Every 5s poll", "every 30s heartbeat"
            return f"{lo + ' to ' if lo else ''}{n} {'second' if one else 'seconds'}"
        return m.group()
    t = GLUED_S.sub(glued_s, t)
    # "a <=> b" (C++20, PHP) and a shell redirect ("echo hi > out.txt", "2>&1", ">> run.log", "< in.csv",
    # "python gen.py > data.bin") compare nothing: kept whole for the script gate, which asks for words. Into a
    # data file it is always a redirect; into any other file name only after a path or a command ("total > stats.bin"
    # is a comparison)
    t = t.replace("<=>", "\x04")
    data_file = (r"[\w./~-]*\.(?:txt|log|csv|tsv|json|jsonl|out|err|md|html|xml|ya?ml|toml|ini|tmp|gz|tgz|zip|wav|mp3|mp4"
                 r"|png|jpe?g|svg|pdf)\b")
    command = (r"(?<![\w.-])(?:echo|cat|printf|python3?|node|ruby|perl|java|cargo|gcc|g\+\+|clang|grep|awk|sed|wc|curl"
               r"|wget|xargs|bash|\./[\w.-]+)\b|(?:^|[;&|]\s*|\$\s*)(?:go|make|sort|cut|head|tail|ls|find|tr|uniq|diff|tee|sh)\b")
    after_path = r"(?:[\w~-]*[./][\w./~-]*\.\w{1,5}|\./[\w.-]+)\s*"
    file_name = r"[\w./~-]*\.\w{1,5}\b"

    def redirect(m):
        return m.group().replace(">", "\x05").replace("<", "\x06")
    t = re.sub(r"(?:(?<=\s)|^)&>>?(?=\s*[\w/.~-])", redirect, t)                              # bash's &>log
    t = re.sub(r"(?<![<>=-])(?:>>?|<)(?=\s*(?:&\d|/dev/|" + data_file + "))", redirect, t)
    # after a command in the same sentence, a redirect into any file name, with or without an extension: echo hi > out
    t = re.sub(r"(?<=\S)(?<![<>=-])\s*(?:>>?|<)(?=\s*[A-Za-z_~/][\w./~-]*(?![\w(\[]))",
               lambda m: redirect(m) if re.search(command, re.split(r"[.!?]\s", t[:m.start() + 1])[-1]) else m.group(), t)
    t = re.sub(r"(?<=\S)(?<![<>=-])\s*(?:>>?|<)(?=\s*" + file_name + ")",
               lambda m: redirect(m) if re.search(after_path + r"$|" + command, t[:m.start() + 1]) else m.group(), t)
    t = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?|\.\d+)[eE]([-+−]?)(\d+)\b",              # 1e-3, 2.5E+6, .5e-3
               lambda m: f"{m.group(1)} times ten to the {'minus ' if m.group(2) in '-−' and m.group(2) else ''}"
               f"{m.group(3)}", t)
    # n!, k!, 5! = 120, 5! is 120; "part 2!" ending a sentence is an exclamation; "3! ways" could be either ("Count to
    # 3! then jump"), so it is left and the script gate asks for words
    # A lone small letter with "!" is a factorial when the sentence goes on ("n! grows", "n! = 120", "n!, then") or
    # when it closes a sum ("Compute n!", "x = k!"); "Choose option b! Then go." is a shout, and the gate asks for words
    def fact(m):
        start = max(t.rfind(". ", 0, m.start()), t.rfind("? ", 0, m.start()), t.rfind("! ", 0, m.start()))
        before, rest, x = t[start + 1:m.start()], t[m.end():], m.group(1)
        # (a capital is a count only as N, K or M: "N! grows faster"; "Plan B! Go." and "Option B!" are a shout)
        if x.isupper() and x not in "NKM":
            return m.group()
        said = x + " factorial" + ("." if re.match(r"\s+[A-Z]", rest) else "")  # "The answer is n! That is huge."
        if re.match(r"\s*[a-z0-9(=*/+×÷^<>,;:)\-−]", rest):
            return said
        if re.search(r"[=*/^×÷<>+−]|\d\s*[-*/]|\b(?:compute|calculate|evaluate|equals?|times|over|factorial|product|"
                     r"multiply|permutations?|arrangements?)\b", before, re.I):
            return said
        if x in "nkmrNKM" and re.search(r"(?:\b(?:is|was|be|like|gives?|gets?|as|than|of|takes?)|:)\s*$", before, re.I):
            return said                                                      # "The total is n!", "Answer: n!"
        return m.group()
    # (not "don't!", but a quoted "'n!'" is still a factorial or a shout for the gate to ask about)
    t = re.sub(r"(?<![\w!])(?<!\w['\u2019])([a-zNKM])!(?![=\w])", fact, t)
    # (n-1)!, (n + 1)!, (2n)!, (kn)!, (n²)!, (len-1)!, (-1)!: a bracket of short names and numbers; "(really)!",
    # "(ok)!" and "(v2)!" are a shout
    op = (r"\s*(?:\d+[A-Za-z]{0,2}|(?!(?:" + "|".join(SHOUT_PAIRS) + r")\b)[A-Za-z]{1,2}|"
          + "|".join(sorted(INDEX_NAMES, key=len, reverse=True)) + r")[²³]?\s*")
    t = re.sub(r"(\(\s*[-−]?" + op + r"(?:[-+*/^−]" + op + r")*\))!(?!=)", r"\1 factorial", t)
    t = re.sub(r"(?<![\w!.])(\d+)!(?=\s*(?:=(?!=)|[*/×÷]|is\b|equals\b|over\b|times\b|divided\b))", r"\1 factorial", t)
    t = re.sub(r"#include\s*<([\w./]+)>", r"include \1", t)                     # #include <stdio.h>
    t = re.sub(r"\b([A-Za-z_]\w*)\+\+(?=\d)", r"\1 plus plus ", t)                   # C++20
    t = re.sub(r"\b([A-Za-z_]\w*)\+\+", r"\1 plus plus", t)                          # i++, C++
    t = re.sub(r"\+\+(?=[A-Za-z_])", "plus plus ", t)                                # ++i
    # i--; count-- > 0; --i > 0. "wait-- no" and "but--" are dashes; "count--" alone may be either: the gate asks
    cmp = r"(?:[<>]=?|[=!]=)\s*[\w(-]"
    t = re.sub(r"\b([A-Za-z_]\w*)--(?=\s*(?:;|" + cmp + "))", r"\1 minus minus ", t)
    t = re.sub(r"\b([A-Za-z]|[A-Za-z_]\w*[\d_]\w*)--(?=\s*(?:[)\]]|$))", r"\1 minus minus", t)  # i--, n2--)
    # i--. and "i-- decrements it"; not "I--, well", "plan A--," or "a or b-- or neither"
    t = re.sub(r"\b([b-zB-HJ-Z]|[A-Za-z_]\w*[\d_]\w*)--(?=[.,:!?](?:\s|$))", r"\1 minus minus", t)
    t = re.sub(r"\b([b-z])--(?=\s+(?!(?:or|and|no|not|nor|but)\b)[a-z])", r"\1 minus minus", t)
    t = re.sub(r"(?<![\w-])--(?=[A-Za-z_]\w*\s*(?:;|" + cmp + "))", "minus minus ", t)
    # map<string, int>, vector<int>: a type name before it and nothing straight after ("0<x>y" is two comparisons)
    t = re.sub(r"\b([A-Za-z_]\w*)<([A-Za-z_]\w*(?:,\s*[A-Za-z_]\w*)*)>(s\b)?(?!\w)",       # vector<int>s
               lambda m: m.group(1) + " of " + re.sub(r",\s*", " and ", m.group(2)) + (m.group(3) or ""), t)
    # SQL "a <> b", spaced; not List<>() or "the diamond <>"
    t = re.sub(r"(?<=[\w)'\"])(?<![Dd]iamond)(?<![Oo]perator)\s+<>(?!\s*[();])\s+(?=[\w('\"])", " is not equal to ", t)
    # an HTML tag <a>, <video> is its name; after a number it is two comparisons ("0 <mid> y")
    t = re.sub(r"(?<!\w)<(/?)([A-Za-z][\w-]*)\s*/?>", lambda m: m.group(2) if not re.search(r"\d\s$", t[:m.start()])
               or m.group(2).lower() in HTML_TAGS else m.group(), t)
    # "cout << x", "os << x << endl", an ofstream: a stream, left for the gate ("std::sort" alone is no stream)
    if not re.search(r"\b(?:cout|cin|cerr|clog|endl)\b|\b\w*stream\b|operator\s*(?:<<|>>)|\b\w+stream\s*(?:<<|>>)", t):
        t = re.sub(r"(?<![<>])<<=(?=\s*\d)", " shift left equals ", t)            # x <<= 1, like x += 1
        t = re.sub(r"(?<![<>])>>=(?=\s*\d)", " shift right equals ", t)           # (Haskell's m >>= f is left)
        t = re.sub(r"(?<![<>])<<(?![<>=])", " shifted left by ", t)                 # a>>>b is left for the gate
        t = re.sub(r"(?<![<>])>>(?![<>=])", " shifted right by ", t)
    # kept whole for the gate (not \x02, which marks a power below: "mask <<= bits" is no "mask to the power bits")
    t = t.replace("<<=", "\x0e").replace(">>=", "\x0f")
    t = re.sub(r"\bis\s*(?:<=|≤)", "is at most", t)
    t = re.sub(r"\bis\s*(?:>=|≥)", "is at least", t)
    for a, b in (("+=", " plus equals "), ("-=", " minus equals "), ("*=", " times equals "), ("/=", " divided by equals ")):
        t = re.sub(r"(?<=[\w)\]])\s*" + re.escape(a) + r"(?!=)", b, t)               # x -= 1
    t = re.sub(r"\bis\s*<(?!=)\s*", "is less than ", t)
    t = re.sub(r"\bis\s*>(?!=)\s*", "is greater than ", t)
    t = re.sub(r"(?<![A-Za-z])([$£€¥])(\d+(?:\.\d+)?)\s*(k|K|m|M|b|B|bn|thousand|million|billion|trillion)\b",           # $5M, $5.5 million
               lambda m: f"{m.group(2)} {SCALE.get(m.group(3), m.group(3))} {plural(CURRENCY[m.group(1)][0])}", t)
    # a count with its scale glued on ("5M parameters", "a 7B model", "10k users", "1.8T"): the voice reads the
    # letter ("five M"), so it is said as the word. A small m or b is a unit or a name ("a 5m wall"), and a K before
    # a screen or a race is the name ("4K video", "a 5K run")
    # A label keeps its letter: after a label word ("page 5B", "Fig. 3B", "room 2M"), beside another label within
    # a few words ("2B and 2C", "rows 3B, 3C") or before a thing it names ("a 2B pencil", "3M tape")
    def glued_scale(m):
        if scale_kind(t, m.start(), m.end()) != "count":
            return m.group()
        return f"{m.group(1)} {dict(SCALE, T='trillion').get(m.group(2))}"
    t = re.sub(r"(?<![\w.$£€¥-])(\d+(?:\.\d+)?)(k|K|M|B|T|bn)(?![\w-]|\.\w)(?!\s+(?:video|display|screen|tv|monitor|"
               r"resolution|stream|footage|runs?|race|texture)\b)", glued_scale, t)
    t = re.sub(r"(?<![A-Za-z])([$£€¥])(\d+)\.(\d)(?![\d.,]?\d|[A-Za-z])", lambda m: f"{m.group(2)} point {DIGIT[int(m.group(3))]} "     # $10.5
               f"{plural(CURRENCY[m.group(1)][0])}", t)
    t = re.sub(r"(?<![A-Za-z])([$£€¥])(\d{1,3}(?:,\d{3})+(?!\d|,\d)|\d+(?!\d|,\d))(?:\.(\d\d))?(?![\d.,]?\d|[A-Za-z])", money, t)    # $3.50, $1,299.99
    for a, b in ARROWS:
        # "x<-1" may be "x < -1" or R's "x <- 1": left for the gate
        t = re.sub(re.escape(a) + (r"(?![\d.])" if a == "<-" else ""), b, t)
    # "n-1", "k-1", "f(n)-1", "x=n-1": a letter or a bracket straight onto a number is a minus (the voice drops the
    # hyphen)
    t = re.sub(r"(?<![\w.-])([a-z])-(\d+)(?![\w.-])", r"\1 minus \2", t)
    t = re.sub(r"(?<=[)\]])-(?=\d)", " minus ", t)
    # an index or size name onto a number inside brackets, as an argument or after "=" is code: arr[idx-1],
    # f(len-1), j = idx-1. Other names stay: "utf-8", "gpt-4", "top-5", "COVID-19" are names
    ix = r"(?:[A-Z]|" + "|".join(sorted(INDEX_NAMES, key=len, reverse=True)) + r"|[a-z]\w*_\w*)"
    t = re.sub(r"(?<=\[)((?:[A-Z]|[a-z_]\w*))-(\d+)(?=[\],])", r"\1 minus \2", t)   # dp[amount-1]: any name
    t = re.sub(r"(?<=\w\()(" + ix + r")-(\d+)(?=[),])", r"\1 minus \2", t)
    ixw = "|".join(sorted(INDEX_NAMES, key=len, reverse=True))                 # (len-1), (idx-1)! in a plain bracket
    t = re.sub(r"(?<=\()(" + ixw + r")-(\d+)(?=\))", r"\1 minus \2", t)
    t = re.sub(r"(?<==)(\s*)(" + ix + r")-(\d+)(?=\s*[;,)]|\s*$|\s+(?![-+*/=<>]))", r"\1\2 minus \3", t)
    # a range written short ("indices 3-5", "ages 18-25", "3-5 seconds", "1990-2000") is said with its "to": the
    # voice may drop the hyphen and say "three five". Only where it is plainly a range: after a word that counts or
    # spans ("rows", "from", "about"), before a unit or a counted noun, or between two years. A name ("the 0-1
    # knapsack", "a 2-3 tree", "0-1 BFS"), a sum ("x = 3-5"), a score ("won 3-1"), a phone number or a date
    # ("2026-10-18") is left, and the script gate asks the writer what it is
    def short_range(m):
        a, b = int(m.group(1)), int(m.group(2))
        if a >= b:
            return m.group()
        if len(m.group(1)) == len(m.group(2)) == 4 and 1000 <= a and b <= 2999:
            return f"{m.group(1)} to {m.group(2)}"
        # (a word, not the end of a contraction: "What's 3-5?" asks a sum)
        before = re.search(r"(?<![A-Za-z'’])([A-Za-z]+)\W{0,2}$", t[max(0, m.start() - 40):m.start()])
        after = re.match(r"\s*(%|[A-Za-z]+)(?:\s+([A-Za-z]+))?", t[m.end():])
        nxt = [w for w in (after.groups() if after else ()) if w]
        bw = before.group(1).lower() if before else ""
        if bw in RANGE_COUNTED:                                     # "Chapters 3-5 cover trees"
            return f"{m.group(1)} to {m.group(2)}"
        if nxt and nxt[0].lower() in RANGE_NAME:                    # "a 2-3 tree", "Every 2-3 tree", "From 2-3 trees"
            return m.group()
        if bw in RANGE_BEFORE:
            return f"{m.group(1)} to {m.group(2)}"
        # before what it counts, or one word on ("2-3 business days"), or a plural noun ("2-3 cups", "10-20
        # dollars"); not a verb with a result after it that ends the clause ("Then 3-7 gives negative 4.", "2-5
        # equals minus 3"; "Run 3-5 trials one at a time" counts trials)
        result = re.match(r"\s*[A-Za-z]+\s+(?:(?:minus|negative|plus)\s+)?(?:[-−]?\d+(?:\.\d+)?|(?:" + "|".join(DIGIT)
                          + r"))\s*(?:[.,;:!?)]|$)", t[m.end():], re.I)
        plural_noun = bool(nxt) and re.fullmatch(r"[a-z]{2,}[^s']s", nxt[0]) is not None \
            and nxt[0] not in RESULT_VERBS and not result
        if any(w.lower() in RANGE_AFTER for w in nxt[:2]) or plural_noun:
            return f"{m.group(1)} to {m.group(2)}"
        return m.group()
    t = re.sub(r"(?<![\w.\-/:=+*^<>(])(\d{1,4})-(\d{1,4})(?![\w\-/:]|\.\d|\s*[=+*/^<>])", short_range, t)
    # a ratio ("a 2:1 split", "16:9", "odds of 3:2") is said with its "to": the voice may drop the colon and say "two
    # one". A clock time ("9:30", "10:05") has two digits after the colon, so it is a ratio only beside a ratio word;
    # a slice ("a[1:3]"), a time with seconds ("1:23:45") and a verse ("John 3:16") are left
    # (the ratio word beside this pair, within two words: "At 9:30, compare the 2:1 ratio" keeps its clock time)
    rw = r"(?:ratios?|aspect|odds|split|mix|proportions?|scale)"   # ("9:30 vs 10:30" compares times)
    def ratio(m):
        before = t[max(0, m.start() - 30):m.start()]
        if len(m.group(2)) == 1:
            # a verse or a label after a name ("Genesis 1:1", "John 3:5") is left; a sentence's first word is not a name
            if re.search(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+\s+$", before) and not re.search(r"(?:^|[.!?]\s+)[A-Z][a-z]+\s+$", before):
                return m.group()
            return f"{m.group(1)} to {m.group(2)}"
        # a clock time right after a word of time ("scale at 9:00", "the split at 9:30", "the ratio until 10:30"),
        # unless the ratio is what the sentence says it is ("The ratio is around 16:10")
        if int(m.group(1)) <= 24 and int(m.group(2)) < 60 \
                and re.search(r"\b(?:at|by|until|till|since|before|after|around|past)\s*$", before, re.I) \
                and not re.search(r"\b" + rw + r"\s+(?:is|was|stays|sits|becomes|stands|of)\s+(?:\w+\s+)?$", before, re.I):
            return m.group()
        # (a ratio word near wins: "Change the aspect ratio from 16:10 to 16:9", "Shift the mix from 60:40 to 50:50")
        near = re.search(r"\b" + rw + r"(?:\s+(?:of|is|was|at|ratio))?\s*(?:\S+\s+){0,1}$", t[max(0, m.start() - 30):m.start()], re.I) \
            or re.match(r"\s*(?:\S+\s+){0,1}" + rw + r"\b", t[m.end():m.end() + 30], re.I) \
            or re.search(r"\b" + rw + r"\b[^.!?:]{0,12}\b(?:from|to|between)\s+(?:\d{1,3}:\d{1,3}\s+(?:to|and)\s+)?$", before, re.I)
        if near:
            return f"{m.group(1)} to {m.group(2)}"
        return m.group()                                        # "at 9:30", "until 10:15": a clock time
    t = re.sub(r"(?<![\w:\[.])(\d{1,3}):(\d{1,3})(?![\d:\]\w]|\.\d)", ratio, t)
    # a formula written without spaces ("mid=low-high", "max-depth=3", "GPT-4+tools"): its hyphen is a dash to place
    t = re.sub(r"(?<!\S)(?=\S*[=+*/<>])\S+", lambda m: re.sub(r"(?<=[\w)\]])-(?=[\w(])", " - ", m.group()), t)
    t = SPACED_DASH.sub(dash, t)
    t = re.sub(r"\blog2\s*\(([^()]+)\)", r"log base two of \1", t)
    t = re.sub(r"\blog2\s*\(", "log base two of (", t)
    t = re.sub(r"\blog2\b", "log base two", t)
    t = re.sub(r"\bO\(((?:[^()]|\([^()]*\))*)\)", lambda m: "order " + m.group(1), t)  # O(log n), O(n^(k+1))
    for _ in range(3):                                                          # a[i] -> a of i; dp[i][j] too
        t = re.sub(r"(\b[A-Za-z]\w*|\))\[([^\[\]:]+)\]", r"\1 of \2", t)  # a slice a[1:3] is left for the gate
    t = re.sub(r"(?<![\w.])(\d+|[A-Za-z])\.\.(?=[-−]?\d|[A-Za-z]\b)", r"\1 to ", t)  # 0..7 -> 0 to 7
    # a decimal share keeps its sign's word once the decimal is spelt ("3.5% of users" is not "3 point five modulo
    # of users"); "1.5 % 2" is a remainder
    # ("2.5% a year", "4.5% I think", "3.5% p.a." are shares too: "a" and "I" are words, not operands). Before a bracket
    # the sign is a share when glued to its number in prose ("2.5% (from 1%)", "4.5% (base + margin)") and a remainder
    # when spaced or after an "=" ("7.5 % (len - 1)", "r = 2.5%(n-1)")
    def share(m):
        if m.group(3).strip() == "(":
            # a remainder when the sign is spaced and an expression follows ("The phase is 7.5 % (len - 1)"), or the
            # number is assigned and the sign is spaced, glued to the bracket or before an expression ("x = 7.5 % (n -
            # 1)", "r = 2.5%(n-1)", "w = 1.5 % (abs(b))"). "APR = 4.5% (compounded monthly)", "If n = 100, about 4.5%
            # (roughly 5 people)" and "Accuracy rose to 92.5 % (up from 90)" are shares
            # (a fraction of counts, "(7/8 correct)", and a signed change, "(-0.2 from last week)", are a share's;
            # so is "(year over year)". "x = a + 7.5%(n-1)", glued after an "=" in the sentence, is a remainder)
            inner = re.match(r"[^()]*(?:\([^()]*\)[^()]*)*", t[m.end():]).group()
            code = re.sub(r"\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?", " ", inner)
            expr = re.search(r"(?:[\w)\]%]\s+[-−+*/×]\s+[\w(]|(?:\b[A-Za-z]|\d|\))[-−+*/×](?:\d|[A-Za-z]\b|\()|"
                             r"(?:\b[A-Za-z]\b|\d|\))\s+(?:plus|minus|times|over|divided\s+by|mod|modulo)\s+(?:[A-Za-z]\b|\d|\()|"
                             r"\b[A-Za-z_]\w*\s+(?:plus|minus|times|mod|modulo)\s+(?:\d|[A-Za-z]\b|\()|"
                             r"\b[a-z_]\w*\(|^\s*[-−]\s*(?:[A-Za-z_]\w*|\d+(?:\.\d+)?)\s*$)", code)
            sentence = re.split(r"[.!?;]\s", t[:m.start()])[-1]
            direct = re.search(r"(?:=|\bequals)\s*$", t[:m.start()])
            eq = direct or re.search(r"=|\bequals\b", sentence)
            # (two names or one, "r = 7.5 % (hi - lo)", "r = 1.5 % (size)", may be code or a share's note, "Rate =
            # 1.5 % (annual)": asked. Glued in an assignment, then a space, "Accuracy = 87.5% (top-1)", "Tax = 7.5%
            # (state + local)", is most often a share and now and then code: asked too)
            names = re.fullmatch(r"\s*[A-Za-z_]\w*(?:\s+(?:plus|minus|times|[-−+*×])\s+[A-Za-z_]\w*)?\s*", code)
            if expr and (m.group(2) or m.group(3) == "(" and eq):
                return m.group(1) + " modulo ("
            if expr and direct or names and m.group(2) and eq:
                return m.group(1) + " \x07" + m.group(3)
        return m.group(1) + " percent" + m.group(3)
    t = re.sub(r"(?<![\w.])(\d+\.\d+|\.\d+)(\s*)%(?![=\w])(?!\s*(?:\d|(?![aAI]\b|p\.a\.)[A-Za-z]\b))(\s*\(|)",
               share, t)
    t = DECIMAL.sub(lambda m: decimal_words(m) + " ", t)
    t = LEAD_DECIMAL.sub(lambda m: ("minus " if m.group(1) else "") + "point " + " ".join(DIGIT[int(c)] for c in m.group(2)) + " ", t)
    t = NEG.sub("minus ", t)
    t = NEG_LETTER.sub(neg_letter, t)
    for a, b in SUPER_WORD.items():
        t = t.replace(a, b)
    # a power after a letter, number or bracket (x^2, 2^n, e^(x+1)); after a name, mask^flag may be XOR: left
    pw = r"(?:(?<![A-Za-z_][A-Za-z_])\^|\^(?![A-Za-z_][A-Za-z_]))"  # mask^flag (two names) may be XOR: left
    # after a longer name than xy, "idx^1", "mask^1", "node^2" are XOR as often as a power: left too (sin^2 x is not)
    t = re.sub(r"\b([A-Za-z_]\w{2,})\^", lambda m: m.group(1) + ("^" if m.group(1).lower() in MATH_NAMES else "\x01"), t)
    # Python's a**b is a power (after an operand, with no space or a space on both sides: "rate ** 2", "10 ** digits");
    # **kwargs is not, nor C's "char ** argv", a pointer to a pointer
    # (two names, "Node ** head", may be a pointer to a pointer: left for the gate, unless one side is a maths or
    # power name, "base ** exp", "growth ** years")
    def power2(m):
        left = re.search(r"([\w)\]]+)\s*$", t[:m.start()])
        right = re.match(r"\s*(\(|\w+)", t[m.end():])
        lw, rw_ = (left.group(1) if left else ""), (right.group(1) if right else "")
        if C_TYPE_BEFORE.search(t[:m.start()]):
            return m.group()
        # (a number on the right, in digits or already in words, "variance ** zero point five", is a power)
        if rw_.isdigit() or rw_.lower() in DIGIT or rw_ == "(":
            return "\x02"
        if re.fullmatch(r"[A-Z][a-z]\w*", lw):                                  # "Matrix ** m": a type
            return m.group()
        if re.fullmatch(r"[A-Za-z_]\w+", lw) and re.fullmatch(r"[A-Za-z_]\w+", rw_) \
                and not {lw.lower(), rw_.lower()} & (MATH_NAMES | POWER_NAMES):
            return m.group()
        return "\x02"
    t = re.sub(r"(?:(?<=[\w)\]])\*\*|(?<=[\w)\]])\s+\*\*\s+)(?=[\w(])", power2, t)
    t = re.sub(r"\x02\s*\(([^()]*)\)", r" to the power \1 ", t)
    t = re.sub(r"\x02\s*2\b", " squared", t)
    t = re.sub(r"\x02\s*3\b", " cubed", t)
    t = re.sub(r"\x02\s*(\w+)", r" to the power \1", t)
    t = re.sub(pw + r"\(([^()]*)\)", r" to the power \1 ", t)                        # e^(x+1)
    t = re.sub(pw + r"2\b", " squared", t)
    t = re.sub(pw + r"3\b", " cubed", t)
    t = re.sub(pw + r"(\w+)", r" to the power \1", t)
    t = t.replace("\x01", "^")
    t = t.translate(SUB)
    for a, b in SYMBOLS:
        t = t.replace(a, b)
    t = SPACED_DASH.sub(dash, t)  # again, now "y - ŷ" reads "y - y hat"
    t = re.sub(r"(?<=\S)\s*(?<![<>])>(?![<>])\s*(?=\S)", " is greater than ", t)  # a "<<" left above stays
    t = re.sub(r"(?<=\S)\s*(?<![<>])<(?![<>]|-[\d.])\s*(?=\S)", " is less than ", t)
    t = UNIT_PER.sub(r"\1 per \2", t)                                           # m/s -> m per s
    # a slash after a single letter or a bracket is "over" (x/y, n/2, (a + b)/2), and between numbers in a fraction
    # with a one-digit bottom (1/3); words keep theirs, and "3/15" (a date?) is left for the script gate
    # (not in a sentence about a day: "The deadline is 1/3." may be the 1st of March, or January the 3rd; the gate asks)
    # (each sentence is read for a day once, not once per fraction)
    cuts = [0] + [k.end() for k in re.finditer(r"[.?!]\s", t)] + [len(t) + 1]
    dated = [bool(_day_named(t[x:y])) for x, y in zip(cuts, cuts[1:])]

    def over(m):
        k = bisect.bisect_right(cuts, m.start()) - 1
        # ("until" or "since" right before it makes a date only where it ends its clause: "Logs are kept until
        # 1/5." is a day, "Wait until 1/3 remains" a share)
        # (and not in a sentence about a share or a size: "Keep halving until 1/8.", "The tank drains until 1/4.")
        ends = re.match(r"\d\s*(?:[.,;!?)]|$)", t[m.end():]) and not (SHARE_WORDS.search(t[cuts[k]:cuts[k + 1]])
                                                                     and int(m.group(1)) < int(t[m.end()]))
        if (dated[min(k, len(dated) - 1)] or DATE_BEFORE.search(t[max(0, m.start() - 30):m.start()])
                or (ends and re.search(r"\b(?:until|till|since)\s*$", t[max(0, m.start() - 12):m.start()], re.I))) \
                and not re.match(r"\d\s+of\b", t[m.end():]):
            return m.group()
        return m.group(1) + " over "
    t = re.sub(r"(?<![\w/])(\d+)\s*/\s*(?=\d(?![\d/])|\()", over, t)        # 1/3, 1/(1 + x); "3/15" is left
    t = re.sub(r"(?<![\w/])([A-Za-z])\s*/\s*(?=\d|[A-Za-z]\b|\()", r"\1 over ", t)
    t = re.sub(r"\)\s*/\s*(?=[\w(])", ") over ", t)
    # !visited, flag=!visited, return!ok ("!=" is gone by now)
    t = re.sub(r"(?:(?<=^)|(?<=[\s(,]))!!(?=[A-Za-z_(])", "not not ", t)            # !!value: JavaScript's to-boolean
    t = re.sub(r"(?<==)!!(?=[A-Za-z_(])", " not not ", t)
    t = re.sub(r"(?:(?<=^)|(?<=[\s(]))!(?=[A-Za-z_(])", "not ", t)
    t = re.sub(r"(?:(?<=[=,&|+*/<>-])|(?<=\w:)|(?<=\breturn))!(?=[A-Za-z_(])", " not ", t)  # not (?!u) or :!ls
    t = re.sub(r"(?<=[\w)\]])\s*=\s*(?=[\w(−-])", " equals ", t)
    t = re.sub(r"(?<=[\w)])\s*\+\s*(?=[\w(−-])", " plus ", t)
    # a * b and 2*3 are times; "int *p" and "*p = 5" are C pointers, left for the script gate to ask about
    t = re.sub(r"(?<=[\w)])\s+\*\s+(?=[\w(−-])|(?:(?<=\d)|(?<=\b[A-Za-z])|(?<=\)))\*(?=\d|[A-Za-z]\b|\()", " times ", t)
    t = re.sub(r"(?:(?<![\w.])([A-Za-z_]\w*)|(?<=[)\]]))\s*%=\s*", lambda m: (m.group(1) or "") + " modulo equals ", t)                    # x %= 2
    # n % 2 and i % width are the remainder; "50 % of people" and 2.5% stay a share
    t = re.sub(r"(?<=[\w)\]])(?:%|\s+%\s+)(?=\d|\(|[A-Za-z]\b|[A-Za-z_]\w*[\d_])", " modulo ", t)
    t = re.sub(r"(?<=\d)\s*%", " percent", t)
    t = re.sub(r"(?<=[A-Za-z_)\]])(?:%|\s+%\s+)(?=[A-Za-z_(])", " modulo ", t)
    t = re.sub(r"(?<=\w)\s*%", " percent", t)
    # 10°C is "10 degrees Celsius": a scale said in full, which the speech check holds beside its number
    t = re.sub(r"(?<=\d)\s*°\s*([CFK])\b", lambda m: " degrees " + {"C": "Celsius", "F": "Fahrenheit", "K": "kelvin"}[m.group(1)], t)
    t = re.sub(r"(?<=\d)\s*°", " degrees", t)
    t = t.translate({14: "<<=", 15: ">>=", 4: "<=>", 5: ">", 6: "<", 7: "%"})   # (a % left: percent or modulo, asked)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\s+(?!\.{1,2}/)([.,;:!?])", r"\1", t)                     # not "./a.out"



def say_map(say, lang=None):
    """Where each word of `say` starts in spoken(say): [[say index, spoken index], ...] at the word starts whose
    spoken prefix is the start of the whole line's. The kits use it to time a phrase written as in `say` ("0.5")
    at its place in the voice ("zero point five")."""
    full, out = spoken(say, lang), [[0, 0]]
    for m in re.finditer(r"\S+", say):
        if not m.start():
            continue
        # (the line before this word, read as the voice reads it, is the start of the whole line's reading: the word
        # starts after it, "Retry after 2s, 4s," before "8s")
        pre = spoken(say[:m.start()].rstrip(), lang).rstrip()
        at = len(pre) + 1 if pre and full.startswith(pre) and full[len(pre):len(pre) + 1] == " " else None
        if at is None:
            # (or the line up to this word's end ends with this word as read alone: "p = 0.5" ends with "zero point
            # five")
            upto, alone = spoken(say[:m.end()], lang), spoken(m.group(), lang).rstrip(".,;:!?")
            upto = upto.rstrip(".,;:!?")
            if alone and full.startswith(upto) and upto.endswith(alone):
                at = len(upto) - len(alone)
        if at is not None and at >= out[-1][1] and m.start() > out[-1][0]:
            out.append([m.start(), at])
    return out

HOMOPHONE = {"to": "two", "too": "two", "for": "four", "won": "one", "ate": "eight", "oh": "zero", "nought": "zero"}
# the count words whisper may spell another way ("a pear of pointers"): the same sound to the speech check only
COUNT_HOMOPHONE = {"pear": "pair", "pare": "pair", "duel": "dual", "pears": "pairs"}
ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}
SCALE_WORDS = {"hundred", "thousand", "million", "billion", "trillion"}
# words whose loss or change alters the maths: a diff touching one is a number error, whatever the WER
NUMBER_WORDS = (set(DIGIT[:1] + DIGIT[2:] + TEENS + TENS[2:]) | SCALE_WORDS
                | {"half", "quarter", "squared", "cubed", "greater", "less", "least", "most", "not", "equal", "equals",
                   "minus", "plus", "times", "divided", "percent", "modulo", "power", "positive", "negative", "infinity", "true", "false",
                   "factorial", "factorials"}
                | {"first", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "last"}
                | {"eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth",
                   "nineteenth", "twentieth", "thirtieth", "fortieth", "fiftieth", "sixtieth", "seventieth", "eightieth",
                   "ninetieth", "hundredth", "thousandth", "millionth"})  # "second" is also a unit of time: left out
# words that are maths only next to a number: "zero point five", "1 over 3", "one thousand" (not "key point",
# "move over")
NEAR_NUMBER = {"one", "point", "over"}
# a bound on a number ("up to five", "at most five", "five or more"): heard without it, the count is exact
SPEECH_BOUND = {"up", "most", "least", "under", "below", "above", "beneath", "max", "maximum", "min", "minimum", "fewer",
                "less", "more", "greater", "within", "exceed", "exceeds", "exceeding"}
# words that count without a digit ("both pointers", "a single pass", "a pair of nodes")
# ("once" too: "Run the loop once" heard "Run the loop" has lost how many times)
SPEECH_COUNT = {"both", "single", "pair", "pairs", "couple", "twin", "twins", "dual", "trio", "dozen", "once"}
# a lost "no" or "never" reverses the line however few words it is ("Use no more than five" heard "Use more than five")
SPEECH_NOT = {"no", "never", "none", "nothing", "nobody", "noone", "neither", "nor"}
# a lost factor changes the amount: "Use twice the memory" heard "Use the memory"
# a price's or a share's unit: "$500" heard as "500" has lost what the number counts
SPEECH_UNIT = {"dollar", "dollars", "cent", "cents", "pound", "pounds", "pence", "penny", "euro", "euros", "yen",
               "percent"}
SPEECH_FACTOR = {"twice", "thrice", "double", "doubles", "doubled", "doubling", "triple", "triples", "tripled",
                 "quadruple", "halve", "halves", "halved", "halving"}
# "second" is the ordinal after these ("the second element"); after "a" only before a noun ("a second node", not
# "wait a second then"); a length of time otherwise ("every second")
SECOND_AFTER = {"the", "its", "their", "our", "my", "your", "his", "her", "this", "that"}
# "one" counts things ("one stop", "only one path") unless it stands for a thing: "the one", "each one of these",
# "one of the edges", "no one", "one another"
ONE_NOT_AFTER = {"the", "each", "this", "that", "which", "every", "no", "any", "some", "another", "a", "your", "my",
                 "its", "their", "our", "right", "wrong", "new", "old", "big", "small", "last", "next", "other"}
ONE_NOT_BEFORE = {"of", "another", "day"}
# in the other languages Kokoro speaks with spaces between words, the words a slip on reverses the line: negations
# and comparisons (their numbers are digits the engine reads itself, compared as written)
KEY_WORDS = {"es": {"no", "nunca", "ni", "jamás", "nada", "más", "menos", "mayor", "menor"},
             "fr": {"ne", "pas", "non", "jamais", "rien", "plus", "moins", "supérieur", "inférieur"},
             "it": {"non", "mai", "né", "niente", "più", "meno", "maggiore", "minore"},
             "pt": {"não", "nunca", "nem", "nada", "mais", "menos", "maior", "menor"},
             "hi": {"नहीं", "नही", "न", "मत", "कभी", "ज़्यादा", "ज्यादा", "अधिक", "कम"},
             # one character each (tokens with chars): not, none, most, big, small, more, less, left, right, up, down
             "cmn": set("不没无非未最大小多少左右前后上下零〇一二三四五六七八九十百千万两"),
             "zh": set("不没无非未最大小多少左右前后上下零〇一二三四五六七八九十百千万两"),
             "ja": set("無不非未最大小多少左右前後上下以零〇一二三四五六七八九十百千万")}


# ---- number words in the other languages Kokoro speaks with spaces (Spanish, French, Portuguese, Italian)


def _unaccent(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _forms(code):
    """Every way the language writes 0 to 999, as {value: {spelling, ...}} (unaccented, hyphens as spaces)."""
    f = {}
    if code == "es":
        u = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis " \
            "diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres veinticuatro veinticinco veintiseis " \
            "veintisiete veintiocho veintinueve".split()
        for n, w in enumerate(u):
            f[n] = {w}
        f[1] |= {"un", "una"}; f[21] |= {"veintiun", "veintiuna"}
        tens = dict(zip(range(30, 100, 10), "treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()))
        for t, w in tens.items():
            f[t] = {w}
            for k in range(1, 10):
                f[t + k] = {f"{w} y {x}" for x in f[k]}
        hund = {1: {"ciento"}, 2: {"doscientos", "doscientas"}, 3: {"trescientos", "trescientas"},
                4: {"cuatrocientos", "cuatrocientas"}, 5: {"quinientos", "quinientas"}, 6: {"seiscientos", "seiscientas"},
                7: {"setecientos", "setecientas"}, 8: {"ochocientos", "ochocientas"}, 9: {"novecientos", "novecientas"}}
        for h, ws in hund.items():
            f[100 * h] = {"cien"} if h == 1 else set(ws)
            for r in range(1, 100):
                f[100 * h + r] = {f"{w} {x}" for w in ws for x in f[r]}
    elif code == "fr":
        u = "zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
        for n, w in enumerate(u):
            f[n] = {w}
        f[1] |= {"une"}
        for k in (7, 8, 9):
            f[10 + k] = {f"dix {u[k]}"}
        tens = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}
        for t, w in tens.items():
            f[t] = {w}
            f[t + 1] = {f"{w} et un", f"{w} et une", f"{w} un"}
            for k in range(2, 10):
                f[t + k] = {f"{w} {x}" for x in f[k]}
        for k in range(10, 20):  # soixante-dix ... soixante-dix-neuf
            f[70 + k - 10] = {f"soixante {x}" for x in f[k]} | ({"soixante et onze"} if k == 11 else set())
        for k in range(0, 20):
            f[80 + k] = {f"quatre vingt{'s' if k == 0 else ''} {x}".strip() for x in (f[k] if k else {""})}
        f[80] |= {"quatre vingt"}  # before mille
        for t, w in ((70, "septante"), (80, "huitante"), (80, "octante"), (90, "nonante")):  # Belgium, Switzerland
            f[t] |= {w}
            for k in range(1, 10):
                f[t + k] |= {f"{w} {x}" for x in f[k]} | ({f"{w} et un"} if k == 1 else set())
        for h in range(1, 10):
            head = "cent" if h == 1 else f"{u[h]} cent"
            f[100 * h] = {head} | ({head + "s"} if h > 1 else set())
            for r in range(1, 100):
                f[100 * h + r] = {f"{head} {x}" for x in f[r]}
    elif code == "pt":
        u = "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezasseis dezassete " \
            "dezoito dezanove".split()
        for n, w in enumerate(u):
            f[n] = {w}
        f[1] |= {"uma"}; f[2] |= {"duas"}; f[14] |= {"quatorze"}
        f[16] |= {"dezesseis"}; f[17] |= {"dezessete"}; f[19] |= {"dezenove"}
        tens = dict(zip(range(20, 100, 10), "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()))
        for t, w in tens.items():
            f[t] = {w}
            for k in range(1, 10):
                f[t + k] = {f"{w} e {x}" for x in f[k]}
        hund = {1: {"cento"}, 2: {"duzentos", "duzentas"}, 3: {"trezentos", "trezentas"}, 4: {"quatrocentos", "quatrocentas"},
                5: {"quinhentos", "quinhentas"}, 6: {"seiscentos", "seiscentas"}, 7: {"setecentos", "setecentas"},
                8: {"oitocentos", "oitocentas"}, 9: {"novecentos", "novecentas"}}
        for h, ws in hund.items():
            f[100 * h] = {"cem"} if h == 1 else set(ws)
            for r in range(1, 100):
                f[100 * h + r] = {f"{w} e {x}" for w in ws for x in f[r]}
    elif code == "it":
        u = "zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici " \
            "diciassette diciotto diciannove".split()
        for n, w in enumerate(u):
            f[n] = {w}
        f[1] |= {"un", "una"}
        tens = dict(zip(range(20, 100, 10), "venti trenta quaranta cinquanta sessanta settanta ottanta novanta".split()))
        for t, w in tens.items():
            f[t] = {w}
            for k in range(1, 10):
                f[t + k] = {(w[:-1] if k in (1, 8) else w) + u[k]}
        for h in range(1, 10):
            head = "cento" if h == 1 else u[h] + "cento"
            f[100 * h] = {head}
            for r in range(1, 100):
                f[100 * h + r] = {head + x for x in f[r] if x not in ("un", "una")} | (
                    {head[:-1] + x for x in f[r]} if str(r).startswith("8") else set())  # centotto
    return f


ARTICLE = {"un", "una", "uno", "une", "um", "uma"}
LIST_JOIN = {"y", "e", "o", "u", "et", "ou", "ed", ",", ";"}
# Hindi 0 to 99 (each its own word), the scales, and other spellings (छः for छह, पन्द्रह for पंद्रह)
HI_WORDS = """शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस
चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस
इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन
सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर
पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे
इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split()


def _hi_norm(w):
    """A Hindi word with the spellings that vary taken out: no nukta (हज़ार is हजार), ँ as ं (पाँच is पांच)."""
    return w.replace("\u093c", "").replace("\u0901", "\u0902")


HI_VALUE = {_hi_norm(w): n for n, w in enumerate(HI_WORDS)} | {_hi_norm(w): n for w, n in (
    ("छः", 6), ("छे", 6), ("पन्द्रह", 15), ("नौं", 9), ("उन्तीस", 29), ("उनचालीस", 39), ("उन्चास", 49), ("इक्यान्वे", 91))}
HI_SCALE = {"सौ": 100, "हजार": 1000, "लाख": 10 ** 5, "करोड": 10 ** 7}


def _hi_runs(ws):
    """[(start, end, value)] for the Hindi number words in ws: "दो सौ पचास" is 250, "तीन हज़ार" 3000."""
    out, i = [], 0
    norm = [_hi_norm(w) for w in ws]
    while i < len(ws):
        if norm[i] not in HI_VALUE and norm[i] not in HI_SCALE:
            i += 1
            continue
        total, cur, j, small = 0, 0, i, False
        while j < len(ws):
            w = norm[j]
            if w in HI_VALUE:
                if small:
                    break                                               # "पांच छह": two numbers
                cur, small = cur + HI_VALUE[w], True
            elif w == "सौ":
                cur, small = (cur or 1) * 100, False
            elif w in HI_SCALE:
                total, cur, small = total + (cur or 1) * HI_SCALE[w], 0, False
            else:
                break
            j += 1
        out.append((i, j, total + cur))
        i = j
    return out
DECIMAL_WORD = {"es": {"coma", "punto"}, "fr": {"virgule"}, "it": {"virgola"}, "pt": {"vírgula", "virgula"}}  # also "a": counted only before a thousand
THOUSAND = {"es": {"mil"}, "fr": {"mille", "mil"}, "pt": {"mil"}, "it": {"mille", "mila"}, "hi": {"हज़ार", "हजार"}}
CONNECT = {"es": set(), "fr": {"et"}, "pt": {"e"}, "it": set()}  # "mil e quinhentos", "mille et un"
_TABLES = {}


def _table(code):
    if code not in _TABLES:
        t = {}
        for n, ws in _forms(code).items():
            for w in ws:
                t[tuple(w.split())] = n
        _TABLES[code] = t
    return _TABLES[code]


def _it_word(w):
    """An Italian number written as one word ("duemilatrecentoventuno"): its value, or None."""
    t = _table("it")
    if (w,) in t:
        return t[(w,)]
    m = re.fullmatch(r"(?:mille|(.+?)mila)(.*)", w)
    if not m:
        return None
    k = t.get((m.group(1),), None) if m.group(1) else 1
    r = t.get((m.group(2),), None) if m.group(2) else 0
    return None if k is None or r is None or (m.group(1) and k < 2) else k * 1000 + r


def number_runs(ws, code):
    """[(start, end, value)] for the number words in ws (lower case words) of language code: "dos mil quinientos"
    is 2500, "vingt et un" 21, "duemilauno" 2001. An article form (un, una, um...) alone is not a number."""
    if code == "hi":
        return _hi_runs(ws)
    if code not in THOUSAND:
        return []
    t, out, i = _table(code), [], 0
    norm = [_unaccent(w) for w in ws]
    while i < len(ws):
        if code == "it":
            v, j = _it_word(norm[i]), i + 1
            if v is not None and not (norm[i] in ARTICLE):
                # written apart, as a transcript may: "due mila", "mille cinquecento"
                if v < 1000 and j < len(norm) and norm[j] in ("mila", "mille"):
                    v, j = v * 1000, j + 1
                if v >= 1000 and v % 1000 == 0 and j < len(norm):
                    r = _it_word(norm[j])
                    if r is not None and r < 1000 and norm[j] not in ARTICLE:
                        v, j = v + r, j + 1
                out.append((i, j, v))
            i = j
            continue

        def small(j):  # the longest 0-999 spelling at j
            for L in range(min(7, len(norm) - j), 0, -1):
                if tuple(norm[j:j + L]) in t:
                    return L, t[tuple(norm[j:j + L])]
            return 0, None
        L, v = small(i)
        j = i + L
        if j < len(norm) and norm[j] in THOUSAND[code] and (v is None or v > 0):
            v, j = (v or 1) * 1000, j + 1
            k = j + (1 if j < len(norm) and norm[j] in CONNECT[code] else 0)
            L2, r = small(k)
            if L2 and r is not None:
                v, j = v + r, k + L2
        if v is None or (j - i == 1 and norm[i] in ARTICLE):
            i += 1
            continue
        out.append((i, j, v))
        i = j
    return out
HTML_TAGS = set("a abbr article aside audio b body br button canvas code div em footer form h1 h2 h3 h4 h5 h6 head "
                "header hr html i iframe img input label li link main meta nav ol option p pre script section select "
                "small span strong style sub sup svg table tbody td template textarea th thead title tr u ul video".split())
# Spanish, Italian and Portuguese group thousands with a dot ("1.500 usuarios" is mil quinientos) and write a decimal
# with a comma; "1.500" may still be code's 1.5, so a written line keeps both values and the speech check (whisper
# writes "2.000" for "dos mil") reads the thousands
DOT_THOUSANDS = {"es", "it", "pt"}
DOT_GROUPS = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:\.\d{3})+(?![\d.,]\d|\d)")  # 0.001 is a decimal
SEP_GROUPS = re.compile(r"(?<![\d.,])\d{1,3}(?:[.,]\d{3})+(?![\d.,]\d|\d)")
THOUSANDS_SPACE = re.compile(r"(?<![\d.,])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?![\d.,]\d|\d)")  # 2 000 000
SOFT = "\x01"  # tags a number said in words in another language (number_runs)
MARK = "ŉ"  # a letter no English text has, tagging words made from digits (they are numbers, whatever they spell)


def ordinal_words(n):
    w = number_words(n).split()
    last = w[-1]
    w[-1] = ORDINAL.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return " ".join(w)


def tokens(text, lang=None, chars=False):
    """[(word, is_number)] in comparison form: spoken, lower case, every number as words, punctuation gone,
    homophones of digits folded ("to" heard for "2"). is_number marks the words a number error is made of."""
    eng = english(lang)
    t = spoken(text, lang).lower()
    if eng:  # one form for a negation however it is written or heard: isn't = is not, can't = cannot = can not
        t = re.sub(r"\bcan['\u2019]t\b|\bcannot\b", "can not", t)
        t = re.sub(r"\bwon['\u2019]t\b", "will not", t)
        t = re.sub(r"n['\u2019]t\b", " not", t)
        t = re.sub(r"\bno[\s-]one\b", "noone", t)                               # no one = no-one = noone
        t = re.sub(r"\bno\s+body\b", "nobody", t)
        t = re.sub(r"\bper\s+cent\b", "percent", t)
        t = re.sub(r"\ba second(?=\s*[,.;:!?)\u2013\u2014])", "a second_", t)          # "Hold on a second, look": a time
        t = re.sub(r"(?<=\d)\s*[-–]\s*(?=\d)", " to ", t)                     # whisper writes "2 to 7" as 2-7
        t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)                               # 1,000,000
        if chars:  # one spelling for words whisper writes either way: "alright", "forwards"
            t = re.sub(r"\balright\b", "all right", t)
            t = re.sub(r"\b(forward|backward|toward|upward|downward|onward)s\b", r"\1", t)
        if chars:  # whisper's "in valid", "un sorted" are the word the voice said
            t = re.sub(r"\b(un|in|im|ir|il|dis)\s+([a-z]+)\b",
                       lambda m: m.group(1) + m.group(2) if m.group(1) + m.group(2) in NEG_ADJ else m.group(), t)
        if chars:  # a glued "Ns" that counts has a plural, not a unit: "Flip the 0s to 1s" heard "Flip the zero to
            # one" is a word slip, not two seconds lost
            t = GLUED_S.sub(lambda m: m.group()[:-1] + " plural_s" if count_s(t, m.start(), m.end()) else m.group(), t)
        if chars:  # whisper's "8 GB", "200 ms", "5 meters" are the voice's "8 gigabytes", "200 milliseconds", "5 metres"
            t = re.sub(r"(\d|\b(?:" + "|".join(NUMBER_WORDS) + r"))\s?(kb|mb|gb|tb|ms|ns|km|kg|mg|cm|mm|s|secs?|mins?|hrs?)\b"
                       r"(?!['\u2019])", lambda m: m.group(1) + " " + UNIT_OF[m.group(2)][1] + "s", t)
            t = re.sub(r"\b(kilo|centi|milli)?meter(s?)\b", r"\1metre\2", t)
            # a rate written short or said in full: "60 mph" is "60 miles per hour", "100 Mbps" "100 megabits per second"
            t = re.sub(r"\b([kmgt])bps\b", lambda m: {"k": "kilo", "m": "mega", "g": "giga", "t": "tera"}[m.group(1)]
                       + "bits per second", t)
            t = re.sub(r"\bmph\b", "miles per hour", t)
            t = re.sub(r"\bkph\b|\bkm/h\b", "kilometres per hour", t)
        if chars:  # how whisper writes money it heard right: "500 dollar", "5 lbs", "three pounds fifty" for £3.50
            t = re.sub(r"\blbs?\b", "pounds", t)
            t = re.sub(r"\b(us|ca|au|nz|hk|sg)\$\s?(\d[\d,]*(?:\.\d+)?)", r"\2 \1 dollars", t)  # "US$500" for 500 US dollars
            t = re.sub(r"\b(dollar|pound|euro|cent)s\b", r"\1", t)
            t = re.sub(r"\bpennies\b", "penny", t)
            amount = r"(\s+(?:\d+|[a-z]+(?:[\s-][a-z]+)?))"
            t = re.sub(r"\b(dollar|pound|euro)\s+and" + amount + r"(?=\s+(?:pence|cent)\b)", r"\1\2", t)
            t = re.sub(r"\b(dollar|pound|euro)" + amount + r"\s+(?:pence|cent)\b", r"\1\2", t)
        t = re.sub(r"(\d+)(st|nd|rd|th)\b", lambda m: " ".join(MARK + w for w in ordinal_words(int(m.group(1))).split()), t)
        t = re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])", lambda m: f"{m.group(1)} point {' '.join(m.group(2))}", t)
        t = re.sub(r"\d+", lambda m: " " + " ".join(MARK + w for w in (
            number_words(int(m.group())) if len(m.group()) <= 15 else " ".join(DIGIT[int(c)] for c in m.group())
        ).split()) + " ", t)
        t = t.replace("=", " equals ")
    else:
        t = THOUSANDS_SPACE.sub(lambda m: re.sub(r"\D", "", m.group()), t)   # "2 000" is read "deux mille"
        # and "2.000" "dos mil": a group of three after a dot or a comma is joined however it is written, since
        # whisper picks the mark ("0,001" for "0.001", "3,141" for "3.141")
        t = SEP_GROUPS.sub(lambda m: re.sub(r"[.,]", "", m.group()), t)
        t = re.sub(r"\d+", lambda m: f" {MARK}{m.group()} ", t)
    t = t.replace("-", " ")
    # punctuation goes; a mark that is part of a letter stays (Hindi दिन is not दीन)
    t, kept = unicodedata.normalize("NFC", t), []
    for c in t:  # a mark stays only on a letter (not an emoji's variation selector)
        mark = unicodedata.category(c)[0] == "M"
        kept.append(c if c.isalnum() or c == "_" or c.isspace() or (mark and kept and (kept[-1].isalpha()
                    or unicodedata.category(kept[-1])[0] == "M")) else " ")
    t = "".join(kept)
    # Japanese and Chinese put no spaces between words: for the speech check (chars) each character is a word, so
    # one slip is one error. Captions keep the run whole, so a different sentence is not 70% the same characters
    raw = [p for w in t.split() for p in (re.findall(CJK + "|[^" + CJK[1:-1] + "]+", w) if chars else [w])]
    code = str(lang).lower().split("-")[0]
    if not eng and code in THOUSAND:  # "dieciséis" heard for a written 16 is the same number: one word "16"
        runs, plain = {i: (j, v) for i, j, v in number_runs([w.lstrip(MARK) for w in raw], code)}, []
        k = 0
        while k < len(raw):
            if raw[k].startswith(MARK) and raw[k][1:].isdigit() and k + 1 in runs and raw[k + 1] in THOUSAND[code]:
                v, k = int(raw[k][1:]) * 1000 + runs[k + 1][1] - 1000, runs[k + 1][0]  # "5 mil" read "cinco mil"
                if v % 1000 == 0 and k < len(raw) and re.fullmatch(MARK + "[0-9]{1,3}", raw[k]) and not (
                        k + 1 < len(raw) and raw[k + 1] in THOUSAND[code]):  # "3 mil 500" is 3500; "5 mil 10 mil" two
                    v, k = v + int(raw[k][1:]), k + 1
                plain.append(MARK + str(v))
            elif k in runs and not raw[k].startswith(MARK):
                plain.append(SOFT + str(runs[k][1]))
                k = runs[k][0]
            else:
                plain.append(raw[k])
                k += 1
        raw = plain
    out = []
    for k, w in enumerate(raw):
        num = w.startswith(MARK)
        w = w.lstrip(MARK)
        if eng:
            nxt = raw[k + 1].lstrip(MARK) if k + 1 < len(raw) else ""
            if w == "a" and nxt in SCALE_WORDS:
                w = "one"                                                       # "a million" is "1 million"
            elif not num:
                # a homophone is the same sound only to the speech check: a caption's "to" is not the voice's "two"
                # ("up to" keeps its "to": it is a bound, not "up two")
                w = (HOMOPHONE.get(w, COUNT_HOMOPHONE.get(w, w)) if w != "know" else "no") if chars and not (
                    w == "to" and k and raw[k - 1] == "up") else w
            # a money or percent word counts beside a number ("500 dollars"), not alone ("the cent symbol")
            # and so does a unit of time, size, length or weight ("five seconds" heard "five minutes")
            # (or one word away: "five hundred US dollars"; or after "a": "a dollar and a half")
            unit = (w in SPEECH_UNIT or w in SPEECH_MEASURE) and (any(
                0 <= j < len(raw) and (raw[j].startswith(MARK) or raw[j] in NUMBER_WORDS) for j in (k - 2, k - 1, k + 1, k + 2))
                or (w in SPEECH_UNIT and k and raw[k - 1] in ("a", "an", "one")))
            logic = w in ("and", "or") and 0 < k < len(raw) - 1 and _letter(raw[k - 1]) and _letter(raw[k + 1])  # A and B
            # ("once" that opens a clause is "when": "Once the loop ends" heard "When the loop ends" is no count lost)
            count = w in SPEECH_COUNT and not (w == "once" and (not k or raw[k - 1] in ("and", "but", "so", "that")))
            num = num or (w in NUMBER_WORDS or w in SPEECH_NOT or w in SPEECH_FACTOR or unit or count
                          or w in DIRECTION) and raw[k] == w  # a folded homophone ("to") is not one
            # "a and b": an error only against the other one ("a or b"), not whisper's "a in b" (speechcheck.compare)
            num = num or ("logic" if logic else False)
        else:
            if w.startswith(SOFT):  # a number word ("sei" is also "you are": see speechcheck.compare)
                w, num = w[1:], "soft"
            num = num or w in KEY_WORDS.get(code, ())
        out.append([w, num])
    if eng:  # "point", "over", "one" are numbers when a number stands next to them
        digits = [n is True and (w in NUMBER_WORDS or w in UNIT_VALUE) for w, n in out]
        for k, (w, num) in enumerate(out):
            # a bound before a number ("up to five", "at most 5", "more than 5"), or "or more" after one
            # ("up" only in "up to": "set up three servers" and "ends up at five" hold no bound)
            up_to = w != "up" or (k + 1 < len(out) and out[k + 1][0] == "to")
            # (and "and above", "or more" after one, with its "and" or "or": "five or more" heard "five more")
            after = k >= 2 and out[k - 1][0] in ("or", "and") and any(digits[max(0, k - 3):k - 1]) and w in AND_UP | AND_DOWN \
                and (out[k - 1][0] == "or" or _and_bound(w, out[k + 1][0] if k + 1 < len(out) else "")) \
                and not any(digits[k + 1:k + 2]) and not (k + 1 < len(out) and out[k + 1][0] in ("to", "two", "by")
                                                         and not out[k + 1][1])   # a move: "and down to 0"
            if not num and (w in SPEECH_BOUND and up_to and any(digits[k + 1:k + 4]) or after):
                out[k][1] = True
                if after:
                    out[k - 1][1] = True
                continue
            if not num and w in NEAR_NUMBER and any(0 <= j < len(out) and (
                    (out[j][1] and out[j][0] not in NEAR_NUMBER) or (w == "over" and len(out[j][0]) == 1
                                                                     and out[j][0] not in ("a", "i")))
                    for j in (k - 1, k + 1)):
                out[k][1] = True
            elif not num and w == "second" and (k == 0 or out[k - 1][0] in SECOND_AFTER or (
                    out[k - 1][0] == "a" and k + 1 < len(out) and out[k + 1][0] not in A_SECOND_BEFORE
                    and not (k >= 2 and out[k - 2][0] in A_SECOND_AFTER))):
                out[k][1] = True                                                # "the second element", "a second node"
            elif not num and w == "one" and (k == 0 or out[k - 1][0] not in ONE_NOT_AFTER) and (
                    k + 1 >= len(out) or out[k + 1][0] not in ONE_NOT_BEFORE):
                out[k][1] = True
    return [("second" if w == "second_" else w, n) for w, n in out]


def words(text, lang=None):
    """Comparison form (see tokens): the words alone."""
    return [w for w, _ in tokens(text, lang)]


# ---- what a caption must keep from its voice: meaning words and number values (the script gate, vstate.py)
NOT_WORDS = {"not", "no", "never", "neither", "nor", "non", "none", "nothing", "nobody", "noone"}
# a word that is its base word's 'not': "invalid" is "not valid", so "The path is invalid" and "The path is not
# valid" agree and "The path is valid" contradicts both
NEG_ADJ = set("""invalid unsorted unvisited unbalanced incorrect impossible undefined unreachable unstable unequal unsafe
unlikely unnecessary incomplete inconsistent unbounded unordered unweighted undirected immutable illegal inactive
inaccessible unused unchanged irrelevant unmatched unsolved unseen unavailable unsupported disabled disconnected
unconnected insecure inefficient infeasible invisible unfinished unresolved uncommitted unacceptable unaligned
unallocated uninitialized unreached unfilled unmarked unchecked unlabeled unlabelled unsafe untrusted""".split())
NEG_BASE = {"disabled": "enabled", "unequal": "equal"}
# what a NEG_ADJ word may be said as without a 'not': "The answer is incorrect" and "The answer is wrong" agree. Any
# other word in its place is news: "Dropout is disabled" against "Dropout is active", "unequal" against "the same"
NEG_ALIKE = set("wrong bad broken off false missing absent".split())
NEG_SYN = {"incorrect": "mistaken", "invalid": "illegal bogus malformed", "illegal": "forbidden banned invalid",
           "unsorted": "jumbled shuffled random messy scrambled mixed", "unordered": "random jumbled shuffled",
           "unvisited": "new fresh unseen", "unseen": "new hidden", "unbalanced": "lopsided skewed uneven",
           "unequal": "different uneven", "unsafe": "dangerous risky", "insecure": "dangerous risky",
           "unlikely": "rare improbable", "unnecessary": "needless optional redundant", "unstable": "shaky",
           "incomplete": "partial unfinished", "unfinished": "partial incomplete", "inconsistent": "contradictory",
           "unbounded": "infinite endless limitless", "immutable": "fixed frozen constant read_only",
           "inactive": "idle dormant disabled", "disabled": "inactive", "unused": "idle free spare empty",
           "unchanged": "same identical intact", "irrelevant": "unrelated", "unavailable": "gone down busy",
           "disconnected": "offline cut", "unconnected": "separate isolated", "invisible": "hidden",
           "unreachable": "isolated cut", "undefined": "unknown unset", "impossible": "cannot",
           "unfilled": "empty blank", "uninitialized": "unset empty", "unmarked": "blank plain",
           "unlabeled": "blank plain", "unlabelled": "blank plain", "untrusted": "suspect"}
NEG_SYN |= {"inefficient": "slow wasteful costly expensive", "invalid": "illegal bogus malformed out_of_range out_of_bounds",
            "unstable": "shaky diverges diverge diverging erratic noisy", "unnecessary": "needless optional redundant skip",
            "undefined": "unknown unset garbage anything", "disconnected": "offline cut separate split pieces",
            "unreachable": "isolated cut separate", "unsorted": "jumbled shuffled random messy scrambled mixed out_of_order"}
# (a phrase is joined with "_": "in range" and "in order" say the opposite of "out of range", "out of order")
NEG_SYN = {k: set(v.split()) for k, v in NEG_SYN.items()}


NOT_SKIP = set("""a an the be is are was were it its this that to do does did have has had any at all so we you they i
can will would should must need really quite very even just yet ever been being been one ones of in on""".split())


def _not_turned(text, other, lang=None):
    """Whether `text` says 'not' of something `other` says plainly: an "invalid" whose "valid" stands un-negated in
    `other`, or a "not sorted" whose "sorted" does. An answer's "No,", a question's "or not" and "neither ... nor"'s
    "nor" are left out. A word counts as negated within two words after a 'not', or after "or" following one."""
    ws, ow = words(text, lang), words(other, lang)
    negs = NOT_WORDS | NEG_ADJ
    # a 'not' holds to the end of its clause: "Not valid but safe", "Don't stop; skip" say "safe" and "skip" plainly
    clauses = lambda t: [w for part in re.split(r"[,;:.!?\u2014]|\s[-\u2013]\s", str(t))  # noqa: E731
                         for w in words(part, lang) + ["|"]]
    wc, oc = clauses(text), clauses(other)

    def plain(w, seq):
        seq = oc if seq is ow else wc if seq is ws else seq
        forms = _verb_forms(w) if len(w) > 2 and w.isalpha() else {w}  # "doesn't rise" against "it rises"
        for k, x in enumerate(seq):
            if x not in forms:
                continue
            j, held = k - 1, False
            while j >= 0 and j >= k - 3 and seq[j] not in ("|", "but", "yet", "so", "though", "although", "whereas"):
                if seq[j] in NOT_WORDS:
                    held = True
                    break
                j -= 1
            if not held and not (k >= 2 and seq[k - 1] == "or" and any(y in negs for y in seq[max(0, k - 4):k - 1])):
                return True
        return False
    t = str(text).lower()
    skip_no = len(re.findall(r"\bno\s*(?:[,.!?;:]|$)", t))
    for k, w in enumerate(ws):
        if w in NEG_ADJ and w not in ow and plain(_neg_base(w), ow):
            return True
        if w not in NOT_WORDS or (w == "nor" and "neither" in ws):
            continue
        if w == "no" and skip_no:
            skip_no -= 1
            continue
        if k and ws[k - 1] == "or":                                          # "sorted or not"
            continue
        nxt = next((x for x in ws[k + 1:k + 4] if x not in NOT_SKIP), None)
        if nxt and nxt not in NOT_WORDS and plain(nxt, ow) and not plain(nxt, ws):
            return True
    return False


def _neg_base(w):
    """The word a NEG_ADJ word says 'not' of: invalid -> valid, unsorted -> sorted, disabled -> enabled."""
    if w in NEG_BASE:
        return NEG_BASE[w]
    for pre in ("un", "in", "im", "ir", "il", "dis"):
        if w.startswith(pre):
            return w[len(pre):]
    return w
# the same 'not' in the other languages KEY_WORDS protects ("La ruta no es válida" against "La ruta es válida")
# (French "ne" is 'not' when the first of plus, guère, personne or que after it is not que, or after personne or
# nul: "n'est plus", "personne ne sait" are; "il n'y a que deux ... plus un" ("only two") and "n'importe quel" are
# not; a Spanish "¿no?" ending a line is a tag question)
# a 'not' inside a run of characters with no spaces: Japanese ない/ません (not 少ない "few", 危ない "dangerous"),
# Chinese 不/没/未 (one character each)
# (nor こんな/そんな/あんな/どんな/みんな before い: "こんないい方法"; a contracted ない after ん is one: わかんない;
# nor the words 不过 but, 不断 always, 不久 soon, 不仅 and 不但 not only, 不少 many (不少于 "no fewer than" is a
# comparison, read below), 不管 and 不论 whatever, 未来 future; 不错 "not bad" stays a 'not': it is the opposite of 错)
_JA_NOT_AFTER = r"(?<![少危])(?<![こそあど]ん)(?<!みん)(?<!あぶ)(?<!すく)"
_ZH_NOT = re.compile(r"不(?![过断久仅但管论]|少(?!于))|没|未(?!来)")
# the comparisons written with 不 and without: 不少于 and 至少 are at least, 少于 is fewer than (longest first; each
# is taken out of the line before its 'not' is read)
ZH_COMPARE = [("不少于", "ge"), ("不低于", "ge"), ("不小于", "ge"), ("大于等于", "ge"), ("至少", "ge"),
              ("不多于", "le"), ("不超过", "le"), ("不大于", "le"), ("不高于", "le"), ("小于等于", "le"), ("至多", "le"),
              ("最多", "le"), ("少于", "lt"), ("小于", "lt"), ("低于", "lt"), ("不到", "lt"),
              ("多于", "gt"), ("大于", "gt"), ("超过", "gt"), ("高于", "gt")]
NOT_IN_TEXT = {"ja": re.compile(_JA_NOT_AFTER + r"(?:な|無)い|なかっ|" + _JA_NOT_AFTER + r"なく|ません"), "zh": _ZH_NOT,
               "cmn": _ZH_NOT}
NOT_BY_LANG = {"es": {"no", "nunca", "ni", "jamás"}, "fr": {"pas", "non", "jamais", "rien", "aucun", "aucune", "ni"},
               "it": {"non", "mai", "né"}, "pt": {"não", "nunca", "nem"}, "hi": {"नहीं", "नही", "न", "मत"}}
# comparisons in the other languages, tried in order on the line's words (a match is taken out before the next
# pattern and before the 'not' is read, so "no más de" is at most, not a 'not')
LOCAL_COMPARE = {
    "es": [(r"(?<= )no (?:mas|más) (?:de|que) ", "le"), (r"(?<= )no menos (?:de|que) ", "ge"),
           (r"(?<= )(?:al|por lo) menos ", "ge"), (r"(?<= )como (?:minimo|mínimo) ", "ge"),
           (r"(?<= )(?:como (?:maximo|máximo)|a lo sumo) ", "le"),
           (r"(?<= )(?:mas|más) (?:pequeñ|baj|chic|cort)[oa]s? que ", "lt"),
           (r"(?<= )(?:(?:mas|más) (?:de|que|(?:grandes?|alt[oa]s?|larg[oa]s?) que)|mayor(?:es)? que|por encima de) ", "gt"),
           (r"(?<= )(?:(?<! a )menos que|menos de|menor(?:es)? que|por debajo de) ", "lt")],  # "a menos que": unless
    "fr": [(r"(?<= )(?:pas plus (?:de|que)|au plus|au maximum) ", "le"),
           (r"(?<= )(?:pas moins (?:de|que)|au moins|au minimum) ", "ge"),
           (r"(?<= )plus (?:petit|bas|court)e?s? que ", "lt"),
           (r"(?<= )(?:plus (?:de|que|(?:grand|haut|long)u?e?s? que)|sup[ée]rieure?s? (?:à|a|au)|au dessus de) ", "gt"),
           (r"(?<= )(?:(?<! à )(?<! a )moins que|moins de|inf[ée]rieure?s? (?:à|a|au)|au dessous de|en dessous de) ", "lt")],
    "it": [(r"(?<= )(?:non più (?:di|che)|al massimo|al più) ", "le"),
           (r"(?<= )(?:non meno (?:di|che)|almeno|come minimo|al minimo) ", "ge"),
           (r"(?<= )più (?:piccol|bass|cort)[oaie] (?:di|del|dello|della|dei|degli|delle|che) ", "lt"),
           (r"(?<= )(?:più (?:(?:grand[ei]|alt[oaie]|lung[oa]|lunghi|lunghe) )?(?:di|del|dello|della|dei|degli|delle|che)"
            r"|maggior[ei] (?:di|del|dello|della|dei|degli|delle)|al di sopra d\w*|sopra(?= (?:i |gli |le |il |lo |la |l )?\d)) ", "gt"),
           (r"(?<= )(?:(?<! a )meno che|meno (?:di|del|dello|della|dei|degli|delle)|minor[ei] (?:di|del|dello|della|dei|degli|delle)"
            r"|al di sotto d\w*|sotto(?= (?:i |gli |le |il |lo |la |l )?\d)) ", "lt")],     # "a meno che": unless
    "pt": [(r"(?<= )(?:não mais (?:de|que|do que)|no máximo) ", "le"),
           (r"(?<= )(?:não menos (?:de|que|do que)|pelo menos|no mínimo|ao menos) ", "ge"),
           (r"(?<= )mais (?:pequen|baix|curt)[oa]s? (?:que|do que) ", "lt"),
           (r"(?<= )(?:mais (?:(?:grandes?|alt[oa]s?|long[oa]s?) )?(?:de|que|do que)|maior(?:es)? (?:que|do que)|acima de) ", "gt"),
           (r"(?<= )(?:(?<! a )menos que|menos (?:de|do que)|menor(?:es)? (?:que|do que)|abaixo de) ", "lt")]}
# words beside a number that hold it to some bound, however loosely, and which way: "máximo 3", "hasta 3" and
# "jusqu'à 3" are down (a "como máximo tres" on the other side agrees, a "más de tres" does not), "mínimo 3" up,
# "entre 3 y 5" both
LOCAL_NEAR = {"es": ("más mas mayor mayores mínimo minimo encima superior min",
                     "menos menor menores máximo maximo hasta debajo inferior sumo max", "entre"),
              "fr": ("plus minimum min supérieur supérieure supérieurs supérieures dessus",
                     "moins maximum max jusqu jusque inférieur inférieure inférieurs inférieures dessous", "entre"),
              "it": ("più minimo min sopra almeno maggiore maggiori oltre",
                     "meno massimo max fino sotto minore minori", "tra fra"),
              "pt": ("mais mínimo minimo acima maior maiores min",
                     "menos máximo maximo até abaixo menor menores max", "entre")}
LOCAL_NEAR = {k: (set(u.split()), set(d.split()), set(b.split())) for k, (u, d, b) in LOCAL_NEAR.items()}
CMP = "\x07"  # tags a comparison phrase found by LOCAL_COMPARE among a line's words (_local_line)


LT_WORDS = {"less", "below", "fewer", "under", "smaller", "lower", "beneath"}
GT_WORDS = {"greater", "above", "more", "bigger", "larger", "higher"}
MAX_WORDS = {"max", "maximum", "largest", "biggest", "highest", "most"}
MIN_WORDS = {"min", "minimum", "smallest", "lowest", "least"}
# opposite ends: "x > 5" against "x is at most 5" or "less than 5"; max-heap against min-heap; minus against plus;
# positive against negative; increases against decreases; true against false
OPPOSITE = (("lt", "gt"), ("lt", "ge"), ("gt", "le"), ("le", "ge"), ("max", "min"), ("minus", "plus"), ("pos", "neg"),
            ("inc", "dec"), ("true", "false"), ("left", "right"), ("prev", "next"), ("fwd", "back"), ("asc", "desc"), ("cw", "ccw"),
            ("grow", "shrink"), ("accept", "reject"), ("open", "close"), ("lock", "unlock"), ("encode", "decode"),
            ("mul", "div"), ("start", "stop"), ("before", "after"), ("inside", "outside"), ("and", "or"),
            ("succeed", "fail"), ("univ", "some"), ("if", "unless"), ("odd", "even"), ("union", "inter"), ("sub", "sup"), ("bfs", "dfs"),
            ("fifo", "lifo"), ("preord", "postord"), ("preord", "inord"), ("inord", "postord"), ("gt", "ge"), ("lt", "le"),
            ("grow", "mul"), ("grow", "div"), ("shrink", "mul"), ("shrink", "div"), ("sync", "async"), ("cyclic", "acyclic"),
            ("sym", "asym"), ("encrypt", "decrypt"), ("encode", "encrypt"), ("decode", "decrypt"), ("encode", "decrypt"),
            ("decode", "encrypt"), ("activate", "deactivate"), ("read", "write"), ("up", "down"))  # strict against inclusive: "> 5" is not "at least 5"; (the
# middle two are not meaning() classes: contradiction asks _relations; the speech check and captions use the pairs)
# the four operations are each other's opposites, not only in pairs: "Multiply the value" heard "Add the value"
# order and scope: "Visit the parent before the child" against "after the child"; "inside the loop" against "outside".
# Only on the same thing: "Retry after a pause" and "Wait five seconds before retrying" say one thing two ways
RELATION = {"before": "before", "after": "after", "inside": "inside", "outside": "outside"}
# up against down after a word of moving: "Move the pointer up" against "down", "sift up" against "sift down",
# "round up" against "round down" ("set up", "break down", "look up" are no direction)
UP_DOWN = {"up": "up", "upward": "up", "upwards": "up", "down": "down", "downward": "down", "downwards": "down"}
MOTION_VERBS = set("""move moves moved moving shift shifts shifted shifting slide slides slid sliding scroll scrolls
scrolled scrolling go goes went going sift sifts sifted sifting bubble bubbles bubbled bubbling swim swims climb climbs
climbed climbing walk walks walked walking travel travels travelled traveled step steps stepped stepping jump jumps
jumped jumping round rounds rounded rounding count counts counted counting percolate percolates float floats sink
sinks sank drift drifts rise rises rose fall falls fell""".split())
# an execution model or a shape and its opposite, one prefix apart: synchronous against asynchronous, a cyclic graph
# against an acyclic one, a symmetric matrix against an asymmetric one
PAIRED = {"synchronous": "sync", "synchronously": "sync", "sync": "sync", "asynchronous": "async",
          "asynchronously": "async", "async": "async", "cyclic": "cyclic", "acyclic": "acyclic", "symmetric": "sym",
          "asymmetric": "asym"}
RELATION_SKIP = {"the", "a", "an", "this", "that", "its", "their", "each", "every", "we", "you", "it", "of"}


def _relations(text, lang=None):
    """{(relation, thing)}: "before the child" gives (before, child)."""
    ws, out = words(text, lang), set()
    for k, w in enumerate(ws):
        if w in RELATION:
            nxt = next((x for x in ws[k + 1:k + 4] if x not in RELATION_SKIP), "")
            if nxt:
                out.add((RELATION[w], nxt))
    return out
# directions: "move the pointer left" against "move the pointer right"
DIRECTION = {"left": "left", "right": "right", "previous": "prev", "next": "next", "forward": "fwd", "forwards": "fwd",
             "backward": "back", "backwards": "back", "ascending": "asc", "descending": "desc", "clockwise": "cw",
             "counterclockwise": "ccw", "anticlockwise": "ccw"}
INC_WORDS = {"increase", "increases", "increased", "increasing", "increment", "increments", "incremented", "incrementing"}
DEC_WORDS = {"decrease", "decreases", "decreased", "decreasing", "decrement", "decrements", "decremented", "decrementing"}


def _verb_forms(stems):
    """A verb's forms from "add/adds/added/adding" style stems: "push" -> push pushes pushed pushing."""
    out = set()
    for w in stems.split():
        base, _, ed = w.partition("/")
        ing = ed[:-2] + "ing" if ed and ed[-3] == ed[-4] else \
            (base[:-1] if base.endswith("e") and not base.endswith("ee") else base) + "ing"  # popping, closing
        es = base[:-1] + "ies" if re.search(r"[^aeiou]y$", base) else base + ("es" if re.search(r"(?:s|sh|ch|x|z)$", base) else "s")
        out |= {base, es, ed or (base + "d" if base.endswith("e") else base + "ed"), ing}
    return out


# opposite operations: "Add two to the total" against "Subtract two from the total", push against pop
ACTION = {cls: _verb_forms(stems) for cls, stems in (
    ("grow", "add insert push append include enqueue"), ("shrink", "subtract remove delete pop/popped exclude dequeue drop/dropped"),
    ("accept", "accept"), ("reject", "reject"), ("open", "open"), ("close", "close"), ("lock", "lock"), ("unlock", "unlock"),
    ("encode", "encode"), ("decode", "decode"), ("encrypt", "encrypt"), ("decrypt", "decrypt"),
    ("activate", "activate"), ("deactivate", "deactivate"), ("mul", "multiply/multiplied"), ("div", "divide"),
    ("start", "start"), ("stop", "stop/stopped"), ("succeed", "succeed"), ("fail", "fail"))}
# reading against writing: "Read the value" is not "Write the value" (read's past is read)
ACTION |= {"read": {"read", "reads", "reading"}, "write": {"write", "writes", "wrote", "written", "writing"}}
ACTION |= {"succeed": ACTION["succeed"] | {"success", "successful", "successfully"},
           "fail": ACTION["fail"] | {"failure", "failures"}}
# every node against some node: all of them, or not
QUANT = {"all": "univ", "every": "univ", "each": "univ", "some": "some"}
QUANT_IDIOM = {("at", "all"), ("of", "all"), ("all", "right"), ("each", "other")}  # "first of all"
# "the start", "start index", "a stop": a thing, not the verb
ACTION_THING_BEFORE = {"the", "a", "an", "its", "their", "our", "my", "your", "this", "that", "at", "from", "each",
                       "every", "no", "one", "first", "last", "new", "full", "early", "fresh", "quick", "clean", "to"}
ACTION_THING_AFTER = {"index", "indices", "pointer", "pointers", "node", "nodes", "value", "values", "time", "times",
                      "point", "points", "state", "states", "position", "token", "tokens", "of", "and", "is", "was",
                      "sign", "signs", "condition", "date", "button", "word", "words", "symbol", "page", "screen",
                      "here", "there", ",", "=", ":"}
ACTION_OF = {w: cls for cls, ws in ACTION.items() for w in ws}
MORE_IDIOM = {"once", "one", "any", "learn", "read", "see"}  # "once more", "one more time", "learn more"
NO_THAN = {"below", "under", "beneath", "above"}  # "x is below 5"; "is less" needs its "than" ("is less expensive")
# "set it to point five", "is about point five": a decimal. "At this point two", "the point two, three": not
POINT_VALUE = {"to", "is", "of", "equals", "about", "around", "roughly", "exactly", "only", "just", "by", "under",
               "over", "below", "above", "than", "from", "use", "be", "was", "were", "are", "and", "or", "between"}
CJK = "[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"  # kana and Han characters
# a number after one of these is a label, not an operand: "Plan 2 is less expensive", "Layer 3 is under layer 4"
LABEL_BEFORE = {"plan", "model", "step", "layer", "day", "version", "option", "round", "level", "phase", "part", "chapter",
                "case", "test", "stage", "week", "month", "year", "page", "figure", "table", "lesson", "unit", "module",
                "problem", "question", "exercise", "example", "scene", "team", "player", "group", "type", "class",
                "tier", "grade", "room", "node", "city", "item", "row", "column", "col", "slot", "lane", "track", "rule",
                "method", "approach", "variant", "gpu", "core", "region", "zone", "server", "worker", "box", "bucket"}


class _Bag(collections.Counter):
    def add(self, k):
        self[k] += 1


def _unchain(ws):
    """The other reading of a written comparison: "0 < x < 10" may be said "x > 0 and x < 10", and "0 < x" "x > 0".
    The first end of a chain, and an end with a number before it and a name after it, count the other way round.
    contradiction() compares both sides read this way, so "0 < x < 10" agrees with "x is greater than zero and less
    than ten" and with "zero is less than x and x is less than ten", and "0 < x" contradicts "x is less than zero"."""
    ws = list(ws)
    flip = {"most": "least", "least": "most"} | {w: "greater" for w in LT_WORDS} | {w: "less" for w in GT_WORDS}
    down = {"most"} | LT_WORDS
    num = lambda w: w[:1].isdigit() or w in UNIT_VALUE or w in SCALE_VALUE or w == "point"  # noqa: E731

    def end(k):  # the word that names the end, after "is": "is less than", "is smaller than", "is below", "is at most"
        if ws[k:k + 1] == ["is"] and k + 1 < len(ws):
            if ws[k + 1] in NO_THAN or (ws[k + 1] in LT_WORDS | GT_WORDS and ws[k + 2:k + 3] == ["than"]):
                return k + 1
            if ws[k + 1] == "at" and ws[k + 2:k + 3] in (["most"], ["least"]):
                return k + 2
        return None
    done = set()
    for k in range(len(ws)):
        a = end(k)
        b = end(k + 4) if a is not None else None
        if b is not None and (ws[a] in down) == (ws[b] in down):
            ws[a] = flip[ws[a]]
            done.add(a)
    for k in range(1, len(ws)):  # "0 < x", not "3 < 5", and not a label: "plan 2 is less expensive"
        a = end(k)
        nx = a + 2 if a is not None and ws[a + 1:a + 2] == ["than"] else (a + 1 if a is not None else 0)
        after = ws[nx] if a is not None and nx < len(ws) else ""
        j = k - 1
        while j >= 0 and (num(ws[j]) or ws[j] in ("minus", "negative")):
            j -= 1
        lone = j < k - 1 and not (j >= 0 and ws[j] in LABEL_BEFORE)
        if a is not None and a not in done and lone and after and not num(after):
            ws[a] = flip[ws[a]]
    return ws


def _local_line(text, lang):
    """A line's words in another language, each comparison phrase LOCAL_COMPARE finds replaced by CMP + its class."""
    code = str(lang).lower().split("-")[0]
    ws = words(text, lang)
    ws = ws[:-1] if ws[-1:] == ["no"] and len(ws) > 1 else ws               # "¿no?" ending a line: a tag question
    line = " " + " ".join(ws) + " "
    for pat, cls in LOCAL_COMPARE.get(code, ()):
        def take(m, cls=cls, line=line):
            # French "ne ... plus (de)" is "no longer" / "no more", not "more than": "il n'y a plus de place"
            if cls == "gt" and code == "fr" and m.group().split()[0] == "plus" and re.search(
                    r"\b(?:ne|n)\b(?:\s+\S+){0,3}\s*$", line[:m.start()]):
                return m.group()
            return f" {CMP}{cls} "
        line = re.sub(pat, take, line)
    return line.split()


LOCAL_AFTER = {"es": ({"o", "u"}, {"más", "mas"}, {"menos"}), "fr": ({"ou"}, {"plus"}, {"moins"}),
               "it": ({"o"}, {"più", "piu"}, {"meno"}), "pt": ({"ou"}, {"mais"}, {"menos"})}


def _local_bounded(text, lang):
    """[(values, class)] for each number a comparison phrase in another language holds: "al menos 5", and "18 años
    o más" (a bound after the number and its noun)."""
    ws, out = _local_line(text, lang), []
    ors, more, less = LOCAL_AFTER.get(str(lang).lower().split("-")[0], (set(), set(), set()))
    for i in range(1, len(ws) - 1):
        if ws[i] in ors and (ws[i + 1] in more or ws[i + 1] in less) and (i + 2 >= len(ws) or ws[i + 2] not in ("de", "que", "di", "che")):
            vals = numbers(" ".join(ws[max(0, i - 2):i]), lang)
            if vals:
                out.append((vals[-1], "ge" if ws[i + 1] in more else "le"))
    for i, w in enumerate(ws):
        if w.startswith(CMP):
            nxt = []
            for x in ws[i + 1:i + 4]:
                if x.startswith(CMP):
                    break
                nxt.append(x)
            vals = numbers(" ".join(nxt), lang)
            if vals:
                out.append((vals[0], w[1:]))
    return out


def _local_held(text, lang):
    """[(values, way)] for the numbers of a line in another language with a comparison or bound word beside them
    ("hasta 3": down; "al menos 3": up; "entre 3 y 5": both)."""
    ws, out = _local_line(text, lang), []
    up, down, both = LOCAL_NEAR.get(str(lang).lower().split("-")[0], (set(), set(), set()))
    for i, w in enumerate(ws):
        if w[:1] in "0123456789":
            near = ws[max(0, i - 3):i] + ws[i + 1:i + 3]
            way = {"up" for x in near if x in up or x[1:] in ("gt", "ge") and x.startswith(CMP)} | \
                  {"down" for x in near if x in down or x[1:] in ("lt", "le") and x.startswith(CMP)}
            if way:
                k = "both" if len(way) == 2 or set(near) & both else way.pop()
                out += [(v, k) for v in numbers(w, lang)]
            elif set(near) & both:
                out += [(v, "both") for v in numbers(w, lang)]
    return out


def meaning(text, lang=None, counts=False, unchain=False):
    """The meaning classes a line carries: not, lt (less than), gt, le (at most), ge (at least), max, min, minus,
    plus. Written however the line likes: "never" and "do not" are both not; "≤", "at most", "no more than", "never
    more than", "less than or equal to" and "5 or less" are all le; "below" is lt."""
    if not english(lang):  # the 'not' and the comparisons ("más de", "au moins") in another language
        code = str(lang).lower().split("-")[0]
        nots = NOT_BY_LANG.get(code, set())
        found = _Bag()
        ws = _local_line(text, lang)
        for w in ws:
            if w.startswith(CMP):
                found.add(w[1:])
        ws = [w for w in ws if not w.startswith(CMP)]
        def ne_not(i):
            if i and ws[i - 1] in ("personne", "nul"):
                return True
            nxt = next((w for w in ws[i + 1:] if w in ("plus", "guère", "personne", "que", "qu")), None)
            return nxt is not None and nxt not in ("que", "qu")
        ne = any(w in ("ne", "n") and ne_not(i) for i, w in enumerate(ws))
        raw = str(text)
        if code in ("zh", "cmn"):
            for k, c in ZH_COMPARE:
                # (不到 is "under" only before an amount, "不到5个"; 找不到 and 做不到 are "cannot find", "cannot do")
                pat = re.escape(k) + (r"(?=\s*[\d一二三两四五六七八九十百千万半几])" if k == "不到" else "")
                raw, n = re.subn(pat, "\u3000", raw)
                if n:
                    found.add(c)
        if nots & set(ws) or (ne and code == "fr") or (code in NOT_IN_TEXT and NOT_IN_TEXT[code].search(raw)):
            found.add("not")
        return found if counts else set(found)
    # "Ages 18+": eighteen plus, at least 18; "100+ samples" glued before a word is a bound too ("plusend")
    text = re.sub(r"(?<=\d)\+(?=\s+[A-Za-z]{2,})", " plusend", str(text))
    text = re.sub(r"(?<=\d)\+(?![\w(+])", " plus", text)
    # a "plus" after a number is a bound only at a clause's end or before what it counts ("3 plus years"), not in a
    # sum: "1 + α", "10 + bonus"
    plus_end = bool(re.search(r"\bplus\s*(?:[,.;:!?)\u2014]|$)", spoken(text, lang)))
    # a prefix respelt for the voice is the word: "a-cyclic", "ay-synchronous" say acyclic, asynchronous
    text = re.sub(r"\ba[yh]?-(?=(?:cyclic|synchronous|synchronously|symmetric)\b)", "a", text, flags=re.I)
    ws = _unchain(words(text, lang)) if unchain else words(text, lang)
    out, i = _Bag(), 0
    nn = [len(re.findall(r"\bnot\s+not\b", spoken(text, lang), re.I))]  # "not not" side by side, not "or not? Not"
    if re.search(r"\S\s+[-−]\s+\S", spoken(text, lang)):
        out.add("dash")  # a dash spoken.py left unplaced ("high - low") may be the other side's minus
    at = lambda k: ws[k] if 0 <= k < len(ws) else ""  # noqa: E731
    while i < len(ws):
        w, nxt, nxt2, prev = at(i), at(i + 1), at(i + 2), at(i - 1)
        if w == "at" and nxt in ("most", "least"):
            out.add("le" if nxt == "most" else "ge")
            i += 2
            continue
        if w in ("no", "not", "never") and nxt in (GT_WORDS | LT_WORDS) and nxt2 == "than":
            out.add("le" if nxt in GT_WORDS else "ge")                       # no more than 5 = at most 5
            i += 3
            continue
        if w in ("not", "never") and nxt2 in (GT_WORDS | LT_WORDS) and at(i + 3) == "than":
            out.add("le" if nxt2 in GT_WORDS else "ge")                      # never takes more than 3
            i += 4
            continue
        if w in (GT_WORDS | LT_WORDS) and nxt == "than" and nxt2 == "or" and at(i + 3) in ("equal", "equals"):
            out.add("ge" if w in GT_WORDS else "le")                         # greater than or equal to
            i += 4
            continue
        # 90 and above: ≥ 90; "18 or older" ≥ 18. Not a move: "up 3 and over 2", "to 10 and down to 0"
        if w in ("and", "or") and nxt in AND_UP | AND_DOWN and (w == "or" or _and_bound(nxt, nxt2)) and nxt2 != "than" \
                and (prev[:1].isdigit() or prev in NUMBER_WORDS) \
                and not (nxt2[:1].isdigit() or nxt2 in NUMBER_WORDS or nxt2 in ("to", "by")):
            out.add("ge" if nxt in AND_UP else "le")
            i += 2
            continue
        if w == "or" and nxt in (GT_WORDS | LT_WORDS) and nxt2 != "than":
            out.add("ge" if nxt in GT_WORDS else "le")                       # 5 or more = at least 5
            i += 2
            continue
        if w == "plusend" or w == "plus" and (prev[:1].isdigit() or prev in NUMBER_WORDS) and (nxt in PLUS_COUNT or not nxt or (
                plus_end and nxt not in NUMBER_WORDS and not nxt[:1].isdigit() and nxt not in ("or", "minus"))):
            out.add("ge")                                                    # "3 plus years", "18+": at least
            i += 1
            continue
        if w in ("plus", "minus") and nxt == "or" and nxt2 in ("plus", "minus") and nxt2 != w:
            out.add("pm")                                                    # ±5: plus or minus, not a minus
            i += 3
            continue
        if w == "plus" and nxt == "minus" and (nxt2[:1].isdigit() or nxt2 in NUMBER_WORDS or nxt2 in DIGIT):
            out.add("pm")                                                    # "plus minus five"
            i += 2
            continue
        if w == "not" and nxt == "not" and nn[0]:                            # !!value: the two cancel
            nn[0] -= 1
            i += 2
            continue
        if w in NOT_WORDS or w in NEG_ADJ:
            out.add("not")
        elif w in LT_WORDS:
            out.add("lt")
        elif w in GT_WORDS and not (w == "more" and prev in MORE_IDIOM):
            out.add("gt")
        elif w == "over" and (not prev or (re.fullmatch(r"[a-z]{2,}", prev) and prev not in NUMBER_WORDS | {"one", "point"})) \
                and (nxt in NUMBER_WORDS or nxt in DIGIT):
            out.add("gt")                                                    # "values over 10", not "1 over 3"
        elif w in MAX_WORDS:
            out.add("max")
        elif w in MIN_WORDS:
            out.add("min")
        elif w == "minus":
            out.add("minus")
        elif w == "plus":
            out.add("plus")
        elif w in ("positive", "negative"):  # their own pair: "x is negative" is not a minus sign ("x < 0" agrees)
            out.add("pos" if w == "positive" else "neg")
        elif w in INC_WORDS | DEC_WORDS:
            out.add("inc" if w in INC_WORDS else "dec")                      # grows against shrinks is left to the ratio
        elif w in ("true", "false"):
            out.add(w)
        elif w == "odd" or w == "even" and _parity_even(prev, nxt):
            out.add(w)                                                       # odd against even numbers
        elif w in SET_OP:
            out.add(SET_OP[w])                                               # A ∪ B against A ∩ B
        elif w in ("bfs", "dfs") or (w in ("breadth", "depth") and nxt == "first"):
            out.add("bfs" if w in ("bfs", "breadth") else "dfs")             # breadth first against depth first
        elif w in ("fifo", "lifo", "filo") or (w in ("first", "last") and nxt == "in" and at(i + 2) in ("first", "last")
                                                 and at(i + 3) == "out"):
            # a queue's order against a stack's: first in first out (or last in last out) is a queue's, first in
            # last out a stack's
            out.add("fifo" if w == "fifo" or (w in ("first", "last") and at(i + 2) == w) else "lifo")
        elif w in TRAVERSAL or (w in ("pre", "post") and nxt == "order"):    # ("in order" is mostly plain English)
            out.add(TRAVERSAL.get(w, {"pre": "preord", "post": "postord"}.get(w)))  # preorder against postorder
        elif w in PAIRED:
            out.add(PAIRED[w])                                               # synchronous against asynchronous
        elif w in UP_DOWN and any(x in MOTION_VERBS for x in ws[max(0, i - 4):i]):
            out.add(UP_DOWN[w])                                              # "Move the pointer up", "sift down"
        elif w in DIRECTION:
            # ("counter-clockwise" and "anti clockwise" come here as two words)
            out.add("ccw" if w == "clockwise" and prev in ("counter", "anti") else DIRECTION[w])
        elif w in ("and", "or") and _letter(prev) and _letter(nxt):
            out.add(w)                                                       # "A and B" against "A or B": logic
        elif w in QUANT and (prev, w) not in QUANT_IDIOM and (w, nxt) not in QUANT_IDIOM and not (
                w == "all" and not nxt):
            out.add(QUANT[w])
        elif w == "unless":
            out.add("not")                                                   # "unless found" is "if not found"
        elif w in ACTION_OF and not (ACTION_OF[w] in ("start", "stop") and (
                prev in ACTION_THING_BEFORE or nxt in ACTION_THING_AFTER or not nxt)):
            cls, by = ACTION_OF[w], ws[i + 1:i + 6]
            # multiplying by an inverse divides: "Multiply by one over n", "by A inverse", "by its reciprocal"
            if cls in ("mul", "div") and ({"inverse", "reciprocal"} & set(by) or any(
                    by[k] in ("one", "1") and by[k + 1] == "over" for k in range(len(by) - 1))):
                cls = "div" if cls == "mul" else "mul"
            out.add(cls)
        i += 1
    return out if counts else set(out)


# "even" is parity only before what is counted or after "is" at a clause end: "the even indices", "n is even", not
# "even if", "even faster", "not even once"
# a set's union against its intersection (∪ is said "union", ∩ "intersect")
SET_OP = {"union": "union", "unions": "union", "intersection": "inter", "intersections": "inter", "intersect": "inter",
          "intersects": "inter", "subset": "sub", "subsets": "sub", "superset": "sup", "supersets": "sup"}
PARITY_NOUN = {"number", "numbers", "index", "indices", "indexes", "position", "positions", "length", "lengths", "row",
               "rows", "column", "columns", "digit", "digits", "sum", "count", "entries", "entry", "term", "terms",
               "place", "places", "slot", "slots", "level", "levels", "step", "steps", "ones", "one", "values", "value",
               "integer", "integers", "power", "powers", "numbered", "elements", "element", "items", "item", "bits",
               "bit", "node", "nodes", "turn", "turns", "pages", "page", "lines", "line", "n", "i", "j", "k", "x"}
PARITY_IS = {"is", "are", "be", "was", "were", "stays", "remains", "isn't", "aren't", "becomes", "if"}
PARITY_END = {"", "and", "or", "then", "so", "but", "we", "you", "it", "return", "returns", "keep", "skip"}


def _parity_even(prev, nxt):
    return nxt in PARITY_NOUN or prev in PARITY_IS and nxt in PARITY_END


# after "N and" or "N or": the way a bound points ("90 and above", "18 or older", "5 and under")
AND_UP = {"above", "over", "up", "higher", "more", "beyond", "older", "later", "newer", "greater", "larger", "bigger",
          "longer", "after"}
AND_DOWN = {"below", "under", "lower", "less", "fewer", "down", "younger", "earlier", "smaller", "shorter",
            "before"}
# what a "plus" after a number counts when it is a bound: "3 plus years", "18+ only"
PLUS_COUNT = {"years", "year", "yrs", "months", "weeks", "days", "hours", "only", "people", "players", "users",
              "members", "items", "guests", "fans"}
# after "and", a way up or down is a bound ("90 and above", "5 and under"); "later", "more", "fewer" and the like
# only at the end or before what the bound holds of ("Python 3.8 and later.", "3.8 and later is supported", "5 and
# more are kept"); "3 epochs and after that", "insert 5 and later remove it", "take 2 and more will follow" go on
AND_WAY = {"above", "over", "up", "higher", "beyond", "older", "newer", "greater", "larger", "bigger",
           "below", "under", "lower", "down", "younger", "smaller"}
AND_TIME = (AND_UP | AND_DOWN) - AND_WAY - {"after", "before"}
AND_NEXT = {"", "is", "are", "was", "were", "only", "too", "also", "supported", "required", "allowed", "work", "works",
            "pass", "passes", "qualify", "qualifies", "count", "counts", "apply", "applies", "support", "supports",
            "versions", "version", "releases", "release", "get", "gets", "need", "needs", "run", "runs"}


def _and_bound(w, nxt):
    """Whether "<number> and <w> <nxt>" is a bound on the number (see AND_WAY)."""
    return w in AND_WAY or (w in AND_TIME and nxt in AND_NEXT)


def _letter(w):
    """A one-letter name ("a", "b", "x"): the operands of a logical "and" or "or"."""
    return len(w) == 1 and w.isalpha()


def opposite_words(w):
    """The words that say the opposite of `w`: "less" for "greater", "minimum" for "maximum", "right" for "left",
    "subtract" for "add", "valid" for "invalid" (and back). The speech check fails a word heard as one of these."""
    classes = [(LT_WORDS, GT_WORDS), (MAX_WORDS, MIN_WORDS), (INC_WORDS, DEC_WORDS), ({"true"}, {"false"}),
               ({"plus"}, {"minus"}), ({"odd"}, {"even"}), ({w for w, c in SET_OP.items() if c == "union"},
                                                            {w for w, c in SET_OP.items() if c == "inter"}),
               ({w for w, c in SET_OP.items() if c == "sub"}, {w for w, c in SET_OP.items() if c == "sup"}),
               ({"breadth", "bfs"}, {"depth", "dfs"}), ({"fifo"}, {"lifo", "filo"}),
               ({"preorder"}, {"postorder", "inorder"}), ({"postorder"}, {"inorder"}),
               ({"up", "upward", "upwards"}, {"down", "downward", "downwards"})]
    ends = {}
    for d, cls in list(DIRECTION.items()) + list(ACTION_OF.items()) + list(RELATION.items()) + list(QUANT.items()) + list(
            PAIRED.items()) + [
            ("if", "if"), ("unless", "unless")]:
        ends.setdefault(cls, set()).add(d)
    classes += [(ends[a], ends[b]) for a, b in OPPOSITE if a in ends and b in ends]
    out = set()
    for a, b in classes:
        out |= b if w in a else a if w in b else set()
    if w in NEG_ADJ:
        out.add(_neg_base(w))
    out |= {x for x in NEG_ADJ if _neg_base(x) == w}
    return out


UNIT_VALUE = {w: i for i, w in enumerate(DIGIT)} | {w: 10 + i for i, w in enumerate(TEENS)} \
    | {w: 10 * i for i, w in enumerate(TENS) if w}
SCALE_VALUE = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
ORDINAL_VALUE = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
                 "ninth": 9, "tenth": 10}
SUFFIX_VALUE = {"k": 1000, "m": 10 ** 6, "b": 10 ** 9, "bn": 10 ** 9}  # 10k, 1M, 7B (or 5m, 4K: both readings kept)


# after "a second" these make it a length of time ("wait a second after each retry"); a noun makes it an ordinal
# ("a second node")
A_SECOND_BEFORE = {"after", "before", "later", "ago", "or", "and", "then", "to", "for", "while", "until", "longer",
                   "more", "between", "each", "per", "so", "but", "of", "delay", "pause", "passes", "goes",
                   "we", "you", "i", "it", "they", "he", "she", "the", "this", "that", "there", "these", "those", "let"}
A_SECOND_AFTER = {"on", "wait", "just", "half"}  # "hold on a second", "wait a second", "half a second": a time


def scaled(n, scale):
    """n ("25" or "2p5", from 2.5k) times scale, exactly: 4.1 x 10**6 is 4100000, not 4099999.9999999995."""
    whole, _, frac = str(n).partition("p")
    if re.fullmatch(r"\d+\.0", whole):                 # a whole float carried in ("1.0" from "2 billion and 1.5M")
        whole = whole[:-2]
    if not (whole + frac).isdigit():                    # anything else: exact enough as a float
        return float(whole or 0) * scale + float("0." + (frac or "0")) * scale
    v, d = int(whole + frac) * scale, 10 ** len(frac)
    return v // d if v % d == 0 else v / d


SHOUT_PAIRS = {"ok", "no", "so", "hi", "go", "me", "we", "us", "oh", "ah", "uh", "um", "yo", "ha", "ho", "my", "by", "to",
               "do", "it", "is", "in", "on", "at", "an", "or", "of", "as", "be", "he", "if", "up", "am", "lo"}  # "(ok)!"


def exact(tok):
    """A number token's value: an int when it is whole, so large ids and limits compare exactly."""
    return int(tok) if tok.isdigit() else float(tok)


def _run_values(run):
    """The values a run of number tokens can mean: as counted ("seven hundred eighty seven", "twelve hundred",
    "5 million") and, for a run of plain number words, as read in groups ("seven eighty seven" 787, "twenty ten"
    2010, "ten eighty" 1080)."""
    total, cur, frac = 0, 0, None  # whole numbers stay int: a float makes 9007199254740993 equal ...992
    for tok in run:
        if tok == "point":
            frac = ""
        elif frac is not None and tok in SCALE_VALUE:                         # "one point five million"
            total, cur, frac = total + scaled(f"{cur}p{frac or 0}", SCALE_VALUE[tok]), 0, None
        elif frac is not None:
            frac += tok if tok.isdigit() else str(UNIT_VALUE.get(tok, 0))
        elif re.fullmatch(r"\d+(?:\.\d+)?", tok):
            cur += exact(tok)
        elif tok in UNIT_VALUE:
            cur += UNIT_VALUE[tok]
        elif tok == "hundred":
            cur = (cur or 1) * 100
        elif tok in SCALE_VALUE:
            total, cur = total + (cur or 1) * SCALE_VALUE[tok], 0.0
    vals = {total + cur + (float("0." + frac) if frac else 0)}
    if "oh" in run and all(t in UNIT_VALUE or t == "oh" for t in run):
        return {int("".join("0" if t == "oh" else str(UNIT_VALUE[t]) for t in run))}  # one oh one: 101
    if all(t in UNIT_VALUE for t in run) and len(run) > 1:
        groups, k = [], 0
        while k < len(run):
            v = UNIT_VALUE[run[k]]
            if v >= 20 and v % 10 == 0 and k + 1 < len(run) and 0 < UNIT_VALUE[run[k + 1]] < 10:
                v, k = v + UNIT_VALUE[run[k + 1]], k + 1
            groups.append(v)
            k += 1
        vals.add(int("".join(str(g) for g in groups)))
    return vals


DEVANAGARI_DIGITS = {0x966 + i: 48 + i for i in range(10)}


def numbers(text, lang=None):
    """The numbers a line says, in order, each as the set of values it can mean (see _run_values): "787" and "seven
    eighty seven" share 787, "1200" and "twelve hundred" 1200, "2nd" and "second" 2, "21st" and "twenty-first" 21.
    Punctuation ends a number, and so does a digit right after a digit ("one two three" is three numbers)."""
    t = re.sub(r"(?<![\w.])\.(?=\d)", "0.", str(text).translate(DEVANAGARI_DIGITS))  # .5 is 0.5; ५ is 5
    # 5M, 2.5k: kept whole past spoken() (which reads a decimal on its own) as 5xM1000000, 2p5xk1000. The value is
    # the scaled one; the letter stays as a tag, so "4K" matches "four K" but 5M never matches 5B. A lower-case m or b
    # may be metres, minutes or bits, so "5m" also keeps its bare 5
    t = re.sub(r"(?<![\w.])(\d+)(?:\.(\d+))?\s?(k|K|m|M|b|B|bn)\b",
               lambda m: f"{m.group(1)}{'p' + m.group(2) if m.group(2) else ''}x{m.group(3)}{SUFFIX_VALUE[m.group(3).lower()]}", t)
    t = re.sub(r"x([kmb]n?)(?=\d)", r"x_\1", spoken(t, lang))   # the lower-case letters, before the case is lost
    t = t.lower()
    if english(lang):
        t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    # 0xff is 255, 0b101 is 5; one said digit by digit ("hex one zero", "binary one oh one") is that value too
    t = re.sub(r"\b0x([0-9a-f]+)\b|\b0b([01]+)\b", lambda m: f" {int(m.group(1), 16) if m.group(1) else int(m.group(2), 2)}"
               + (f"h{m.group(1) or m.group(2)} " if (m.group(1) or m.group(2)).isdigit() else " "), t)
    t = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r" \1 ", t)
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", t)                                 # twenty-five
    t = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s?(k|m|b|bn)\b", lambda m: f" {m.group(1)}x_{m.group(2)}{SUFFIX_VALUE[m.group(2)]} ", t)
    toks = re.findall(r"\d+h\d+|\d+(?:[.p]\d+)?x_?[kmb]n?\d+|\d{4}s\b|\d+(?:\.\d+)?|[a-z]+|[^\s\w]", t)
    toks = [w[:-3] + "y" if w.endswith("ies") and w[:-3] + "y" in UNIT_VALUE else w for w in toks]  # the nineties
    # "nought point five" is 0.5; "oh" is zero beside "point" ("oh point five", "two point oh five")
    toks = ["zero" if w == "nought" or (w == "oh" and "point" in toks[max(0, k - 3):k + 2]) else w
            for k, w in enumerate(toks)]
    if not english(lang):  # digits, and number words ("cinco", "vingt et un", "duemila")
        code = str(lang).lower().split("-")[0]
        t = THOUSANDS_SPACE.sub(lambda m: re.sub(r"\D", "", m.group()), t)        # French "2 000" is 2000
        # a comma is the decimal mark ("0,001", "3,5"); "1,000,000" can only be thousands, and "1,500" is read both
        # ways below, as "1.500" is
        t = re.sub(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3}){2,}(?![\d.,]\d|\d)", lambda m: m.group().replace(",", ""), t)
        t = re.sub(r"(?<![\d.,])(\d+),(\d+)(?![\d.,]\d|\d)", r"\1.\2", t)
        if code in DOT_THOUSANDS:  # "1.000.000": two dots can only be thousands
            t = DOT_GROUPS.sub(lambda m: m.group().replace(".", "") if m.group().count(".") > 1 else m.group(), t)
        # punctuation is kept as a token: it ends a number ("5 mil, 10 mil" is 5000 and 10000)
        # (a Devanagari word keeps its vowel signs, which are not \w: पांच is one word, not प and च)
        toks = re.findall(r"\d+h\d+|\d+(?:[.p]\d+)?x\d+|\d+(?:\.\d+)?|[^\W\d_](?:[^\W\d_]|[\u0900-\u0963\u0970-\u097f])*"
                          r"|[^\w\s]", t)
        runs = {i: (j, v) for i, j, v in number_runs(toks, code)}
        for i in range(len(toks) - 2):  # "uno coma cinco": the article is the number 1 before a decimal word
            if toks[i] in ARTICLE and i not in runs and toks[i + 1] in DECIMAL_WORD.get(code, ()) and i + 2 in runs:
                runs[i] = (i + 1, 1)
        # and in a list of numbers: "cero y uno", "uno, dos", "de uno y dos" (not "dos y un perro": a noun follows)
        ends = {j for j, _ in runs.values()}
        for i, w in enumerate(toks):
            nxt = toks[i + 1] if i + 1 < len(toks) else ""
            if w in ARTICLE and i not in runs and (not nxt or nxt in LIST_JOIN or not nxt[0].isalpha() or i + 1 in runs) \
                    and (i + 1 in runs or (i + 2 in runs and nxt in LIST_JOIN) or i in ends
                         or (i - 1 in ends and toks[i - 1] in LIST_JOIN)):
                runs[i] = (i + 1, 1)
        out, k = [], 0
        while k < len(toks):
            if k in runs:
                v, k = runs[k][1], runs[k][0]
                # "tres coma cinco" is 3.5; "cero coma cero cero uno" 0.001 (digit by digit), "coma veinticinco" .25
                # ("coma uno": the article is the digit 1 here, first or later)
                if k + 1 < len(toks) and toks[k] in DECIMAL_WORD.get(code, ()) and (
                        k + 1 in runs or toks[k + 1] in ARTICLE) and v == int(v):
                    frac, j = [], k + 1
                    while j in runs or (j < len(toks) and toks[j] in ARTICLE):  # "... cero uno": a digit
                        frac.append(runs[j][1] if j in runs else 1)
                        j = runs[j][0] if j in runs else j + 1
                    if len(frac) > 1 and all(0 <= f <= 9 for f in frac):
                        v, k = float(f"{int(v)}." + "".join(str(int(f)) for f in frac)), j
                    elif len(frac) == 1:
                        v, k = float(f"{int(v)}.{int(frac[0])}"), j
                out.append({v})
                continue
            if toks[k][0] in "0123456789" and "x" not in toks[k] and "h" not in toks[k]:  # not a superscript (2²)
                if k + 1 in runs and toks[k + 1] in THOUSAND.get(code, ()):    # "5 mil" is 5000, "2 mille 500" 2500
                    v, k = exact(toks[k]) * 1000 + runs[k + 1][1] - 1000, runs[k + 1][0]
                    if v % 1000 == 0 and k < len(toks) and re.fullmatch("[0-9]{1,3}", toks[k]) and not (
                            k + 1 < len(toks) and toks[k + 1] in THOUSAND.get(code, ())):  # "5 mil 10 mil": two
                        v, k = v + int(toks[k]), k + 1
                    out.append({v})
                    continue
                if DOT_GROUPS.fullmatch(toks[k]):                              # "1.500": 1500, or code's 1.5
                    out.append({exact(toks[k]), int(toks[k].replace(".", ""))})
                    k += 1
                    continue
                out.append({exact(toks[k])})
            k += 1
        return out
    unit = lambda w: w.isdigit() or (w in UNIT_VALUE and UNIT_VALUE[w] < 10)  # noqa: E731
    out, run, sign = [], [], [1]

    def close():
        if run:
            out.append({g * v for v in _run_values(run) for g in ((1, -1) if sign[0] == 0 else (sign[0],))})
            run.clear()
        sign[0] = 1
    for k, tok in enumerate(toks):
        prev, nxt = (toks[k - 1] if k else ""), (toks[k + 1] if k + 1 < len(toks) else "")
        # a minus after a number or a name takes away ("10 − 3", "ten minus three", "n minus 1"): not a sign
        # (either way round when said after a number: "zero minus one" is 0 − 1 or the list [0, −1]; and after a
        # number's "e", which may be an exponent's sign or Euler's e: "three e minus four" is 3e-4, "two e minus one"
        # may be 2e − 1)
        sci = prev == "e" and k >= 2 and (toks[k - 2][:1].isdigit() or toks[k - 2] in UNIT_VALUE)
        binary = tok == "minus" and not sci and (bool(run) or prev in (")", "]") or (len(prev) == 1 and prev.isalpha() and prev != "a"))
        if tok in ("minus", "negative") and (nxt[:1].isdigit() or nxt in UNIT_VALUE):
            close()
            sign[0] = 0 if binary or sci else -1                             # "from -5 to 3" is not "from 5 to -3"
            continue
        if re.fullmatch(r"\d+h\d+", tok):                                     # 0x10: 16, or "one zero" as said
            close()
            out.append({int(x) for x in tok.split("h")})
            continue
        if re.fullmatch(r"\d+(?:[.p]\d+)?x_?[kmb]n?\d+", tok):
            n, rest = tok.split("x")
            low, letter, scale = rest.startswith("_"), re.match(r"_?([kmb]n?)", rest).group(1), re.sub(r"\D", "", rest)
            sg = 1 if run or not sign[0] else sign[0]
            close()
            v = {sg * scaled(n, int(scale)), f"{'-' if sg < 0 else ''}{n.replace('p', '.')}{letter[0]}"}
            out.append(v | ({sg * exact(n.replace("p", "."))} if low and letter in ("m", "b") else set()))
            continue
        if tok in ("k", "m", "b", "bn") and run:                              # "seven B" said for 7B: its tag
            close()
            out[-1] |= {f"{int(x) if x == int(x) else x:g}{tok[0]}" for x in out[-1] if not isinstance(x, str)}
            continue
        if tok == "one" and not run and (prev in ONE_NOT_AFTER or nxt in ONE_NOT_BEFORE):
            close()
            continue                                                         # "the one", "one of these": a thing
        if re.fullmatch(r"\d\d\d0s", tok):
            close()
            out.append({int(tok[:-1]), int(tok[2:-1])})                  # the 1990s, the nineties
            continue
        if tok == "oh" and run and run[-1] in UNIT_VALUE and nxt in UNIT_VALUE:
            run.append("oh")                                                 # nineteen oh five
            continue
        if tok == "and" and run and run[-1] in SCALE_VALUE and (nxt in UNIT_VALUE or nxt.isdigit()):
            continue                                                         # one hundred and five
        if tok in ORDINAL_VALUE and run and run[-1] in UNIT_VALUE and UNIT_VALUE[run[-1]] >= 20 and ORDINAL_VALUE[tok] < 10:
            run.append(DIGIT[ORDINAL_VALUE[tok]])                            # twenty-first
            close()
            continue
        numeric = (tok[0].isdigit() or tok in UNIT_VALUE or tok in SCALE_VALUE or (tok == "point" and (run or (unit(nxt) and prev in POINT_VALUE)))
                   or (tok == "a" and nxt in SCALE_VALUE))
        if numeric:
            if run and unit(tok) and unit(run[-1]) and "point" not in run and "oh" not in run[-1:]:
                close()                                                      # one two three: three numbers
            run.append("one" if tok == "a" else tok)
            continue
        close()
        if tok == "second" and prev == "a" and (not nxt or not nxt[0].isalnum() or nxt in A_SECOND_BEFORE
                                                or (k >= 2 and toks[k - 2] in A_SECOND_AFTER)):
            out.append({1})                                                  # "wait a second, then": one second
        elif tok in ORDINAL_VALUE and not (tok == "second" and prev and (prev[0].isdigit() or prev in UNIT_VALUE)):
            out.append({ORDINAL_VALUE[tok]})
    close()
    return out


def _lone(xs, ys):
    """The values in xs left over once each is paired with a different value of ys it can mean."""
    used, lone = set(), []
    for v in xs:
        j = next((j for j, w in enumerate(ys) if j not in used and v & w), None)
        if j is None:
            lone.append(v)
        else:
            used.add(j)
    return lone


def _joined(xs, ys):
    """Whether numbers written apart on one side ("9:41", "80/20") are the other side's numbers read together."""
    import itertools
    if not xs or not ys or len(xs) > 4 or len(ys) > 4 or len(xs) == len(ys):
        return False
    a, b = (xs, ys) if len(xs) > len(ys) else (ys, xs)
    digits = lambda v: {str(int(x)) for x in v if not isinstance(x, str) and x == int(x)}  # noqa: E731

    # the side with more pieces splits, in order, into runs that each read as the other side's next number: 9|41
    # and 10|15 for "nine forty one and ten fifteen"; "1 red and 23 blue" has no such split against "12 and 3"
    def fit(i, k):
        if k == len(b):
            return i == len(a)
        for j in range(i + 1, len(a) - (len(b) - k - 1) + 1):
            if {"".join(p) for p in itertools.product(*[digits(v) for v in a[i:j]])} & digits(b[k]) and fit(j, k + 1):
                return True
        return False
    return fit(0, 0)


OVER_VERB = set("""go goes went going gone look looks looked looking move moves moved moving hand hands handed turn turns
turned flip flips flipped pass passes passed run runs ran read reads think thinks carry carries carried roll rolls rolled
jump jumps jumped fall falls fell step steps stepped slide slides slid take takes took hop hops hopped loop loops looped
iterate iterates iterated walk walks walked come comes came get gets got sum sums summed summing average averages
averaged averaging train trains trained training softmax max min mean means integrate integrates integrated""".split())
# a word next to a number that says the number is some kind of bound, however loosely ("max 3", "up to 3", "within 3",
# "over the three heads"), and which way: a bound the other side states on that number the same way is then a
# paraphrase ("at most three" for "up to 3"), and one the other way is not ("at least eight" for "up to 8")
NEAR_UP = set("greater more bigger larger higher least above over exceed exceeds exceeding beyond min minimum".split())
NEAR_DOWN = set("less fewer smaller lower most below under beneath max maximum up upto within".split())
NEAR_BOUND = NEAR_UP | NEAR_DOWN | {"between"}  # "between 3 and 5" holds both ends
NEAR_PLAIN = set("least most max maximum min minimum up upto within".split())  # "5 max": no subject to turn round
NEAR_FITS = {"up": {"gt", "ge"}, "down": {"lt", "le"}, "both": {"gt", "ge", "lt", "le"}}
BOUND = re.compile(r"\b(?:(?:no|not|never)\s+)?(?:(?:less|fewer|smaller|lower|greater|more|bigger|larger|higher)\s+than"
                   r"(?:\s+or\s+equal\s+to)?|at\s+(?:least|most)|below|above|under|over|beneath)\s+$")
_WAY = r"(?:more|less|fewer|greater|higher|lower|above|below|under|over|up|down|beyond|older|younger|later|earlier|newer|" \
       r"bigger|larger|smaller|longer|shorter)"
_NOT_MOVE = r"(?!\s+(?:to|by|\d|(?:" + "|".join(sorted(UNIT_VALUE, key=len, reverse=True)) + r")\b))"
BOUND_AFTER = re.compile(r"^\s*(?:(?:[a-z]+\s+)?or\s+(?:" + _WAY[3:-1] + r"|so)\b" + _NOT_MOVE
                         + r"|and\s+(?:" + "|".join(sorted(AND_WAY)) + r")\b" + _NOT_MOVE  # "90 and above", "5 and under"
                         + r"|and\s+(?:" + "|".join(sorted(AND_TIME)) + r")(?=\s*$|\s+(?:"
                         + "|".join(sorted(w for w in AND_NEXT if w)) + r")\b)"           # "3.8 and later is supported"
                         + r"|plusend\b|plus\b(?=\s*(?:$|[,.;:!?)\u2014]|(?:" + "|".join(sorted(PLUS_COUNT)) + r")\b))"  # "18+", "3 plus years"
                         + r"|(?:[a-z]+\s+)?at\s+(?:most|least)\b"
                         r"|is\s+(?:(?:less|smaller|lower|greater|more|bigger|larger|higher)\s+than|at\s+(?:most|least)"
                         r"|below|above|under|over)\b)")  # "5 or more"; "0 is less than x" holds x above 0


def _bounded(text, lang=None, loose=False):
    """[(values, end)] for each number the line holds to a bound: "at least five", "more than 5", "5 or more"
    (end: lt, gt, le or ge), and (values, "percent") for each percentage. "1 over 3" is a fraction, not a bound.
    loose also gives (values, "near:up", "near:down" or "near:both") for each number with a bound word beside it
    (NEAR_UP, NEAR_DOWN): "max 3" and "up to 3" are down, "over the three heads" up, "between 3 and 5" both."""
    ws = words(re.sub(r"\bplus(?=\s*(?:[,.;:!?)\u2014]|$))", "plusend", re.sub(r"(?<=\d)\+(?![\w(+])", " plus", re.sub(
        r"(?<=\d)\+(?=\s+[A-Za-z]{2,})", " plusend", re.sub(r"(?<=[\d}]):(?=\d)", " to ", str(text))))), lang)
    # ("plusend": a plus that ends its clause, "18+, welcome", or one glued to its number before a word, "100+
    # samples"; a ratio: "4.5:1 or more" is 4.5 to 1, "{{x}}:1" too; "18+" is 18 plus)
    # "It takes 2 passes, at least here": an "at least" after a comma hedges the sentence, not the number
    # ("It takes 5 passes, at most." ends on it: that is the bound)
    hedge = re.search(r"[,;:\u2013\u2014]\s*at\s+(?:least|most)\b(?!\s*(?:[.!?)\]]|$))", str(text), re.I)
    out, k = [], 0
    ws = [w if not (w == "two" and k and ws[k - 1] in ("equal", "up") and k + 1 < len(ws) and (
          ws[k + 1][:1].isdigit() or ws[k + 1] in UNIT_VALUE or ws[k + 1] == "minus")) else "to"
          for k, w in enumerate(ws)]  # "equal to 5", "up to 5" (words() reads "to" as two)
    isnum = lambda w: w[:1].isdigit() or w in UNIT_VALUE or w in SCALE_VALUE or w in ("point", "minus", "negative")  # noqa: E731
    while k < len(ws):
        if not isnum(ws[k]) or ws[k] in ("minus", "negative") and not (k + 1 < len(ws) and isnum(ws[k + 1])):
            k += 1
            continue
        j = k
        while j < len(ws) and (isnum(ws[j]) or (ws[j] == "and" and j + 1 < len(ws) and isnum(ws[j + 1])
                                               and ws[j - 1] in SCALE_VALUE)):
            j += 1
        vals = numbers(" ".join(ws[k:j]), lang)
        before, after = " ".join(ws[max(0, k - 6):k]) + " ", " ".join(ws[j:j + 5])
        m, n = BOUND.search(before), BOUND_AFTER.search(after)
        # "1 over 3" is a fraction and "go over 3 cases" a verb, not bounds
        frac = m and m.group().split()[-1] in ("over", "under") and k >= 2 and (
            isnum(ws[k - 2]) or (ws[k - 2] in OVER_VERB and ws[k - 1] == "over"))
        label = k and ws[k - 1] in LABEL_BEFORE                                # "Model 2 is below the baseline"
        cls = None
        if vals and not label and n:
            g = n.group().split()
            if g[0] == "is":                                                    # "0 is less than x": x is above 0
                w = g[-1] if g[1] == "at" else g[1]
                cls = {"most": "ge", "least": "le"}.get(w) or ("gt" if w in LT_WORDS | {"below", "under"} else "lt")
            elif len(g) >= 2 and g[-2] == "at":                                 # "5 stops at most", not "3, at most one"
                cls = None if hedge or (j + len(g) < len(ws) and isnum(ws[j + len(g)])) else "le" if g[-1] == "most" else "ge"
            elif g[-1] != "so":                                                 # "5 or more"; "5 or so" is no bound
                cls = "ge" if g[-1] in AND_UP | {"plus", "plusend"} else "le"
        # "between 3 and 5" is no bound of its own: it may be a range ("3-5", "3 to 5") or a pair ("the edge (3, 5)")
        if vals and not label and not cls and m and not frac:
            phrase = m.group().split()
            neg = phrase[0] in ("no", "not", "never")
            head = phrase[1] if neg else phrase[0]
            if head == "at":
                cls = "le" if "most" in phrase else "ge"
            elif head in LT_WORDS | {"below", "beneath", "under"}:
                cls = "ge" if neg else ("le" if "equal" in phrase else "lt")
            elif head in GT_WORDS | {"above", "over"}:
                cls = "le" if neg else ("ge" if "equal" in phrase else "gt")
        if cls:
            out.append((vals[0], cls))
        elif vals and loose:
            # "3+ retries" is 3 plus: at least 3 ("3 plus 4" and "3 levels plus the root" are not)
            # a comparison after the number makes the number its subject, which turns it round: "9 sits above 4"
            # holds 4 below 9, so 9 is a ceiling ("max" or "minimum" after a number keep their way: "5 max")
            before, after = set(ws[max(0, k - 3):k]), set(ws[j:j + 2])
            if k and ws[k - 1] == "and" and "between" in ws[max(0, k - 6):k - 1]:
                before = (before - {"between"}) | {"most"}                  # "between 3 and 5": 5 is a ceiling
            elif "between" in before:
                before = (before - {"between"}) | {"least"}                 # and 3 a floor
            up = (before & NEAR_UP) | (after & NEAR_UP & NEAR_PLAIN) | (after & NEAR_DOWN - NEAR_PLAIN)
            down = (before & NEAR_DOWN) | (after & NEAR_DOWN & NEAR_PLAIN) | (after & NEAR_UP - NEAR_PLAIN)
            if ws[j:j + 1] == ["plus"] and not (j + 1 < len(ws) and isnum(ws[j + 1])):
                up = up | {"plus"}
            near = before | after
            way = {"up" if up else None, "down" if down else None} - {None}
            if len(way) == 2:
                out.append((vals[0], "near:both"))
            elif way:
                out.append((vals[0], "near:" + way.pop()))
        if vals and (ws[j:j + 1] == ["percent"] or ws[j:j + 2] == ["per", "cent"]):  # a percentage is its own unit
            out.append((vals[-1], "percent"))
        k = j
    return out


UNIT_OF = {}
for _fam, _names in (("time", {"nanosecond": "ns", "microsecond": "us µs", "millisecond": "ms msec", "second": "s sec secs",
                               "minute": "min mins", "hour": "h hr hrs", "day": "", "week": "wk wks", "month": "",
                               "year": "yr yrs"}),
                     ("size", {"bit": "", "byte": "", "kilobyte": "kb kib", "megabyte": "mb mib", "gigabyte": "gb gib",
                               "terabyte": "tb tib", "kilobit": "kbit kbps", "megabit": "mbit mbps", "gigabit": "gbit gbps",
                               "terabit": "tbit tbps"}),
                     ("length", {"millimetre": "mm millimeter millimeters", "centimetre": "cm centimeter centimeters",
                                 "metre": "meter meters", "kilometre": "km kilometer kilometers", "inch": "in inches",
                                 "foot": "ft feet", "yard": "yd yds", "mile": "mi"}),
                     ("weight", {"milligram": "mg", "gram": "", "kilogram": "kg kilo kilos", "tonne": "ton tons"}),
                     ("temp", {"celsius": "centigrade", "fahrenheit": "", "kelvin": "kelvins"})):
    for _unit, _more in _names.items():
        for _w in [_unit, _unit + "s"] + _more.split():
            UNIT_OF[_w] = (_fam, _unit)
for _w, _unit in (("gig", "gigabyte"), ("gigs", "gigabyte"), ("meg", "megabyte"), ("megs", "megabyte")):
    UNIT_OF[_w] = ("size", _unit)                                    # "16 gig" is 16 gigabytes


def unit_plural(u):
    """"seconds", but "celsius" (a scale has no plural)."""
    return u if u in ("celsius", "fahrenheit") else u + "s"


# the units spelt out, which the speech check holds beside a number ("5 s" is spoken "5 seconds"; "in", "min", "h"
# are words too, so the short forms are left to the written lines)
SPEECH_MEASURE = {w for w, (_, u) in UNIT_OF.items() if w in (u, u + "s") or w in ("feet", "inches", "kilos")}


def _units(text, lang=None, ctx=False):
    """[(values, family, unit)] for each number a line gives a unit: "5 seconds", "5 s", "8 GB", "3 km". With ctx,
    each also carries the words around it in its clause, up to the amounts on either side ({"wait", "then"} for
    "5 seconds" in "wait 5 seconds then 5 minutes")."""
    if ctx:
        out = []
        # (a label's colon or bracket keeps its amount: "Ping: 5 ms", "Timeout (5 s)")
        parts = []
        for part in re.split(r"[,;!?\u2014]|\.(?!\d)", str(text)):
            # a colon after a label keeps its amount ("Ping: 5 ms"); after an amount it ends a clause ("Retry after
            # 5 s: give up after 5 min")
            cur = ""
            for piece in part.split(":"):
                if cur and re.search(r"\d", cur) and not re.fullmatch(r"\s*[A-Za-z]+\s+\d+\s*", cur):
                    parts.append(cur)
                    cur = piece
                else:
                    cur = cur + ":" + piece if cur else piece
            parts.append(cur)
        for part in parts:
            # a list label ("Step 1: wait 5 seconds") places every amount after it: step 1's 5 seconds is not step 2's
            lab = re.match(r"\s*([A-Za-z]+)\s+(\d+|[A-Za-z]+)\s*:", part)
            if lab and not lab.group(2).isdigit() and lab.group(2).lower() not in UNIT_VALUE:
                lab = None
            part_ = part[lab.end():] if lab else part
            found, ws = _units_at(part_, lang)
            for n, (v, fam, u, k, j) in enumerate(found):
                lo = found[n - 1][4] + 1 if n else 0
                hi = found[n + 1][3] if n + 1 < len(found) else len(ws)
                out.append((v, fam, u, {w for w in ws[lo:k] + ws[j + 1:hi] if w not in UNIT_CTX_SKIP
                                        and not w[:1].isdigit() and w not in UNIT_VALUE and w not in UNIT_OF}
                            | ({f"{lab.group(1).lower()} {UNIT_VALUE.get(lab.group(2).lower(), lab.group(2))}"} if lab else set())))
        return out
    return [x[:3] for x in _units_at(text, lang)[0]]


UNIT_CTX_SKIP = {"the", "a", "an", "and", "of", "is", "are", "it", "its", "this", "that", "for", "in"}


def _units_at(text, lang=None):
    """_units' (values, family, unit), each with where its number starts and where its unit is in the words, and
    the words."""
    # a capital before a small b is bits ("8 Gb", "100 Mb"), which lower case would read as bytes
    text = re.sub(r"(?<=\d)\s*°\s*([CF])\b", lambda m: " degrees " + {"c": "celsius", "f": "fahrenheit"}[m.group(1).lower()],
                  str(text), flags=re.I)
    text = re.sub(r"(?<=\d)\s?([KMGT])b(?:it)?s?\b", lambda m: " " + {"K": "kilo", "M": "mega", "G": "giga", "T": "tera"}[
        m.group(1)] + "bits", str(text))
    ws, out, k = words(text, lang), [], 0
    isnum = lambda w: w[:1].isdigit() or w in UNIT_VALUE or w in SCALE_VALUE or w == "point"  # noqa: E731
    while k < len(ws):
        if not isnum(ws[k]):
            k += 1
            continue
        j = k
        while j < len(ws) and isnum(ws[j]):
            j += 1
        vals = numbers(" ".join(ws[k:j]), lang)
        # a temperature's scale comes after "degrees": "10 degrees Celsius" ("90 degrees" alone may be an angle)
        if vals and j + 1 < len(ws) and ws[j] in ("degree", "degrees") and UNIT_OF.get(ws[j + 1], ("",))[0] == "temp":
            out.append((vals[-1],) + UNIT_OF[ws[j + 1]] + (k, j + 1))
        elif vals and j < len(ws) and ws[j] in UNIT_OF:
            out.append((vals[-1],) + UNIT_OF[ws[j]] + (k, j))
        k = j
    return out, ws


# words after a number that are not the thing it counts ("one more time", "2 of them", "3 and 4")
COUNT_SKIP = set("""the and for with from into that this than then more less fewer times time of or per each every are
was were is has have had not its all any one ones out off but nor yet so too also only just about over under""".split())


# words that count without a number: "both pointers" is the two pointers, "a single pass" one pass
# ("twice" counts times, not things: "Visit a node twice" is not "Visit 2 nodes"; "a double value" is a type)
COUNT_WORD = {"a": 1, "an": 1, "single": 1, "lone": 1, "sole": 1, "both": 2, "pair": 2, "couple": 2, "twin": 2,
              "twins": 2, "dual": 2, "halves": 2, "trio": 3, "dozen": 12}
COUNT_AFTER = {"halves", "pairs", "twins"}  # a count word after its noun: "the sorted halves"


def _counted(text, lang=None):
    """[(values, noun)] for each number a line puts before a thing it counts: "five retries", "3 nodes"."""
    out = []
    # each clause on its own ("Layer 1: 64 units" is 64 units, not 164); "4.5:1 contrast" is 4.5 to 1; "10,800" whole
    for part in re.split(r"(?<!\d),|,(?!\d)|[:;!?()]|\.(?!\d)", re.sub(r"(?<=[\d}]):(?=\d)", " to ", str(text))):
        out += _counted_part(part, lang)
    return out


def _counted_part(text, lang=None):
    ws, out = words(text, lang), []
    for k in range(len(ws) - 1):
        w, nxt = ws[k], ws[k + 1]
        # "3 out of 4 tests", "2 of the 10 cards": a part and its whole, said either way round
        if k and ws[k - 1] == "of" or (k >= 2 and ws[k - 2:k] == ["of", "the"]):
            continue
        if (w[:1].isdigit() or w in UNIT_VALUE or w in SCALE_VALUE) and not (nxt in UNIT_VALUE or nxt in SCALE_VALUE) \
                and re.fullmatch(r"[a-z]{3,}", nxt) and nxt not in COUNT_SKIP and nxt not in NEAR_BOUND:
            j = k
            while j > 0 and (ws[j - 1][:1].isdigit() or ws[j - 1] in UNIT_VALUE or ws[j - 1] in SCALE_VALUE
                             or ws[j - 1] in ("point", "and")):
                j -= 1
            vals = numbers(" ".join(ws[j:k + 1]), lang)
            if vals:
                out.append((vals[-1], nxt))
    return out


def _owned(text, lang=None):
    """[(owner, values, noun)] for each count a name holds: "Give Alice 2 nodes and Bob 3 nodes" gives (alice, 2,
    nodes) and (bob, 3, nodes); "node A has 2 edges" (a, 2, edges). The owner is a capitalised word (not the
    sentence's first), a lone capital letter or a word after "the" ("the client") within the three words before the
    number."""
    raw = re.findall(r"[^\W_]+(?:[.'][^\W_]+)*|[.!?;]", str(text))
    out = []
    for k, t in enumerate(raw):
        if not t[:1].isdigit() and t.lower() not in UNIT_VALUE:
            continue
        owner = None
        for j in range(k - 1, max(-1, k - 4), -1):
            w = raw[j]
            if w in ".!?;":
                break
            start = j == 0 or raw[j - 1] in ".!?;"
            if (w[:1].isupper() and not start and w.lower() not in UNIT_VALUE) or (len(w) == 1 and w.isupper() and w != "I"):
                owner = w.lower()
                break
            # or a role after "the": "Give the client 2 nodes and the server 3 nodes"
            if j and raw[j - 1].lower() in ("the", "each", "every") and re.fullmatch(r"[a-z]{3,}", w) \
                    and w not in COUNT_SKIP and w not in UNIT_VALUE and w not in SCALE_VALUE:
                owner = w
                break
        if owner:
            for v, noun in _counted(" ".join(raw[k:k + 3]), lang)[:1]:
                out.append((owner, v, noun))
    return out


def _ranges(text, lang=None):
    """[(start values, end values)] for each "A to B" (also "from A to B", "A through B", "A → B") a line says, and
    each "A over B" or "A out of B" (2/3 is "2 over 3")."""
    if not english(lang):
        return []
    num = r"(?:minus\s+|negative\s+)?(?:\d[\d,.]*|(?:" + "|".join(sorted(UNIT_VALUE, key=len, reverse=True)) + \
          r"|hundred|thousand|million|billion|point|and)(?:[\s-]+(?:" + "|".join(sorted(UNIT_VALUE, key=len, reverse=True)) + \
          r"|hundred|thousand|million|billion|point|and))*)"
    t = spoken(text, lang).lower()
    out = []
    # (and each part and whole: "2/3" is "2 over 3", "3 out of 4": turned round, it is another fraction)
    for m in re.finditer(r"(?<![\w.])(" + num + r")\s+(?:to|through|thru|until|till|over|out\s+of)\s+(" + num + r")(?!\w|\.\d)", t):
        a, b = numbers(m.group(1), lang), numbers(m.group(2), lang)
        if len(a) == 1 and len(b) == 1:
            out.append((a[0], b[0]))
    return out


ACTION_FILLER = {"we", "you", "i", "they", "then", "so", "just", "and", "now", "also", "always", "simply", "please",
                 "it", "the", "a", "an", "this", "that", "them", "do", "don't", "should", "must", "can", "will", "to",
                 "is", "are", "was", "were", "be", "been", "gets", "get", "only"}


def _stem(w):
    """A verb or noun without its plural or third-person s ("skips" skip, "passes" pass, "pass" stays pass)."""
    if len(w) > 4 and re.search(r"(?:s|sh|ch|x|z)es$", w):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def contradiction(cap, say, lang=None):
    """(what the caption has, what the voice has) when a caption says the opposite of its voice: one side has a
    'not' or a minus the other lacks, the two take opposite ends of a comparison, or each shows a number the other
    does not say. None when they agree. Leaving something else out is not a contradiction (the agreement ratio
    judges that)."""
    # (a decimal's "%" spoken() leaves for the script gate, "r = 1.5 % (size)", is the sign the other side says, or
    # "percent" when it says neither: "r = 1.5 (size)" has lost it)
    # (only the signs spoken() left are settled: one it read, "x = 7.5 % (n - 1)" as modulo, keeps its reading)
    def settle(t, other):
        said = spoken(t, lang) if english(lang) else ""
        if re.search(r"[a-z] %\s*\(", said):   # (modulo where the other side says "mod" after the same word)
            o = spoken(other, lang)
            return re.sub(r"\b([A-Za-z]+) %(?=\s*\()", lambda m: m.group(1) + (
                " modulo" if re.search(rf"\b{re.escape(m.group(1))}\s+mod(?:ulo)?\b", o, re.I) else " percent"), said)
        return t
    cap, say = settle(cap, say), settle(say, cap)
    ca, cb = meaning(cap, lang, counts=True), meaning(say, lang, counts=True)
    ua, ub = meaning(cap, lang, True, True), meaning(say, lang, True, True)  # both read the same way round
    if english(lang):
        # "unless" is "if not", and the other side may say it as "until" or "only if": "Keep going unless it
        # converges" is "keep going until it converges"; "Skip it unless it changed", "only process it if it changed"
        # ("only if" with the same action is the opposite: "Skip it unless it changed" against "Skip it only if it
        # changed"; the action turned round is the same rule: "Only process it if it changed")
        unl = lambda t: len(re.findall(r"\bunless\b", str(t), re.I))  # noqa: E731
        till = lambda t: re.search(r"\b(?:until|till)\b", str(t), re.I)  # noqa: E731
        only = lambda t: re.search(r"\bonly\s+(?:\w+\s+){0,4}?(?:if|when)\b", str(t), re.I)  # noqa: E731
        # (the action is the main clause's verb: a shortened caption, "Skip unless changed" for "Skip it only if it
        # changed", is still the same action)
        def action(t):
            ws = words(t, lang)
            if "unless" in ws:
                k = ws.index("unless")
                head = ws[:k] if k else []
            elif ws[:1] == ["only"]:
                rest = ws[1:]
                head = rest[:next((j for j, w in enumerate(rest) if w in ("if", "when")), len(rest))]
            else:
                head = ws[:ws.index("only")] if "only" in ws else ws
            if not head:   # "Unless it changed, skip it": the clause after the comma
                rest = str(t).split(",", 1)
                head = words(rest[1], lang) if len(rest) > 1 else []
            return {_stem(w) for w in head if w not in ACTION_FILLER}

        def cond(t):   # the condition: the words after "unless", "if" or "when"
            ws = words(t, lang)
            k = next((j for j, w in enumerate(ws) if w in ("unless", "if", "when")), len(ws))
            return {_stem(w) for w in ws[k + 1:] if w not in ACTION_FILLER}

        def same_action(x, y):
            return bool(x and y) and (x <= y or y <= x)
        # (the opposite rule only when the condition is the same too: "Retry unless the call fails" and "Retry only
        # if the call passes" say one thing in two ways)
        for c, mine_t, other_t in ((ca, cap, say), (cb, say, cap)):
            if unl(mine_t) and not unl(other_t) and (till(other_t) or (only(other_t) and not (
                    same_action(action(mine_t), action(other_t)) and same_action(cond(mine_t), cond(other_t))))):
                c["not"] -= min(c["not"], unl(mine_t))
                if not c["not"]:
                    del c["not"]
    a, b = set(ca), set(cb)
    mine, theirs = set(), set()
    for one in ("not", "minus", "pm"):
        if one == "minus" and "dash" in a | b:
            continue
        if one == "minus" and ("minus" in a) != ("minus" in b) and "neg" in (b if "minus" in a else a) \
                and LONE_MINUS.search(str(cap if "minus" in a else say)):
            continue                                                    # "Charge: −" against "the charge is negative"
        if one == "pm" and ("pm" in a) != ("pm" in b) and {"plus", "minus"} <= (b if "pm" in a else a):
            continue                                                    # "+ or −" against "a plus or a minus"
        if one == "not" and english(lang):
            if ca["not"] == cb["not"]:
                continue
            more, text, other, count, fewer = (mine, cap, say, ca, cb) if ca["not"] > cb["not"] else (theirs, say, cap, cb, ca)
            if fewer["not"] == 0:
                # a 'not' on one side only: one the other side says another way is no news: "invalid" as "wrong"
                # (NEG_SYN; not "valid", nor "active" for "disabled")
                ws, ow = words(text, lang), set(words(other, lang))
                said = " " + " ".join(words(other, lang)) + " "
                spare = sum(1 for w in ws if w in NEG_ADJ and w not in ow and _neg_base(w) not in ow
                            and ((NEG_ALIKE & ow) or any(f" {x.replace('_', ' ')} " in said for x in NEG_SYN.get(w, ()))))
                if count["not"] > spare:
                    more.add("not")
            elif _not_turned(text, other, lang):
                # both say 'not', one more often: only a 'not' on a word the other side says plainly is news
                # ("invalid and unsorted" against "valid and unsorted"); a clause the voice adds ("It's not a
                # palindrome, since the ends don't match") is not
                more.add("not")
            continue
        pa, pb = ("pm" in a and one == "minus"), ("pm" in b and one == "minus")  # ± holds its minus
        if (one in a or pa) != (one in b or pb):
            (mine if one in a or pa else theirs).add(one)
    until = [bool(re.search(r"\b(?:until|till|unless)\b", str(t), re.I)) for t in (cap, say)]
    for x, y in OPPOSITE:
        if (x, y) == ("succeed", "fail") and until[0] != until[1]:
            continue                                                    # "retry on failure", "retry until it succeeds"
        # one side has more of one end and less of the other: "< p ... > p" against "> p ... > p", not "true or
        # false" against "true"
        if (ua[x] > ub[x] and ua[y] < ub[y]) or (ua[y] > ub[y] and ua[x] < ub[x]):
            mine |= set(ua) & {x, y}
            theirs |= set(ub) & {x, y}
    # before and after one thing turned round: "Visit the parent before the child" against "after the child"
    if english(lang):
        opp = {"before": "after", "after": "before", "inside": "outside", "outside": "inside"}
        ra_, rb_ = _relations(cap, lang), _relations(say, lang)
        # (unless the other side also says it with nothing after: "points outside the circle are thrown away; we
        # count the ones inside" counts the inside ones too)
        bare = lambda r, t: re.search(r"\b" + r + r"\b\s*(?:[,.;:!?)\u2014]|$)", str(t), re.I)  # noqa: E731
        for r, thing in ra_ - rb_:
            if (opp[r], thing) in rb_ - ra_ and not bare(r, say) and not bare(opp[r], cap):
                mine.add(r)
                theirs.add(opp[r])
    # a bound on one side only, on a number both sides say: "at least 5 retries" against "5 retries"
    if english(lang):
        ba, bb = _bounded(cap, lang, True), _bounded(say, lang, True)
        for side, bound, held, text in ((mine, ba, bb, say), (theirs, bb, ba, cap)):
            rest = numbers(text, lang)
            # the other side holds the number too when it states a bound on it or puts a bound word beside it that
            # points the same way ("max 3" for "at most three", not "up to 8" for "at least eight")
            for v, cls in bound:
                if not cls.startswith("near") and any(v & x for x in rest) and not any(
                        v & x for x, c in held if (c == "percent") == (cls == "percent") and (
                            not c.startswith("near") or cls in NEAR_FITS[c[5:]])):
                    side.add(cls)                                       # "50 percent" against "50"; "at least 5" against "5"
    else:  # the same in another language: "al menos 5 nodos" against "cinco nodos", not "máximo 3" against "como máximo tres"
        ba, bb = _local_bounded(cap, lang), _local_bounded(say, lang)
        ha, hb = _local_held(cap, lang), _local_held(say, lang)
        for side, bound, held, text in ((mine, ba, hb, say), (theirs, bb, ha, cap)):
            rest = numbers(text, lang)
            same = bb if bound is ba else ba
            for v, cls in bound:
                # held by a bound word beside it, or by the same bound ("18 años o más" against "dieciocho años o más")
                if any(v & x for x in rest) and not any(v & x and cls in NEAR_FITS[way] for x, way in held) \
                        and not any(v & x and c == cls for x, c in same):
                    side.add(cls)
    # a homophone of a number in place of the word: the voice's "two the server" for the caption's "to the server" is
    # read as the number (the speech check folds them, since they sound alike; the written lines must not)
    if english(lang):
        wa, wb = words(cap, lang), words(say, lang)
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=wa, b=wb, autojunk=False).get_opcodes():
            if op == "replace" and i2 - i1 == j2 - j1:
                for x, y in zip(wa[i1:i2], wb[j1:j2]):
                    # "oh" and "nought" are how zero is said ("two point oh"), not words that sound like it
                    if {x, y} & {"oh", "nought"}:
                        continue
                    if HOMOPHONE.get(x) == y or HOMOPHONE.get(y) == x:
                        mine.add(x)
                        theirs.add(y)
    # one number in two units: "wait five seconds" against "wait five minutes"
    show = lambda v: "/".join(f"{int(x):,}" if x == int(x) else f"{x:g}" for x in sorted(x for x in v if not isinstance(x, str)))  # noqa: E731
    if english(lang):
        qa_, qb_ = _units(cap, lang, True), _units(say, lang, True)
        # (each pair once, named on both sides: "caption has 5 minutes where the voice says 5 seconds")
        flagged = False
        for side, there, mine_u, theirs_u in ((mine, theirs, qa_, qb_), (theirs, mine, qb_, qa_)):
            if side is theirs and flagged:
                break
            for v, fam, u, cx in mine_u:
                same = [(u2, len(cx & c2), cx & c2) for v2, f2, u2, c2 in theirs_u if f2 == fam and v & v2]
                # the one said in the same words: "wait 5 seconds, then 5 minutes" against "wait 5 minutes, then 5
                # seconds" swaps them, though each unit is said somewhere; "retry after 5 s, give up after 5 min"
                # against "give up after five minutes, retry after five seconds" only says them the other way round
                if not same:
                    # the number in a unit of another kind that this side does not give it: "wait 5 seconds" against
                    # "wait 5 meters"
                    alien = [u2 for v2, f2, u2, _ in theirs_u if f2 != fam and v & v2
                             and not any(f3 == f2 and v2 & v3 for v3, f3, _, _ in mine_u)]
                    if alien:
                        side.add(f"{show(v)} {unit_plural(u)}")
                        there.add(f"{show(v)} {unit_plural(alien[0])}")
                        flagged = True
                    continue
                best = max((n for _, n, _ in same), default=0)
                other = [(u2, c2) for u2, n, c2 in same if n == best]
                if other and u not in [u2 for u2, _ in other]:
                    # (with the words that place it, when the line has both units: "5 seconds (not)")
                    at = " (" + " ".join(sorted(other[0][1])[:3]) + ")" if other[0][1] and len(theirs_u) > 1 else ""
                    side.add(f"{show(v)} {unit_plural(u)}{at}")
                    there.add(f"{show(v)} {unit_plural(other[0][0])}{at}")
                    flagged = True
    # a range turned round: "from 2 to 4" against "from 4 to 2"
    ra, rb = _ranges(cap, lang), _ranges(say, lang)
    for a1, b1 in ra:
        if not any(a1 & a2 and b1 & b2 for a2, b2 in rb) and any(a1 & b2 and b1 & a2 and not a1 & b1 for a2, b2 in rb):
            show = lambda v: "/".join(f"{int(x):,}" if x == int(x) else f"{x:g}" for x in sorted(x for x in v if not isinstance(x, str)))  # noqa: E731
            mine.add(f"{show(a1)} to {show(b1)}")
            theirs.add(f"{show(b1)} to {show(a1)}")
    # a caption's "Point 2:" is a list label: the voice's "back to point two" is that label, not 0.2
    labels = {int(n) for n in re.findall(r"\bpoint\s+(\d+)\b(?!\.\d)", str(cap), re.I)}
    na = numbers(cap, lang)
    nb = numbers(re.sub(r"\b(point)(?=\s+(\w+)\b)", lambda m: m.group(1) + (" number" if UNIT_VALUE.get(
        m.group(2).lower()) in labels else ""), str(say), flags=re.I), lang)
    lone_a, lone_b = _lone(na, nb), _lone(nb, na)
    if lone_a and lone_b and not english(lang):
        # a comma between digits is the decimal mark ("3,5"), or two numbers ("el punto (3,5)", "x en [0,1]", "1,2 y
        # 3"): either reading of either side that agrees is enough
        split = lambda t: re.sub(r"(?<=\d),(?=\d)", ", ", str(t))  # noqa: E731
        for xa, xb in ((numbers(split(cap), lang), nb), (na, numbers(split(say), lang)),
                       (numbers(split(cap), lang), numbers(split(say), lang))):
            if not _lone(xa, xb) and not _lone(xb, xa):
                lone_a = lone_b = []
                break
    # "1/3" is one over three, not 13: numbers either side of "over" are not read together
    over = lambda t: re.search(r"(?:\d|\b(?:" + "|".join(UNIT_VALUE) + r"))\s+over\s+(?:\d|(?:" + "|".join(UNIT_VALUE) + r")\b)",  # noqa: E731
                               " ".join(words(t, lang)))
    if lone_a and lone_b and (over(cap) or over(say) or not _joined(lone_a, lone_b)):
        mine |= {show(v) for v in lone_a}
        theirs |= {show(v) for v in lone_b}
    if english(lang) and not (mine or theirs):
        # each count with its own thing: "2 red nodes and 3 blue nodes" against "3 red nodes and 2 blue nodes"
        ka, kb = _counted(cap, lang), _counted(say, lang)
        for noun in {n for _, n in ka} & {n for _, n in kb}:
            xs, ys = [v for v, n in ka if n == noun], [v for v, n in kb if n == noun]
            if _lone(xs, ys) and _lone(ys, xs):
                mine |= {f"{show(v)} {noun}" for v in _lone(xs, ys)}
                theirs |= {f"{show(v)} {noun}" for v in _lone(ys, xs)}
        # and with whoever holds it: "Give Alice 2 nodes and Bob 3 nodes" against "Give Alice 3 nodes and Bob 2 nodes"
        oa, ob = _owned(cap, lang), _owned(say, lang)
        for who, v, noun in oa:
            other = [v2 for w2, v2, n2 in ob if w2 == who and n2 == noun]
            if other and not any(v & v2 for v2 in other):
                mine.add(f"{who} {show(v)} {noun}")
                theirs |= {f"{who} {show(v2)} {noun}" for v2 in other}
    if mine or theirs:
        pass
    elif english(lang) and bool(lone_a) != bool(lone_b):
        # a count on one side only, of a thing the other side names with no count: "Use retries" against "Use five
        # retries". A number with no such noun on the other side ("Retry after a pause" against "Wait five seconds
        # before retrying") is left to the agreement ratio
        side, text, other, lone = (mine, cap, say, lone_a) if lone_a else (theirs, say, cap, lone_b)
        ow = words(other, lang)
        bare = {w.rstrip("s") for k, w in enumerate(ow) if not (k and (ow[k - 1][:1].isdigit() or ow[k - 1] in UNIT_VALUE
                                                                       or ow[k - 1] in SCALE_VALUE))}

        def worded(v, noun):  # the other side counts it in a word: "both pointers", "a single pass", "the sorted halves"
            return any(w.rstrip("s") == noun.rstrip("s") and any(COUNT_WORD.get(x) in v for x in ow[max(0, k - 3):k + 1] + [
                x for x in ow[k + 1:k + 2] if x in COUNT_AFTER]) for k, w in enumerate(ow))
        for v, noun in _counted(text, lang):
            if any(v & x for x in lone) and noun.rstrip("s") in bare and not worded(v, noun):
                side.add(f"{show(v)} {noun}")
    return (sorted(mine), sorted(theirs)) if mine or theirs else None


if __name__ == "__main__":
    for arg in sys.argv[1:] or [sys.stdin.read()]:
        print(spoken(arg))
        print(" ".join(words(arg)))
