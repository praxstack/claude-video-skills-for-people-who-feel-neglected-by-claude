# The kai-paper look (the house default)

The look of the Segment trees 01 pilot (October 2026), which the owner called "perfect" and asked for as the default.
Ask for it by name ("make it in kai-paper"), or get it by naming no look at all. Every setting below is fixed, so two
films made in it look and sound like one series. The starter is in `assets/examples/kai-paper/` (`brief.md` and
`script.json` of the pilot, `say` in plain spoken words).

## The recipe

| Part | Setting |
|---|---|
| Tool skill | `handdrawn-js-video` (a canvas drawn every frame, rendered with Playwright) |
| Style | `STYLE_NAME = 'kai-paper'` in `source/style.js` (the template's default; record it with `vstate.py set style=kai-paper`): the `paper` style's warm cut-outs with torn white edges, tape and soft shadows, line work that boils 10 times a second, and every digit drawn in JetBrains Mono Bold |
| Theme | `original` (the kit's own palette; no `vstate.py set theme=...`) |
| Palette | paper `#F0E0C1` (deep `#E2C99D`, light `#FCF4E3`), cards `#FCF8EE`, ink `#24284A`; meaning colours accent `#E2603F`, cool `#1F9A86`, gold `#F0B23A`, lilac `#8A6BD0`, sky `#4F86D9`, good `#2F9A58`, bad `#D63D35`; highlight `rgba(255,208,70,.55)` |
| Fonts | Patrick Hand (body, captions), Caveat Brush (titles), JetBrains Mono (numbers, code, and every digit inside the other two) |
| Frame | 1920x1080, 30 fps |
| Voice | Kokoro-82M, voice `af_heart`, speed 0.95 (`meta.voice`, `meta.speed`); `lead` 0.3, `pad` 0.45, `sentence_pause` 0.3 |
| Captions | the kit's caption band: a paper label centred near the bottom, Patrick Hand 42 px (down to 32 to stay within two lines), ink `#24284A`; `cap` is the written form of exactly what `say` says |
| Sound | `music.py` mood `calm` (`meta.music`), a whoosh before each chapter; `mix.py` ducks the music under speech, loudness -16 LUFS, true peak -1.5 dBTP, AAC 192k |
| Camera | opens framed on the persistent subject (scale 1.12), pulls back to 1.0 when the structure grows above it; slow lean-ins on what the line is about (up to 1.05) |

`kai-paper` changes only the digits: its palette, sizes and textures are `paper`'s, token for token (the selftest
checks it). Patrick Hand's 7 has a crossbar and its 9 reads like a q, so `kit/type.js` draws 0-9 from JetBrains
Mono Bold inside hand and brush lettering, scaled to the lettering font's own digit height. Films that set `paper` render as
before.

## The script rules that made it work

- **One idea per film**, written in the brief's `One idea` section before anything else.
- **Picture first, term after.** An everyday picture carries the idea (a receipt with eight prices and a friend asking
  what items 2 to 7 cost) before any technical word ("segment tree", "node", "range query").
- **One persistent subject** stays on screen all film (the eight price cards); everything grows out of it.
- **One motion per line, never repeated line after line.** Each line's `show` names its own motion. The pilot's
  vocabulary: *appear* (cards drop in one by one), *select* (a bracket stretches over a range and those cards lift),
  *count* (a pencil steps across cards while a tally ticks), *combine* (a brace joins a pair and a box with its sum
  rises), *build* (numbers fly up and merge into the box above), *answer* (the covering boxes glow in turn and their
  numbers fly into the total).
- **Short spoken sentences**, mostly 6 to 16 words (the starter's longest is 19), each one caption of at most two
  lines.
- **`say` is plain spoken words** ("items two to seven", "eight plus nine equals seventeen"); `cap` keeps the digits
  and symbols ("items 2 to 7", "8 + 9 = 17"). The script gate enforces both, and `speechcheck.py` listens to every
  line.

## Making a film in this look

1. Follow `handdrawn-js-video`'s SKILL.md as usual; the template already sets `STYLE_NAME = 'kai-paper'`.
2. In the brief's `Style` section write `look kai-paper: handdrawn-js-video, style kai-paper, theme original`. Keep
   `One idea`, `Picture first` and `Persistent subject` as in the starter's `brief.md`.
3. Copy `meta` from the starter's `script.json` (voice, speed, music, fps, size, lead, pad, sentence_pause).
4. Make a 20 to 30 s pilot first and have a person listen to it before the full film.

## Standards every kai-paper film keeps

From the design team's review of the pilot (18 Oct 2026):

1. A problem before a term: the everyday picture carries the idea; the technical words can stay out entirely.
2. One world on screen: the persistent subject never leaves, and the new structure grows out of it.
3. The cost is visible: a counter, a stamp or a pile shows the slow way's cost; the payoff is a comparison you can
   read at a glance (4 vs 6).
4. One motion per line, each one different.
5. Physical, warm, made by hand: paper, tape, shadows, pencil, stamp. Warm mid-tones, no pure white or black.
6. Calm: slow lean-ins, music ducked under a 0.95 voice, short sentences, one idea in about 30 s.
7. Colour means something (the roles below). Decoration stays in the beige paper.
8. Captions are the voice word for word, on the paper label in the bottom band, never over the subject.
9. Numbers read the way a person says them.
10. Proof over adjectives: show a rendered, measured still or clip, not a description.

## Scene rules from the pilot's review (apply in every film)

The pilot was checked by eye at 11 s and 30 s. The digit fix is in the kit; the other five are how a film's
`scenes.js` is written.

| Pilot flaw | Rule |
|---|---|
| At 11 s the lean-in crops the title at the top edge | The title and other fixed furniture ride outside the camera (`screen(...)` layers, not `world(...)`); the title slides out when its corner is needed |
| At 30 s the tree's connector lines cut through "items 3-4" and "items 7-8" | Span labels go inside their box, left of the number, so the gap between levels holds only connectors |
| Patrick Hand's 7 has a crossbar and its 9 reads like a q | Done by the `kai-paper` style: every digit inside hand or brush lettering, captions included, is JetBrains Mono Bold (code cards were already mono) |
| The top half sits empty for the first 12 s while the subject lives low | The camera starts framed on the persistent subject (scale 1.12, centred on it) and pulls back to 1.0 when the structure grows above it |
| The punchline ("4 boxes, not 6 numbers") is small and low-contrast | The punchline is the largest, darkest text in its frame (Caveat Brush 66 px, ink, on its own taped label) and lands as the voice says it |
| Two warm highlights compete (orange outlines, a gold band, a gold sticky) | One colour per role: accent `S.accent` = the question (the bracket, "items 2 to 7 ?"), `S.good` = counted, gold = the answer (outlines in deep gold, the answer sticky). Stored boxes stay plain paper, so nothing else is gold |
