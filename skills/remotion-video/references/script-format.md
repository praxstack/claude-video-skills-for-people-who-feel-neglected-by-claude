# script.json and the timing it produces

## Contents
- script.json schema
- Teaching order
- Writing `cap`, `say` and `show`
- The timing model
- timing.json (what the scene code reads)
- Choreographing against the timing

## script.json schema

```json
{
 "meta": {
  "title": "Cheapest Flights Within K Stops",
  "subtitle": "LeetCode 787",
  "format": "dsa-5part",
  "chapters": ["Intro", "The problem", "Brute force", "Intuition", "Every approach", "C++ and dry run"],
  "voice": "af_heart", "speed": 0.95, "music": "calm",
  "fps": 30, "width": 1920, "height": 1080,
  "lead": 0.25, "pad": 0.35, "chapter_gap": 0.8, "chapter_lead": 1.0, "sentence_pause": 0.3
 },
 "lines": [
  {"id": "p3", "chapter": 1, "scene": "inputs",
   "cap": "So [0, 1, 100] means: fly from city 0 to city 1 for 100.",
   "say": "So zero, one, one hundred means: fly from city zero to city one, for one hundred.",
   "show": "[0, 1, 100] lifts out of the list and flies onto the map as the arrow 0 to 1 tagged 100"},
  {"id": "q1", "chapter": 3, "scene": "q1",
   "cap": "Question 1: the limit counts stops. Is there something simpler to count?",
   "say": "Question one. The limit counts stops. Is there something simpler to count?",
   "show": "question card 1 opens; the stops on route 0 to 1 to 3 are ringed",
   "think": 2.5,
   "sfx": [{"at": 0.0, "kind": "pop"}]}
 ]
}
```

