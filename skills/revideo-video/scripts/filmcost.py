#!/usr/bin/env python3
"""filmcost.py: turn a folder of cost-log.json files into dollars per film-minute and first-pass yield.

The runbook asks every film to ship a cost-log.json (references/film-runbook.md step 9). Until now nobody added
them up, so "at most $0.75 per film-minute, 80% of films right on the first full render" was a target with no
reading. This reads the logs, prints one row per film and a batch verdict, and says plainly which films have no
dollar figure yet. Offline, stdlib only.

Fields it reads from each cost-log.json (all optional; a film missing one is listed, not guessed):
  film, film_length_s, session_cost_usd (a number, or null while unknown),
  usage {input, output, cache_read, cache_write} tokens (used for the cost when session_cost_usd is null),
  reviewer_passes, full_renders, pilot_renders, redos_before_full_render {name: count}, redos_after_owner (or
  redos_after_prax, its older name), wall_clock_min.
A reading that is there but wrong (a cost in quotes, half a render, a token count missing or below zero) leaves the
film unpriced or unjudged; it is never replaced by a guess.

A film is first-pass when it had exactly one full render and no redo after the owner watched it.
Cost from tokens uses list prices per million tokens (--prices "4,20,0.2,8" = input, output, cache read, cache
write); it is labelled "from tokens" so it is never mistaken for a billed figure.

Usage:
  python3 filmcost.py PATH [PATH ...] [--target-per-min 0.75] [--min-fpy 0.8] [--batch 10] [--json] [--md OUT.md]
  python3 filmcost.py --set-cost cost-log.json 12.34      record the dollar cost once the session's bill is known
PATH is a cost-log.json or a folder searched recursively. Exit 1 when the batch is over budget, 2 when it is INCOMPLETE (too few films, or films with no cost or no
first-pass reading, or no log at all), 0 only when it is WITHIN BUDGET.
"""
import argparse
import hashlib
import json
import math
import os
import sys

DEFAULT_PRICES = (4.0, 20.0, 0.20, 8.0)  # Opus-class list price, USD per million tokens
LOG = "cost-log.json"


