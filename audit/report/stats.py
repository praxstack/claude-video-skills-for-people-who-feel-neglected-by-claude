#!/usr/bin/env python3
"""Per-tool legibility numbers, before (audit snapshot) and after (the fixed run), as JSON on stdout."""
import glob
import json
import os
import sys

A = "/home/claude/work/audit"
R = "/home/claude/work/runs"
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
    }
    # worst still before
    worst = max(d["report"], key=lambda e: len(e.get("fails", [])), default=None)
    if worst:
        out["worst_still"] = os.path.basename(worst["image"])
        out["worst_fails"] = len(worst.get("fails", []))
    return out


def gates(tool):
    try:
        s = json.load(open(f"{R}/{tool}/.video-state.json"))
    except (OSError, ValueError):
        return None
    ph = s.get("phases", {})
    return {k: v.get("status") for k, v in ph.items()}, {k: v.get("warnings", []) for k, v in ph.items() if v.get("warnings")}


def qa(tool):
    try:
        d = json.load(open(f"{R}/{tool}/qa/report.json"))
    except (OSError, ValueError):
        return None
    return {c["name"]: (c["ok"], c["detail"]) for c in d["checks"]} | {"pass": d["pass"], "at": d["at"], "duration": d["probe"]["duration"]}


res = {}
for t in TOOLS:
    res[t] = {
        "before": summarize(f"{A}/legibility-before/{t}.json"),
        "after": summarize(f"{R}/{t}/stills/legibility.json"),
        "gates": gates(t),
        "qa": qa(t),
        "mp4": sorted(glob.glob(f"{R}/{t}/deliver/*.mp4")),
    }
json.dump(res, sys.stdout, indent=1)
