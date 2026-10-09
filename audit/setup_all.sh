#!/bin/bash
# Fresh-project setup for every tool, following each skill's tool.json hints literally.
R=/home/claude/work/video-skills/skills
W=/home/claude/work/runs
set -u
run() { local tool=$1 slug=$2 emit=$3; shift 3; local SK=$R/$tool-video S=$R/$tool-video/scripts P=$W/$tool
  echo "===== $tool $(date +%T)"
  mkdir -p $P && cd $P
  [ -f .video-state.json ] || python3 $S/vstate.py init --tool $tool --slug $slug --format dsa-5part
  cp -n $SK/assets/examples/mini/brief.md $SK/assets/examples/mini/script.json . 
  python3 $S/vstate.py advance >/dev/null; python3 $S/vstate.py advance >/dev/null
  ( eval "$@" ) > $P/setup.log 2>&1; echo "setup exit $?"
  python3 $S/voice.py --project . --emit $emit > $P/voice.log 2>&1; echo "voice exit $?"; tail -2 $P/voice.log
  python3 $S/vstate.py advance | tail -2
}
run gsap lc787-mini-gsap source/timing.js 'cp -r $SK/assets/template source && (cd source && npm ci --no-audit --no-fund && npm run vendor)'
run hyperframes lc787-mini-hyperframes source/timing.js 'cp -r $SK/assets/template source; (cd source && npm ci --no-audit --no-fund)'
run remotion lc787-mini-remotion source/src/timing.json 'cp -r $SK/assets/template source; (cd source && npm ci --no-audit --no-fund)'
run revideo lc787-mini-revideo source/src/timing.ts 'cp -r $SK/assets/template source; (cd source && PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund)'
run theatrejs lc787-mini-theatre source/timing.js 'mkdir -p source && cp -r $SK/assets/template/. source/; (cd source && npm ci --no-audit --no-fund)'
run threejs lc787-mini-threejs source/src/timing.js 'cp -r $SK/assets/template source && (cd source && npm ci --no-audit --no-fund)'
run motion-canvas lc787-mini-mc source/src/timing.ts 'python3 $S/mc.py setup --project .'
run manim lc787-mini-manim source/timing.json 'cp -r $SK/assets/template source; (apt-get update && apt-get install -y libpango1.0-dev libcairo2-dev pkg-config) && python3 -m venv .venv && .venv/bin/python -m pip install -q -r source/requirements.txt'
echo "ALL DONE $(date +%T)"
