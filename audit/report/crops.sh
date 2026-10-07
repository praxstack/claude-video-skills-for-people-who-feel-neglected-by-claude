#!/usr/bin/env bash
# Same-moment before/after frames per tool: the c1 (C++ code) still, marked by legibility.py
# (red = failing, amber = near). Before = the starter as shipped; after = the fixed template.
set -u
A=/home/claude/work/audit
R=/home/claude/work/runs
OUT=$A/report/crops
mkdir -p "$OUT"
W=${W:-960}
for t in gsap manim hyperframes remotion theatrejs threejs revideo motion-canvas handdrawn; do
  before=$(ls "$A/legibility-before/$t/"*-c1.jpg 2>/dev/null | head -1)
  after=$(ls "$R/$t/stills/legibility/"*-c1.jpg 2>/dev/null | head -1)
  if [ -n "$before" ]; then
    convert "$before" -resize "${W}x" -quality 72 "$OUT/$t-before.jpg" && echo "$t before <- $(basename "$before")"
  else
    echo "$t before: MISSING"
  fi
  if [ -n "$after" ]; then
    convert "$after" -resize "${W}x" -quality 72 "$OUT/$t-after.jpg" && echo "$t after  <- $(basename "$after")"
  else
    echo "$t after: not yet"
  fi
done
du -sh "$OUT"
