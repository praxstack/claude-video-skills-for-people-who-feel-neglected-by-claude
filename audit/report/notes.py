# Hand-written audit text. Numbers in the per-tool rows are filled by make_data.py from measured files.
TOOLS = [
    {"id": "gsap", "name": "GSAP",
     "note": "Text raised to 28-36 px everywhere (edge weights and SRC/DST flags 36, code 30, labels 28-30), dimmed code "
             "lines brightened from 0.42 to 0.75 opacity, the decoder panel widened to fit its title, flying chips kept on "
             "their own row. The chapter card now has a defined window (in at t-0.78 s, gone by t+0.56 s); captions, the "
             "HUD tag and side panels wait for it, and gsap_check.mjs samples every card window and warns on anything "
             "under the slab (46 warnings with the fades removed, 0 with them). Independently re-checked: 0 of 297 texts "
             "fail on 20 stills, all 8 gates pass, and 12-frame strips around every chapter change show content arriving "
             "only after the card leaves." + " Strict re-check (8 Oct): no template change needed; 0 failing, gates and QA pass, chapter strips viewed again.",
     "open": ["A chip sliding out at 5.6 s covers its own source row for about 0.3 s (the same text shows twice); chips in flight cross node 1 near 6.1 s.",
              "The dry-run cell next[2] is caught mid-roll at about 54 s (old ∞ and new 200 both visible for 0.2 s).",
              "Frames caught mid-animation still dip under the bar: the intro badge is 23 px while scaling in at 5.8 s; fading row marks sit at 2.1-3.5:1 for 0.3 s.",
              "\"MAX STOPS K\" shows the variable k in capitals (CSS uppercase); the chapter-4 HUD tag and ladder header both say EVERY APPROACH.",
              "Two lines are spoken fast (p3 at 251 wpm, p2 at 221 wpm); the voice was not re-generated."]},
    {"id": "manim", "name": "Manim",
     "note": "Weights 34 px and node numbers 38 px with new fit/place/pose helpers that keep labels at 32 px on screen "
             "however small the graph is posed; muted colour lifted to 7.1:1; code 30 px with a minimum-size floor that "
             "prints CODE-TOO-WIDE instead of shrinking, brighter comments and line numbers (they were 2.5:1), unfocused "
             "lines at 0.78 opacity; table focus is a ring and nudge instead of a colour flood (100 on cyan was 1.6:1); "
             "the question shade sits under the subject (the old 50% dim left labels at 2.9:1). The chapter card was "
             "rewritten: this was the root cause of the LC70 test film's chapter glitch (a doubled 0404 on entry, a ghost "
             "04 on exit, scrambled letters from morphing the title into the tag, and the first caption under the card); "
             "the glow now travels with the number, the title fades instead of morphing, and the caption waits for the "
             "collapse. Strict re-check (8 Oct): text was already clean, but the strict strips "
             "showed the card fading in while the graph was still about 70% visible, then a 15% ghost behind it. "
             "play_chapter_card now takes the stage fully to the deep background before the card enters and lifts it only "
             "after the collapse (graph luma under the card 148 before, 8 while it is up). Re-rendered and re-checked from "
             "the files: 0 of 238 texts fail, all 8 gates pass, full QA passes, strips viewed.",
     "open": ["During the 0.55 s collapse the flying number crosses other text for 1-2 frames: 03 touches the INTUITION label at 23.6 s; 05 and the pips pass over the code panel's first line at 50.1 s (seen in the audit's 10 fps strip).",
              "The plane covers node 3's number when it lands (12.6 s and 28-30 s); the END label still names the node.",
              "Each chapter's subject returns about 0.6 s into its first line (for example the nodes fade in while \"Four cities\" is spoken), the cost of keeping the card off the content without re-voicing.",
              "At 40.4-40.8 s the Brute-force DFS rung appears while the voice already says \"depth first search with memo\".",
              "Chapter 4 shows an empty top ladder row from 39.6 s until Bellman-Ford appears at 43.1 s (by design, looks unbalanced).",
              "Removed to fit: the comment \"// k stops = k+1 flights\" in the listing (the idea is shown in chapter 3 and the closing frame) and the weight pills on the chapter-4 thumbnail graph."]},
    {"id": "hyperframes", "name": "HyperFrames",
     "note": "The starter with the smallest text (mini-graph labels at 12 px). Sizes raised (code, labels and chips 30, "
             "world labels 32, captions 40), muted and dim colours lifted to 8.2:1 and 5.9:1, stepped-back context at 0.8 "
             "opacity instead of near-invisible; the camera now publishes its inverse zoom so world labels counter-scale "
             "and never drop below 32 px on screen; long code lines soft-wrap before their comment; same-row table arrows "
             "arc under the row instead of hiding behind cells; the chapter tag's fade is sequential so the old tag no "
             "longer ghosts under the new one; decoder fly-copies no longer double over their source text; "
             "Strict re-check (8 Oct): one text failed (the outro headline at 4.25:1, now a new accentText token at 5.27:1), "
             "and the strict chapter strips showed that the earlier claim of clean chapter changes was wrong: each card "
             "covered the old graph for about 1.2 s. kit/cards.js now fades the subject out at the chapter's last word, "
             "brings the card in 0.3 s later over empty ground and the next subject in after it leaves. Re-rendered and "
             "re-checked from the files: 0 of 333 texts fail, all 8 gates pass, full QA passes, strips viewed with no card over content.",
     "open": ["For about 1 s after each card the narration has started while the next subject is still fading in (the cost of keeping the card off the content without re-voicing).",
              "In the chapter 2 and 4 wide shots the counter-scaled 32 px weight chips look heavy next to the small graph.",
              "The rising title letters overlap each other for a few frames at 0.75-0.88 s (by design; transient).",
              "The delivered file is 95 MB for 62 s (about 12 Mb/s), four times the other kits; a bitrate setting, not a quality defect."]},
    {"id": "remotion", "name": "Remotion",
     "note": "Labels raised to 30 px with a new small size, faint colour lifted from #6B665E to #9A958B, the safe area moved "
             "to 96 px, captions anchored just above it; code context dims to 0.8 opacity instead of near-invisible, with "
             "bold active lines; weight tags, badges and pills keep 30 px on screen wherever the camera is; ladder rungs "
             "use a muted colour instead of 0.55 opacity. The chapter sting now runs only in the 0.8 s gap between chapters "
             "and is gone the frame before the chapter starts, its title fades in place instead of flying across the "
             "content, and the ladder and code panel no longer start under it. The p4 route is paced to the voice so the "
             "fare total lands on \"seven hundred\" (it was 1.7 s late). "
             "Strict re-check (8 Oct): the strict strips showed the earlier clean-chapter claim was wrong: the sting swept "
             "over the old subject at chapters 2-5, and a flying 100 chip crossed the ']' of [1,2,100]. kit/Chapter.tsx now "
             "hides the subject for the whole sting (subjectShown, gapMove) and the price chips start past their row's text. "
             "Re-rendered and re-checked from the files: 0 of 311 texts fail, all 8 gates pass, full QA passes, strips viewed.",
     "open": ["The sting is brief: fully legible for about 0.33 s, visible for 0.6 s, because it must fit the 0.8 s chapter gap; a longer sting needs a bigger chapter_gap in voice.py.",
              "The p4 still catches the 700 pill and the 700! burst in their first frames (the answer lands at 15.95 s, the still is at 15.99 s).",
              "In a1 the \"k stops → k + 1 flights\" chip sits only about 17 px above the FLIGHT labels; the BOOM! burst sits close to the tree's 100 label.",
              "The plane's second leg is fast (about 0.35 s) now that the route keeps up with the voice.",
              "The 700! burst at 48.4 s touches the end of the line-13 highlight bar in the code panel (no text covered)."]},
    {"id": "theatrejs", "name": "Three.js + Theatre.js",
     "note": "Graph labels now sit on padded plates with a minimum on-screen size (weights 32, badges 34, nodes 40) that "
             "survives any camera zoom, computed by projecting each point through the stage's own transform; dimming fades "
             "the stroke but keeps the weight text readable; the table flash is a tint plus glow instead of a fade (which "
             "dipped to 4.05:1); code 30 px with a wider gutter; decoder rows 32 px. R.focus now projects every panel the "
             "way the stage draws it, shrinks the zoom until everything fits and drops below the chapter tag; panels "
             "leave before each chapter swipe and enter after it, and the corner tag appears only once the band has "
             "gone. The chapter-5 700! burst was removed (every spot would cover text; 700 already shows three times). "
             "Strict re-check (8 Oct): text was already clean (0 of 287), but "
             "the strict strips showed the earlier clean-chapter claim was wrong: the band slid across the old graph and "
             "caption at every chapter change. A new Content fade in kit/stage.js clears subject, panels and HUD in 0.28 s "
             "after the last word, the band runs on empty sky, and camera moves finish while the content is hidden. "
             "Re-rendered and re-checked from the files: 0 failing, all 8 gates pass, full QA passes, strips viewed.",
     "open": ["Flying decoder chips (4.5-8 s) and planes (19-21 s, 28-30 s) cross weight labels and node numbers for a few frames each.",
              "The 3D variant (variants/three.js) got the same card change but was not rendered: three is not installed in the starter.",
              "At about 28 s the question card is caught edge-on mid-flip, so its text is squashed for a few frames.",
              "At 48.6 s the INTERVIEW PICK stamp sits close under O(n) and over the ladder panel's bottom edge.",
              "\"src = 0\" in the chapter-1 still measures 26.1 px although it is drawn at 32 px; the cause was not found (the same row measures 31.6 px elsewhere)."]},
    {"id": "threejs", "name": "Three.js",
     "note": "The least-broken starter (14 failing texts), but the slowest to re-verify: software WebGL renders at 1.4 fps "
             "here, so each full render takes about 21 minutes. Faint and soft ink raised from 0.42/0.68 to 0.64/0.80 "
             "alpha, a dedicated comment colour, weight tags and kickers 32 px, code 30 px with a hanging indent, array "
             "labels 34 and cells 36, ladder rungs 32, decoder rows and flyer chips 36; the camera's fit box now includes "
             "the weight tags and START/GOAL flags so they stay on screen; eleven panel shots are solved with fit boxes "
             "instead of hand-tuned targets; rows, badges and notes land before their words; panels leave before each "
             "chapter banner and enter 0.7 s after it. Strict re-check (8 Oct): one text failed (the decoder flyer "
             "faded to 0.5 opacity in flight); it now stays opaque. Re-rendered (35 min) and re-checked from the files: "
             "0 of 425 texts fail, all 8 gates pass, QA passes.",
     "open": ["In the strips, the right-hand panels (decoder, ladder, code) start entering while the banner's tail is still crossing their area, for about 0.2 s at each chapter change.",
              "At 59.5-60.5 s the token hops onto node 3 right under its 700 badge and briefly covers the badge outline.",
              "\"Four cities\" is spoken while the chapter-1 banner still holds (it leaves at 4.43 s), so the pillars and decoder trail the words by about half a second.",
              "The caption band's dark box is wider than its balanced two-line text (p4, x2, q1, q2); cosmetic, in the shared Captions style.",
              "At landing the decoder flyer disappears in a single frame instead of settling into its row.",
              "The delivered film was rendered before the error-overlay escaping fix (S13) reached the run's main.js; that code only runs on a script/timing mismatch, so the frames are unaffected, but the run copy is one commit behind the template."]},
    {"id": "revideo", "name": "Revideo",
     "note": "Muted colour lifted from #9A948A to #B3ADA2, orange text drawn in a darker ink (inkOf), small sizes 28→32 and "
             "26→30, code line numbers at 28 px; unfocused code, decoder entries and ladder rows dim by colour instead of "
             "opacity (0.38 opacity measured 2.4:1); the vignette moved behind the content so it no longer darkens text; "
             "a new lower-third layer sits above the caption scrim; tags, badges, chips and notes keep their on-screen "
             "size when the graph is scaled down; the C++ was re-wrapped to 17 lines of at most 58 columns. Timing fixed "
             "for a late p2 cue. Weight tags were hidden on the small decorative chapter-4 graph (they carry nothing "
             "there) and the speed lines of one burst removed. Independently re-checked: 0 of 249 texts fail on 20 "
             "stills, all 8 gates pass, and the full-screen wipe cards leave before any chapter content appears. Strict re-check (8 Oct): no template change needed; 0 failing, strips viewed again.",
     "open": ["After the chapter-4 card leaves, only the table header is visible for about 0.5 s while the caption already says \"DFS + memo\"; the rows follow.",
              "The INTERVIEW PICK sticker straddles the Bellman-Ford row's top border over the end of its cost bar (47-49 s); the chapter-1 700! burst's speed lines brush node 3's ring.",
              "The chapter-3 question card wraps and leaves \"one?\" alone on its second line.",
              "Single characters (node digits, line numbers) are now measured by the strict gate; 0 fail. Earlier they were checked by eye only.",
              "Under machine load three review stills stalled once each (the child waits the full --stall timeout when the browser dies); re-shot, render unaffected, render_revideo.mjs unchanged."]},
    {"id": "motion-canvas", "name": "Motion Canvas",
     "note": "The worst starter (108 failing texts). New type scale (body 42, caption 40, code 30, labels 28-30), header and "
             "caption moved 96 px inside the frame, edge pills 36 px, SRC/DST tags 42 px; text outside the focus turns grey "
             "instead of fading (code context at 5.5:1 or better); the burst digits left the Bangers font, whose 7 read as "
             "1; a flying input entry now hides its source so it no longer shows twice; the INTERVIEW PICK tab hangs below "
             "the ladder instead of over rung 2; the countdown ring was squashed into an oval in the original template and "
             "is fixed. Strict re-check (8 Oct): one text failed (the card title at 3.9:1); "
             "the card is now an opaque burnt-orange band with a #FFF4EC title (5.9:1 or more), and it enters only after "
             "the graph has faded out at the chapter's last word (the earlier strips showed it over the fading graph). "
             "Re-rendered and re-checked from the files: 0 failing on 22 stills, all 8 gates pass, full QA passes, strips viewed.",
     "open": ["A faint ghost of the flying [1,2,100] entry cross-fades over the 1→2 pill as it lands (3.6 s); the input row shows gaps while entries fly.",
              "Sampled every 5 s, the finished film has one transition frame under the bar: \"ROUTES TRIED\" at 2.72:1 while fading in at 20 s.",
              "The smallest measured text (26.1 px) is a price pill caught mid-pop; at rest everything is 27.5 px or more."]},
    {"id": "handdrawn", "name": "Hand-drawn JS",
     "note": "Every size in the style table raised (body 44, labels 40, code 32, table 46, weight tags 34, marks 44); bright "
             "colours used for text are now drawn in a dark shade of themselves (new textInk), code focus uses colour and "
             "weight instead of transparency, tags and marks keep a minimum size when the map scales down, and the paper "
             "vignette was softened. The big centre chapter card is gone: the chapter label now appears only in the top-left "
             "corner, finishes writing before the chapter's first content, and the old one slides off first. Ghost tree "
             "lines at about 23 s came from ink lines ignoring their group's fade; fixed. Strict re-check (8 Oct): 39 texts failed once the 3:1 large-text "
             "exception and the tolerance were removed; inks were darkened again (style.js) and the strike line uses textInk. "
             "Re-rendered and re-checked from the files: 0 of 466 texts fail, all 8 gates pass, QA passes, strips show no card over content.",
     "open": ["At about 51 s, as the 100 chip launches, two 100 tags are briefly on screen at once.",
              "The running-total tag counts up through values that are not in the data (e.g. 520 at about 59 s); by design, but a viewer may read it as a real sum.",
              "In motion only: the plane mascot crosses the MEDIUM stamp at 2.0 s; chips start their flight on top of other items (the 700 chip on node 3 at 54 s, the 200 tag over the note's edge at 8.5 s).",
              "At 46.7 s the camera push puts the ladder's left rail inside the 96 px safe margin (a line, not text); the INTERVIEW PICK stamp sits flush on the top rung."]},
]

