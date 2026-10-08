# lc787-mini-threejs: how this video was made

- **Tool:** threejs (Three.js 0.186.1 + esbuild 0.28.2 bundle, rendered frame by frame with Playwright Chromium
  (Chromium 141.0.7390.37) on SwiftShader WebGL, Node v22.22.0, Python 3.13.16; captions, cards and code are DOM text over the WebGL canvas).
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** the template's toy diorama: a blue game board on a wooden desk at night, warm key light and cool
  rim light, bloom on the active arcs; palette in `source/src/kit/style.js` (ink #fff7ea, hot #ff5b2e, good
  #7be3b5, bad #ff4f6e, cool #7fd8ff, gold #ffd23f); Inter for captions and panels, JetBrains Mono NL (no
  ligatures) for code and numbers, Bangers for titles, bursts and chapter tags (digits never in Bangers).
  Persistent subject: the Example 1 flight map as four toy blocks and five priced arcs, with a mascot token
  that flies the routes; panels (input decoder, recursion tree, dist/next rows, complexity ladder, code) come
  and go around it. Smallest text 30 px; every text at least 4.5:1 at every size (strict rule, no large-text exception, no tolerance) per `legibility.py`; the flying input chips stay opaque in flight so they keep that contrast over the board.
- **Re-render:** (S = the skill's scripts folder, run from this project folder)
  1. `python3 $S/voice.py --project . --emit source/src/timing.js` (only if the script changed)
  2. `node $S/film3d.mjs stills chapters --project . --q draft && node $S/film3d.mjs stills lines --project . --q draft && node $S/film3d.mjs stills busy --project . --q final`, then `python3 $S/legibility.py --project .`
  3. `mkdir -p build && node $S/film3d.mjs render --project . --q final --workers 2 --max-minutes 100 > build/render.log 2>&1` (resumable; exit 3 = run again)
  4. `python3 $S/music.py --project .` then `python3 $S/mix.py --project .`
  5. `python3 $S/qa.py --project .` then `python3 $S/package.py --project . --to deliver`
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The render runs on software WebGL here (the 2026-10-08 render: 0.9 frames/s with 2 workers
  at 1080p under load, 34.8 min); on a laptop with a GPU, `GPU=1` makes it 20-50x faster.
