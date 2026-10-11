# Motion Canvas variant: Cheapest Flights Within K Stops (LC 787)

- **Tool:** Motion Canvas 3.17.2 (`@motion-canvas/core`, `2d`, `ui`, `vite-plugin`, `ffmpeg` exporter) on Vite 5. One scene, `source/src/scenes/main.tsx`; the Example 1 graph stays on screen the whole film and moves between chapters.
- **Style:** dark editorial code-and-diagram look. Space Grotesk titles, Inter captions, JetBrains Mono code. Animated C++ with Lezer highlighting, where the highlighted line drives the graph edges and the dist/next arrays.
- **Voice:** baked in. Kokoro-82M (voice af_heart) ran offline here; edge-tts is blocked in this sandbox. Every beat starts on its narration line (`source/src/timing.ts`). `swap_voice_edge_tts.py` swaps in an edge-tts voice on your laptop if you want one.
- **Re-render:** `cd source && npm i && cp ../narration.wav src/ && npx vite`, open http://localhost:9000, Video Settings, Render (or `node render-headless.mjs` with Playwright). To regenerate the voice: `python voice/gen.py <kokoro-model-dir> . af_heart`.
- **What failed:** npm stalled on vite 7 (Motion Canvas needs vite 4 or 5), fixed by pinning. Motion Canvas has no CLI renderer, so the editor's Render button is driven headlessly with Playwright.
