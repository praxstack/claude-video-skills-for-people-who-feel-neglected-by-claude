# lc787-short: how this video was made

- **Tool:** motion-video (GSAP 3.15.0, Inter 4.1.1, Fraunces 5.3.0, JetBrains Mono 5.3.0, playwright-core 1.56.1, Node 22).
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 0.9 min, 1080x1920 at 30 fps.
- **Style:** theme `original`, motion "night" look: dark ground, coral accent, Fraunces headlines, Inter body. Persistent subject: the four-city flight map (LC 787 example 1, k = 1), which stays on screen from the map line to the answer.
- **Facts:** the C++ Bellman-Ford solution in brief.md was compiled and run: k = 1 gives 700, k = 2 gives 400.
- **Re-render** (in `source/`, with the motion-video skill in this repo: `S=../../../../skills/motion-video/scripts`): `npm ci` (Playwright for the checks and capture; on a laptop without Chrome also `npx playwright-core install chromium`), `python3 $S/voice.py --project . --emit timing.js` (then `mkdir -p ../voice && cp voice/narration.wav ../voice/`, since the preview and editor, served from this folder, play `../voice/narration.wav`), `node $S/motion_check.mjs --page index.html`, `node $S/capture.mjs --page index.html --width 1080 --height 1920 --out build/silent.mp4 --prime 0.25 --workers 2`, `python3 $S/music.py --project .`, `python3 $S/mix.py --project .`, which writes `out/video.mp4`; then `python3 $S/captions.py --project . --out ../captions.srt` and `cp timeline.json ..` so the delivered captions and timeline match it. `voice.py` installs Kokoro and fetches its model on first use. `qa.py` needs the project's `.video-state.json`, which a delivered folder does not carry, so QA runs only in the original project.
- **Pipeline:** the delivered folder also carried `source/pipeline/`, a copy of the skill's scripts as they were at render time. This repo leaves that copy out: `$S` above is the same pipeline, kept current.
- **Edit:** open source/editor.html (serve the project folder) to change any word, number or colour, then lint, re-shoot and re-render.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg). After a re-render, pass the new film and bed: `python edge_voice_swap.py en-IN-NeerjaNeural source/out/video.mp4 source/audio/bed.m4a` (it reads the `timeline.json` copied up beside it).
- **Limits:** none hit; nothing was cut.
