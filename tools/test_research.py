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

# ---- the backlog of issue #23
for cap in ("2 km + 3 km = 6 km", "$2 x 3 = $7", "2 million + 3 million = 6 million", "50% of 80 km = 30 km", "1 000 + 500 = 1 600",
            "So 2 + 2 = 5", "2/3 = 1", "1/3 = 0", "3 - 5 = 2", "3 + 4 = 7 x 2 = 14", "9^64 = 5"):
    ok(len(wrong(cap)) == 1, f"numcheck: wrong and caught: {cap}")
for cap in ("2 km + 3 km = 5 km", "$2 x 3 = $6", "\u20b91,00,000 + \u20b950,000 = \u20b91,50,000", "1 000 + 500 = 1 500", "10 km / 2 km = 5",
            "2/3 \u2248 1", "Day 1: 2 + 2 = 4", "90% = 9 of 10"):
    ok(wrong(cap) == [], f"numcheck: right and passed: {cap}")
for cap in ("2020-2025 = 5 years", "2020\u20132025 = 5 years", "1,5 + 1,5 = 4", "1,5 + 2 = 9,5", "1,2 + 1 = 13", "60 minutes + 60 minutes = 2 hours",
            "10 km / 2 hours = 7", "3m x 2 = 12", "log 8 + 1 = 4", "half of 8 + 2 = 6", "(" * 900 + "1" + ")" * 900 + " + 1 = 3", "((9^64)^64)^64 = 5"):
    ok(numcheck.check_cap(cap) == ([], 1), f"numcheck: skipped and counted: {cap[:40]}")
ok(wrong("100 / 3 \u2248 34") == [] and wrong("100 / 3 \u2248 34.1") != [], "numcheck: \u2248 measures 2% from the computed value")
ok(len(numcheck.check_cap("9^64 = 5")[0][0]["computes"]) < 40, "numcheck: a huge value is described, not printed")

ok(intuition_lint.terms_from_brief("## Terms\n1. weight\n- **bias**\n- sigmoid: the squash\n- node (one box)\n- logit - before the squash\n")
   == ["weight", "bias", "sigmoid", "node", "logit"], "intuition: list marks, bold and explanations are not part of a term")
for term, form in (("multiply", "multiplied"), ("stop", "stopped"), ("probability", "probabilities"), ("Bellman-Ford", "Bellman Ford")):
    ok(intuition_lint.term_regex(term).search(f"it {form} here") is not None, f"intuition: {form} is {term}")
ok(not intuition_lint.term_regex("stop").search("a stopgap") and not intuition_lint.term_regex("play").search("plaied"), "intuition: other words are not")
for nc in (-1, 3):
    try:
        intuition_lint.lint(good_film, ["weight"], name_chapter=nc)
        raised = False
    except ValueError:
        raised = True
    ok(raised, f"intuition: naming chapter {nc} of 3 is refused")

ok(factsheet.fact_numbers("Half a million fans, 476 AD, 20 per cent, 5bn, 2,500.5 and three billion") ==
   ["half a million", "476", "20", "5", "2500.5", "three billion"], "factsheet: worded scales, AD, per cent, bn and decimals of large numbers are read")
