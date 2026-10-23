#!/usr/bin/env python3
"""test_research.py: tests for the pre-render research tools (numcheck, factsheet, intuition_lint, filmcost).

Offline, no render, no model. Run: python3 tools/test_research.py   (CI runs it next to selftest.py)
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "shared", "scripts"))
import factsheet  # noqa: E402
import filmcost  # noqa: E402
import intuition_lint  # noqa: E402
import numcheck  # noqa: E402

FAILED = []


def ok(cond, name):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILED.append(name)


def quiet(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fn(*a)
    return code, buf.getvalue()


def script(*caps, **extra):
    return {"meta": {"chapters": ["a", "b", "c"]},
            "lines": [dict({"id": f"l{i}", "chapter": 0, "cap": c, "say": "x"}, **extra) for i, c in enumerate(caps)]}


# ---- numcheck
def wrong(cap):
    return [b["left"] for b in numcheck.check_cap(cap)[0]]


ok(wrong("Sun: 2 x 1.5 = 3, wind: 1 x -1 = -1.") == [], "numcheck: right equations pass")
ok(wrong("2 × 1.5 = 4") == ["2 × 1.5"], "numcheck: a wrong product fails")
ok(wrong("3 - 1 - 0.5 = 1.5") == [] and wrong("3 - 1 - 0.5 = 2") != [], "numcheck: a chain of minus signs is read left to right")
ok(wrong("1 + 1 = 3 - 1 = 2") == [] and wrong("1 + 1 = 3 - 1 = 3") != [], "numcheck: chained equals checks every link")
ok(wrong("50% of 80 = 40") == [] and wrong("50% of 80 = 30") != [], "numcheck: percent of")
ok(wrong("2^3 = 8") == [] and wrong("2^3 = 9") != [], "numcheck: powers")
ok(wrong("1/3 = 0.33") == [] and wrong("1/3 = 0.3") == [] and wrong("1/3 = 0.4") != [],
   "numcheck: an endless decimal may be written rounded")
ok(wrong("7/2 = 3.5") == [] and wrong("7/2 = 3") != [] and wrong("7/2 = 4") != [],
   "numcheck: an exact answer must be written exactly")
ok(wrong("1/3 ≈ 0.34") == [] and wrong("1/3 ≈ 0.5") != [], "numcheck: ≈ allows 2% only")
ok(wrong("1,000 + 500 = 1,500") == [], "numcheck: thousands separators")
ok(wrong("x = 3 and f(x) = 2x and a-b = c") == [] and numcheck.check_cap("x = 3 and f(x) = 2x")[1] == 2,
   "numcheck: algebra is skipped, counted, never failed")
ok(wrong("1 / 0 = 5") == [], "numcheck: division by zero is skipped, not a crash")
ok(wrong("Stop 2 x 1.5 and say hello") == [], "numcheck: no = means nothing to check")
ok(wrong("the max = 3 x 4 = 12") == [], "numcheck: a word ending in x is not a times sign")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "s.json")
    json.dump(script("1 + 1 = 3"), open(p, "w"))
    ok(quiet(numcheck.main, [p])[0] == 1, "numcheck: exit 1 on a wrong equation")
    json.dump(script("1 + 1 = 3", math_ok="a riddle"), open(p, "w"))
    code, out = quiet(numcheck.main, [p])
    ok(code == 0 and "waived" in out, "numcheck: math_ok with a reason is listed, not failed")
    json.dump(script("1 + 1 = 3", math_ok=" "), open(p, "w"))
    ok(quiet(numcheck.main, [p])[0] == 1, "numcheck: a blank math_ok is no reason")
    json.dump(script("1 + 1 = 2"), open(p, "w"))
    ok(quiet(numcheck.main, [p])[0] == 0, "numcheck: exit 0 when all right")

# ---- factsheet
ok(factsheet.fact_numbers("In 1969 about 20% of 2,500 users saw 300 ms and 12 GB") == ["1969", "20", "2500", "300", "12"],
   "factsheet: years, percents, big numbers and unit numbers are facts")
ok(factsheet.fact_numbers("The sun scores 2 and the wind 1, 2 x 1.5 = 3, total 0.82, in 5 minutes") == [],
   "factsheet: the film's own small numbers and pacing words are not facts")

PAGE = "<html><script>var a=1969;</script><body><p>Apollo 11 landed on the Moon in  1969,\nwith 2 crew on the surface.</p></body></html>"
with tempfile.TemporaryDirectory() as d:
    page = os.path.join(d, "page.html")
    open(page, "w").write(PAGE)
    entry = factsheet.fetch("s1", page, "Apollo 11", d)
    snap = open(os.path.join(d, entry["snapshot"]), encoding="utf-8").read()
    ok("var a" not in snap and "landed on the Moon in 1969, with 2 crew" in snap, "factsheet: fetch saves page text without scripts or markup")
    ok(entry["sha256"] == hashlib.sha256(snap.encode()).hexdigest(), "factsheet: fetch records the snapshot hash")
    sc = script("Apollo 11 landed in 1969.")
    src = dict(entry, url="https://example.org/apollo")
    good = {"sources": [src], "claims": [{"line": "l0", "number": "1969", "source": "s1", "quote": "landed on the Moon in 1969"}]}
    ok(factsheet.check(sc, good, d) == [], "factsheet: a cited number with its quote in the snapshot passes")
    ok(any("no claim" in p for p in factsheet.check(sc, {"sources": [src], "claims": []}, d)), "factsheet: a fact with no claim fails")
    ok(factsheet.check(script("Apollo 11 landed in 1969.", ), {"sources": [src], "claims": []}, d) != []
       and factsheet.check(script("Apollo 11 landed in 1969.", fact_ok="our own story"), {"sources": [src], "claims": []}, d) == [],
       "factsheet: fact_ok with a reason excuses a line")
    bad_quote = json.loads(json.dumps(good))
    bad_quote["claims"][0]["quote"] = "landed on the Moon in 1970"
    ok(any("not in the saved page" in p for p in factsheet.check(sc, bad_quote, d)), "factsheet: a quote that is not on the page fails")
    wrong_num = json.loads(json.dumps(good))
    wrong_num["claims"][0]["number"] = "1970"
    ok(any("not in the line's caption" in p for p in factsheet.check(sc, wrong_num, d)), "factsheet: a claim number not on its caption line fails")
    quote_no_num = json.loads(json.dumps(good))
    quote_no_num["claims"][0]["quote"] = "with 2 crew on the surface"
    ok(any("does not contain" in p for p in factsheet.check(sc, quote_no_num, d)), "factsheet: a quote that lacks the number fails")
    open(os.path.join(d, entry["snapshot"]), "a").write(" edited")
    ok(any("changed since" in p for p in factsheet.check(sc, good, d)), "factsheet: an edited snapshot is caught by its hash")
    http = json.loads(json.dumps(good))
    http["sources"][0]["url"] = "http://example.org"
    ok(any("https" in p for p in factsheet.check(sc, http, d)), "factsheet: a non-https url fails")
    ok(any("https" in p for p in factsheet.check(sc, {"sources": [entry], "claims": good["claims"]}, d)),
       "factsheet: a local-file fetch cannot pass as a citation")
    esc = json.loads(json.dumps(good))
    esc["sources"][0]["snapshot"] = "../outside.txt"
    ok(any("outside" in p or "missing" in p for p in factsheet.check(sc, esc, d)), "factsheet: a snapshot path cannot leave the film folder")
    ok("| l0 | 1969 |" in factsheet.render(sc, good), "factsheet: render writes one row per claim")
    json.dump(sc, open(os.path.join(d, "script.json"), "w"))
    json.dump(good, open(os.path.join(d, "factsheet.json"), "w"))
    ok(quiet(factsheet.main, ["check", os.path.join(d, "script.json")])[0] == 1, "factsheet: CLI check exits 1 on the edited snapshot")

# ---- intuition_lint
BRIEF = "# T\n\n## Picture first\nA picnic. The words \"neuron\" and \"weight\" come only in the last chapter.\n\n## Format\nx\n"
ok(intuition_lint.terms_from_brief(BRIEF) == ["neuron", "weight"], "intuition: terms come from the quoted words in Picture first")
ok(intuition_lint.terms_from_brief("## Terms\n- bias\n- sigmoid, logit\n") == ["bias", "sigmoid", "logit"], "intuition: a Terms section wins")


def film(*rows):
    return {"meta": {"chapters": ["Clues", "Add", "The name"]},
            "lines": [{"id": f"l{i}", "chapter": c, "cap": t, "say": t, **kw} for i, (c, t, kw) in enumerate(rows)]}


good_film = film((0, "You are deciding on a picnic?", {"think": 2}), (1, "Each clue pulls on the bowl.", {}),
                 (2, "Each pull is called a weight.", {}))
r = intuition_lint.lint(good_film, ["weight"])
ok(r["fail"] == [] and r["name_chapter"] == 2, "intuition: a term named in the last chapter passes")
early = film((0, "You are deciding on a picnic?", {"think": 2}), (1, "Each clue has a weight on the bowl.", {}), (2, "That is a weight.", {}))
r = intuition_lint.lint(early, ["weight"])
ok([f["line"] for f in r["fail"]] == ["l1"], "intuition: a term before the naming chapter fails")
ok(intuition_lint.lint(film((1, "Weights pull.", {}), (2, "x", {})), ["weight"])["fail"] != [], "intuition: a plural counts")
ok(intuition_lint.lint(film((1, "A weightless clue.", {}), (2, "x", {})), ["weight"])["fail"] == [], "intuition: whole words only")
r = intuition_lint.lint(film((0, "Meet the neuron?", {"think": 1}), (2, "x", {})), ["neuron"], name_chapter=2)
ok(r["fail"] and "first line" in r["fail"][0]["why"] or r["fail"], "intuition: the opening line holding a term fails")
r = intuition_lint.lint(film((0, "Hello?", {"think": 1}), (1, "A weight, early.", {"term_ok": "the owner's own word"}), (2, "x", {})), ["weight"])
ok(r["fail"] == [] and len(r["waived"]) == 1, "intuition: term_ok with a reason is listed, not failed")
ok(any("never named" in w for w in intuition_lint.lint(good_film, ["sigmoid"])["warn"]), "intuition: a promised term never named warns")
ok(any("asks a question" in w for w in intuition_lint.lint(film((0, "Statement.", {}), (2, "A weight.", {})), ["weight"])["warn"]),
   "intuition: no question before the naming chapter warns")
ok(any("no terms" in w for w in intuition_lint.lint(good_film, [])["warn"]), "intuition: no terms warns, so a silent pass is visible")

# ---- filmcost
with tempfile.TemporaryDirectory() as d:
    def log(name, **kw):
        os.makedirs(os.path.join(d, name))
        json.dump(dict({"film": name, "film_length_s": 120, "full_renders": 1, "redos_after_prax": 0,
                        "redos_before_full_render": {"script": 1, "stills": 2}}, **kw), open(os.path.join(d, name, "cost-log.json"), "w"))
        return os.path.join(d, name, "cost-log.json")
    p1 = log("a", session_cost_usd=1.0)
    log("b", session_cost_usd=None, usage={"input": 1_000_000, "output": 100_000, "cache_read": 5_000_000, "cache_write": 0})
    log("c", session_cost_usd=None, full_renders=2)
    rows = [filmcost.film_row(p, filmcost.DEFAULT_PRICES) for p in filmcost.find_logs([d])]
    by = {r["film"]: r for r in rows}
    ok(by["a"]["per_min"] == 0.5 and by["a"]["cost_how"] == "billed", "filmcost: $1 for a 2-minute film is $0.50 per minute")
    ok(abs(by["b"]["cost_usd"] - 7.0) < 1e-9 and by["b"]["cost_how"] == "from tokens", "filmcost: cost from token counts at list price, labelled")
    ok(by["c"]["per_min"] is None and by["c"]["first_pass"] is False, "filmcost: no cost stays unknown and a second render is not first pass")
    ok(by["a"]["redos_before_render"] == 3, "filmcost: redos before the render are summed")
    s = filmcost.summarize(rows, 0.75, 0.8, 3)
    ok(s["priced"] == 2 and abs(s["per_min"] - 8.0 / 4) < 1e-9, "filmcost: batch $/min counts only films with a cost")
    ok(s["over_budget"] and s["verdict"] == "OVER BUDGET" and s["films_over_target"] == ["b"], "filmcost: an expensive film puts the batch over budget")
    s1 = filmcost.summarize(rows[:1], 0.75, 0.8, 10)
    ok(s1["verdict"] == "INCOMPLETE" and any("1 of 10" in n for n in s1["notes"]), "filmcost: fewer films than the batch is incomplete, not passed")
    s_unp = filmcost.summarize([by["c"]], 0.75, 0.8, 1)
    ok(s_unp["per_min"] is None and s_unp["verdict"] != "WITHIN BUDGET", "filmcost: nothing priced is never within budget")
    ok(filmcost.summarize([by["c"]], 0.75, 0.8, 10)["over_budget"] == [], "filmcost: first-pass yield of a small batch is a note, not a failure")
    ok(quiet(filmcost.main, [d, "--batch", "3"])[0] == 1, "filmcost: CLI exits 1 over budget")
    ok(quiet(filmcost.main, [p1, "--batch", "1"])[0] == 0, "filmcost: CLI exits 0 within budget")
    quiet(filmcost.main, ["--set-cost", p1, "2.5"])
    ok(json.load(open(p1))["session_cost_usd"] == 2.5, "filmcost: --set-cost records the bill")
    with contextlib.suppress(SystemExit):
        with contextlib.redirect_stderr(io.StringIO()):
            filmcost.set_cost(p1, "nan")
    ok(json.load(open(p1))["session_cost_usd"] == 2.5, "filmcost: --set-cost refuses nan")
    md = os.path.join(d, "r.md")
    quiet(filmcost.main, [d, "--md", md])
    ok(open(md).read().startswith("# Film cost report"), "filmcost: --md writes the report")

if FAILED:
    print(f"\n{len(FAILED)} FAILED")
    sys.exit(1)
print("\nall passed")
