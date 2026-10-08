# lc787-mini-gsap: how this video was made

- **Tool:** gsap (GSAP 3.15.0 in a single paused timeline, rendered frame by frame in Chromium via playwright-core 1.56.1, Node 22.22.0, ffmpeg 6.1.1).
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** dark grain background with slow coloured light pools per chapter; Inter for titles and captions, JetBrains Mono for data and code (code 30 px, graph weights and SRC/DST 36 px, badges 32 px, nothing on screen under 28 px); persistent subject is the 4-city flight graph, framed by a camera at scale 0.81 or more; chapter cards are a left-hand slab, with left-side content and the graph cleared from under it.
- **Re-render:** from this folder: `node <skill>/scripts/gsap_check.mjs --page source/index.html`, then `node <skill>/scripts/capture.mjs --page source/index.html --out build/silent.mp4 --prime 0.25 --workers 2 --segment 10 --max-minutes 100`, then `python3 <skill>/scripts/music.py --project .` and `python3 <skill>/scripts/mix.py --project .`, then `python3 <skill>/scripts/qa.py --project .`.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The film is the starter's 1-minute test script, so QA warns that it is shorter than the 2-8 min target.
