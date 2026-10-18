# Voice and audio

## Contents
- The rule this file exists for
- The engine ladder
- Reading numbers right, and listening (spoken.py, speechcheck.py)
- Kokoro voices
- Edge voices for the person's laptop
- Music and effects
- The mix
- When something really is blocked

## The rule this file exists for

On 2026-10-06 a person asked for an explainer video and was told a natural voice could not be baked into the
file. That was false: Kokoro runs offline in the same sandbox. The person had to push back before getting what
was possible all along, and read the gap as being treated as someone who did not deserve full effort. So:

- Every video ships with a natural voice baked into the MP4. Never a silent video with a "voice toggle", never
  browser `speechSynthesis` (it sounds robotic), never "add your own voice-over".
- Never tell the person a capability is impossible until you have tried the alternatives below and recorded
  them with `vstate.py limit ... --tried ... --tried ...`. The gate makes you name at least two attempts.
- When something is limited by the environment (a blocked host, no GPU), say exactly that, in one sentence, and
  say what you did instead.

## The engine ladder

`voice.py --engine auto` (the default) tries these in order and records what failed in `timing.json.fallbacks`.
An explicit `--voice` is tried first with the engine it belongs to (`en-IN-NeerjaNeural` is edge-tts, `af_heart`
Kokoro, `en_US-lessac-medium` Piper). One engine must voice every line: the voice gate reads each clip's own record,
and a robotic clip left from an `--allow-robotic` run is voiced again, not reused, by a natural run.

| Engine | Where it works | Notes |
|---|---|---|
| **kokoro** (Kokoro-82M, `kokoro-onnx`) | Everywhere, offline, CPU | Downloads `kokoro-v1.0.onnx` (325 MB) and `voices-v1.0.bin` from github.com/thewh1teagle/kokoro-onnx releases (model-files-v1.0) to `~/.cache/kokoro` once. About 0.5 s of compute per spoken second on 4 cores. |
| **edge-tts** (Microsoft neural voices) | Laptops and most networks | Blocked in the cloud sandbox (speech.platform.bing.com). Best voice catalogue, including Indian English. |
| **piper** (`piper-tts`) | Offline once its model is downloaded | Voice model from huggingface.co/rhasspy/piper-voices at tag v1.0.0, checked against the MD5 rhasspy publishes (blocked in Claude Code cloud as of 2026-10-07). Slightly flatter than Kokoro. |
| espeak-ng | Last resort only | Robotic. `voice.py` refuses it without `--allow-robotic`, and the voice gate refuses it unless a `vstate.py limit --kind voice` names two things tried and `vstate.py set allow_robotic=yes` is recorded. |

If `pip install` fails, check the proxy/network message, retry, try `--user`, try a different index only if the
person's environment allows it. If the model download fails, try `curl -L` (voice.py does), then a mirror the
person can reach, copied into `KOKORO_DIR`. voice.py checks both files against SHA-256 values pinned in the script
and refuses any other build; to use one anyway (your own mirror, a newer release), set `KOKORO_ALLOW_UNPINNED=1`,
and say so in NOTES.md. Each attempt goes into `--tried`.

## Reading numbers right, and listening (spoken.py, speechcheck.py)

Nobody in the pipeline can hear, so a misread went out unnoticed: Kokoro read "0.5." as "zero. five", dropped ">"
without a sound ("y > 0.5" came out "y zero point five"), and "1 / (1 + e −s)" became "one slash one plus e minus
s". Two steps now stand between `say` and the viewer:

