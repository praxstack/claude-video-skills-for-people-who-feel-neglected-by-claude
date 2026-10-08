# lc787-mini-handdrawn: how this video was made

- **Tool:** handdrawn (capture.mjs + Playwright 1.56 Chromium 1194; fonts Patrick Hand, Caveat Brush, JetBrains Mono)
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** paper cut-out, hand lettering, persistent hand-drawn graph
- **Legibility:** `legibility.py --project .` on 31 review stills: 0 of 473 texts failing, smallest 28 px, lowest contrast 3.15:1 on 38 px text (4.79:1 under 32 px).
- **Re-render:** voice.py --emit source/timing.js; capture.mjs --out build/silent.mp4; music.py; mix.py
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut.
