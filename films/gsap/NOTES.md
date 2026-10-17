# GSAP variant: Cheapest Flights Within K Stops (LC 787)

- **Tool:** GSAP 3.15 (DrawSVG, MotionPath, ScrambleText, Text plugins) driving inline SVG + HTML in one paused timeline. `render.mjs` seeks the timeline frame by frame in headless Chromium (playwright-core) and pipes screenshots to ffmpeg: 1920x1080, 30 fps, H.264.
- **Style:** flat travel-poster illustration. One paper plane flies through every scene over a continuous map (the camera pans to the example 2 island and back); chapters open with a boarding pass that tears off; the approaches chapter is a split-flap departures board.
- **Voice:** Kokoro-82M neural TTS (`am_michael`, offline, `voice.py`); every scene's length comes from its real narration clip. `mix.py` composes the piano bed and airport chime in numpy and ducks it under the voice. `add_voice_edge.py` swaps in an edge-tts voice on a laptop (edge-tts is blocked in the sandbox).
- **Rebuild:** `npm i` (on a laptop also `npx playwright-core install chromium` once, or point `CHROMIUM` at a Chrome binary) → `python3 voice.py <kokoro model dir>` → `node render.mjs video-silent.mp4` → `python3 mix.py`. Stills for review: `node render.mjs --stills 10,60,120`.
- **Content checks:** the C++ shown was compiled and run: example 1 → 700 (k=2 → 400, k=0 → -1), example 2 → 200, example 3 → 500.