- **spoken.py** (run by voice.py on every line, before any engine) spells out what the engines garble: decimals
  and signs ("-0.5" -> "minus zero point five"), comparisons (`>`, `<=`, `≠`), `a[i]` -> "a of i",
  `log2(8)` -> "log base two of 8", `x/y` and `(a + b)/2` -> "over", `->` -> "to", `=` -> "equals", powers,
  `O(...)` -> "order ...", `n % 2` -> "n modulo 2", `!visited` -> "not visited", `$3.50` -> "3 dollars and 50
  cents", `$5M` -> "5 million dollars". It guesses only where it is sure, because a wrong guess is spoken wrong and
  then heard as said. A spaced dash between maths atoms (`x - 1`, `t2 - t1`, `dp[i] - dp[j]`, `f(n - 1)`) or
  between names in a formula (`mid = low - high`, `n = len - 1`) is "minus", and so is `n-1` or `k-1` written
  without spaces; before a word like "and", "which" or "not" it is an em dash. `-x` is "minus x" after `=`, `(`,
  `*` or "equals"/"times"/"plus". `n!` is "n factorial" (a number only before `=` or "is": "part 2!" ending a
  sentence is an exclamation, and "3! ways" fails the gate: write "3 factorial ways"), `x -= 1` "x minus equals 1", `&&` "and", `1e-3` "1 times ten to the minus 3", `$2m` "2 million
  dollars", `¥500` "500 yen", `±5` "plus or minus 5". A line in another language (`meta.lang`) reaches its engine as written. Whatever is still uncertain
  fails the script gate and asks for words: a `/`, `<`, `>` or `*` left over (`int *p`, `3/15`), a dash it could
  not place ("len - 1", "18 - 25", "2 - 3 times", "5s - 10s", "Step 1 - sort", `max-depth=3`: write "minus",
  "to" or an em dash), `n-k`, a `-g` or `-l` after a word or starting a line (a sign or a flag), a price it could
  not read (`$1.234`, `CN¥500`, `¥3.50`, `₹500`, `50¢`; espeak-ng, the Hindi reader, drops "₹"), a bare `&` (`a&b`: write "a and b" or "a bitwise and b"), a C++ stream (`cout << x`: write "print x"), a slice `a[1:3]`, `mask^flag` or `idx^1` (XOR?), `a>>>b`, a ternary
  (`c ? a : b`, `a>b?a:b`) or `a ?? b`, `x<-1` (less than minus 1, or R's arrow?), a lone `count--`, `hi-- until`, a `--flag`,
  `A @ B` or `Q@K.T`, a `!!` stuck to a word (`return!!ok`), `-(x)`, Python's `n := len(a)` and `x ??= y`,
  `A @= B`, Rust's `1..=5`, `fn?.()`, a factorial on a name (`count! = 120`), C++'s `a <=> b`, JavaScript's unary plus (`n = +value`) and spread (`fn(...args)`), Rust's `parse()?` and macros (`println!(x)`, `vec![1, 2]`: heard "printlin, x"), a Python decorator (`@cache`: heard "a cache"), and a shell redirect (`echo hi > out.txt`, `echo hi 2>out`, `2>&1`, `>> run.log`); `(n-1)!` reads "(n minus 1) factorial". `x %= 2` reads "x modulo equals 2".
  `!!value` reads "not not value", `i++`, `i--;`, `i--.`, `i-- > 0` and `--i > 0` read "plus plus" and "minus minus", `x <<= 1` "x shift left equals
  1" (`m >>= f` fails); a name onto a number inside `[...]` (`dp[amount-1]`) reads "minus", and so does an index or
  size name in a call or after `=` (`f(len-1)`, `j = idx-1`); any other name there (`solve(rows-1)`, `= utf-8`),
  or a lower-case name after equals, than or at most (`end equals size-1`, `i <= rows-1`), fails the gate. In prose, `top-5` and `COVID-19` are names and are left as written.
  `python3 spoken.py "a line"` prints the spoken form and the comparison words.
- **speechcheck.py** listens: it transcribes every clip in `voice/lines/` with faster-whisper (offline, CPU,
  installed on first use) and compares it word by word with the spoken form, numbers as words, so "0.5" and "zero
  point five" match. A line fails when a number, sign, comparison, factor ("twice", "double"), unit of money, share, time, size,
  length or weight next to a number ("500 dollars", "50 percent", "5 seconds", "8 GB"; "500 dollar", "5 lbs", "three
  pounds fifty" for £3.50, "5S" and "8 gigabytes" are the same), a word heard as its opposite (minimum as maximum,
  invalid as valid, add as subtract, left as right), a bound on a number ("up to five", "at most 5", "5 or more") or a
  count word ("both", "single", "a pair") heard without it, "not", "no" or "never", or the ordinal "second" ("the second element", not "wait a second" or "in a
  second we") differs, or when more than a quarter of its
  words do (in Japanese and Chinese, every character counts as a word); a slip on an ordinary word that sounds like a number ("to", "for", "one of these") or like "no" ("know") is only a word error, and "no one", "noone" and "no-one" are one word.
  It writes `voice/speech-check.json`, and the voice gate needs that report to cover the current clips and words:
  re-run it after any re-voice (`--only id1,id2` re-hears just those). The gate also checks that
  `voice/narration.wav` was built from those same clips, by the current timing.json, and is the file voice.py wrote (`voice/narration.json`): a clip or narration replaced by hand, or a run stopped before timing.json was written, needs
  `voice.py --only-timing` to rebuild the narration. The gate judges each line again from the
  report's evidence and the current `speech_ok`, at 0.25, whatever `--max-wer` a run used. A film in another
  language is heard with the multilingual `small` model in that language; its number words ("dieciséis",
  "vingt et un", "duemilauno") compare as the numbers they say, in Spanish, French, Italian and Portuguese, and
  one dropped altogether ("Hay cinco nodos" heard "Hay nodos") fails, unless it is also an everyday word ("un", "sei").

  ```bash
  python3 $SKILL/scripts/speechcheck.py --project .
  ```

  Fix a failing line by spelling the number or symbol out in `say` the way it should sound, re-voice, check again.
  Only when you listened and the clip is right but whisper keeps mishearing it (a name, a single letter), add
  `"speech_ok": "<why>"` to that line: it is listed, not failed.
- If faster-whisper truly cannot install here (no wheel for this Python, pip and the mirrors blocked), record it
  with two attempts, `vstate.py limit "faster-whisper cannot install" --kind speech --tried "..." --tried "..."`,
  and listen to the clips with a number in them yourself; the voice gate then warns instead of failing, and the
  limit goes into NOTES.md.

## Kokoro voices

Set in `script.json` `meta.voice` / `meta.speed` (or `--voice/--speed`). The examples use 0.95: at 1.0 to 1.05
with sentences run together, the LC 787 narration measured 4.2 syllables a second (about 189 words a minute on
its short numeric words), faster than a teacher talks. `voice.py` now voices each sentence separately and
joins them with `meta.sentence_pause` (default 0.3 s, `--sentence-pause`); with speed 0.95 that measured 3.9
syllables a second. Judge pace in syllables a second (3.5 to 4.0 for teaching), not words a minute: digits and
one-syllable words inflate wpm.

| Voice | Character | Proven on |
|---|---|---|
| `af_heart` | Warm American female, the best all-rounder | LC 787 in Revideo, HyperFrames, hand-drawn, Three.js |
| `am_michael` | Calm American male | LC 787 in Manim |
| `af_bella`, `af_nicole`, `af_sarah` | Other American female | |
| `am_adam`, `am_eric`, `am_liam` | Other American male | |
| `bf_emma`, `bf_isabella`, `bm_george`, `bm_lewis` | British (lang en-gb chosen automatically) | |
| `hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi` | Kokoro's Hindi voices | Run with `--lang hi` for Hindi narration; they also run on English text (lang en-us). Not yet judged by ear: render a 10 s sample and let the person choose before voicing a whole film. |

Other languages: `--lang es|fr-fr|it|pt-br|ja|cmn` with the matching voice prefix (e, f, i, p, j, z).

Pronunciation: Kokoro reads what you write. Spell symbols and numbers in `say` (script-format.md). If a word
comes out wrong, respell it phonetically in `say` only (`"Dijkstra"` reads fine; `"memoize"` may need
`"memo-ize"`). Re-voice a single line by editing its `say`; the cache re-synthesizes only changed lines.

## Edge voices for the person's laptop

Every delivery includes `edge_voice_swap.py`, `timeline.json` and `bed.m4a` (music + effects without voice), so
the person can re-voice the film with any Microsoft neural voice on a machine where edge-tts works:

```bash
pip install edge-tts
python3 edge_voice_swap.py en-IN-NeerjaNeural          # or en-IN-PrabhatNeural, en-US-AriaNeural, en-GB-SoniaNeural
python3 edge_voice_swap.py en-IN-PrabhatNeural film.mp4  # name the MP4 when the folder has several
```

It voices each line at its original start time and speeds a line up (at most 1.35x, then re-spoken up to 25%
faster) only if it would overlap the next line or, for a question, run past where the film's own voice ended, so the
think countdown stays silent. If a line still cannot fit, it writes nothing and names the line. Otherwise it mixes the
voice over the bed and writes a new MP4 named after the voice. Mention this in the final message.

## Music and effects

`music.py` synthesizes everything in numpy (no downloads, no licensing questions):

- Moods: `calm` (Cmaj7 to Am7 to Fmaj7 to G6 pad with soft keys and bass, 76 bpm), `piano` (felt piano in D, 72
  bpm), `pulse` (Am F C G pad with an arpeggio, more drive), `none`.
- The bed thins during think pauses and swells at chapter starts; a whoosh lands on every chapter change
  (`--no-whoosh` to drop); `--chime` adds a two-tone chime at every chapter change too.
- Per-line effects from `script.json` (`"sfx": [{"at": 0.4, "kind": "pop"}]`): whoosh, pop, chime, tick, click,
  thud, rise. Use them on visible events: a node appearing (pop), a counter ticking (tick), the answer landing
  (chime), a rejection (thud).

Numpy gotcha: smooth long envelopes with cumulative sums. `np.convolve` with a 0.5 s window over a 6-minute
48 kHz signal effectively hangs.

## The mix

`mix.py` normalizes the voice, ducks the music under it (about 60% while speaking), places the effects, and
muxes with the silent render:

- music -17 dB, effects -12 dB under the voice by default (`--music-db`, `--sfx-db`, `--duck`).
- `loudnorm I=-16:TP=-1.5:LRA=11`, AAC 192k, `yuv420p` (Remotion writes yuvj420p, which some players reject; mix
  re-encodes when needed), `+faststart`.
- Writes `audio/bed.m4a` for the voice swap.

`qa.py` then measures the result: -18 to -14 LUFS, peak at most -0.5 dBFS, and every line's voice found within
0.12 s of its planned time (cross-correlation against its clip).

## When something really is blocked

1. Try every rung of the ladder and every mirror you can reach.
2. Record it: `vstate.py limit "edge-tts blocked" --kind voice --tried "edge-tts: 403 from speech.platform.bing.com"
   --tried "kokoro worked: used instead"` (a limit can record what you did instead).
3. Tell the person in one sentence which limit came from the environment and what the film uses.
