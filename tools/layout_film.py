#!/usr/bin/env python3
"""The layout lint on the hand-drawn kit's own film, in a real browser: the shipped template has no problem
in any style, and a scene with planted mistakes has the ones planted. Needs node, npm and Chrome or Chromium; about a minute.

  python3 tools/layout_film.py        exit 0: as expected; 1: not; 3: no browser or no npm here (said, never passed over)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "handdrawn-js-video")
CHROMES = (os.environ.get("CHROMIUM"), "/opt/pw-browsers/chromium", shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"))
FRAME = "captionBand(); chapterLabels({ skip: [0] }); scenery();\n"
RINGS = "const n = note({ x: 200, y: 200, w: 1500, h: 600 }); n.line(2, 'answer = 700', 2, { size: 44 }).ring(2, { at: 4, from: 9 }); "
SCENES = {   # name: (scene, {line id: punch}, rules expected)
    "template": (None, {}, []),
    "ladder": ("const l = ladder({}); l.rung(0, { name: 'Brute force', cx: 'O(n^k) time', cost: 1, at: 1 }); note({ x: 1200, y: 200, w: 500, h: 500 });", {}, []),
    "burst": ("note({ x: 200, y: 200, w: 1500, h: 600 }); callout('700!', [960, 560], { at: 1, until: 71, size: 140 });", {"p4": "700!"}, []),
    "slides": ("note({ x: 1200, y: 230, w: 560, h: 600 }); for (let i = 0; i < 12; i++) { const at = 1 + i * 6.03; ladder({ w: 820, n: 2, keys: slideKeys(130, 276, at, at + 5.9, [-1000, 0], [-1100, 0]) })"
               ".rung(0, { name: 'Brute force DFS, all routes', cx: 'O(n^k)', cost: 1, at: 0 }); }", {}, []),
    "marks": (RINGS + "label('brute force', [500, 640], { at: 0, size: 60 }); strike([330, 680], [660, 580], { at: 3 }); strike([330, 580], [660, 680], { at: 3 });", {}, []),
    "planted": ("note({ x: 200, y: 580, w: 1500, h: 300 }); label('items 3-4', [900, 760], { at: 0, size: 60 }); arrow([[700, 660], [1100, 840]], { at: 1, bend: 0 });"
                " label('cut at the edge', [1900, 700], { at: 0, size: 60 });", {"p4": "700"}, ["crossed", "cut-off", "empty-half", "punchline"]),
}

STYLES = ("paper", "chalk", "blueprint", "whiteboard", "watercolor", "papercraft", "riso")   # the template again in each look
SCENES.update({s: (None, {}, []) for s in STYLES})


def main():
    chrome = next((c for c in CHROMES if c and os.path.exists(c)), None)
    if not chrome or not shutil.which("npm"):
        print("skip: needs npm and Chrome or Chromium (CHROMIUM=/path/to/chrome)")
        return 3
    env, bad, runs = dict(os.environ, CHROMIUM=chrome), 0, []
    with tempfile.TemporaryDirectory(prefix="layout-film-") as tmp:
        base = os.path.join(tmp, "base")
        shutil.copytree(os.path.join(SKILL, "assets", "template"), os.path.join(base, "source"))
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund", "--silent"], cwd=os.path.join(base, "source"), check=True)
        shutil.copy(os.path.join(ROOT, "examples", "mini", "script.json"), base)
        with open(os.path.join(base, "source", "timing.js"), encoding="utf-8") as f:
            timing = re.search(r"\{.*\}", f.read(), re.S).group(0)
        with open(os.path.join(base, "timing.json"), "w", encoding="utf-8") as f:
            f.write(timing)
        for name, (scene, punch, want) in SCENES.items():
            d = os.path.join(tmp, name)
            shutil.copytree(base, d, symlinks=True)
            if name in STYLES:
                p = os.path.join(d, "source", "style.js")
                with open(p, encoding="utf-8") as f:
                    text = re.sub(r"(?m)^const STYLE_NAME = .*", f"const STYLE_NAME = '{name}';", f.read())
                with open(p, "w", encoding="utf-8") as f:
                    f.write(text)
            if scene:
                with open(os.path.join(d, "source", "scenes.js"), "w", encoding="utf-8") as f:
                    f.write("function buildFilm() {\n" + FRAME + scene + "\n}\n")
            with open(os.path.join(d, "script.json"), encoding="utf-8") as f:
                sc = json.load(f)
            for ln in sc["lines"]:
                if ln["id"] in punch:
                    ln["punch"] = punch[ln["id"]]
            with open(os.path.join(d, "script.json"), "w", encoding="utf-8") as f:
                json.dump(sc, f)
            runs.append((name, want, d))
        lint = lambda d: subprocess.run(["node", os.path.join(SKILL, "scripts", "capture.mjs"), "--page", "source/index.html", "--layout", "layout.json"],  # noqa: E731
                                        cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300).stdout
        with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
            outs = list(pool.map(lint, [d for _, _, d in runs]))
        for (name, want, d), out in zip(runs, outs):
            try:
                with open(os.path.join(d, "layout.json"), encoding="utf-8") as f:
                    got = sorted({x["rule"] for x in json.load(f)["found"]})
            except (OSError, ValueError):
                got = ["no report"]
            print(f"  {'ok  ' if got == want else 'FAIL'} {name}: {', '.join(got) or 'nothing found'}" + ("" if got == want else f" (expected {want})\n{out[-1500:]}"))
            bad += got != want
    print("all passed" if not bad else f"{bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
