# Audit evidence (2026-10-07)

Independent re-verification of the ten skills, done by a session that did not build them. The report page is
`report/report.html` (built by `report/gen_report.py` from `report/data.json`); the raw log is `findings.md`.

- `findings.md`: every defect and observation in the order found, with the reproduction and the fix.
- `research-memo.md`: how Agent Skills are evaluated and secured, with sources; applied in the report's method.
- `legibility-before/<tool>.json`: `legibility.py` output on the nine starters' review stills before any fix
  (the fixed numbers are in each run's `stills/legibility.json`, summarised in `report/data.json`).
- `calib/`: the pages, screenshots and probes used to calibrate `legibility.py` (size within 3-8%, contrast ~4%).
- `trigger/`: the 20-query triggering eval (`queries.json`, the clean-environment runner, the scorer, results).
- `transitions-after/`: 12-frame strips around every chapter change of the fixed films.
- `report/crops/`: the same C++ still per tool before and after, as marked by `legibility.py` (red = failing).
- `audio_eval.py`: Whisper WER + DNSMOS + pace + voice-over-bed, used on every delivered film.
- `*-legibility.txt`: the two fresh-session test films (LC739 GSAP, LC70 Manim) sampled every 10 s.

Scripts here were run from the audit's own workspace (`/home/claude/work/...` paths); they are kept for the record,
not as tools of the skills.
