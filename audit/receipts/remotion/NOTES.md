# lc787-mini-remotion: how this video was made

- **Tool:** remotion 4.0.533 (React components rendered frame by frame in headless Chromium), Node 22.22.0,
  Python 3.13.16, ffmpeg 6.1.1.
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** dark editorial: stage #0B0B0D, ink #F2EDE4, signal orange #FF5B2E for the thing being looked at,
  mint for valid/answer, rose for illegal; Inter, Instrument Serif (questions), JetBrains Mono (code, numbers,
  ligatures off), Bangers (stings). The Example 1 flight map is the persistent subject. Text is 28 px and up,
  every text at least 4.5:1 (checked with legibility.py), and nothing within 96 px of an edge.
- **Re-render:** from this folder, with the skill's scripts in `$S`:
  1. `node $S/render_remotion.mjs --project . --concurrency 2 --max-minutes 100` (resumable; re-run on exit 3)
  2. `python3 $S/music.py --project .` then `python3 $S/mix.py --project .`
  3. `python3 $S/qa.py --project .`, then `python3 $S/package.py --project .`
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The machine was shared, so the render ran at concurrency 2 behind a
  lock (bench 5.6 fps; the final render took 5 min 14 s at 5.96 fps).