ok(factsheet.fact_numbers("A thousand items in 3 ad breaks") == [], "factsheet: a round example number and an ad break are not facts")
with tempfile.TemporaryDirectory() as d:
    page = os.path.join(d, "p.html")
    open(page, "w").write("<p>In 1969 half a million people came, and in 1969 it rained</p>")
    src = dict(factsheet.fetch("s1", page, "t", d), url="https://example.org/a")
    claim = lambda n, q: {"line": "l0", "number": n, "source": "s1", "quote": q}  # noqa: E731
    probs = lambda cap, *cl: factsheet.check(script(cap), {"sources": [src], "claims": list(cl)}, d)  # noqa: E731
    ok(probs("Half a million came.", claim("half a million", "half a million people came")) == [], "factsheet: a worded number is cited like any other")
    ok(any("only the number" in p for p in probs("In 1969.", claim("1969", "1969"))), "factsheet: a quote that is only the number fails")
    two = "In 1969 it opened; in 1969 it closed."
    one = claim("1969", "in 1969 it rained")
    ok(any("no claim" in p for p in probs(two, one)) and probs(two, one, one) == [], "factsheet: a number stated twice needs two claims")
    for odd in ({"claims": [5, {"source": [], "line": {}}]}, {"claims": None, "sources": [{"id": []}]}, {"sources": [{"id": "s1"}], "claims": [{"line": "l0", "source": "s1"}]}):
        ok(isinstance(factsheet.render(script("x"), odd), str), "factsheet: render does not crash on odd shapes")
    keep = os.path.join(d, "keep.txt")
    open(keep, "w").write("keep")
    os.remove(os.path.join(d, "sources", "s1.txt"))
    os.link(keep, os.path.join(d, "sources", "s1.txt"))
    factsheet.fetch("s1", page, "t", d)
    ok(open(keep).read() == "keep", "factsheet: fetch replaces a hard link, it does not empty the file behind it")
    dang = os.path.join(d, "dangling")
    os.makedirs(dang)
    os.symlink(os.path.join(d, "nowhere"), os.path.join(dang, "sources"))
    ok(exit_code(factsheet.main, ["fetch", "--id", "a", "--url", page, "--out", dang]) == 2, "factsheet: a dangling sources link exits 2")
    deep = os.path.join(d, "deep.json")
    open(deep, "w").write("[" * 100000)
    ok(exit_code(factsheet.main, ["check", deep]) == 2 and exit_code(numcheck.main, [deep]) == 2 and exit_code(intuition_lint.main, [deep]) == 2
       and exit_code(filmcost.main, ["--set-cost", deep, "1"]) == 2, "all four: a deeply nested file exits 2")
    for enc in ("utf-16", "latin-1"):
        open(deep, "w", encoding=enc).write('{"lines": [], "x": "\u00e9"}')
        ok(exit_code(intuition_lint.main, [deep]) == 2, f"intuition: a {enc} script exits 2")
for why in ("\u2063", "\u00ad\u00ad", ".", "x", " ", None, True, 1):
    ok(not numcheck.excused({"math_ok": why}) and not intuition_lint.excused({"term_ok": why}) and not factsheet.excused({"fact_ok": why}, "fact_ok"),
       f"all: {why!r} is no reason")

with tempfile.TemporaryDirectory() as d:
    def one_log(name, body):
        os.makedirs(os.path.join(d, name))
        json.dump(body, open(os.path.join(d, name, "cost-log.json"), "w"))
        return os.path.join(d, name, "cost-log.json")
    base = {"film_length_s": 60, "full_renders": 1, "redos_after_owner": 0, "session_cost_usd": 0.5}
    row = lambda name, **kw: filmcost.film_row(one_log(name, {**base, **kw}), filmcost.DEFAULT_PRICES)  # noqa: E731
    ok(row("ok")["first_pass"] is True, "filmcost: redos_after_owner is read")
    ok(row("half", full_renders=1.5)["first_pass"] is None, "filmcost: half a render is not a reading")
    full = {"input": 1, "output": 1, "cache_read": 1, "cache_write": 1}
    ok(row("mal", session_cost_usd="12", usage=full)["cost_usd"] is None, "filmcost: a malformed bill does not fall back to tokens")
    ok(row("miss", session_cost_usd=None, usage={"input": 5, "output": 5})["cost_usd"] is None
       and row("neg", session_cost_usd=None, usage={**full, "input": -5})["cost_usd"] is None, "filmcost: a missing or negative counter leaves the film unpriced")
    copies = os.path.join(d, "copies")
    os.makedirs(copies)
    for i in range(10):
        os.makedirs(os.path.join(copies, str(i)))
        json.dump(base, open(os.path.join(copies, str(i), "cost-log.json"), "w"))
    ok(len(filmcost.find_logs([copies])) == 1, "filmcost: ten copies of one log are one film")
    empty = os.path.join(d, "empty")
    os.makedirs(empty)
    ok(quiet(filmcost.main, [empty])[0] == 2, "filmcost: no log at all exits 2")
    target = os.path.join(d, "t.md")
    open(target, "w").write("keep")
    os.symlink(target, os.path.join(d, "l.md"))
    ok(exit_code(lambda a: quiet(filmcost.main, a)[0], [copies, "--md", os.path.join(d, "l.md")]) == 2 and open(target).read() == "keep", "filmcost: --md does not write through a link")

# ---- the first review of PR #25
for cap in ("5 000 + 5 000 = 11 000", "20\u00a0000 + 5\u202f000 = 26 000", "500 - 2 000 = -1 600", "2 km x 3 = 7 km", "2 million x 3 = 7 million"):
    ok(len(wrong(cap)) == 1, f"numcheck: wrong and caught: {cap}")
