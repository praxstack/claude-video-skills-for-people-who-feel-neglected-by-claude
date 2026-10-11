# skills-by-numbers: how this video was made

- **Tool:** motion-video (GSAP 3.15.0, Inter 4.1.1, Fraunces 5.3.0, playwright-core 1.56.1, Node 22).
- **Voice:** kokoro `af_heart`, baked into the MP4.
- **Length:** 0.8 min, 1920x1080 at 30 fps.
- **Style:** theme `original`, motion "paper" look: warm light ground, terracotta accent, Fraunces headlines, Inter numbers. Persistent subject: the render-speed bar chart, which stays for three lines.
- **Data:** source/data/render-speed.csv (the README's "Pick a tool" speeds; ranges entered at their midpoint; Motion entered under load like the others, 11.7 quiet) and source/data/facts.csv (8 gates from vstate.py, 30 themes from themes.json, 4.5:1 from legibility.py, 10,800 frames = 6 min x 30 fps). The narration is script.template.json filled by motion_fill.py, so editing a CSV changes the bars, the counters and the words.
- **Re-render** (in `source/`, with the motion-video skill in this repo: `S=../../../../skills/motion-video/scripts`): `npm ci` (Playwright for the checks and capture; on a laptop without Chrome also `npx playwright-core install chromium`), `python3 $S/motion_fill.py --project .`, `python3 $S/voice.py --project . --emit timing.js`, `node $S/motion_check.mjs --page index.html`, `node $S/capture.mjs --page index.html --width 1920 --height 1080 --out build/silent.mp4 --prime 0.25 --workers 2`, `python3 $S/music.py --project .`, `python3 $S/mix.py --project .`, which writes `out/video.mp4`. `voice.py` installs Kokoro and fetches its model on first use. `qa.py` needs the project's `.video-state.json`, which a delivered folder does not carry, so QA runs only in the original project.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut.
