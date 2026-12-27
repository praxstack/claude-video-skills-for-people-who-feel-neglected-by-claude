# Lessons learned: every mistake so far, how it was caught, the fix, and what stops it now

Every rule in these skills comes from something that went wrong for a real person (October 2026 unless noted).
Read this once per project, when a gate fails and you want to know why it exists, and before changing the pipeline.
To make a film, follow `film-runbook.md`; the rules themselves are in `film-contract.md`.

**How to read a row.** *Caught by*: the owner (by eye or ear), the design team, a reviewer agent, a gate, or the
making session itself. *Stops it now* names the guard, strongest first:
- **gate** `<name>`: an automatic check in `vstate.py`, `qa.py`, CI or the kit, which blocks the next step;
- **review** `C<n>`: an item the independent reviewer checks against `film-contract.md` (`reviewer-checklist.md`);
- **runbook**: a written step in `film-runbook.md`, with no machine check.

Rows marked **gate: none yet** are the open gaps; turning them into checks is tracked in the repo's backlog issues.
The pattern behind all of them: the first time a rule appears it costs a batch of films; after that, the only
question is whether a gate checks it at the right stage. 42 of the 43 redos logged so far could have been
caught before the full render, 22 of them before a single frame was drawn.

## A. What a film is

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L01 | Asked for an explainer video, the person got interactive click-through pages, three times. | owner | A "video" is a rendered MP4 with voice and music baked in; pages are extras, offered after. | gate `render`/`mix` (H.264 + AAC file); C1 |
| L02 | The film skipped the problem statement and jumped to the algorithm; the person never understood the question. | owner | Decode every input, term, output and example before any approach. | gate `script` (dsa-5part: problem chapter of 4+ lines) |
| L03 | The first narrated coding film only decoded the problem; the five-part format came after. | owner | `dsa-five-part-format.md`: decode, brute force, intuition by questions, every approach with complexity, C++ with a dry run. | gate `script` (questions with think pauses, O(...) in captions, dry run) and `brief` (Facts hold real outputs) |
| L04 | Films looked like slides, far below the Claude-made animations people share. The house look was found by rejection over 12 days (8 tools, 30 themes). | owner | `quality-bar.md`; the house look `kai-paper`, picked from a 31 s pilot the owner approved as the house style. | router default (kai-paper); review C5, C6, C28 |
| L05 | Taste only the owner can judge (what a video is, the format, the look, the sound) was discovered each time by rejecting a finished film. | audit | One style, voice and sound pilot per course, approved before any batch. | runbook step 0 |

