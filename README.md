# claude-video-skills-for-people-who-feel-neglected-by-claude

> **Claude video generation skills for people who feel neglected by Claude because of being from poor countries like India.**

[![skills.sh](https://skills.sh/b/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude)](https://skills.sh/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude)
[![check](https://github.com/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude/actions/workflows/check.yml/badge.svg)](https://github.com/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Eleven Claude skills (a router plus one per animation tool) that turn "make me a video explaining this" into a finished, narrated MP4: a natural voice,
music and sound design baked in, animation timed to the voice, checked frame by frame before it is delivered.
All of them run the same state machine.

## Why this exists

In October 2026 a software engineer in India asked Claude for an explainer video of a LeetCode problem. They got
interactive web pages instead of a video, three times. Then they were told a natural voice could not be baked into
the file. That was false: an offline neural voice (Kokoro) ran in the same environment the whole time. The
videos that did arrive looked far below the Claude-made animations people share online. They asked for full
effort to become the permanent default, not something you have to fight for.

These skills are that default. Each rule in them comes from something that went wrong
([lessons-learned.md](shared/references/lessons-learned.md): every mistake so far, how it was caught, the fix and
the guard that now stops it). A film follows one procedure ([film-runbook.md](shared/references/film-runbook.md)),
is held to one set of rules ([film-contract.md](shared/references/film-contract.md)) and is checked by a separate
reviewer ([reviewer-checklist.md](shared/references/reviewer-checklist.md)). The important rules are enforced by
code, not by good intentions:

- **A video is a video.** The pipeline ends in an H.264 + AAC MP4. Pages and slides are extras.
- **A natural voice is always tried.** Kokoro offline, then edge-tts, then Piper. A robotic voice, or the claim
  that something is impossible, needs a recorded limit naming at least two things that were tried.
- **The picture follows the voice.** Narration is synthesized first; every animation reads its real timing.
- **Nothing ships unchecked.** Voice sync is measured line by line, loudness to -16 LUFS, every text in the
  stills is measured (26 px and 4.5:1 contrast or the gate fails), black frames and one-frame flickers are detected,
  and someone has to look at the frames and write down what they saw.

## How a video gets made

```
  brief ──▶ script ──▶ voice ──▶ visuals ──▶ render ──▶ mix ──▶ qa ──▶ deliver
    │          │          │          │           │         │       │        │
 facts +    cap (shown) Kokoro   scenes read  segmented  music,  sync,   MP4 + captions
 verified   say (spoken) clips → timing.json, resumable, ducking, loud-  + source + bed
 code       think pauses timing  stills you   2 h cap    -16 LUFS ness,  + voice-swap
                                 look at      safe              flicker  script
```

Each arrow is a gate (`vstate.py`, in every skill's `scripts/`). State lives in `.video-state.json`, so a crashed render, a closed
laptop or a fresh session resumes exactly where it stopped: `vstate.py status` prints the next command.

For coding problems the script follows a five-part format: decode the problem and every example, brute force,
intuition through timed questions, every approach with time and space, final C++ with a dry run
([dsa-five-part-format.md](shared/references/dsa-five-part-format.md)).

## Pick a tool

Start with [`explainer-video`](skills/explainer-video): it holds the shared rules, picks a tool when you do not name
one, and hands over to the tool skill. The ten tool skills:

| Skill | Tool | Look the starter project ships with | Frames/s per render worker, measured here (1080p, CPU only, mostly with other renders running; a quiet machine is faster) |
|---|---|---|---|
| [`manim-video`](skills/manim-video) | Manim CE 0.21 (Python) | 3Blue1Brown-style math animation ("anim video"), navy with glowing paths | ~3.4 under load, 11 to 14 quiet |
| [`motion-canvas-video`](skills/motion-canvas-video) | Motion Canvas 3.17 (TS) | Warm editorial dark, precise vector and code motion | ~10 |
| [`remotion-video`](skills/remotion-video) | Remotion 4.0 (React) | Dark editorial with comic halftone accents | 4 to 6 |
| [`revideo-video`](skills/revideo-video) | Revideo 0.11 (TS) | Signal-orange editorial, headless render API | ~3 |
| [`hyperframes-video`](skills/hyperframes-video) | HyperFrames 0.8 (HTML + GSAP) | Coloured chapter lighting, tilted tabletop, block mascot | ~4 |
| [`gsap-video`](skills/gsap-video) | GSAP 3.15, one HTML page | DOM/SVG motion design, paper-plane token | ~7 |
| [`motion-video`](skills/motion-video) | GSAP 3.15 + a block library driven by `film.json` | Claude Motion-style clips: Shorts (9:16), data clips from a CSV, 16:9/1:1/4:5, with a visual editor | ~5.5 under load, 11.7 quiet |
| [`threejs-video`](skills/threejs-video) | Three.js r186 | 3D toy diorama on a desk at night | 0.6 (1.3 at 720p); 20 to 50x faster on a GPU |
| [`theatrejs-video`](skills/theatrejs-video) | Theatre.js 0.7 | 2.5D neon city diorama, keyframes you can tweak in Studio | 2 to 4 |
| [`handdrawn-js-video`](skills/handdrawn-js-video) | Canvas 2D, every frame drawn | Hand-drawn short in seven styles (see Looks) | 5 to 8 |

Speeds come from a 4-CPU sandbox that was shared with other renders, so treat them as rough; every skill has a
`--bench` step that prints the real ETA before a long render. A 6-minute film is about 10,800 frames.

Not sure? Start with `handdrawn-js-video` (fastest, most character) or `manim-video` (classic math look).

## Looks

Every kit ships its own palette (`original`, the default), and any kit can wear one of **30 themes** instead:
ten families (Pastel, Tokyo Night, Catppuccin, Rosé Pine, Nord, Gruvbox, Everforest, Kanagawa, GitHub, Ayu), each
in a light, a mid and a dark version. Ask for one by name ("in Catppuccin Mocha", "a light Nord one"), or set it
with `vstate.py set theme=<id>`. Text colours are re-solved per theme so every word still clears 4.5:1; the
list and the rules are in [themes.md](shared/references/themes.md).

The hand-drawn kit also has seven drawing styles: `kai-paper` (the default house look: paper cut-outs with every
digit in JetBrains Mono, [kai-paper-look.md](shared/references/kai-paper-look.md)), `paper`, `chalk`, `blueprint`,
`whiteboard` (the graph draws itself in marker), `papercraft-riso` (cut paper printed in halftone riso inks)
and `watercolor` (washes that bloom under a brush-pen line). Styles and themes combine.

## Install

**Claude Code**, with the [skills CLI](https://skills.sh):

```bash
npx skills add praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude --skill '*' -g -a claude-code -y
```

`--skill '*'` installs all eleven, `-g` puts them in `~/.claude/skills` and `-y` skips the prompts. To see what is
in the repo first, run `npx skills add praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude --list`.
For one skill, name it: `--skill explainer-video --skill manim-video`. To pin a release, add `@v1.1.0` to the repo name.

Or from a clone:

```bash
git clone https://github.com/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude
cd claude-video-skills-for-people-who-feel-neglected-by-claude
./install.sh                    # all eleven into ~/.claude/skills
./install.sh explainer-video gsap-video   # or just the ones you want
```

**claude.ai**: build the packages with `python3 tools/build_dist.py`, then upload `dist/<skill>.skill` in the
Skills section of settings.

Then ask in plain words: *"Make a video explaining LeetCode 787, Cheapest Flights Within K Stops, with Manim."*

Requirements: Python 3.10+ (3.12+ for Manim), ffmpeg, Node 18+ (22+ for HyperFrames), Chromium or Chrome. The first run downloads
the Kokoro voice model (~330 MB). Everything else installs per project. Where pip refuses to install (Homebrew's
or Debian/Ubuntu's Python), or the Python is too new for Kokoro (it needs 3.10 to 3.13), the scripts make their
own environment in `~/.cache/video-skills/venv` from a Python that fits and use it from then on.

## What you get back

```
deliver/
  <slug>.mp4            the film, voice + music + effects baked in
  captions.srt          subtitles from the script
  timeline.json         every line's time, caption and spoken text
  contact-sheet.png     36 frames across the film
  NOTES.md              tool versions, voice, style, limits, how to re-render
  bed.m4a               music + effects without the voice
  edge_voice_swap.py    re-voice on a laptop with any Microsoft neural voice (e.g. en-IN-NeerjaNeural)
  source/               the whole project, re-renderable
```

## How the skills were tested

- Each of the first nine tool skills made its own starter film end to end (the five-part format cut to about a
  minute), and every one passed QA: H.264/AAC 1080p30, duration matching the voice timeline, -16 LUFS,
  every line's voice where the timeline says, no black, frozen or flickering frames.
- Then two skills were handed to fresh sessions with nothing but the skill folder and a problem they had never
  seen: `gsap-video` on LeetCode 739 (Daily Temperatures, a 3.5 min film, about 50 min of work) and
  `manim-video` on LeetCode 70 (Climbing Stairs, a 4 min film, about 60 min). Both passed QA. Both had to build
  a subject the kit lacked (an array with a stack; a staircase), and their reports drove the fixes in the
  history: the GSAP kit now ships the array and stack subject, and the Manim kit's graph reset bug and array
  scaling bug are fixed.
- `motion-video` came later; its two films are in [`films/motion/`](films/motion).
- Every pull request and every push to `main` runs the checks in [`.github/workflows/check.yml`](.github/workflows/check.yml): shared copies in sync,
  scripts compile, the regression tests in `tools/selftest.py`, the research-tool tests and a package build.

## Repository layout

```
shared/scripts/       the pipeline every skill uses (state machine, voice, music, mix, QA, packaging, capture)
shared/references/    quality bar, five-part DSA format, script format, state machine, voice, environment, lessons
skills/explainer-video/  the router: shared rules, tool choice, hand-over
skills/<tool>-video/  one skill each: SKILL.md, tool.json, scripts/, references/<tool>-guide.md, assets/template/
examples/             LC 787 brief + script (full film and a 62-second smoke-test cut), synced into assets/examples/
tools/                SKILL template, builder brief, sync_shared.py, build_dist.py, selftest.py (CI regression tests)
audit/                evidence from the 2026-10-07 quality and security audit (findings, report, receipts)
films/                the sample films in Git LFS, with their sources and notes (films/README.md lists them)
```

`shared/` is the source of truth. Each skill carries a copy so it can be installed on its own; run
`python3 tools/sync_shared.py` after editing `shared/` (`--check` fails if a copy is stale). To add a tool, follow
[tools/AGENT_BRIEF.md](tools/AGENT_BRIEF.md).

## Releases, contributing, security

Releases are listed in [CHANGELOG.md](CHANGELOG.md). To report a bug or add a tool, read
[CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem privately, read [SECURITY.md](SECURITY.md).

## License

MIT for this repository. The animation tools keep their own licenses. Remotion is free for individuals, non-profits and
companies of up to 3 employees; larger for-profit companies need a company license (checked 2026-10-07 in
Remotion's LICENSE.md). GSAP is free under its own standard license. Kokoro-82M is Apache-2.0. The recorded sound
effects in every skill's `assets/sfx/` are CC0 1.0 (OpenGameArt and Kenney; sources in `shared/assets/sfx/SOUNDS.md`),
so films need no credit line for them.