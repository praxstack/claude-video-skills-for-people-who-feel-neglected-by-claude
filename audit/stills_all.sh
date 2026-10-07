#!/bin/bash
R=/home/claude/work/video-skills/skills; W=/home/claude/work/runs
st() { local tool=$1; shift; local S=$R/$tool-video/scripts; cd $W/$tool; echo "===== $tool $(date +%T)"; local t0=$(date +%s)
  ( eval "$@" ) > $W/$tool/stills.log 2>&1; echo "exit $? in $(( $(date +%s)-t0 ))s"; tail -4 $W/$tool/stills.log; ls stills 2>/dev/null | wc -l; }
st gsap 'node $S/gsap_check.mjs --page source/index.html && node $S/capture.mjs --page source/index.html --prime 0.25 --stills lines --timing timing.json --stills-dir stills'
st hyperframes 'node $S/render_hyperframes.mjs --project . --lint && node $S/render_hyperframes.mjs --project . --stills lines && node $S/render_hyperframes.mjs --project . --check'
st remotion 'node $S/render_remotion.mjs --project . --stills lines'
st revideo '(cd source && npx tsc --noEmit -p .) && node $S/render_revideo.mjs --project . --stills lines --workers 2'
st theatrejs 'node $S/theatre_look.mjs'
st motion-canvas 'python3 $S/mc.py stills --project .'
st manim 'python3 $S/render_manim.py --project . --draft --workers 2 --stills lines --from-draft'
st threejs 'node $S/film3d.mjs stills lines --project . --q draft'
echo "ALL DONE $(date +%T)"
