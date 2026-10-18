# Segment trees 01, "A tree of sums" (the kai-paper starter)

This is the brief of the 31 s pilot that set the kai-paper look (references/kai-paper-look.md). Copy its shape for
a new film in the look: write `One idea`, `Picture first` and `Persistent subject` before anything else.

## Topic
Segment trees, lesson 1: why storing the sums of pairs, quarters and halves ahead of time makes any range total
cheap. A 25-30 s pilot of the film's opening, made so a person can hear and see it before the full film renders.

## Audience
Someone preparing for interviews: knows arrays and loops, has never built a segment tree.

## Format
general. Pilot: the opening ~30 s only (6 lines). The full film is about 3 minutes.

## One idea
Write down the totals of pairs, pairs of pairs and so on ahead of time, and any range total becomes a handful of
stored boxes instead of every number.

## Picture first
A shop receipt with eight prices, and a friend who keeps asking what items 2 to 7 cost together. The words
"segment tree", "node" and "range query" come only after the picture has done the work (not in the pilot).

## Persistent subject
The receipt's eight price cards [5, 8, 6, 3, 2, 7, 2, 6]. They stay on screen; the boxes of sums grow out of them.

## Style
look kai-paper: handdrawn-js-video, style kai-paper, theme original. Warm paper cut-outs, Patrick Hand lettering,
every digit in JetBrains Mono. One motion per event: cards drop in (appear), a bracket spans the asked range
(select), a pencil walks the cards while a tally ticks (count), cards slide together and a box rises (combine),
boxes merge upward (build), four boxes glow and their sums fly to a total (answer).

## Facts
Prices [5, 8, 6, 3, 2, 7, 2, 6]. Items 2 to 7 (1-based) are 8, 6, 3, 2, 7, 2: six numbers, total 28.
Pair totals 13, 9, 9, 8; quarter totals 22, 17; whole 39. Items 2 to 7 = item 2 (8) + items 3-4 (9) + items 5-6 (9)
+ item 7 (2) = 28: four stored boxes. Checked by hand and with Python: sum([8,6,3,2,7,2]) == 28.

## Output
1920x1080, 30 fps, Kokoro af_heart at 0.95, -16 LUFS, captions drawn in the bottom band. Deliver to deliver/ in
the project.
