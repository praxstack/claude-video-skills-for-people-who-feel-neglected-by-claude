# lc787-mini-manim: how this video was made

- **Tool:** manim (versions: Manim Community 0.21.0 with the Cairo renderer, ManimPango 0.7.0, pycairo 1.29.2, Pygments 2.21.0, numpy 2.5.3, Python 3.13.16, ffmpeg 6.1.1; fonts Inter / Inter Display and DejaVu Sans Mono)
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps.
- **Style:** the skill's starter look: a dark navy painted backdrop with a dot grid; INK and MUTED (#9DA7C8) text; AMBER for active, CYAN for start and reads, CORAL for cost and illegal, MINT for done. Inter for text and DejaVu Sans Mono for code and numbers. The kit's text sizes are a 32 px floor for labels and 30 px for code. One persistent subject, the 4-city flight graph (WGraph), appears in every chapter. Each chapter opens with a chapter card that collapses into the corner tag.
- **Re-render:** (from this folder)
  1. `python3 $S/render_manim.py --project . --draft --workers 2 --stills lines --from-draft`
  2. `python3 $S/render_manim.py --project . --stills chapters --workers 2`
  3. `python3 $S/legibility.py --project .`
  4. `python3 $S/render_manim.py --project . --workers 2 --max-minutes 100 > build/render.log 2>&1` (exit 3: run it again)
  5. `python3 $S/music.py --project .`, then `python3 $S/mix.py --project .`, then `python3 $S/qa.py --project .`, then `python3 $S/package.py --project .`
  Here `S` is the manim-video skill's `scripts/` folder.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The film is 1.04 min long. It is the starter's mini demo, so it is shorter than the 2-8 min target (QA warning).
