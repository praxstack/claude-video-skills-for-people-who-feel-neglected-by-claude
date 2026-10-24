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


def exit_code(fn, *a):
    """The exit status a CLI call ends with, stderr kept quiet; SystemExit(2) is the 'cannot read or judge' code."""
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            return fn(*a)
        except SystemExit as e:
            return e.code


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
for alg in ("2x -3 = 7", "3x -1 = 2", "2x +1 = 5", "2x3 = 6", "2x + 2 = 8", "3x - 1 = 2", "y = 2x + 1 = 7", "x^2 + 1 = 5", "a + 2 x 3 = 7"):
    ok(wrong(alg) == [], f"numcheck: algebra is skipped, not failed: {alg}")
ok(wrong("2 x -1 = -2") == [] and wrong("2 x -1 = 2") != [], "numcheck: 2 x -1 is a product")
ok(wrong("2 + 2 == 5") != [] and wrong("3 \u22c5 4 = 13") != [] and wrong("3 \u2014 1 = 3") != [], "numcheck: == and the other times/minus signs are read")
ok(wrong("1920 x 1080 = 2.07 million") == [], "numcheck: a scale word after the answer is skipped")
ok(wrong("\uff13 + \uff13 = \uff17") == [], "numcheck: full-width digits are skipped, not misread")
ok(wrong("1/128 = 0.01") != [] and wrong("1/128 = 0.0078125") == [], "numcheck: an exact decimal is exact however long")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "s.json")
    open(p, "w", encoding="utf-8-sig").write(json.dumps(script("1 + 1 = 2")))
    ok(quiet(numcheck.main, [p])[0] == 0, "numcheck: a UTF-8 BOM file reads")
    for bad in ('{"lines": null}', "[]", '{"lines": 5}', "not json"):
        open(p, "w").write(bad)
        ok(exit_code(numcheck.main, [p]) == 2, f"numcheck: unreadable input exits 2: {bad}")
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
    nosha = json.loads(json.dumps(good))
    del nosha["sources"][0]["sha256"]
    ok(any("sha256 is missing" in p for p in factsheet.check(sc, nosha, d)), "factsheet: a missing sha256 fails, so an edit cannot slip through")
    glue = json.loads(json.dumps(good))
    glue["claims"][0]["quote"] = "in 2019, 69% agreed"
    ok(factsheet.check(sc, glue, d) != [], "factsheet: digits glued across a comma do not make 1969")
    for sn in ("sources/../script.json", "sources/../other.txt", "../outside.txt"):
        trav = json.loads(json.dumps(good))
        trav["sources"][0]["snapshot"] = sn
        ok(any("under sources/" in p or "missing" in p or "outside" in p for p in factsheet.check(sc, trav, d)), f"factsheet: snapshot {sn} is refused")
    ok(factsheet.fact_numbers("It is 100 meters tall, 5 kilometers away, 40 feet deep, 3 tons, 12 inches, 7 people") == ["100", "5", "40", "3", "12", "7"],
       "factsheet: spelled-out units are facts")
    ok(factsheet.check(sc, {"sources": [src], "claims": [{"line": [], "source": {}}]}, d) != [], "factsheet: claim fields of the wrong type are a problem, not a crash")
    os.symlink(os.path.join(d, "script.json"), os.path.join(d, "sources", "self.txt")) if os.path.exists(os.path.join(d, "script.json")) else None
    json.dump(sc, open(os.path.join(d, "script.json"), "w"))
    if not os.path.islink(os.path.join(d, "sources", "self.txt")):
        os.symlink(os.path.join("..", "script.json"), os.path.join(d, "sources", "self.txt"))
    selfsrc = json.loads(json.dumps(good))
    selfsrc["sources"][0].update(snapshot="sources/self.txt", sha256=hashlib.sha256(open(os.path.join(d, "script.json"), "rb").read()).hexdigest())
    ok(any("under sources/" in p for p in factsheet.check(sc, selfsrc, d)), "factsheet: a symlink in sources/ cannot point a source at the film's own script")
    odd_id = {"lines": [{"id": ["x"], "cap": "in 1969"}]}
    ok(isinstance(factsheet.check(odd_id, good, d), list), "factsheet: a list as a line id is not a crash")
    nul = json.loads(json.dumps(good))
    nul["sources"][0]["snapshot"] = "sources/a\x00b"
    ok(any("valid path" in p for p in factsheet.check(sc, nul, d)), "factsheet: a NUL in a snapshot path is a problem, not a crash")
    nt = json.loads(json.dumps(good))
    nt["sources"][0]["title"] = None
    ok(any("title is missing" in p for p in factsheet.check(sc, nt, d)), "factsheet: a null title is missing")
    ok(isinstance(factsheet.render({"meta": "x", "lines": []}, {"claims": []}), str), "factsheet: a script whose meta is a string still renders")
    self_cite = json.loads(json.dumps(good))
    self_cite["sources"][0]["snapshot"] = "script.json"
    ok(any("under sources/" in p for p in factsheet.check(sc, self_cite, d)), "factsheet: a snapshot must live under sources/")
    ok(factsheet.check(sc, {"sources": None, "claims": ["x"]}, d) != [], "factsheet: odd JSON shapes are a problem, not a traceback")
    for u in ("https://", "https://localhost/x", "https://127.0.0.1/x", "https://10.0.0.5/", "https://169.254.169.254/",
              "https://foo.internal/", "https://127.1/", "https://0x7f.1/", "https://10.1/", "https://1.2.3/", "https://\uff11\uff12\uff17.0.0.1/", "https://x.localhost/", "https://localhost./", "https://[::1]/", "https://[bad/"):
        bad_url = json.loads(json.dumps(good))
        bad_url["sources"][0]["url"] = u
        ok(any("public https" in p for p in factsheet.check(sc, bad_url, d)), f"factsheet: url {u!r} is refused")
    ok(factsheet.fact_numbers("The car reached 60 mph") == ["60"], "factsheet: mph is a unit")
    _w = []
    ok(factsheet.needs(script("Apollo landed in 1969.", fact_ok="our own story"), _w) == [] and _w and _w[0][2] == "our own story",
       "factsheet: a waived line is reported with its reason")
    ok(factsheet.fact_numbers("It cost $5 and ran at 37 \u00b0C on 2 TiB") == ["5", "37", "2"], "factsheet: money, degrees and TiB are facts")
    link_dir = os.path.join(d, "linkdir")
    os.makedirs(os.path.join(link_dir, "sources"))
    victim = os.path.join(d, "victim.txt")
    open(victim, "w").write("keep")
    os.symlink(victim, os.path.join(link_dir, "sources", "a.txt"))
    try:
        factsheet.fetch("a", page, "t", link_dir)
        refused = False
    except SystemExit:
        refused = True
    ok(refused and open(victim).read() == "keep", "factsheet: fetch does not write through a symlink")
    open(os.path.join(d, "bad.json"), "w").write("[1]")
    ok(exit_code(factsheet.main, ["check", os.path.join(d, "bad.json")]) == 2, "factsheet: a script that is not an object exits 2")
    ok(exit_code(factsheet.main, ["check", os.path.join(d, "missing.json")]) == 2, "factsheet: a missing script exits 2")
    ok("| l0 | 1969 |" in factsheet.render(sc, good), "factsheet: render writes one row per claim")
    json.dump(sc, open(os.path.join(d, "script.json"), "w"))
    json.dump(good, open(os.path.join(d, "factsheet.json"), "w"))
    ok(quiet(factsheet.main, ["check", os.path.join(d, "script.json")])[0] == 1, "factsheet: CLI check exits 1 on the edited snapshot")

