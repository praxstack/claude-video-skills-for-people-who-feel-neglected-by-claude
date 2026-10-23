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

Runbook step 2, right after the script gate: `numcheck`, `intuition_lint`, and `factsheet check` if the film states a
real-world number. Runbook step 9: `filmcost.py` on the film folder (and on the course folder for a batch).
Exit codes: 1 means a check failed (or, for `filmcost`, over budget), 2 means the input could not be read or judged, or the batch is INCOMPLETE (a message says why), 0 means all clear. None of
them is wired into `vstate.py` yet, so a pass is something the maker reports, and the reviewer re-runs.

## numcheck

Understands `+ - x * × · / ÷ ^`, brackets, `N% of M`, negative numbers, `1,000`, chains (`3 - 1 - 0.5 = 1.5`) and a
value that is an expression. A plain `=` must match exactly when the answer has an exact decimal form (`7/2 = 3.5`);
only an endless decimal may be rounded (`1/3 = 0.33`). `≈` allows 2%. Algebra (`x = 3`, `2x + 2 = 8`), units (`2 km`), currency, scale words (`2.07 million`) and non-ASCII digits are
skipped and counted, never failed. A range hyphen reads as minus, so a caption like "2020-2025 = 5 years" needs
`math_ok`. An "x" is a times sign only between numbers.

## intuition_lint

`cap` and `say` are read, not `show`. Plural and verb forms count (weight, weights, weighted, weighting). Terms come from the brief's `## Terms` section (one per line or comma separated), else from the double-quoted words
in `## Picture first` (the dl-01 brief lists its five terms there), else `--terms`. The naming chapter is
`meta.name_chapter`, `--name-chapter`, or the last chapter. It warns when a listed term is never named, when no line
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
A quote is matched after collapsing case, spaces and curly quotes, so copy it as printed.

## filmcost

Reads every `cost-log.json` under the paths you give. The fields it needs are listed in runbook step 9; a film with no `film_length_s` has no per-minute cost and is reported as unpriced. A film's dollars come from `session_cost_usd`, or, if that is
null, from `usage` token counts at list price (labelled "from tokens"). A session cannot read its own bill, so record
it afterwards with `filmcost.py --set-cost film/cost-log.json 12.34`. A film is first-pass when it had one full
render and no redo after the owner watched. The first-pass yield only counts against the budget once `--batch` films
are logged. Use `--md report.md` for a page to hand to the owner.
