# Sample films

Films made with the skills in this repo, with the music beds and contact sheets that came with them: 36 MP4s, 8 music beds and 24 contact sheets or posters, about 1.5 GB. They are stored with Git LFS.

A clone or a skills install skips them, because `.lfsconfig` excludes `films/**`. Each file is then a small pointer. To get the ones you want (install [git-lfs](https://git-lfs.com) first):

```sh
git lfs pull --include="films/manim/**" --exclude=""          # one folder
git lfs pull --include="films/**/*.mp4" --exclude=""          # every film, about 1.4 GB
```

The empty `--exclude` overrides `.lfsconfig`. To add a film, run `git lfs install` once first: without it, git ignores `.gitattributes` and commits the raw file into history. Narration clips (`.wav`) are not stored: each film has its voice baked in, and its `NOTES.md` says how to rebuild everything.

## LC 787 bake-off: one full film per tool

The same problem (LeetCode 787, Cheapest Flights Within K Stops) explained start to finish by each tool. Each folder also holds the film's source, `NOTES.md` (tools, voice, how to re-render) and timeline, and every folder but `gsap/` and `js-animation/` has captions (`captions.srt`).

| Film | Tool | Length | Resolution | Size |
|---|---|---|---|---|
| [`manim/lc787-manim.mp4`](manim/lc787-manim.mp4) | Manim | 6:19 | 1920x1080 | 34 MB |
| [`remotion/cheapest-flights-remotion.mp4`](remotion/cheapest-flights-remotion.mp4) | Remotion | 7:24 | 1920x1080 | 49 MB |
| [`gsap/cheapest-flights-gsap.mp4`](gsap/cheapest-flights-gsap.mp4) | GSAP | 5:59 | 1920x1080 | 46 MB |
| [`js-animation/pip-cheapest-flights.mp4`](js-animation/pip-cheapest-flights.mp4) | Plain JavaScript + Canvas 2D | 5:50 | 1920x1080 | 91 MB |
| [`threejs/cheapest-flights-threejs.mp4`](threejs/cheapest-flights-threejs.mp4) | Three.js + Theatre.js | 5:27 | 1920x1080 | 125 MB |
| [`hyperframes/lc787-hyperframes.mp4`](hyperframes/lc787-hyperframes.mp4) | HyperFrames | 5:00 | 1920x1080 | 74 MB |
| [`revideo/lc787-revideo.mp4`](revideo/lc787-revideo.mp4) | Revideo | 4:58 | 1920x1080 | 16 MB |
| [`motion-canvas/cheapest-flights-motion-canvas.mp4`](motion-canvas/cheapest-flights-motion-canvas.mp4) | Motion Canvas | 3:52 | 1920x1080 | 9 MB |

Every folder except `manim/` also has a contact sheet (`contact-sheet.png`). Most have the music bed without the voice (`music.m4a`, `bed.m4a` or `audio/bed.m4a`), which the folder's voice-swap script mixes under a new voice; `manim/` and `motion-canvas/` have no bed, so their swap scripts write the new voice alone. `hyperframes/` adds `poster.png`.

## Short films (motion-video)

| Film | What | Length | Resolution | Size |
|---|---|---|---|---|
| [`motion/kai-mori-lc787-short/lc787-short.mp4`](motion/kai-mori-lc787-short/lc787-short.mp4) | LC 787 as a vertical short | 0:51 | 1080x1920 | 14 MB |
| [`motion/skills-by-numbers/skills-by-numbers.mp4`](motion/skills-by-numbers/skills-by-numbers.mp4) | This repo in numbers: render speeds, QA gates, themes | 0:49 | 1920x1080 | 13 MB |

## The LC 787 short cut in every renderer (`v2/`)

The one-minute LC 787 smoke test (brief and script in `examples/mini/`), rendered by each renderer so they can be compared side by side. These have no source folder of their own.

| Film | Renderer | Length | Resolution | Size |
|---|---|---|---|---|
| [`v2/lc787-mini-gsap.mp4`](v2/lc787-mini-gsap.mp4) | GSAP | 1:11 | 1920x1080 | 29 MB |
| [`v2/lc787-mini-handdrawn.mp4`](v2/lc787-mini-handdrawn.mp4) | Hand-drawn JS | 1:11 | 1920x1080 | 34 MB |
| [`v2/lc787-mini-hyperframes.mp4`](v2/lc787-mini-hyperframes.mp4) | HyperFrames | 1:11 | 1920x1080 | 104 MB |
| [`v2/lc787-mini-manim.mp4`](v2/lc787-mini-manim.mp4) | Manim | 1:11 | 1920x1080 | 25 MB |
| [`v2/lc787-mini-mc.mp4`](v2/lc787-mini-mc.mp4) | Motion Canvas | 1:11 | 1920x1080 | 24 MB |
| [`v2/lc787-mini-remotion.mp4`](v2/lc787-mini-remotion.mp4) | Remotion | 1:11 | 1920x1080 | 27 MB |
| [`v2/lc787-mini-revideo.mp4`](v2/lc787-mini-revideo.mp4) | Revideo | 1:11 | 1920x1080 | 26 MB |
| [`v2/lc787-mini-theatre.mp4`](v2/lc787-mini-theatre.mp4) | Theatre.js | 1:11 | 1920x1080 | 59 MB |
| [`v2/lc787-mini-theatre-3d.mp4`](v2/lc787-mini-theatre-3d.mp4) | Theatre.js, 3D | 1:11 | 1920x1080 | 16 MB |
| [`v2/lc787-mini-threejs.mp4`](v2/lc787-mini-threejs.mp4) | Three.js | 1:11 | 1920x1080 | 37 MB |

## Themes (`themes/`)

A 62-second cut of the same smoke test in nine of the repo's themes (`shared/references/themes.md`), one per tool. Each has a contact sheet beside it (`*-sheet.png`).

| Film | Tool and theme | Length | Resolution | Size |
|---|---|---|---|---|
| [`themes/gsap-catppuccin-latte.mp4`](themes/gsap-catppuccin-latte.mp4) | GSAP, Catppuccin Latte | 1:02 | 1920x1080 | 18 MB |
| [`themes/handdrawn-catppuccin-mocha.mp4`](themes/handdrawn-catppuccin-mocha.mp4) | Hand-drawn JS, Catppuccin Mocha | 1:02 | 1920x1080 | 26 MB |
| [`themes/hyperframes-rosepine-dawn.mp4`](themes/hyperframes-rosepine-dawn.mp4) | HyperFrames, Rosé Pine Dawn | 1:02 | 1920x1080 | 67 MB |
| [`themes/manim-pastel-cream.mp4`](themes/manim-pastel-cream.mp4) | Manim, Pastel Cream | 1:02 | 1920x1080 | 12 MB |
| [`themes/motion-canvas-tokyonight-day.mp4`](themes/motion-canvas-tokyonight-day.mp4) | Motion Canvas, Tokyo Night Day | 1:02 | 1920x1080 | 20 MB |
| [`themes/remotion-nord-snow.mp4`](themes/remotion-nord-snow.mp4) | Remotion, Nord Snow | 1:02 | 1920x1080 | 29 MB |
| [`themes/revideo-everforest-light.mp4`](themes/revideo-everforest-light.mp4) | Revideo, Everforest Light | 1:02 | 1920x1080 | 21 MB |
| [`themes/theatrejs-kanagawa-lotus.mp4`](themes/theatrejs-kanagawa-lotus.mp4) | Theatre.js, Kanagawa Lotus | 1:02 | 1920x1080 | 39 MB |
| [`themes/threejs-github-light.mp4`](themes/threejs-github-light.mp4) | Three.js, GitHub Light | 1:02 | 1920x1080 | 29 MB |

## Hand-drawn styles (`styles/`)

That 62-second cut in three of the hand-drawn skill's styles (`skills/handdrawn-js-video`). Each has a contact sheet beside it.

| Film | Style | Length | Resolution | Size |
|---|---|---|---|---|
| [`styles/handdrawn-papercraft-riso.mp4`](styles/handdrawn-papercraft-riso.mp4) | papercraft-riso | 1:02 | 1920x1080 | 53 MB |
| [`styles/handdrawn-watercolor.mp4`](styles/handdrawn-watercolor.mp4) | watercolor | 1:02 | 1920x1080 | 31 MB |
| [`styles/handdrawn-whiteboard.mp4`](styles/handdrawn-whiteboard.mp4) | whiteboard | 1:02 | 1920x1080 | 22 MB |

## Skill tests (`skill-tests/`)

The two films that fresh sessions made with nothing but a skill folder and a problem they had never seen (see "How the skills were tested" in the top-level README). Each has a contact sheet beside it.

| Film | Skill and problem | Length | Resolution | Size |
|---|---|---|---|---|
| [`skill-tests/gsap-lc739-daily-temperatures.mp4`](skill-tests/gsap-lc739-daily-temperatures.mp4) | gsap-video, LeetCode 739 Daily Temperatures | 3:30 | 1920x1080 | 77 MB |
| [`skill-tests/manim-lc70-climbing-stairs.mp4`](skill-tests/manim-lc70-climbing-stairs.mp4) | manim-video, LeetCode 70 Climbing Stairs | 3:57 | 1920x1080 | 75 MB |

## The first LC 787 explainers (silent)

Two early films with no voice track. `NOTES.md` in this folder explains them, and `add_voice.py` / `add_voice_full.py` add an edge-tts voice.

| Film | What | Length | Resolution | Size |
|---|---|---|---|---|
| [`cheapest-flights-explainer.mp4`](cheapest-flights-explainer.mp4) | `cheapest-flights-explainer.html` played through, 16 scenes | 1:59 | 1280x720 | 3 MB |
| [`cheapest-flights-full.mp4`](cheapest-flights-full.mp4) | The five-chapter film whose timeline is `full-timeline.json` | 4:38 | 1280x720 | 3 MB |
