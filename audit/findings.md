# Audit findings log (raw, appended as found)

F1 [high, reproduced] voice.py crashes on a fresh machine: `import soundfile` at the top of main() runs before the
   need() auto-installer, so the documented "voice.py installs Kokoro" fails with ModuleNotFoundError: soundfile.
   Builder's machine already had soundfile. Repro: fresh container, python3 voice.py --project . -> traceback line 318.
F2 [medium, reproduced + fixed] music.py centred each chapter whoosh on the chapter start, so its tail covered the
   first 150 ms of every chapter's first word. ASR (Whisper base.en) heard "Brute force" as "Route force" in the final
   mix while the raw clip transcribed correctly. Fix: whoosh ends 0.1 s before the chapter's first voiceAt.
   Verified: hand-drawn mini mean WER 2.9% -> 1.4%, b1 now transcribed correctly.
O1 [observation] hand-drawn starter: b1 heading finishes drawing ~0.5 s before chapter end (hold < 1 s rule).
O2 [observation] narration pace 189 wpm overall at speed 1.05 (mini). Check against explainer norms.
F3 [high, reproduced + fixed] State machine did not catch stale earlier phases. Repro: finished project, reopen mix,
   edit a line's say+cap in script.json, then advance mix -> qa -> deliver: reached "complete" and packaged a
   script.json that no longer matches the film, while `check voice` FAILS. state-machine.md claimed "Gates compare
   hashes, so you cannot skip a stale phase by accident." Fix: vstate.py revalidate() re-runs every done gate on
   status/advance/report and sends the project back to the first one that fails. Verified on the repro and on an
   untouched complete project (still complete).
O3 [observation] any script.json edit (even an sfx cue) changes timing.json and makes the render stale: an
   audio-only tweak costs a full re-render (2 h for Three.js). Not fixed; documented.
F4 [high, measured] quality-bar.md says "Nothing under 26 px" and "Contrast at least 4.5:1", but no gate checks
   either, and every starter breaks both. New offline check legibility.py (RapidOCR boxes + own glyph/contrast
   measurement, calibrated within 3-8% size / 4% contrast on rendered Inter + JetBrains Mono text) found, across the
   nine starters' review stills: handdrawn 89 failing texts (code lines at 1.7-2.5:1 on paper), gsap 47, hyperframes
   80 (mini-graph labels 12 px), remotion 39, revideo 29, theatrejs 41, motion-canvas 108, manim 44, threejs 14.
   Typical: edge weights 21-24 px, SRC/DST chips 18-19 px, header bars ~19 px, dimmed code context 3-3.9:1.
   Fix: legibility.py added to shared/scripts, visuals gate now FAILs until 0 texts fail; all tool hints updated.
   Revalidate (F3 fix) correctly sent the finished hand-drawn project back to visuals.
O4 [false alarm, checked] Theatre.js title badge read "LEETCODE 781" on a downscaled sheet; at full size it is 787.
   Still a minor breach of the bar's own digit rule (display font for a number that matters).
R1 research memo from the research agent received 04:32 UTC (skills evals, security, no-reference video metrics,
   offline TTS metrics, keeping quality up). Raw transcript: research-raw.output.
F5 [high, reproduced + fixed] hyperframes-video and revideo-video SKILL.md frontmatter is invalid YAML (a plain
   description containing ": "). Claude Code loads it leniently (trigger eval passed), but strict parsers reject it:
   the skills CLI listed 8 of 10 skills (reported by the builder thread). My own first static check used a regex
   and MISSED it; caught only by yaml.safe_load. Fix: reworded both descriptions; build_dist.py now rejects
   frontmatter that is not valid YAML (PyYAML, or a fallback check for ': ' / ' #' in plain values).
S1 [medium, fixed + tested] Kokoro model downloads had no integrity check (CWE-494). Now pinned SHA-256, verified
   after download and on cached files (marker), refused + deleted on mismatch; KOKORO_ALLOW_UNPINNED=1 opt-out.
S2 [low, fixed] runtime pip installs unpinned. Now kokoro-onnx==0.6.1, soundfile==0.14.0, edge-tts==7.2.8
   (untested here, endpoint blocked), piper-tts==1.8.0 (untested, HF blocked), rapidocr-onnxruntime==1.2.3,
   numpy>=1.24. Transitive deps still float.
S3 [medium, demonstrated + fixed] voice.py --emit x.py wrapped JSON in r'''...''': a caption containing
   x''' if print(...) else r''' ran code when the timing file was imported (demonstrated). Now repr().
S4 [low, demonstrated + fixed] capture.mjs file server: prefix test let /..%2Fsource-old/x read a sibling folder;
   ACAO * let any page read served files. Now path.relative check, no CORS header. gsap_check.mjs has the same
   prefix test (fix after the gsap worker is done).
S5 [info, accepted] --no-sandbox: Playwright launches Chromium without the sandbox by default anyway; pages are
   the user's own local files. Documented, not changed.
S6 [low, fixed] CI: permissions contents:read, checkout persist-credentials:false, selftest step. Actions still
   pinned by tag, not SHA (recommendation).
S7 [low, accepted] npm advisories: revideo 6 (xmldom 0.9.10 pinned exactly by speech-rule-engine via MathJax;
   braces/micromatch/fast-glob no fix), motion-canvas 9 (same + vite 5.4.21/esbuild 0.21.5 dev-server issues, no
   fix inside Motion Canvas's vite range). npm audit fix (non-force) changes nothing. Dev server is localhost-only
   during renders; inputs are our own files.
S8 [ok] vendored opentype.min.js == npm opentype.js@2.0.0 (sha256 b39d7bf9...); vendored WOFF fonts == @fontsource
   5.3.0 tarballs.
S9 [ok] pip-audit: no known vulnerabilities in the Python set (kokoro stack, rapidocr, Manim requirements).
   Secret scan (regex, tree + full history): none.
T1 trigger eval: 20 queries (3 generic, 9 tool-named, 8 near-misses), 1 run each, clean env: 20/20 correct.
   Router defaults to hand-drawn when no tool is named. pass^1 only (cost $2.69); not pass^3.
T2 edge_voice_swap.py with an edge_tts test double (Kokoro clips as mp3): same duration, -16.1 LUFS, line onsets
   within 2-7 ms of the original. Real edge-tts voices untested (endpoint blocked).
F6 [measured] The two fresh-session test films (made by new sessions using only the skills) also break the text
   rule: GSAP LC739 69 of 209 sampled texts fail (smallest 16 px; code comments at 1.8-1.9:1), Manim LC70 64 of
   206 (labels down to 7-14 px, some may be mid-animation since frames were sampled every 10 s; code comments at
   2:1). So the defect reached real films, not just the starters. Now caught by the visuals gate.
F7 [medium, seen in frames] Chapter cards overlap chapter content in two kits (independent check of the workers'
   silent renders, 10 fps sheets in audit/transitions/): hand-drawn ch2 and ch4 (card stays ~0.8 s over the ladder
   panel / tree while they draw; caption appears under the card), Remotion ch2 and ch4 (ladder rows / tree drawn
   under the band before it has slid out). GSAP's kit is clean (content appears after the card leaves). Sent to
   both workers to fix in the kits; the same class as the GSAP LC739 test-film overlap.
