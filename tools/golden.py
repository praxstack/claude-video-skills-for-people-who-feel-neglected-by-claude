#!/usr/bin/env python3
"""golden.py: approved films still pass the script gate, and planted mistakes still fail it.

A new check can go wrong in two ways: it blocks a good film, or it misses what it was built for. This runs the script
gate, as for a film started today, on the approved examples (kai-paper is the owner-approved one) and any film folder
named on the command line, and fails if one is blocked. Then it plants at least 20 mistakes of each class in the
examples, one at a time, and fails if one gets past the check meant for it.

Usage:
  python3 tools/golden.py [film folder with script.json and brief.md ...]

It reads scripts and briefs only. The picture and the sound of a film are checked by qa.py on the finished film.
"""
import copy
import json
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "shared", "scripts"))
import vstate  # noqa: E402

EXAMPLES = [os.path.join(ROOT, "examples", d) for d in ("kai-paper", "mini", "lc787")]
EXAMPLES += [os.path.join(ROOT, "skills", "motion-video", "assets", "examples", d) for d in ("gallery", "question-short")]
ATLEAST = 20


def load(folder):
    with open(os.path.join(folder, "script.json"), encoding="utf-8-sig") as f:
        script = json.load(f)
    path = os.path.join(folder, "brief.md")
    brief = open(path, encoding="utf-8-sig").read() if os.path.isfile(path) else ""
    return script, brief


def blocked(script, brief, folder=None):
    """What the script gate refuses in a film started today: its FAIL messages."""
    tmp = tempfile.mkdtemp(prefix="golden-")
    try:
        with open(os.path.join(tmp, "script.json"), "w", encoding="utf-8") as f:
            json.dump(script, f)
        with open(os.path.join(tmp, "brief.md"), "w", encoding="utf-8") as f:
            f.write(brief)
        if folder and os.path.isfile(os.path.join(folder, "factsheet.json")):
            shutil.copy(os.path.join(folder, "factsheet.json"), tmp)
            if os.path.isdir(os.path.join(folder, "sources")):
                shutil.copytree(os.path.join(folder, "sources"), os.path.join(tmp, "sources"))
        pr, meta = vstate.Project(tmp), script.get("meta", {})
        pr.s = {"slug": "golden", "format": meta.get("format", "general"), "phase": "script", "contract": vstate.CONTRACT, "attest": [],
                "config": {k: meta.get(k, d) for k, d in (("width", 1920), ("height", 1080), ("fps", 30))}}
        return [m for st, m, _ in vstate.gate_script(pr).items if st == "FAIL"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def add(text, more):
    return f"{text} {more}"


# one mistake per class, planted in line i of a script: the function changes the script, or returns False when that line
# cannot carry the mistake. The text beside it is the gate's own message for it
def wrong_sum(s, i, ln):
    ln["cap"] = add(ln["cap"], f"So {i + 2} + {2 * i + 3} = {3 * i + 6}.")


def early_term(s, i, ln):
    if ln["chapter"] >= s["meta"].get("name_chapter", -1):
        return False
    ln["cap"] = add(ln["cap"], "That is Bellman-Ford at work.")


def uncited(s, i, ln):
    ln["cap"] = add(ln["cap"], [f"It began in {1900 + i}.", f"It holds {i + 11}% of them.", f"It is {i + 43} km away.", f"There are {i + 2},431 of them."][i % 4])


def short_sentence(s, i, ln):
    ln["say"] = add(ln["say"], ["Just one.", "Allowed.", "That is it.", "Read old, write new."][i % 4])


def long_sentence(s, i, ln):
    ln["say"] = add(ln["say"], "And then " + "we add the next price to it and " * (3 + i % 3) + "stop.")


def no_stop(s, i, ln):
    ln["cap"] = re.sub(r"[.?!…]+$", "", ln["cap"])


def spaced_mark(s, i, ln):
    ln["cap"] = re.sub(r"([.?!…])$", r" \1", ln["cap"])


def motion_again(s, i, ln):
    twin = next((x for x in s["lines"][:max(0, i - 1)] if x["chapter"] == ln["chapter"]), None)
    if not twin:
        return False
    ln["show"] = "the " + twin["show"]


def motion_twice(s, i, ln):
    if not i:
        return False
    ln["show"] = s["lines"][i - 1]["show"]


def other_number(s, i, ln):
    # ("one of them" is an idiom to the caption check, so another number in its place is not compared)
    if not re.search(r"(?<![\w.])\d+(?![\w.]*\w)", ln["cap"]) or " one of " in ln["say"]:
        return False
    ln["cap"] = re.sub(r"(?<![\w.])(\d+)(?![\w.]*\w)", lambda m: str(int(m.group(1)) + 5), ln["cap"], count=1)


def symbols_spoken(s, i, ln):
    ln["say"] = add(ln["say"], ["It takes 7 steps to get there.", "That is a + b in the end.", "So f(x) goes up from here.", "It is n-k of them in all."][i % 4])


def clicks(s, i, ln):
    ln["say"] = ln["cap"] = ["Click the button to see the next step.", "Now drag the slider to the right.", "Try it with the slider for a moment.", "Scroll down to see the rest of it."][i % 4]


def no_motion(s, i, ln):
    ln["show"] = ["", "  ", None, "..."][i % 4]


PLANTED = {
    wrong_sum: "the arithmetic on screen is right", early_term: "no term is used before", uncited: "every real-world number on screen",
    short_sentence: "every spoken sentence is", long_sentence: "every spoken sentence is", no_stop: "caption punctuation is clean",
    spaced_mark: "caption punctuation is clean", motion_again: "no motion comes back within a chapter", motion_twice: "no two lines in a row show the same motion",
    other_number: "every caption keeps the voice's numbers", symbols_spoken: "`say` is plain spoken words", clicks: "nothing asks the viewer to click",
    no_motion: "every line says what moves",
}


def approved(folder):
    return blocked(*load(folder), folder=folder)


def planted(name):
    """(tried, missed) for one class of mistake."""
    plant, message = next((f, m) for f, m in PLANTED.items() if f.__name__ == name)
    tried, missed = 0, []
    for script, brief in map(load, EXAMPLES):
        for i in range(len(script["lines"])):
            if tried >= ATLEAST:
                break
            s = copy.deepcopy(script)
            if plant(s, i, s["lines"][i]) is False:
                continue
            tried += 1
            if not any(m.startswith(message) for m in blocked(s, brief)):
                missed.append(f"{script['meta']['title'][:20]}, line {script['lines'][i]['id']}")
    return tried, missed


def main(argv=None):
    folders = sys.argv[1:] if argv is None else argv
    bad = 0
    with ProcessPoolExecutor() as pool:
        passes, results = pool.map(approved, EXAMPLES + folders), pool.map(planted, [f.__name__ for f in PLANTED])
        passes, results = list(passes), list(results)
    for d, why in zip(EXAMPLES + folders, passes):
        bad += bool(why)
        print(f"{'FAIL' if why else 'ok  '} approved script passes: {os.path.relpath(d, ROOT) if d in EXAMPLES else d}" + "".join(f"\n       {m[:300]}" for m in why))
    for plant, (tried, missed) in zip(PLANTED, results):
        fine = tried >= ATLEAST and not missed
        bad += not fine
        print(f"{'ok  ' if fine else 'FAIL'} {plant.__name__}: {tried - len(missed)} of {tried} planted mistakes caught" + (f" (missed: {'; '.join(missed[:5])})" if missed else ""))
    print("all passed" if not bad else f"{bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
