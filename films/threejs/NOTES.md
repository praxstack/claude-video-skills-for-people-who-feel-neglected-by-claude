# LC 787 explainer, Three.js + Theatre.js variant

- **Tools:** Three.js 0.186 (scene, shadows, bloom), Theatre.js core 0.7.2 (camera keyframes in `src/theatre-state.json`, played by seeking `sheet.sequence.position` each frame), headless Chromium + SwiftShader for frame-by-frame capture, ffmpeg (H.264 1080p30). Voice: Kokoro-82M `af_heart`, offline. Music: synthesized in `tools/mix.py`, no samples.
- **Style:** a floating toy island at sunset. Four cities are lit toy towns, flights are glowing arcs with prices, and a little plane flies every route. Panels for the inputs, tables, C++ and dry run are drawn over the 3D.
- **Re-render:** `npm install`, then `npm run build` (timeline + Theatre state + bundle), `npm run still -- s23:0.5` for a single frame, `npm run render` for the MP4, `npm run mix`, then `sh tools/finish.sh <outdir>`. On a laptop set `CHROME=/path/to/chrome GPU=1` and it renders far faster than here.
- **Edit the film:** narration in `src/script.json` (regenerate voice with `npm run tts`), camera shots in `src/shots.mjs`, beats and colours in `src/director.js`, panels in `src/hud.js`.
- **Limits here:** no GPU, so 1080p renders at about 1.25 frames/s (5.5 min took about 2 h 15 min in two halves). Edge TTS is blocked, so `add_voice_edge.py` swaps in an Edge voice on your laptop.
