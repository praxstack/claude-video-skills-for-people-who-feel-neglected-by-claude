# LC 787 explainer, Remotion version

- **Tool:** Remotion 4.0.533 (React), rendered at 1920x1080, 30 fps, H.264/yuv420p, 7:24. Voice: Kokoro-82M `af_heart`, generated offline here. Music: a soft synthesized pad and arpeggio that ducks under the voice.
- **Style:** dark product-style motion graphics. Spring-animated cards, Inter / Instrument Serif / JetBrains Mono, and one persistent flight map that moves between scenes. Captions are burned in.
- **Re-render** (from `source/`): `npm i remotion @remotion/cli @remotion/renderer @remotion/bundler react react-dom @fontsource/inter @fontsource/instrument-serif @fontsource/jetbrains-mono`, then `node export-beats.mjs` (writes `voice/beats.json` from `src/script.ts`; Node 22.18 or later), `python3 voice/gen.py <kokoro-dir>` (writes `public/vo/*.wav` and `src/durations.json`; scene timing follows the measured voice lengths), then `npx remotion render src/index.ts LC787 out/video.mp4`, `node export-timeline.mjs`, `python3 mix.py`, and mux `out/soundtrack.wav` onto the video with ffmpeg.
- **Other voice:** `python add_voice_edge.py en-IN-NeerjaNeural` (laptop only, since edge-tts is blocked in the cloud sandbox). It rebuilds the narration from `timeline.json` over `music.m4a`.
- **Limits:** edge-tts and Google Fonts are blocked here, so the voice is Kokoro and the fonts are bundled from npm. Nothing else failed.
