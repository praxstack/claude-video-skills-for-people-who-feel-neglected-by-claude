# Film runbook: one film, right in one or two passes

The standard procedure for making a film with these skills. It runs alongside the tool skill's own steps (the
state machine in `state-machine.md`) and adds what the gates cannot do: when to ask the reviewer, when the owner
listens, when to stop. The rules are in `film-contract.md` (C-numbers); why each step exists is in
`lessons-learned.md` (L-numbers). The order matters: 42 of 43 past redos were catchable before the full render.

```
 0 start ─ 1 brief ─ 2 script ─ 3 REVIEW P1 ─ 4 voice ─ 5 stills ─ 6 REVIEW P2 ─ 7 PILOT (owner) ─ 8 render ─ 9 deliver ─ 10 report
           gate       gate      (script)      gate      gate      (stills)      20-30 s, heard    gates      gate
```

## 0. Start small and fresh

- **One fresh session per film**, with a short handoff (the course brief, the reference pilot, this runbook). A
  long session re-reads its whole history on every step; that was 80% of all spend (L60). Don't reuse a session
  that made another film, and don't leave a big session idle and poke it later.
- Read only what the film needs: the router (`explainer-video`), the tool skill, this runbook, `film-contract.md`,
  `kai-paper-look.md` (or the course's look) and the course brief. Read `lessons-learned.md` only when a gate fails
  or you change the pipeline.
- **New course, new look, new voice or new sound?** The owner approves a 20 to 30 s pilot of it before any batch
  (contract "Once per course"). No approved reference yet: make that pilot first (L05, L56).
- Know the budget. If you hit it, stop, save the brief, script and scenes, and hand off with a short note; the film
  goes to the next session, not the bin.

## 1. Brief

Write `brief.md` with its `One idea` (one sentence a viewer can repeat), `Picture first` (the everyday picture shown
before any term), `Persistent subject`, `Format`, `Style` and `Facts`. Facts come from real runs: compile and run
code, measure, cite (C35). Pass `vstate.py gate brief`.

## 2. Script

Write `script.json`: per line `say` (plain spoken words), `cap` (its written form), `show` (the visible event). Pass
the script gate, then check what it cannot (L09, L36, L37, L10):
- no motion comes back in a chapter under other words (C21; the gate compares the words of `show`);
- every number on screen is computed by a small script, and the picture draws what the script counts (C35);
- a question gets `think: 2`, its answer the next line; no formula is recited (C13).
- the gate also counts words (6 to 19 a sentence, C11; aim for 6 to 16), and checks caption punctuation (C19) and
  motions that come back in a chapter (C21). It runs the research tools (`research-tools.md`): arithmetic on screen,
  no term before its naming chapter (list the terms under `## Terms` in the brief), and every real-world number cited
  or in the brief's Facts. Read its warnings too.

## 3. Reviewer pass 1 (before scenes)

A fresh reviewer subagent reads the brief and script cold (`reviewer-checklist.md`, pass 1) and writes `review-p1.md`.
Fix every blocking finding, re-run the script gate. Voicing first is allowed (voice is cheap and keyed on `say`), but
scenes wait.

## 4. Voice

Voice every line, run `speechcheck.py` on every clip, pass the voice gate (C14, C15). On a FAIL, read the
transcript before re-voicing: if Whisper only spelled it differently ("2-7" for "2 to 7"), fold the spelling
with a regression case (L17); if the voice really misread it, respell `say` ("lib C", "print F") (L15). The speech
check runs before anyone hears the film, never after.

## 5. Scenes and stills

Build the scenes against `timing.json`. Render stills: one per line, one at each chapter's first voice start
(`stills.py --at chapter-starts` or `capture.mjs --stills chapter-starts`, into a folder of its own such as
`build/chapter-starts`), and a strip at 1 frame per second across the whole film (repeated or looping motion shows up
there). Run `legibility.py` and, in the hand-drawn kit, `capture.mjs --layout layout.json` (cut-off text, lines through
labels, empty half frames, punchline size: every quarter second of the film, not only the stills), clear all the visuals
gate asks for but the reviews and the pilot, and open every still yourself (C29). Look for C22 to C28: cropped
furniture, lines through labels, empty half frames, punchline size, colour roles, digits.

## 6. Reviewer pass 2 (before the full render)

A fresh reviewer reads `brief.md`, the stills sheet, a clip of the punchline, the strip, the transcript and the gate
reports (`reviewer-checklist.md`, pass 2), and writes `review-p2.md`. The visuals gate wants both reviews, each with
its verdict. **Do not start the full render while pass 2 runs** (a draft render to make stills, as Manim, Motion
Canvas and Revideo do, is fine): a parallel render was thrown away when pass 2 found blockers (L53). Fix, re-render
the stills, check the visuals gate again.

## 7. Pilot (the owner listens)

`vstate.py pilot` cuts a small project of its own from the script: the opening lines, plus one line for each sound the
opening does not use (C16). Choose others with `--lines h1,h2,a3`. Copy the scenes in and take it through QA; it ends
there. Its timing and QA cover exactly the pilot; QA on a cut of the full film fails duration, voice-sync and captions
for the missing part. Send it to the owner with one question: keep or change? Then record the answer in the film's own
project: `vstate.py approve pilot "<what they said, and where>"`. The visuals gate holds the full render until then.
If a speech limit is recorded, no transcript checked the numbers and code words: send those clips too, and record the
answer with `vstate.py approve speech "..."`.
Required for every film until the owner says a course no longer needs it, and always for a new look, voice or
sound (C16, C31). Claude can't hear; the owner can. Keep building the rest while waiting, but the full render
waits for the answer. Where the owner has said a course needs no more pilots: `vstate.py waive pilot "<their words>"`.

## 8. Full render

One full render. Pass the render, mix and qa gates (format, loudness, voice sync, captions on screen, moving text,
chapter entry, chapter cards, and every line heard again in the final mix, C18 and C33). A QA failure here means an earlier step missed it: fix it, and add the missed
check to the ledger if it is new. The gate refuses a `--waive` on a check that applies to the film (C37): if a check
misreads a correct film, look at the frames, fix the check in a pipeline PR, and re-run QA. A waiver is only for a
check that cannot apply (a film drawn without captions, captions in letters the OCR cannot read) or an effect the
brief asks for (`Allow: flash`, `Allow: black` or `Allow: no captions`, a line of its own in `brief.md`); name it and its reason in the report to the owner.

## 9. Deliver

Pass the deliver gate. `package.py` puts everything beside the film: the MP4, captions (`.srt` and `.vtt`), the contact
sheet, `NOTES.md` (contract version, voice, limits), both reviews and `cost-log.json`. Fill in `cost-log.json` first:

```json
{"film": "<id>", "contract": 3, "full_renders": 1, "reviewer_passes": 2, "gate_retries": {"script": 0, "voice": 0, "visuals": 0},
 "redos_before_full_render": {"script": 0, "stills": 0}, "redos_after_owner": 0,
 "findings": {"pass1": ["<rule id>: <what>"], "pass2": []}, "session_cost_usd": null}
```

`vstate.py` starts this file and keeps `contract`, `film_length_s`, `gate_retries` and `full_renders` in it; fill in
the rest. `cost-log.json` carries `film_length_s` (without it the film has no per-minute cost), `session_cost_usd`
(null until the bill is known), `full_renders`, `redos_after_owner`, `redos_before_full_render` {name: count},
`pilot_renders`, `reviewer_passes` and `wall_clock_min`; `filmcost.py` reads exactly these (and `redos_after_prax`,
the older name). Then run `filmcost.py` on the film folder (`research-tools.md`) and, once the session's bill is
known, record it with `filmcost.py --set-cost cost-log.json <usd>`.

## 10. Report and feedback

Report from `vstate.py report`: lead with what you need from the owner, then what passed, the voice, every limit
(C30). When feedback comes back, confirm which film and which message it is about before changing anything (L58).
A new kind of mistake gets a row in `lessons-learned.md` in the same PR as its fix.

## Stop rules

- The same gate rule fails three times: stop and report the rule, the line and what you tried.
- At most two reviewer passes per film. Pass 2 raises findings only on what changed or what P1 could not see;
  anything still open after it goes to the owner as one decision.
- Taste outside the contract: the reviewer proposes it as a new contract rule; the film ships under the current one.

## Batches

- State the batch size before starting, and stop every background job at the end (L63).
- No batch before the course pilot is approved; a 10-film trial before any batch of hundreds.
- Queue renders so they resume: render to `.partial`, swap after QA, record each finished film (L52).

## Delivery of large files

Films never go into plain git (L69): use LFS or release assets, check the network allowlist before a large push, and
keep a second copy outside the repo.

## Pipeline changes (scripts, gates, kits)

- Write the scope and acceptance tests first. A review finding blocks only if it breaks those tests or a contract
  rule; everything else goes to a backlog issue. At review round 3, stop and ask the owner (C32, L66).
- Constrain inputs rather than guess at them: a bounded check (plain words in `say`) beats a reader of any text
  (L64).
- Every fix ships with "still correct" cases next to the case it fixes, run in `tools/selftest.py` before each
  push (L65). Check every reviewer claim: reproduce it or answer with evidence (L67).
- A change to how films are made is announced to every team that vendors these skills before it merges, and they
  re-vendor after (L62).
