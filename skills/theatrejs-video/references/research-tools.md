# Research tools: checks and readings before any render

Four small scripts in `scripts/`. All run offline in about a second (except `factsheet.py fetch`, which downloads
one page), read `script.json`, `brief.md`, `factsheet.json` and `cost-log.json`, and cost no tokens. Only `factsheet.py fetch` and `render` (into the film folder, never through a symlink), `filmcost.py --md` and `filmcost.py --set-cost` (the path you give) write a file. They exist
because 42 of the 43 redos in the October cost audit could have been caught before the full render, and because
"cheap enough for 300-film courses" was a target with no reading.

| Tool | Question it answers | Fails (exit 1) when |
|---|---|---|
| `numcheck.py script.json` | Is every sum, product, percentage and power written in a `cap` right? | an equation is wrong; `"math_ok": "<why>"` lists it instead |
| `intuition_lint.py script.json brief.md` | Does the viewer see the idea work before hearing its name (C36)? | a term from the brief appears before the naming chapter or in the first line; `"term_ok": "<why>"` lists it |
| `factsheet.py check script.json` | Is every real-world number (year, %, 1000 or more, number with a unit) cited, and is the quote on the saved page? | a number has no claim, a quote is not in the snapshot, a snapshot changed or has no hash, a source is not a named public https address (IP literals, localhost and internal-looking names are refused), a snapshot is not under `sources/`; `"fact_ok": "<why>"` excuses a line about the film's own example |
| `filmcost.py DIR` | What does a film cost per minute, and how many pass first time? | exit 1: the batch is over `--target-per-min` (default 0.75). Exit 2: INCOMPLETE, meaning fewer than `--batch` films (default 10), a film with no dollar cost or no first-pass fields, or an unreadable log. Only WITHIN BUDGET exits 0 |

## When to run them

`vstate.py` runs all four before any full render, so nobody has to remember them:

- The **script gate** runs `numcheck`, `intuition_lint` and `factsheet`, and every later `advance` runs that gate again,
  so an edit after voicing is caught too.
- The **visuals gate**, the last one before the render, reads `cost-log.json` with `filmcost` and prints the dollars so
  far. Over the target (`vstate.py set cost_per_min=<usd>`, 0.75 by default) is a warning, never a block.
- `vstate.py init` writes `cost-log.json`, and `advance` keeps the film's length, gate retries and number of full renders
  in it. The other fields are yours; they stay `null` until you fill them in.

They block a project started with `vstate.py init` under contract version 3 or later. A project that is older gets the same
findings as warnings. Two findings are always warnings: a number that has no source but is in the brief's Facts (cite it, or
say it is the film's own with `fact_ok`), and, in a `dsa-5part` film whose brief has no `## Terms` and whose script has no
`meta.name_chapter`, a quoted word used early (the format decodes the problem's own words first).

Run them by hand while you write, and run `filmcost.py` on the course folder for a batch.
Exit codes: 1 means a check failed (or, for `filmcost`, over budget), 2 means the input could not be read or judged, or the batch is INCOMPLETE (a message says why), 0 means all clear.
A reason (`math_ok`, `term_ok`, `fact_ok`) needs at least two different letters or digits; a blank or invisible one does
not count.

## numcheck

Understands `+ - x * × · / ÷ ^`, brackets, `N% of M`, negative numbers, `1,000`, `1 000` and `1,00,000`, chains (`3 - 1 - 0.5 = 1.5`) and a
value that is an expression. A plain `=` must match exactly when the answer has an exact decimal form (`7/2 = 3.5`);
only an endless decimal may be rounded, to at least one decimal (`1/3 = 0.33`; `2/3 = 1` needs `≈`). `≈` allows 2% of the
computed value, or the value rounded as written. One unit, currency or scale word is carried through
(`2 km + 3 km = 5 km`, `$2 x 3 = $6`). These are skipped and counted, never failed: algebra (`x = 3`, `2x + 2 = 8`), mixed
units (`10 km / 2 hours`, `60 minutes = 1 hour`), decimal commas (`1,5`), a range (`2020-2025 = 5 years`), a division answered with its true whole part when the caption says
`remainder`, `left over`, `rounded` or `r1` after it (`10 / 3 = 3 remainder 1`), an equation right after a word that
may change what it means (`binary 1 + 1 = 10`; plain lead-ins such as `So 2 + 2 = 5` are read), a scale word only
in the answer (`1920 x 1080 = 2.07 million`) and non-ASCII digits. An "x" is a times sign only between numbers. A running
total written with `=` (`3 + 4 = 7 x 2 = 14`) fails, because 3 + 4 is not 7 x 2: write two equations. The checker does not guess at other wording: a sum
in another base (`1 + 1 = 10 in binary`, `9 + 5 = 2 (mod 12)`) or a remainder said another way fails until the line gives `math_ok` a reason.

## intuition_lint

`cap` and `say` are read, not `show`. Plural and verb forms count (weight, weighted; probability, probabilities; stop,
stopped; a word of three letters does not double its last, so "mapped" is not read as "map"). Terms come from the brief's `## Terms` section (one per line or comma separated; list marks, bold and an explanation after a colon are ignored; "None" means the film names nothing), else from the double-quoted words
in `## Picture first` (the dl-01 brief lists its five terms there), else `--terms`. The naming chapter is
`meta.name_chapter`, `--name-chapter`, or the last chapter; a number that is no chapter is refused. It warns when a listed term is never named, when no line
before the naming chapter asks a question with `think`, and when no terms were given (so a silent pass is visible).
Run on the dl-01 remake script it passes: "neuron", "input", "weight", "bias", "sigmoid" come only in chapter 3.

## factsheet

`factsheet.json` sits beside `script.json`:

```json
{"sources": [{"id": "s1", "title": "Apollo 11", "url": "https://...", "accessed": "2026-10-23",
              "snapshot": "sources/s1.txt", "sha256": "..."}],
 "claims":  [{"line": "h4", "number": "1969", "source": "s1", "quote": "landed on the Moon in 1969"}]}
```

`factsheet.py fetch --id s1 --url https://... --title "Apollo 11"` saves the page text to `sources/s1.txt` and prints
the source entry (with today's date and the snapshot's hash) for you to paste in. Read the page, copy the sentence that
says the number into `quote`, then `check`. `render` writes `factsheet.md`, a one-page table for the reviewer.
A quote is matched after collapsing case, spaces and curly quotes, so copy it as printed, with the words round the number: a quote that is only the number is refused. A number stated twice on
a line needs two claims. Numbers with a scale in words ("half a million", "three billion") count as facts too.

## filmcost

Reads every `cost-log.json` under the paths you give. The fields it needs are listed in runbook step 9; a film with no `film_length_s` has no per-minute cost and is reported as unpriced. A film's dollars come from `session_cost_usd`, or, if that is
null, from `usage` token counts at list price (labelled "from tokens"; all four counters are needed). A cost that is there but
malformed, half a render, or a missing counter leaves the film unpriced or unjudged. Copies of one log count once. A session cannot read its own bill, so record
it afterwards with `filmcost.py --set-cost film/cost-log.json 12.34`. A film is first-pass when it had one full
render and no redo after the owner watched. The first-pass yield only counts against the budget once `--batch` films
are logged. Use `--md report.md` for a page to hand to the owner.
