#!/usr/bin/env python3
"""intuition_lint.py: check rule C36 (picture first, name after) on script.json before anything is voiced.

C36 says the viewer watches an idea work on an everyday example and only then hears its name. The dl-01 remake
did it: "neuron", "input", "weight", "bias" and "sigmoid" came in its last chapter, taped onto parts the viewer had
already watched. A reviewer used to find a term used too early by reading the script; this finds it in a second.

The terms come from the brief:
  - a "## Terms" section (one term per line or comma separated; list marks, **bold**, and an explanation after ":",
    " - " or in brackets are ignored), else
  - every double-quoted word or phrase in the "## Picture first" section, else
  - --terms "weight,bias,sigmoid".
The naming chapter is meta.name_chapter, or --name-chapter N, or the last chapter.

Fails (exit 1) when
  - a term appears in the cap or say of a line before the naming chapter (matched whole-word, plural "s" allowed),
  - the first line of the film already holds a term.
Warns (never fails) when
  - a listed term never appears at all (the film promised a name it never gives),
  - no line before the naming chapter asks a question and waits ("think"),
  - the naming chapter is the first chapter, so the check has nothing to guard.
A line that must use a term early carries "term_ok": "<why>" in script.json; it is listed, not failed.
Only `cap` and `say` are read, not `show`. Exit 2 (not 1) when the script cannot be judged.

Usage:
  python3 intuition_lint.py script.json [brief.md] [--terms a,b,c] [--name-chapter N] [--json]
"""
import argparse
import json
import re
import sys