| Field | Meaning |
|---|---|
| `id` | Stable name for the beat; scene code keys animations to it. Up to 32 letters, digits, `_` and `-`, starting with a letter or digit. |
| `chapter` | Index into `meta.chapters`. DSA order: 0 Intro, 1 Problem, 2 Brute force, 3 Intuition, 4 Approaches, 5 Code + dry run. |
| `scene` | Groups consecutive lines that share one composition (optional; defaults to the chapter). |
| `cap` | The caption: the written form of the sentence the voice says. Symbols welcome (→ ≤ ∞ [0, 1, 100] O(k·E)), extra or missing ideas not: the script gate compares their words and fails a line under 0.6 agreement, or one that contradicts it: a "not" on one side only ("invalid" counts as "not valid"), opposite comparisons ("x > 5" against "at most five", max against min, minus against plus), a bound or a percent on one side only ("at least 5 retries" or "50%" against "5 retries" or "50"; "max 3", "up to 3" or "between 3 and 5" against "at most three" agree, "up to 8" against "at least eight" or "to 32" against "above thirty two" do not), a range turned round ("from 2 to 4" against "from 4 to 2"), one number in two units ("5 seconds" against "5 minutes", bits against bytes), opposite directions (left/right, previous/next, forward/backward, ascending/descending), opposite operations (add/subtract, push/pop, insert/remove, include/exclude, accept/reject, open/close), a number word in place of its homophone ("send it two the server"), a count of a thing the other side names without one ("Use retries" against "Use five retries") or a number the other side does not say (700 against 900, 5M against 5B; "787" and "seven eighty seven" agree, and so do "7B" and "seven B"; "both pointers" and "the two pointers", "version 2.0" and "two point oh" agree). Each "not" counts ("invalid and unsorted" against "valid and unsorted" fails). A word like "invalid" may be said as a word that means the same ("wrong", "bad"), not as another word ("correct", "active" for "disabled"). "±5" is "plus or minus five", not "minus five". In Spanish, French, Italian and Portuguese the "not", the comparisons ("más de", "au moins"; "a menos que" is "unless") and the numbers, in digits or words ("cinco", "vingt et un", "2 000", "1.500" in es/it/pt, "5 mil", "3 mil 500"), are compared ("a menos de 5 metros" is less than five metres). |
| `say` | What the voice speaks. Write it naturally: `spoken.py` spells out numbers and maths before the engine reads it (below). The script gate rejects only symbols it leaves (∞ [0, 1] { } \| _ …), checked on the spoken form. |
| `show` | Required. One short phrase naming the visible event this line's animation performs, matching what is said: "a cursor walks cells 1 to 6 while a counter ticks to 6", "pair boxes rise out of the array, each showing its sum". The gate fails a line without one, two lines in a row with the same one, and one `show` on more than a third of a film of 6+ lines. |
| `cap_ok` | `"<why>"` excuses one line from the caption agreement (a caption that rightly says something else, e.g. a title card over a spoken question). |
| `say_ok` | `true` skips the symbol check for one line, when the engine reads the symbol correctly (say why in the brief). |
| `speech_ok` | `"<why>"`: the clip is right but whisper keeps mishearing it, so `speechcheck.py` lists the line instead of failing it. Listen to the clip before you write it. |
| `ui_ok` | `"<why>"`: only for a line that names a screen action on purpose, e.g. a walkthrough where the viewer does the steps in their own app ("Click Deploy"), or a real button in a circuits lesson ("press the button and the light turns on"); a film itself cannot be clicked. |
| `think` | Seconds of silence after the line so the viewer can try first. Use 2 to 3 s on every intuition question. |
| `min` | Minimum slot length when the picture needs more time than the words (a long route animation). |
| `lead`, `pad` | Per-line overrides of the silence before/after the voice (a line's own `lead` also wins over `chapter_lead`). |
| `sfx` | Optional effect cues relative to the line's voice start: whoosh, pop, chime, tick, click, thud, rise. `music.py` reads them from `script.json`. Any edit to `script.json`, sfx included, marks the voice phase stale (the gate hashes the script), so re-run `voice.py` after it (cached clips make that quick). |
| `meta.voice/speed` | Kokoro voice (af_heart, am_michael, bf_emma, am_adam...) and speed (1.0 to 1.1 reads well). |
| `meta.music` | calm, piano, pulse or none. |

## Teaching order

A film builds intuition before vocabulary. The course films that went wrong (Oct 2026) opened on the term, kept
three ideas going at once and showed the same motion all through; viewers came away with words and no picture.

- **One idea per film**, stated in the brief's `## One idea` as the one sentence a viewer should be able to repeat
  afterwards. Every line serves it; a second idea is a second film.
- **Picture first, term after.** Open each idea on the brief's `## Picture first`: an everyday picture, analogy or
  concrete example (a queue at a bakery, four cities and a ticket with one layover), and name the term only once
  the viewer has seen the thing it names ("this is called a stop").
- **Questions before answers.** Ask, pause (`think`), then answer on the next line, so the viewer tries first.
- **Every line's `show` is the visible consequence of what is said.** Counting is a cursor or counter ticking,
  combining is two things merging, splitting is one thing splitting, comparing is two things side by side. If
  two lines say different things, their `show`s differ too.
- **A film cannot be clicked.** Narration written for an interactive page ("Try it with the slider", "click a
  node") is rewritten as what the film does ("watch the curve as k grows").

## Writing `cap`, `say` and `show`

- One idea per line, 6 to 25 spoken words. A line is a beat: something on screen must change while it plays, and
  `show` names that change.
- `cap` is the written form of the same sentence `say` speaks: symbols and digits welcome, but no idea the voice
  does not say and no spoken idea left out. Viewers read and listen at the same time; if they disagree the viewer
  trusts neither. "O(n^(k+1))" on screen while the voice says "exponential" fails the gate (agreement under 0.6
  of their words, compared as `spoken.words`): either write "exponential time" or have the voice say "order n to
  the power k plus one". Keep a caption to one sentence or two: a long one is split into cues of up to 84
  characters, and QA reads every cue off the finished film (`captions-on-screen`, in the middle of the cue and
  near its end), so a caption clipped to two lines, shown late, missing a "not", a "$", a "%", a unit or a bound ("up to"), or showing an opposite word ("invalid" for "valid") or code in another case ("O(N)" for "O(n)") fails.
- `say` can hold numbers and maths as written: `spoken.py` turns them into the words a teacher says before any
  engine reads them, because Kokoro read "0.5." as "zero. five" and dropped ">" without a sound:
  `0.5` -> "zero point five", `-0.5` -> "minus zero point five", `y > 0.5` -> "y is greater than zero point five",
  `a[i]` -> "a of i", `log2(8)` -> "log base two of 8", `1/3` -> "1 over 3", `x²` -> "x squared",
  `O(log n)` -> "order log n". Version strings (v1.0.0) and words with a slash (and/or) are left alone.
  `python3 spoken.py "your line"` prints what the voice will be given; `speechcheck.py` then listens to every
  clip and fails a line the voice said differently (references/voice-and-audio.md).
- Say zero as "zero", not "nought": the American voice says it so it is heard "not" ("p is nought point five"
  came back "P is not 0.5"), and the speech check fails it.
- Don't name a value "A" before "and": the voice runs "A and B" into "N, B" (heard so by whisper), and the speech
  check fails it, since "and" against "or" between names is checked. "x and y" or "p and q" come out clean.
- Short units after a number are said in full ("5 s" -> "5 seconds", "30 min", "4 hrs", "6 ft", "2 mi", "200 ms"):
  the voice read them as letters or other words ("30 men", "two my"). "5s" run together, "12 in" and a "min"
  beside "max" are left as written, so write those out.
- Still spell out what spoken.py leaves: lists (`[0, 1, 100]` -> "zero, one, one hundred"), `∞` in a row of
  numbers, `787` you want read as "seven eighty seven".
- Code identifiers that are words (`dist`, `next`, `src`) can stay; acronyms that should be spelled get spaces
  or a phonetic form ("B F S" or "breadth first search"), and the caption writes the same words.
- Questions end with `?` in `cap` and carry `think`. The answer is the next line, never the same line.
- `show` is short and concrete: what moves, and to where. Not "explain the idea" or "highlight", but "the 700 in
  city 3's cell is circled and slides into the answer box". An emphasis style follows its meaning (a ring for
  "this one", a strike for "not this", a glow for "the answer"), not one red ellipse for everything.

## The timing model

`voice.py` voices every line, trims silence, and lays the film out from the real clip lengths:

```
slot(line) = max(lead + spoken + pad + think, min)        chapter change adds chapter_gap
lead       = max(lead, chapter_lead) on a chapter's first line (default 1.0 s: the card plays before the voice)
spoken     = the line's sentences, each trimmed, joined by sentence_pause (default 0.3 s) of silence
voiceAt    = start + lead                                 the moment the voice begins
end        = start + slot
total      = last end + outro_tail
```

The picture follows the voice. Never stretch or speed audio to fit an animation; lengthen the line's `min` or
change the words instead.

## timing.json (what the scene code reads)

```json
{
 "hash": "b814a8b622d2fb90", "engine": "kokoro", "voice": "af_heart", "speed": 1.0,
 "total": 62.231, "fps": 30, "width": 1920, "height": 1080, "title": "...",
 "chapters": [{"n": 1, "name": "The problem", "start": 3.63, "end": 18.03}],
 "scenes":   [{"id": "inputs", "chapter": 1, "start": 3.63, "end": 9.7, "lines": ["p1", "p2"]}],
 "lines":    [{"id": "p1", "chapter": 1, "scene": "inputs", "start": 3.63, "voiceAt": 3.88, "voiceDur": 2.71,
               "think": 0, "end": 6.99, "dur": 3.36, "cap": "...", "say": "..."}]
}
```

`--emit` writes the same object in the format your tool reads, stamped with the hash so the visuals gate can
tell the scenes are timed to the current voice:

| Extension | Content | Used by |
|---|---|---|
| `.json` | the object | Manim (`json.load`), Remotion/Revideo/Motion Canvas (`import timing from './timing.json'`) |
| `.js` | `window.TIMING = {...}` | plain HTML pages (GSAP, hand-drawn canvas, HyperFrames) |
| `.ts` / `.mjs` | `export const TIMING = {...}` | TypeScript projects, bundlers |
| `.py` | `TIMING = json.loads(...)` | Python tools |

## Choreographing against the timing

Key every animation to a line, not to a hard-coded second:

```js
const L = Object.fromEntries(TIMING.lines.map(l => [l.id, l]));
at(L.p8.voiceAt + 0.2)            // the route starts flying just after the voice begins the sentence
at(L.p8.voiceAt + L.p8.voiceDur)  // the result lands as the sentence ends
at(L.q1.voiceAt + L.q1.voiceDur)  // think timer runs for L.q1.think seconds from here
```

When a phrase inside a long line needs a cue, estimate it from the character position
(`voiceAt + voiceDur * say.indexOf(phrase) / say.length`); it lands within a few hundred milliseconds, which
reads as in sync. If it must be exact, split the line in two.
