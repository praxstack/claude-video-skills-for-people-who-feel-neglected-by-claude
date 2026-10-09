#!/usr/bin/env python3
"""selftest.py: regression tests for defects the 2026-10-07 audit found and fixed (run in CI, no network).

  stale phase      a finished phase whose gate no longer passes sends the project back to it (vstate.py)
  model download   a download that does not match its pinned SHA-256 is refused and deleted (voice.py)
  timing emit      caption text cannot break out of the generated timing.py (voice.py)
  fresh machine    voice.py imports without numpy/soundfile installed (it installs them itself, in main)
  managed python   where pip refuses (PEP 668: Homebrew, Debian/Ubuntu), packages go into the pipeline's own
                   environment and later scripts switch to it (pydeps.py; offline, with a local wheel)
  whoosh           the chapter whoosh ends before the chapter's first word (music.py)
  source identity  a scene-source edit voids the stills review and the render (vstate.py)
  qa coverage      a QA report missing a hard check fails the gate; silent lines count as not found (vstate.py, qa.py)
  legibility       4.5:1 at every size, no tolerance, single characters measured; lax rules fail the gate
  captions         a long caption with no space splits instead of crashing (captions.py)
  voice cache      unsafe line ids are refused; a fallback engine's clips are reused for the same request (voice.py)
  packaging        symlinked sources and deliver folders are refused before anything is written (package.py)
  file server      a symlink or ../ cannot leave the served folder (servepath.mjs, node)
  segment manifest a tampered resume manifest is refused (segmanifest.mjs, node)
  shared sync      removing a shared file leaves no orphan copy that --check accepts (sync_shared.py)
  frontmatter      the no-PyYAML fallback rejects an unterminated quoted value (build_dist.py)

numpy, ffmpeg and node are needed for some tests; outside CI a missing one skips them with a notice, in CI
(CI=true) it fails.

Usage: python3 tools/selftest.py      exit 1 on any failure
"""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "shared", "scripts")
FAILS = []


REQUIRE = bool(os.environ.get("CI"))


def have(mod=None, exe=None):
    ok = (exe is None or shutil.which(exe) is not None)
    if ok and mod:
        ok = importlib.util.find_spec(mod) is not None
    return ok


def skip(what):
    if REQUIRE:
        check(False, f"{what} (dependency missing in CI)")
    else:
        print(f"  skip {what} (dependency missing)")


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)


def load(name, base=None):
    spec = importlib.util.spec_from_file_location(name, os.path.join(base or S, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def vstate(proj, *args):
    return subprocess.run([sys.executable, os.path.join(S, "vstate.py"), *args], cwd=proj, capture_output=True, text=True)


def test_stale_phase(tmp):
    print("stale phase")
    proj = os.path.join(tmp, "proj")
    os.makedirs(proj)
    vstate(proj, "init", "--tool", "handdrawn", "--slug", "selftest", "--format", "dsa-5part")
    for f in ("brief.md", "script.json"):
        shutil.copy(os.path.join(ROOT, "examples", "mini", f), proj)
    vstate(proj, "advance")
    vstate(proj, "advance")
    st = json.load(open(os.path.join(proj, ".video-state.json")))
    check(st["phase"] == "voice", f"brief and script pass on the example (phase is {st['phase']})")
    sc = json.load(open(os.path.join(proj, "script.json")))
    sc["lines"] = sc["lines"][:2]  # the script gate needs at least 3 lines
    json.dump(sc, open(os.path.join(proj, "script.json"), "w"))
    r = vstate(proj, "status")
    st = json.load(open(os.path.join(proj, ".video-state.json")))
    check("STALE" in r.stdout and st["phase"] == "script", "breaking script.json after it passed sends the project back to script")


def test_download_hash(tmp):
    print("model download")
    v = load("voice")
    src = os.path.join(tmp, "model.bin")
    pathlib.Path(src).write_bytes(b"pretend model weights")
    url = pathlib.Path(src).as_uri()
    dest = os.path.join(tmp, "dl", "model.bin")
    try:
        v.download(url, dest, tries=1, sha256="0" * 64)
        check(False, "a download with the wrong SHA-256 is refused")
    except RuntimeError:
        check(not os.path.exists(dest) and not os.path.exists(dest + ".part"), "a download with the wrong SHA-256 is refused and deleted")
    v.download(url, dest, tries=1, sha256=v.sha256_of(src))
    check(os.path.exists(dest), "a download with the right SHA-256 is kept")
    check(v.verified(dest, v.sha256_of(src)) and not v.verified(dest, "0" * 64), "verified() accepts the right hash only")
    check(set(v.KOKORO_SHA256) == set(v.KOKORO_FILES), "every Kokoro file has a pinned SHA-256")


def test_emit(tmp):
    print("timing emit")
    v = load("voice")
    evil = {"lines": [{"cap": "x''' if print('PWN' + 'ED') else r'''", "say": "a\\b \"q\" '''"}]}
    out = os.path.join(tmp, "timing.py")
    v.emit(out, evil, "0123456789abcdef")
    r = subprocess.run([sys.executable, "-c", f"import runpy; t = runpy.run_path({out!r})['TIMING']; import json; print(json.dumps(t))"],
                       capture_output=True, text=True)
    check("PWNED" not in r.stdout and r.returncode == 0 and json.loads(r.stdout.strip()) == evil,
          "caption text with ''' round-trips through timing.py without running")


def write_wav(path, samples, sr=16000):
    import wave
    import struct
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in samples))


