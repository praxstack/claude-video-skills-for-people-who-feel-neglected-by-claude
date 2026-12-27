# Reviewer checklist: the independent film review

The reviewer is a fresh session or subagent, never the one that made the film. It sees only the artifacts, not the
maker's conversation, and reviews against `film-contract.md`. Two passes per film at most (C32). Gates have already
run; the reviewer checks what no gate can, and never re-argues a gate that passed.

## What the maker hands over

| Pass | When | Inputs |
|---|---|---|
| P1 | after the script gate, before scenes | `brief.md`, `script.json`, the gate output |
| P2 | when the visuals gate asks for nothing but the reviews and the pilot, before the full render (a draft render for stills is fine) | the stills (one per line, one at each chapter's first voice start), the 1 fps strip of the whole film, the contact sheet, a clip or a few frames of the punchline as it lands, the speech-check transcript (absent only when a speech limit is recorded, see below), `legibility` report, `brief.md`, `script.json` |

Brief the reviewer with this file, `film-contract.md` and the inputs above, nothing else. It is read-only: it
writes `review-p1.md` or `review-p2.md` beside the film and changes nothing.

## Pass 1: brief and script

- C36 first, and always blocking: list every term (name, notation, jargon) with the line that first says it. For
  each one, name the earlier line where the example shows that idea working. A term with no such line blocks. Judge
  it as a learner who has never met the topic would.
- C7, C8: the one idea is one sentence; every line serves it; the first lines show the everyday picture before any
  term (the term-by-term check is C36 above).
- C3, C9, C10: the persistent subject is named and every chapter grows out of it; the slow way's cost is visible
  and the payoff is a comparison readable at a glance.
- C11: the gate counts the words (6 to 19); read the lines aloud for rhythm, and read each `len_ok` reason. In a film that is not in English, count them yourself.
- C13: no formula is read out; it is explained.
- C21: no `show` is another `show` of its chapter in other words (the gate compares only the words).
- C35: every number in `cap` is consistent with the Facts (recompute a few); numbers drawn only by scene code are checked in pass 2.
- C2 for coding films: each part of the five-part format is there and in order.

## Pass 2: stills

Open every still and the strip. For each, check:
- C36: the picture shows the idea working before any term is on screen; terms appear only on parts already seen.
- C22, C23, C25, C26: in the hand-drawn kit `layout.json` has measured these on every frame it can read; look at what
  scenes draw with bare canvas calls, at any `window.LAYOUT_OK` reason, and at the whole list in the other kits.
- C22: nothing fixed (title, labels) is cropped by the camera.
- C23: no line crosses a label.
- C25: no empty half frame; the camera starts framed on the subject. C9: the subject stays visible when the scale
  changes.
- C3: the stills show the problem's picture before the answer appears.
- C10: the slow way's cost is visible, and the payoff comparison is on screen and readable at a glance.
- C26: the punchline is the largest, darkest text in its frame, and lands as the voice says it (the clip).
- C27: colour by role only, nothing decorative in a role colour (kai-paper: orange question, green counted, gold
  answer, teal new term; chapter badges ink on paper).
- C24: no 7 or 9 that could be misread (kai-paper: digits in the mono face). C34: no ligatures in code.
- C35: every number visible in a still matches the Facts and what the picture counts.
- C19: captions sit on the bottom label, never over the subject.
- C21: the strip shows a different motion per line, no mark re-drawing itself.
- C33: on each chapter's first-voice still, the chapter card is gone and the subject is on screen.
- C4, C5, C28: every visual explains something; the frame is calm and, in kai-paper, looks made by hand.
- The paper-specific parts of C24, C27 and C28 apply only to kai-paper films; a look the person named is judged
  by its own palette and lettering.
- The transcript: numbers and code words heard as written (C15). If the project records a speech limit (no speech recognition could be installed), there is no transcript: list every line with a number, symbol or code word for the owner to check on the pilot and in the full film, and say so in the verdict.

## Writing findings

One finding per problem:

```
[BLOCKING|PROPOSED] C<n> <line id or still name / timestamp>: what is wrong, what a viewer sees, the fix.
```

- **Blocking** only when it breaks a contract rule; cite the rule. A finding without a rule is a PROPOSED new rule
  for the owner, and does not hold up the film.
- Verdict at the top, on a line of its own: `Verdict: pass` or `Verdict: blocking: <count>`. The visuals gate reads it.
- Pass 2 raises new findings only on what changed since pass 1 or what pass 1 could not see. Anything still open
  after pass 2 goes to the owner as one decision, not a third pass.

## For the maker

Every blocking finding is checked before it is fixed: confirm it on the still or the line, or answer it with
evidence (a measurement, the frame, the rule's text). Log the findings in `cost-log.json` (runbook step 9).
