# lc787-mini-theatre: how this video was made

- **Tool:** theatrejs: @theatre/core 0.7.2, esbuild 0.28.2, Playwright Chromium capture, fonts inter-ui 4.1.1,
  jetbrains-mono 1.0.6 (NL), @fontsource/bangers 5.3.0.
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** 2.5D motion-design diorama: night skyline with parallax layers and depth of field, sky moods per
  chapter (night, ember, neon, dawn), a persistent glowing graph with planes flying routes, comic bursts, chapter
  cards (the frame clears, then the band swipes through). Inter for text, JetBrains Mono NL for code and numbers, Bangers for burst words only.
  Text: graph labels 30 to 40 px on screen, code 30 px, captions 40 px; every text in the review stills is at
  least 26 px and 4.5:1 (legibility.py, 0 failing).
- **Re-render:** `cd source && npm run build && cd ..`, then
  `node $S/capture.mjs --page source/index.html --out build/silent.mp4 --workers 2`, then
  `python3 $S/music.py --project .` and `python3 $S/mix.py --project .`.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The film is the 62 s starter demo, so it is under the 2 to 8 min target.
