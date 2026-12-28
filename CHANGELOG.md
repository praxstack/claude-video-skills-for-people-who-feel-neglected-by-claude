# Changelog

Releases of the video skills. Versions follow [semantic versioning](https://semver.org): a change that breaks a
project made with an older release (the `.video-state.json` format, the `vstate.py` commands, a kit's scene API)
bumps the major number.

## 1.1.0 (2026-12-28)

The checks run by themselves now. A film project started before this release still finishes as it did: the new
checks only warn there, or do not run.

- **The research tools run by themselves.** The script gate runs `numcheck`, `intuition_lint` and `factsheet`; the visuals
  gate reads `cost-log.json` with `filmcost` before the full render. They block projects started from this release on (a film
  over its cost target is only a warning). In a project started earlier they are warnings, so updating does not send a
  finished phase back.
- `vstate.py init` stamps the film contract's version (3) on the project and starts `cost-log.json`.
- The research tools read units and currency, `1 000` and `1,00,000`, ranges and prose before an equation, and more term
  forms. They refuse blank reasons, quotes that are only a number, and cost logs with malformed readings.
- `filmcost.py` exits 2, not 1, when it finds no log.
- **More of the film contract is checked by the gates**, for projects started from this release on (a warning in older
  ones). Script: sentences of 6 to 19 words (English only), caption punctuation, no motion twice in a chapter; `len_ok` or
  `punct_ok` with a reason excuses a line. Before the full render: both reviews with a verdict, and the owner's yes to a pilot. QA: a waiver is refused on a check that applies to the
  film (a flash or a black stretch needs a line `Allow: flash` or `Allow: black` in the brief). Deliver: `captions.vtt`,
  both reviews, `cost-log.json` and the contract version, and, when no transcript could check the voice, the owner's yes
  to the lines with numbers or code (`approve speech`).
- New commands: `vstate.py pilot`, `approve pilot|speech` and `waive pilot|review-p1|review-p2`.
- `stills.py --at chapter-starts` and `capture.mjs --stills chapter-starts` take a still where each chapter's voice starts.
- `say` may hold "…" and the dot inside a name, as in Jean·Paul.
- **Layout lint for the hand-drawn kit** (`capture.mjs --layout layout.json`): text cut off by the frame, lines through text,
  a half frame empty for 8 s, and a punchline (`punch` in `script.json`) that is not the largest text. The visuals gate wants it.
  Letters inside cards, tags and stamps count too. `tools/layout_film.py` runs it on the kit's own scenes in CI.
- Hand-drawn kit: the code card's pointer no longer touches the line number, and the ring on a note clears its words.
- **QA hears the finished film.** Every line is transcribed again from the final mix (`mix-speech`), a chapter card still up
  over the voice fails (`chapter-card`), a chapter that starts on an empty frame fails, and the true peak limit is -1 dBTP.
  Projects started earlier keep the old limits.
- Captions check: reads the caption band when only a title was found there, joins a caption OCR broke into many pieces, and
  no longer takes a title on the caption's row for the caption.
- `tools/golden.py` checks in CI that the approved examples pass the script gate and that planted mistakes fail it.

## 1.0.0 (2026-12-27)

First public release.

- **Eleven skills.** `explainer-video` routes a request and holds the shared rules. Ten tool skills make the film:
  `manim-video`, `motion-canvas-video`, `remotion-video`, `revideo-video`, `hyperframes-video`, `gsap-video`,
  `motion-video`, `threejs-video`, `theatrejs-video` and `handdrawn-js-video`.
- **One state machine.** Every skill runs `vstate.py` through eight gated phases (brief, script, voice, visuals,
  render, mix, QA, deliver). State is saved in `.video-state.json`, so an interrupted film resumes where it stopped.
- **Voice.** Kokoro offline first, then edge-tts, then Piper. The picture is timed to the synthesized voice.
- **Sound.** Music, ducking and seven recorded CC0 sound effects, each placed on its on-screen event, mixed to -16 LUFS.
- **Checks.** Voice sync per line, loudness, text size and 4.5:1 contrast on stills, black frames and flicker, and
  captions against the spoken words.
- **Looks.** 30 colour themes for every kit and seven hand-drawn styles; `kai-paper` is the default style.
- **Film contract.** Intuition before the term, numbers read aloud correctly, one idea per film
  ([film-contract.md](shared/references/film-contract.md)).
- **Research tools** to run before a render: `numcheck`, `intuition_lint`, `factsheet` and `filmcost`.
- **Sample films** in Git LFS under [`films/`](films), with sources and notes.