ok(wrong("10 + 5 = 15%") == [] and wrong("10% = 10 out of 100") == [], "numcheck: a % or 'out of' after the answer is not arithmetic")
ok(not numcheck.excused({"math_ok": "\u200b"}) and numcheck.excused({"math_ok": "riddle"}), "numcheck: a zero-width space is no reason")
ok(wrong("1 + 1 = 2 = 999") != [] and wrong("1 + 1 = 2 = 2") == [], "numcheck: a plain number between two equals signs is a link too")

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
ok(len(r["fail"]) == 1 and r["fail"][0]["line"] == "l0", "intuition: the opening line holding a term fails")
r = intuition_lint.lint(film((0, "Hello?", {"think": 1}), (1, "A weight, early.", {"term_ok": "the owner's own word"}), (2, "x", {})), ["weight"])
ok(r["fail"] == [] and len(r["waived"]) == 1, "intuition: term_ok with a reason is listed, not failed")
ok(any("never named" in w for w in intuition_lint.lint(good_film, ["sigmoid"])["warn"]), "intuition: a promised term never named warns")
ok(any("asks a question" in w for w in intuition_lint.lint(film((0, "Watch this.", {"think": 2}), (2, "A weight.", {})), ["weight"])["warn"]),
   "intuition: a pause on a statement is not a question")
ok(any("asks a question" in w for w in intuition_lint.lint(film((0, "Statement.", {}), (2, "A weight.", {})), ["weight"])["warn"]),
   "intuition: no question before the naming chapter warns")
ok(any("no terms" in w for w in intuition_lint.lint(good_film, [])["warn"]), "intuition: no terms warns, so a silent pass is visible")

ok(intuition_lint.lint(film((0, "Hi?", {"think": 1}), (1, "A weighted sum, a biased coin.", {}), (2, "x", {})), ["weight", "bias"])["fail"][0]["term"] == "weight"
   and len(intuition_lint.lint(film((0, "Hi?", {"think": 1}), (1, "A weighted sum, a biased coin.", {}), (2, "x", {})), ["weight", "bias"])["fail"]) == 2,
   "intuition: verb and adjective forms count (weighted, biased)")