def die(msg):
    """A plain message on stderr and exit 2: the input could not be read or judged (1 means a check failed)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


def section(md, title):
    m = re.search(r"(?ims)^##[ \t]+" + re.escape(title) + r"[ \t]*\r?$(.*?)(?=^##\s|\Z)", md)
    return m.group(1) if m else None


def terms_of(line):
    """The terms one line of the Terms section names: "1. **weight**: how much a clue counts" is weight."""
    line = re.sub(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+", "", line)
    line = re.sub(r"\s\([^)]*\)", " ", line)   # "weight (a pull)", not the brackets of "O(n)"
    line = re.split(r":(?=\s|$|\*)|\s[-\u2013\u2014]\s", line)[0]   # "a, b: ..." and "a - ..." explain what they name
    return [t for t in (x.strip(" \t\"'`*_\u201c\u201d.") for x in line.split(",")) if t and t.lower() not in ("none", "n/a")]


NO_TERMS = r"\W*(?:none|no terms|n/a)\W*"


def terms_from_brief(md):
    md = md.lstrip("\ufeff")
    body = section(md, "Terms")
    out = []
    if body is not None:
        for ln in body.splitlines():
            out += terms_of(ln)
    # "None" says the film names nothing, so its quoted words are not taken for terms either
    if out or re.fullmatch(NO_TERMS, body or "", re.I):
        return [t for t in out if not re.fullmatch(NO_TERMS, t, re.I)]
    body = section(md, "Picture first")
    if body is not None:
        return [t.strip() for t in re.findall(r"[\"“]([^\"”]{2,40})[\"”]", body)]
    return []


SUFFIX = r"(?:e?s|e?d|ing|ings|ly|al|ness)?"


def term_regex(term):
    """Whole-word match that also catches plural and verb forms: weight -> weights, weighted, weighting."""
    parts = [w for w in re.split(r"[\s-]+", term) if w] or [term]   # "Bellman-Ford" is also said "Bellman Ford"
    words = [re.escape(w) for w in parts]
    last = parts[-1]
    tail = words[-1] + SUFFIX
    if last.lower().endswith("e") and len(last) > 3:
        tail = "(?:" + words[-1] + SUFFIX + "|" + re.escape(last[:-1]) + "ing)"
    elif re.search(r"[^aeiou]y$", last, re.I):                  # probability, probabilities; multiply, multiplied
        tail = "(?:" + words[-1] + SUFFIX + "|" + re.escape(last[:-1]) + "(?:ies|ied|ier|ically))"
    elif re.search(r"(?:^|[^aeiou])[aeiou][^aeiouwxy]$", last, re.I) and len(last) > 3:   # stop, stopped; bias, biassed; "set" is not "setting"
        tail = "(?:" + words[-1] + SUFFIX + "|" + words[-1] + re.escape(last[-1]) + "(?:ed|ing|ings))"
    return re.compile(r"(?<![A-Za-z])" + r"[\s-]+".join(words[:-1] + [tail]) + r"(?![A-Za-z])", re.I)


def excused(ln):
    """Whether the line carries a written reason: at least two different letters or digits, so no blank, invisible
    character or "." stands in for one."""
    why = ln.get("term_ok")
    return isinstance(why, str) and len({c for c in why if c.isalnum()}) >= 2


def as_int(v, what):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{what} must be a whole number, got {v!r}")
    return v


def lint(script, terms, name_chapter=None):
    """Raises ValueError when the script cannot be judged (no naming chapter, a chapter that is not a number)."""
    meta = script.get("meta") if isinstance(script.get("meta"), dict) else {}
    chapters = meta.get("chapters") if isinstance(meta.get("chapters"), list) else []
    if name_chapter is None:
        name_chapter = meta.get("name_chapter")
    if name_chapter is None:
        if not chapters:
            raise ValueError("no naming chapter: set meta.name_chapter, meta.chapters, or pass --name-chapter")
        name_chapter = len(chapters) - 1
    name_chapter = as_int(name_chapter, "name_chapter")
    if name_chapter < 0 or chapters and name_chapter >= len(chapters):   # -1 would turn the check off
        raise ValueError(f"name_chapter {name_chapter} is not a chapter" + (f" (0 to {len(chapters) - 1})" if chapters else ""))
    lines = [ln for ln in script.get("lines", []) if isinstance(ln, dict)]
    for ln in lines:
        as_int(ln.get("chapter", 0), f"line {ln.get('id')}: chapter")
    fails, warns, waived, seen = [], [], [], set()
    rx = {t: term_regex(t) for t in terms}
    for idx, ln in enumerate(lines):
        ch = ln.get("chapter", 0)
        text = f"{ln.get('cap', '')} {ln.get('say', '')}"
        for t, r in rx.items():
            if r.search(text):
                seen.add(t)
                if ch < name_chapter or idx == 0:
                    item = {"line": ln.get("id"), "term": t, "chapter": ch,
                            "why": "first line of the film" if idx == 0 and ch >= name_chapter else f"before naming chapter {name_chapter}"}
                    (waived if excused(ln) else fails).append(item)
    for t in terms:
        if t not in seen:
            warns.append(f"term {t!r} is never named in the film")
    early = [ln for ln in lines if ln.get("chapter", 0) < name_chapter]
    if early and not any(ln.get("think") and "?" in str(ln.get("cap", "")) for ln in early):
        warns.append("no line before the naming chapter asks a question (a question mark in cap) and waits (think)")
    if name_chapter == 0 and terms:
        warns.append("the naming chapter is chapter 0, so nothing is guarded: set meta.name_chapter")
    if not terms:
        warns.append("no terms to guard: add a '## Terms' section to the brief or pass --terms")
    return {"terms": terms, "name_chapter": name_chapter, "fail": fails, "warn": warns, "waived": waived}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("script")
    ap.add_argument("brief", nargs="?")
    ap.add_argument("--terms")
    ap.add_argument("--name-chapter", type=int)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.script, encoding="utf-8-sig") as f:
            script = json.load(f)
        if not isinstance(script, dict) or not isinstance(script.get("lines"), list):
            raise ValueError("not a script.json (an object with a lines list)")
    except (OSError, ValueError, RecursionError) as e:
        die(f"intuition_lint: cannot read {a.script}: {e}")
    terms = [t.strip() for t in a.terms.split(",") if t.strip()] if a.terms else []
    if not terms and a.brief:
        try:
            with open(a.brief, encoding="utf-8-sig") as f:
                terms = terms_from_brief(f.read())
        except (OSError, ValueError, LookupError) as e:
            die(f"intuition_lint: cannot read {a.brief}: {e}")
    try:
        res = lint(script, terms, a.name_chapter)
    except ValueError as e:
        die(f"intuition_lint: {e}")
    if a.json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    else:
        print(f"intuition_lint: {len(res['terms'])} term(s), naming chapter {res['name_chapter']}, "
              f"{len(res['fail'])} too early, {len(res['warn'])} warning(s)")
        for f_ in res["fail"]:
            print(f"  FAIL line {f_['line']}: '{f_['term']}' ({f_['why']})")
        for w in res["warn"]:
            print(f"  warn {w}")
        for w in res["waived"]:
            print(f"  waived line {w['line']}: '{w['term']}'")
    return 1 if res["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