for cap in ("5 000 + 5 000 = 10 000", "20 000 + 5 000 = 25 000", "20\u00a0000 + 5\u202f000 = 25 000", "500 - 2 000 = -1 500", "500 - 2 000 = \u22121 500",
            "2 + 8 = +10", "2 km x 3 = 6 km", "2 million x 3 = 6 million", "So 2 + 2 = 4"):
    ok(numcheck.check_cap(cap) == ([], 0), f"numcheck: right and passed: {cap}")
for cap in ("Two clues \u2014 3 + 2 = 5", "Step 2 \u2013 3 + 4 = 7", "So \u2014 3 + 2 = 5", "1939 \u2013 1945 = 6 years", "WWII 1939 \u2013 1945 = 6 years", "Row 3 100 + 200 = 300",
            "XOR 1 + 1 = 0", "binary 1 + 1 = 10", "ReLU 3 - 5 = 0", "vector 3 + 4 = 5", "Seven less 2 + 1 = 4", "10 / 3 = 3 remainder 1", "10 / 3 = 3 r 1",
            "7 / 3 = 2 with 1 left over", "7 / 3 = 2 and 1 left over", "1" * 5000 + " + 1 = 3", "(9^64)^20 x (9^64)^20 x (9^64)^20 x (9^64)^20 = 5"):
    ok(numcheck.check_cap(cap)[0] == [], f"numcheck: never failed: {cap[:40]}")
for cap, facts in (("\u20b91,00,000 a year.", "The fee is \u20b91,00,000 a year."), ("10 000 km away.", "Distance 10,000 km."), ("10\u202f000 away.", "10,000"),
                   ("Three billion people.", "3 billion people"), ("Half a million came.", "0.5 million"), ("It is 4%.", "4.0% rate"), ("It is 4.0%.", "4% rate")):
    nums = factsheet.fact_numbers(cap)
    ok(len(nums) == 1 and factsheet.states(facts, nums[0]), f"factsheet: '{cap}' is stated by '{facts}'")
for cap, facts in (("10 000 km away.", "Distance 100,000 km."), ("Three billion people.", "13 billion people"), ("It is 4%.", "4.5% rate")):
    ok(not factsheet.states(facts, factsheet.fact_numbers(cap)[0]), f"factsheet: '{cap}' is not stated by '{facts}'")
ok(factsheet.fact_numbers("The row is 100 200 700.") == [], "factsheet: small numbers in a row are not one big one")
for q in ("1969\u5e74\u4eba\u985e\u304c\u6708\u306b\u7acb\u3063\u305f", "1969\u5e74\u4eba\u7c7b\u9996\u6b21\u767b\u4e0a\u6708\u7403\u3002", "Population: 8,804,190", "in July 1969"):
    ok(not factsheet.bare_quote(q), f"factsheet: a quote that says what the number is: {q}")
for q in ("1969", "1969\u5e74", "in 1969", "8,804,190 km"):
    ok(factsheet.bare_quote(q), f"factsheet: a quote that is only its number: {q}")
for term, text in (("sum", "One summer day."), ("set", "The setting sun."), ("bit", "A bitter cup."), ("mat", "It does not matter.")):
    ok(not intuition_lint.term_regex(term).search(text), f"intuition: '{term}' is not in '{text}'")
ok(intuition_lint.terms_from_brief("## Terms\nNone\n") == [], "intuition: '## Terms: None' names no term")
ok(intuition_lint.terms_of("- O(n)") == ["O(n)"], "intuition: O(n) is a term, not O")
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "cost-log.json")
    json.dump({"full_renders": 1, "redos_after_prax": 0, "redos_after_owner": None}, open(f, "w"))
    ok(filmcost.film_row(f, filmcost.DEFAULT_PRICES)["first_pass"] is True, "filmcost: the older redos_after_prax is read beside a null redos_after_owner")

# ---- its second review
for cap in ("10 / 3 = 3, remainder 1", "10 / 3 = 3 (remainder 1)", "7 / 2 = 3 (rounded down)",
            "the sum of 3 and 4 + 5 = 12", "half of 10 and 2 + 3 = 10", "9" * 5000 + "-" + "9" * 5000 + " = 1"):
    ok(numcheck.check_cap(cap)[0] == [], f"numcheck: never failed: {cap[:40]}")
