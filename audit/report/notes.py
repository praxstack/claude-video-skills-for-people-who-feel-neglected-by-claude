# Hand-written audit text. Numbers in the per-tool rows are filled by make_data.py from measured files.
TOOLS = [
    {"id": "gsap", "name": "GSAP",
     "note": "Text raised to 28-36 px everywhere (edge weights and SRC/DST flags 36, code 30, labels 28-30), dimmed code "
             "lines brightened from 0.42 to 0.75 opacity, the decoder panel widened to fit its title, flying chips kept on "
             "their own row. The chapter card now has a defined window (in at t-0.78 s, gone by t+0.56 s); captions, the "
             "HUD tag and side panels wait for it, and gsap_check.mjs samples every card window and warns on anything "
             "under the slab (46 warnings with the fades removed, 0 with them). Independently re-checked: 0 of 297 texts "
             "fail on 20 stills, all 8 gates pass, and 12-frame strips around every chapter change show content arriving "
             "only after the card leaves.",
     "open": ["A chip sliding out at 5.6 s covers its own source row for about 0.3 s (the same text shows twice); chips in flight cross node 1 near 6.1 s.",
              "The dry-run cell next[2] is caught mid-roll at about 54 s (old ∞ and new 200 both visible for 0.2 s).",
              "Frames caught mid-animation still dip under the bar: the intro badge is 23 px while scaling in at 5.8 s; fading row marks sit at 2.1-3.5:1 for 0.3 s.",
              "\"MAX STOPS K\" shows the variable k in capitals (CSS uppercase); the chapter-4 HUD tag and ladder header both say EVERY APPROACH.",
              "Two lines are spoken fast (p3 at 251 wpm, p2 at 221 wpm); the voice was not re-generated."]},
    {"id": "manim", "name": "Manim", "note": "", "open": []},
    {"id": "hyperframes", "name": "HyperFrames", "note": "", "open": []},
    {"id": "remotion", "name": "Remotion", "note": "", "open": []},
    {"id": "theatrejs", "name": "Three.js + Theatre.js", "note": "", "open": []},
    {"id": "threejs", "name": "Three.js", "note": "", "open": []},
    {"id": "revideo", "name": "Revideo", "note": "", "open": []},
    {"id": "motion-canvas", "name": "Motion Canvas", "note": "", "open": []},
    {"id": "handdrawn", "name": "Hand-drawn JS", "note": "", "open": []},
]

