# lc787-mini-mc: how this video was made

- **Tool:** motion-canvas (versions: @motion-canvas/core and 2d 3.17.2, Vite 5.4.21, Node 22.22.0, headless Chromium via the shared capture.mjs, ffmpeg 6.1.1, Kokoro TTS)
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** Dark editorial: near-black ground #0B0B0D with static grain and a soft vignette, signal orange #FF5B2E for the active element, mint #7BE3B5 for valid/answer; Inter for text, Bangers only for the chapter numbers and comic words, JetBrains Mono (ligatures off) for code and numbers. Chapter cards: an opaque deep burnt-orange band (#B23A12 to #9A2F0E to #7C230A) with the title and number in #FFF4EC (title 5.9:1 or more against the band); the card enters only after the previous chapter has cleared (the graph fades out at the chapter's last word and returns after the band leaves). Persistent subject: the 4-city flight graph, which zooms, moves to a thumbnail and carries every chapter. Sizes: captions 40 px, labels 30 px, edge weight pills 40 px, code 30 px, nothing under 26 px; dimmed text at least 4.5:1.
- **Re-render:** (exact commands, in order)
  1. `python3 $S/mc.py stills --project .` then `python3 $S/legibility.py --project .` (0 failing)
  2. `python3 $S/mc.py render --project . --max-minutes 100 --workers 2` (exit 3 = run again)
  3. `python3 $S/music.py --project .` then `python3 $S/mix.py --project .`
  4. `python3 $S/qa.py --project .`
  5. `python3 $S/package.py --project .`
  (`$S` = the motion-canvas-video skill's scripts folder; `vstate.py advance` after each phase.)
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. QA warns the film is 1.04 min against a 2-8 min target: this is the skill's one-minute starter film by design.