ok(intuition_lint.lint(film((0, "Hi?", {"think": 1}), (1, "Activating it.", {}), (2, "x", {})), ["activate"])["fail"] != [], "intuition: activate -> activating")
ok(intuition_lint.terms_from_brief("\ufeff## Terms\n- bias\n") == ["bias"], "intuition: a BOM before ## Terms does not hide it")
ok(intuition_lint.terms_from_brief("## Terms\n\n## Picture first\nThe word \"neuron\" comes late.\n") == ["neuron"], "intuition: an empty Terms section falls back to Picture first")
for odd in ({"lines": [{"id": "a", "chapter": 0, "cap": "x"}]}, {"meta": {"chapters": ["a", "b"]}, "lines": [{"id": "a", "chapter": None, "cap": "x"}]},
            {"meta": {"chapters": ["a", "b"]}, "lines": [{"id": "a", "chapter": "0", "cap": "x"}]}):
    try:
        intuition_lint.lint(odd, ["x"])
        raised = False
    except ValueError:
        raised = True
    ok(raised, "intuition: a script that cannot be judged raises, so the CLI exits 2")
ok(intuition_lint.lint({"meta": None, "lines": [{"id": "a", "chapter": 0, "cap": "x"}]}, ["x"], name_chapter=1)["fail"] != [], "intuition: meta null does not crash")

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
    for bad_args in (["--batch", "0"], ["--target-per-min", "nan"], ["--min-fpy", "-1"]):
        ok(exit_code(filmcost.main, [p1] + bad_args) == 2, f"filmcost: {' '.join(bad_args)} is refused")
    ok(exit_code(filmcost.main, ["--set-cost", os.path.join(d, "nope.json"), "1"]) == 2, "filmcost: --set-cost on a missing file exits 2")
    big = os.path.join(d, "big")
    os.makedirs(big)
    open(os.path.join(big, "cost-log.json"), "w").write('{"film_length_s": 600, "usage": {"input": 1' + "0" * 400 + '}}')
    code, out = quiet(filmcost.main, [big, p1, "--target-per-min", "5", "--batch", "2"])
    ok(code == 2 and "unreadable" in out, "filmcost: an overflowing number is one unreadable log, not a crash")
    ok(quiet(filmcost.main, [d, "--batch", "3"])[0] == 1, "filmcost: CLI exits 1 over budget")
    ok(quiet(filmcost.main, [p1, "--batch", "1"])[0] == 0, "filmcost: CLI exits 0 within budget")
    quiet(filmcost.main, ["--set-cost", p1, "2.5"])
    ok(json.load(open(p1))["session_cost_usd"] == 2.5, "filmcost: --set-cost records the bill")
    with contextlib.suppress(SystemExit):
        with contextlib.redirect_stderr(io.StringIO()):
            filmcost.set_cost(p1, "nan")
    ok(json.load(open(p1))["session_cost_usd"] == 2.5, "filmcost: --set-cost refuses nan")
    ok(quiet(filmcost.main, [p1, p1, p1, "--batch", "3", "--target-per-min", "5"])[0] == 2 and len(filmcost.find_logs([p1, os.path.dirname(p1)])) == 1,
       "filmcost: the same log named twice is one film, so a trial of 1 is INCOMPLETE (exit 2)")
    for bad in ("NaN", "-100", "Infinity", '"12.3"'):
        bd = os.path.join(d, "bad" + str(abs(hash(bad))))
        os.makedirs(bd)
        open(os.path.join(bd, "cost-log.json"), "w").write('{"film_length_s": 120, "session_cost_usd": %s, "full_renders": 1, "redos_after_prax": 0}' % bad)
        row = filmcost.film_row(os.path.join(bd, "cost-log.json"), filmcost.DEFAULT_PRICES)
        ok(row["per_min"] is None, f"filmcost: session_cost_usd {bad} is not a reading")
    zl = os.path.join(d, "zl")
    os.makedirs(zl)
    open(os.path.join(zl, "cost-log.json"), "w").write('{"film_length_s": -60, "session_cost_usd": 99, "full_renders": 1, "redos_after_prax": 0}')
    ok(filmcost.film_row(os.path.join(zl, "cost-log.json"), filmcost.DEFAULT_PRICES)["per_min"] is None, "filmcost: a negative film length is not a reading")
    nf = os.path.join(d, "nf")
    os.makedirs(nf)
    open(os.path.join(nf, "cost-log.json"), "w").write('{"film_length_s": 120, "session_cost_usd": 1}')
    ro = filmcost.film_row(os.path.join(nf, "cost-log.json"), filmcost.DEFAULT_PRICES)
    ok(filmcost.summarize([ro], 0.75, 0.8, 1)["verdict"] == "INCOMPLETE", "filmcost: no first-pass reading is INCOMPLETE, not within budget")
    junk = os.path.join(d, "junk")
    os.makedirs(junk)
    open(os.path.join(junk, "cost-log.json"), "w").write("[1]")
    code, out = quiet(filmcost.main, [junk, p1, "--batch", "2", "--target-per-min", "5"])
    ok(code == 2 and "unreadable" in out, "filmcost: one unreadable log is listed and the rest still report")
    md = os.path.join(d, "r.md")
    quiet(filmcost.main, [d, "--md", md])
    ok(open(md).read().startswith("# Film cost report"), "filmcost: --md writes the report")

if FAILED:
    print(f"\n{len(FAILED)} FAILED")
    sys.exit(1)
print("\nall passed")