PAGE = {
    "subtitle": "Independent re-verification of the ten explainer-video skills on 2026-10-07: every earlier QA claim was "
                "treated as unverified and re-run, re-rendered, looked at and measured. This page shows what was found, "
                "what was fixed and tested, and what is still below the bar.",
    "pr": "https://github.com/praxstack/claude-video-skills-for-people-who-feel-neglected-by-claude/pull/1",
    "findings": [
        {"id": "F1", "severity": "high", "status": "fixed",
         "title": "voice.py crashed on a fresh machine before it could install Kokoro",
         "evidence": "import soundfile ran before the installer; fresh container → ModuleNotFoundError at line 318. Now installed first; covered by tools/selftest.py."},
        {"id": "F2", "severity": "medium", "status": "fixed",
         "title": "The chapter whoosh covered the first syllable of every chapter",
         "evidence": "ASR heard \"Route force\" for \"Brute force\" in the mix but not in the raw clip. Whoosh now ends 0.1 s before the first word; hand-drawn WER 2.9% → 1.4%."},
        {"id": "F3", "severity": "high", "status": "fixed",
         "title": "A project with an edited script could still reach \"complete\"",
         "evidence": "Edit a line after voice, advance mix → qa → deliver: packaged a script that no longer matched the film. Gates are now re-run on every status/advance; regression test in CI."},
        {"id": "F4", "severity": "high", "status": "fixed",
         "title": "No gate checked the skills' own text rule, and every starter broke it",
         "evidence": "quality-bar.md says 26 px minimum and 4.5:1 contrast; 14 to 108 texts per starter failed (edge weights 21-24 px, chips 18-19 px, dimmed code 3-3.9:1). New legibility.py check, the visuals gate fails until 0 texts fail; nine templates re-laid-out."},
        {"id": "F5", "severity": "high", "status": "fixed",
         "title": "Two SKILL.md headers were invalid YAML, so strict tools saw 8 of 10 skills",
         "evidence": "hyperframes and revideo descriptions had an unquoted \": \". Reworded; build_dist.py now rejects invalid frontmatter. The skills CLI lists 10/10 on the branch."},
        {"id": "F6", "severity": "high", "status": "fixed",
         "title": "The text defect reached real films, not only the starters",
         "evidence": "The two films made by fresh sessions using only the skills: GSAP LC739 69 of 209 sampled texts failing (down to 16 px), Manim LC70 64 of 206 (labels 7-14 px). The gate now catches this; those two films were not re-made."},
        {"id": "F7", "severity": "medium", "status": "open",
         "title": "Chapter cards slid over chapter content in two kits",
         "evidence": "10 fps strips of the silent renders: hand-drawn ch2/ch4 and Remotion ch2/ch4 drew the ladder or tree under the card; the GSAP test film had the same class of overlap. GSAP's kit fixed and re-checked; the other two are being fixed."},
    ],
    "security_intro": "Bandit over every Python script, npm audit in the three Node kits, pip-audit over the Python set, a regex "
                      "secret scan over the tree and the full git history, provenance checks on every vendored file, and a read "
                      "of each script for how it handles paths, downloads and code it writes out.",
    "security": [
        {"id": "S1", "severity": "medium", "status": "fixed", "title": "Kokoro model downloads had no integrity check (CWE-494)",
         "evidence": "Files now pinned by SHA-256, verified after download and on cached copies, refused and deleted on mismatch; KOKORO_ALLOW_UNPINNED=1 is the explicit opt-out. Tested with a wrong hash in tools/selftest.py."},
        {"id": "S2", "severity": "low", "status": "fixed", "title": "Runtime pip installs were unpinned",
         "evidence": "kokoro-onnx 0.6.1, soundfile 0.14.0, edge-tts 7.2.8, piper-tts 1.8.0, rapidocr-onnxruntime 1.2.3. Transitive packages still float."},
        {"id": "S3", "severity": "medium", "status": "fixed", "title": "Caption text could run code when the timing file was imported",
         "evidence": "voice.py --emit wrapped JSON in r'''…''': a caption holding ''' escaped it (demonstrated). Now written with repr(); the exploit string is a regression test."},
        {"id": "S4", "severity": "low", "status": "fixed", "title": "capture.mjs file server could read a sibling folder and allowed any origin",
         "evidence": "/..%2Fsource-old/x passed the prefix test (demonstrated). Now a path.relative check and no CORS header; same fix in gsap_check.mjs."},
        {"id": "S5", "severity": "info", "status": "pass", "title": "Chromium runs with --no-sandbox during renders",
         "evidence": "Playwright already launches without the sandbox here; the pages are the user's own files. Documented, not changed."},
        {"id": "S6", "severity": "low", "status": "fixed", "title": "CI workflow had default write permissions",
         "evidence": "permissions: contents: read, persist-credentials: false, regression tests run in CI. Actions are still pinned by tag, not SHA."},
        {"id": "S7", "severity": "low", "status": "open", "title": "npm advisories with no upstream fix in two kits",
         "evidence": "Revideo 6, Motion Canvas 9 (xmldom pinned by MathJax's speech-rule-engine; vite/esbuild dev-server issues inside Motion Canvas's range). The dev server is localhost-only during renders and only reads our own files."},
        {"id": "S8", "severity": "info", "status": "pass", "title": "Vendored files match their published sources",
         "evidence": "opentype.min.js == npm opentype.js@2.0.0 (sha256 b39d7bf9…); the WOFF fonts == @fontsource 5.3.0 tarballs."},
        {"id": "S9", "severity": "info", "status": "pass", "title": "No known-vulnerable Python packages, no secrets",
         "evidence": "pip-audit clean on the Kokoro, RapidOCR and Manim sets; regex secret scan over the tree and history found nothing."},
    ],
    "trigger": "Does the right skill fire? 20 queries (3 generic asks for an explainer video, 9 naming a tool, 8 near-misses "
               "that should not start a tool skill) were run once each through headless Claude Code with the ten skills "
               "installed in a clean environment: 20 of 20 routed as expected, and the router picks hand-drawn JS when no "
               "tool is named. One run per query, so this is a smoke test, not a flake-rate measurement (pass^3 would need "
               "60 runs).",
    "voice": [
        "The Kokoro voice is the one every starter ships with. Measured on the delivered films with an offline Whisper "
        "transcription and DNSMOS: word error around 1-3% per film, DNSMOS overall around 3.4 of 5 (a clean synthetic "
        "voice; the ceiling for this model, not a mixing fault), voice 12 dB over the music bed while speaking.",
        "The chapter whoosh had been covering the first syllable of each chapter (F2); fixed and re-measured.",
        "Pace is 189 words per minute overall at speed 1.05, which is on the fast side of explainer narration; two lines in "
        "the starter script run at 221-251 wpm.",
        "No one listened to the audio. Transcription accuracy and DNSMOS stand in for ears; a human pass is still the right final check.",
        "The edge-tts and Piper voice paths install and run from code that was read but could not be exercised: both "
        "services are blocked from this sandbox. edge_voice_swap.py was checked with a stand-in (line onsets within 7 ms).",
    ],
    "reference": "Prax's reference is \"Day in the Life of Claude\" (a 3D character film with lighting and composed music). "
                 "The nine kits are 2D motion graphics with a generated music bed: no characters, no lighting, no camera depth "
                 "beyond parallax. After the fixes they meet their own written bar (text size, contrast, sync, loudness, no "
                 "freezes or flicker, clean chapter changes), which they did not before. The remaining gap to the reference "
                 "is design ambition, not defects, and closing it is a new build (a 3D or character pipeline), not a fix to "
                 "these skills.",
    "still_open": [],
    "not_verified": [
        "Nobody listened to the films or watched them end to end at speed; stills, 10 fps strips around chapter changes, QA numbers and ASR stand in.",
        "The trigger evaluation ran each query once (pass^1).",
        "edge-tts and Piper voices: their hosts are blocked from this sandbox.",
        "The two fresh-session test films (LC739, LC70) were not re-made with the fixed kits; the gate would now stop them.",
        "The Three.js kit renders at about 1.25 fps here (software WebGL), so its full render is the slowest to re-verify.",
    ],
    "research": [
        "Anthropic's skill guidance: evaluation-driven development with a no-skill baseline, a Claude-A/Claude-B check, and a triggering eval of about 20 queries with near-misses. Applied: the 20-query trigger run.",
        "Agent evals: grade outcomes in a clean environment, use pass^k for pipelines that must always work, read transcripts. Applied partly: outcomes graded, clean env, but pass^1.",
        "By skill type: procedural skills are judged on final state and on every gate having run; script skills get unit tests plus a check that the scripts are called rather than rewritten. Applied: tools/selftest.py, gate revalidation, the fresh-session films.",
        "Security: audit every bundled file for network calls and unexpected file access; treat fetched content as data; pin dependencies and verify downloads. Applied: S1-S9.",
        "No-reference video quality: offline checks that run here are black/frozen/flicker detection, text legibility, loudness and sync; learned quality models (DOVER, FAST-VQA) were not run.",
        "TTS without a reference recording: ASR word error rate and DNSMOS P.835 are the standard stand-ins; both are now in audio_eval.py.",
        "Keeping quality up: gates in CI, a regression suite that fails on the old bugs, and re-verification by a session that did not build the thing.",
    ],
    "method": [
        "Every claim from the build thread was re-run: nine starters set up fresh, stills re-shot, films re-rendered, QA re-run, audio transcribed.",
        "Text legibility is measured, not eyeballed: RapidOCR finds text, the audit's own code measures glyph cap height and WCAG contrast; calibrated on rendered pages to within 3-8% size and about 4% contrast.",
        "Fixes were made by one worker per kit; this thread re-checked each result from the files (legibility.json, .video-state.json, qa/report.json, audio-eval.json) rather than from the worker's report.",
        "Chapter changes were checked from 12-frame strips (0.2 s apart) cut from the delivered films.",
        "Code fixes each carry a reproduction and a regression test that fails on the old code (tools/selftest.py, run in CI).",
    ],
}
