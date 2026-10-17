#!/usr/bin/env python3
"""sfx_demo.py: a before/after of the effects on the mini example, to hear what the recorded effects change.

Voices examples/mini (Kokoro), gives it effect cues on visible events, then mixes it twice through the real
mix.py: once with main's music.py (code-built effects, whoosh ending before the first word) and once with this
checkout's (recorded CC0 effects, each hit on its event). It cuts the same 26 s from both and writes, in --out:
  before-after.m4a    the two excerpts back to back (before first)
  before-after.mp4    the same with a label and the name of each event as it happens (for headphones + eyes;
                      not committed, since the repo ignores *.mp4)
  sfx-vs-events.png   both effects tracks against the event times

Usage: python3 audit/sfx_demo.py [--out audit/sfx-demo] [--voiced DIR] [--base origin/main]
  --voiced DIR   reuse a project folder that voice.py already ran in (skips the ~300 MB Kokoro download)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "shared", "scripts")
CUES = {"p1": [{"kind": "pop", "on": "Four cities"}],
        "p2": [{"kind": "click", "on": "city zero"}, {"kind": "click", "on": "city three"}],
        "p4": [{"kind": "chime", "at": "end"}],
        "b1": [{"kind": "thud", "on": "Exponential"}],
        "q1": [{"kind": "pop", "at": 0}],
        "a1": [{"kind": "chime", "on": "Flights"}],
        "c1": [{"kind": "tick", "on": "Round zero"}, {"kind": "tick", "on": "Round one"}]}
A, B = 2.6, 28.6  # the excerpt: chapter 1 opening to the first question, three chapter cuts and six line cues


def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "sfx-demo"))
    ap.add_argument("--voiced", default=None)
    ap.add_argument("--base", default="origin/main", help="git ref whose music.py is the 'before'")
    a = ap.parse_args()
    import numpy as np
    import soundfile as sf
    tmp = tempfile.mkdtemp(prefix="sfx-demo-")
    src = os.path.join(tmp, "voiced")
    if a.voiced:
        shutil.copytree(a.voiced, src)
    else:
        shutil.copytree(os.path.join(ROOT, "examples", "mini"), src)
        run(sys.executable, os.path.join(S, "voice.py"), "--project", src, "--engine", "kokoro")
    tm = json.load(open(os.path.join(src, "timing.json")))
    L = {ln["id"]: ln for ln in tm["lines"]}
    sc = json.load(open(os.path.join(src, "script.json"), encoding="utf-8"))
    for ln in sc["lines"]:
        ln.pop("sfx", None)
        if ln["id"] in CUES:
            ln["sfx"] = json.loads(json.dumps(CUES[ln["id"]]))
    old = json.loads(json.dumps(sc))  # main's music.py takes seconds only: the same events as numbers
    for ln in old["lines"]:
        for c in ln.get("sfx", []):
            dur = L[ln["id"]]["voiceDur"]
            if "on" in c:
                c["at"] = round(c.get("at", 0) + dur * ln["say"].lower().find(c.pop("on").lower()) / len(ln["say"]), 3)
            elif c.get("at") == "end":
                c["at"] = round(dur, 3)
    old_music = os.path.join(tmp, "music_base.py")
    open(old_music, "w").write(subprocess.check_output(["git", "-C", ROOT, "show", f"{a.base}:shared/scripts/music.py"], text=True))
    shutil.copy(os.path.join(S, "pydeps.py"), tmp)
    silent = os.path.join(tmp, "silent.mp4")
    run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x14161c:s=1280x720:r=30:d={tm['total']:.3f}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", silent)
    for side, script, music in (("before", old, old_music), ("after", sc, os.path.join(S, "music.py"))):
        d = os.path.join(tmp, side)
        os.makedirs(d)
        shutil.copy(os.path.join(src, "timing.json"), d)
        shutil.copytree(os.path.join(src, "voice"), os.path.join(d, "voice"))
        json.dump(script, open(os.path.join(d, "script.json"), "w"), indent=1, ensure_ascii=False)
        run(sys.executable, music, "--project", d)
        run(sys.executable, os.path.join(S, "mix.py"), "--project", d, "--video", silent, "--out", os.path.join(d, "final.mp4"))
    cues = json.load(open(os.path.join(tmp, "after", "audio", "sfx_cues.json")))
    shown = [c for c in cues if A <= c["event_at"] <= B]
    os.makedirs(a.out, exist_ok=True)

    def esc(t):
        return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace('"', "“")
    font = next((f for f in ("/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf",
                             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc")
                 if os.path.exists(f)), None)
    parts = []
    for side, label in (("before", "BEFORE  ·  code-built effects"), ("after", "AFTER  ·  recorded CC0 effects")):
        f = [] if not font else [f"drawtext=fontfile={font}:text='{esc(label)}':x=60:y=60:fontsize=40:fontcolor=white"]
        for c in shown:
            t = c["event_at"] - A
            if font:
                f.append(f"drawtext=fontfile={font}:text='{esc(c['kind'].upper() + '  ' + c['event'])}':x=60:y=h-140:"
                         f"fontsize=34:fontcolor=0xf5c451:enable='between(t,{t - 0.05:.2f},{t + 0.9:.2f})'")
            f.append(f"drawbox=x=0:y=ih-24:w=iw:h=24:color=0xf5c451@0.9:t=fill:enable='between(t,{t - 0.03:.2f},{t + 0.12:.2f})'")
        clip = os.path.join(tmp, f"{side}_clip.mp4")
        run("ffmpeg", "-v", "error", "-y", "-ss", str(A), "-t", str(B - A), "-i", os.path.join(tmp, side, "final.mp4"),
            "-vf", ",".join(f), "-c:v", "libx264", "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", clip)
        parts.append(clip)
    mp4 = os.path.join(a.out, "before-after.mp4")
    run("ffmpeg", "-v", "error", "-y", "-i", parts[0], "-i", parts[1], "-filter_complex",
        "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "28",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", mp4)
    run("ffmpeg", "-v", "error", "-y", "-i", mp4, "-vn", "-c:a", "copy", os.path.join(a.out, "before-after.m4a"))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(2, 1, figsize=(13, 4.6), sharex=True, sharey=True)  # one scale: levels compare
    report = {}
    for ax, side, col in zip(axs, ("before", "after"), ("#4a90d9", "#e0a526")):
        y, sr = sf.read(os.path.join(tmp, side, "audio", "sfx.wav"), always_2d=True)
        i0, i1, hop = int(A * sr), int(B * sr), int(0.005 * sr)
        seg = np.abs(y[i0:i1]).max(1)
        pk = seg[: len(seg) // hop * hop].reshape(-1, hop).max(1)  # max-pool so a 20 ms tick still shows
        t = A + np.arange(len(pk)) * hop / sr
        ax.fill_between(t, -pk, pk, color=col, lw=0)
        w = int(0.01 * sr)
        env = np.sqrt(np.convolve((y ** 2).mean(1), np.ones(w) / w, "same"))
        report[side] = []
        for c in shown:
            ax.axvline(c["event_at"], color="#c0392b", lw=1, ls="--")
            j0, j1 = int((c["event_at"] - 0.6) * sr), int((c["event_at"] + 0.6) * sr)
            report[side].append((c["kind"], round(((j0 + int(np.argmax(env[j0:j1]))) / sr - c["event_at"]) * 1000)))
        ax.set_ylabel(side)
        ax.set_yticks([])
    for c in shown:
        axs[1].text(c["event_at"] + 0.05, -0.92 * axs[1].get_ylim()[1], c["kind"], fontsize=8, color="#c0392b")
    axs[0].set_title("Effects track against on-screen events (red dashes)", fontsize=10)
    axs[1].set_xlabel("seconds into the mini example")
    plt.tight_layout()
    plt.savefig(os.path.join(a.out, "sfx-vs-events.png"), dpi=110)
    for side, offs in report.items():
        print(f"{side:6s} loudest point minus event, ms: " + ", ".join(f"{k} {v:+d}" for k, v in offs))
    print(f"wrote {a.out}/before-after.m4a, before-after.mp4, sfx-vs-events.png")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
