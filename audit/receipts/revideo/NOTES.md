# lc787-mini-revideo: how this video was made

- **Tool:** revideo (versions: @revideo/core, 2d, renderer, ffmpeg, ui and vite-plugin 0.11.0; TypeScript 5.9.3; Node 22.22.0; ffmpeg 6.1.1; headless Chromium from /opt/pw-browsers).
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 1.0 min, 1920x1080 at 30 fps. (A pipeline smoke test: the brief asked for about 70 s, so qa.py's 2-8 min length note is expected.)
- **Style:** dark editorial. Background #0B0B0D with static grain, a vignette and a warm light pool; ink #F2EDE4, secondary text #B3ADA2; accent orange #FF5B2E (orange text #FF8A5C), mint #7BE3B5 for valid/answer, rose #FF4F6E for illegal. Inter Display for titles, Inter for captions, JetBrains Mono (ligatures off) for code and numbers. The persistent subject is the Example 1 flight map (4 cities, 5 priced arrows). It stays on screen, shrinks to a corner for the approaches and code chapters, and lights up as routes are flown and the dist/next rows change. Music: music.py "calm" bed with effects, ducked under the voice.
- **Text sizes:** nothing under 28 px (HUD and labels 30, tags and chips 32, code 30 on 37 px lines, captions 40, headlines 64-132). legibility.py on the 20 review stills: 0 of 249 texts failing, lowest contrast 5.65:1.
- **Re-render:** (from the project folder, S = the skill's scripts folder)
  1. `(cd source && npx tsc --noEmit -p .)`
  2. `node $S/render_revideo.mjs --project . --stills lines --workers 2` and `--stills chapters`, then `python3 $S/legibility.py --project .`
  3. `node $S/render_revideo.mjs --project . --workers 2 --max-minutes 100 > build/render.log 2>&1` (exit 3 = budget reached: run it again)
  4. `python3 $S/music.py --project .` then `python3 $S/mix.py --project .`
  5. `python3 $S/qa.py --project .` then `python3 $S/package.py --project .`
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut. The shared machine was heavily loaded, and a few review stills stalled; the render script's watchdog killed them and they were re-shot. The final render was not affected.