def die(msg):
    """A plain message on stderr and exit 2: the input could not be read or judged (1 means a check failed)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


def find_logs(paths):
    """Every cost-log.json named or found, each once: a folder plus a file inside it is one film, and so is a copy of
    the same log in another folder (ten copies are not a ten-film trial)."""
    out, seen = [], set()
    for p in _find_logs(paths):
        keys = {os.path.realpath(p)}
        try:
            with open(p, "rb") as f:
                raw = f.read()
            keys.add(hashlib.sha256(raw).hexdigest())
            log = json.loads(raw)
            if isinstance(log, dict) and log.get("pilot") is True:
                continue   # a pilot is part of its film, not another one
        except (OSError, ValueError, RecursionError):   # (an unreadable log is named where it is read)
            pass
        if not keys & seen:
            out.append(p)
        seen |= keys
    return out


def _find_logs(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for dp, dns, fns in os.walk(p):
                dns[:] = sorted(d for d in dns if d not in {".git", "node_modules"})
                out += [os.path.join(dp, f) for f in sorted(fns) if f == LOG]
        elif os.path.isfile(p):
            out.append(p)
        else:
            die(f"filmcost: {p} is not a file or folder")
    return out


def number(v):
    """A finite, non-negative number, else None (NaN, Infinity, negatives and strings are not readings)."""
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
    return float(v) if ok else None


def count(v):
    """number(), for a thing that comes in whole ones: half a render is not a reading."""
    n = number(v)
    return n if n is not None and n == int(n) else None


def tokens_cost(usage, prices):
    if not isinstance(usage, dict):
        return None
    keys = ("input", "output", "cache_read", "cache_write")
    vals = [number(usage.get(k)) for k in keys]
    if any(v is None for v in vals):   # a missing or negative counter would price the film too low
        return None
    return sum(v * p for v, p in zip(vals, prices)) / 1e6


def film_row(path, prices):
    with open(path, encoding="utf-8-sig") as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError("not a JSON object")
    length = number(d.get("film_length_s")) or None
    cost, how = number(d.get("session_cost_usd")), "billed"
    if cost is None and d.get("session_cost_usd") is None:   # (a malformed bill is not an unknown one)
        cost, how = tokens_cost(d.get("usage"), prices), "from tokens"
    if cost is None:
        how = None
    pre = d.get("redos_before_full_render")
    pre_n = sum(v for v in pre.values() if isinstance(v, (int, float))) if isinstance(pre, dict) else None
    full = count(d.get("full_renders"))
    after = d.get("redos_after_owner")   # (null in a log vstate.py started: the older name may still hold it)
    after = count(d.get("redos_after_prax") if after is None else after)
    first_pass = None if full is None or after is None else (full == 1 and after == 0)
    minutes = length / 60 if length else None
    return {"film": d.get("film") or os.path.basename(os.path.dirname(os.path.abspath(path))), "path": path,
            "minutes": minutes, "cost_usd": cost, "cost_how": how,
            "per_min": cost / minutes if cost is not None and minutes else None,
            "redos_before_render": pre_n, "redos_after_owner": after, "full_renders": full,
            "pilot_renders": number(d.get("pilot_renders")), "reviewer_passes": number(d.get("reviewer_passes")),
            "wall_clock_min": number(d.get("wall_clock_min")), "first_pass": first_pass}


def summarize(rows, target, min_fpy, batch):
    priced = [r for r in rows if r["per_min"] is not None]
    judged = [r for r in rows if r["first_pass"] is not None]
    unreadable = [r["film"] for r in rows if r.get("error")]
    s = {"films": len(rows), "priced": len(priced), "unpriced": len(rows) - len(priced),
         "minutes_priced": sum(r["minutes"] for r in priced),
         "cost_priced": sum(r["cost_usd"] for r in priced),
         "judged": len(judged), "first_pass": sum(1 for r in judged if r["first_pass"]),
         "target_per_min": target, "min_fpy": min_fpy, "batch": batch}
    s["per_min"] = s["cost_priced"] / s["minutes_priced"] if s["minutes_priced"] else None
    s["fpy"] = s["first_pass"] / s["judged"] if s["judged"] else None
    over = [r["film"] for r in priced if r["per_min"] > target]
    s["films_over_target"] = over
    reasons, notes = [], []
    if s["per_min"] is not None and s["per_min"] > target:
        reasons.append(f"batch costs ${s['per_min']:.2f} per film-minute, target ${target:.2f}")
    if s["fpy"] is not None and s["fpy"] < min_fpy:
        # a yield from a handful of films says little: it only counts against the budget at full batch size
        (reasons if s["judged"] >= batch else notes).append(
            f"first-pass yield {s['fpy']:.0%} of {s['judged']} film(s), target {min_fpy:.0%}")
    if s["unpriced"]:
        notes.append(f"{s['unpriced']} film(s) have no dollar cost yet, so the cost reading is partial")
    if unreadable:
        notes.append(f"unreadable cost log(s): {', '.join(unreadable)}")
    if len(judged) < len(rows) - len(unreadable):
        notes.append(f"{len(rows) - len(unreadable) - len(judged)} film(s) lack a whole full_renders or redos_after_owner, "
                     "so first-pass yield is unknown for them")
    if len(rows) < batch:
        notes.append(f"trial incomplete: {len(rows)} of {batch} films logged")
    s["over_budget"] = reasons
    s["notes"] = notes
    s["verdict"] = "OVER BUDGET" if reasons else ("INCOMPLETE" if notes else "WITHIN BUDGET")
    return s


def fmt_money(v):
    return "-" if v is None else f"${v:,.2f}"


def table(rows, target):
    head = ["film", "min", "cost", "$/min", "redos pre", "redos post", "first pass"]
    body = []
    for r in rows:
        flag = " !" if r["per_min"] is not None and r["per_min"] > target else ""
        body.append([r["film"], "-" if r["minutes"] is None else f"{r['minutes']:.1f}",
                     fmt_money(r["cost_usd"]) + (f" ({r['cost_how']})" if r["cost_how"] == "from tokens" else ""),
                     fmt_money(r["per_min"]) + flag, "-" if r["redos_before_render"] is None else f"{r['redos_before_render']:g}",
                     "-" if r["redos_after_owner"] is None else f"{r['redos_after_owner']:g}",
                     {True: "yes", False: "no", None: "?"}[r["first_pass"]]])
    return head, body


def as_text(rows, s):
    head, body = table(rows, s["target_per_min"])
    w = [max(len(str(x)) for x in col) for col in zip(head, *body)] if body else [len(h) for h in head]
    line = lambda row: "  ".join(str(c).ljust(n) for c, n in zip(row, w)).rstrip()  # noqa: E731
    out = [line(head)] + [line(b) for b in body]
    out.append("")
    out.append(f"{s['films']} film(s), {s['priced']} with a dollar cost: "
               f"{fmt_money(s['per_min'])} per film-minute (target {fmt_money(s['target_per_min'])}); "
               f"first pass {s['first_pass']}/{s['judged']}" + (f" = {s['fpy']:.0%}" if s['fpy'] is not None else "")
               + f" (target {s['min_fpy']:.0%})")
    for r in s["over_budget"]:
        out.append("  OVER: " + r)
    for n in s["notes"]:
        out.append("  note: " + n)
    out.append("verdict: " + s["verdict"])
    return "\n".join(out)


def as_md(rows, s):
    head, body = table(rows, s["target_per_min"])
    out = ["# Film cost report", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in b) + " |" for b in body]
    out += ["", f"**Verdict: {s['verdict']}.** {s['priced']} of {s['films']} films have a dollar cost; "
            f"{fmt_money(s['per_min'])} per film-minute against a target of {fmt_money(s['target_per_min'])}."]
    out += [f"- OVER: {r}" for r in s["over_budget"]] + [f"- Note: {n}" for n in s["notes"]]
    return "\n".join(out) + "\n"


def set_cost(path, value):
    try:
        v = float(value)
    except ValueError:
        die("filmcost: cost must be a number")
    if v < 0 or v != v or v in (float("inf"),):
        die("filmcost: cost must be a finite number of dollars, zero or more")
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError, RecursionError) as e:
        die(f"filmcost: cannot read {path}: {e}")
    if not isinstance(d, dict):
        die(f"filmcost: {path} is not a JSON object")
    d["session_cost_usd"] = v
    d.pop("session_cost_note", None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{path}: session_cost_usd = {v}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--target-per-min", type=float, default=0.75)
    ap.add_argument("--min-fpy", type=float, default=0.8)
    ap.add_argument("--batch", type=int, default=10)
    ap.add_argument("--prices", default=",".join(str(p) for p in DEFAULT_PRICES))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md")
    ap.add_argument("--set-cost", nargs=2, metavar=("LOG", "USD"))
    a = ap.parse_args(argv)
    if a.set_cost:
        set_cost(*a.set_cost)
        return 0
    if not a.paths:
        ap.error("give a cost-log.json or a folder")
    try:
        prices = tuple(float(x) for x in a.prices.split(","))
        assert len(prices) == 4 and all(math.isfinite(x) and x >= 0 for x in prices)
    except (ValueError, AssertionError):
        ap.error('--prices wants four numbers: "4,20,0.2,8"')
    for name in ("target_per_min", "min_fpy"):
        v = getattr(a, name)
        if not math.isfinite(v) or v <= 0:
            ap.error(f"--{name.replace('_', '-')} must be a positive number")
    if a.batch < 1:
        ap.error("--batch must be 1 or more")
    logs = find_logs(a.paths)
    if not logs:
        print("filmcost: no cost-log.json found, so nothing can be judged")
        return 2
    rows = []
    for p in logs:
        try:
            rows.append(film_row(p, prices))
        except (OSError, ValueError, OverflowError, RecursionError) as e:
            rows.append({"film": os.path.basename(os.path.dirname(os.path.abspath(p))) or p, "path": p, "error": str(e),
                         "minutes": None, "cost_usd": None, "cost_how": None, "per_min": None, "redos_before_render": None,
                         "redos_after_owner": None, "full_renders": None, "pilot_renders": None, "reviewer_passes": None,
                         "wall_clock_min": None, "first_pass": None})
    s = summarize(rows, a.target_per_min, a.min_fpy, a.batch)
    if a.md:
        if os.path.islink(a.md):
            die(f"filmcost: {a.md} is a link; refusing to write through it")
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(as_md(rows, s))
    print(json.dumps({"films": rows, "summary": s}, indent=1) if a.json else as_text(rows, s))
    return 1 if s["over_budget"] else (2 if s["verdict"] == "INCOMPLETE" else 0)


if __name__ == "__main__":
    sys.exit(main())