for cap in ("10 / 5 = 3, remainder 1", "So 2 + 2 = 5, leaving none", "4 + 4 = 9 left", "10 / 3 = 4. The rest is left out here"):
    ok(len(wrong(cap)) == 1, f"numcheck: wrong and caught: {cap}")
for cap, facts, want in (
        ("3 billion people", "three billion people live there", True), ("2.5 million people", "It has 2,500,000 people", True),
        ("two million people", "2.0 million", True), ("a hundred million", "one hundred million", True), ("half a million", "500,000 people", True),
        ("three billion", "a 3-billion city", True), ("three billion", "3bn", True), ("1 billion people", "a billion people", True),
        ("Step 2 100 ms", "It takes 100 ms", True), ("Top 10 100 m runners", "100 m", True), ("0 50 100%", "100%", True), ("10 000 km", "10,000 km", True),
        ("3 billion people", "4 billion", False), ("3 billion people", "30 billion", False), ("2.5 million", "25 million", False),
        ("10 000 km", "the 000 of it", False), ("5 km", "50 km", False)):
    nums = factsheet.fact_numbers(cap)
    ok(bool(nums) and all(factsheet.states(facts, n, cap) for n in nums) == want, f"factsheet: '{cap}' is {'' if want else 'not '}stated by '{facts}'")
for cap, num, want in (("Step 2 100 ms", "100", []), ("3 billion people", "3", []), ("3 billion people", "three billion", []), ("2.5 million people", "2,500,000", []),
                       ("3 billion people", "4 billion", [("a", ["3"])])):
    ok(factsheet.uncited({"lines": [{"id": "a", "cap": cap}]}, {"claims": [{"line": "a", "number": num}]}) == want, f"factsheet: a claim for {num} on '{cap}'")
for none in ("None", "(none)", "No terms.", "n/a"):
    ok(intuition_lint.terms_from_brief(f'## Picture first\nThe "stop" is a city.\n## Terms\n{none}\n') == [], f"intuition: '## Terms: {none}' does not fall back on quoted words")
ok(intuition_lint.terms_from_brief('## Picture first\nThe "stop" is a city.\n## Terms\n\n') == ["stop"], "intuition: an empty Terms section does")

# ---- its third review
for cap in (
        "Binary search halves it: 16 / 2 = 9", "Binary cross-entropy: 0.5 + 0.3 = 0.9", "Hex grid: 6 x 2 = 13 sides",
        "Base 6, height 4: 6 x 4 = 25", "0.9 - 0.5 = 0.3 left", "2.5 - 1 = 2 left", "1 - 0.3 = 0.6 left over",
        "Loss: 0.5 x 3 = 2, over the limit", "7 / 2 = 4 left", "10 / 3 = 4 remainder 1", "10 / 3 = 3", "10 / 5 = 3, remainder 1",
        "$10.50 - $3 = $8 left"):
    ok(len(wrong(cap)) == 1, f"numcheck: wrong and caught: {cap}")
for cap in (
        "10 / 3 = 3. Remainder 1.", "10 / 3 = 3 apples each and 1 apple left over", "10 / 3 = 3. One left over.",
        "binary 1 + 1 = 10",
        "7 / 2 = 3 (rounded down)", "10 apples / 3 = 3 apples, 1 left"):
    ok(numcheck.check_cap(cap)[0] == [], f"numcheck: never failed: {cap}")
for cap, facts, want in (
        ("Twenty-five million people", "25 million", True), ("Twenty-five million people", "25,000,000", True),
        ("One hundred and fifty million km", "150 million km", True), ("Twenty-five million people", "5 million", False),
        ("a hundred million users", "two hundred million users", False), ("$50k a year", "$50,000", True),
        ("5 years later", "It took five years", True), ("$5M", "$5,000,000", True), ("20 percent", "twenty percent", True),
        ("1.5 million", "one and a half million", True), ("5 years", "fifty-five years", False), ("1 km", "a km", False),
        ("5 m", "5M", True), ("three hundred million", "300 million", True), ("Half a million", "500,000", True)):
    nums = factsheet.fact_numbers(cap)
    ok(bool(nums) and all(factsheet.states(facts, n, cap) for n in nums) == want, f"factsheet: '{cap}' is {'' if want else 'not '}stated by '{facts}'")
