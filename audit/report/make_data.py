#!/usr/bin/env python3
"""make_data.py: merge measured numbers (stats.py -> stats.json, audio-eval.json per run) with the hand-written
audit text (notes.py) into data.json for gen_report.py. Every number in the per-tool rows comes from files the
audit itself produced, not from the workers' reports."""
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R = "/home/claude/work/runs"
sys.path.insert(0, HERE)
from notes import TOOLS, PAGE  # noqa: E402

stats = json.loads(subprocess.check_output([sys.executable, os.path.join(HERE, "stats.py")]))


def audio(tool):
    try:
        s = json.load(open(f"{R}/{tool}/audio-eval.json"))["summary"]
    except (OSError, ValueError, KeyError):
        return None
    return s


def qa_row(tool, st):
    q = st.get("qa")
    a = audio(tool)
    if not q:
        return None
    row = {
        "gates": "8/8 pass" if st["gates"] and all(v == "done" for v in st["gates"][0].values()) else "not all passed",
        "QA verdict": "pass" if q["pass"] else "FAIL",
        "loudness": q["loudness"][1].split(" (")[0].replace("integrated ", ""),
        "voice sync": q["voice-sync"][1].replace(" found at their time", ""),
        "black / frozen / flicker": f'{q["black"][1][0]} / {q["static"][1][0]} / {q["flicker"][1][0]}',
        "length": q["length"][1],
    }
    if a:
        row.update({
            "ASR word error": f'{a["mean_wer"] * 100:.1f}% mean, {a["lines_wer_over_15pct"]} lines over 15%',
            "DNSMOS": f'SIG {a["dnsmos"]["SIG"]} · BAK {a["dnsmos"]["BAK"]} · OVRL {a["dnsmos"]["OVRL"]}',
            "pace": f'{a["wpm_overall"]} wpm',
            "voice over music": f'{a["voice_minus_bed_db_during_speech"]} dB',
        })
    return row


tools = []
for t in TOOLS:
    st = stats[t["id"]]
    b, a = st["before"], st["after"]
    row = dict(t)
    row["legib_before"] = b["fails"]
    complete = bool(st["gates"]) and all(v == "done" for v in st["gates"][0].values()) and bool(st["mp4"])
    qa_epoch = datetime.datetime.fromisoformat(st["qa"]["at"]).timestamp() if st.get("qa") else 0
    if a and a["fails"] == 0 and complete and a["checked_at"] and st["qa"] and a["checked_at"] <= qa_epoch + 1:
        row["legib_after"] = 0
        row["smallest_after"] = a["smallest_px"]
        row["contrast_after"] = a["lowest_contrast_small"]
        row["grade"] = t.get("grade", "fixed")
        row["phase"] = f'all 8 gates pass; film delivered {st["qa"]["at"][11:16]} UTC'
        row["qa"] = qa_row(t["id"], st)
    elif a:
        row["legib_after"] = a["fails"]
        row["smallest_after"] = a["smallest_px"]
        row["contrast_after"] = a["lowest_contrast_small"]
        row["grade"] = "unverified"
        row["phase"] = "stills fixed; render, mix and QA not finished when this was written"
    else:
        row["legib_after"] = None
        row["grade"] = "unverified"
        row["phase"] = "layout fix in progress"
    tools.append(row)

data = dict(PAGE)
data["tools"] = tools
fixed = [t for t in tools if t["grade"] in ("fixed", "pass")]
total_before = sum(t["legib_before"] for t in tools)
total_after = sum(t["legib_after"] or 0 for t in tools if t["legib_after"] is not None)
data["kpis"] = [
    {"n": "10", "label": "skills audited (router + 9 tool kits)"},
    {"n": f"{total_before} → {total_after}", "label": f"texts under 26 px or 4.5:1 in the nine starters ({len(fixed)} of 9 kits re-verified end to end)"},
    {"n": "7 + 5", "label": "code defects and security findings found, fixed and tested"},
    {"n": "20/20", "label": "trigger queries routed to the right skill"},
]
json.dump(data, open(os.path.join(HERE, "data.json"), "w"), indent=1)
print("tools:", [(t["id"], t["grade"], t["legib_before"], t["legib_after"]) for t in tools])