PAGE = {
    "subtitle": "Independent re-verification of the ten explainer-video skills on 2026-10-07, with a second strict round on 2026-10-08 after Prax's PR review: every earlier QA claim was "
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
        {"id": "F7", "severity": "medium", "status": "fixed",
         "title": "Chapter cards slid over chapter content in two kits",
         "evidence": "10 fps strips of the silent renders: hand-drawn ch2/ch4 and Remotion ch2/ch4 drew the ladder or tree under the card; the GSAP test film had the same class of overlap. All three kits now hold new content until the card has left; re-checked from 12-frame strips of the delivered films (audit/transitions-after/)."},
        {"id": "F8", "severity": "high", "status": "fixed",
         "title": "The first legibility gate was weaker than the written bar (found in Prax's PR review)",
         "evidence": "It allowed 3:1 for text of 32 px or more, tolerated a further 4% miss and skipped single characters, while quality-bar.md says 4.5:1 for every text. Now 26 px and 4.5:1 for every OCR text, single characters counted at confidence 0.85 or more, no tolerance. Re-measured, 5 starters failed (43 texts); all fixed and re-rendered. Tests: tools/selftest.py legibility."},
        {"id": "F9", "severity": "high", "status": "fixed",
         "title": "The earlier claim that every chapter change was clean was wrong in five kits",
         "evidence": "Strict 5 fps strips around every chapter change of the delivered films showed the card or band over the previous subject in HyperFrames, Remotion, Motion Canvas, Theatre.js and Manim. A worker had reported these as clean and the audit relayed it without enough frames. Each kit now clears the subject before the card enters; strips viewed again by the audit (audit/transitions-strict/)."},
        {"id": "F10", "severity": "high", "status": "fixed",
         "title": "Editing scene source left a finished project marked current (review P1)",
         "evidence": "Gates compared stills and render against timing, not the scene code. vstate.py now hashes the scene source into the stills, legibility, attest, render and QA records, and any edit re-opens those phases. Test: selftest source identity."},
        {"id": "F11", "severity": "medium", "status": "fixed",
         "title": "QA could pass with checks missing (review P2)",
         "evidence": "Voice sync dropped silent reference clips from its count, and --skip-flicker removed a check the gate then ignored. Every expected line now counts, and a skipped check fails the qa gate. Test: selftest qa coverage."},
        {"id": "F12", "severity": "medium", "status": "fixed",
         "title": "Four smaller pipeline defects from the review (P2)",
         "evidence": "Captions longer than 84 characters with no spaces crashed packaging (now cut in the middle); sync_shared --check missed orphan copies after a shared file was deleted (now a manifest plus orphan report); the frontmatter fallback accepted an unterminated quote and CI had no YAML parser (fallback hardened, PyYAML pinned in CI); the Edge voice fallback defeated the voice cache (the cache key is now the full request). Each has a selftest case."},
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
        {"id": "S10", "severity": "medium", "status": "fixed", "title": "Theatre Studio served the project folder on every interface (review)",
         "evidence": "npm run studio now runs python3 -m http.server 8080 --bind 127.0.0.1."},
        {"id": "S11", "severity": "medium", "status": "fixed", "title": "Preview file servers followed symlinks out of their root (review)",
         "evidence": "capture.mjs and gsap_check.mjs share servepath.mjs, which resolves the real path before the inside-root check. Test: selftest file server (node)."},
        {"id": "S12", "severity": "medium", "status": "fixed", "title": "Packaging could delete or copy outside the project through symlinks (review)",
         "evidence": "package.py refuses a symlinked destination or source before any write, and a relative delivery path must resolve inside the project. Test: selftest packaging."},
        {"id": "S13", "severity": "medium", "status": "fixed", "title": "Script text reached innerHTML in three templates (review)",
         "evidence": "The Three.js and Theatre Studio error overlays use a pre element with textContent; HyperFrames cards escape the tag, title and chapter label through K.esc."},
        {"id": "S14", "severity": "medium", "status": "fixed", "title": "A chapter name could inject code into the transition-strip helper (review)",
         "evidence": "audit/transitions.sh was replaced by transitions.py, which reads timeline.json as JSON and passes times as numbers."},
        {"id": "S15", "severity": "low", "status": "fixed", "title": "Unvalidated line ids and segment names in file paths (review)",
         "evidence": "voice.py accepts only ids matching ^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$; HyperFrames and Revideo resume only manifests whose segment names match seg_NNNN.mp4 (segmanifest.mjs). Tests: selftest voice cache, segment manifest."},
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
    "still_open": [
        "Mid-motion frames: chips, planes and tokens cross labels for a few frames in every kit, and text caught mid-pop or mid-fade can dip under 26 px or 4.5:1 for 0.1-0.3 s. The gate measures the review stills (still moments), not every frame; a per-frame gate would need a definition of \"at rest\" first.",
        "Chapter changes: after the strict round no card sits over content in the strips of any kit. Where the card now waits for the subject to clear, the next subject fades in up to about 1 s after the narration starts.",
        "Narration pace: 189 wpm overall and two lines at 221-251 wpm in the starter script. The voice was not re-generated; a slower speed (1.0 instead of 1.05) or a shorter line fixes it in the script phase.",
        "The two fresh-session test films (LC739 GSAP, LC70 Manim) still carry the old small text; they were not re-made. The gate now blocks that in any new film.",
        "npm advisories with no upstream fix in the Revideo and Motion Canvas kits (S7).",
        "The gap to the reference film (3D characters, lighting, composed music) is design ambition, not a defect in these kits.",
    ],
    "not_verified": [
        "Nobody listened to the films or watched them end to end at speed; stills, 5 fps strips (12 frames over 2.4 s) around every chapter change, QA numbers and ASR stand in.",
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
        "Chapter changes were checked from 12-frame strips (0.2 s apart) cut from the delivered films and viewed by the audit thread itself, not taken from a worker's report (that shortcut is how F9 slipped through).",
        "Every number on this page is computed from files committed in audit/receipts/ (legibility, pipeline state, QA, audio evaluation, MP4 hash), so it can be checked from the repository; the MP4s themselves are kept outside git.",
        "Code fixes each carry a reproduction and a regression test that fails on the old code (tools/selftest.py, run in CI).",
    ],
}