def test_fresh_machine(tmp):
    print("fresh machine")
    code = ("import sys, importlib.util\n"
            "sys.modules['numpy'] = None; sys.modules['soundfile'] = None\n"
            f"spec = importlib.util.spec_from_file_location('voice', {os.path.join(S, 'voice.py')!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); print('imported')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    check(r.returncode == 0 and "imported" in r.stdout, "voice.py loads with numpy and soundfile missing (it installs them in main)")


def managed_python():
    """A Python 3.10+ outside any virtual environment that pip refuses to install into (PEP 668), or None."""
    import glob
    for exe in [sys.executable, "/usr/bin/python3", *sorted(glob.glob("/usr/bin/python3.1[0-9]"))]:
        if not os.path.exists(exe):
            continue
        probe = ("import os, sys, sysconfig; m = os.path.join(sysconfig.get_path('stdlib'), 'EXTERNALLY-MANAGED'); "
                 "print(int(sys.version_info >= (3, 10) and sys.prefix == sys.base_prefix and os.path.exists(m)))")
        r = subprocess.run([exe, "-c", probe], capture_output=True, text=True)
        if r.stdout.strip() == "1" and subprocess.run([exe, "-c", "import ensurepip, venv"], capture_output=True).returncode == 0:
            return exe
    return None


def test_managed_python(tmp):
    print("managed python")
    py = managed_python()
    if not py:
        print("  skip no externally managed Python with venv support on this machine")
        return
    import zipfile
    whl = os.path.join(tmp, "vskprobe-1.0-py3-none-any.whl")
    with zipfile.ZipFile(whl, "w") as z:
        z.writestr("vskprobe.py", "X = 1\n")
        z.writestr("vskprobe-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: vskprobe\nVersion: 1.0\n")
        z.writestr("vskprobe-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nGenerator: selftest\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr("vskprobe-1.0.dist-info/RECORD", "vskprobe.py,,\nvskprobe-1.0.dist-info/METADATA,,\n"
                   "vskprobe-1.0.dist-info/WHEEL,,\nvskprobe-1.0.dist-info/RECORD,,\n")
    sd = os.path.join(tmp, "scripts")
    os.makedirs(sd)
    shutil.copy2(os.path.join(S, "pydeps.py"), sd)
    head = "import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport pydeps\n"
    with open(os.path.join(sd, "need.py"), "w") as f:
        f.write(head + "m = pydeps.need('vskprobe', sys.argv[1])\nprint('prefix', sys.prefix, 'X', m.X)\n")
    with open(os.path.join(sd, "nowhere.py"), "w") as f:
        f.write(head + "pydeps.need('vskmissing', sys.argv[1])\n")
    with open(os.path.join(sd, "later.py"), "w") as f:
        f.write(head + "pydeps.ensure('vskprobe')\nimport vskprobe\nprint('prefix', sys.prefix, 'X', vskprobe.X)\n")
    venv = os.path.join(tmp, "venv")
    env = dict(os.environ, VIDEO_SKILLS_VENV=venv, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    env.pop("VIDEO_SKILLS_PYDEPS_SWITCHED", None)
    r = subprocess.run([py, os.path.join(sd, "need.py"), whl], capture_output=True, text=True, env=env, timeout=300)
    check(r.returncode == 0 and f"prefix {venv} X 1" in r.stdout and "externally" not in r.stdout,
          f"pip refuses {py}: the package lands in the pipeline's environment and the script finishes there")
    r = subprocess.run([py, os.path.join(sd, "later.py")], capture_output=True, text=True, env=env, timeout=120)
    check(r.returncode == 0 and f"prefix {venv} X 1" in r.stdout, "a later script started with that Python switches to the environment")
    r = subprocess.run([py, os.path.join(sd, "nowhere.py"), os.path.join(tmp, "vskmissing-1.0-py3-none-any.whl")],
                       capture_output=True, text=True, env=env, timeout=120)
    check(r.returncode != 0 and "pip install" in r.stderr and r.stderr.count("running nowhere.py again") == 1,
          "a package that cannot be installed anywhere fails with pip's reason instead of looping")


def test_whoosh(tmp):
    print("whoosh")
    if not have("numpy"):
        return skip("music.py needs numpy")
    m = load("music")
    import numpy as np
    for first in (1.3, 18.6, 40.0):
        st = m.whoosh_start(first)
        check(st + m.WHOOSH_LEN <= first - 0.1 + 1e-9, f"the whoosh for a chapter starting to speak at {first} s ends 0.1 s before it")
    n = len(m.sfx_kind("whoosh", np.random.default_rng(1)))
    check(abs(n / m.SR - m.WHOOSH_LEN) < 1e-3, "the whoosh sound is as long as the timing assumes")


def make_project(tmp, name):
    v = load("vstate")
    proj = os.path.join(tmp, name)
    os.makedirs(os.path.join(proj, "source"))
    with open(os.path.join(proj, "source", "scene.js"), "w") as f:
        f.write("export const a = 1;\n")
    pr = v.Project(proj)
    pr.s = {"slug": "t", "config": {}, "phase": "render", "attest": []}
    pr.save()
    return v, pr


def failed(g, needle):
    return any(st == "FAIL" and needle in msg for st, msg, _ in g.items)


def test_source_identity(tmp):
    print("source identity")
    v, pr = make_project(tmp, "src-id")
    h1 = v.source_hash(pr)
    os.makedirs(pr.p("build"))
    silent = pr.p("build", "silent.mp4")
    pathlib.Path(silent).write_bytes(b"pretend render")
    ok1, _ = v.artifact_identity(pr, "silent", silent)
    with open(pr.p("source", "scene.js"), "a") as f:
        f.write("export const b = 2;\n")
    os.utime(silent, None)  # even with the render touched afterwards (newer mtime), the content hash catches the edit
    h2 = v.source_hash(pr)
    ok2, why = v.artifact_identity(pr, "silent", silent)
    check(ok1 and h1 != h2, "editing a scene file changes the source hash")
    check(not ok2 and "changed" in why, "a render made before a scene edit is no longer accepted, whatever its mtime")
    pr.s["attest"].append({"phase": "visuals", "at": v.now(), "text": "x" * 50, "source_hash": h1})
    pr.save()
    g = v.gate_visuals(pr)
    check(failed(g, "review of the stills is for the current scene source"), "a stills review attested before a scene edit fails the visuals gate")


def test_qa_coverage(tmp):
    print("qa coverage")
    v, pr = make_project(tmp, "qa-cov")
    os.makedirs(pr.p("out"))
    os.makedirs(pr.p("qa"))
    final = pr.p("out", "t.mp4")
    pathlib.Path(final).write_bytes(b"pretend film")
    checks = [{"name": n, "ok": True, "level": "fail", "detail": "ok"} for n in v.QA_HARD_CHECKS if n != "flicker"]
    json.dump({"video_sha": v.sha(final), "checks": checks, "pass": True}, open(pr.p("qa", "report.json"), "w"))
    g = v.gate_qa(pr)
    check(failed(g, "missing: flicker"), "a QA report without the flicker check fails the qa gate")
    if not (have("numpy") and have(exe="ffmpeg")):
        return skip("qa.voice_sync needs numpy and ffmpeg")
    q = load("qa")
    import math
    sr = 16000
    tone = [0.3 * math.sin(2 * math.pi * 220 * i / sr) for i in range(sr)]
    narr = os.path.join(tmp, "narr.wav")
    mix = os.path.join(tmp, "mix.wav")
    write_wav(narr, tone + [0.0] * sr)  # line b is silent in the narration
    write_wav(mix, tone + [0.0] * sr)
    tm = {"lines": [{"id": "a", "voiceAt": 0.0, "voiceDur": 1.0}, {"id": "b", "voiceAt": 1.0, "voiceDur": 1.0}]}
    res = q.voice_sync(mix, narr, tm)
    ids = [r[0] for r in res]
    check(ids == ["a", "b"] and res[1][1] is None, "a line with no usable voice stays in the sync count as not found")


def test_legibility(tmp):
    print("legibility")
    L = load("legibility")
    check(L.judge(40, 3.9)[0] != [], "40 px text at 3.9:1 fails (no 3:1 large-text exception)")
    check(L.judge(26, 4.49)[0] != [], "4.49:1 fails (no tolerance below the rule)")
    check(L.judge(25.9, 7.0)[0] != [], "25.9 px fails")
    check(L.judge(26.5, 4.6)[0] == [] and L.judge(26.5, 4.6)[1] != [], "26.5 px at 4.6:1 passes as a close call")
    check(L.counted("7", 0.95) and not L.counted("7", 0.6), "a single digit the OCR is sure of is measured; a guess is not")
    check(not L.counted("—", 0.99), "a mark with no letter or digit is not measured")
    import numpy as np
    xh = np.array([17.0, 17.0, 16.8, 17.0])  # "src =": every glyph is x-height tall, 30 px JetBrains Mono at 1080p
    check(abs(L.glyph_px(np, xh, "src =", 1.0) - 30.4) < 0.5, "a text of short letters only is sized by its x-height")
    check(L.glyph_px(np, xh, "dst", 1.0) < 26, "a text with a tall letter is sized by its tallest glyph")
    check(L.glyph_px(np, np.array([17.0, 22.0, 17.0]), "src", 1.0) < 31,
          "short letters with one taller glyph (a misread capital) are not scaled up by the x-height")
    check(L.glyph_px(np, np.array([11.2, 11.2, 11.0]), "src =", 1.0) < 26, "20 px short letters still fail")
    import cv2
    # a pale chip (0.80) with a green outline (0.25) along the OCR box's border, dark glyphs (0.05) inside
    P = np.full((50, 150), 0.80)
    P[:3, :] = P[-3:, :] = P[:, :3] = P[:, -3:] = 0.25
    for x in range(20, 130, 22):
        P[14:36, x:x + 12] = 0.05
    m = L.measure(np, cv2, None, P, [[3, 3], [147, 3], [147, 47], [3, 47]], 1.0, "dst = 3")
    check(m and m["contrast"] > 8, "text inside an outlined chip is measured against the chip, not its outline")
    P2 = P.copy(); P2[14:36][P2[14:36] == 0.05] = 0.55
    for x in range(20, 130, 22):
        P2[14:36, x:x + 12] = 0.55
    m2 = L.measure(np, cv2, None, P2, [[3, 3], [147, 3], [147, 47], [3, 47]], 1.0, "dst = 3")
    check(m2 and m2["contrast"] < 4.5, "faint text inside an outlined chip still fails")
    v, pr = make_project(tmp, "leg-rules")
    os.makedirs(pr.p("stills"))
    for i in range(3):
        pathlib.Path(pr.p("stills", f"s{i}.png")).write_bytes(b"x")
    json.dump({"checked_at": 9e12, "fails": 0, "rules": {"min_px": 26, "min_contrast": 4.5, "min_contrast_large": 3.0,
               "tolerance": 0.04}}, open(pr.p("stills", "legibility.json"), "w"))
    g = v.gate_visuals(pr)
    check(failed(g, "written rules"), "a legibility report made with 3:1 for large text or a tolerance fails the visuals gate")


def test_captions(tmp):
    print("captions")
    c = load("captions")
    cap = "x" * 120
    try:
        parts = c.split(cap)
        check(len(parts) == 2 and "".join(parts) == cap and all(len(p) <= 84 for p in parts), "a 120-character caption with no space splits in two")
    except ValueError:
        check(False, "a 120-character caption with no space splits in two")


def test_voice_cache(tmp):
    print("voice cache")
    v = load("voice")
    check(all(not v.valid_id(i) for i in ("../x", "a/b", "", ".hidden", "a" * 40, None, "a b")), "unsafe line ids are refused")
    check(all(v.valid_id(i) for i in ("p1", "ch2-a", "x_9")), "ordinary line ids are accepted")
    vs, pr = make_project(tmp, "gate-ids")
    for ids, ok in ((["p1", "ch2-a", "x_9"], True), (["_lead", "p2", "p3"], False), (["a" * 40, "p2", "p3"], False)):
        lines = [{"id": i, "chapter": 0, "cap": "hi", "say": "hi"} for i in ids]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        check(failed(vs.gate_script(pr), "line ids") != ok and all(v.valid_id(i) for i in ids) == ok,
              f"the script gate and voice.py agree on line ids {ids[0][:12]!r}...")
    req = {"engine": "auto", "voice": "af_heart", "speed": 1.05, "lang": None}
    fallback_key = {"engine": "edge-tts", "voice": "en-US-AriaNeural", "speed": 1.05, "lang": None, "say": "hi", "request": req}
    check(v.same_request(fallback_key, dict(req)), "a clip a fallback engine made is reused for the same request")
    check(not v.same_request(fallback_key, dict(req, speed=1.0)), "a different speed re-voices")
    proj = os.path.join(tmp, "voice-ids")
    os.makedirs(proj)
    json.dump({"meta": {"title": "t", "engine": "kokoro"}, "lines": [{"id": "../../evil", "say": "hi", "cap": "hi", "chapter": 0}]},
              open(os.path.join(proj, "script.json"), "w"))
    if not (have("numpy") and have("soundfile")):
        return skip("voice.py main needs numpy and soundfile for the id check run")
    r = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", proj, "--only-timing"], capture_output=True, text=True)
    check(r.returncode != 0 and "line ids" in (r.stderr + r.stdout) and not os.path.exists(os.path.join(tmp, "evil.wav")),
          "voice.py refuses a script whose line id would leave voice/lines/")


def test_packaging(tmp):
    print("packaging")
    pk = load("package")
    root = os.path.join(tmp, "pkg")
    outside = os.path.join(tmp, "outside")
    os.makedirs(os.path.join(root, "source"))
    os.makedirs(outside)
    pathlib.Path(outside, "secret.txt").write_text("operator file")
    os.symlink(os.path.join(outside, "secret.txt"), os.path.join(root, "source", "link.txt"))
    check(pk.symlinks_under(os.path.join(root, "source")) == ["link.txt"], "a symlink in the scene source is found")
    os.symlink(outside, os.path.join(root, "deliver"))
    check(pk.unsafe_dest(root, os.path.join(root, "deliver"), True) is not None, "a deliver folder that is a symlink is refused")
    os.remove(os.path.join(root, "deliver"))
    os.makedirs(os.path.join(root, "deliver"))
    os.symlink(outside, os.path.join(root, "deliver", "source"))
    check(pk.unsafe_dest(root, os.path.join(root, "deliver"), True) is not None, "a deliver/source that is a symlink is refused")
    os.remove(os.path.join(root, "deliver", "source"))
    os.symlink(outside, os.path.join(root, "via"))
    check(pk.unsafe_dest(root, os.path.join(root, "via", "deliver"), True) is not None, "a relative deliver path through a symlinked folder is refused")
    check(pk.unsafe_dest(root, os.path.join(root, "deliver"), True) is None, "a plain deliver folder is accepted")
    check(pathlib.Path(outside, "secret.txt").exists(), "nothing outside the project was touched")


def node(code, tmp):
    f = os.path.join(tmp, "t.mjs")
    pathlib.Path(f).write_text(code)
    return subprocess.run(["node", f], capture_output=True, text=True)


def test_file_server(tmp):
    print("file server")
    if not have(exe="node"):
        return skip("servepath.mjs needs node")
    root = os.path.join(tmp, "served")
    os.makedirs(root)
    pathlib.Path(root, "index.html").write_text("ok")
    pathlib.Path(tmp, "secret.txt").write_text("operator file")
    os.symlink(os.path.join(tmp, "secret.txt"), os.path.join(root, "leak.txt"))
    os.makedirs(os.path.join(tmp, "served-sibling"))
    pathlib.Path(tmp, "served-sibling", "x.txt").write_text("sibling")
    code = (f"import {{ resolveUnder }} from {pathlib.Path(S, 'servepath.mjs').as_uri()!r};\n"
            f"const r = {root!r};\n"
            "console.log(JSON.stringify([resolveUnder(r, '/index.html') !== null, resolveUnder(r, '/leak.txt'),"
            " resolveUnder(r, '/../served-sibling/x.txt'), resolveUnder(r, '/..%2Fserved-sibling/x.txt'), resolveUnder(r, '/')]));\n")
    out = node(code, tmp)
    try:
        res = json.loads(out.stdout.strip())
    except ValueError:
        res = None
    check(res == [True, None, None, None, None], "the server serves files in its folder and nothing through a symlink, ../ or a directory")


def test_segment_manifest(tmp):
    print("segment manifest")
    if not have(exe="node"):
        return skip("segmanifest.mjs needs node")
    good = {"segments": [{"i": 0, "file": "seg_0000.mp4", "a": 0, "b": 30, "done": True}, {"i": 1, "file": "seg_0001.mp4", "a": 30, "b": 60, "done": False}]}
    bad1 = json.loads(json.dumps(good)); bad1["segments"][1]["file"] = "../../etc/x.mp4"
    bad2 = json.loads(json.dumps(good)); bad2["segments"][0]["b"] = 999
    code = (f"import {{ manifestOk }} from {pathlib.Path(S, 'segmanifest.mjs').as_uri()!r};\n"
            f"console.log(JSON.stringify([manifestOk({json.dumps(good)}, 60), manifestOk({json.dumps(bad1)}, 60), manifestOk({json.dumps(bad2)}, 60), manifestOk(null, 60)]));\n")
    out = node(code, tmp)
    check(out.stdout.strip() == "[true,false,false,false]", "a manifest naming another file or a frame range past the film is refused")
    for f in ("skills/hyperframes-video/scripts/render_hyperframes.mjs", "skills/revideo-video/scripts/render_revideo.mjs"):
        check("manifestOk(man" in open(os.path.join(ROOT, f)).read(), f"{f.split('/')[1]} checks the manifest before resuming")


def test_shared_sync(tmp):
    print("shared sync")
    t = os.path.join(tmp, "repo")
    os.makedirs(t)
    for d in ("tools", "shared", "examples", "skills"):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(t, d), ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
    sync = [sys.executable, os.path.join(t, "tools", "sync_shared.py")]
    r0 = subprocess.run(sync + ["--check"], capture_output=True, text=True)
    os.remove(os.path.join(t, "shared", "scripts", "captions.py"))
    r1 = subprocess.run(sync + ["--check"], capture_output=True, text=True)
    subprocess.run(sync, capture_output=True, text=True)
    left = [sk for sk in os.listdir(os.path.join(t, "skills")) if os.path.exists(os.path.join(t, "skills", sk, "scripts", "captions.py"))]
    r2 = subprocess.run(sync + ["--check"], capture_output=True, text=True)
    check(r0.returncode == 0, "the repo's skills match shared/ (--check passes)")
    check(r1.returncode != 0 and "orphan" in r1.stdout, "after a shared file is removed, --check fails on the orphan copies")
    check(not left and r2.returncode == 0, "sync removes the orphan copies and --check passes again")


def test_frontmatter(tmp):
    print("frontmatter")
    code = ("import sys, importlib.util\nsys.modules['yaml'] = None\n"
            f"spec = importlib.util.spec_from_file_location('b', {os.path.join(ROOT, 'tools', 'build_dist.py')!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "bad = m.yaml_errors('---\\nname: x\\ndescription: \"unterminated\\n---\\n')\n"
            "plain = m.yaml_errors('---\\nname: x\\ndescription: a: b\\n---\\n')\n"
            "good = m.yaml_errors('---\\nname: x\\ndescription: \"fine: quoted, with \\\\\"escapes\\\\\"\"\\n---\\n')\n"
            "print(bool(bad), bool(plain), good == [])\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    check(r.stdout.strip() == "True True True", "without PyYAML, an unterminated quote and an unquoted ': ' are rejected and a valid quoted value passes")
    if importlib.util.find_spec("yaml") is None:
        return skip("PyYAML strict path")
    b = load("build_dist", os.path.join(ROOT, "tools"))
    check(bool(b.yaml_errors('---\nname: x\ndescription: "unterminated\n---\n')), "with PyYAML, an unterminated quote is rejected")


def test_themes(tmp):
    print("themes")
    r = subprocess.run([sys.executable, os.path.join(S, "theme.py"), "selftest"], capture_output=True, text=True)
    check(r.returncode == 0, "theme.py selftest: 30 themes, solved inks pass, every format carries its id line")
    r = subprocess.run([sys.executable, os.path.join(S, "theme.py"), "check"], capture_output=True, text=True)
    check(r.returncode == 0 and " 0 below the bar" in r.stdout, "every text token of every theme reaches its target on every surface")
    v, pr = make_project(tmp, "theme")
    check(not failed(v.gate_visuals(pr), "theme"), "a film with no theme set keeps its kit's palette and needs no theme file")
    pr.s["config"]["theme"] = "catppuccin-latte"
    pr.save()
    check(failed(v.gate_visuals(pr), "reads the current 'catppuccin-latte' theme"), "a themed film without the emitted theme file fails the visuals gate")
    out = pr.p("source", "theme.js")
    subprocess.run([sys.executable, os.path.join(S, "theme.py"), "emit", "catppuccin-latte", "--format", "js", "--out", out],
                   check=True, capture_output=True)
    check(not failed(v.gate_visuals(pr), "theme"), "the emitted theme file satisfies the visuals gate")
    with open(out, encoding="utf-8") as f:
        txt = f.read()
    with open(out, "w", encoding="utf-8") as f:
        f.write(txt.replace("sha: ", "sha: 0"))
    check(failed(v.gate_visuals(pr), "theme"), "a stale theme file (registry changed since it was emitted) fails the visuals gate")
    pr.s["config"]["theme"] = "no-such-theme"
    pr.save()
    check(failed(v.gate_visuals(pr), "registry"), "an unknown theme id fails instead of silently using the kit palette")


def main():
    tmp = tempfile.mkdtemp(prefix="vskills-selftest-")
    try:
        for t in (test_stale_phase, test_download_hash, test_emit, test_fresh_machine, test_managed_python, test_whoosh, test_source_identity,
                  test_qa_coverage, test_legibility, test_captions, test_voice_cache, test_packaging, test_file_server,
                  test_segment_manifest, test_shared_sync, test_frontmatter, test_themes):
            d = os.path.join(tmp, t.__name__)
            os.makedirs(d)
            t(d)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        sys.exit(f"{len(FAILS)} failed")
    print("all passed")


if __name__ == "__main__":
    main()