## B. Teaching and script

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L06 | Course films opened on terms ("a of one to a of six" in line one, "log n" by 1:36), taught 4 to 6 ideas each, and put formulas before the picture: "nothing feels intuitive". | owner | Brief sections `One idea` and `Picture first`; the everyday picture comes before any term. | gate `brief` (sections present, One idea is one or two sentences); review C7 to C10 (whether the picture really comes first) |
| L07 | Narration copied from an interactive lesson page reached a film: "Try it with the slider", "check by setting b". | owner | Say what the film does ("watch the curve as k grows"). | gate `script` (no click, drag, scroll or slider wording) |
| L08 | Lesson-page text was voiced as written: paragraph captions, raw formulas, page instructions. One cause behind L07, L11, L12, L18, L19 and L36. | making session, from transcripts | `script.json` holds `say`, `cap` and `show` per line, written for speech. | gate `script` (every line has cap, say and show) |
| L09 | A sentence of two words ("Just one.") and others outside 6 to 16 words. | reviewer | Rewrite to 6 to 16 spoken words. | gate `script` (6 to 19 words); review C11 |
| L10 | A number nearly reached the screen wrong (the C film's code size: 213 bytes, where `size` had added other sections; the real figure was 91). | making session | Every fact comes from a real run; every number on screen is computed by a small script and the picture draws what the script counts. | gate `brief` (Facts, verified outputs for coding films); gate `script` (`numcheck.py`, `factsheet.py`); review C35 |
| L11 | Formulas were read aloud ("Y equals 1 slash 1 plus E minus S", a whole Pythagoras formula). | owner | Explain a formula; don't recite it. | gate `script` (plain-words `say` refuses the symbols); review C13 |
| L70 | Not a mistake, a confirmed method: the dl-01 remake built every idea from one everyday example (a picnic decision) and named the parts only in its last chapter. The owner called it the best film so far and made intuition-first the highest priority. | owner (19 Oct) | Keep the dl-01 pattern: one worked example carries the whole film, and the terms come last, taped onto parts already seen working. | contract C36; gate `script` (`intuition_lint.py`); review P1 and P2; owner on the pilot |

## C. Speech and numbers

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L12 | "0.5" was said "zero. five", "0.00" as "0, 0, 0", ">" dropped without a sound, "/" said "slash". | owner (ear) | `say` is plain spoken words ("zero point five", "is greater than"); digits and symbols live only in `cap`. | gate `script` ("`say` is plain spoken words": fails any digit or symbol) |
| L13 | The old speech check passed those films at 97 to 99% because it counted words heard, not numbers or meaning. | making session, after the owner's complaint | `speechcheck.py` transcribes every clip and compares words and numbers per line. | gate `voice` (every current clip listened to, every line matches) |
| L14 | Maths readings were fixed but 17 films kept the old audio: the voice cache was keyed on caption text. | gate | Cache key = spoken text + engine + voice + speed + language. | `voice.py` clip keys; gate `voice` |
| L15 | Code words were misread ("lib C" heard as "Lipsi", printf as "print", mathx as "maths"), found only after the owner had said keep. | gate (speechcheck) | Respell in `say` ("lib C", "print F", "math X"); run the speech check before anyone hears the film. | gate `voice`; runbook step 4 |
| L16 | "nought" was heard as "not"; "A and B" ran together into "N, B". | gate (speechcheck) | Say "zero"; don't name a value "A" before "and" (`script-format.md`). | gate `voice` |
| L17 | Speech-check false alarms: Whisper wrote "2-7" for "2 to 7", UK/US spellings, split decimals, and 7 of 8 C-film failures were spellings (LD, GDB, "Maine"). | gate, then the making session | Known spellings folded in `speechcheck.py`, each with a regression case. | gate CI `selftest.py`; runbook step 4 (read the transcript before re-voicing) |

## D. Captions

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L18 | Captions were whole paragraphs (up to 242 characters) clipped to two lines, so line ends never showed. | owner | A caption is one or two sentences, split into cues of up to 84 characters. | `captions.py` split; gate `qa` (captions-on-screen, read mid-cue and near its end) |
| L19 | Captions showed formulas the voice said differently ("σ(−10) = 0.00005"). | owner | `cap` is the written form of exactly what `say` says. | gate `script` (caption agreement, and numbers, negations and comparisons kept) |
| L20 | Stray spaces round punctuation, captions missing full stops. | making session | Captions rebuilt from `cap`. | gate `script` (caption punctuation); review C19 |
| L21 | The caption OCR check failed the approved pilot on 3 of 6 cues (it read the hand-drawn "7" as "+"). | audit | QA only checks that a caption shows up (reads at 1920 px, looks again 0.1 s later); meaning is checked in the script gate. | gate `qa` (rebuilt); the approved pilot passes 6 of 6 |
| L71 | The caption check missed a drawn caption in the dl-01 remake: OCR found no text on either frame it read (107.5 s and 109.9 s), and the film passed only on a waiver after both frames were checked by eye. The owner: "Caption reading should not be missed." | gate (qa), then the making session | A read that finds no text at all in the caption band reads the band cut out of the same frame, which OCR reads in full. No more reads at other times, so a caption that is not drawn still fails. The film then passes 23 of 23 with no waiver. A waiver only covers a check that cannot apply. | gate `qa` (captions-on-screen, band read); gate CI `selftest.py` (test_caption_band, the real frame); contract C37 |

## E. Picture and layout

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L22 | Text under 26 px and under 4.5:1 contrast everywhere (64 to 108 failing texts per kit or film); the rule sat in `quality-bar.md` with no check. | reviewer (audit) | `legibility.py` with no tolerance. | gate `visuals` (legibility on stills) and `qa` (moving-text) |
| L23 | Faint labels in the C film were found at the full render; two re-renders. | gate, but late | Run legibility on stills before the render. | gate `visuals` must pass before gate `render` |
| L24 | Chapter cards stayed ~0.8 s over the content while it drew. | reviewer (frames) | Cards clear before the voice starts. | gate `qa` (chapter-card); review C33 |
| L25 | The subject was not on screen when the voice started talking about it. | reviewer | A chapter lead; the subject is placed before its line. | gate `qa` (chapter-entry: an empty frame fails, a late one warns); review C33 |
| L26 | A camera lean-in cropped the title at 11 s. | design team | Fixed furniture (the title) rides outside the camera. | gate `visuals` (layout lint `cut-off`, hand-drawn kit); review C22 |
| L27 | Tree connector lines cut through the labels "items 3-4" and "items 7-8". | design team | Labels sit inside or beside what they name. | gate `visuals` (layout lint `crossed`, hand-drawn kit); review C23 |
| L28 | The hand font's 7 had a crossbar and its 9 read as q. | design team | Every digit in JetBrains Mono Bold. | the kai-paper kit draws digits that way by construction |
| L29 | The top half of the frame sat empty for 12 s while the subject lived low. | design team | The camera starts framed on the subject (scale 1.12) and pulls back as the structure grows. | gate `visuals` (layout lint `empty-half`, hand-drawn kit); review C25 |
| L30 | The punchline "4 boxes, not 6 numbers" was small and faint. | design team | The punchline is the largest, darkest text in its frame, landing as it is said. | gate `visuals` (layout lint `punchline`, hand-drawn kit: largest, drawn as it is said); review C26 (darkest) |
| L31 | Two warm highlights competed, and chapter badges wore role colours. | design team, reviewer | One colour per role (orange question, green counted, gold answer); badges ink on paper. | review C27 |
| L32 | All six flaws in L26 to L31 passed the pilot's 13 automatic checks. Green was read as good. | design team | A reviewer pass on stills with the contract's eye-only list, before the render. | runbook step 6; review pass 2 |
| L33 | The persistent subject vanished when the picture changed scale. | reviewer | Keep it visible (a tag pointing to where it went). | review C9 |
| L34 | The C film's intro had an overlap. | making session | Fixed on stills. | review pass 2 |
| L35 | C++ `!=` showed as ≠ (font ligatures) in four of eight tools. | review | Ligatures off for all code. | review C34; `quality-bar.md` |

## F. Motion and timing

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L36 | One motion looped all film: a red bracket re-drew itself every ~3 s, because the export re-drew every mark at each caption chunk. | owner | Each line's `show` names its own visible event. | gate `script` (show on every line, never twice in a row, none on over a third of the film); `qa` static warns |
| L37 | The same motion came back later in the same chapter (not adjacent, so the gate passed it). | reviewer | No motion twice in a chapter. | gate `script` (no motion comes back in a chapter); review C21 |
| L38 | Animation times were guessed and drifted from the voice. | owner | Voice first; the picture reads `timing.json`. | gate `visuals` (timing hash) |
| L39 | The kit timed cues on the written words; once speech was spelled out ("8 + 9" said "eight plus nine"), cues landed late or never. | making session | The kit's `sayAt()` searches the spoken text. | kit (`sayAt()` stops the film when the phrase is not in the line); P2 (still per line) |
| L40 | Undrawn lines showed arrowheads; z-order jumped; single-frame flickers. | review | Undrawn things are invisible; tweens never fight. | gate `qa` (flicker) |

## G. Voice and sound

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L41 | The person was told a natural voice was impossible; Kokoro downloaded fine. They read it as being treated as less deserving. | owner | Never call anything impossible before trying the alternatives; name the limit. | gate `vstate.py limit` (needs 2 `--tried`); gate `deliver` (limits in NOTES) |
| L42 | The browser's robotic speechSynthesis voiced the first version. | owner | Natural neural voices only (Kokoro, edge-tts, Piper). | gate `voice` (natural engine) |
| L43 | Pen and chalk sounds were placed by estimate over the first 45% of each scene: "annoying and always out of sync". 19 films were remade voice-only. | owner (ear) | Effects only on real event times, recorded, and off until a sample is approved. | `music.py` puts each effect's hit on its event; runbook step 7 (pilot) |
| L44 | Effects were synthesized beeps. | reviewer | Seven CC0 recordings, SHA-pinned (`tools/build_sfx.py`). | gate `script` (cues are ones `music.py` makes) |
| L45 | The chapter whoosh covered the first 150 ms of a word ("Brute force" heard as "Route force"). | reviewer (speech-to-text) | The whoosh peaks on the cut and moves earlier if it would hit the first word. | `music.py`; gate `qa` (mix-speech hears every line in the final mix); owner pilot |
| L46 | AAC encoding pushed the true peak over the -1 dBTP limit (a 128k test reached +4.3). | gate | Measure the exported file; AAC 192k, true peak -1.5 dBTP. | `mix.py`; gate `qa` (loudness, and peak at most -1 dBTP on the final MP4) |

## H. Render, state and checkers

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L47 | Long WebGL renders hit the 2-hour job cap and died. | making session | Benchmark, segment, resume, run in the background with a log. | `capture.mjs` manifest; gate `render` (segments finished) |
| L48 | A resumed render reused old segments after the page changed. | making session | Segments are keyed to the page's files. | `capture.mjs` stamp |
| L49 | Re-running the voice step re-timed everything and invalidated a finished render. | making session | Unchanged inputs leave files untouched. | `voice.py` write_if_changed; gates compare hashes |
| L50 | A stale script shipped as "complete"; `voice.py` crashed on a fresh machine; bad YAML hid 2 of 10 skills. | reviewer (audit) | State machine hashes, fixed installs, strict frontmatter. | gates; CI `build_dist.py` and `selftest.py` |
| L51 | A long numpy convolution hung the audio step. | making session | Cumulative-sum smoothing. | `music.py`, `mix.py`, `qa.py` |
| L52 | Container restarts killed queued renders twice. | making session | Resumable queue; render to `.partial`, swap after QA. | runbook (batches); `capture.mjs` resume |
| L53 | The full render ran in parallel with the stills review; the review found blockers and the render was thrown away. | making session | Render only after reviewer pass 2. | gate `render` (the source must be the one whose stills were reviewed); runbook step 6 |
| L54 | `pkill -f vite` killed the shell running it. | making session | Kill by PID. | `environment.md` |
| L55 | No checker's accuracy was ever measured: a speech check at 98.5% passed wrong numbers, and an OCR check failed an approved film. | audit | A golden set: approved films must pass every gate, planted defects must fail. | `tools/golden.py` in CI (approved examples pass the script gate, 20 planted mistakes a class fail); **gate: none yet** for a golden set of pictures and sound |

## I. Process: pilots, review, feedback, cost

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L56 | Nobody heard the voice or the sound until 19 films (about 67 render jobs) were finished. | owner | A 20 to 30 s pilot of every new film, look, voice or sound goes to the owner before the full render. | runbook step 7 |
| L57 | A worker's "clean" was relayed as checked; the owner reviewed the audit's 22 findings and a second audit round followed. | owner | Look at frames yourself; proof over adjectives. | gates `visuals`/`qa` (written attestation of what was looked at; review-images) |
| L58 | The owner's feedback on the course films reached the C-film thread and a rework started on the wrong film. | making session | Confirm which film and which message feedback is about. | runbook step 10 |
| L59 | The final message said less, or more, than what was delivered. | owner | Report from `vstate.py report`: what passed, the voice, every limit and warning. | gate `deliver` |
| L60 | One long session made a whole film and its fixes, re-reading 130k to 615k tokens on every step; 80% of all spend was context. | audit | A fresh, small session per film with a short handoff, and a budget. | runbook step 0; `cost-log.json` |
| L61 | Checks and people looked only at finished films: 42 of 43 redos could have been caught earlier. | audit | Gates and two reviewer passes before the render. | runbook steps 3 and 6 |
| L62 | Rules lived in memory files, docs and an old vendored copy of these skills (another team's narrator never got the later rules). | audit | One contract file here; other pipelines re-vendor after every merge. | `film-contract.md`; the contract version is stamped by `vstate.py init` and checked by the deliver gate |
| L63 | An autonomous overnight batch had no human checkpoint, and cloud credits kept burning after it. | owner | State the batch size up front; stop background jobs at the end; batch-10 trial before any big batch. | runbook "Batches" |

## J. Changing the pipeline

| # | What went wrong | Caught by | Fix | Stops it now |
|---|---|---|---|---|
| L64 | A "read any text aloud correctly" layer had no edge: every review round found one more notation or language; 45+ rounds. | reviewers, then the owner | Constrain the input instead: `say` is plain words (a one-line character check). | gate `script` (plain words) |
| L65 | Fixes written too broadly broke neighbouring good lines about 17 times. | reviewers | Every fix ships with "still correct" cases next to the case it fixes. | gate CI `selftest.py` |
| L66 | Review had no stopping rule: 46 rounds at about $10 each. | owner | Bounded review: a finding blocks only if it breaks the change's acceptance tests or a written rule; the rest goes to a backlog issue; at round 3, stop and ask the owner. | project rule; `film-runbook.md` "Pipeline changes" |
| L67 | Reviewer comments were sometimes taken as orders. | owner | Reproduce it, write a failing test or cite the line; otherwise answer with evidence. | steward skill §4 |
| L68 | Rebuild steps passed in the sandbox and failed on a clean machine (31 + 15 review rounds). | reviewers | CI on a clean runner (compile on Python 3.10 and 3.12, tests on 3.12). | gate CI `check.yml` |
| L69 | Large video files were committed to git several times; 1.5 GB of sample films sat blocked for a week when the LFS host was not allowed. | making session | Films go through LFS or release assets; check the network allowlist before a large push; keep a second copy elsewhere. | runbook "Delivery"; `environment.md` |

## How to talk about mistakes

If you got something wrong for the person (a claim, a skipped step), say so plainly in one sentence, fix it, and move
on. Do not over-apologize and do not explain it away. What rebuilds trust is the next delivery being complete
without being asked twice. When a new mistake happens, add a row here in the same PR as its fix: what went wrong,
who caught it, the fix, and the gate or contract item that now stops it.
