# Loose files: two LC 787 (Cheapest Flights Within K Stops) explainers without a folder of their own

- `cheapest-flights-explainer.html`: an interactive page of 16 scenes in one file (its fonts come from Google Fonts). It autoplays with captions; the Voice button narrates through the browser's speech synthesis. Open it in a browser; there is no build step.
- `captions.json`: that page's 16 scene captions, the same text as the `cap` fields in the page.
- `add_voice.py`: adds an edge-tts voice to `cheapest-flights-explainer.mp4`, which it treats as this page played through: it assumes the page's scene timing (each scene lasts max(4.5 s, 55 ms per caption character)) and holds a scene's last frame until its line is said. Writes `cheapest-flights-explainer-voiced.mp4`.
- `full-timeline.json`: the 20 narration lines (start, dur, chapter, text) of `cheapest-flights-full.mp4`, a 4:38 film in five chapters.
- `add_voice_full.py`: adds an edge-tts voice to `cheapest-flights-full.mp4` from `full-timeline.json`. Writes `cheapest-flights-full-voiced.mp4`.
- The scene source of `cheapest-flights-full.mp4` is not in this repo: only its timeline and voice script are. Both MP4s are here, silent, in Git LFS (see `README.md` in this folder for how to fetch them).
- **Re-voice** (on a laptop: `pip install edge-tts`, ffmpeg on PATH), in a folder holding the MP4 and its JSON: `python add_voice.py [voice]` or `python add_voice_full.py [voice]`. The default voice is `en-US-AriaNeural`; for example `python add_voice_full.py en-IN-NeerjaNeural`.
