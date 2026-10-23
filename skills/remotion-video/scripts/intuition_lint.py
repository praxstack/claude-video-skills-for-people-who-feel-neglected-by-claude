#!/usr/bin/env python3
"""intuition_lint.py: check rule C36 (picture first, name after) on script.json before anything is voiced.

C36 says the viewer watches an idea work on an everyday example and only then hears its name. The dl-01 remake
did it: "neuron", "input", "weight", "bias" and "sigmoid" came in its last chapter, taped onto parts the viewer had
already watched. A reviewer used to find a term used too early by reading the script; this finds it in a second.

The terms come from the brief:
  - a "## Terms" section (one term per line or comma separated; a leading "-" or "*" is ignored), else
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

Usage:
  python3 intuition_lint.py script.json [brief.md] [--terms a,b,c] [--name-chapter N] [--json]
"""
import argparse
import json
import re
import sys


def section(md, title):
    m = re.search(r"(?ims)^##\s+" + re.escape(title) + r"\s*$(.*?)(?=^##\s|\Z)", md)
    return m.group(1) if m else None


def terms_from_brief(md):
    body = section(md, "Terms")
    if body is not None:
        out = []
        for ln in body.splitlines():
            ln = re.sub(r"^\s*[-*]\s*", "", ln).strip()
            out += [t.strip(" \"'`") for t in ln.split(",") if t.strip(" \"'`")]
        return out
    body = section(md, "Picture first")
    if body is not None:
        return [t.strip() for t in re.findall(r"[\"“]([^\"”]{2,40})[\"”]", body)]
    return []


def term_regex(term):
    words = [re.escape(w) for w in term.split()]
    return re.compile(r"(?<![A-Za-z])" + r"\s+".join(words) + r"(?:s|es)?(?![A-Za-z])", re.I)


def excused(ln):
    why = ln.get("term_ok")
    return isinstance(why, str) and bool(why.strip())


def lint(script, terms, name_chapter=None):
    meta = script.get("meta", {})
    chapters = meta.get("chapters") or []
    if name_chapter is None:
        name_chapter = meta.get("name_chapter")
    if name_chapter is None:
        name_chapter = max(len(chapters) - 1, 0)
    lines = [ln for ln in script.get("lines", []) if isinstance(ln, dict)]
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
    if early and not any(ln.get("think") for ln in early):
        warns.append("no line before the naming chapter asks a question and waits (think)")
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
    with open(a.script, encoding="utf-8") as f:
        script = json.load(f)
    terms = [t.strip() for t in a.terms.split(",") if t.strip()] if a.terms else []
    if not terms and a.brief:
        with open(a.brief, encoding="utf-8") as f:
            terms = terms_from_brief(f.read())
    res = lint(script, terms, a.name_chapter)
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
