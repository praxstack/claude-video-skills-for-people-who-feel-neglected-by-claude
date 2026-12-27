# Film contract (version 3, 27 Dec 2026)

The rules every film is made and reviewed against: the owner's stated rules (C1 to C32, numbered as they were
collected, and C36 on, added later) plus rules that came from reviews (C33 to C35). Each says where it is checked. **Gate** means a script blocks
the step; **P1** and **P2** are the independent reviewer's two passes (`reviewer-checklist.md`): P1 on the brief and
script before scenes are built, P2 on the stills before the full render. **Owner** means only the owner can judge it, on
the pilot. Why each rule exists: `lessons-learned.md` (row ids in brackets).

A film records the contract version it was made under: `vstate.py init` stamps it on the project and in
`cost-log.json`. A rule the owner adds applies from the next film; earlier films are re-checked only if the owner asks.
The gates follow the same rule: a check added in a version blocks films started under it and only warns on older ones.

Version 3 changes no rule. It turns more of them into gates.

## First priority

C36 comes before every other rule. When rules pull against each other (length, pace, coverage), C36 wins.

| Rule | Checked |
|---|---|
| C36. Intuition first, always. A worked everyday example builds every concept before its name. The learner watches the idea work, then the term is taped onto the part they already understand. No nomenclature, notation or jargon before that, so anyone can follow it. The reference is the dl-01 remake (one neuron as a picnic decision: weigh, add, squash; terms only in its last chapter). The owner (19 Oct 2026): "the best one I've seen ... this should be kept as the highest priority". [L06, L70] | gate `brief` (Picture first), gate `script` (no listed term before its naming chapter: `intuition_lint.py`); P1 (first term line, every term); P2; owner |
| C37. Every film ships with every check passed: every spoken line heard as written (speechcheck), no text on screen too small or too faint, -16 LUFS, QA passed, and every caption read on screen. A waiver is only for a check that cannot apply to the film (a film drawn without captions, captions in letters the OCR cannot read), or one that flags an effect the brief asks for (an intended flash cut), on a line of its own in `brief.md`: `Allow: flash`, `Allow: black` or `Allow: no captions`. It is never a cover for a check that missed: fix the check instead. [L71] | gates `voice`, `visuals`, `qa`; every waiver's reason checked by the maker (runbook step 8) and reported to the owner; gate `qa` refuses a waiver on a check that applies to the film |

## Once per course (or per new look, voice or sound)

Before any batch: a 20 to 30 s pilot in the course's look, voice and sound, heard and approved by the owner. The
approved pilot is the course's reference; later films match it. [L05, L56]

## What a film is

| Rule | Checked |
|---|---|
| C1. A video is a narrated, autoplaying MP4, never a click-through page; it decodes the problem first. [L01, L02] | gate `render`/`mix`; P1 |
| C2. A coding problem uses the five-part format: decode every input and example, brute force, intuition by questions, every approach with complexity, C++ with a dry run. [L03] | gate `script` (dsa-5part), `brief` (verified Facts) |
| C3. Visualization first: a picture of the problem's state, flow or structure, then intuition, then the answer. For study questions, picture the problem, not the solution. | P1, P2 |
| C4. Every visual explains something, including why and how. | P2 |
| C5. The bar is the best Claude-made animations people share publicly, from the first attempt. [L04] | P2; owner |
| C6. Looks drawn by hand by default: with no tool or look named, the film is in the house look `kai-paper` (`kai-paper-look.md`). A tool or look the person named wins. [L04] | router default; P2 |

## Teaching and script

| Rule | Checked |
|---|---|
| C7. One idea per film (about 30 s per idea), written in the brief first. [L06] | gate `brief` (One idea is one or two sentences); P1 |
| C8. Picture or analogy first, the term after; a problem before a term. [L06] | gate `brief` (Picture first section); P1 |
| C9. One persistent subject on screen; new structure grows out of it, and it stays visible when the scale changes. [L33] | gate `brief` (section); P2 |
| C10. The cost of the slow way is visible, and the payoff is a comparison readable at a glance (4 vs 6). | P1, P2 |
| C11. Short spoken sentences, about 6 to 16 words (the owner-approved kai-paper starter goes to 19); a label such as "Question." counts with the sentence it opens, but a bare "Just one." fails. Take the rhythm from the `kai-paper` example. One caption each. [L09] | gate `script` (6 to 19 words, English; `len_ok`) |
| C12. No interactive-page wording: slider, click, try it, drag. [L07] | gate `script` |
| C13. Explain formulas; never recite them. [L11] | gate `script` (plain-words `say`); P1 |
| C35. Every fact comes from a real run, and every number on screen is computed by a script; the picture draws what the script counts. [L10] | gate `brief` (Facts), gate `script` (arithmetic on screen: `numcheck.py`; real-world numbers cited or in Facts: `factsheet.py`); P1, P2 |

