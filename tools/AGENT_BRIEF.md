# Adding a tool skill (brief for whoever builds one)

This repo has one skill per animation tool. All of them share the pipeline in `shared/` (state machine, voice,
music, mix, QA, packaging, page capture). A tool skill adds only what is specific to its tool: a starter
project, a render script, a guide, and its SKILL.md. This file is the brief for building one, human or agent.

Read first: `shared/references/quality-bar.md`, `dsa-five-part-format.md`, `script-format.md`,
`state-machine.md`, `themes.md`, `voice-and-audio.md`, `environment.md`, `lessons-learned.md`, and
`tools/SKILL_TEMPLATE.md`.

## What a tool skill contains

```
skills/<tool>-video/
  SKILL.md                    from tools/SKILL_TEMPLATE.md; fill every {{...}}
  tool.json                   {"tool": "<id>", "versions": {...}, "hints": {"visuals": "...", "render": "..."}}
  scripts/                    shared scripts (synced, do not edit here) + this tool's own scripts
  references/<tool>-guide.md  the tool guide (below)
  references/*.md             shared references (synced)
  assets/template/            the starter project, copied to <project>/source/
  assets/examples/            synced from examples/
```

`tool.json` hints replace the generic `visuals` and `render` hints that `vstate.py status` prints, so a resumed
session sees this tool's exact commands. Use `{S}` for the scripts folder and `{SKILL}` for the skill folder.

## The starter project (assets/template/)

It is the single biggest lever on quality: whoever uses the skill copies it and replaces the scenes, so
whatever it does well, every future film does well. It must:

1. Read the timing file that `voice.py --emit` writes (pick one path inside the template, e.g. `src/timing.ts`,
   `timing.js`, `timing.json`), and key every animation to line ids (`L.p3.voiceAt`), never to hard-coded seconds.
   If the template needs a timing file to run, ship one generated from `examples/mini/script.json` at that same
   path; `voice.py` overwrites it.
2. Total length = `TIMING.total`, exactly (the render gate allows the larger of 1 s and 1%).
3. Provide a small kit of reusable pieces, each a function/component with a clear signature:
   - title card and chapter card / lower third ("01 · THE PROBLEM")
   - caption band (bottom 180 px; shows the current line's `cap`, wraps to two lines)
   - persistent subject: a directed weighted graph (nodes, edges with weights and arrowheads, highlight, a token
     that travels a path, edge "fires" pulse), with layout from data
   - input decoder: raw input text (e.g. `flights = [[0,1,100],...]`) whose entries fly into the subject
   - question card with a countdown ring for `think` seconds
   - code panel: monospace, ligatures off, syntax colours, active-line highlight, chunked reveal
   - table / array row for DP state and dry runs, filling cell by cell
   - complexity ladder (rungs with O(...) labels, the pick marked)
   - callout burst (comic "700!" / "POP!") and a camera (push in / pull out / drift)
   - style tokens (palette, fonts, sizes) in one file
   - a theme file the tokens read (`shared/references/themes.md`): the template ships a stub that means
     `original` (the kit's own palette, pixel for pixel), and `theme.py emit <id> --format <fmt> --out <that file>`
     recolours the whole film; the guide gets a "Themes" section mapping theme tokens to kit roles
4. Implement `examples/mini/script.json` end to end with those pieces (all 14 line ids), as the demo scenes. Keep
   scenes separate from the kit so a new film replaces only the scenes.
5. Load fonts locally (`@fontsource/*` or system Inter); wait for them before the first frame. Every text is
   at least 26 px with 4.5:1 contrast on whatever it sits on, in the original palette and on every theme
   (`legibility.py` measures the stills and the visuals gate needs 0 failing). Chapter cards clear the subject
   before they cover it (quality-bar.md, item 7).
6. Pin exact versions in package.json / requirements.txt and commit the lockfile, so `npm ci` works. A page
   template rendered by `capture.mjs` pins `playwright-core` itself; do not rely on a global install. Do not
   commit node_modules or renders.
7. Look like it belongs next to the reference films (quality-bar.md), and fix whatever its own contact sheet shows
   is weak before shipping it.

## The render script (scripts/)

- Writes `build/silent.mp4` (H.264, yuv420p, planned size and fps), length = `TIMING.total`.
- Resumable: split into segments (time ranges, frame ranges, or scenes), record them in
  `build/segments/manifest.json` as `{"segments": [{"from":..,"to":..,"done": true|false, ...}], ...}`, skip done
  ones on re-run, concat at the end. The render gate refuses a manifest with unfinished segments.
- Has a budget (`--max-minutes`, default 100) and exits cleanly when it runs out, so a 2-hour job cap never
  loses work. Prints an ETA. Supports a benchmark (`--bench`) and stills (`--stills chapters|lines|t1,t2`).
- Page-based tools (GSAP, hand-drawn canvas, Three.js, Theatre.js, and any tool whose output is a web page)
  should implement the page contract and use `shared/scripts/capture.mjs` instead of writing a new capturer.
- Tools with their own renderer (Manim, Remotion, Revideo, Motion Canvas, HyperFrames) wrap it: ranges per
  segment, the given browser paths, then concat.

## The guide (references/<tool>-guide.md)

Under ~400 lines, with a table of contents. Sections: Setup (exact commands, pinned versions, environment
variables, browser paths, install time); Project anatomy (each template file and what to edit); Timing API
(how scenes read TIMING; helpers); Kit catalogue (every component, its props, a one-line example); Recipes (the
patterns DSA films need: decode an input, trace a route, reject an illegal route, a think countdown, a DP row
update, code walkthrough synced to lines, camera moves); Rendering (bench, full render, resume, stills, speed
measured here); Gotchas (each with the symptom and the fix); Laptop differences.

## The smoke test

Run `examples/mini/script.json` through all eight phases in a scratch project, exactly as SKILL.md tells a user
to, and record wall-clock time per phase. To skip voice synthesis, copy an already-voiced cache into
`<project>/voice/lines/` (clips are keyed by text and voice). The mini film is about 62 s, so set
`vstate.py set min_minutes=0.5`. Run it once more with a light and a dark theme (`vstate.py set theme=<id>`)
and keep `legibility.py` at 0 failing on both. Open the contact sheet and stills and judge them against quality-bar.md; if they
would not sit next to the reference films, improve the kit and render again.