for num, want in (("3 billion", []), ("three billion", []), ("5 billion", [("a", ["3"])])):
    ok(factsheet.uncited({"lines": [{"id": "a", "cap": "3 billion people"}]}, {"claims": [{"line": "a", "number": num}]}) == want
       and factsheet.states("3 billion people", factsheet.number(num)) == (not want), f"factsheet: a claim for {num} on '3 billion people'")
for none in ("None (the film names nothing)", "None: the film names nothing", "_None_", "none, n/a"):
    ok(intuition_lint.terms_from_brief(f'## Picture first\nThe "stop" is a city.\n## Terms\n{none}\n') == [], f"intuition: '## Terms: {none}' names nothing")

# ---- its fourth review: no guessing at the words round a sum. Four written forms excuse a division's true whole part; any other
# wording, and a sum in another base, is compared as it stands and takes math_ok
for cap in ("In binary search, 16 / 2 = 9", "In binary trees, 8 x 2 = 15 leaves", "8 x 2 = 17 binary digits", "In binary: 1 + 1 = 10", "9 + 5 = 2 (mod 12)",
            "7 / 2 = 3. Full marks!", "10 / 3 = 3 leaving 1", "(5 + 9) / 10 = 2 remainder 4", "7.5 / 2 = 3 remainder 1"):
    ok(len(wrong(cap)) == 1, f"numcheck: compared as it stands: {cap}")
for cap in ("(5 + 9) / 10 = 1 remainder 4", "(3 + 20) / 10 = 2, remainder 3", "3 x 5 / 2 = 7 remainder 1", "1 000 / 3 = 333 remainder 1", "10 / 3 = 3 r1",
            "10 / 3 = 3 (rounded down)", "10 / 3 = 3 apples each, one left over", "10 / 3 = 3. Remainder 1."):
    ok(numcheck.check_cap(cap)[0] == [], f"numcheck: a division's whole part: {cap}")
for cap, facts, want in (
        ("20 years", "twenty-five million people", False), ("100 km", "one hundred and fifty million km", False), ("500 km", "one thousand five hundred km", False),
        ("1500 km", "one thousand five hundred km", True), ("2 years", "one and a half years", False), ("1.5 years", "one and a half years", True),
        ("500,000 users", "half million users", True), ("500,000 users", "a half-million users", True), ("250,000 users", "a quarter million users", True),
        ("250,000 users", "a quarter of a million", True), ("Twenty\u2011five million people", "25 million", True), ("Three hundred and twenty million", "320 million", True)):
    nums = factsheet.fact_numbers(cap)
    ok(bool(nums) and all(factsheet.states(facts, n, cap) for n in nums) == want, f"factsheet: '{cap}' is {'' if want else 'not '}stated by '{facts}'")
# its fifth: words after an answer excuse nothing but "of"; a worded scale is reported whatever number word follows
for cap in ("1 + 1 = 10 in binary", "10 / 3 = 4 with 1 left over", "2 + 2 = 5 with no carry", "9 + 5 = 2 with a mod 12 clock", "2 + 2 = 5 in total",
            "2 x 1.5 = 4 in all", "7/2 = 4 rounded"):
    ok(len(wrong(cap)) == 1, f"numcheck: a word after the answer excuses nothing: {cap}")
for cap in ("2 + 2 = 4 in total", "10 / 3 = 3 with 1 left over", "7/2 = 3 rounded down", "3 x 3 = 9 of 10"):
    ok(numcheck.check_cap(cap)[0] == [], f"numcheck: right as written: {cap}")
for cap, want in (("Three million five-star reviews", ["three million"]), ("Four million five-year-olds start school", ["four million"]),
                  ("Two and a half million five-star reviews", ["two and a half million"]), ("Two million one hundred people voted", ["two million one hundred"]),
                  ("Eight billion two-legged animals", ["eight billion"]), ("Two million twenty-five people", ["two million twenty-five"])):
    ok(factsheet.fact_numbers(cap) == want, f"factsheet: '{cap}' states {want[0]}: {factsheet.fact_numbers(cap)}")
ok(factsheet.states("home to three million five-year-olds", "3 million"), "factsheet: 'three million five-year-olds' states 3 million")
ok(factsheet.fact_numbers("On day one a million watched, and two or three left.") == [], "factsheet: 'one a million' is not one number")
ok(factsheet.word_numbers("one hundred and " * 3000) != [], "factsheet: a long run of number words is read in one pass")

if FAILED:
    print(f"\n{len(FAILED)} FAILED")
    sys.exit(1)
print("\nall passed")
