#!/usr/bin/env python3
"""Per-tool legibility numbers, before (audit snapshot) and after (the fixed run), as JSON on stdout."""
import json
import os
import sys

AUDIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(AUDIT, "receipts")  # committed evidence, filled by audit/collect_receipts.py
TOOLS = ["gsap", "manim", "hyperframes", "remotion", "theatrejs", "threejs", "revideo", "motion-canvas", "handdrawn"]


def summarize(path):
    try:
        d = json.load(open(path))
    except (OSError, ValueError):
        return None
    texts = [t for e in d["report"] for t in e.get("texts", [])]
    small = [t for t in texts if t["px"] < 32]
    out = {
        "fails": d["fails"],
        "images": d["images"],
        "texts": len(texts),
        "near": sum(1 for t in texts if t.get("near")),
        "smallest_px": round(min((t["px"] for t in texts), default=0), 1),
        "lowest_contrast_small": round(min((t["contrast"] for t in small), default=0), 2),
        "lowest_contrast": round(min((t["contrast"] for t in texts), default=0), 2),
        "checked_at": d.get("checked_at"),
        "newest_still": d.get("newest_still"),
        # the strict rules from the PR review: 4.5:1 at every size, no tolerance
        "strict": (d.get("rules") or {}).get("min_contrast_large") == 4.5 and (d.get("rules") or {}).get("tolerance") == 0,
    }
    # worst still before
    worst = max(d["report"], key=lambda e: len(e.get("fails", [])), default=None)
    if worst:
        out["worst_still"] = os.path.basename(worst["image"])
        out["worst_fails"] = len(worst.get("fails", []))
    return out


def gates(tool):
    try:
        s = json.load(open(f"{REC}/{tool}/video-state.json"))
    except (OSError, ValueError):
        return None
    ph = s.get("phases", {})
    return {k: v.get("status") for k, v in ph.items()}, {k: v.get("warnings", []) for k, v in ph.items() if v.get("warnings")}


def qa(tool):
    try:
        d = json.load(open(f"{REC}/{tool}/qa-report.json"))
    except (OSError, ValueError):
        return None
    return {c["name"]: (c["ok"], c["detail"]) for c in d["checks"]} | {"pass": d["pass"], "at": d["at"], "duration": d["probe"]["duration"]}


def films(tool):
    try:
        return json.load(open(f"{REC}/{tool}/film.json"))["films"]
    except (OSError, ValueError, KeyError):
        return []


res = {}
for t in TOOLS:
    res[t] = {
        "before": summarize(f"{AUDIT}/legibility-before/{t}.json"),
        "after": summarize(f"{REC}/{t}/legibility.json"),
        "gates": gates(t),
        "qa": qa(t),
        "mp4": [f["file"] for f in films(t)],
    }
json.dump(res, sys.stdout, indent=1)
