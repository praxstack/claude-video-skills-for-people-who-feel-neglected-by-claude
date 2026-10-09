# lc787-mini-hyperframes: how this video was made

- **Tool:** hyperframes (versions: HyperFrames CLI 0.8.137, GSAP 3.15.0, Node 22.22.0; fonts @fontsource Inter,
  JetBrains Mono, Bangers 5.3.0), built from the hyperframes-video skill template.
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** dark editorial (background #0B0B0D, ink #F2EDE4, signal orange #FF5B2E accent, mint for valid/answer,
  rose for illegal); Inter / Inter Display / JetBrains Mono (ligatures off); per-chapter coloured light, perspective
  floor, tilted camera over one persistent glowing graph with a hopping mascot. Text on a bright chapter light uses
  accentText #FF7F55 (the outro headline). All text at least 26 px and 4.5:1 under the strict legibility gate
  (smallest measured 27.5 px, lowest contrast 4.70:1).
- **Re-render:** from the project folder, with S = the skill's scripts folder:
  1. `node $S/render_hyperframes.mjs --project . --lint` and `--check`
  2. `node $S/render_hyperframes.mjs --project . --stills lines` then `python3 $S/legibility.py --project .`
  3. `node $S/render_hyperframes.mjs --project . --workers 2 --max-minutes 100` (writes build/silent.mp4)
  4. `python3 $S/music.py --project .` then `python3 $S/mix.py --project .`
  5. `python3 $S/qa.py --project .` then `python3 $S/package.py --project .`
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The render ran with 2 workers under a shared lock on a machine shared with
  other renders, so its wall time is not representative.