## Voice and sound

| Rule | Checked |
|---|---|
| C14. A natural human voice; Kokoro `af_heart` at 0.95 (the script template's setting) is the default. [L41, L42] | gate `voice` |
| C15. Numbers and symbols read the way a person says them; every line checked against a transcript. [L12 to L16] | gate `script` (plain words), gate `voice` (speechcheck) |
| C16. Every new voice or sound goes to the owner as a 20 to 30 s pilot before any batch. [L56] | `vstate.py pilot` (takes a line for each sound the film uses); gate `visuals` (owner approval recorded); owner |
| C17. No sound out of sync: effects are recordings that land on on-screen events, and stay off until a sample is approved. [L43 to L45] | `music.py`; gate `qa` (mix-speech: no effect covers a word); owner |
| C18. A calm mix: music ducked under the voice, -16 LUFS, true peak under -1 dBTP. [L46] | gate `qa` (loudness; the peak limit is -1 dBTP from contract 3) |

## Captions

| Rule | Checked |
|---|---|
| C19. Captions are the written form of exactly what the voice says (digits and symbols welcome, nothing added or left out), never missing, at most two lines, clean punctuation, on the paper label in the bottom band, never over the subject. [L18 to L21] | gate `script` (agreement; punctuation, `punct_ok`), gate `qa` (captions-on-screen); P2 (placement) |

## Picture

| Rule | Checked |
|---|---|
| C20. Every text at least 26 px with 4.5:1 contrast, still and moving (a fade, sweep or scale-in shorter than 0.5 s may pass below it). [L22, L23] | gate `visuals`, gate `qa` (moving-text) |
| C21. No motion repeated: one motion per line, and no motion twice in a chapter. [L36, L37] | gate `script` (whole chapter, by the words of `show`); P1 (one motion in other words) |
| C22. Fixed furniture (the title) rides outside the camera; nothing is cropped by a lean-in. [L26] | gate `visuals` (layout lint, hand-drawn kit: `cut-off`); P2 |
| C23. Labels are never crossed by lines; they sit beside or inside what they name. [L27] | gate `visuals` (layout lint, hand-drawn kit: `crossed`); P2 |
| C24. No ambiguous digit (a 7 or 9 that could be misread); in kai-paper every digit, captions included, is JetBrains Mono Bold. [L28] | kit (kai-paper); P2 |
| C25. The camera starts framed on the subject; no empty half frame. [L29] | gate `visuals` (layout lint, hand-drawn kit: `empty-half`, 8 s); P2 |
| C26. The punchline is the largest, darkest text in its frame and lands as the voice says it. [L30] | gate `visuals` (layout lint, hand-drawn kit: `punchline`, when the line names it in `punch`); P2 (darkest) |
| C27. Colour means something, one colour per role (in kai-paper: orange question, green counted, gold answer, teal new term; chapter badges ink on paper; warm mid-tones, no pure white or black). [L31] | P2 |
| C28. In kai-paper: physical and warm (paper, tape, shadows, pencil, stamp). In every look: calm, slow lean-ins. | P2 |
| C33. Chapter cards clear before the voice; the subject is on screen when its line starts. [L24, L25] | gate `qa` (chapter-card; chapter-entry, for each chapter after the first, fails an empty frame and warns of a late one); P2 |
| C34. Ligatures off in code (`!=` never shows as ≠). [L35] | P2 |

## Process

| Rule | Checked |
|---|---|
| C29. Look at frames yourself; never relay a worker's "clean". Proof over adjectives: a rendered, measured still or clip. [L57] | gates `visuals`/`qa` (attestations) |
| C30. Never call something impossible before trying the alternatives; name the environment limit exactly. [L41] | `vstate.py limit` |
| C31. Pilot first, then batch. [L56, L63] | gate `visuals` (the owner's answer recorded with `vstate.py approve pilot`); `film-runbook.md` |
| C32. Every review loop has a stopping rule: at most two reviewer passes per film; pipeline changes stop at round 3 and ask the owner. [L66] | gate `visuals` (both passes have a verdict before the full render); `film-runbook.md`, `reviewer-checklist.md` |
