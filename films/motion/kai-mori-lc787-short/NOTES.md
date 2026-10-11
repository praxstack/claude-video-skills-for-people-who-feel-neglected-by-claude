# lc787-short: how this video was made

- **Tool:** motion-video (GSAP 3.15.0, Inter 4.1.1, Fraunces 5.3.0, JetBrains Mono 5.3.0, playwright-core 1.56.1, Node 22).
- **Voice:** kokoro `af_heart` at speed 1.05, baked into the MP4.
- **Length:** 0.9 min, 1080x1920 at 30 fps.
- **Style:** theme `original`, motion "night" look: dark ground, coral accent, Fraunces headlines, Inter body. Persistent subject: the four-city flight map (LC 787 example 1, k = 1), which stays on screen from the map line to the answer.
- **Facts:** the C++ Bellman-Ford solution in brief.md was compiled and run: k = 1 gives 700, k = 2 gives 400.
- **Re-render:** `python3 /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/voice.py --project . --emit source/timing.js`, `node /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/motion_check.mjs --page source/index.html`, `node /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/capture.mjs --page source/index.html --width 1080 --height 1920 --out build/silent.mp4 --prime 0.25 --workers 2`, `python3 /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/music.py --project .`, `python3 /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/mix.py --project .`, `python3 /home/claude/claude-video-skills-for-people-who-feel-neglected-by-claude/skills/motion-video/scripts/qa.py --project .`.
- **Edit:** open source/editor.html (serve the project folder) to change any word, number or colour, then lint, re-shoot and re-render.
- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).
- **Limits:** none hit; nothing was cut.
