#!/usr/bin/env python3
"""selftest.py: regression tests for defects the 2026-10-07 audit found and fixed (run in CI, no network).

  stale phase      a finished phase whose gate no longer passes sends the project back to it (vstate.py)
  model download   a download that does not match its pinned SHA-256 is refused and deleted (voice.py)
  timing emit      caption text cannot break out of the generated timing.py (voice.py)
  fresh machine    voice.py imports without numpy/soundfile installed (it installs them itself, in main)
  managed python   where pip refuses (PEP 668: Homebrew, Debian/Ubuntu), packages go into the pipeline's own
                   environment and later scripts switch to it; a user-site install is importable at once
                   (pydeps.py; offline, with a local wheel, ignoring pip.conf)
  pip missing      a Python with no pip module (Debian without python3-pip) uses that environment too, and
                   PIP_USER=1 does not break installs there (pydeps.py)
  whoosh           the chapter whoosh peaks on the cut and ends before the chapter's first word (music.py)
  recorded sfx     every effect kind ships as a readable CC0 recording, and each lands on its event (music.py)
  source identity  a scene-source edit voids the stills review and the render (vstate.py)
  qa coverage      a QA report missing a hard check fails the gate; silent lines count as not found (vstate.py, qa.py)
  legibility       4.5:1 at every size, no tolerance, single characters measured; lax rules fail the gate
  captions         a long caption with no space splits instead of crashing; rounding carries into the seconds
  voice cache      unsafe line ids are refused; a fallback engine's clips are reused for the same request (voice.py)
  packaging        symlinked sources and deliver folders are refused before anything is written (package.py)
  deliver folder   package.py never empties a folder it did not make (by --to or a custom deliver path), nor the
                   project; only the project's own deliver/ is exempt; checks run before writes; a symlink or hard
                   link left in the folder is replaced, not written through
  voice swap       edge_voice_swap.py replaces a link where its output goes instead of writing through it
                   (stand-in edge_tts, ffmpeg and ffprobe)
  voice engines    a robotic clip reused next to natural ones fails the voice gate, even with its engine record
                   deleted; a no-op re-run keeps the timing hash; an explicit voice goes to its own engine
  qa holes         a long black opening fails; a skipped check cannot be waived; a waiver needs a reason (qa.py)
  text gates       code in a brief is not a heading, nested fences included; a string chapter or numeric id fails
                   the script gate cleanly
  file server      a symlink or ../ cannot leave the served folder (servepath.mjs, node)
  segment manifest a tampered or gapped resume manifest is refused, by capture.mjs too; ' in a path survives the
                   concat list (segmanifest.mjs, node)
  shared sync      removing a shared file leaves no orphan copy that --check accepts (sync_shared.py)
  frontmatter      the no-PyYAML fallback rejects an unterminated quoted value (build_dist.py)
  data refill      motion_fill.py names a re-voice command that works where it ran, a delivered package included
  review round 31  package.py refuses a final mixed from another video than the render; --only-timing refuses clips
                   voiced differently; a "Step 1"/"Step 2" swap is two texts; a swap slot is never enlarged; paths on
                   two Windows drives are not a crash
  review round 32  a mix record that does not name its picture is refused; a clip named with a surrogate pair, or in
                   other case where the disk ignores case, is found

  spoken form      0.5, y > 0.5, -0.5, a[1], log2(8), 1/3, O(n^(k+1)) are spelt out; v1.0.0 and and/or are left;
                   2-7 compares as 2 to 7 (spoken.py)
  speech check     "zero five" for "zero point five" is a number error; the voice gate needs a speech check of the
                   current clips and words (speechcheck.py, vstate.py)
  teaching gates   captions agree with the voice, nothing asks the viewer to click, every line names what moves and
                   no motion repeats in a row or fills a third of the film; the brief states one idea and a picture
                   first (course films, Oct 2026; vstate.py)
  captions on screen  every caption cue is read off the film by OCR: none on a captionless film, all once burned in
                   (qa.py; the OCR half needs RapidOCR, which CI does not install)
  kai-paper look   the template's default style keeps the paper palette and draws every digit in hand or brush
                   lettering from JetBrains Mono; 'paper' is unchanged; the recipe's colours are the kit's; the
                   starter passes the brief and script gates (handdrawn kit, node; shared/references/kai-paper-look.md)

numpy, ffmpeg and node are needed for some tests; outside CI a missing one skips them with a notice, in CI
(CI=true) it fails, except for faster-whisper and RapidOCR, which CI leaves out on purpose.

Usage: python3 tools/selftest.py      exit 1 on any failure
"""
import contextlib
import importlib.util
import io
import json
import time
import os
import pathlib
import re
import shlex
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


def skip(what, optional=False):
    """optional: a package CI does not install on purpose (faster-whisper, RapidOCR): skipped there too."""
    if REQUIRE and not optional:
        check(False, f"{what} (dependency missing in CI)")
    else:
        print(f"  skip {what} (dependency missing{'; not installed in CI' if optional else ''})")


def check(cond, what, why=""):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)
        for line in str(why).strip().splitlines()[-8:]:  # CI logs show only this output
            print("         " + line)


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


def pydeps_scripts(tmp):
    """A local wheel and three scripts beside a copy of pydeps.py: need.py, nowhere.py (a package that does not
    exist) and later.py (a later pipeline script)."""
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
    return sd, whl


def pip_env(tmp, venv):
    """pip as the distribution ships it: no pip.conf (GitHub's Ubuntu runners set break-system-packages in
    /etc/pip.conf, so pip there does not refuse), no index, and a user site folder of the test's own."""
    env = dict(os.environ, VIDEO_SKILLS_VENV=venv, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_CONFIG_FILE=os.devnull, PYTHONUSERBASE=os.path.join(tmp, "userbase"))
    for k in ("VIDEO_SKILLS_PYDEPS_SWITCHED", "PIP_BREAK_SYSTEM_PACKAGES", "PIP_USER", "PIP_TARGET", "PIP_PREFIX",
              "PIP_REQUIRE_VIRTUALENV", "PYTHONNOUSERSITE"):
        env.pop(k, None)
    return env


def test_managed_python(tmp):
    print("managed python")
    py = managed_python()
    if not py:
        print("  skip no externally managed Python with venv support on this machine")
        return
    sd, whl = pydeps_scripts(tmp)
    venv = os.path.join(tmp, "venv")
    env = pip_env(tmp, venv)
    r = subprocess.run([py, os.path.join(sd, "need.py"), whl], capture_output=True, text=True, env=env, timeout=300)
    check(r.returncode == 0 and f"prefix {venv} X 1" in r.stdout and "externally" not in r.stdout,
          f"pip refuses {py}: the package lands in the pipeline's environment and the script finishes there", r.stderr)
    r = subprocess.run([py, os.path.join(sd, "later.py")], capture_output=True, text=True, env=env, timeout=120)
    check(r.returncode == 0 and f"prefix {venv} X 1" in r.stdout, "a later script started with that Python switches to the environment",
          r.stderr)
    r = subprocess.run([py, os.path.join(sd, "nowhere.py"), os.path.join(tmp, "vskmissing-1.0-py3-none-any.whl")],
                       capture_output=True, text=True, env=env, timeout=120)
    check(r.returncode != 0 and "pip install" in r.stderr and r.stderr.count("running nowhere.py again") == 1,
          "a package that cannot be installed anywhere fails with pip's reason instead of looping", r.stderr)
    # where the system allows it, pip installs into a user site folder on its own; made during the run, it is not
    # on sys.path until pydeps adds it
    if subprocess.run([py, "-m", "pip", "--version"], capture_output=True, env=env).returncode != 0:
        print(f"  skip {py} has no pip module (Debian without python3-pip), so nothing installs into its user site")
        return
    venv2 = os.path.join(tmp, "venv-unused")
    env2 = dict(env, VIDEO_SKILLS_VENV=venv2, PIP_BREAK_SYSTEM_PACKAGES="1", PIP_USER="1",
                PYTHONUSERBASE=os.path.join(tmp, "userbase-new"))
    r = subprocess.run([py, os.path.join(sd, "need.py"), whl], capture_output=True, text=True, env=env2, timeout=300)
    check(r.returncode == 0 and " X 1" in r.stdout and venv2 not in r.stdout and not os.path.exists(venv2),
          "a package pip puts in a user site folder made during the run is imported there", r.stderr)


def test_pip_missing(tmp):
    print("pip missing")
    nopip = os.path.join(tmp, "nopip")  # a real Python with venv but no pip module, like Debian without python3-pip
    r = subprocess.run([sys.executable, "-m", "venv", "--without-pip", nopip], capture_output=True, text=True)
    py = os.path.join(nopip, "bin", "python")
    if r.returncode != 0 or subprocess.run([py, "-c", "import ensurepip"], capture_output=True).returncode != 0:
        return skip("this Python cannot make a virtual environment with pip")
    sd, whl = pydeps_scripts(tmp)
    venv = os.path.join(tmp, "venv")
    r = subprocess.run([py, os.path.join(sd, "need.py"), whl], capture_output=True, text=True, env=pip_env(tmp, venv),
                       timeout=300)
    check(r.returncode == 0 and f"prefix {venv} X 1" in r.stdout,
          "a Python without pip installs into the pipeline's environment and the script finishes there", r.stderr)
    venv2 = os.path.join(tmp, "venv-user")
    r = subprocess.run([py, os.path.join(sd, "need.py"), whl], capture_output=True, text=True, timeout=300,
                       env=dict(pip_env(tmp, venv2), PIP_USER="1"))
    check(r.returncode == 0 and f"prefix {venv2} X 1" in r.stdout,
          "PIP_USER=1 (or pip.conf user = true) does not break installs into that environment", r.stderr)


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
    st = m.whoosh_start(11.0, cut_at=10.0, length=1.04, hit=0.42)
    check(abs(st + 0.42 - 10.0) < 1e-9, "a whoosh with room before the first word peaks on the chapter cut")
    st = m.whoosh_start(10.3, cut_at=10.0, length=1.04, hit=0.42)
    check(st + 1.04 <= 10.3 - 0.1 + 1e-9, "a whoosh that would run into the first word moves earlier instead")


def test_recorded_sfx(tmp):
    """The effects are CC0 recordings that ship with every skill, and each one lands on its on-screen event."""
    print("recorded sfx")
    if not (have("numpy") and have("soundfile")):
        return skip("music.py needs numpy and soundfile")
    import numpy as np
    import soundfile as sf
    if "OGG" not in sf.available_formats():  # music.py falls back to code-built effects there, and says so
        return skip("this libsndfile cannot read Ogg")
    m = load("music")
    meta = json.load(open(os.path.join(ROOT, "shared", "assets", "sfx", "sounds.json"), encoding="utf-8"))
    for kind in m.SFX_KINDS:
        e = meta.get(kind) or {}
        path = os.path.join(ROOT, "shared", "assets", "sfx", e.get("file", "-"))
        try:
            y, sr = sf.read(path, always_2d=True)
        except Exception as ex:  # noqa: BLE001
            check(False, f"the {kind} recording reads", str(ex))
            continue
        check(sr == m.SR and e.get("license") == "CC0-1.0" and 0 <= e.get("hit", -1) < len(y) / sr,
              f"the {kind} recording is 48 kHz, CC0, and its hit is inside it")
        check(m.recorded(kind) is not None, f"music.py finds the {kind} recording")
    # a two-chapter film with a cue of each form: the loudest moment of every effect is its event
    pr = os.path.join(tmp, "p")
    os.makedirs(pr)
    say = "Round zero reaches city one, then round one reaches city three."
    json.dump({"meta": {"title": "t", "chapters": ["A", "B"], "music": "none"},
               "lines": [{"id": "a", "chapter": 0, "cap": "a", "say": "First line here.",
                          "sfx": [{"kind": "rise", "at": 1.5}, {"kind": "click", "at": -1}]},
                         {"id": "b", "chapter": 1, "cap": "b", "say": say,
                          "sfx": [{"kind": "pop", "at": 0.5}, {"kind": "tick", "on": "ROUND ONE"},
                                  {"kind": "thud", "at": "end"}]}]}, open(os.path.join(pr, "script.json"), "w"))
    json.dump({"total": 12.0, "chapters": [{"n": 0, "name": "A", "start": 0.0, "end": 4.0},
                                           {"n": 1, "name": "B", "start": 4.8, "end": 12.0}],
               "lines": [{"id": "a", "chapter": 0, "voiceAt": 0.25, "voiceDur": 2.0},
                         {"id": "b", "chapter": 1, "voiceAt": 5.8, "voiceDur": 4.0}]}, open(os.path.join(pr, "timing.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join(S, "music.py"), "--project", pr], capture_output=True, text=True)
    check(r.returncode == 0, "music.py places cues given in seconds, as \"end\" and \"on\" a phrase", r.stderr[-400:])
    if r.returncode != 0:
        return
    cues = json.load(open(os.path.join(pr, "audio", "sfx_cues.json")))
    # "at" is where the hit lands: the rise builds up before 1.75 s and peaks on it; the click would land before 0
    want = {"rise": 1.75, "whoosh": 4.8, "pop": 6.3, "tick": 5.8 + 4.0 * say.lower().find("round one") / len(say), "thud": 9.8}
    got = {c["kind"]: c for c in cues}
    check(sorted(got) == sorted(want) and all(abs(got[k]["hit_at"] - t) < 1e-3 for k, t in want.items())
          and all(c["sound"] == "recorded" for c in cues),
          "each recorded effect's hit is placed on its event (a rise's top, chapter cut, +0.5 s, the phrase, the voice end), "
          "and one that would land before the film starts is skipped",
          json.dumps(cues))
    y, sr = sf.read(os.path.join(pr, "audio", "sfx.wav"))
    w = int(0.01 * sr)
    env = np.sqrt(np.convolve((y ** 2).mean(1), np.ones(w) / w, "same"))
    off = {k: (int(t * sr) - int(0.3 * sr) + int(np.argmax(env[int(t * sr) - int(0.3 * sr): int(t * sr) + int(0.3 * sr)]))) / sr - t
           for k, t in want.items()}
    check(all(abs(v) < 0.015 for v in off.values()),
          "in the rendered effects track each sound peaks on its event", json.dumps(off))
    r = subprocess.run([sys.executable, os.path.join(S, "music.py"), "--project", pr, "--synth-sfx"], capture_output=True, text=True)
    check(r.returncode == 0 and all(c["sound"] == "code-built" for c in json.load(open(os.path.join(pr, "audio", "sfx_cues.json")))),
          "--synth-sfx uses the code-built effects", r.stderr[-300:])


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
    pathlib.Path(pr.p("source", "scene.js")).write_text('clip.src = "clip.mp4";\n')
    pathlib.Path(pr.p("source", "clip.mp4")).write_bytes(b"take one")
    pathlib.Path(pr.p("source", "preview.mp4")).write_bytes(b"a render")
    h3 = v.source_hash(pr)
    pathlib.Path(pr.p("source", "clip.mp4")).write_bytes(b"take two")
    h4 = v.source_hash(pr)
    pathlib.Path(pr.p("source", "preview.mp4")).write_bytes(b"another render")
    check(h3 != h4 and v.source_hash(pr) == h4, "a clip the scene plays counts in the source hash; a stray render does not")
    pathlib.Path(pr.p("source", "scene.js")).write_text("import './bundle.js';\n")
    pathlib.Path(pr.p("source", "bundle.js")).write_text("x" * 5_000_000 + 'v.src = "clip.mp4";\n')  # a generated 5 MB bundle
    check(any(p.endswith("clip.mp4") for p in v.scene_videos(pr.p("source"))),
          "a clip named only in a 5 MB generated bundle is still found")
    os.remove(pr.p("source", "bundle.js"))
    pathlib.Path(pr.p("source", "scene.js")).write_text("export const a = 1;\n")
    pathlib.Path(pr.p("source", "Scene.HTML")).write_text('<video src="clip.mp4"></video>\n')
    check(any(p.endswith("clip.mp4") for p in v.scene_videos(pr.p("source"))),
          "a clip named in Scene.HTML (an extension in capitals) is found")
    os.remove(pr.p("source", "Scene.HTML"))
    pathlib.Path(pr.p("source", "my clip.mp4")).write_bytes(b"take three")
    pathlib.Path(pr.p("source", "scene.js")).write_text('clip.src = "my%20clip.mp4";\n')  # as a URL writes the space
    check(any(p.endswith("my clip.mp4") for p in v.scene_videos(pr.p("source"))),
          "a clip named %-encoded (my%20clip.mp4 for my clip.mp4) is found, as the file server decodes it")
    for ref in ("my&#32;clip.mp4", "my&#x20;clip.mp4", "my&#x25;20clip.mp4"):  # in markup, as the browser reads it
        pathlib.Path(pr.p("source", "scene.js")).write_text(f'stage.innerHTML = `<video src="{ref}"></video>`;\n')
        check(any(p.endswith("my clip.mp4") for p in v.scene_videos(pr.p("source"))), f"a clip named {ref} in markup is found")
    for ref in ("my\\x20clip.mp4", "my\\u0020clip.mp4", "my\\u{20}clip.mp4", "my\\x2520clip.mp4"):  # in a script's string
        pathlib.Path(pr.p("source", "scene.js")).write_text(f'video.src = "{ref}";\n')
        check(any(p.endswith("my clip.mp4") for p in v.scene_videos(pr.p("source"))), f"a clip named {ref} in a script is found")
    os.remove(pr.p("source", "my clip.mp4"))
    pathlib.Path(pr.p("source", "smile\U0001F600.mp4")).write_bytes(b"take four")
    pathlib.Path(pr.p("source", "scene.js")).write_text('video.src = "smile\\uD83D\\uDE00.mp4";\n')  # a surrogate pair
    check(any(p.endswith("smile\U0001F600.mp4") for p in v.scene_videos(pr.p("source"))),
          "a clip named with a JavaScript surrogate pair (\\uD83D\\uDE00 for an emoji) is found")
    os.remove(pr.p("source", "smile\U0001F600.mp4"))
    pathlib.Path(pr.p("source", "Take.MP4")).write_bytes(b"take five")
    pathlib.Path(pr.p("source", "scene.js")).write_text('video.src = "take.mp4";\n')
    on_disk = any(p.endswith("Take.MP4") for p in v.scene_videos(pr.p("source")))
    alt = pr.p("source", "tAKE.mp4")  # this disk's own rule: macOS and Windows find the file by it, Linux does not
    disk_folds = os.path.exists(alt) and os.path.samefile(alt, pr.p("source", "Take.MP4"))
    real = os.path.samefile
    os.path.samefile = lambda a, b: real(a, os.path.join(os.path.dirname(b), os.path.basename(a))) if os.path.basename(a).lower() == os.path.basename(b).lower() else real(a, b)  # noqa: E731
    try:  # as Windows and macOS find Take.MP4 when asked for take.mp4
        folded = any(p.endswith("Take.MP4") for p in v.scene_videos(pr.p("source")))
    finally:
        os.path.samefile = real
    check(folded and on_disk == disk_folds, "a clip named in other case is found where the disk ignores case, and only there")
    os.remove(pr.p("source", "Take.MP4"))
    pathlib.Path(pr.p("source", "scene.js")).write_text('clip.src = "clip.mp4";\n')  # the scene the checks below edit from
    os.makedirs(pr.p("stills"), exist_ok=True)
    json.dump({"meta": {"title": "t", "chapters": ["a", "b", "c", "d"]}, "lines": []}, open(pr.p("script.json"), "w"))
    for n in ("ch0.png", "ch1.png", "ch2.png", "sheet.png"):
        pathlib.Path(pr.p("stills", n)).write_bytes(b"png")
    check(failed(v.gate_visuals(pr), "review stills rendered"), "a contact sheet does not count as one of the chapter stills")
    pathlib.Path(pr.p("stills", "ch3-balance-sheet.png")).write_bytes(b"png")
    check(not failed(v.gate_visuals(pr), "review stills rendered"),
          "a chapter still whose name has sheet in it (Balance sheet) counts as a still")
    check([v.is_sheet(n) for n in ("sheet.png", "contact-sheet.png", "stills-sheet.jpg", "ch1-spreadsheet-basics.jpg")]
          == [True, True, True, False], "only the contact sheets' own names are left out")
    check("vstate.still_images(stills)" in open(os.path.join(S, "legibility.py")).read(), "legibility.py checks the same files")
    if not have(exe="ffmpeg"):
        return skip("the render gate needs ffmpeg for a real render file")
    fresh = pr.p("build", "fresh.mp4")  # a real file the gate has never seen: it pins to the source as it is now
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x64:d=1:r=30", "-pix_fmt", "yuv420p",
                    fresh], check=True)
    json.dump({"total": 1.0, "lines": []}, open(pr.p("timing.json"), "w"))
    pr.s["config"] = {"width": 64, "height": 64, "fps": 30, "silent": "build/fresh.mp4"}
    pr.save()
    os.utime(fresh, None)
    g = v.gate_render(pr)
    check(failed(g, "stills you reviewed"), "a render first seen after a scene edit (e.g. made while it was edited) fails")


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
    v, pr = make_project(tmp, "leg-rules")
    os.makedirs(pr.p("stills"))
    for i in range(3):
        pathlib.Path(pr.p("stills", f"s{i}.png")).write_bytes(b"x")
    json.dump({"checked_at": 9e12, "fails": 0, "rules": {"min_px": 26, "min_contrast": 4.5, "min_contrast_large": 3.0,
               "tolerance": 0.04}}, open(pr.p("stills", "legibility.json"), "w"))
    g = v.gate_visuals(pr)
    check(failed(g, "written rules"), "a legibility report made with 3:1 for large text or a tolerance fails the visuals gate")
    shots = v.still_images(pr.p("stills"))
    rules = {"min_px": 26, "min_contrast": 4.5, "min_contrast_large": 4.5, "tolerance": 0}
    json.dump({"checked_at": 9e12, "newest_still": 9e12, "images": 3, "fails": 0, "rules": rules,
               "source_hash": v.source_hash(pr), "stills_hash": v.files_hash(shots)}, open(pr.p("stills", "legibility.json"), "w"))
    clean = not failed(v.gate_visuals(pr), "every text in the stills")
    scene, st = pr.p("source", "scene.js"), os.stat(pr.p("source", "scene.js"))
    pathlib.Path(scene).write_text("export const a = 2;\n")  # copied in with cp -p: the old mtime comes along
    os.utime(scene, ns=(st.st_atime_ns, st.st_mtime_ns))
    check(clean and failed(v.gate_visuals(pr), "every text in the stills"),
          "a scene edit after the legibility check fails it, even with the file's old mtime")
    pathlib.Path(scene).write_text("export const a = 1;\n")
    still, st = shots[1], os.stat(shots[1])
    pathlib.Path(still).write_bytes(b"y")  # a still re-shot with its old mtime
    os.utime(still, ns=(st.st_atime_ns, st.st_mtime_ns))
    check(failed(v.gate_visuals(pr), "every text in the stills"),
          "a still replaced after the legibility check fails it, even with its old mtime")
    if not (have("numpy") and have("cv2")):
        return skip("legibility glyph sizing and chip measurement need numpy and opencv")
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


def test_captions(tmp):
    print("captions")
    c = load("captions")
    cap = "x" * 120
    try:
        parts = c.split(cap)
        check(len(parts) == 2 and "".join(parts) == cap and all(len(p) <= 84 for p in parts), "a 120-character caption with no space splits in two")
    except ValueError:
        check(False, "a 120-character caption with no space splits in two")
    words = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    for cap, what in ((words * 10, "a 1,500-character caption"), ("x" * 300, "a 300-character caption with no space"),
                      ("A short opening, " + words * 5, "a caption whose only comma is near its start")):
        parts = c.split(cap.strip())
        check(all(0 < len(p) <= 84 for p in parts) and " ".join(parts).replace(" ", "") == cap.replace(" ", ""),
              f"{what} is split until every cue fits 84 characters", str([len(p) for p in parts]))
    check(c.ts(1.9996) == "00:00:02,000" and c.ts(3661.5) == "01:01:01,500" and c.ts(2.05, ".") == "00:00:02.050",
          "a timestamp that rounds up to the next second carries into it")
    proj, away = os.path.join(tmp, "cap-proj"), os.path.join(tmp, "elsewhere")
    os.makedirs(os.path.join(proj, "build"))
    os.makedirs(away)
    json.dump({"width": 64, "height": 64, "lines": [{"cap": "hi", "voiceAt": 0.1, "voiceDur": 0.5, "end": 0.8}]},
              open(os.path.join(proj, "timing.json"), "w"))
    run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", proj, *a],  # noqa: E731
                                    cwd=away, capture_output=True, text=True)
    r = run("--burn", "build/missing.mp4")
    check(r.returncode != 0 and "no such video" in r.stderr and "Traceback" not in r.stderr,
          "--burn naming a video that is not there stops with a message, before anything is written", r.stderr[-300:])
    if have(exe="ffmpeg"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x64:d=1:r=30", "-pix_fmt", "yuv420p",
                        os.path.join(proj, "build", "silent.mp4")], check=True)
        r = run("--burn", "build/silent.mp4")
        check(r.returncode == 0 and os.path.isfile(os.path.join(proj, "build", "silent-captioned.mp4")),
              "--burn build/silent.mp4 run from another folder reads and writes in the project", r.stderr[-300:])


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
    legacy = {"engine": "kokoro", "voice": "af_heart", "speed": 1.05, "lang": None, "say": "One. Two."}
    lreq = {"engine": "auto", "voice": "af_heart", "speed": 1.05, "lang": None}
    check(v.same_request(legacy, dict(lreq, sentence_pause=0.0)) and not v.same_request(legacy, dict(lreq, sentence_pause=0.3)),
          "a clip from before sentence pauses is re-voiced when a pause is asked")
    proj = os.path.join(tmp, "voice-ids")
    os.makedirs(proj)
    json.dump({"meta": {"title": "t", "engine": "kokoro"}, "lines": [{"id": "../../evil", "say": "hi", "cap": "hi", "chapter": 0}]},
              open(os.path.join(proj, "script.json"), "w"))
    if not (have("numpy") and have("soundfile")):
        return skip("voice.py main needs numpy and soundfile for the id check run")
    r = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", proj, "--only-timing"], capture_output=True, text=True)
    check(r.returncode != 0 and "line ids" in (r.stderr + r.stdout) and not os.path.exists(os.path.join(tmp, "evil.wav")),
          "voice.py refuses a script whose line id would leave voice/lines/")
    for ids in (["p1", "p2", "p1"], ["p1", "P1", "p2"]):  # a delivered package re-voices with no script gate before it
        json.dump({"meta": {"title": "t"}, "lines": [{"id": i, "say": f"line {i}", "cap": "hi", "chapter": 0} for i in ids]},
                  open(os.path.join(proj, "script.json"), "w"))
        r = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", proj, "--only-timing"], capture_output=True, text=True)
        check(r.returncode != 0 and "unique" in r.stderr and "Traceback" not in r.stderr,
              f"voice.py refuses line ids {ids} (two lines would share one clip)", r.stderr[-300:])
        lines = [{"id": i, "chapter": 0, "cap": "hi", "say": "hi"} for i in ids]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        check(failed(vs.gate_script(pr), "line ids"), f"the script gate refuses line ids {ids} too")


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
    import ntpath
    try:
        ntpath.commonpath(["C:\\project", "D:\\share"])
        two_drives = False
    except ValueError:
        two_drives = True
    real = os.path.commonpath
    def other_drive(paths):  # as ntpath does for a project on C: and a deliver folder on D:
        raise ValueError("Paths don't have the same drive")
    os.path.commonpath = other_drive
    try:
        why = pk.unsafe_dest(root, os.path.join(tmp, "share", "film"), False, os.path.join(root, "source"))
    except ValueError as e:
        why = f"ValueError: {e}"
    finally:
        os.path.commonpath = real
    check(two_drives and why is None, "a deliver folder on another Windows drive is accepted, not a crash", str(why))


def package_project(tmp, name):
    """A project that has passed QA, with stand-in files, for running package.py end to end."""
    v, pr = make_project(tmp, name)
    # the final is written last, as mix.py would: package.py refuses a voice or bed newer than the final
    for rel, data in (("qa/contact-sheet.png", b"png"), ("audio/bed.m4a", b"bed"), ("voice/narration.wav", b"RIFF"),
                      ("brief.md", b"# brief"), ("script.json", b"{}"), ("timeline.json", b"[]"),
                      ("NOTES.md", b"tool and versions: written"), ("out/t.mp4", b"film")):
        os.makedirs(os.path.dirname(pr.p(rel)), exist_ok=True)
        pathlib.Path(pr.p(rel)).write_bytes(data)
    json.dump({"lines": [{"cap": "hi", "voiceAt": 0.2, "voiceDur": 0.5, "end": 1.0}]}, open(pr.p("timing.json"), "w"))
    json.dump({"video_sha": v.sha(pr.p("out/t.mp4")), "pass": True}, open(pr.p("qa", "report.json"), "w"))
    return pr


def package(pr, *args):
    return subprocess.run([sys.executable, os.path.join(S, "package.py"), "--project", pr.root, *args],
                          capture_output=True, text=True)


def test_deliver_folder(tmp):
    print("deliver folder")
    pr = package_project(tmp, "dlv")
    share = os.path.join(tmp, "share")
    os.makedirs(os.path.join(share, "source", "thesis"))
    pathlib.Path(share, "source", "thesis", "chapter1.tex").write_text("years of work")
    pathlib.Path(share, "NOTES.md").write_text("their notes")
    r = package(pr, "--to", share)
    check(r.returncode != 0 and pathlib.Path(share, "source", "thesis", "chapter1.tex").exists()
          and pathlib.Path(share, "NOTES.md").read_text() == "their notes",
          "--to a folder that already holds someone's source/ and NOTES.md is refused and left untouched")
    r = package(pr, "--to", pr.root)
    check(r.returncode != 0 and os.path.exists(pr.p("source", "scene.js")), "--to the project itself is refused")
    fresh = os.path.join(share, "film")
    r1 = package(pr, "--to", fresh)
    r2 = package(pr, "--to", fresh)
    check(r1.returncode == 0 and r2.returncode == 0 and os.path.exists(os.path.join(fresh, "source", "scene.js")),
          "a new folder is delivered to, and delivering to it again replaces only what package.py wrote")
    pipe = os.path.join(fresh, "source", "pipeline")
    os.makedirs(os.path.join(fresh, "source", "assets", "sfx"), exist_ok=True)  # a scene's own sfx must not win there
    pathlib.Path(fresh, "source", "assets", "sfx", "sounds.json").write_text("{}")
    found = os.path.isfile(os.path.join(pipe, "sfx", "sounds.json"))
    if found and have("numpy"):  # a re-render in the delivered project uses the recordings the film was made with
        found = os.path.samefile(load("music", pipe).SFX_DIR, os.path.join(pipe, "sfx"))
    check(found, "the delivered pipeline/ carries the recorded effects, and its music.py finds them there")
    old = package_project(tmp, "dlv-again")  # a scene source that is itself an earlier delivery: it has pipeline/sfx/
    os.makedirs(old.p("source", "pipeline", "sfx"))
    pathlib.Path(old.p("source", "pipeline", "sfx", "stale.txt")).write_text("from the earlier delivery")
    pathlib.Path(old.p("out", "t.mp4")).write_bytes(b"film")  # the final stays the newest file, as after a re-render
    again = os.path.join(share, "film2")
    r = package(old, "--to", again)
    check(r.returncode == 0 and os.path.isfile(os.path.join(again, "source", "pipeline", "sfx", "sounds.json"))
          and not os.path.exists(os.path.join(again, "source", "pipeline", "sfx", "stale.txt")),
          "an earlier delivery's source/ packages again, its pipeline/sfx replaced by the current recordings", r.stderr[-300:])
    archive = pr.p("archive")
    os.makedirs(os.path.join(archive, "source"))
    pathlib.Path(archive, "source", "keep.txt").write_text("not the pipeline's")
    pr.s = json.load(open(pr.p(".video-state.json")))
    pr.s["config"]["deliver"] = "archive"
    pr.save()
    r = package(pr)
    check(r.returncode != 0 and pathlib.Path(archive, "source", "keep.txt").exists(),
          "a custom deliver folder in the project (set deliver=archive) that already holds files is refused")
    pr.s["config"]["deliver"] = "deliver"
    pr.save()
    os.makedirs(pr.p("deliver"), exist_ok=True)
    pathlib.Path(pr.p("deliver", "old-take.mp4")).write_bytes(b"x")
    check(package(pr).returncode == 0, "the project's own deliver/ is delivered to even with files already in it")
    victims = os.path.join(tmp, "victims")  # files outside the deliver folder that links inside it point to
    os.makedirs(victims)
    names = (".video-deliver", "t.mp4", "captions.srt", "timeline.json", "NOTES.md", "contact-sheet.png", "bed.m4a",
             "edge_voice_swap.py")
    for i, n in enumerate(names):
        pathlib.Path(victims, n).write_text("not the pipeline's")
        target, link = os.path.join(victims, n), pr.p("deliver", n)
        os.remove(link)
        (os.link if i % 2 else os.symlink)(target, link)  # a hard link writes through just as a symlink does
    r = package(pr)
    check(r.returncode == 0 and all(pathlib.Path(victims, n).read_text() == "not the pipeline's" for n in names)
          and not any(os.path.islink(pr.p("deliver", n)) for n in names)
          and pathlib.Path(pr.p("deliver", "t.mp4")).read_bytes() == b"film",
          "a symlink or hard link left in the deliver folder is replaced, not written through", r.stderr)
    pr2 = package_project(tmp, "dlv-link")
    outside = os.path.join(tmp, "outside-src")
    os.makedirs(outside)
    pathlib.Path(outside, "id_ed25519").write_text("private key")
    shutil.rmtree(pr2.p("source"))
    os.symlink(outside, pr2.p("source"))
    r = package(pr2)
    check(r.returncode != 0 and not os.path.exists(pr2.p("deliver")), "a source folder that is a symlink is refused before anything is written")
    pr3 = package_project(tmp, "dlv-away")
    pr3.s = json.load(open(pr3.p(".video-state.json")))
    pr3.s["config"]["source"] = "../outside-src"
    pr3.save()
    check(package(pr3).returncode != 0 and not os.path.exists(pr3.p("deliver")),
          "a configured source outside the project (source=../outside-src) is refused before anything is written")
    pr4 = package_project(tmp, "dlv-over")
    pathlib.Path(pr4.p("source", "pipeline")).write_text("a file where pipeline/ goes")
    check(package(pr4).returncode != 0 and not os.path.exists(pr4.p("deliver")),
          "a file named pipeline in the scene source is refused before anything is written")
    pr5 = package_project(tmp, "dlv-clip")
    for rel, data in (("clip.mp4", b"clip"), ("preview.mp4", b"render"), ("scene.js", b'play("clip.mp4")')):
        pathlib.Path(pr5.p("source", rel)).write_bytes(data)
        os.utime(pr5.p("source", rel), (1, 1))  # older than the final, as a scene it was rendered from
    r = package(pr5)
    check(r.returncode == 0 and os.path.exists(pr5.p("deliver", "source", "clip.mp4"))
          and not os.path.exists(pr5.p("deliver", "source", "preview.mp4")),
          "a clip the scene plays ships with source/; any other video there is left out", r.stderr)
    pk = load("package")
    pr8 = package_project(tmp, "dlv-mix")
    os.makedirs(pr8.p("build"))
    pathlib.Path(pr8.p("build", "silent.mp4")).write_bytes(b"render one")
    os.utime(pr8.p("build", "silent.mp4"), (1, 1))  # rendered before the final was mixed
    json.dump({"final_sha": pk.sha(pr8.p("out", "t.mp4")),
               "inputs": {f: pk.sha(pr8.p(f)) for f in ("voice/narration.wav", "audio/bed.m4a")}},
              open(pr8.p("audio", "mix.json"), "w"))
    r = package(pr8)
    check(r.returncode != 0 and "older mix.py" in r.stderr and not os.path.exists(pr8.p("deliver")),
          "a mix record from an older mix.py (audio only, no picture input) is refused: mix again", r.stderr)
    json.dump({"final_sha": pk.sha(pr8.p("out", "t.mp4")),
               "inputs": {f: pk.sha(pr8.p(f)) for f in ("voice/narration.wav", "audio/bed.m4a", "build/silent.mp4")}},
              open(pr8.p("audio", "mix.json"), "w"))
    check(package(pr8).returncode == 0, "a package whose audio and picture match the recorded mix is delivered")
    old = os.stat(pr8.p("voice", "narration.wav"))
    pathlib.Path(pr8.p("voice", "narration.wav")).write_bytes(b"RIFF another take")
    os.utime(pr8.p("voice", "narration.wav"), ns=(old.st_atime_ns, old.st_mtime_ns))  # as cp -p leaves it
    r = package(pr8)
    check(r.returncode != 0 and "voice/narration.wav changed after the final was mixed" in r.stderr,
          "a narration swapped in after the mix with an old time is refused (the mix recorded its content)", r.stderr)
    vst = load("vstate")
    rec = json.load(open(pr8.p("audio", "mix.json")))
    pathlib.Path(pr8.p("voice", "narration.wav")).write_bytes(b"RIFF")  # back to what was mixed
    rec["inputs"]["voice/narration.wav"] = pk.sha(pr8.p("voice", "narration.wav"))
    json.dump(rec, open(pr8.p("audio", "mix.json"), "w"))
    ok = vst.mix_changed(pr8.root, pr8.p("out", "t.mp4"))
    old = os.stat(pr8.p("build", "silent.mp4"))
    pathlib.Path(pr8.p("build", "silent.mp4")).write_bytes(b"render two")
    os.utime(pr8.p("build", "silent.mp4"), ns=(old.st_atime_ns, old.st_mtime_ns))
    check(ok == [] and vst.mix_changed(pr8.root, pr8.p("out", "t.mp4")) == ["build/silent.mp4"],
          "a silent render swapped in after the mix with its old time counts as changed (the mix recorded it)")
    pr9 = package_project(tmp, "dlv-alt")
    os.makedirs(pr9.p("build"))
    for n in ("silent.mp4", "alt.mp4"):
        pathlib.Path(pr9.p("build", n)).write_bytes(n.encode())
        os.utime(pr9.p("build", n), (1, 1))  # both older than the final
    mixed = lambda vid: json.dump({"final_sha": pk.sha(pr9.p("out", "t.mp4")),  # noqa: E731
                                   "inputs": {f: pk.sha(pr9.p(f)) for f in ("voice/narration.wav", "audio/bed.m4a", vid)}},
                                  open(pr9.p("audio", "mix.json"), "w"))
    mixed("build/alt.mp4")
    r = package(pr9)
    check(r.returncode != 0 and "mixed from build/alt.mp4" in r.stderr and not os.path.exists(pr9.p("deliver")),
          "a final mixed from another video (mix.py --video) than the render source/ makes is refused", r.stderr)
    mixed("build/silent.mp4")
    r = package(pr9)
    check(r.returncode == 0, "a final mixed from the configured render is delivered", r.stderr)
    pr6 = package_project(tmp, "dlv-timing")
    rep = json.load(open(pr6.p("qa", "report.json")))
    rep.update(timing_sha=pk.sha(pr6.p("timing.json")), timeline_sha=pk.sha(pr6.p("timeline.json")))
    json.dump(rep, open(pr6.p("qa", "report.json"), "w"))
    json.dump({"lines": [{"cap": "a re-voiced line", "voiceAt": 0.4, "voiceDur": 0.5, "end": 1.0}]}, open(pr6.p("timing.json"), "w"))
    r = package(pr6)
    check(r.returncode != 0 and "timing.json changed after QA" in r.stderr and not os.path.exists(pr6.p("deliver")),
          "a timing.json changed after QA is refused, so its captions never ship with the film QA checked")
    pr7 = package_project(tmp, "dlv-timing-old")  # a report from before qa.py recorded the timing
    t = os.path.getmtime(pr7.p("qa", "report.json")) + 5
    os.utime(pr7.p("timeline.json"), (t, t))
    r = package(pr7)
    check(r.returncode != 0 and "timeline.json changed after QA" in r.stderr,
          "with an older report, a timeline.json newer than the report is refused", r.stderr)


def test_voice_swap(tmp):
    print("voice swap")
    fakes, bin_, film, victims = (os.path.join(tmp, d) for d in ("mods", "bin", "film", "victims"))
    for d in (fakes, bin_, film, victims):
        os.makedirs(d)
    pathlib.Path(fakes, "edge_tts.py").write_text(
        "class Communicate:\n"
        "    def __init__(self, text, voice):\n        pass\n\n"
        "    async def save(self, path):\n        open(path, 'wb').write(b'mp3')\n")
    for name, body in (("ffprobe", "print('1.0')"), ("ffmpeg", "open(sys.argv[-1], 'w').write('re-voiced')")):
        tool = pathlib.Path(bin_, name)
        tool.write_text(f"#!{sys.executable}\nimport sys\n{body}\n")
        tool.chmod(0o755)
    pathlib.Path(film, "t.mp4").write_bytes(b"film")
    pathlib.Path(film, "bed.m4a").write_bytes(b"bed")
    json.dump([{"say": "hi", "start": 0.0, "dur": 1.0}], open(os.path.join(film, "timeline.json"), "w"))
    out = os.path.join(film, "t-en-GB-SoniaNeural.mp4")
    pathlib.Path(victims, "notes.txt").write_text("not the pipeline's")
    os.symlink(os.path.join(victims, "notes.txt"), out)
    tmpd = os.path.join(tmp, "tmpd")
    os.makedirs(tmpd)
    env = dict(os.environ, PYTHONPATH=fakes, PATH=bin_ + os.pathsep + os.environ.get("PATH", ""), TMPDIR=tmpd)
    r = subprocess.run([sys.executable, os.path.join(S, "edge_voice_swap.py"), "en-GB-SoniaNeural"], cwd=film, env=env,
                       capture_output=True, text=True)
    check(r.returncode == 0 and os.listdir(tmpd) == [], "the swap removes its temporary audio when it ends", str(os.listdir(tmpd)))
    check(r.returncode == 0 and pathlib.Path(victims, "notes.txt").read_text() == "not the pipeline's"
          and not os.path.islink(out) and pathlib.Path(out).read_text() == "re-voiced",
          "a link where the re-voiced video goes is replaced, not written through", r.stderr)


def test_voice_engines(tmp):
    print("voice engines")
    v = load("voice")
    check([v.voice_engine(x) for x in ("en-IN-NeerjaNeural", "af_heart", "en_US-lessac-medium", "custom", None)]
          == ["edge-tts", "kokoro", "piper", None, None], "a voice name maps to the engine it belongs to")
    vs, pr = make_project(tmp, "robotic-mix")
    lines = [{"id": f"l{i}", "chapter": 0, "cap": "hi", "say": "hi"} for i in range(3)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    os.makedirs(pr.p("voice", "lines"))
    for i, eng in enumerate(("espeak-ng", "espeak-ng", "kokoro")):
        json.dump({"engine": eng, "voice": "x", "speed": 1.0, "lang": None, "say": "hi"},
                  open(pr.p("voice", "lines", f"l{i}.wav.key"), "w"))
    json.dump({"script_hash": vs.sha(pr.p("script.json")), "engine": "kokoro", "total": 9,
               "lines": [{"id": f"l{i}", "voiceDur": 1.0} for i in range(3)]}, open(pr.p("timing.json"), "w"))
    g = vs.gate_voice(pr)
    check(failed(g, "one engine voiced every line") and failed(g, "robotic"),
          "robotic clips reused beside a natural engine fail the voice gate, whatever timing.json says")
    for i in (0, 1):
        os.remove(pr.p("voice", "lines", f"l{i}.wav.key"))
    t = json.load(open(pr.p("timing.json")))
    json.dump(dict(t, engines=["espeak-ng", "kokoro"]), open(pr.p("timing.json"), "w"))
    check(failed(vs.gate_voice(pr), "robotic"),
          "deleting the robotic clips' engine records does not hide them from the voice gate")
    t.pop("engines", None)
    json.dump(dict(t, engine="kokoro"), open(pr.p("timing.json"), "w"))
    check(failed(vs.gate_voice(pr), "one engine voiced every line"),
          "with an older timing.json (one engine named, no list), a deleted engine record fails the voice gate")
    if not (have("numpy") and have("soundfile")):
        return skip("voice.py main needs numpy and soundfile for the cache runs")
    import numpy as np
    proj = os.path.join(tmp, "voice-rerun")
    os.makedirs(proj)
    json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(os.path.join(proj, "script.json"), "w"))

    class Fake:  # stands in for an engine reached after a fallback (kokoro failed, edge-tts served)
        name, voice_name = "edge-tts", "en-US-AriaNeural"

        def say(self, text):
            return np.full(12000, 0.1, np.float32)
    calls = []

    def fake_pick(*args, **kw):
        calls.append(1)
        return Fake(), ["kokoro: model download blocked"]

    def voice_run(*extra):
        vm = load("voice")
        vm.pick_engine = fake_pick
        argv, sys.argv = sys.argv, ["voice.py", "--project", proj, *extra]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                vm.main()
            return 0
        except SystemExit as e:
            return e.code or 0
        finally:
            sys.argv = argv
    tpath = os.path.join(proj, "timing.json")
    voice_run()
    t1 = json.load(open(tpath))
    voice_run()
    t2 = json.load(open(tpath))
    check(len(calls) == 1 and t1["hash"] == t2["hash"] and t2["fallbacks"] == t1["fallbacks"] != [],
          "re-running voice.py with nothing changed keeps the timing hash and the recorded fallbacks")
    keyf = os.path.join(proj, "voice", "lines", "l1.wav.key")
    k = json.load(open(keyf))
    json.dump(dict(k, engine="espeak-ng"), open(keyf, "w"))
    code = voice_run("--only-timing")
    check(code not in (0, None), "--only-timing will not reuse a robotic clip without --allow-robotic")
    voice_run()
    check(len(calls) == 2 and json.load(open(keyf))["engine"] == "edge-tts",
          "a natural run re-voices a robotic clip from an earlier --allow-robotic run instead of reusing it")
    import soundfile as sf
    nar, clip = os.path.join(proj, "voice", "narration.wav"), os.path.join(proj, "voice", "lines", "l0.wav")
    m0, h0 = os.stat(nar).st_mtime_ns, json.load(open(tpath))["hash"]
    voice_run()
    check(os.stat(nar).st_mtime_ns == m0, "a re-run with the same clips leaves narration.wav as it was")
    x, sr = sf.read(clip, dtype="float32")
    before = vs.sha(nar)
    sf.write(clip, x * 0.5, sr)  # the same length, other samples: a clip re-made from a cleared cache
    voice_run()
    check(json.load(open(tpath))["hash"] == h0 and vs.sha(nar) != before,
          "a clip re-made with the same length (same timing hash) is in the new narration.wav")
    pathlib.Path(keyf).write_text('{"engine": "edge')  # a run cut off while it wrote this record
    n = len(calls)
    try:
        code = voice_run()
    except ValueError:
        code = "a traceback"
    check(code == 0 and len(calls) == n + 1 and json.load(open(keyf))["engine"] == "edge-tts"
          and not os.path.exists(keyf + ".tmp"), "a cut-off cache record re-voices its line instead of stopping the run", str(code))
    k = json.load(open(keyf))
    json.dump(dict(k, voice="en-US-GuyNeural"), open(keyf, "w"))  # one line left by a change of voice cut short
    code = voice_run("--only-timing")
    check(code not in (0, None) and "not all voiced alike" in str(code),
          "--only-timing refuses clips of one engine in two voices (the voice gate compares only engines)", str(code))
    keys = [os.path.join(proj, "voice", "lines", f"l{i}.wav.key") for i in range(3)]
    for kf in keys:
        k = json.load(open(kf))
        json.dump(dict(k, voice="en-US-AriaNeural", speed=1.2, request=dict(k["request"], speed=1.2)), open(kf, "w"))
    code = voice_run("--only-timing")
    check(code == 0 and json.load(open(tpath))["speed"] == 1.2,
          "--only-timing over clips voiced alike re-times them and records their own speed", str(code))
    vm = load("voice")
    model = os.path.join(tmp, "model.onnx")
    pathlib.Path(model).write_bytes(b"pinned weights")
    pin = vm.sha256_of(model)
    first = vm.verified(model, pin)
    st = os.stat(model)
    pathlib.Path(model).write_bytes(b"altered weight")  # the same size, its mtime put back as cp -p would
    os.utime(model, ns=(st.st_atime_ns, st.st_mtime_ns))
    check(first and not vm.verified(model, pin), "a model rewritten at the same size with its old mtime is hashed again and refused")
    empty = os.path.join(tmp, "voice-empty")
    os.makedirs(empty)
    json.dump({"meta": {"title": "t"}, "lines": []}, open(os.path.join(empty, "script.json"), "w"))
    r4 = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", empty], capture_output=True, text=True)
    check(r4.returncode != 0 and "no lines" in (r4.stdout + r4.stderr) and "Traceback" not in r4.stderr,
          "an empty script stops with a message, not a traceback")


def test_qa_holes(tmp):
    print("qa holes")
    if not have("numpy"):
        return skip("qa.py needs numpy")
    q = load("qa")
    check(q.edge_fade(0.0, 1.0, 20) and q.edge_fade(18.5, 20, 20), "a short fade in at the start and a fade out at the end are allowed")
    check(not q.edge_fade(0.0, 8.0, 20) and not q.edge_fade(6.0, 20, 20), "black from 0 to 8 s, or from 6 s to the end, is not a fade")
    v, pr = make_project(tmp, "qa-waive")
    os.makedirs(pr.p("out"))
    os.makedirs(pr.p("qa"))
    final = pr.p("out", "t.mp4")
    pathlib.Path(final).write_bytes(b"pretend film")
    base = [{"name": n, "ok": True, "level": "fail", "detail": "ok"} for n in v.QA_HARD_CHECKS if n != "flicker"]
    for fl, what in (({"ok": False, "detail": "skipped (--skip-flicker): run the full check", "skipped": True,
                       "waived": "fine"}, "a skipped check that was waived"),
                     ({"ok": False, "detail": "2 single-frame flashes", "waived": "waived"}, "a waiver without a reason")):
        checks = base + [dict(fl, name="flicker", level="fail")]
        json.dump({"video_sha": v.sha(final), "checks": checks, "pass": True}, open(pr.p("qa", "report.json"), "w"))
        check(failed(v.gate_qa(pr), "qa: flicker"), f"{what} fails the qa gate")
    if not have(exe="ffmpeg"):
        return skip("a qa.py run needs ffmpeg")
    swap = os.path.join(tmp, "other.mp4")
    for out, hz in ((final, 220), (swap, 330)):  # two 2 s films: the one QA starts on, and one a mix writes meanwhile
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=64x64:d=2:r=30", "-f", "lavfi",
                        "-i", f"sine=f={hz}:d=2:sample_rate=48000", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out], check=True)
    os.makedirs(pr.p("voice"), exist_ok=True)
    write_wav(pr.p("voice", "narration.wav"), [0.0] * 32000)
    json.dump({"total": 2.0, "lines": [{"id": "a", "chapter": 0, "start": 0, "voiceAt": 0.2, "voiceDur": 1.0, "dur": 2.0}],
               "chapters": [{"n": 0, "name": "Intro", "start": 0, "end": 2.0}]}, open(pr.p("timing.json"), "w"))
    pr.s["config"] = {"final": "out/t.mp4", "width": 64, "height": 64, "fps": 30}
    pr.save()
    started = v.sha(final)
    q = load("qa")
    real = q.loudness

    def loudness_then_swap(video):  # a mix.py run finishing while QA is still reading the film
        r = real(video)
        shutil.copyfile(swap, final)
        return r
    q.loudness = loudness_then_swap
    argv, sys.argv = sys.argv, ["qa.py", "--project", pr.root, "--skip-flicker", "--skip-moving-text", "--skip-captions"]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            q.main()
    except SystemExit:
        pass
    finally:
        sys.argv = argv
    rep = json.load(open(pr.p("qa", "report.json")))
    moved = [c for c in rep["checks"] if c["name"] == "inputs-unchanged"]
    check(rep["video_sha"] == started and moved and not moved[0]["ok"] and not rep["pass"],
          "a final replaced while QA runs fails QA, and the report names the film it checked, not the new one")


def test_text_gates(tmp):
    print("text gates")
    v, pr = make_project(tmp, "text-gates")
    body = "{} with enough words to count as written."
    secs = ["Topic", "Audience", "Format", "Persistent subject", "Style"]
    head = "".join(f"## {s}\n{body.format(s)}\n\n" for s in secs)
    code = "```cpp\n#include <vector>\nint main() { return 0; }  // compiled and ran: output 7 verified\n```\n"
    pathlib.Path(pr.p("brief.md")).write_text(head + "## Facts\n" + code + "\n## Output\nDeliver to deliver/ in the project.\n")
    g = v.gate_brief(pr)
    check(not failed(g, "'Facts' section is filled in") and not failed(g, "'Output'"), "a Facts section that opens with #include passes")
    pathlib.Path(pr.p("brief.md")).write_text(head + "## Facts\nVerified: compiled and ran, output 7.\n```python\n"
                                              "# output check: compare the printed path with the expected one\nx = 1\n```\n")
    check(failed(v.gate_brief(pr), "brief has a 'Output' section"), "a # comment in a code block does not count as the Output heading")
    nested = "````markdown\nA brief can show a fenced block:\n```\n## Output\nan example heading inside it\n```\n````\n"
    pathlib.Path(pr.p("brief.md")).write_text(head + "## Facts\nVerified: compiled and ran, output 7.\n" + nested)
    check(failed(v.gate_brief(pr), "brief has a 'Output' section"),
          "a ``` line inside a ```` block does not end it, so a heading there is still code")
    indented = "```text\nan example:\n    ```\n## Output\nstill inside the block\n```\n"
    pathlib.Path(pr.p("brief.md")).write_text(head + "## Facts\nVerified: compiled and ran, output 7.\n" + indented)
    check(failed(v.gate_brief(pr), "brief has a 'Output' section"),
          "a fence line indented 4 spaces is content, so it does not end the block")
    lines = [{"id": f"p{i}", "chapter": "1", "cap": "hi", "say": "hi"} for i in range(3)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro", "One"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    check(failed(v.gate_script(pr), "chapter must be a whole number"), "a chapter written as a string fails the script gate")
    lines = [{"id": 7, "chapter": 0, "cap": "hi", "say": "hi"}] + lines[1:]
    json.dump({"meta": {"title": "t", "chapters": ["Intro", "One"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    try:
        check(failed(v.gate_script(pr), "line ids"), "a numeric line id fails the script gate instead of crashing it")
    except TypeError:
        check(False, "a numeric line id fails the script gate instead of crashing it")
    lines = [{"id": f"p{i}", "chapter": 0, "cap": "hi", "say": "hi", "think": "2.5s" if i == 1 else 0} for i in range(3)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"], "speed": "fast"}, "lines": lines}, open(pr.p("script.json"), "w"))
    try:
        check(failed(v.gate_script(pr), "speed, pauses and leads are numbers"),
              "a speed or think written as text fails the script gate instead of crashing it")
    except (TypeError, ValueError):
        check(False, "a speed or think written as text fails the script gate instead of crashing it")
    lines = [{"id": f"p{i}", "chapter": 0, "cap": "hi", "say": "hi"} for i in range(3)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"], "music": "clam"}, "lines": lines}, open(pr.p("script.json"), "w"))
    check(failed(v.gate_script(pr), "meta.music is a mood music.py makes"), "a misspelt music mood (clam) fails the script gate")
    if have("numpy") and have("soundfile"):
        json.dump({"total": 3.0, "lines": [], "chapters": []}, open(pr.p("timing.json"), "w"))
        r = subprocess.run([sys.executable, os.path.join(S, "music.py"), "--project", pr.root], capture_output=True, text=True)
        check(r.returncode != 0 and "meta.music is 'clam'" in r.stderr and "Traceback" not in r.stderr,
              "music.py stops on a misspelt mood with a message, not a KeyError", r.stderr[-300:])
    lines = [{"id": f"p{i}", "chapter": c, "cap": "hi", "say": "hi"} for i, c in enumerate((0, 0, 1, 0))]
    json.dump({"meta": {"title": "t", "chapters": ["Intro", "One"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    check(failed(v.gate_script(pr), "each chapter is one run of lines"),
          "a chapter that comes back after another (0, 1, 0) fails the script gate")
    lines[3]["chapter"] = 1
    json.dump({"meta": {"title": "t", "chapters": ["Intro", "One"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    check(not failed(v.gate_script(pr), "each chapter is one run of lines"), "chapters in one run each pass")
    for doc, needle in (([], "script.json is an object"), ("lines", "script.json is an object"),
                        ({"meta": None, "lines": []}, "meta is an object and lines a list")):
        json.dump(doc, open(pr.p("script.json"), "w"))
        try:
            check(failed(v.gate_script(pr), needle), f"a script.json of {json.dumps(doc)} fails the script gate instead of crashing it")
        except AttributeError:
            check(False, f"a script.json of {json.dumps(doc)} fails the script gate instead of crashing it")
    lines = [{"id": f"p{i}", "chapter": 0, "cap": "hi", "say": "hi"} for i in range(3)]
    pr.s["config"] = {"width": 1920, "height": 1080, "fps": 30}
    pr.save()
    for frame, bad in (({"width": 1920, "height": 1080, "fps": 30}, False), ({"width": "1920"}, True), ({"fps": "30"}, True),
                       ({"width": 1921}, True), ({"height": 1080.5}, True), ({"width": 1920.0}, False)):
        json.dump({"meta": {"title": "t", "chapters": ["Intro"], **frame}, "lines": lines}, open(pr.p("script.json"), "w"))
        check(failed(v.gate_script(pr), "meta width, height and fps") == bad,
              f"meta {json.dumps(frame)} {'fails' if bad else 'passes'} the script gate")
    pr.s["config"] = {}
    pr.save()
    for cue, bad in (({"kind": "pop", "at": 0.5}, False), ({"kind": "whoos"}, True), ({"kind": "pop", "at": "soon"}, True),
                     ({"kind": "pop", "at": "end"}, False), ({"kind": "pop", "on": "HI"}, False),
                     ({"kind": "pop", "on": "hi", "at": 0.2}, False), ({"kind": "pop", "on": "bye"}, True),
                     ({"kind": "pop", "on": "hi", "at": "end"}, True), ({"kind": "pop", "on": ""}, True)):
        lines[1]["sfx"] = [cue]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        check(failed(v.gate_script(pr), "sound-effect cues are ones music.py makes") == bad,
              f"an sfx cue {json.dumps(cue)} {'fails' if bad else 'passes'} the script gate")
    if have("numpy") and have("soundfile"):
        lines[1]["sfx"] = [{"kind": "whoos"}]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        json.dump({"total": 3.0, "chapters": [{"n": 0, "name": "Intro", "start": 0.0, "end": 3.0}],
                   "lines": [{"id": f"p{i}", "chapter": 0, "voiceAt": i + 0.2, "voiceDur": 0.5} for i in range(3)]},
                  open(pr.p("timing.json"), "w"))
        r = subprocess.run([sys.executable, os.path.join(S, "music.py"), "--project", pr.root], capture_output=True, text=True)
        check(r.returncode != 0 and "sfx cue" in r.stderr and "Traceback" not in r.stderr
              and not os.path.exists(pr.p("audio", "music.wav")),
              "music.py stops on a misspelt effect before making the music, with a message, not a ValueError", r.stderr[-300:])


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
    code = (f"import {{ contentType }} from {pathlib.Path(S, 'servepath.mjs').as_uri()!r};\n"
            "console.log(JSON.stringify(['a.mjs', 'main.JS', 'Scene.HTML', 'd.csv', 'x.bin'].map(contentType)));\n")
    out = node(code, tmp)
    check(out.stdout.strip() == json.dumps(["text/javascript", "text/javascript", "text/html", "text/csv",
                                             "application/octet-stream"], separators=(",", ":")),
          "a module (.mjs, main.JS) is served as JavaScript whatever the case of its extension", out.stdout + out.stderr)
    own = [k for k in ("shared/scripts/capture.mjs", "skills/motion-video/scripts/motion_check.mjs",
                       "skills/gsap-video/scripts/gsap_check.mjs") if "const TYPES" in open(os.path.join(ROOT, k)).read()]
    check(not own, "the renderer and the kits' checkers serve with servepath.mjs's one table" + (f" (own table: {own})" if own else ""))


def test_segment_manifest(tmp):
    print("segment manifest")
    if not have(exe="node"):
        return skip("segmanifest.mjs needs node")
    good = {"segments": [{"i": 0, "file": "seg_0000.mp4", "a": 0, "b": 30, "done": True}, {"i": 1, "file": "seg_0001.mp4", "a": 30, "b": 60, "done": False}]}
    bad1 = json.loads(json.dumps(good)); bad1["segments"][1]["file"] = "../../etc/x.mp4"
    bad2 = json.loads(json.dumps(good)); bad2["segments"][0]["b"] = 999
    gap = json.loads(json.dumps(good)); gap["segments"][1]["a"] = 40
    late = {"segments": [{"i": 0, "file": "seg_0000.mp4", "a": 30, "b": 60, "done": False}]}
    code = (f"import {{ manifestOk, concatLine }} from {pathlib.Path(S, 'segmanifest.mjs').as_uri()!r};\n"
            f"console.log(JSON.stringify([manifestOk({json.dumps(good)}, 60), manifestOk({json.dumps(bad1)}, 60), manifestOk({json.dumps(bad2)}, 60), manifestOk(null, 60)]));\n"
            f"console.log(JSON.stringify([manifestOk({json.dumps(gap)}, 60), manifestOk({json.dumps(good)}, 90), manifestOk({json.dumps(late)}, 60), manifestOk({json.dumps(late)}, 60, 30)]));\n"
            "console.log(concatLine(\"/tmp/o'brien/seg_0000.mp4\"));\n")
    out = node(code, tmp).stdout.strip().splitlines() + ["", "", ""]
    check(out[0] == "[true,false,false,false]", "a manifest naming another file or a frame range past the film is refused")
    check(out[1] == "[false,false,false,true]", "a manifest with a gap, or one that stops short of the film, is refused")
    check(out[2] == "file '/tmp/o'\\''brien/seg_0000.mp4'", "a ' in a segment path is escaped in the concat list")
    for f in ("skills/hyperframes-video/scripts/render_hyperframes.mjs", "skills/revideo-video/scripts/render_revideo.mjs",
              "shared/scripts/capture.mjs"):
        check("manifestOk(man" in open(os.path.join(ROOT, f)).read(), f"{f.split('/')[-1]} checks the manifest before resuming")
    pinned = [str(f.relative_to(ROOT)) for f in pathlib.Path(ROOT, "skills").glob("*/scripts/*.mjs")
              if re.search(r"/chromium(_headless_shell)?-\d+", f.read_text())]
    check(not pinned, "no render script names one build of the cloud image's browser (the number changes under it)", pinned)
    page = os.path.join(tmp, "page")
    os.makedirs(os.path.join(page, "node_modules"))
    pathlib.Path(page, "scene.js").write_text("draw(1)")
    os.symlink(page, os.path.join(page, "loop"))  # a linked folder that leads back to the page
    stamp = (f"import {{ sourceStamp }} from {pathlib.Path(S, 'segmanifest.mjs').as_uri()!r};\n"
             f"console.log(sourceStamp({json.dumps(page)}));\n")
    s0 = node(stamp, tmp).stdout.strip()
    st = os.stat(os.path.join(page, "scene.js"))
    pathlib.Path(page, "scene.js").write_text("draw(2)")  # same size, and its time put back as a generator might
    os.utime(os.path.join(page, "scene.js"), ns=(st.st_atime_ns, st.st_mtime_ns))
    s1 = node(stamp, tmp).stdout.strip()
    pathlib.Path(page, "node_modules", "dep.js").write_text("x")
    s2 = node(stamp, tmp).stdout.strip()
    check(len(s0) == 16 and s1 != s0 and s2 == s1,
          "the resume stamp changes with a file's bytes (same size and time), not with node_modules, and survives a link loop")
    cap = open(os.path.join(S, "capture.mjs")).read()
    check("sourceStamp(ROOT)" in cap, "capture.mjs resumes on the source stamp")
    check("if (sourceStamp(ROOT) !== stamp)" in cap[cap.index("const left = "):cap.index("const list = path.join(segDir")],
          "capture.mjs takes the stamp again before joining, so an edit made while it rendered is not joined into one film")
    for w in ("0", "-1", "two"):
        r = subprocess.run(["node", os.path.join(S, "capture.mjs"), "--page", os.path.join(page, "index.html"), "--workers", w,
                            "--out", os.path.join(tmp, "w", "silent.mp4")], capture_output=True, text=True, timeout=60)
        check(r.returncode == 2 and "must be a whole number of 1 or more" in r.stderr,
              f"capture.mjs refuses --workers {w} before rendering anything", r.stderr[-300:])
    mc = open(os.path.join(ROOT, "skills", "motion-video", "scripts", "motion_check.mjs")).read()
    check("'npm', ['root', '-g']" in mc and "for (const name of ['playwright-core', 'playwright'])" in mc,
          "motion_check.mjs looks for Playwright where capture.mjs does (npm's global folder, playwright-core first)")
    if have(exe="ffmpeg"):
        d = os.path.join(tmp, "o'brien")
        os.makedirs(d)
        for i in range(2):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=32x32:d=0.5:r=10",
                            "-pix_fmt", "yuv420p", os.path.join(d, f"seg_{i:04d}.mp4")], check=True)
        lines = node(f"import {{ concatLine }} from {pathlib.Path(S, 'segmanifest.mjs').as_uri()!r};\n"
                     f"console.log([0, 1].map((i) => concatLine({json.dumps(d)} + `/seg_000${{i}}.mp4`)).join('\\n'));\n", tmp).stdout
        pathlib.Path(d, "list.txt").write_text(lines)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(d, "list.txt"),
                            "-c", "copy", os.path.join(d, "all.mp4")], capture_output=True, text=True)
        check(r.returncode == 0 and os.path.getsize(os.path.join(d, "all.mp4")) > 0, "ffmpeg joins segments in a folder named o'brien")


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


def test_timing_pace(tmp):
    print("timing and pace")
    v = load("voice")
    import argparse
    a = argparse.Namespace(intro_lead=0.4, chapter_gap=0.8, lead=0.25, pad=0.35, outro_tail=1.0, chapter_lead=1.0)
    script = {"meta": {"chapters": ["Intro", "One", "Two"]}, "lines": [
        {"id": "a", "chapter": 0, "cap": "a", "say": "a"}, {"id": "b", "chapter": 1, "cap": "b", "say": "b"},
        {"id": "c", "chapter": 1, "cap": "c", "say": "c"}, {"id": "d", "chapter": 2, "cap": "d", "say": "d", "lead": 0.5}]}
    T = v.build_timing(script, {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0}, a)
    L = {ln["id"]: ln for ln in T["lines"]}
    gap = lambda i: round(L[i]["voiceAt"] - L[i]["start"], 3)
    check(gap("a") == 0.25 and gap("b") == 1.0 and gap("c") == 0.25,
          "a chapter's first line waits chapter_lead (1 s) for the card; the film's first line and later lines keep lead")
    check(gap("d") == 0.5, "a line's own lead wins over chapter_lead")
    check(T["chapters"][1]["start"] == L["b"]["start"], "a chapter starts where its first line's slot starts (the card's time)")
    if not have("numpy"):
        return skip("say_line needs numpy")
    import numpy as np
    calls = []

    class Eng:
        def say(self, text):
            calls.append(text)
            return np.full(int(0.5 * v.SR), 0.3, dtype=np.float32)
    x = v.say_line(Eng(), "From zero to one. Is that a stop? Yes", 0.3)
    check(calls == ["From zero to one.", "Is that a stop?", "Yes"], "a line is voiced one sentence at a time")
    check(abs(len(x) / v.SR - (1.5 + 2 * 0.3)) < 0.01, "sentences are joined by sentence_pause seconds of silence")
    calls.clear()
    v.say_line(Eng(), "Use 3.5 or k = 2. Done", 0.3)
    check(calls == ["Use 3.5 or k = 2.", "Done"], "a decimal point does not split a sentence")
    calls.clear()
    v.say_line(Eng(), "One. Two", 0)
    check(calls == ["One. Two"], "sentence_pause 0 voices the line in one call, as before")
    check(v.sentences('He said "stop." Then left.') == ['He said "stop."', "Then left."]
          and v.sentences("東京です。大阪です！次") == ["東京です。", "大阪です！", "次"],
          "a closing quote, and Japanese or Chinese 。？！ with no space after, end a sentence")
    check(v.sentences("Use a heap, e.g. a min-heap. Dr. Rao and J. K. agree. No. Next")
          == ["Use a heap, e.g. a min-heap.", "Dr. Rao and J. K. agree.", "No.", "Next"],
          "e.g., Dr. and initials do not end a sentence; a short word like No. still does")
    grab = lambda p: (lambda t: t[t.index("ABBREV ="):t.index("return [p for p in out if p]")])(open(p).read())
    check(grab(os.path.join(S, "voice.py")) == grab(os.path.join(S, "edge_voice_swap.py")),
          "edge_voice_swap.py splits sentences exactly as voice.py does")
    st = load("vstate")
    one = lambda ch, say, **kw: {"chapter": ch, "say": say, **kw}
    sc = {"meta": {"chapters": ["a", "b"], "speed": 1.0, "sentence_pause": 0.3, "chapter_lead": 1.0},
          "lines": [one(0, "One two three. Four five six."), one(1, "Seven eight nine.")]}
    base = 9 / 3.0 + 0.6 * 2 + 0.8 + 0.4
    check(abs(st.estimate_seconds(sc) - (base + 0.3 + 0.75)) < 1e-6,
          "the length estimate counts sentence pauses and the chapter lead")
    sc["lines"][1]["lead"] = 0.5
    sc["meta"]["sentence_pause"] = 0
    check(abs(st.estimate_seconds(sc) - base) < 1e-6,
          "a line with its own lead, or sentence_pause 0, adds nothing to the estimate")


def test_moving_text(tmp):
    print("moving text")
    L = load("legibility")
    f = lambda text, box, px=20.0, c=3.0: {"text": text, "box": box, "px": px, "contrast": c, "fail": ["small"]}
    report = []
    for k in range(12):
        word = "INTUITON" if k == 6 else "INTUITION"                                        # OCR drops a letter once
        fails = [f(word, [100, 500 + k, 600, 600 + k], 40, 4.2)] if k >= 2 else []   # at rest from frame 2 on
        if k == 3:
            fails.append(f("the old caption fades out", [400, 950, 1500, 1000]))             # a caption swap: one frame
        if k == 4:
            fails.append(f("as the next one fades in", [420, 950, 1480, 1000]))              # each, in the same place
        if k == 5:
            fails.append(f("fading", [1200, 200, 1500, 250]))                                 # one frame: motion
        if k in (8, 9):
            fails.append(f("flying", [200 + 400 * k, 800, 500 + 400 * k, 850]))               # moves 400 px a frame
        report.append({"fails": fails})
    times = [(k + 0.5) / 4 for k in range(12)]
    runs = L.dwell(report, times, 0.25, 0.5)
    by = {}
    for r in runs:
        by.setdefault(r["text"], []).append(r)
    check(len(by["INTUITION"]) == 1 and by["INTUITION"][0]["long"] and by["INTUITION"][0]["seconds"] == 2.5,
          "a failing text that stays put is followed across frames into one long run")
    check(not by["fading"][0]["long"], "a text failing for one frame (a fade) is motion, not a failure")
    w = L.dwell([{"fails": [f("label", [0, 0, 100, 40], 20.0, 4.0)]}, {"fails": [f("label", [0, 0, 100, 40], 30.0, 2.0)]}],
                [0.125, 0.375], 0.25, 0.5)[0]
    check(w["worst_px"] == 20.0 and w["worst_contrast"] == 2.0, "a run reports its smallest size and lowest contrast, each from its own frame")
    check(all(not r["long"] for r in by["flying"]) and len(by["flying"]) == 2,
          "a text flying across the frame is not joined into a run")
    check(not any(r["long"] for r in runs if "caption" in r["text"] or "next one" in r["text"]),
          "two captions swapping in one place are two texts, not one run")
    swap = L.dwell([{"fails": [f("Step 1", [400, 950, 700, 1000])]}, {"fails": [f("Step 2", [400, 950, 700, 1000])]}],
                   [0.125, 0.375], 0.25, 0.5)
    check(len(swap) == 2 and not any(r["long"] for r in swap),
          "a caption swap from 'Step 1' to 'Step 2' in one place is two one-frame texts, not a 0.5 s run")
    check(not L.same_words("Part A", "Part B") and not L.same_words("Step 10 of 20", "Step 11 of 20")
          and L.same_words("Step 1", "Ste 1") and L.same_words("Step 1", "Step") and L.same_words("Step 10 of 20", "Step 1O of 20"),
          "texts whose numbers or lone capitals differ are two texts; a letter or label OCR dropped is still the same text")
    vs = load("vstate")
    check("moving-text" in vs.QA_HARD_CHECKS, "the qa gate requires the moving-text check")
    if not (have("numpy") and have(exe="ffmpeg")):
        return skip("qa.py needs numpy and ffmpeg")
    q = load("qa")
    check(hasattr(q, "moving_text") and hasattr(q, "chapter_entry"), "qa.py has the moving-text and chapter-entry checks")
    blank = os.path.join(tmp, "blank.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:d=4", "-pix_fmt", "yuv420p", blank], check=True)
    ce = q.chapter_entry(blank, {"lines": [{"chapter": 0, "voiceAt": 0.5}, {"chapter": 1, "voiceAt": 2.0}]})
    check(ce == [(1, 2.0, 0.0, 0.0)], f"a chapter still blank a second after its first word is reported late ({ce})")



def test_sample_grid(tmp):
    print("sample grid and chapter stills")
    if not (have(exe="ffmpeg") and have("numpy")):
        return skip("needs ffmpeg and numpy")
    import numpy as np
    L = load("legibility")
    # a 30 fps film whose frame n has luma 2n: the frame a sample shows says which source frame it was
    v = os.path.join(tmp, "grid.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=30:d=4,geq=lum='N*2':cb=128:cr=128",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-qp", "0", v], check=True)
    def shown(path):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], capture_output=True).stdout
        return raw[64 * 32] / 2 / 30.0   # the film time of the source frame
    d = os.path.join(tmp, "grid")
    os.makedirs(d)
    paths, times = L.sample(v, 2.0, d)
    off = [abs(shown(p) - t) for p, t in zip(paths, times)]
    check(max(off) <= 1 / 30 + 1e-3, f"sample() labels each frame with the time it shows (worst {max(off):.3f} s)")
    f = os.path.join(tmp, "between.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{times[0] + 0.25:.3f}", "-i", v, "-frames:v", "1", f], check=True)
    check(abs(shown(f) - (times[0] + 0.25)) <= 1 / 30 + 1e-3, "a seek to a sample's time + 0.25 s lands between two samples")
    # chapter stills: off a caption swap, backward to the resting line, forward past a chapter's first line
    proj = os.path.join(tmp, "stills")
    os.makedirs(proj)
    json.dump({"chapters": [{"n": 1, "name": "one", "start": 0.0, "end": 1.6}, {"n": 2, "name": "two", "start": 1.6, "end": 4.0}],
               "lines": [{"id": "a", "chapter": 1, "voiceAt": 0.8, "voiceDur": 0.6, "start": 0.0},
                         {"id": "b", "chapter": 2, "voiceAt": 2.0, "voiceDur": 0.5, "start": 1.6},
                         {"id": "c", "chapter": 2, "voiceAt": 2.75, "voiceDur": 1.0, "start": 2.6}]},
              open(os.path.join(proj, "timing.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join(S, "stills.py"), "--project", proj, "--video", v, "--at", "chapters"],
                       capture_output=True, text=True)
    got = {ln.split()[1]: float(ln.split()[2]) for ln in r.stdout.splitlines() if ln.startswith("still ")}
    # ch1 45% = 0.72, 0.08 s before its first line (0.8): after it, 1.2; ch2 45% = 2.68, near line c (not first): 2.4
    check(abs(got.get("ch1-one", 0) - 1.2) < 0.01 and abs(got.get("ch2-two", 0) - 2.4) < 0.01,
          f"a chapter still moves off a caption swap the right way ({got})")
    # at each chapter's first spoken word (0.8 and 2.0), into a folder of their own
    r = subprocess.run([sys.executable, os.path.join(S, "stills.py"), "--project", proj, "--video", v, "--at", "chapter-starts", "--out", "starts"],
                       capture_output=True, text=True)
    # (the times it took, not the picture's grey: ffmpeg 8 stretches the grey range when it writes a jpg, ffmpeg 6 does not)
    at = {ln.split()[1]: float(ln.split()[2]) for ln in r.stdout.splitlines() if ln.startswith("still ")}
    check(at == {"ch1-start-one": 0.8, "ch2-start-two": 2.0} and all(os.path.getsize(os.path.join(proj, "starts", n + ".jpg")) for n in at),
          f"stills.py --at chapter-starts shows the frame where each chapter's voice starts ({at})", r.stderr)


def test_edge_swap(tmp):
    print("edge voice swap")
    if not (have(exe="ffmpeg") and have(exe="ffprobe") and have("numpy") and have("soundfile")):
        return skip("the swap test needs ffmpeg, numpy and soundfile")
    # edge-tts needs speech.platform.bing.com (blocked in the cloud sandbox), so a stand-in module speaks a 300 Hz
    # tone; everything else (reading timeline.json, placing each line, mixing over bed.m4a, muxing) is the real script
    fake = os.path.join(tmp, "fake")
    os.makedirs(fake)
    open(os.path.join(fake, "edge_tts.py"), "w").write(
        "import os, subprocess\n"
        "class Communicate:\n"
        "    def __init__(self, text, voice, rate=None):\n        self.text = text\n"
        "    async def save(self, path):\n"
        "        # FAKE_TAIL: seconds of trailing silence, as real edge-tts clips end with up to a second of it\n"
        "        tail = os.environ.get('FAKE_TAIL', '0')\n"
        "        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=300:duration=0.4',\n"
        "                        '-af', f'apad=pad_dur={tail}', path], check=True)\n")
    run = os.path.join(tmp, "run")
    os.makedirs(run)
    ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, cwd=run)
    ff("-f", "lavfi", "-i", "color=c=black:s=320x180:d=4", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
       "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "film.mp4")
    ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "4", "-c:a", "aac", "bed.m4a")
    json.dump([{"id": "a", "start": 0.5, "dur": 1.2, "say": "One. Two.", "pause": 0.4}, {"id": "b", "start": 2.5, "dur": 1.0, "say": "three", "pause": 0.4}],
              open(os.path.join(run, "timeline.json"), "w"))
    shutil.copy(os.path.join(S, "edge_voice_swap.py"), run)
    r = subprocess.run([sys.executable, "edge_voice_swap.py", "en-IN-NeerjaNeural"], cwd=run, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=fake))
    out = os.path.join(run, "film-en-IN-NeerjaNeural.mp4")
    ok = r.returncode == 0 and os.path.exists(out)
    check(ok, "the swap writes <film>-<voice>.mp4" + ("" if ok else ": " + r.stderr[-400:]))
    if not ok:
        return
    ff("-i", out, "-ac", "1", "-ar", "16000", "a.wav")
    import numpy as np, soundfile as sf
    x, sr = sf.read(os.path.join(run, "a.wav"))
    loud = np.where(np.abs(x) > 0.05)[0] / sr
    starts = [loud[0]] + [t for p, t in zip(loud, loud[1:]) if t - p > 0.3]
    # line a is two sentences: a 0.4 s tone, the line's 0.4 s pause, the second tone
    check(len(starts) == 3 and abs(starts[0] - 0.5) < 0.05 and abs(starts[2] - 2.5) < 0.05,
          "each swapped line starts at its timeline time")
    check(len(starts) == 3 and abs(starts[1] - 1.3) < 0.08, "a swapped line keeps the pause between its sentences")
    os.remove(out)
    # two lines 0.3 s apart: a 0.4 s line cannot fit even sped up 1.35x, so nothing is written
    json.dump([{"id": "a", "start": 0.5, "dur": 0.3, "say": "one", "pause": 0}, {"id": "b", "start": 0.8, "dur": 1.0, "say": "two", "pause": 0}],
              open(os.path.join(run, "timeline.json"), "w"))
    r = subprocess.run([sys.executable, "edge_voice_swap.py", "en-IN-NeerjaNeural"], cwd=run, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=fake))
    check(r.returncode != 0 and "too slowly" in r.stderr and not os.path.exists(out),
          "a line that cannot fit a slot shorter than 0.5 s stops the swap instead of running into the next line",
          r.stderr[-300:])
    # a question whose voice took 0.25 s, then 0.25 s of pad and a 0.4 s think pause before the next line: the
    # countdown starts where that voice ended, so the 0.4 s line has 0.25 s (not the 0.5 s left once the pause is
    # taken off the gap, nor 0.78 s to the next line)
    json.dump([{"id": "a", "start": 0.5, "dur": 0.9, "say": "why", "pause": 0, "voiceDur": 0.25, "think": 0.4},
               {"id": "b", "start": 1.4, "dur": 1.0, "say": "two", "pause": 0}],
              open(os.path.join(run, "timeline.json"), "w"))
    r = subprocess.run([sys.executable, "edge_voice_swap.py", "en-IN-NeerjaNeural"], cwd=run, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=fake))
    check(r.returncode != 0 and "too slowly" in r.stderr and not os.path.exists(out),
          "a line with a think pause must end where its voice ended, so the countdown stays silent", r.stderr[-300:])
    # the same 0.4 s question with 0.8 s of trailing silence, as edge-tts writes it, and a 0.5 s original voice:
    # its speech fits, so the swap goes through and the countdown after it stays silent
    json.dump([{"id": "a", "start": 0.5, "dur": 2.0, "say": "why", "pause": 0, "voiceDur": 0.5, "think": 1.2},
               {"id": "b", "start": 2.5, "dur": 1.4, "say": "two", "pause": 0}],
              open(os.path.join(run, "timeline.json"), "w"))
    r = subprocess.run([sys.executable, "edge_voice_swap.py", "en-IN-NeerjaNeural"], cwd=run, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=fake, FAKE_TAIL="0.8"))
    ok = r.returncode == 0 and os.path.exists(out)
    check(ok, "a question whose speech fits its voice's length swaps even with edge-tts's trailing silence"
          + ("" if ok else ": " + r.stderr[-300:]))
    if ok:
        ff("-i", out, "-ac", "1", "-ar", "16000", "b.wav")
        x, sr = sf.read(os.path.join(run, "b.wav"))
        think = x[int(1.0 * sr):int(2.4 * sr)]  # from where the question's voice ended to the next line
        check(np.abs(think).max() < 0.05, "the swapped question leaves its think countdown silent")
        os.remove(out)
    # a two-sentence question ("One? Two?", 0.2 s pause) whose edge sentences each end in 0.3 s of silence: the first
    # sentence's silence is cut before its pause, so the second starts 0.6 s in (not 0.9 s, squeezed by a speed-up)
    json.dump([{"id": "a", "start": 0.5, "dur": 1.7, "say": "One? Two?", "pause": 0.2, "voiceDur": 1.05, "think": 0.4},
               {"id": "b", "start": 2.2, "dur": 1.0, "say": "three", "pause": 0}],
              open(os.path.join(run, "timeline.json"), "w"))
    r = subprocess.run([sys.executable, "edge_voice_swap.py", "en-IN-NeerjaNeural"], cwd=run, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=fake, FAKE_TAIL="0.3"))
    ok = r.returncode == 0 and os.path.exists(out)
    if ok:
        ff("-i", out, "-ac", "1", "-ar", "16000", "a.wav")
        x, sr = sf.read(os.path.join(run, "a.wav"))
        loud = np.where(np.abs(x) > 0.05)[0] / sr
        onsets = [loud[0]] + [b for a, b in zip(loud, loud[1:]) if b - a > 0.12]
        ok = len(onsets) >= 2 and abs(onsets[1] - 1.1) < 0.05
        os.remove(out)
    check(ok, "a question's sentences lose their own trailing silence before the pause between them",
          r.stderr[-300:] if r.returncode else "")


def test_data_refill(tmp):
    print("data refill")
    mv = os.path.join(ROOT, "skills", "motion-video", "scripts")
    dl = os.path.join(tmp, "deliver")
    src = os.path.join(dl, "source")  # a delivered package: the script beside film.json, the scripts in pipeline/
    os.makedirs(os.path.join(src, "data"))
    os.makedirs(os.path.join(dl, "voice"))
    shutil.copytree(mv, os.path.join(src, "pipeline"), ignore=shutil.ignore_patterns("__pycache__"))
    json.dump({"data": {"s": "data/s.csv"}}, open(os.path.join(src, "film.json"), "w"))
    pathlib.Path(os.path.join(src, "data", "s.csv")).write_text("k,v\na,3\nb,7\n")
    lines = [{"id": f"l{i}", "chapter": 0, "cap": "{{s.v:max}}", "say": "{{s.v:max}} things"} for i in range(3)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(os.path.join(src, "script.template.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join("pipeline", "motion_fill.py"), "--project", "."], cwd=src,
                       capture_output=True, text=True)
    said = dict(ln.split(": ", 1) for ln in r.stdout.splitlines() if ln.startswith(("next, re-voice: ", "then, for the preview: ")))
    cmd = shlex.split(said.get("next, re-voice", ""))
    cp = shlex.split(said.get("then, for the preview", ""))
    emit = cmd[cmd.index("--emit") + 1] if "--emit" in cmd else ""
    check(r.returncode == 0 and len(cmd) > 2 and os.path.isfile(os.path.join(src, cmd[1])) and emit == "timing.js"
          and len(cp) == 3 and os.path.normpath(os.path.join(src, cp[2])) == os.path.join(dl, "voice", "narration.wav"),
          "in deliver/source/, motion_fill.py gives a re-voice command that runs there (pipeline/voice.py, timing.js "
          "beside the page) and the copy the preview plays", r.stdout + r.stderr)
    proj = os.path.join(tmp, "proj")
    os.makedirs(os.path.join(proj, "source", "data"))
    shutil.copy(os.path.join(src, "film.json"), os.path.join(proj, "source"))
    shutil.copy(os.path.join(src, "data", "s.csv"), os.path.join(proj, "source", "data"))
    shutil.copy(os.path.join(src, "script.template.json"), proj)
    r2 = subprocess.run([sys.executable, os.path.join(mv, "motion_fill.py"), "--project", "."], cwd=proj, capture_output=True, text=True)
    line = [ln for ln in r2.stdout.splitlines() if ln.startswith("next, re-voice: ")]
    cmd2 = shlex.split(line[0].split(": ", 1)[1]) if line else []
    check(r2.returncode == 0 and len(cmd2) > 2 and os.path.samefile(os.path.join(proj, cmd2[1]), os.path.join(mv, "voice.py"))
          and cmd2[cmd2.index("--emit") + 1] == os.path.join("source", "timing.js") and "for the preview" not in r2.stdout,
          "in a project, it gives the skill's voice.py with source/timing.js", r2.stdout + r2.stderr)
    mf = load("motion_fill", mv)
    real = os.path.commonpath
    def other_drive(paths):  # what Windows does when a link in source/ leads to another drive
        raise ValueError("Paths don't have the same drive")
    os.path.commonpath = other_drive
    try:
        mf.load_sets(src)
        why = "accepted"
    except SystemExit as e:
        why = str(e)
    except ValueError as e:
        why = f"ValueError: {e}"
    finally:
        os.path.commonpath = real
    check("leads outside source/" in why, "a data file on another Windows drive is refused with a message, not a crash", why)
    if not cmd:
        return  # no command to run: the check above has failed
    if not (have("numpy") and have("soundfile")):
        return skip("running the re-voice needs numpy and soundfile")
    import numpy as np

    class Fake:
        name, voice_name = "kokoro", "af_heart"

        def say(self, text):
            return np.full(12000, 0.1, np.float32)
    vm = load("voice", os.path.join(src, "pipeline"))
    vm.pick_engine = lambda *a, **k: (Fake(), [])
    argv, cwd, sys.argv = sys.argv, os.getcwd(), ["voice.py", *cmd[2:]]
    try:
        os.chdir(src)
        with contextlib.redirect_stdout(io.StringIO()):
            vm.main()
        shutil.copyfile(*cp[1:])
    finally:
        os.chdir(cwd)
        sys.argv = argv
    check(os.path.isfile(os.path.join(src, "timing.js")) and not os.path.exists(os.path.join(src, "source"))
          and os.path.isfile(os.path.join(dl, "voice", "narration.wav")),
          "running those commands writes timing.js beside the page and the narration where the page plays it")


def test_spoken(tmp):
    print("spoken form")
    sp = load("spoken")
    for text, want in (("0.5", "zero point five"), ("y > 0.5", "y is greater than zero point five"),
                       ("-0.5", "minus zero point five"), ("b = -0.5.", "b equals minus zero point five."), ("a[1]", "a of 1"),
                       ("log2(8)", "log base two of 8"), ("1/3", "1 over 3"), ("v1.0.0", "v1.0.0"), ("and/or", "and or"),
                       ("O(n^(k+1))", "order n to the power k plus 1"), ("O(log n)", "order log n"),
                       # prose keeps its dashes and arrows read as words, not maths (review of PR 13)
                       ("The trick - and it's a good one - is simple", "The trick — and it's a good one — is simple"),
                       ("Map each key -> its value", "Map each key to its value"), ("x - 1", "x minus 1"),
                       ("Use the <video> tag", "Use the video tag"), ("1 << 3", "1 shifted left by 3"),
                       ("Disk I/O", "Disk I O"), ("24/7", "24 7"), ("5 m/s", "5 m per s"),
                       ("(a + b)/2", "(a plus b) over 2"), ("1 / (1 + e −s)", "1 over (1 plus e minus s)"),
                       ("It takes 0.5s", "It takes zero point five seconds"), ("$3.50", "3 dollars and 50 cents"), ("$3", "3 dollars"), ("dp[i][j]", "dp of i of j"),
                       ("wait.. what", "wait.. what"), ("0..7", "0 to 7"), ("is 0.5.", "is zero point five."),
                       ("-16 LUFS", "minus 16 LUFS"), ("x-axis", "x-axis"),
                       # a dash between operands is minus, in prose a pause; a flag stays a flag (round 3)
                       ("len - 1", "len - 1"), ("mid = low - high", "mid equals low minus high"),
                       ("right - left + 1", "right minus left plus 1"), ("t2 - t1", "t2 minus t1"),
                       ("x² - 2x + 1", "x squared minus 2x plus 1"), ("Run ls -l to list.", "Run ls -l to list."),
                       ("2.5%", "2 point five percent"), ("std::vector<int>", "std::vector of int"),
                       ("x => x * 2", "x gives x times 2"), ("p is < 0.05", "p is less than zero point zero five"),
                       ("I - and only I - can", "I — and only I - can"),
                       # Codex on 887b01b: modulo, degrees with a unit, unary not
                       ("if i % 2 == 0", "if i modulo 2 equals 0"), ("i % width", "i modulo width"),
                       ("about 50 % of people", "about 50 percent of people"), ("10°C today", "10 degrees Celsius today"),
                       ("If !visited, enqueue it", "If not visited, enqueue it"), ("while (!done)", "while (not done)"),
                       ("Wow! Great", "Wow! Great"), ("$1", "1 dollar"), ("$0.99", "99 cents"), ("€5", "5 euros"),
                       ("£2.50", "2 pounds and 50 pence"), ("$1,000", "1,000 dollars"), ("$5M", "5 million dollars"),
                       # round 4: a dash is minus only between operands or in a chain, a pause before a function
                       # word or to close one; anything else is left for the script gate
                       ("Step 1 - sort the array.", "Step 1 - sort the array."),
                       ("The pointer p - which holds an address - is used.", "The pointer p — which holds an address — is used."),
                       ("There are 3 - not 4 - steps.", "There are 3 — not 4 - steps."),
                       ("Quicksort - usually fast - can degrade to O(n²).", "Quicksort — usually fast - can degrade to order n squared."),
                       ("Then a - ab is what remains.", "Then a - ab is what remains."), ("dp[i] - dp[j]", "dp of i minus dp of j"),
                       ("(x2 - x1)^2", "(x2 minus x1) squared"), ("count - 2", "count - 2"),
                       ("The reflection of x is -x.", "The reflection of x is -x."), ("y = 2 * -x", "y equals 2 times minus x"), ("x−y", "x minus y"),
                       ("So we step in the direction -g.", "So we step in the direction -g."),
                       ("$1,000 a month", "1,000 dollars a month"), ("$5.5 million", "5 point five million dollars"),
                       ("$1,299.99", "1299 dollars and 99 cents"), ("$1.00", "1 dollar"),
                       ("Declare int *p as a pointer.", "Declare int *p as a pointer."), ("a * b", "a times b"),
                       ("x is >0", "x is greater than 0"), ("#include <stdio.h>", "include stdio.h"),
                       ("map<string, int>", "map of string and int"),
                       # Codex on 0bff920: compact formulas, logic operators, leading decimals
                       ("mid=low-high", "mid equals low - high"), ("x-axis", "x-axis"), ("a && b", "a and b"),
                       ("a || b", "a or b"), ("It is .5 seconds", "It is point five seconds"),
                       # round 5: a dash or sign that could be prose, a range or a flag is left for the gate
                       ("So - the range is max - min.", "So — the range is max - min."), ("Ages 18 - 25 only.", "Ages 18 - 25 only."),
                       ("It costs $5 - $10.", "It costs 5 dollars - 10 dollars."), ("Our answer - 42.", "Our answer - 42."),
                       ("f(n - 1)", "f(n minus 1)"), ("dp[i - 1] + dp[i - 2]", "dp of i minus 1 plus dp of i minus 2"),
                       ("arr[i] - arr[i - 1]", "arr of i minus arr of i minus 1"), ("x = 18 - 25", "x equals 18 - 25"),
                       ("The flags are -a and -l.", "The flags are -a and -l."), ("Q1 - Q2", "Q1 - Q2"),
                       ("Accuracy is 90% (up from 85%).", "Accuracy is 90 percent (up from 85 percent)."),
                       ("$10.5", "10 point five dollars"), ("$1.234", "$1.234"),
                       ("The threshold is 1e-3", "The threshold is 1 times ten to the minus 3"),
                       ("The rate is .5e-3 now", "The rate is point five times ten to the minus 3 now"),
                       ("Welcome to part 2!", "Welcome to part 2!"), ("Plan B!", "Plan B!"), ("5! = 120", "5 factorial equals 120"),
                       ("We train 2 - 3 times a week.", "We train 2 - 3 times a week."), ("age = 18 - 25 here", "age equals 18 - 25 here"),
                       ("a 2x - 3x speedup", "a 2x - 3x speedup"), ("it takes 5s - 10s", "it takes 5s - 10s"),
                       ("pass max-depth=3", "pass max - depth equals 3"), ("GPT-4+tools", "GPT - 4 plus tools"),
                       ("It has n-1 edges.", "It has n minus 1 edges."), ("f(n)-1", "f(n) minus 1"), ("then x -= 1", "then x minus equals 1"),
                       ("set lr = 0.01 - small enough", "set lr equals zero point zero one - small enough"),
                       ("the width is b - a for a half-open range", "the width is b - a for a half-open range"),
                       ("Part 2 - a quick recap.", "Part 2 — a quick recap."), ("There are 3! ways.", "There are 3! ways."),
                       ("Wrap it in an <a> tag.", "Wrap it in an a tag."), ("the vector<int>s", "the vector of ints"), ("pair<int,int>", "pair of int and int"), ("x=n-1", "x equals n minus 1"),
                       ("It is 5 - 3 = 2.", "It is 5 minus 3 equals 2."), ("Keep values where 0<x>y", "Keep values where 0 is less than x is greater than y"),
                       ("Keep 0 <mid> y", "Keep 0 is less than mid is greater than y"), ("WHERE a <> b", "WHERE a is not equal to b"),
                       ("Set flag=!visited", "Set flag equals not visited"), ("Print it with cout << answer", "Print it with cout << answer"),
                       ("Wrap it in 2 <div> tags", "Wrap it in 2 div tags"), ("mask^flag", "mask^flag"), ("a>>>b", "a>>>b"),
                       ("Take a[1:3]", "Take a[1:3]"), ("a+!b", "a plus not b"),
                       ("Then os << x << std::endl prints it.", "Then os << x << std::endl prints it."),
                       ("Open an ofstream fout, then fout << line writes it.", "Open an ofstream fout, then fout << line writes it."),
                       ("for (i = 0; i < n; i++)", "for (i equals 0; i is less than n; i plus plus)"), ("Then i--;", "Then i minus minus;"),
                       ("Wait-- no.", "Wait-- no."), ("pi^2", "pi squared"), ("sin^2 x", "sin squared x"), ("Use (?!foo) here.", "Use (?!foo) here."),
                       ("Run :!ls in vim", "Run:!ls in vim"), ("new ArrayList<>()", "new ArrayList<>()"),
                       ("x << 2", "x shifted left by 2"), ("then return!ok", "then return not ok"),
                       ("We raised $2m", "We raised 2 million dollars"), ("I paid $20, not $30.", "I paid 20 dollars, not 30 dollars."),
                       ("due 3/15", "due 3/15"), ("x is ≥ 0", "x is at least 0"), ("-a shows hidden files", "-a shows hidden files"),
                       ("2.5E+6 rows", "2 point five times ten to the 6 rows"), ("So n! grows fast.", "So n factorial grows fast."),
                       ("if (x !== y)", "if (x is not equal to y)"), ("char*p", "char*p"), ("x*y + 1", "x times y plus 1"),
                       ("50/50 split", "fifty fifty split"), ("The error is y - ŷ.", "The error is y minus y hat."),
                       ("It should work, but--", "It should work, but--"), ("while i-- > 0", "while i minus minus is greater than 0"),
                       ("while --i > 0", "while minus minus i is greater than 0"), ("count--;", "count minus minus;"),
                       ("Use C++20 here.", "Use C plus plus 20 here."), ("Its sibling is idx^1.", "Its sibling is idx^1."),
                       ("xy^2", "xy squared"), ("log^2 n", "log squared n"), ("if x<-1 then stop", "if x<-1 then stop"),
                       ("x <- 5", "x from 5"), ("arr[idx-1]", "arr of idx minus 1"), ("f(len-1)", "f(len minus 1)"),
                       ("j = idx-1", "j equals idx minus 1"), ("the model (GPT-4) and COVID-19", "the model (GPT-4) and COVID-19"),
                       ("The diamond <> infers it", "The diamond <> infers it"), ("Use List<> here", "Use List<> here"),
                       ("then x <<= 1", "then x shift left equals 1"), ("Pass encoding = utf-8, then read.", "Pass encoding equals utf-8, then read."),
                       ("Call decode(utf-8) first.", "Call decode(utf-8) first."), ("The loop runs i--.", "The loop runs i minus minus."),
                       ("Write i--, then stop.", "Write i minus minus, then stop."), ("i-- decrements it.", "i minus minus decrements it."),
                       ("Set valid = !!value after reading", "Set valid equals not not value after reading"),
                       ("if (!!ok) return", "if (not not ok) return"), ("then x %= 2", "then x modulo equals 2"), ("Then x1 %= 2 runs.", "Then x1 modulo equals 2 runs."),
                       ("There are (n-1)! ways.", "There are (n minus 1) factorial ways."), ("It works (finally)!", "It works (finally)!"),
                       ("Ship it (v2)!", "Ship it (v2)!"), ("It is fast (and lock-free)!", "It is fast (and lock-free)!"),
                       ("Then (2n)! grows.", "Then (2n) factorial grows."), ("If total > stats.bin, stop", "If total is greater than stats.bin, stop"),
                       ("Run ./a.out < in.dat now", "Run ./a.out < in.dat now"), ("Run python gen.py > data.bin now", "Run python gen.py > data.bin now"),
                       ("There are (n²)! ways.", "There are (n squared) factorial ways."), ("There are (kn)! ways.", "There are (kn) factorial ways."),
                       ("There are (len-1)! ways.", "There are (len minus 1) factorial ways."), ("It works (ok)!", "It works (ok)!"), ("Grow 10% now", "Grow 10 percent now"), ("Wow!! Nice", "Wow!! Nice"), ("f(x,!!y)", "f(x,not not y)"),
                       ("I-- I mean it.", "I-- I mean it."), ("Then dp[amount-1] holds it.", "Then dp of amount minus 1 holds it."),
                       ("I--, well, I think so.", "I--, well, I think so."), ("Pick plan A--, the safe one.", "Pick plan A--, the safe one."),
                       ("Is it a or b-- or neither?", "Is it a or b-- or neither?"), ("Chain them with m >>= f here.", "Chain them with m >>= f here.")):
        got = sp.spoken(text)
        check(got == want, f"spoken({text!r}) is {want!r}", f"got {got!r}")
    check(sp.words("0.5") == sp.words("zero point five") == sp.words("Zero point five.") == ["zero", "point", "five"],
          "0.5, zero point five and Zero point five. compare as the same three words")
    check(sp.words("items 2-7") == sp.words("items 2 to 7"), "a dash between numbers compares as 'to' (whisper writes 2-7)",
          str(sp.words("items 2-7")))
    check(sp.words("log2(8)") == ["log", "base", "two", "of", "eight"] and sp.words("a[i]") == ["a", "of", "i"],
          "words() gives the comparison form of what the voice reads")
    check(sp.words("The 1st element") == sp.words("The first element") and sp.words("a million") == sp.words("1 million")
          and sp.words("2.5 times") == ["two", "point", "five", "times"], "ordinals, 'a million' and written decimals compare as said")
    check(sp.spoken("La media es 0.5", "es") == "La media es 0.5", "a line in another language reaches its engine as written")
    check(("divided", True) in sp.tokens("take a divided by b"), "a dropped 'divided by' is a number error")
    sc_ = load("speechcheck")
    wer_ja = sc_.compare("二分探索は速い", "二分探策は速い", "ja")[0]
    check(0 < wer_ja < 0.25, f"a one-character slip in Japanese is a small word error, not the whole line ({wer_ja:.2f})")
    check(bool(sc_.compare("这条路径不是最短的", "这条路径是最短的", "cmn")[1]) and bool(sc_.compare("共有五个节点", "共有六个节点", "cmn")[1]),
          "a dropped 不, or 五 heard as 六, in a Chinese line is a meaning error")
    check(bool(sc_.compare("El valor no es mayor que el límite de la tabla", "El valor es mayor que el límite de la tabla", "es")[1]),
          "a dropped 'no' in a Spanish line is a meaning error, not a plain word slip")
    check(not sc_.compare("Hay 2 rutas", "Hay dos rutas", "es")[1] and sc_.compare("Hay 2 rutas", "Hay tres rutas", "es")[1]
          and not sc_.compare("Il y a 3 chemins", "Il y a trois chemins", "fr")[1],
          "a digit in a Spanish or French line heard as its word ('dos') is the same number; another number is not")
    check(not sc_.compare("Tu sei bravo", "Tu sai bravo", "it")[1], "an Italian 'sei' (you are) misheard is a word slip, not a number error")
    check(bool(sc_.compare("Select the eleventh element after sorting the entire array",
                           "Select the twelfth element after sorting the entire array")[1]),
          "an ordinal past tenth heard as another is a number error")
    check(bool(sc_.compare("Hay tres rutas posibles aquí", "Hay dos rutas posibles aquí", "es")[1]),
          "a Spanish 'tres' heard as 'dos' is a number error")
    check(not sc_.compare("✔️ Correct, the answer is right", "Correct, the answer is right")[0],
          "an emoji's variation selector is not a word")
    check(sc_.compare("दिन", "दीन", "hi")[0] > 0.25, "a Hindi vowel sign is part of the word (दिन is not दीन)")
    check(bool(sc_.compare("It returns true when found and the loop ends here early",
                           "It returns false when found and the loop ends here early")[1]), "'true' heard as 'false' is a meaning error")
    check(bool(sp.contradiction("La ruta es válida", "La ruta no es válida", "es"))
          and bool(sp.contradiction("La route est valide", "La route n'est pas valide", "fr-fr"))
          and sp.contradiction("La ruta no es válida", "No, la ruta no es válida", "es") is None
          and sp.contradiction("Il y a deux chemins", "Il n'y a que deux chemins", "fr-fr") is None
          and sp.contradiction("Un seul chemin", "Il n'y a qu'un chemin", "fr-fr") is None
          and sp.contradiction("Un nœud au hasard", "Prenez n'importe quel nœud", "fr-fr") is None
          and bool(sp.contradiction("Le chemin est valide", "Le chemin n'est plus valide", "fr-fr"))
          and sp.contradiction("Deux chemins, plus un raccourci", "Il n'y a que deux chemins, plus un raccourci", "fr-fr") is None
          and bool(sp.contradiction("Quelqu'un le sait", "Personne ne le sait", "fr-fr"))
          and bool(sp.contradiction("Il peut lire et écrire", "Il ne peut ni lire ni écrire", "fr-fr"))
          and sp.contradiction("Es fácil", "Es fácil, ¿no?", "es") is None,
          "a caption that drops the voice's 'not' in Spanish or French contradicts it")
    check(sp.words("It doesn't change.") == sp.words("It does not change.") and sp.words("can't") == sp.words("cannot"),
          "contractions compare as their long form")


def speech_report(pr, ok=True, skip_ids=()):
    """voice/speech-check.json as speechcheck.py writes it, for the current clips: each row names its clip's hash and
    the spoken form of its line (the voice gate checks both)."""
    sc_ = load("speechcheck")
    sp = load("spoken")
    rows = []
    for ln in json.load(open(pr.p("script.json")))["lines"]:
        if ln["id"] in skip_ids:
            continue
        clip = pr.p("voice", "lines", f"{ln['id']}.wav")
        rows.append({"id": ln["id"], "clip": sc_.sha_file(clip), "expected": sp.spoken(ln["say"]),
                     "heard": sp.spoken(ln["say"]) if ok else "zero five", "wer": 0.0 if ok else 0.5,
                     "number_errors": [] if ok else ["'zero point five' heard as 'zero five'"], "diff": [], "ok": ok})
    json.dump({"model": "base.en", "ok": ok, "lines": rows}, open(pr.p("voice", "speech-check.json"), "w"))


def voiced_project(tmp, name, says):
    """A project the voice gate passes on, but for its ears: script, timing, one Kokoro clip per line, narration."""
    v, pr = make_project(tmp, name)
    lines = [{"id": f"l{i}", "chapter": 0, "cap": s, "say": s, "show": f"step {i}"} for i, s in enumerate(says)]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
    os.makedirs(pr.p("voice", "lines"))
    for i, ln in enumerate(lines):
        write_wav(pr.p("voice", "lines", f"{ln['id']}.wav"), [0.1 * ((k + i) % 7 - 3) / 3 for k in range(8000)])
        json.dump({"engine": "kokoro", "voice": "af_heart", "speed": 1.0, "lang": None, "say": ln["say"]},
                  open(pr.p("voice", "lines", f"{ln['id']}.wav.key"), "w"))
    write_wav(pr.p("voice", "narration.wav"), [0.0] * 16000)
    json.dump({"clips": {ln["id"]: v.sha(pr.p("voice", "lines", f"{ln['id']}.wav")) for ln in lines},
               "narration": v.sha(pr.p("voice", "narration.wav")), "timing": "t1"}, open(pr.p("voice", "narration.json"), "w"))
    json.dump({"hash": "t1", "script_hash": v.sha(pr.p("script.json")), "engine": "kokoro", "total": 9.0,
               "lines": [{"id": ln["id"], "voiceDur": 1.0} for ln in lines]}, open(pr.p("timing.json"), "w"))
    return v, pr


def test_speechcheck(tmp):
    print("speech check")
    sc_ = load("speechcheck")
    wer, nums, diff = sc_.compare("The bias is zero point five.", "The bias is zero five.")
    check(nums and wer > 0, "'zero five' heard for 'zero point five' is a number error", str((wer, nums, diff)))
    wer, nums, diff = sc_.compare("y > 0.5", "Y is greater than 0.5.")
    check(not nums and wer == 0, "a transcript with the digits 0.5 and the words 'greater than' matches 'y > 0.5'",
          str((wer, nums, diff)))
    wer, nums, _ = sc_.compare("s > 0", "s zero")
    check(bool(nums), "a dropped 'greater than' is a number error")
    for said, heard in (("x ≤ 5", "x is at least 5"), ("It is not sorted.", "It is sorted."), ("It takes 0.5s", "It takes 0 5s"),
                        ("(a + b)/2", "A plus B slash 2."), ("x over y is the slope", "x of y is the slope"),
                        ("It doesn't change.", "It does change."), ("The route has one stop.", "The route has stop."),
                        ("n % 2 is the remainder", "n percent 2 is the remainder"),
                        ("Take the first element of the long sorted array here", "Take the element of the long sorted array here"),
                        ("It is .5", "It is five"),
                        ("Use no more than five retries per request.", "Use more than five retries per request."),
                        ("Never skip the base case.", "Skip the base case."),
                        ("Select the second element of the array.", "Select the element of the array."),
                        ("Pick a second node from the queue.", "Pick a node from the queue."),
                        ("Use twice the memory after sorting every array", "Use the memory after sorting every array"),
                        ("Move the pointer left after checking every node", "Move the pointer after checking every node"),
                        ("Hay dieciséis rutas.", "Hay diecisiete rutas."),
                        ("It costs $500 today.", "It costs 500 today."), ("Take a second look at it.", "Take a look at it."),
                        ("The error is ±5 percent after every trial", "The error is five percent after every trial"),
                        ("Hay 5 mil rutas.", "Hay seis mil rutas."), ("It costs £3.50.", "It costs three pounds sixty."),
                        ("Hay dos mil usuarios.", "Hay 3.000 usuarios."), ("It costs $500.", "It costs 500."),
                        ("Take the minimum of the heap.", "Take the maximum of the heap."),
                        ("The path is invalid after every check.", "The path is valid after every check."),
                        ("The loss decreases after every epoch.", "The loss increases after every epoch."),
                        ("Add two to the total.", "Subtract two from the total."),
                        ("Wait five seconds after every retry.", "Wait five minutes after every retry."),
                        ("Store 8 GB per node.", "Store 8 MB per node."),
                        ("Hay cinco nodos activos en la lista.", "Hay nodos activos en la lista."),
                        ("Use up to five retries after every response.", "Use five retries after every response."),
                        ("Keep 5 or more nodes.", "Keep 5 nodes."),
                        ("Both pointers move inward after checking every node.", "Pointers move inward after checking every node."),
                        ("Take a single pass over the nodes.", "Take a pass over the nodes.")):
        lang = "es" if said.startswith("Hay") else None
        check(bool(sc_.compare(said, heard, lang)[1]), f"{heard!r} for {said!r} is a number error")
    for said, heard in (("I want to see it", "I wanna see it"), ("Each one of these", "Each of these"), ("the key point", "the key thing"),
                        ("move over", "move"), ("a million", "1 million"), ("The 1st element", "The first element"),
                        ("It is not valid.", "It isn't valid."), ("It costs $3.50.", "It costs three dollars and fifty cents."),
                        ("Wait a second, then retry.", "Wait, then retry."), ("Every second counts here.", "Every counts here."),
                        ("Hay 16 rutas.", "Hay dieciséis rutas."), ("Il y a 21 nœuds.", "Il y a vingt et un nœuds."),
                        ("Ci sono 2001 passi.", "Ci sono duemilauno passi."), ("São 23 nós.", "São vinte e três nós."),
                        ("Hold on a second, look at this.", "Hold on a sec, look at this."),
                        ("In a second we will see why.", "In a sec we will see why."),
                        ("After a second the cache warms up.", "After a sec the cache warms up."),
                        ("No one visits this node.", "Noone visits this node."), ("Nobody visits it.", "No body visits it."),
                        ("Know the base case.", "No the base case."), ("Use 50% of nodes.", "Use 50 per cent of nodes."),
                        ("The error is ±5 percent.", "The error is plus or minus 5 percent."),
                        ("Hay 5 mil rutas.", "Hay cinco mil rutas."), ("Il y a 2 000 nœuds.", "Il y a deux mille nœuds."),
                        ("Ci sono 1500 nodi.", "Ci sono mille cinquecento nodi."), ("Il y a 2² nœuds.", "Il y a 2² nœuds."),
                        ("It costs 500 dollars.", "It costs 500 dollar."), ("It weighs 5 pounds.", "It weighs 5 lbs."),
                        ("The cent symbol.", "The sent symbol."), ("It costs £3.50.", "It costs three pounds fifty."),
                        ("Hay dos mil usuarios.", "Hay 2.000 usuarios."), ("Hay tres mil quinientos usuarios.", "Hay 3 mil 500 usuarios."),
                        ("Ci sono duemila nodi.", "Ci sono 2.000 nodi."), ("Wait 5 s, then retry.", "Wait 5S, then retry."),
                        ("Walk 3 km.", "Walk 3KM."), ("It takes 0.5s per step.", "It takes zero point five seconds per step."),
                        ("Store 8 GB per node.", "Store eight gigabytes per node."), ("Walk 5 metres.", "Walk 5 meters."),
                        ("The path is invalid here.", "The path is in valid here."), ("Hay un nodo activo.", "Hay nodo activo."),
                        ("Use up to five retries.", "Use up to five retries."), ("Learn more about it.", "Learn about it.")):
        lang = {"Hay": "es", "Il ": "fr-fr", "Ci ": "it", "São": "pt-br"}.get(said[:3])
        check(not sc_.compare(said, heard, lang)[1], f"{heard!r} for {said!r} is not a number error (a plain word slip at most)")
    v, pr = voiced_project(tmp, "speech-gate", ["The bias is -0.5.", "y > 0.5 means yes.", "Items 2 to 7."])
    g = v.gate_voice(pr)
    check(failed(g, "every line was listened to"), "the voice gate fails without voice/speech-check.json")
    speech_report(pr)
    g = v.gate_voice(pr)
    check(g.passed, "the voice gate passes with a speech check that covers every current clip",
          "\n".join(f"{st} {m}" for st, m, _ in g.items if st != "PASS"))
    speech_report(pr, skip_ids=("l2",))
    check(failed(v.gate_voice(pr), "every current clip was listened to"), "a line missing from the speech check fails the voice gate")
    speech_report(pr)
    write_wav(pr.p("voice", "lines", "l1.wav"), [0.2] * 8000)  # re-voiced after the check
    check(failed(v.gate_voice(pr), "every current clip was listened to"), "a clip changed after the speech check fails the voice gate")
    speech_report(pr)
    check(failed(v.gate_voice(pr), "narration.wav was made from the current clips"),
          "a clip replaced and listened to again, but not put into narration.wav, fails the voice gate")
    nj = json.load(open(pr.p("voice", "narration.json")))
    nj["clips"]["l1"] = v.sha(pr.p("voice", "lines", "l1.wav"))
    json.dump(nj, open(pr.p("voice", "narration.json"), "w"))
    write_wav(pr.p("voice", "narration.wav"), [0.3] * 16000)  # replaced by hand: the clips still match
    check(failed(v.gate_voice(pr), "narration.wav is the one voice.py made"),
          "a narration.wav replaced after voice.py made it fails the voice gate")
    write_wav(pr.p("voice", "narration.wav"), [0.0] * 16000)
    speech_report(pr, ok=False)
    check(failed(v.gate_voice(pr), "every line says what the script says"), "a line the voice misread fails the voice gate")
    speech_report(pr)
    sc = json.load(open(pr.p("script.json")))
    sc["lines"][0]["say"] = "The bias is -0.25."  # the words changed: the clip's check is for other words
    json.dump(sc, open(pr.p("script.json"), "w"))
    check(failed(v.gate_voice(pr), "every current clip was listened to"), "a speech check of other words than the line's fails")
    sc["lines"][0]["say"] = "The bias is -0.5."
    json.dump(sc, open(pr.p("script.json"), "w"))
    speech_report(pr)
    rep = json.load(open(pr.p("voice", "speech-check.json")))
    rep["lines"][1].update(heard="why means yes", wer=0.6, ok=True)  # a run with --max-wer 1.0 called it fine
    json.dump(rep, open(pr.p("voice", "speech-check.json"), "w"))
    check(failed(v.gate_voice(pr), "every line says what the script says"),
          "the voice gate judges each line from its evidence, not the report's own ok (a looser --max-wer)")
    exp = rep["lines"][1]["expected"]
    sc_ = load("speechcheck")
    check(not sc_.line_ok({"wer": 0.6, "number_errors": []}, {})[0] and sc_.line_ok({"wer": 0.1, "number_errors": []}, {})[0],
          "a row without its text is judged by its stored WER")
    check(sc_.line_ok({"expected": exp, "heard": exp, "wer": 0.9, "number_errors": ["x"]}, {})[0],
          "a kept row is compared again: its text decides, not an older verdict")
    sc["lines"][1]["speech_ok"] = "whisper hears 'y' as 'why'; the clip says y"
    json.dump(sc, open(pr.p("script.json"), "w"))
    check(not failed(v.gate_voice(pr), "every line says what the script says"), "speech_ok in the current script excuses the line")
    sc["lines"][1]["speech_ok"] = True
    json.dump(sc, open(pr.p("script.json"), "w"))
    check(failed(v.gate_voice(pr), "every line says what the script says"), "speech_ok: true is no reason")


def test_examples_teach(tmp):
    print("bundled examples pass the teaching checks")
    v = load("vstate")
    dirs = [os.path.join(ROOT, "examples", d) for d in sorted(os.listdir(os.path.join(ROOT, "examples")))]
    mv = os.path.join(ROOT, "skills", "motion-video", "assets", "examples")
    dirs += [os.path.join(mv, d) for d in sorted(os.listdir(mv))]
    for d in dirs:
        sp = next((os.path.join(d, f) for f in ("script.json", "script.template.json") if os.path.isfile(os.path.join(d, f))), None)
        if not sp:
            continue
        sc = json.load(open(sp, encoding="utf-8"))
        g = v.Gate("script")
        v.teaching_lines(g, [ln for ln in sc.get("lines", []) if isinstance(ln, dict)], (sc.get("meta") or {}).get("lang"))
        bad = [m for st, m, _ in g.items if st == "FAIL"]
        check(not bad, f"{os.path.relpath(d, ROOT)}: captions, click wording and `show` pass", "; ".join(bad)[:300])
        if os.path.isfile(os.path.join(d, "brief.md")):
            _, pr = make_project(tmp, "brief-" + os.path.relpath(d, ROOT).replace(os.sep, "-"))
            shutil.copy(os.path.join(d, "brief.md"), pr.p("brief.md"))
            gb = v.gate_brief(pr)
            bad = [m for st, m, _ in gb.items if st == "FAIL" and ("One idea" in m or "Picture first" in m or "one idea" in m)]
            check(not bad, f"{os.path.relpath(d, ROOT)}: brief names its one idea and picture", "; ".join(bad)[:300])


def test_teaching_gates(tmp):
    print("teaching gates")
    v, pr = make_project(tmp, "teach")

    def script(lines):
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        return v.gate_script(pr)

    def line(i, cap, say=None, **kw):
        return {"id": f"l{i}", "chapter": 0, "cap": cap, "say": cap if say is None else say, "show": f"event number {i}", **kw}
    agree = [line(0, "Brute force tries every route: O(n^(k+1)) time.", "Brute force tries every route. Exponential time."),
             line(1, "Round 0: only 0 → 1 fires.", "Round zero. Only the flight from zero to one fires."),
             line(2, "The bias is -0.5.", "The bias is minus zero point five.")]
    g = script(agree)
    check(failed(g, "written form of what the voice says") and "l0 (" in str(g.items),
          "a caption with a formula the voice does not say (O(n^(k+1)) vs exponential) fails, naming the line")
    check(not any("l1 (" in m or "l2 (" in m for _, m, _ in g.items),
          "a caption that is the written form of the same sentence (0 → 1, -0.5) passes")
    agree[0]["cap"] = "Brute force tries every route: exponential time."
    check(not failed(script(agree), "written form of what the voice says"), "the caption rewritten to what is said passes")
    agree[0]["cap"] = "Brute force tries every route: O(n^(k+1)) time."
    agree[0]["cap_ok"] = "the bound is shown as a formula on purpose; the voice gives the intuition"
    check(not failed(script(agree), "written form of what the voice says"), "cap_ok with a reason excuses one line")
    clicks = [line(0, "Try it with the slider.", "Try it with the slider."), line(1, "Watch the curve bend."),
              line(2, "Drag slows the ball down.")]
    g = script(clicks)
    check(failed(g, "nothing asks the viewer to click") and "l0.say" in str(g.items) and "l2." not in str(g.items),
          "'Try it with the slider' fails the script gate; drag as a force does not")
    clicks[0] = line(0, "Watch the curve as k grows.")
    check(not failed(script(clicks), "nothing asks the viewer to click"), "the film saying what it does itself passes")
    for text in ("Click the button to run it.", "Now drag the slider to the right.", "You can drag the point to the right.",
                 "You can scroll down to see more.", "Hover over a node to see its cost.", "Press play.", "Type in your own numbers.",
                 "Tap any cell to see its sum.", "As you drag the slider, the curve bends.", "Use the slider below.",
                 "Go ahead and click on any city.", "Hit the button.", "Toggle the checkbox.", "Feel free to drag the slider.",
                 "Mouse over a cell.", "To see more, click the node.", "Click Run.", "Tap Next.",
                 "Click submit.", "Tap next.", "Now press enter.", "Click cancel.", "Press tab.",
                 "Click to reveal the answer.", "Click and drag the box.", "Press any key to continue.", "Click.",
                 "Double-click to open.", "Right-click the file.", "Press Ctrl+C to stop.",
                 "Choose an option from the dropdown.", "Use the dropdown to choose a value.", "Open the menu.",
                 "Tick the checkbox to compare.", "Type your name into the input field.",
                 "Enter a number in the text box."):
        check(v.viewer_clicks(text), f"{text!r} is caught as an instruction to click")
    for text in ("Drag slows the ball down.", "Air drag grows with speed.", "If you drag a box across the floor, friction pushes back.",
                 "The drone hovers above the field.", "The lock clicks shut.", "Brute force would try every route.",
                 "Let's try it on example one.", "Each key press adds one.", "Drag and lift both depend on speed.",
                 "Press the dough flat.", "Move the left pointer one cell right.", "Push the node onto the stack.",
                 "Slide the window one step.", "A sliding window keeps the sum.", "Try to guess before the answer appears.",
                 "The printing press changed everything.", "You can see the pointer move.",
                 "Try it yourself: what is the cheapest route?", "Now try it again with five elements.",
                 "Drag each point toward its nearest centroid.", "Type a number into the calculator.",
                 "Hover your hand over the pan to feel the heat.", "Scroll through the array one cell at a time.",
                 "If you click your fingers, sound travels outward.", "Press any key on a piano and the string vibrates.",
                 "Tap water is safe to drink.", "So, select the smallest edge.",
                 "You can move the pointer one step right.", "You can select the first k items.",
                 "You can grab the max in O(1).", "Hit Points drop to zero.", "Tap Root is a plant.",
                 "Then Press Release shipped.", "Hit Points and Mana both drop.", "Next, select Kruskal and compare.",
                 "The keys click.", "Each tap counts.",
                 "Next, press on.", "Then press harder.", "Just press firmly.", "Then tap lightly.", "Tap dance.", "Click bait.",
                 "Pick a dish from the menu of the day.", "Imagine a restaurant menu with eight dishes.",
                 "You open the menu at a restaurant and read it.", "A dropdown of choices would hide the data."):
        check(not v.viewer_clicks(text), f"{text!r} is not an instruction to click", str(v.viewer_clicks(text)))
    walk = [line(0, "Click Settings, then Deploy."), line(1, "Done."), line(2, "Next.")]
    check(failed(script(walk), "nothing asks the viewer to click"), "'Click Settings' (a named button) is caught")
    walk[0]["ui_ok"] = True
    check(failed(script(walk), "nothing asks the viewer to click"), "ui_ok: true is no reason")
    walk[0]["ui_ok"] = "a walkthrough of the viewer's own dashboard"
    check(not failed(script(walk), "nothing asks the viewer to click"), "ui_ok with a reason excuses a walkthrough line")
    flip = [line(0, "The route is valid.", "The route is not valid."), line(1, "y is greater than zero.", "y is less than zero."),
            line(2, "The route isn't valid.", "The route is not valid.")]
    g = script(flip)
    said = str([m for st, m, _ in g.items if st == "FAIL"])
    check(failed(g, "keeps the voice's numbers") and "l0:" in said and "l1:" in said and "l2:" not in said,
          "a caption that drops a 'not' or swaps greater for less fails; isn't for is not passes", str(g.items)[-400:])
    # `say` is plain spoken words (Prax, 18 Oct): a digit, a symbol or a hyphen that does not join two words fails,
    # naming the line and what to write; `cap` keeps the written form
    bad = ["The gap is high - low.", "So we step in the direction -g.", "Declare int *p as a pointer.", "It costs $1.234.",
           "Items 2 to 7 cost 28.", "Use n-k here.", "Count the 1s.", "r = x % (n)", "Call parse()? here.", "Use @cache.",
           "Rate is 0.5 now.", "a[i] is the item.", "Then C++ wins.", "x ≥ 5 here.", "Use a-b-c here.", "Wait -- then go."]
    g = script([line(n, "Caption.", s_) for n, s_ in enumerate(bad)])
    msg = str([m for st, m, _ in g.items if "plain spoken words" in m])
    check(failed(g, "`say` is plain spoken words") and all(f"l{n}:" in msg for n in range(6)),
          "a digit, a symbol or a hyphen between letters in `say` fails the script gate, naming the line", msg[:400])
    check(all(v.not_plain(s_) for s_ in bad), "every one of them is named", str([s_ for s_ in bad if not v.not_plain(s_)]))
    good = ["The trick — and it is a good one — is simple.", "A well-known idea: items two to seven cost twenty-eight.",
            "Is it O of n? Yes, it's linear.", "Wait... then count the ones.", "¿Qué es esto?", "Pourquoi ? Voici la raison : on avance.",
            "これは何ですか。", "यह क्या है।", "It costs one dollar, e.g. this one.", "x is at least five (here).",
            # (a hyphen joining words of any script, one-letter French words too, and other languages' spaces and marks)
            "बार-बार देखो।", "C’est-à-dire, non.", "Y a-t-il une solution\u00a0?", "Der „Trick“ ist einfach.",
            "（注意）这里很简单。", "《红楼梦》很长。", "Plot it on the x-axis."]
    # heard with Kokoro and Whisper, 27 Dec 2026: "\u2026" is a pause like "...", "\u00b7" in a name is a space, and x-axis, X-ray,
    # T-shirt, U-turn and e-mail are read right
    good += ["So we wait\u2026 and then the answer comes.", "\u5f85\u3063\u3066\u2026\u7b54\u3048\u3092\u898b\u307e\u3057\u3087\u3046\u3002", "\u8ba9\u00b7\u96c5\u514b\u662f\u4f5c\u5bb6\u3002", "Jean\u00b7Paul wrote it.",
             "The x-axis shows time.", "The X-ray shows a bone.", "He folds the T-shirt.", "She sends an e-mail."]
    check(all(v.not_plain(s_) for s_ in ("Order k\u00b7E time.", "It is a \u00b7 b.", "So 3\u00b74 is twelve.")), "a dot that is a times sign still fails")
    check(not any(v.not_plain(s_) for s_ in good), "plain words in any script pass, with their punctuation",
          str([(s_, v.not_plain(s_)) for s_ in good if v.not_plain(s_)]))
    check(not failed(script([line(n, "Items 2 to 7 cost 28.", s_) for n, s_ in enumerate(good[:3])]), "`say` is plain spoken words"),
          "a caption keeps its digits and symbols")
    sp = load("spoken")
    for cap, say in (("Keep values where x ≥ 5.", "Keep values where x is less than five."), ("x ≤ 5", "x is greater than five"),
                     ("x > 5", "x is at most five"), ("Keep rows with 5 or less.", "Keep rows with 5 or more."),
                     ("It is less stable.", "It is more stable."), ("Take the max.", "Take the min."),
                     ("Values under 10", "Values over 10"), ("x is non-negative", "x is negative"), ("20 rows", "25 rows"),
                     ("1 million rows", "2 million rows"), ("100 rows", "1000 rows"), ("1,000 rows", "1,000,000 rows"),
                     ("Wait 1 second.", "Wait 2 seconds."), ("the 2nd element", "the third element"),
                     ("left = 2i + 1", "left is two i plus two"), ("Return -1", "Return one"), ("y = -x", "y equals x"),
                     ("Over 10 rows", "Under ten rows"), ("None of them change.", "All of them change."),
                     ("The gradient is positive.", "The gradient is negative."),
                     ("The value increases after every update", "The value decreases after every update"),
                     ("It returns true", "It returns false"),
                     ("Go left if x < root, right if x > root", "Go left if x is greater than root, right if x is greater than root"),
                     ("Push the min, then pop the max", "Push the max, then pop the max"),
                     ("Use 1 red node and 23 blue nodes in the final graph", "Use 12 red nodes and 3 blue nodes in the final graph"),
                     ("Move from -5 to 3 after the update", "Move from 5 to -3 after the update"),
                     ("x < 5", "x is greater than five"), ("3 > 5", "Three is smaller than five."), ("0 < x", "x is less than zero"),
                     ("1 ≤ k", "k is at most one"), ("The path is valid", "Is the path valid or not? Not valid."),
                     ("Use 1/3 as the threshold", "Use thirteen as the threshold"), ("Use .5 as the threshold", "Use five as the threshold"),
                     ("x > 0", "We know zero is greater than x."), ("Use 1 as the rate", "Set the rate to point one."),
                     ("Mask with 0xff after processing every byte", "Mask with 0xaa after processing every byte"),
                     ("Point 2: use 1 as the rate", "Point two: set the rate to point one."),
                     ("Use id 9007199254740993 after loading every row", "Use id 9007199254740992 after loading every row"),
                     ("Train on 2.5k rows", "Train on 3500 rows"), ("Pick a second node", "Pick one node"),
                     ("Use at least 5 retries", "Use 5 retries"), ("Use 5 retries", "Use at most five retries"),
                     ("Keep 10 rows or more", "Keep ten rows"), ("Takes 2 s", "takes under two seconds"),
                     ("The path is valid", "The path is invalid"), ("The array is sorted", "The array is unsorted"),
                     ("It is possible", "It is impossible"), ("It costs ¥500", "It costs ¥600"),
                     ("Move from 2 to 4 after checking every value", "Move from 4 to 2 after checking every value"),
                     ("The model has 5M parameters", "The model has 5B parameters"),
                     ("Use 50 percent after checking every result", "Use 50 after checking every result")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    for cap, say, lang in (("Hay cinco rutas", "Hay seis rutas", "es"), ("Hay dieciséis rutas", "Hay 17 rutas", "es"),
                           ("Il y a vingt et un nœuds", "Il y a 22 nœuds", "fr-fr"), ("Ci sono duemilauno passi", "Ci sono 2002 passi", "it"),
                           ("Hay más de 5 rutas", "Hay menos de cinco rutas", "es"), ("Plus de 5 nœuds", "Moins de cinq nœuds", "fr-fr"),
                           ("Più di 5 nodi", "Meno di cinque nodi", "it"), ("Mais de 5 nós", "Menos de cinco nós", "pt-br"),
                           ("Hay 5 rutas", "Hay al menos cinco rutas", "es")):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    for cap, say, lang in (("Hay 2 rutas", "Hay dos rutas", "es"), ("Il y a 80 arêtes", "Il y a quatre-vingts arêtes", "fr-fr"),
                           ("No más de 5", "Como máximo cinco", "es"), ("Pas plus de 5", "Au plus cinq", "fr-fr"),
                           ("Ao menos 5", "Pelo menos cinco", "pt-br"), ("Hay una ruta", "Hay 1 ruta", "es"),
                           ("Il n'y a plus de place", "Il n'y a plus de place", "fr-fr")):
        check(not sp.contradiction(cap, say, lang), f"caption {cap!r} agrees with voice {say!r} ({lang})")
    for cap, say in (("at most k items", "no more than k items"), ("x is non-zero", "x is not zero"),
                     ("The path is invalid", "The path is not valid"), ("Unvisited nodes", "Nodes we have not visited"),
                     ("3 examples", "Go over three examples"), ("Count to 10", "Count up to ten"), ("5 at most", "At most five"),
                     ("1/3 of the cars", "one over three of the cars"), ("x ≥ 5", "x is five or more"),
                     ("Cheapest flight from 0 to 3, at most one stop.", "Cheapest flight from city zero to city three, with at most one stop."),
                     ("It costs ¥500", "It costs five hundred yen"), ("Llama 7B", "Llama seven B"), ("4K video", "four K video"),
                     ("Run 5m", "Run five minutes"), ("Train on 1.5M images", "Train on one point five million images"),
                     ("Items 2 to 7", "items two through seven"), ("Use 50%", "Use fifty per cent"),
                     ("Point 2: the cache", "Back to point two: the cache."), ("Train on 2.5k rows", "Train on 2500 rows"),
                     ("Wait a second after each retry", "Wait one second after each retry"), ("Wait a second.", "Wait 1 second."),
                     ("Mask with 0x10", "Mask with hex one zero"), ("Use 0b101", "Use binary one oh one"),
                     ("Train on 4.1M images", "Train on 4,100,000 images"),
                     ("Train on 1.5M images", "Train on one point five million images"),
                     ("No one wins.", "Nobody wins."), ("It takes at most 3 steps.", "It never takes more than three steps."), ("It costs 1200 dollars.", "It costs twelve hundred dollars."),
                     ("It came out in 2010.", "It came out in twenty ten."), ("LeetCode 787", "LeetCode seven eighty seven"),
                     ("So [0, 1, 100] means a flight.", "So zero, one, one hundred means a flight."),
                     ("The 1990s", "The nineteen nineties"), ("Each one of these", "Each of these"),
                     ("25 rows", "twenty-five rows"), ("the 21st century", "the twenty-first century"),
                     ("It has 105 nodes.", "It has one hundred and five nodes."), ("Train on 1M images", "Train on a million images"),
                     ("Count 1, 2, 3.", "Count one two three."), ("The 80/20 rule", "The eighty twenty rule"),
                     ("9:41", "nine forty one"), ("At 9:41 and 10:15", "At nine forty one and ten fifteen"),
                     ("Increase k when the loss decreases", "When the loss falls, increase k"),
                     ("Returns true or false", "It returns true when found"), ("Set lo = mid + 1", "Set lo to mid plus one"),
                     ("a > b, so m = a", "a is greater than b, so m is a"), ("greater than or equal to 5", "at least five"),
                     ("high - low", "high minus low"), ("Q3 - Q1", "Q3 minus Q1"), ("x < 0", "x is negative"),
                     ("1905", "nineteen oh five"), ("101", "one oh one"), ("the 1990s", "the nineties"),
                     ("Take every flight once more: new[v] = min(new[v], old[u] + price).",
                      "Take every flight one more time. The new cost of v is the smaller of what it has, and old of u plus price."),
                     ("Keep 0 < x < 10", "Keep x when it is greater than zero and less than ten"),
                     ("min ≤ x ≤ max", "x is at least the min and at most the max"), ("lo < key < hi", "key is greater than lo and less than hi"),
                     ("0 < x < 10", "0 is less than x and x is less than 10"), ("0 < x", "x is greater than zero"),
                     ("Move from -5 to 3", "Move from minus five to three"), ("3 < 5", "Three is smaller than five."),
                     ("0.1 + 0.2 > 0.3", "Zero point one plus zero point two is more than zero point three."),
                     ("1024 > 1000", "1024 is bigger than 1000."), ("Step 1: at most one second", "Step 1 is at most one second."),
                     ("arr[3] < target", "The value at index three is smaller than the target."),
                     ("Day 3 < day 2", "Day three is lower than day two."), ("Here 2 is less than n.", "Two is smaller than n here."),
                     ("Plan B costs less", "Plan 2 is less expensive."), ("Model 2: below baseline", "Model 2 is below the baseline."),
                     ("Layer 3 sits under layer 4", "Layer 3 is under layer 4."),
                     ("valid = !!value", "Valid is true whenever value is truthy."), ("Not sorted yet", "Is it sorted or not? Not yet."),
                     ("x > 0", "We know zero is less than x."), ("x > -1", "If minus one is less than x, we stop."),
                     ("Use .5 as the threshold", "Use zero point five as the threshold"), ("1/3 of the nodes", "one third of the nodes"),
                     ("Use .5 as the threshold", "Use point five as the threshold"), ("Set it to 0.5", "Set it to about point five."),
                     ("At 9:41 we start", "At nine forty one we start"), ("Two things happen next.", "At this point two things happen."),
                     ("Three lines meet here.", "At the same point three lines meet."),
                     ("The point (2, 3) is on the line", "The point two, three is on the line.")):
        check(not sp.contradiction(cap, say), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say)))
    # review round 26: a bound or a 'not' said another way is a paraphrase, not a contradiction
    for cap, say, lang in (('A node has up to 2 children', 'A node has at most two children.', None),
                           ('Max 3 retries per request', 'At most three retries per request.', None),
                           ('Min 2 nodes per cluster', 'At least two nodes per cluster.', None),
                           ('3–5 items per page', 'Between three and five items per page.', None),
                           ('Ages 18–65', 'Ages between eighteen and sixty-five.', None),
                           ('Add the edge (3, 5)', 'Add the edge between three and five.', None),
                           ('The gap from 3 to 5 is 2', 'The gap between 3 and 5 is 2.', None),
                           ('Sum over 3 arrays', 'Sum over the three arrays.', None),
                           ('Average over 5 runs', 'Average over all five runs.', None),
                           ('Over 3 epochs, loss fell', 'Over the three epochs, the loss fell.', None),
                           ('Is 7 > 5? Yes, go right', 'Is seven larger than five? Yes, go right.', None),
                           ('9 sits above 4 in the heap', 'Nine is above four in the heap.', None),
                           ('It takes 2 passes', 'It takes 2 passes, at least here.', None),
                           ('Train 100 epochs', 'Train over 100 epochs.', None),
                           ('30 themes, every text at 4.5:1 contrast or more', 'Thirty themes, every text at four point five to one contrast or more.', None),
                           ('The answer is incorrect', 'The answer is wrong.', None),
                           ('Dropout is disabled at test time', 'Dropout is turned off at test time.', None),
                           ('The array stays unchanged', 'The array stays the same.', None),
                           ('Collisions are unlikely', 'Collisions are rare.', None),
                           ('Wait 5 s after every retry', 'Wait five seconds after every retry.', None),
                           ('Store 8 GB per node', 'Store eight gigabytes per node.', None),
                           ('3 nodes left', 'Three nodes remain.', None), ('Add 2 to the sum', 'Add two to the sum.', None),
                           ('Use 2 red nodes and 3 blue nodes', 'Use two red nodes and three blue nodes.', None),
                           ('Visit 2 nodes, then 3 nodes', 'Visit three nodes after two nodes.', None),
                           ('Retry after a pause', 'Wait five seconds before retrying.', None),
                           ('Paso 2: el nodo es menor que la raíz', 'Paso dos: el nodo es más pequeño que la raíz.', 'es'),
                           ('Étape 2 : le nœud est inférieur à la racine', 'Étape deux : le nœud est plus petit que la racine.', 'fr'),
                           ('Passo 2: o nó é menor que a raiz', 'Passo dois: o nó é mais pequeno que a raiz.', 'pt'),
                           ('Paso 2: ordena a menos que esté ordenado', 'Paso dos: ordena, salvo que esté ordenado.', 'es'),
                           ('Passo 2: ordina, a meno che sia ordinato', 'Passo due: ordina, salvo che sia ordinato.', 'it'),
                           ('Passo 2: guarda il grafico qui sotto', 'Passo due: guarda il grafico qui.', 'it'),
                           ('Máximo 3 reintentos por petición', 'Como máximo tres reintentos por petición.', 'es'),
                           ("Jusqu'à 3 essais par requête", 'Au plus trois essais par requête.', 'fr'),
                           ('Fino a 3 tentativi per richiesta', 'Al massimo tre tentativi per richiesta.', 'it'),
                           ('Até 3 tentativas por pedido', 'No máximo três tentativas por pedido.', 'pt'),
                           ('Il y a 2 000 nœuds', 'Il y a deux mille nœuds.', 'fr-fr'),
                           ('Il y a 2\u202f000 nœuds', 'Il y a deux mille nœuds.', 'fr-fr'),
                           ('Hay 5 mil rutas', 'Hay cinco mil rutas.', 'es'), ('Il y a 1001 nœuds', 'Il y a mille et un nœuds.', 'fr'),
                           ('Ci sono 1500 nodi', 'Ci sono mille cinquecento nodi.', 'it'), ('4² es 16', '4² es 16', 'es')):
        try:
            c = sp.contradiction(cap, say, lang)
        except Exception as e:  # noqa: BLE001
            c = f"crash: {e!r}"
        check(not c, f"caption {cap!r} agrees with voice {say!r}", str(c))
    for cap, say, lang in (('The path is valid', 'The path is invalid.', None), ('Dropout is enabled', 'Dropout is disabled.', None),
                           ('Items 2 to 7', 'Items seven to two.', None), ('Al menos 5 nodos', 'Cinco nodos.', 'es'),
                           ('Il y a 2 000 nœuds', 'Il y a trois mille nœuds.', 'fr'), ('Hay 5 mil rutas', 'Hay seis mil rutas.', 'es'),
                           ('Wait five seconds after every retry completes', 'Wait five minutes after every retry completes', None),
                           ('Store 8 bits per flag', 'Store eight bytes per flag.', None),
                           ('Move the pointer left after checking every node', 'Move the pointer right after checking every node', None),
                           ('Sort in ascending order', 'Sort in descending order.', None),
                           ('Send the result to the server after every request', 'Send the result two the server after every request', None),
                           ('Wait for the server', 'Wait four the server.', None),
                           ('Use retries after checking every response in the queue', 'Use five retries after checking every response in the queue', None),
                           ('Use 2 red nodes and 3 blue nodes after checking every input', 'Use 3 red nodes and 2 blue nodes after checking every input', None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    # review round 27: a bound word excuses only a bound the same way; counts in words; how zero is said
    for cap, say, lang in (('3+ retries', 'At least three retries.', None), ('Within 3 steps', 'In at most three steps.', None),
                           ('If the load exceeds 80%, scale up.', 'If the load is above eighty percent, scale up.', None),
                           ('Between 3 and 5 items', 'At least three and at most five items.', None),
                           ('Hasta 3 reintentos por petición', 'A lo sumo tres reintentos por petición.', 'es'),
                           ('No, it is not valid', 'It is not valid.', None),
                           ('Neither a nor b is sorted', 'A and b are not sorted.', None),
                           ('Both pointers move inward.', 'The two pointers move inward.', None),
                           ('A single pass over the nodes.', 'One pass over the nodes.', None),
                           ('Split the array in two halves.', 'Split the array into halves.', None),
                           ('Merge the sorted halves.', 'Merge the two sorted halves.', None), ('Take a step', 'Take one step.', None),
                           ('Version 2.0 shipped today.', 'Version two point oh shipped today.', None),
                           ('Set x to 0.', 'Set x to nought.', None),
                           ('The error is ±5 units.', 'The error is plus or minus five units.', None),
                           ('Hay 1.500 usuarios en la red.', 'Hay mil quinientos usuarios en la red.', 'es'),
                           ('Ci sono 2.000 nodi', 'Ci sono duemila nodi.', 'it'),
                           ('Hay 3 mil 500 usuarios.', 'Hay tres mil quinientos usuarios.', 'es'),
                           ('An 8 Gb link', 'An eight gigabit link.', None),
                           ('Il valore è maggiore di 5.', 'Il valore è più grande di cinque.', 'it'),
                           ('Pop the top, then push its children', 'Pop the top and push its children.', None),
                           ('Push the node', 'Add the node to the stack.', None), ('A window pops up', 'A window appears.', None),
                           ('Give Alice 2 nodes and Bob 3 nodes', 'Give Bob three nodes and Alice two nodes.', None)):
        c = sp.contradiction(cap, say, lang)
        check(not c, f"caption {cap!r} agrees with voice {say!r}", str(c))
    for cap, say, lang in (('Set the batch size to 32 for this run.', 'Set the batch size above thirty two for this run.', None),
                           ('Each worker handles up to 8 requests at once.', 'Each worker handles at least eight requests at once.', None),
                           ('Each worker handles max 8 requests at once.', 'Each worker handles more than eight requests at once.', None),
                           ('If the load exceeds 80%, scale up.', 'If the load is below eighty percent, scale up.', None),
                           ('The tree has 3 levels plus the root.', 'The tree has more than three levels plus the root.', None),
                           ('The loop runs until i reaches 10.', 'The loop runs until i is greater than ten.', None),
                           ('Usa hasta 3 nodos.', 'Usa más de tres nodos.', 'es'), ("Jusqu'à 3 nœuds.", 'Au moins trois nœuds.', 'fr'),
                           ('Usa fino a 3 nodi.', 'Usa almeno tre nodi.', 'it'), ('Use até 3 nós.', 'Use pelo menos três nós.', 'pt'),
                           ('El nodo está a menos de 5 metros.', 'El nodo está a más de cinco metros.', 'es'),
                           ('Le nœud est à moins de 5 mètres.', 'Le nœud est à plus de cinq mètres.', 'fr'),
                           ('Il nodo è a meno di 5 metri.', 'Il nodo è a più di cinque metri.', 'it'),
                           ('Dropout is disabled during inference.', 'Dropout is active during inference.', None),
                           ('The path is invalid here.', 'The path is correct here.', None),
                           ('The weights are unequal.', 'The weights are the same.', None),
                           ('This is invalid and unsorted.', 'This is valid and unsorted.', None),
                           ('Is it valid? No.', 'Is it valid? Yes.', None),
                           ('It takes 5 passes, at most.', 'It takes five passes.', None),
                           ('The error is ±5 units.', 'The error is minus five units.', None),
                           ('Il valore è maggiore di 5.', 'Il valore è minore di cinque.', 'it'),
                           ('An 8 Gb link', 'An eight gigabyte link.', None), ('Hay 1.500 usuarios', 'Hay dos mil usuarios.', 'es'),
                           ('Both pointers move', 'The three pointers move.', None),
                           ('Add two to the total after checking every item', 'Subtract two from the total after checking every item', None),
                           ('Push the node onto the stack', 'Pop the node off the stack.', None),
                           ('Include the last element', 'Exclude the last element.', None), ('Accept the edge', 'Reject the edge.', None),
                           ('Give Alice 2 nodes and Bob 3 nodes after checking every input',
                            'Give Alice 3 nodes and Bob 2 nodes after checking every input', None),
                           ('Node A has 2 edges and node B has 3 edges', 'Node A has three edges and node B has two edges.', None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    same = [line(0, "Can't go below zero.", "It cannot go below zero."), line(1, "Never revisit a node.", "Do not revisit a node."),
            line(2, "score < 0.5 means no.", "A score below zero point five means no."),
            line(3, "new[v] = min(new[v], old[u] + price)", "new of v is the smaller of new of v and old of u plus price")]
    g = script(same)
    check(not failed(g, "keeps the voice's numbers"), "captions that mean what the voice says pass (classes, not words; min for smaller)",
          str([m for st, m, _ in g.items if st != "PASS"]))
    nums = [line(0, "The final cost is 700 after two rounds.", "The final cost is 900 after two rounds."),
            line(1, "LeetCode 787: cheapest flights.", "LeetCode seven eighty seven: cheapest flights."),
            line(2, "x = n - 1", "x equals n plus 1")]
    g = script(nums)
    check(failed(g, "keeps the voice's numbers") and "l0:" in str(g.items) and "l2:" in str(g.items) and "l1:" not in str(g.items),
          "700 for 900 and minus for plus fail; 787 spelled as said passes", str(g.items)[-400:])
    base = [line(i, f"Line {i} says something new.") for i in range(6)]
    g = script(base)
    check(not failed(g, "what moves") and not failed(g, "in a row") and not failed(g, "a third of the film"),
          "six lines, each with its own show, pass", "\n".join(m for st, m, _ in g.items if st == "FAIL"))
    nos = [dict(ln) for ln in base]
    nos[3].pop("show")
    nos[4]["show"] = "  "
    g = script(nos)
    check(failed(g, "every line says what moves") and "l3" in str(g.items) and "l4" in str(g.items),
          "lines with no show (or a blank one) fail, named")
    rep = [dict(ln) for ln in base]
    rep[2]["show"], rep[3]["show"] = "The red ellipse re-draws.", "the red ellipse re-draws"
    check(failed(script(rep), "no two lines in a row show the same motion"),
          "two lines in a row with the same show (case and punctuation aside) fail")
    loop = [dict(ln) for ln in base]
    for i in (0, 2, 4):
        loop[i]["show"] = "a stroke underlines the key word"
    g = script(loop)
    check(failed(g, "a third of the film") and not failed(g, "in a row"),
          "one show on 3 of 6 lines (more than a third, never twice in a row) fails")
    loop[4]["show"] = "two boxes merge into one"
    check(not failed(script(loop), "a third of the film"), "the same show on 2 of 6 lines passes")
    few = [dict(ln) for ln in base[:4]]
    for i in (0, 2):
        few[i]["show"] = "a cursor ticks"
    check(not failed(script(few), "a third of the film"), "a film under 6 lines is not held to the third rule")
    secs = ["Topic", "Audience", "Format", "Persistent subject", "Style", "Facts", "Output"]
    body = "{} with enough words to count as written."

    def brief(extra):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {s}\n{body.format(s)}\n\n" for s in secs) + extra)
        return v.gate_brief(pr)
    g = brief("")
    check(failed(g, "brief has a 'One Idea' section") and failed(g, "brief has a 'Picture First' section"),
          "a brief without One idea and Picture first fails")
    pic = "## Picture first\nA queue at a bakery before the word FIFO; then the terms enqueue and dequeue.\n"
    g = brief("## One idea\nA queue serves people in the order they came.\n\n" + pic)
    check(g.passed, "a brief with one idea in one sentence and a picture first passes",
          "\n".join(m for st, m, _ in g.items if st == "FAIL"))
    g = brief("## One idea\n- queues\n- stacks\n- heaps and their uses\n\n" + pic)
    check(failed(g, "'One idea' is one idea"), "a list under One idea fails")
    g = brief("## One idea\nQueues are fair. Stacks are not. Heaps pick the smallest. Tries share prefixes.\n\n" + pic)
    check(failed(g, "'One idea' is one idea"), "four sentences under One idea fail")
    g = brief("## One idea\nA queue serves people in the order they came.\n\n## Picture first\n\n")
    check(failed(g, "'Picture First' section is filled in"), "an empty Picture first fails")


def test_round30(tmp):
    print("review round 30")
    if not have("numpy"):
        return skip("review round 30 loads qa.py, which needs numpy")
    sp, q, sc = load("spoken"), load("qa"), load("speechcheck")
    # Python's ** is a power; **kwargs and markdown bold are not
    for x, want in (("Use 2**3 items", "2 cubed"), ("n**k grows", "n to the power k"), ("len(xs)**2 pairs", "squared"),
                    ("x ** 2 is it", "x squared")):
        check(want in sp.spoken(x), f"spoken({x!r}) reads the ** as a power", sp.spoken(x))
    for x in ("call f(**kwargs) here", "def f(*args, **kwargs):", "this is **bold** text"):
        check("power" not in sp.spoken(x) and "squared" not in sp.spoken(x), f"spoken({x!r}) leaves ** alone", sp.spoken(x))
    # a Japanese 'not' inside a run of characters: lost in the voice, or dropped from a caption
    check(sc.compare("この値はゼロではない", "この値はゼロである", "ja")[1]
          and sc.compare("この値はゼロではありません", "この値はゼロであります", "ja")[1],
          "the speech check fails a Japanese ない or ません heard without it")
    check(not sc.compare("数が少ない", "数が少ない", "ja")[1] and not sc.compare("これは正しくない", "これは正しく無い", "ja")[1],
          "a Japanese line heard as said, or ない written 無い, passes")
    check(bool(sp.contradiction("ゼロではない", "ゼロである", "ja")) and not sp.contradiction("数が少ない", "数は少しです", "ja"),
          "a Japanese caption without the voice's ない contradicts it (少ない, few, is not a 'not')")
    # a word that scales a number must be on screen
    check(q.cue_ok(q.caption_seen("The cost is n squared", "The cost is n squared")[0]),
          "a caption with its 'squared' on screen passes")
    # union against intersection
    for cap, say in (("Take the union of A and B", "Take the intersection of A and B"), ("A ∪ B", "A intersect B")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    check(not sp.contradiction("A ∪ B", "the union of A and B") and sp.spoken("A ∩ B") == "A intersect B",
          "∪ is said union and ∩ intersect", sp.spoken("A ∩ B"))
    check("intersection" in sp.opposite_words("union") and sc.compare("the union of a and b", "the intersection of a and b")[1],
          "the speech check fails union heard as intersection")
    # a field report (55 Kokoro clips of a C film): whisper joins spelled letters and hex digits, writes gcc's O as a
    # zero, and spells main as Maine; none is a slip. A wrong digit still is
    for say, heard in (("The linker is called L D.", "The linker is called LD."), ("We debug it with G D B.", "We debug it with GDB."),
                       ("The register E D I holds it.", "The register EDI holds it."), ("It lives in lib C.", "It lives in libc."),
                       ("This is x 86 64 code.", "This is x8664 code."), ("The address is 0 x 1 1 4 9.", "The address is 0x1149."),
                       ("Compile with O zero.", "Compile with 0-0."), ("Compile with O 2.", "Compile with 0-2."),
                       ("Main starts here.", "Maine starts here.")):
        w, n, _ = sc.compare(sp.spoken(say), heard)
        check(w == 0 and not n, f"{say!r} heard as {heard!r} passes", f"{w} {n}")
    for say, heard in (("The address is 0 x 1 1 4 9.", "The address is 0x1148."), ("Compile with O 2.", "Compile with 0-3."),
                       ("Main starts here.", "Man starts here.")):
        w, n, _ = sc.compare(sp.spoken(say), heard)
        check(w > 0, f"{say!r} heard as {heard!r} is still a slip", f"{w} {n}")
    check(sc.compare(sp.spoken("The address is 0 x 1 1 4 9."), "The address is 0x1148.")[1], "a wrong hex digit is a number error")
    # and a file's dot (base.en writes "main dot o" as main.0) and a number said in groups, heard in digits
    say = ("Put together, that's main dot o, fifteen hundred and seventy six bytes. Its symbol table says what it has, "
           "T main, and what it needs from someone else: U print f, and U square.")
    heard = ("Put together, that's main.0, 1,576 bytes. Its symbol table says what it has, T-main, and what it needs from "
             "someone else. U-print F and U-square.")
    check(sc.compare(sp.spoken(say), heard) [:2] == (0.0, []), "a field clip heard by base.en passes", str(sc.compare(sp.spoken(say), heard)))
    check(bool(sc.compare(sp.spoken(say), heard.replace("1,576", "1,577"))[1]), "the same clip with another number fails")
    for say, heard in (("it is twelve hundred bytes", "it is 1200 bytes"), ("it is seven eighty seven", "it is 787"),
                       ("include stdio dot h first", "include stdio.h first")):
        check(sc.compare(say, heard)[:2] == (0.0, []), f"{say!r} heard as {heard!r} passes", str(sc.compare(say, heard)))
    for say, heard in (("it is seven eighty seven", "it is 94"), ("it is twelve hundred bytes", "it is 1300 bytes"),
                       ("the file main dot c", "the file main.0")):
        check(sc.compare(say, heard)[0] > 0, f"{say!r} heard as {heard!r} is a slip", str(sc.compare(say, heard)))
    # round 30 (cold review of round 29): each line below agrees with its voice, or says the opposite
    for cap, say in (("Learning rate 3e-4", "Learning rate three e minus four."), ("eps = 1e-8", "epsilon is one e minus eight"),
                     ("[[1, 0], [0, −1]]", "one zero, zero minus one"), ("10 − 3 = 7", "ten minus three is seven"),
                     ("Insert 5, then remove it.", "Insert five and later remove it."), ("Add 3, then pop it", "Add three and later pop it"),
                     ("Keep going unless it converges.", "Keep going until it converges."),
                     ("Recurse unless n = 0.", "Recurse until n is zero."), ("Skip it unless it changed", "Only process it if it changed"),
                     ("Scale by 1 + α", "Scale by alpha plus one."), ("Total = 10 + bonus", "the bonus plus ten"),
                     ("i = 2 + j", "j plus two"), ("Ages 18+", "Ages eighteen and up"), ("Retry on failure", "Retry until it succeeds")):
        check(not sp.contradiction(cap, say), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say)))
    for cap, say in (("Ping: 5 ms. Timeout: 5 s.", "Ping: five seconds. Timeout: five milliseconds."),
                     ("Warmup: 5 min, run: 5 s", "Warmup five seconds, run five minutes"),
                     ("Timeout (5 s), ping (5 ms)", "Ping five seconds, timeout five milliseconds"),
                     ("Keep going unless it converges.", "Keep going until it does not converge."),
                     ("Ages 18+, welcome", "Ages eighteen, welcome"), ("3+ years of experience", "three years of experience"),
                     ("Process every node", "Process some of the nodes"), ("Retry on failure", "Retry on success"),
                     ("x = 5 - 3", "x is five minus four")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    # (after "<n> e" too: "2e − 1" may be Euler's e minus one, so the voice's minus there is either; the minus class
    # still catches a lost one)
    check(sp.numbers("one e minus three") == [{1}, {3, -3}] and sp.numbers("ten minus three") == [{10}, {3, -3}]
          and bool(sp.contradiction("Learning rate 3e-4", "Learning rate three e four.")),
          "a minus after a number or an e is either sign; a lost exponent minus still contradicts", str(sp.numbers("ten minus three")))
    for say, heard in (("Run 3 epochs and after that evaluate.", "Run 3 epochs, after that evaluate."),
                       ("Sort the 10 items and later merge them.", "Sort the 10 items, later merge them."),
                       ("Ninety and above pass.", "Ninety and up pass."), ("Vale tres coma cinco.", "Vale 3,5.")):
        w, n, _ = sc.compare(sp.spoken(say), heard, "es" if say.startswith("Vale") else None)
        check(not n and w < 0.25, f"{say!r} heard as {heard!r} passes", f"{w} {n}")
    for say, heard, lang in (("Ages 18 and over.", "Ages 18 over.", None), ("Ninety and above pass.", "Ninety and below pass.", None),
                             ("Tres coma cinco.", "35.", "es"), ("The min is 3.", "The minute is 3.", None)):
        check(bool(sc.compare(sp.spoken(say, lang), heard, lang)[1]), f"{say!r} heard as {heard!r} is a number error")
    for x, want in (("Total: 10 s - 3 s = 7 s.", "10 seconds minus 3 seconds equals 7 seconds"),
                    ("Latency: 100 ms − 20 ms = 80 ms.", "100 milliseconds minus 20 milliseconds equals 80 milliseconds"),
                    ("The tree has 2 h - 1 nodes.", "2 h minus 1"), ("A 5 s timeout", "A 5 second timeout"),
                    ("A 6 ft wall", "A 6 foot wall"), ("the 5 min. mark", "5 minutes mark"), ("Keep the 3 min values", "3 min values"),
                    ("The total is n!", "n factorial"), ("Answer: n!", "n factorial"), ("It grows like n!", "n factorial")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))


def test_round32(tmp):
    print("review round 32")
    if not have("numpy"):
        return skip("review round 32 loads qa.py, which needs numpy")
    sp, q, sc = load("spoken"), load("qa"), load("speechcheck")
    v, pr = make_project(tmp, "r32")

    def gate(pairs, lang=None):
        pad = [("We look at the array.",) * 2, ("The pointer moves right.",) * 2, ("Each step halves the range.",) * 2,
               ("The loop ends there.",) * 2, ("Then we return the answer.",) * 2, ("That is the whole idea.",) * 2,
               ("Try it on a small case.",) * 2, ("It works every time.",) * 2]
        lines = [{"id": f"l{i}", "chapter": 0, "cap": c, "say": s, "show": f"event number {i}"}
                 for i, (c, s) in enumerate(list(pairs) + ([] if lang else pad))]
        meta = {"title": "t", "chapters": ["Intro"], **({"lang": lang} if lang else {})}
        json.dump({"meta": meta, "lines": lines}, open(pr.p("script.json"), "w"))
        return [m for st, m, _ in v.gate_script(pr).items if st == "FAIL"]
    # Codex on a2e076d: "1h" said in full, a ratio said with its "to", subset against superset
    for x, want in (("It takes 1h", "It takes 1 hour"), ("Use a 2:1 ratio here", "Use a 2 to 1 ratio here"),
                    ("16:9 screens", "16 to 9 screens"), ("Meet at 9:30 today", "Meet at 9:30 today"),
                    ("a[1:3] slice", "a[1:3] slice"), ("At 1:23:45 it ends", "At 1:23:45 it ends")):
        check(sp.spoken(x) == want, f"spoken({x!r}) is {want!r}", sp.spoken(x))
    check(bool(sc.compare(sp.spoken("Use a 2:1 ratio after checking every item"), "Use a two one ratio after checking every item")[1]),
          "a ratio heard without its 'to' is a number error")
    c, o = "A is a proper subset of B after checking every item carefully", "A is a proper superset of B after checking every item carefully"
    check(bool(sp.contradiction(c, o)) and bool(sc.compare(c, o)[1]),
          "subset against superset fails the script, speech and caption checks")
    # a narration laid out by another timing (voice.py stopped before it wrote timing.json) fails the voice gate
    v2, vp = voiced_project(tmp, "r32-voice", ["The bias is -0.5.", "Items 2 to 7."])
    check(not failed(v2.gate_voice(vp), "laid out by the current timing.json"), "a narration made with the current timing passes")
    t = json.load(open(vp.p("timing.json")))
    t["hash"] = "t2"
    json.dump(t, open(vp.p("timing.json"), "w"))
    check(failed(v2.gate_voice(vp), "laid out by the current timing.json"), "a narration made with another timing fails the voice gate")
    # telling the viewer to click, in the film's own language; describing a click is not that
    for say, lang in (("Haz clic en el botón para continuar.", "es"), ("Cliquez sur le bouton pour continuer.", "fr"),
                      ("Clicca il pulsante per continuare.", "it"), ("Clique no botão para continuar.", "pt-br"),
                      ("ボタンをクリックしてください。", "ja"), ("请点击下一步。", "zh"), ("बटन पर क्लिक करें।", "hi")):
        check(any("nothing asks the viewer to click" in m for m in gate([(say, say)], lang)), f"{say!r} ({lang}) asks the viewer to click")
    for say, lang in (("El algoritmo selecciona el mínimo.", "es"), ("O usuário toca na tela.", "pt-br"), ("点击事件会冒泡。", "zh")):
        check(not any("nothing asks the viewer to click" in m for m in gate([(say, say)], lang)), f"{say!r} ({lang}) only describes")
    # Codex on 05c591b: a count word lost from a caption is a lost count, not an ordinary missed word
    cue = "Check both pointers after scanning the whole input carefully"
    check(q.cue_ok(q.caption_seen(cue, cue)[0]), "the caption with its count word passes")
    # a film whose captions OCR cannot read still owes the check: a fail, a warning only under an environment limit
    ok, detail, level = q.unread_captions({"limits": []}, "Japanese")
    check(not ok and level == "fail" and "--waive captions-on-screen" in detail, "Japanese captions not read fail QA", detail)
    env = {"kind": "captions", "what": "no OCR model for Japanese", "tried": ["a", "b"]}
    check(q.unread_captions({"limits": [env]}, "Japanese")[2] == "warn", "a captions limit for the environment makes it a warning")
    for bad in ({**env, "env": False}, {**env, "tried": ["a"]}, {**env, "kind": "speech"}):
        check(q.unread_captions({"limits": [bad]}, "Japanese")[2] == "fail", f"a limit {bad} does not waive the captions check")
    # the same motion in other words ("the", "a", "through") is still the same motion
    def shows_fail(shows):
        lines = [{"id": f"m{i}", "chapter": 0, "cap": f"Line {w} here.", "say": f"Line {w} here.", "show": sh}
                 for i, (w, sh) in enumerate(zip(("one", "two", "three", "four", "five", "six"), shows))]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        return [m for st, m, _ in v.gate_script(pr).items if st == "FAIL" and "motion" in m]
    same = ["cursor walks cells", "the cursor walks cells", "cursor walks through cells", "a cursor walks cells",
            "counter ticks to 6", "pair boxes rise"]
    got = shows_fail(same)
    check(any("in a row" in m for m in got) and any("third" in m for m in got), "article and path-word variants of one motion repeat", got)
    check(not shows_fail(["cursor walks cells left to right", "cursor walks cells right to left", "counter ticks to 6",
                          "pair boxes rise", "boxes merge", "the answer glows"]), "two directions of a walk are two motions")
    # round 32 cold review: a short range is said with "to" only where it is plainly a range
    for x, want in (("Solve the 0-1 knapsack problem.", "0-1 knapsack"), ("A 2-3 tree keeps leaves level.", "2-3 tree"),
                    ("Use 0-1 BFS here.", "0-1 BFS"), ("Set x = 3-5.", "3-5"), ("Call max(0, 3-5) here.", "3-5"),
                    ("Use indices 3-5 after checking every item", "indices 3 to 5"), ("Wait 3-5 seconds.", "3 to 5 seconds"),
                    ("From 1990-2000 the web grew.", "1990 to 2000"), ("about 10-20% of nodes", "10 to 20 percent")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    # 不少于 is at least, 不错 the opposite of 错, a contracted ない after ん a 'not'
    for cap, say, lang in (("少于5个", "不少于5个", "zh"), ("错", "不错", "zh"), ("わかる", "わかんない", "ja")):
        check(bool(sp.contradiction(cap, say, lang)), f"{cap!r} contradicts {say!r}")
    for cap, say, lang in (("至少5个", "不少于5个", "zh"), ("不少人喜欢", "很多人喜欢", "zh"), ("つまらない", "つまんない", "ja"),
                           ("こんないい方法です。", "この方法はいい。", "ja")):
        check(not sp.contradiction(cap, say, lang), f"{cap!r} agrees with {say!r}", str(sp.contradiction(cap, say, lang)))
    # a fraction is a date only beside a day
    for x in ("The probability on each roll is 1/6.", "The answer may be 1/3.", "Since p is 1/2, the coin is fair."):
        check("over" in sp.spoken(x), f"spoken({x!r}) says the fraction", sp.spoken(x))
    for x in ("The deadline is 1/3.", "Ship it on 1/3.", "It is due 1/3."):
        check("1/3" in sp.spoken(x), f"spoken({x!r}) leaves the date for the writer", sp.spoken(x))
    t0 = time.time()
    sp.spoken("1/3 and " * 1000)
    check(time.time() - t0 < 1.0, "a long line of fractions is read in time")
    # OCR slips of the handdrawn font are slips, not other words; another word is still another word
    for cue, seen in (("F1 is the harmonic mean of precision and recall.", "F1 is the harmonic mean of precision and recalu."),
                      ("Walk the tree", "Walk the trce"), ("The tree is still small", "The tree is stiul smalu"),
                      ("Find the depth of the grid", "Find the Dep+h of the grid"), ("The tree is small and stable now",
                                                                                      "The tree is smaull and stab1e now")):
        check(q.cue_ok(q.caption_seen(cue, seen)[0]), f"{seen!r} is OCR's slip for {cue!r}", str(q.caption_seen(cue, seen)))
    # a spaced small m is metres, not a million; a capital M glued on is
    check(q.cue_ok(q.caption_seen("The tower is 300 m tall.", "The tower is 300 tall.")[0]),
          "a lost metre sign is a missed word, not a lost million")
    # capitals keep words with a hyphen or a slash as words; code stays code
    # "unless" against "only if" with the same action, in fewer words, is the opposite rule
    for cap, say in (("Skip unless changed", "Skip it only if it changed"),
                     ("Cache it unless it is large", "Cache the result only if it is large")):
        check(bool(sp.contradiction(cap, say)), f"{cap!r} contradicts {say!r}")
    check(not sp.contradiction("Skip it unless it changed.", "Process it only if it changed."), "the action turned round agrees")
    # ** is a power whatever the names, but not a C pointer
    for x, want in (("Then rate ** 2 gives the variance.", "rate squared"), ("Compute 10 ** digits first.", "10 to the power digits"),
                    ("base ** exp", "base to the power exp"), ("char ** argv", "char ** argv"), ("def f(**kwargs)", "**kwargs")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    # a scale glued to a count is said as its word; a label keeps its letter
    for x, want in (("The model has 5M parameters", "5 million parameters"), ("10k users", "10 thousand users"),
                    ("Option 3B is right.", "Option 3B"), ("4K video", "4K video"), ("a 5m wall", "5m wall")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    check(bool(sc.compare(sp.spoken("The model has 5M parameters"), "The model has 5B parameters")[1]), "5M heard as 5B is a number error")
    # a list label places its amounts: step 1's 5 seconds swapped with step 2's 5 minutes contradicts
    check(bool(sp.contradiction("Step 1: wait 5 seconds. Step 2: wait 5 minutes.", "Step one: wait five minutes. Step two: wait five seconds.")),
          "amounts swapped between list steps contradict")
    check(not sp.contradiction("Step 1: wait 5 seconds. Step 2: wait 5 minutes.", "Step one: wait five seconds. Step two: wait five minutes."),
          "the same steps agree")
    # One idea: abbreviations and an ellipsis do not end a sentence
    secs = ["Topic", "Audience", "Picture first", "Format", "Persistent subject", "Style", "Facts", "Output"]
    for idea in ("The U.S. census counts people every ten years. It shapes the map.",
                 "Wait... the stack grows down. That is why it overflows.", "Prices rose 3.5 pct. in a year. Wages did not."):
        open(pr.p("brief.md"), "w").write("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                          + f"## One idea\n{idea}\n")
        check(not [m for st_, m, _ in v.gate_brief(pr).items if st_ == "FAIL" and "One idea" in m], f"{idea!r} is one idea")
    # Codex on 06ccb47: FIFO against LIFO is the opposite order; dual, twin and trio are counts a caption keeps
    c, o = "A queue is FIFO after checking every item in the input", "A queue is LIFO after checking every item in the input"
    check(bool(sp.contradiction(c, o)) and bool(sc.compare(c, o)[1]),
          "FIFO against LIFO fails the script, speech and caption checks")
    check(bool(sp.contradiction("A stack is last in, first out.", "A stack is FIFO.")) and
          not sp.contradiction("A queue is first in, first out.", "A queue is FIFO."), "the order said in words is FIFO or LIFO")
    c = "Use dual pointers after checking every item in the array"
    # Codex on 8ecb301: a lost "factorial" is a meaning error; a ratio word places only its own pair; preorder against
    # postorder; a named button after "you can"
    check(bool(sc.compare("N factorial grows faster than any polynomial after checking every input",
                          "N grows faster than any polynomial after checking every input")[1]), "a lost 'factorial' is a number error")
    for x, want in (("At 9:30, compare the 2:1 ratio.", "At 9:30, compare the 2 to 1 ratio."),
                    ("At 9:30, compare the 16:10 ratio.", "At 9:30, compare the 16 to 10 ratio."),
                    ("Meet at 9:30 vs 10:30.", "Meet at 9:30 vs 10:30."), ("Odds of 10:30 are bad.", "Odds of 10 to 30 are bad.")):
        check(sp.spoken(x) == want, f"spoken({x!r}) is {want!r}", sp.spoken(x))
    c, o = "Process nodes in preorder after checking every edge carefully", "Process nodes in postorder after checking every edge carefully"
    check(bool(sp.contradiction(c, o)) and bool(sc.compare(c, o)[1]),
          "preorder against postorder fails the script, speech and caption checks")
    check(not sp.contradiction("Store items in order.", "Store items in sorted order."), "'in order' is plain English")
    for say in ("You can click Run to continue.", "You can tap Next to continue."):
        check(any("nothing asks the viewer to click" in m for m in gate([(say, say)])), f"{say!r} asks the viewer to click")
    check(not any("nothing asks the viewer to click" in m for m in gate([("You can see Run turn green.",) * 2])),
          "'You can see Run turn green' only describes")
    # round 33 cold review: verses, clock times and labels keep their marks; ** between two names is left; a whole
    # float scales; "unless" against "only if" needs the same action and condition; 不到 needs an amount
    for x, want in (("Read Genesis 1:1 aloud.", "Genesis 1:1"), ("Meet at 9:30 now.", "at 9:30"), ("Use a 2:1 ratio.", "2 to 1"),
                    ("Turn to page 5B and 10k users.", "page 5B and 10 thousand users"), ("Fig. 3B shows it.", "Fig. 3B"),
                    ("Node ** head", "Node ** head"), ("Matrix ** m", "Matrix ** m"), ("rate ** 2", "rate squared"),
                    ("It costs 2.5k per month.", "2 point five thousand per month"),
                    ("It ships in 2-3 business days.", "2 to 3 business days"), ("Add 2-3 cups of flour.", "2 to 3 cups"),
                    ("It costs 10-20 dollars.", "10 to 20 dollars"), ("What's 3-5?", "3-5"), ("Insert into 2-3 trees.", "2-3 trees"),
                    ("intervals 2-4 overlap", "2 to 4"), ("In June, 1/3 shipped.", "1/3"), ("Wait until 1/3 remains.", "1 over 3"),
                    ("Today 1/3 of users churn.", "1 over 3")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for c in ("We train 7B and 1.5M models", "Pick 5M and 2.5k", "We train 2 billion and 1.5M models"):
        check(q.cue_ok(q.caption_seen(c, c)[0]), f"{c!r} on screen passes its own cue")
        gate([(c, c)])
    check(sp.scaled("1.0", 10 ** 6) == 10 ** 6, "a whole float scales as its whole number", sp.scaled("1.0", 10 ** 6))
    for a, b in (("Skip it unless it changed.", "Skip it only if it changed."), ("Skip unless changed.", "Skip it only if it changed.")):
        check(bool(sp.contradiction(a, b)), f"{a!r} against {b!r} is the opposite rule")
    for a, b in (("Retry unless the call fails.", "Retry only if the call passes."),
                 ("Skip it unless it changed.", "Only process it if it changed.")):
        check(not sp.contradiction(a, b), f"{a!r} and {b!r} say one rule")
    check(bool(sp.contradiction("找不到", "找到", "zh")) and not sp.contradiction("没有找到", "找不到", "zh"),
          "找不到 is 'cannot find', not 'under'")
    # FIFO only when the first word comes back: first in last out is a stack's
    check(bool(sp.contradiction("A queue is first in first out.", "A queue is first in last out.")) and
          not sp.contradiction("A stack is last in first out.", "A stack is first in last out."), "first in last out is LIFO")
    # capitals keep a slash between two letters as code; a last letter more or less is another word on screen
    # whisper's digits for a scale said in words, and "an hour" for "1 hour", are the same number
    for e, h in (("It costs 2.5 thousand per month.", "It costs 2,500 per month."),
                 ("It costs two point five thousand dollars.", "It costs 2,500 dollars."),
                 ("It takes 1 hour to train.", "It takes an hour to train."), ("It costs 2,500 dollars.", "It costs 2500 dollars."),
                 ("one point five million", "1,500,000"), ("It costs 10 to 20 dollars.", "It costs $10 to $20.")):
        check(not sc.compare(e, h)[1], f"{h!r} heard for {e!r} is the same number", sc.compare(e, h))
    for e, h in (("It costs 2.5 thousand per month.", "It costs 2,600 per month."), ("Add one cup.", "Add a cup."),
                 ("It takes 1 hour.", "It takes 2 hours."), ("It costs 10 to 20 euros.", "It costs $10 to $20.")):
        check(bool(sc.compare(e, h)[1]), f"{h!r} heard for {e!r} is a number error")
    # Codex on 48bd9aa: "10s" beside a time word is seconds (the gate asks about one left), and clockwise against
    # counterclockwise is the other turn on the script, speech and caption checks
    for x, want in (("Wait 10s before trying again carefully", "10 seconds"), ("Wait 1.5s now.", "point five seconds"),
                    ("Set a 30s timeout.", "30 second timeout"), ("It was big in the 1990s.", "1990s"), ("in his 20s", "20s")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    c, o = "Rotate clockwise after checking every point carefully", "Rotate counterclockwise after checking every point carefully"
    check(bool(sp.contradiction(c, o)) and bool(sc.compare(c, o)[1]),
          "clockwise against counterclockwise fails the script, speech and caption checks")
    c = "Rotate clockwise now"
    check(not sp.contradiction("Rotate counterclockwise.", "Rotate counter-clockwise."), "counter-clockwise is counterclockwise")
    # Codex on 48bd9aa: a long line is heard to its end: a tail muted in the final mix is not found
    if have(exe="ffmpeg"):
        import random
        rng = random.Random(7)
        voice_ = [0.3 * rng.uniform(-1, 1) for _ in range(16000 * 9)]
        narr, full, cut = (os.path.join(tmp, f"vs-{n}.wav") for n in ("narr", "full", "cut"))
        write_wav(narr, voice_)
        write_wav(full, voice_)
        write_wav(cut, voice_[:16000 * 6] + [0.0] * (16000 * 3))
        tmv = {"lines": [{"id": "long", "voiceAt": 0.0, "voiceDur": 9.0}]}
        _, lag, c = q.voice_sync(full, narr, tmv)[0]
        check(lag == 0 and c > 0.9, "a long line heard whole is found at its time", str((lag, c)))
        _, lag, c = q.voice_sync(cut, narr, tmv)[0]
        check(lag is None or c < 0.35, "a long line whose last 3 s are muted is not found", str((lag, c)))
    # Codex on 5d0dbbb: a control needs no "the" where the instruction ends there or says where
    for say in ("Drag slider right.", "Click button.", "Toggle switch.", "Tap screen to start."):
        check(any("nothing asks the viewer to click" in m for m in gate([(say, say)])), f"{say!r} asks the viewer to click")
    for say in ("Check links before you ship.", "Check tabs and spaces.", "Select menu items from the list."):
        check(not any("nothing asks the viewer to click" in m for m in gate([(say, say)])), f"{say!r} only advises")
    # round 34 cold review: counts are not seconds; verbs are not counted nouns; scales convert unless a label; a
    # decimal said in words still scales; a ratio word beats a clock word; a number on the right of ** is a power
    for x, want in (("It took 10s of hours to train.", "10s of hours"), ("A computer stores only 1s and 0s.", "1s and 0s"),
                    ("Under 18s need consent.", "18s"), ("Over 50s get a discount.", "50s"), ("Wait 5s or 10s.", "5 seconds or 10 seconds"),
                    ("Retry after 2s, 4s, 8s.", "2 seconds, 4 seconds, 8 seconds"), ("Expect a 5-10s delay.", "5 to 10 second delay"),
                    ("Then 3-7 gives negative 4.", "3-7 gives"), ("So 2-5 equals minus 3.", "2-5 equals"),
                    ("Chapters 3-5 cover trees.", "3 to 5"), ("Steps 2-4 split the array in half.", "2 to 4"),
                    ("5G networks now serve 10M users.", "10 million users"), ("We raised 5M.", "5 million"),
                    ("Llama 2 comes in 7B, 13B and 70B models.", "7 billion, 13 billion and 70 billion"), ("2B and 2C", "2B and 2C"),
                    ("a 2B pencil", "2B pencil"), ("Move the knight to 3B.", "3B"), ("Step 5k", "5k"),
                    ("Compute variance ** 0.5 now.", "to the power zero point five"), ("Velocity ** 2 sets the energy.", "Velocity squared"),
                    ("Change the aspect ratio from 16:10 to 16:9.", "from 16 to 10"), ("The ratio is around 16:10.", "16 to 10"),
                    ("Meet at 9:30 now.", "9:30"), ("Logs are kept until 1/5.", "1/5"), ("Wait until 1/3 remains.", "1 over 3")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    secs = ["Topic", "Audience", "Picture first", "Format", "Persistent subject", "Style", "Facts", "Output"]
    for idea, ok_ in (("The U.S. Census Bureau counts people every ten years. It shapes the map.", True),
                      ("It is made in the U.S. Then it ships. It sells.", False)):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                                  + f"## One idea\n{idea}\n")
        bad = [m for st_, m, _ in v.gate_brief(pr).items if st_ == "FAIL" and "One idea" in m]
        check(not bad if ok_ else bool(bad), f"One idea {idea!r} {'passes' if ok_ else 'is three sentences'}", bad)
    for e, h in (("It costs 2.5k per month.", "It costs 2,500 per month."), ("We have 1.5M users.", "We have 1,500,000 users."),
                 ("Rotate it anticlockwise now please.", "Rotate it counterclockwise now please."),
                 ("A computer stores only 1s and 0s.", "A computer stores only ones and zeros."),
                 ("It took 10s of hours.", "It took tens of hours."), ("We raised 5M.", "We raised $5 million.")):
        check(not sc.compare(sp.spoken(e), h)[1], f"{h!r} heard for {e!r} is the same", sc.compare(sp.spoken(e), h))
    for e, h in (("It costs 2.5k per month.", "It costs 2,600 per month."), ("It takes 21 hours.", "It takes 20 an hours."),
                 ("He rolled 5s twice.", "He rolled sixes twice."), ("It costs $5.", "It costs $6.")):
        check(bool(sc.compare(sp.spoken(e), h)[1]), f"{h!r} heard for {e!r} is an error")
    c = "Rotate the tree counterclockwise to fix it"
    check(q.cue_ok(q.caption_seen(c, "Rotate the tree counter clockwise to fix it")[0]), "'counter clockwise' on screen is the same turn")
    check(not shows_fail(["A cursor walks cells", "cursor walks cells", "counter ticks to 6", "pair boxes rise", "boxes merge",
                          "the answer glows"]) == [], "'A cursor walks cells' then 'cursor walks cells' is one motion twice")
    # round 35 cold review: a glued "Ns" left as written is a count or is asked about; a list after a time word is
    # seconds throughout; a spanning word does not beat a named structure; a range before a counted noun and a number
    # word is a range; a clock word before a time keeps its colon; a B or T that does not plainly count is left and
    # asked about; the chess rule is for a chess square only
    for x, want in (("After 30s of inactivity, the screen locks.", "30 seconds of"), ("Respond within 5s of the request.", "5 seconds of"),
                    ("Sample a frame every 10s of video.", "10 seconds of"), ("It took 10s of hours.", "10s of hours"),
                    ("We retry after 2s, 4s and 8s.", "2 seconds, 4 seconds and 8 seconds"),
                    ("We retry after 1s, 2s, 4s, or 8s.", "4 seconds, or 8 seconds"),
                    ("Every 2-3 tree keeps all its leaves level.", "2-3 tree"), ("From 2-3 trees we get B-trees.", "2-3 trees"),
                    ("Run 3-5 trials one at a time.", "3 to 5 trials"), ("Plan 3-4 sprints two weeks each.", "3 to 4 sprints"),
                    ("The servers scale at 9:00 every morning.", "9:00"), ("We rebalance the split at 9:30 each day.", "9:30"),
                    ("Measure the ratio until 10:30.", "10:30"), ("Each cache line holds 64B.", "64B"), ("A UUID is 16B long.", "16B"),
                    ("I ran a 5K yesterday.", "5K"), ("The 1T SSD is full.", "1T"), ("Terminal 2B is closed.", "2B"),
                    ("Level 3B has the boss.", "3B"), ("a 7B model", "7 billion model"), ("It is worth 5B.", "5 billion"),
                    ("AlphaZero mastered chess after 44M games.", "44 million"), ("The 3D model has 1M vertices.", "1 million"),
                    ("Keep halving until 1/8.", "1 over 8"), ("f ** (n+1)", "to the power n plus 1")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for e, h in (("After 30s of inactivity, the screen locks.", "After thirties of inactivity, the screen locks."),
                 ("The default timeout is 30s.", "The default timeout is thirties.")):
        check(bool(sc.compare(sp.spoken(e), h)[1]), f"{h!r} heard for {e!r} is an error")
    check(not sc.compare(sp.spoken("Meet at 9:30 now."), "Meet at 9.30 now.")[1]
          and bool(sc.compare(sp.spoken("Meet at 9:30 now."), "Meet at 9.45 now.")[1]),
          "a clock time whisper writes '9.30' is the time said; another time is an error")
    check(not sc.compare(sp.spoken("On day 2, 1 hour is enough."), "On day 2, an hour is enough.")[1],
          "'an hour' heard for '1 hour' after another number agrees")
    c = "Every class has a constructor."
    check(v.viewer_clicks("Next, check links to the next node.") is None and v.viewer_clicks("Tap screen to start"),
          "'check links to the next node' describes a list; 'Tap screen to start' asks for a tap")
    for idea, ok_ in (("Chips are designed in the U.S. Taiwan builds them. Europe buys them.", False),
                      ("The U.S. Army is large. It trains people.", True)):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                                  + f"## One idea\n{idea}\n")
        bad = [m for st_, m, _ in v.gate_brief(pr).items if st_ == "FAIL" and "One idea" in m]
        check(not bad if ok_ else bool(bad), f"One idea {idea!r} {'passes' if ok_ else 'is three sentences'}", bad)
    # round 36 cold review: a time noun after "Ns" makes it a time; a maker needs a model number; "all 30s" is a time;
    # only a share verb makes "until 1/8" a fraction; "Click links to open them" is a click; memory words make "64B"
    # bytes; "10K users and 2M requests" are counts; a split of 70:30 is no clock; initials are no sentence end
    for x, want in (("The 30s timeout kills the job.", "30 second timeout"), ("After the 10s delay, it retries.", "10 second delay"),
                    ("Watch the 40s mark.", "40 second mark"), ("Exactly 5s later it fires.", "5 seconds later"),
                    ("Back off after 1s, then 2s, then 4s.", "then 2 seconds, then 4 seconds"),
                    ("We have 10K users and 2M requests.", "10 thousand users"), ("Insert 1M keys into the hash table.", "1 million keys"),
                    ("The model has 7B parameters in 14 GB of memory.", "7 billion parameters"), ("Set the split at 70:30.", "70 to 30"),
                    ("Tickets are half price until 1/8.", "1/8"), ("Sales grew until 3/1.", "3/1"), ("The tank drains until 1/4.", "1 over 4"),
                    ("Flip the 0s to 1s.", "0s to 1s"), ("Use 2s complement.", "2s complement")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for say in ("Click link to open it.", "Click links to open them.", "Tap tab to go back.", "Drag sliders to compare."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to click")
    check(not sc.compare(sp.spoken("Meet at 9:30."), "Meet at 9.30.")[1], "'9.30.' ending a sentence is the clock time said")
    check(bool(sc.compare(sp.spoken("The 30s timeout kills the job."), "The thirties timeout kills the job.")[1]),
          "'thirties' heard for 'the 30s timeout' is an error")
    for idea, ok_ in (("C.A.R. Hoare showed that quicksort sorts in place. It splits around a pivot.", True),
                      ("The U.S. Food and Drug Administration approves drugs slowly. It is careful.", True)):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                                  + f"## One idea\n{idea}\n")
        bad = [m for st_, m, _ in v.gate_brief(pr).items if st_ == "FAIL" and "One idea" in m]
        check(not bad, f"One idea {idea!r} passes", bad)
    # Codex on 2bfaa08: a phrase written as in `say` ("0.5") is timed at its place in the voice, by sayMap
    say = "Set p = 0.5 and then we stop."
    ln = {"id": "l", "voiceAt": 1.0, "voiceDur": 2.0, "start": 0.5, "end": 3.5, "dur": 3.0, "think": 0, "chapter": 0,
          "say": say, "spoken": sp.spoken(say), "sayMap": sp.say_map(say)}
    spec = importlib.util.spec_from_file_location("mtiming", os.path.join(ROOT, "skills", "manim-video", "assets", "template",
                                                                            "kit", "timing.py"))
    mt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mt)
    mline = mt.Line(dict(ln))
    check(mline.said("0.5") == mline.said("zero point five") and mline.said("then") > mline.said("0.5"),
          "manim: a phrase written as in say is timed where the voice says it")
    if have(exe="node"):
        tj = json.dumps({"total": 4, "chapters": [], "lines": [ln]})
        three = os.path.join(ROOT, "skills", "threejs-video", "assets", "template", "src", "kit", "time.js")
        theatre = os.path.join(ROOT, "skills", "theatrejs-video", "assets", "template", "src", "theatre", "timing.js")
        r = node(f"""globalThis.window = {{ TIMING: {tj} }};
const t = await import({json.dumps(three)}); const {{ timeline }} = await import({json.dumps(theatre)});
const T = timeline(window.TIMING);
const out = [t.word('l', '0.5') === t.word('l', 'zero point five'), T.word('l', '0.5') === T.word('l', 'zero point five')];
try {{ t.word('l', 'nowhere'); out.push(false); }} catch (e) {{ out.push(true); }}
console.log(JSON.stringify(out));""", tmp)
        check(r.stdout.strip() == "[true,true,true]", "three.js and Theatre: a phrase written as in say is timed where the voice says it",
              r.stdout + r.stderr[-300:])
    # Codex on 2fbf6c6: the four operations against each other, a lost "once", a temperature's scale, "Let's click"
    for want, heard in (("Multiply the value before checking every item carefully", "Add the value before checking every item carefully"),
                        ("Divide the total by the count", "Subtract the total by the count"),
                        ("Run the loop once after checking every item carefully", "Run the loop after checking every item carefully"),
                        ("Keep the sample at 10 degrees Celsius after checking every reading", "Keep the sample at 10 degrees Fahrenheit after checking every reading")):
        check(bool(sc.compare(sp.spoken(want), heard)[1]), f"{want!r} heard as {heard!r} is an error")
    check(not sc.compare(sp.spoken("Keep it at 10°C."), "Keep it at 10 degrees Celsius.")[1] and not sc.compare(
        sp.spoken("Add two, then multiply by three."), "Add 2, then multiply by 3.")[1], "a temperature and two operations heard right pass")
    check(bool(sp.contradiction("Add the value first.", "Multiply the value first.")), "a caption adding where the voice multiplies contradicts it")
    check(not sp.contradiction("Multiply by 3.", "Add two, then multiply by three."), "a shorter caption with one of two operations agrees")
    for say in ("Let's click the button to continue.", "Let\u2019s click the button to continue.", "Let's click Run.", "Let us tap the icon."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to click")
    for say in ("Let's add the node.", "Let's see what happens."):
        check(not v.viewer_clicks(say), f"{say!r} asks for no click")
    # round 37 cold review: a 1s after a time word in a line about bits; a decade before a word that may time;
    # a decimal percent; sizes before a singular in a line about memory; a round number after a name; say_map gaps
    for x, want in (("The counter ticks every 1s.", "every 1 second"), ("The bits flip every 1s.", "every 1 second"),
                    ("Fill the buffer, then sleep 1s.", "sleep 1 second"),
                    ("About 3.5% of users churn.", "3 point five percent of users"), ("The service has 99.9% uptime.", "nine percent uptime"),
                    ("Compute 1.5 % 2 here.", "five modulo 2"), ("Every 5s poll the queue.", "5 seconds poll"),
                    ("Retry after 2s, 4s and 8s before giving up.", "8 seconds before"), ("a 30s clip", "30 second clip"),
                    ("There are 10M integers in the array.", "10 million integers"), ("The heap holds 1M nodes.", "1 million nodes"),
                    ("The company raised 5B and stores data on disks.", "5 billion"), ("A 4K video frame takes 24 MB of memory.", "4K video"),
                    ("Flip the 0s to 1s.", "0s to 1s"), ("The 30s timeout kills the job.", "30 second timeout")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for say in ("The 80s video game crash taught a lesson.", "The 70s ad campaigns used jingles.", "The 80s left a mark on music.",
                "In our 20s each of us moved.", "Roll two 6s each turn.", "Wait 5s, then 80s music kicks in.",
                "The 2T dataset fits on one SSD.", "Each 64B user record fits in one cache line.", "The KV cache stores 64K per token.",
                "A 512B request header fits in one packet.", "Give Kafka 120s to rebalance.", "Let Chrome 120s pass."):
        got = gate([(say, say)])
        check(bool(got), f"{say!r} is left for the writer to spell", got)
    for say in ("Hit buttons to start.", "Select tabs to compare.", "Hit links to jump.", "Toggle switches to compare."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to click")
    for say in ("Grab handles to carry the pot.", "Then, grab handles to lift the lid.", "Check links to the next node.", "Select items to compare."):
        check(not v.viewer_clicks(say), f"{say!r} asks for no click")
    for idea, ok_ in (("The grid is huge. Most of it is run from Washington D.C. Engineers there watch the frequency.", False),
                      ("Made in the U.S. Apple and Google design chips. Others build them.", False),
                      ("The E.U. Commission sets limits. Firms follow them.", True)):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                                  + f"## One idea\n{idea}\n")
        bad = [m for st_, m, _ in v.gate_brief(pr).items if st_ == "FAIL" and "One idea" in m]
        check(not bad if ok_ else bool(bad), f"One idea {idea!r} {'passes' if ok_ else 'is three sentences'}", bad)
    # say_map places every word: "8s" in "Retry after 2s, 4s, 8s." at its place in the voice
    for say, phrase, voiced in (("Retry after 2s, 4s, 8s.", "8s", "8 seconds."), ("We retry after 1s, 2s, 4s, or 8s.", "4s", "4 seconds,"),
                                ("x² - 2x + 1", "+", "plus 1"), ("0.1 + 0.2 > 0.3", ">", "is greater")):
        full, smap, j = sp.spoken(say), sp.say_map(say), say.index(phrase)
        a, b = max((x, y) for x, y in smap if x <= j)
        check(full[b + (j - a):].startswith(voiced), f"say_map places {phrase!r} of {say!r} where the voice says it", (smap, full))
    if have(exe="node"):
        say = "Wait 1.5 s, then 5 more, and p = 0.5 now."
        ln = {"id": "l", "voiceAt": 0.0, "voiceDur": 10.0, "start": 0, "end": 10, "dur": 10, "think": 0, "chapter": 0,
              "say": say, "spoken": sp.spoken(say), "sayMap": sp.say_map(say)}
        tj = json.dumps({"total": 10, "chapters": [], "lines": [ln]})
        three = os.path.join(ROOT, "skills", "threejs-video", "assets", "template", "src", "kit", "time.js")
        r = node(f"""globalThis.window = {{ TIMING: {tj} }};
const t = await import({json.dumps(three)});
const sp = {json.dumps(ln["spoken"])};
const at = (p) => 10 * sp.indexOf(p) / sp.length;
console.log(JSON.stringify([Math.abs(t.word('l', '0.5', 1) - t.word('l', 'zero point five', 1)) < 0.05,
  Math.abs(t.word('l', '5') - at(' 5 more') - 10 / sp.length) < 0.05]));""", tmp)
        check(r.stdout.strip() == "[true,true]", "three.js: frac spans the phrase as voiced, and '5' is the whole 5, not the one in 1.5",
              r.stdout + r.stderr[-300:])
    # Codex on c8b20da: a phrase `say` has is timed at its place there ("five" in "5 then five" is the second one)
    say = "Take 5 then five more, and p = 0.5 now."
    ln = {"id": "l", "voiceAt": 0.0, "voiceDur": 10.0, "start": 0, "end": 10, "dur": 10, "think": 0, "chapter": 0,
          "say": say, "spoken": sp.spoken(say), "sayMap": sp.say_map(say)}
    sv = ln["spoken"]
    second = 10 * sv.index("five", sv.index("then")) / len(sv)
    mline = mt.Line(dict(ln))
    check(abs(mline.said("five") - second) < 1e-6 and mline.said("zero point five") == mline.said("0.5"),
          "manim: a word `say` has twice is timed where `say` has it", (mline.said("five"), second))
    if have(exe="node"):
        tj = json.dumps({"total": 10, "chapters": [], "lines": [ln]})
        three = os.path.join(ROOT, "skills", "threejs-video", "assets", "template", "src", "kit", "time.js")
        theatre = os.path.join(ROOT, "skills", "theatrejs-video", "assets", "template", "src", "theatre", "timing.js")
        r = node(f"""globalThis.window = {{ TIMING: {tj} }};
const t = await import({json.dumps(three)}); const {{ timeline }} = await import({json.dumps(theatre)});
const T = timeline(window.TIMING), want = {second};
console.log(JSON.stringify([Math.abs(t.word('l', 'five') - want) < 1e-6, Math.abs(T.word('l', 'five') - want) < 1e-6,
  t.word('l', '5') < t.word('l', 'then'), t.word('l', 'zero point five') === t.word('l', '0.5')]));""", tmp)
        check(r.stdout.strip() == "[true,true,true,true]", "three.js and Theatre: a word `say` has twice is timed where `say` has it",
              r.stdout + r.stderr[-300:])
    # round 38 cold review: a line that counts both digits keeps them, unless a time word comes right before; sizes
    # before a plural that is a unit of memory are asked; a percent before "a", "I", "(" or "p.a."; K before a video;
    # a singular after "every"; a chain of times before "doubling" or "respectively"; money "at" a number
    for x, want in (("In a sorted binary array, all 1s come after 0s.", "all 1s come after 0s"),
                    ("Sort the array so all 0s come after 1s.", "all 0s come after 1s"),
                    ("In binary, 1s after 0s mark a rising edge.", "1s after 0s mark"),
                    ("Wait 1s then flip the 0s to 1s.", "Wait 1 second then flip the 0s to 1s"),
                    ("Sleep 1s, then count the 0s and 1s.", "Sleep 1 second, then count the 0s and 1s"),
                    ("There are 10M integers in the array.", "10 million integers"), ("We send 1M packets per second.", "1 million packets"),
                    ("The GDP grew 2.5% a year for a decade.", "five percent a year"), ("Accuracy rose 2.5% I think.", "five percent I think"),
                    ("It rose 2.5% (from 1%).", "five percent (from 1 percent)"), ("Rates are 3.5% p.a. now.", "five percent p.a."),
                    ("Compute 7.5 % 2 here.", "five modulo 2"), ("Upload 10K videos a day.", "10 thousand videos"),
                    ("The city installed 50K cameras.", "50 thousand cameras"), ("Netflix streams 4K video to 200M users.", "4K video to 200 million"),
                    ("Every 30s heartbeat resets the timer.", "30 second heartbeat"), ("Count requests in every 10s window.", "10 second window"),
                    ("Retry after 5s backoff.", "5 second backoff"), ("Every 5s poll the queue.", "5 seconds poll"),
                    ("Retry after 1s, 2s, 4s doubling each time.", "4 seconds doubling"),
                    ("Wait 1s, 2s, 4s respectively.", "4 seconds respectively"),
                    ("The startup was valued at 2B and stores data on disks.", "valued at 2 billion"),
                    ("The counter ticks every 1s.", "every 1 second")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for say in ("The OS splits memory into 4K pages.", "Modern disks use 4K sectors.", "The heap hands out 64K blocks.",
                "Each socket gets two 8K buffers.", "The allocator keeps 1M chunks on the heap.", "After 1s the mask resets.",
                "Each row of the grid lights up after 1s.", "The 1T SSD is full."):
        got = gate([(say, say)])
        check(bool(got), f"{say!r} is left for the writer to spell", got)
    for say in ("Grab handle to lift it.", "Grab slider.", "Check checkbox to agree.", "Check switch to enable it."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to click")
    for say in ("Check links to make sure they work.", "Check switches to see which one is on.", "Grab handles to carry the pot."):
        check(not v.viewer_clicks(say), f"{say!r} asks for no click")
    once = lambda t: [n for w, n in sp.tokens(t) if w == "once"]
    check(once("Once the loop ends, stop.") == [False] and once("It runs, and once it ends we stop.") == [False]
          and once("Run it once.") == [True], "a clause's opening 'once' is not a count; 'run it once' is")
    say = "Use 15, not 5."
    ln = {"id": "l", "voiceAt": 0.0, "voiceDur": 10.0, "start": 0, "end": 10, "dur": 10, "think": 0, "chapter": 0,
          "say": say, "spoken": sp.spoken(say), "sayMap": sp.say_map(say)}
    sv = ln["spoken"]
    want5 = 10 * (sv.rindex(" 5") + 1) / len(sv)
    check(abs(mt.Line(dict(ln)).said("5") - want5) < 1e-6, "manim: '5' is the whole 5, not the one in 15", mt.Line(dict(ln)).said("5"))
    if have(exe="node"):
        tj = json.dumps({"total": 10, "chapters": [], "lines": [ln]})
        three = os.path.join(ROOT, "skills", "threejs-video", "assets", "template", "src", "kit", "time.js")
        theatre = os.path.join(ROOT, "skills", "theatrejs-video", "assets", "template", "src", "theatre", "timing.js")
        r = node(f"""globalThis.window = {{ TIMING: {tj} }};
const t = await import({json.dumps(three)}); const {{ timeline }} = await import({json.dumps(theatre)});
const T = timeline(window.TIMING), want = {want5};
console.log(JSON.stringify([Math.abs(t.word('l', '5') - want) < 1e-6, Math.abs(T.word('l', '5') - want) < 1e-6]));""", tmp)
        check(r.stdout.strip() == "[true,true]", "three.js and Theatre: '5' is the whole 5, not the one in 15", r.stdout + r.stderr[-300:])
    # round 39 cold review: a time noun or a time word beats the 0s-and-1s pair; a lone "zeros" makes no pair; 4K before
    # a plural screen word is a resolution; a spaced or assigned "%" before a bracket is a remainder, a glued one in
    # prose a share; only a power-of-two size of a memory unit is asked
    for x, want in (("The 1s timeout fires when 0s and 1s mismatch.", "The 1 second timeout"),
                    ("A 1s delay separates the 0s from the 1s.", "A 1 second delay"),
                    ("Between 0s and 1s there is a 1s pause.", "Between 0s and 1s there is a 1 second pause"),
                    ("Just 1s later, the 0s are 1s.", "Just 1 second later, the 0s are 1s"),
                    ("In binary, 1s after 0s mark a rising edge.", "1s after 0s mark"), ("Stop at the 1s mark.", "1 second mark"),
                    ("Swap 1s for 0s.", "Swap 1s for 0s"), ("Does the row have more 1s than 0s?", "more 1s than 0s"),
                    ("Most people now own 4K TVs.", "4K TVs"), ("YouTube supports 8K videos now.", "8K videos"),
                    ("Apple sells 5K displays for designers.", "5K displays"), ("Security teams install 4K cameras.", "4K cameras"),
                    ("Use 2K textures for props.", "2K textures"), ("Upload 10K videos a day.", "10 thousand videos"),
                    ("We serve 10K streams.", "10 thousand streams"), ("We have 50K monitors.", "50 thousand monitors"),
                    ("r = 2.5 % (n - 1)", "five modulo (n minus 1)"), ("The phase is 7.5 % (len - 1).", "five modulo (len"),
                    ("val = 5.5 % (-k)", "five modulo (minus k)"), ("w = 1.5 % (abs(b))", "five modulo (abs"),
                    ("r = 2.5%(n-1)", "five modulo (n minus 1)"), ("The rate is 4.5% (base + margin).", "five percent (base plus"),
                    ("The total fee is 2.5% (1.5 + 1 for the card).", "five percent (1 point five"),
                    ("It rose 2.5% (from 1%).", "five percent (from 1 percent)"),
                    ("The repo has 10K lines of code and a small cache.", "10 thousand lines"),
                    ("We split the file into 10K chunks and cache each one.", "10 thousand chunks"),
                    ("Kafka keeps 1M partitions on disk.", "1 million partitions")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    for say in ("After 1s, all 0s become 1s.", "Within 1s the 0s turn to 1s.", "Retry after 1s if the 0s and 1s mismatch.",
                "Each pass over the 0s and 1s takes 1s.", "Hold the button for 1s to clear the 0s and 1s.",
                "Trailing zeros vanish after 1s.", "The zeros settle within 1s.", "Initialising a million zeros takes 1s.",
                "Memset writes zeros for 1s.", "Leading zeros are trimmed in under 1s.", "The job finishes in just 1s.",
                "The disk has 2M sectors.", "The OS splits memory into 4K pages."):
        got = gate([(say, say)])
        check(bool(got), f"{say!r} is left for the writer to spell", got)
    for say in ("Check tabs to compare.", "Check buttons to enable the feature."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to click")
    for say in ("Check boxes to verify them.", "Check links to make sure they work."):
        check(not v.viewer_clicks(say), f"{say!r} asks for no click")
    # the speech check: a counted "0s" or "1s" heard singular ("zero") is a word slip, not seconds lost; another digit
    # is still a number error. "modulo" written by whisper as it is said ("majulo", "medullo") is modulo
    for say, heard, ok_ in (("Flip the 0s to 1s.", "Flip the zero to one.", True),
                            ("Count the 0s and 1s.", "Count the zero and ones.", True),
                            ("Flip the 0s to 1s.", "Flip the zeros to twos.", False), ("Roll two 6s.", "Roll two fives.", False),
                            ("In the 80s, games boomed.", "In the nineties, games boomed.", False),
                            ("x = 7.5 % n", "X equals 7.5 Majulo N.", True), ("r = 2.5 % (n - 1)", "r equals 2.5 medullo, n minus 1.", True),
                            ("x = 7.5 % n", "X equals 7.5 percent N.", False), ("x = 7.5 % n", "X equals 7.5 module N.", False)):
        nums = sc.compare(sp.spoken(say), heard)[1]
        check(not nums if ok_ else bool(nums), f"{say!r} heard {heard!r} is {'no' if ok_ else 'a'} number error", nums)
    # a phrase `say` has only inside a longer word is timed where the voice says it whole: "point" in "Endpoint
    # returns 0.5" is the voiced "zero point five"; "1.5" in "1.5s" still maps through sayMap
    for say, phrase, voiced in (("Endpoint returns 0.5 now.", "point", "point five"), ("Wait 1.5s then go.", "1.5", "1 point five")):
        ln = {"id": "l", "voiceAt": 0.0, "voiceDur": 10.0, "start": 0, "end": 10, "dur": 10, "think": 0, "chapter": 0,
              "say": say, "spoken": sp.spoken(say), "sayMap": sp.say_map(say)}
        want = 10 * ln["spoken"].index(voiced) / len(ln["spoken"])
        check(abs(mt.Line(dict(ln)).said(phrase) - want) < 1e-6, f"manim: {phrase!r} in {say!r} is timed at {voiced!r}",
              mt.Line(dict(ln)).said(phrase))
        if have(exe="node"):
            tj = json.dumps({"total": 10, "chapters": [], "lines": [ln]})
            three = os.path.join(ROOT, "skills", "threejs-video", "assets", "template", "src", "kit", "time.js")
            theatre = os.path.join(ROOT, "skills", "theatrejs-video", "assets", "template", "src", "theatre", "timing.js")
            r = node(f"""globalThis.window = {{ TIMING: {tj} }};
const t = await import({json.dumps(three)}); const {{ timeline }} = await import({json.dumps(theatre)});
const T = timeline(window.TIMING), want = {want};
console.log(JSON.stringify([Math.abs(t.word('l', {json.dumps(phrase)}) - want) < 1e-6, Math.abs(T.word('l', {json.dumps(phrase)}) - want) < 1e-6]));""", tmp)
            check(r.stdout.strip() == "[true,true]", f"three.js and Theatre: {phrase!r} in {say!r} is timed at {voiced!r}",
                  r.stdout + r.stderr[-300:])
    # Codex on b81da12: "<<=" kept for the gate is not the power marker ("mask <<= bits" is no "mask to the power
    # bits"); a voice named in another language narrates in it when no lang is given (voice.py and the gate alike)
    for x, want in (("mask <<= bits", "mask <<= bits"), ("cout << x, then y <<= 2", "y <<= 2"), ("y <<= 2", "y shift left equals 2"),
                    ("x = 2 ** n", "2 to the power n")):
        check(sp.spoken(x) == want or want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    check([sp.voice_lang(x) for x in ("es-ES-ElviraNeural", "es_ES-davefx-medium", "ef_dora", "fr-CA-SylvieNeural",
                                      "zh-CN-XiaoxiaoNeural", "en-GB-SoniaNeural", "en_US-lessac-medium", "af_heart", None)]
          == ["es", "es", "es", "fr-fr", "cmn", None, None, None, None], "voice_lang reads the language from a voice's name")
    vo = open(os.path.join(S, "voice.py"), encoding="utf-8").read()
    check('meta.get("lang") or voice_lang(voice)' in vo, "voice.py narrates in the voice's language when no lang is given")
    lines_fr = [{"id": f"l{i}", "chapter": 0, "cap": c, "say": c, "show": f"event number {i}"}
                for i, c in enumerate(("Cliquez ici pour continuer.", "On regarde le tableau.", "Le pointeur avance."))]
    json.dump({"meta": {"title": "t", "chapters": ["Intro"], "voice": "fr-FR-DeniseNeural"}, "lines": lines_fr},
              open(pr.p("script.json"), "w"))
    check(any("nothing asks the viewer to click" in m for st_, m, _ in v.gate_script(pr).items if st_ == "FAIL"),
          "the gate reads a French voice's script as French ('Cliquez ici' asks for a click)")
    # Codex on f692bc3: "Hit Enter to continue" asks for a key like "Press Enter" does ("Hit escape velocity" is prose);
    # a formula on screen keeps its operators ("5 3 8" is not "5 + 3 = 8"); asynchronous is not synchronous
    for say in ("Hit Enter to continue.", "Hit space to continue.", "Hit the Enter key.", "Hit return to go back.",
                "Hit the space bar.", "Press the space bar to jump.", "Hit any key to start."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer to press a key")
    for say in ("Hit escape velocity and the rocket leaves.", "Hit return on investment first.", "The rocket hit space in 1957.",
                "Hit pause on the work for a second, and think."):
        check(not v.viewer_clicks(say), f"{say!r} is prose")
    okc = lambda cue, seen: q.cue_ok(q.caption_seen(cue, seen)[0])  # noqa: E731
    for cue, seen in (("5 + 3 = 8", "Then5+3=8"), ("9 - 4 = 5", "So 9-4=5 now"), ("4 × 3 = 12", "4 x 3 = 12"), ("n * 2", "n \uff0a 2"),
                      ("x-axis and the y-axis", "x axis and the y axis"), ("10 ÷ 2 = 5", "10 2 = 5"), ("Pick a node", "Pickanode"),
                      ("The graph is acyclic", "The graph is acyclic")):
        check(okc(cue, seen), f"{seen!r} on screen is the caption {cue!r}")
    check(sp.contradiction("The operation is synchronous", "The operation is asynchronous") == (["sync"], ["async"]),
          "a caption's 'synchronous' against the voice's 'asynchronous' is a contradiction")
    for e, h in (("The operation is synchronous after checking every input carefully",
                  "The operation is asynchronous after checking every input carefully"), ("Is the matrix symmetric?", "Is the matrix asymmetric?")):
        check(bool(sc.compare(e, h)[1]), f"{h!r} heard for {e!r} is an error")
    check(not sc.compare("It is a directed acyclic graph", "It is a directed a cyclic graph")[1]
          and not sc.compare("An async call returns at once", "An asynchronous call returns at once")[1],
          "'a cyclic' for 'acyclic' and 'asynchronous' for 'async' are the same words")
    # round 40 on 7eee582..f692bc3: a share before a bracket after an "=" elsewhere in the line; frames and allocations
    # are units of memory again; "the 1s later" in a sort; "At the 1s mark"; "after 1s" with a change of state; a range
    # of delays; a search for 1s; "Check links to detect cycles"; a 2K/5K plural; "two's complement"; voice_lang names
    for x, want in (("If n = 100, about 4.5% (roughly 5 people) drop out.", "4 point five percent (roughly"),
                    ("When lr = 0.01, the gap is 1.5% (validation minus train).", "1 point five percent (validation"),
                    ("APR = 4.5% (compounded monthly).", "4 point five percent (compounded"),
                    ("The error rate equals 0.5% (one in two hundred).", "zero point five percent (one"),
                    ("Accuracy rose to 92.5 % (up from 90).", "92 point five percent (up"),
                    ("The error rate is 2.5 % (n = 400).", "2 point five percent (n"),
                    ("x = 7.5 % (n - 1)", "7 point five modulo (n"), ("r = 2.5%(n-1)", "2 point five modulo (n"),
                    ("w = 1.5 % (abs(b))", "1 point five modulo (abs"), ("The phase is 7.5 % (len - 1)", "7 point five modulo (len"),
                    ("The rate is 4.5% (base + margin)", "4 point five percent (base"),
                    ("In the sorted array the zeros come first and the 1s later.", "the 1s later"),
                    ("The zeros go first, the 1s later.", "the 1s later"), ("At the 1s mark the bits flip.", "1 second mark"),
                    ("By the 1s mark the array is sorted.", "1 second mark"), ("Scan the grid for 1s.", "for 1s"),
                    ("Look for 1s in the mask.", "for 1s"), ("Fill in 1s along the diagonal.", "in 1s"),
                    ("After 0s come the 1s.", "After 0s"), ("All 1s come after 0s in the sorted array.", "after 0s"),
                    ("The 1s are sorted after 0s.", "after 0s"), ("The 1s timeout fires when 0s and 1s mismatch.", "1 second timeout"),
                    ("Wait 1s then flip the 0s to 1s.", "Wait 1 second"), ("Most people now own 4K TVs.", "4K TVs")):
        check(want in sp.spoken(x), f"spoken({x!r}) has {want!r}", sp.spoken(x))
    for say in ("Check links to detect cycles in the list.", "Check handles to prevent leaks.", "Check buttons to understand the flow."):
        check(not v.viewer_clicks(say), f"{say!r} is advice, not a click")
    for say in ("Check tabs to compare.", "Check buttons to enable the feature.", "Check checkboxes to agree to the terms."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks for a click")
    check(not sc.compare("Use 2s complement.", "Use two's complement.")[1] and sc.compare("Use 2s complement.", "Use two's complement.")[0] == 0,
          "'two's complement' heard for '2s complement' is the same words")
    check(not sc.compare("It is 5 modulo 3", "It is 5 majulo 3")[1] and not sc.compare(
          "The medulla wins: 5 modulo 3 is 2.", "The medulla wins: 5 majulo 3 is 2.")[0], "a word the line says is not folded to modulo")
    check(sp.voice_lang("my_new_voice") is None and sp.voice_lang("sr-Latn-RS-NicholasNeural") == "sr",
          "a voice name with no region in it says no language")
    vo = open(os.path.join(S, "voice.py"), encoding="utf-8").read()
    check('meta.get("lang") or voice_lang(getattr(a, "voice", None) or meta.get("voice"))' in vo,
          "voice.py times the lines in the voice's language too")
    # Codex on 80f92b1: a unit or a word of scope lost from a caption; swipe and pinch; a --lang the script gate never
    # read; read against write, up against down, activate against deactivate, encrypt against encode
    okc = lambda cue, seen: q.cue_ok(q.caption_seen(cue, seen)[0])  # noqa: E731
    for cue, seen in (("Some edges stay, all others go.", "Some edges stay, alul others go."), ("Wait 5 seconds", "Wait 5 secands"),
                      ("Process every node", "Process evry node"), ("Look it up in the table", "Look it up in the table")):
        check(okc(cue, seen), f"{seen!r} on screen is the caption {cue!r} (an OCR slip)")
    for say in ("Swipe left to continue.", "Pinch to zoom in.", "You can swipe through the cards.", "Try swiping up."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks the viewer for a gesture")
    check(not v.viewer_clicks("The user swipes left."), "'The user swipes left.' only describes")
    for e, h in (("Read the value before checking every item carefully", "Write the value before checking every item carefully"),
                 ("Move the pointer up after checking every node carefully", "Move the pointer down after checking every node carefully"),
                 ("Activate the cache after checking every input carefully", "Deactivate the cache after checking every input carefully"),
                 ("Encrypt the payload after checking every byte carefully", "Encode the payload after checking every byte carefully")):
        check(bool(sc.compare(e, h)[1]) and bool(sp.contradiction(e, h)), f"{h!r} for {e!r} fails the speech check and the script gate")
    check(sp.contradiction("Set up the heap", "Break down the heap") is None
          and sp.contradiction("Read the file and write the result", "Read the file, then write it") is None,
          "'set up' and 'break down' are no direction; a line with both read and write agrees")
    lp = os.path.join(tmp, "lang-override")
    os.makedirs(lp, exist_ok=True)
    json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": [{"id": "a", "chapter": 0, "cap": "x > 5", "say": "x > 5"}]},
              open(os.path.join(lp, "script.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", lp, "--lang", "es", "--only-timing"],
                       capture_output=True, text=True)
    check(r.returncode != 0 and "script gate" in (r.stderr + r.stdout),
          "voice.py --lang es on a script the gate read as English stops and asks for the language in script.json",
          (r.stderr + r.stdout)[-300:])
    # round 41 on f692bc3..80f92b1: a time after a search word or a finishing one; "After 1s the 0s move"; a fraction
    # or a signed change in a share's bracket; "an acyclic" for "a cyclic"; "2x" for "2×"; "C+" for "C++"; a hyphen
    # is no minus; sorting lines with "are before"; "1M allocations"; "each one's"
    for x, want in (("Accuracy = 87.5% (7/8 correct).", "percent (7 over 8"), ("Accuracy is 87.5 % (7/8).", "percent (7 over 8"),
                    ("Growth = 4.5 % (year over year).", "percent (year"), ("x = a + 7.5%(n-1)", "modulo (n minus"),
                    ("The phase is 7.5 % (len - 1)", "modulo (len minus"), ("y = 2.5 % (count - 1)", "modulo (count minus"),
                    ("The service makes 1M allocations per second.", "1 million allocations")):
        check(want in sp.spoken(x), f"spoken({x!r}) has {want!r}", sp.spoken(x))
    for cue, seen in (("A 2× speedup on the GPU.", "A 2x speedup on the GPU."), ("Use a 3×3 kernel here.", "Use a 3x3 kernel here."),
                      ("C++ is fast.", "C+ is fast."), ("Make a list", "Make alist"), ("a == b", "a = b")):
        check(okc(cue, seen), f"{seen!r} on screen is the caption {cue!r} (an OCR slip)")
    check(sp.contradiction("The graph is acyclic.", "The graph is a-cyclic.") is None, "'a-cyclic' respelt for the voice is acyclic")
    check(not sc.compare("Count the 1s; each one's index matters.", "Count the 1s; each one's index matters.")[2],
          "'each one's' in a line with a counted 1s is no plural")
    for say in ("Check checkboxes to delete the old rows.", "Check buttons to download."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks for a click")
    # French: describing a click is not asking for one; the imperative still is
    for say in ("L'utilisateur clique sur le bouton.", "Le lecteur appuie sur la touche."):
        check(not any("nothing asks the viewer to click" in m for m in gate([(say, say)], "fr")), f"{say!r} only describes")
    check(any("nothing asks the viewer to click" in m for m in gate([("Cliquez ici pour continuer.",) * 2], "fr")),
          "'Cliquez ici' asks the viewer to click")
    # round 42 on 80f92b1..d99240c: a range of times in the next clause; "% (hi - lo)" and "= 87.5% (top-1)" asked;
    # "x−y" read "x/y"; °C, µs and Patrick Hand's "all" as OCR reads them; searches ending "then return"; a control
    # tested, not clicked; the same language spelt two ways; "the 0s." heard "zero's"; "ay-cyclic"
    for cue, seen in (("The difference is x−y here.", "The difference is x-y here."), ("Heat it to 20°C first.", "Heat it to 20'C first."),
                      ("Heat it to 20°C first.", "Heat it to 20°c first."), ("It takes 5 µs per call.", "It takes 5 μs per call."),
                      ("All nodes are visited.", "Au nodes are visited."), ("Visit all neighbours first.", "Visit aul neighbours first."),
                      ("Wait 5 ms here.", "Wait 5 rns here."), ("Wait five seconds after.", "Wait five se conds after."),
                      ("Process every node now.", "Process cvery node now.")):
        check(okc(cue, seen), f"{seen!r} on screen is the caption {cue!r} (an OCR slip)")
    check(bool(v.viewer_clicks("Swipe the card away.")), "'Swipe the card away.' asks for a gesture")
    check(not sc.compare("Flip the 0s.", "Flip the zero's.")[2] and not sc.compare("The graph is ay-cyclic.", "The graph is acyclic.")[1],
          "'zero's' for a counted 0s at a clause end, and 'acyclic' for the voice's 'ay-cyclic', are heard right")
    for meta_lang, flag in (("fr", "fr-fr"), ("pt", "pt-br"), ("es", "ES")):
        json.dump({"meta": {"title": "t", "chapters": ["Intro"], "lang": meta_lang},
                   "lines": [{"id": "a", "chapter": 0, "cap": "x", "say": "x"}]}, open(os.path.join(lp, "script.json"), "w"))
        r = subprocess.run([sys.executable, os.path.join(S, "voice.py"), "--project", lp, "--lang", flag, "--only-timing"],
                           capture_output=True, text=True)
        check("script gate" not in (r.stderr + r.stdout), f"--lang {flag} over a script in {meta_lang!r} is the same language",
              (r.stderr + r.stdout)[-300:])
    # round 43 on d99240c..2cc4c1a: a state held "for 1s" after a search verb, and "then"/"until" with a real time,
    # are asked; a "%" left for the gate is still a sign beside the voice; "AI" is not "all"; a cue's own hyphens do
    # not stand in for its minus sign; a control's purpose with "on the"/"in a" is still a click; French "50 % (…)"
    for cap, say in (("r = 1.5 % (size).", "r = 1.5 (size)."), ("r = 7.5 % (hi - lo).", "r is 7.5 (hi minus lo).")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} keeps a sign voice {say!r} drops")
    check(sp.contradiction("r = 7.5 % (hi - lo).", "r = 7.5 modulo (hi minus lo).") is None, "a left '%' agrees with 'modulo'")
    check(okc("Compute x−y with a well-known trick.", "Compute x-y with a well-known trick."), "'x-y' on screen is OCR's 'x−y'")
    for say in ("Check checkboxes to turn on the features you want.", "Check buttons to open in a new tab.", "Check toggles to show still frames."):
        check(bool(v.viewer_clicks(say)), f"{say!r} asks for a click")
    # round 44 on 2cc4c1a..4b4945d: a mapping verb counts only with the digits as its object; what is searched is a
    # container of digits, so a verb in its place ("the bit persists") gives "for" to that verb; "then"/"until" after the
    # digit; only the "%" spoken() left is settled; code "%" in another language; "Al" for "AI"
    check(bool(sp.contradiction("x = 7.5 % (n - 1). Then r = 1.5 % (size).", "x is 7.5 percent of n minus 1. Then r is 1.5 percent of size.")),
          "a '%' spoken() read as modulo keeps that reading beside a left one")
    check(sp.contradiction("r = 7.5 % (hi - lo).", "r = 7.5 mod (hi minus lo).") is None, "'mod' is the left '%' too")
    check(okc("All nodes are visited.", "Al nodes are visited."), "'Al' for the cue's 'All' is OCR's slip")
    # round 45 on 735ae8b: "then" excuses only a container that ends the clause; "until" only the end or a found digit;
    # a step before the digit is read too; a state word is no part of what is searched; code "%" with digits abroad;
    # "mod" after the same number; "All" counted
    # the simple rule (Prax, 18 Oct, after round 45): a "0s" or "1s" in a line about bits is asked unless it is joined to
    # the other digit; the writer says "ones" or "1 second". Lines rounds 32 to 45 tried to read by their words:
    # Codex on d921008: a word of order, place or direction lost from a caption says something else
    check(okc("Move the pointer left.", "Move the pointer Ieft."), "'Ieft' for 'left' is OCR's slip")
    check(sp.contradiction("r = 1.5 % (size). Then take k mod 3.", "r is 1.5 percent of size. Then take k mod 3.") is None,
          "a 'mod' after another number leaves the '%' a share")
    check(okc("Train ALL models.", "Train AL models.") and okc("Train all models today.", "Train al1 models today."),
          "'AL' for 'ALL' and 'al1' for 'all' are OCR's slips")
    # a diagram's label inside the lower part of a wide frame, above the caption band, does not stand in for its caption
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf")
                 if os.path.isfile(f)), None)
    if not have(exe="ffmpeg"):
        return skip("the low label film needs ffmpeg")
    if not font:
        return skip("the low label film needs the DejaVu Sans font", optional=True)
    caps3 = ["We halve the range each step.", "Binary search.", "Then we compare the middle item."]
    lines3 = [{"id": i, "cap": c, "voiceAt": 3.0 * n + 0.3, "voiceDur": 2.4, "end": 3.0 * n + 3.0}
              for n, (i, c) in enumerate(zip("abc", caps3))]
    tm3 = {"width": 1280, "height": 720, "total": 9.0, "lines": lines3}
    for y in (420, 490):
        d = os.path.join(tmp, f"low{y}")
        os.makedirs(os.path.join(d, "build"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf",
                        f"drawtext=fontfile={font}:text='Binary search':x=400:y={y}:fontsize=48:fontcolor=white:enable='between(t,3,6)'",
                        "-pix_fmt", "yuv420p", os.path.join(d, "build", "silent.mp4")], check=True)
        json.dump(dict(tm3, lines=[dict(ln, cap=c) for ln, c in zip(lines3, [caps3[0], " ", caps3[2]])]),
                  open(os.path.join(d, "timing.json"), "w"))
        r3 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", d, "--burn", "build/silent.mp4"],
                            capture_output=True, text=True)
        rows = q.captions_on_screen(os.path.join(d, "build", "silent-captioned.mp4"), tm3) if r3.returncode == 0 else []
        check(len(rows) == 3 and [r["ok"] for r in rows] == [True, False, True],
              f"a label at y={y} of 720 does not stand in for the missing caption", json.dumps(rows)[:400] + r3.stderr[-200:])
    # Codex on d921008: a title that stays put in the caption band is a label even when the next cue says its words,
    # so it does not stand in for a missing "Binary search." caption
    d = os.path.join(tmp, "stay")
    os.makedirs(os.path.join(d, "build"))
    capsT = ["Binary search.", "Binary search halves the range.", "Then compare the middle."]
    tmT = {"width": 1280, "height": 720, "total": 9.0,
           "lines": [{"id": i, "cap": c, "voiceAt": 3.0 * n + 0.3, "voiceDur": 2.4, "end": 3.0 * n + 3.0}
                     for n, (i, c) in enumerate(zip("abc", capsT))]}
    for name, shown, want in (("gone", [None] + capsT[1:], [False, True, True]), ("all", capsT, [True, True, True])):
        draw = [f"drawtext=fontfile={font}:text='Binary search':x=100:y=590:fontsize=40:fontcolor=white"] + [
            f"drawtext=fontfile={font}:text='{c}':x=300:y=650:fontsize=40:fontcolor=white:enable='between(t,{3 * n},{3 * n + 3})'"
            for n, c in enumerate(shown) if c]
        f = os.path.join(d, "build", f"{name}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf",
                        ",".join(draw), "-pix_fmt", "yuv420p", f], check=True)
        rows = q.captions_on_screen(f, tmT)
        check([r["ok"] for r in rows] == want, f"a title that stays put ({name}) is read as a label", json.dumps(rows)[:400])
    # Codex on 48bd9aa: a short cue (0.6 s) whose caption turns up only for its last read is read mid-cue too
    d = os.path.join(tmp, "shortcue")
    os.makedirs(os.path.join(d, "build"))
    capsS = ["Binary search halves it.", "Then compare the middle."]
    linesS = [{"id": "a", "cap": capsS[0], "voiceAt": 3.0, "voiceDur": 0.6, "end": 3.6},
              {"id": "b", "cap": capsS[1], "voiceAt": 5.0, "voiceDur": 0.6, "end": 5.6}]
    tmS = {"width": 1280, "height": 720, "total": 7.0, "lines": linesS}
    draw = ",".join(f"drawtext=fontfile={font}:text='{c}':x=300:y=630:fontsize=44:fontcolor=white:enable='between(t,{a},{b})'"
                    for c, a, b in ((capsS[0], 3.45, 3.6), (capsS[1], 5.0, 5.6)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=7:r=30", "-vf", draw,
                    "-pix_fmt", "yuv420p", os.path.join(d, "build", "short.mp4")], check=True)
    rows = q.captions_on_screen(os.path.join(d, "build", "short.mp4"), tmS)
    check([r["ok"] for r in rows] == [False, True], "a 0.6 s cue whose caption shows only at its end fails; one shown throughout passes",
          json.dumps(rows)[:400])
    # bounded review of 54a99fe: the second look after a missed read must not let a late caption pass (the mid and
    # soon reads look again earlier, the end reads later)
    d = os.path.join(tmp, "late")
    os.makedirs(os.path.join(d, "build"))
    casesL = [("Binary search halves it.", 1.0, 1.6, 0.36), ("Then compare the middle.", 3.0, 3.8, 0.45),
              ("Each flight has a price.", 5.0, 6.2, 0.55), ("The cheapest path wins here.", 7.5, 9.5, 0.0)]
    tmL = {"width": 1280, "height": 720, "total": 10.0,
           "lines": [{"id": f"l{n}", "cap": c, "voiceAt": a, "voiceDur": e - a, "end": e} for n, (c, a, e, _) in enumerate(casesL)]}
    cuesL = list(load("captions").cues(tmL))
    draw = ",".join(f"drawtext=fontfile={font}:text='{c}':x=250:y=630:fontsize=44:fontcolor=white:enable='between(t,{a + late:.3f},{b:.3f})'"
                    for (a, b, c), (_, _, _, late) in zip(cuesL, casesL))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=10:r=30", "-vf", draw,
                    "-pix_fmt", "yuv420p", os.path.join(d, "build", "late.mp4")], check=True)
    rows = q.captions_on_screen(os.path.join(d, "build", "late.mp4"), tmL, duration=10.0)
    check([r["ok"] for r in rows] == [False, False, False, True],
          "a caption that turns up 0.36 to 0.55 s into its cue fails even with the second look; one shown throughout passes",
          json.dumps(rows)[:400])
    # Codex on 5d0dbbb: a question line's caption on its question card (mid-frame, the GSAP kit hides the bottom one)
    # is its caption; any other line's words mid-frame are not
    d = os.path.join(tmp, "qcard")
    os.makedirs(os.path.join(d, "build"))
    capsQ = ["Is there something simpler to count?", "Then we compare the middle."]
    linesQ = [{"id": "q1", "cap": capsQ[0], "voiceAt": 1.0, "voiceDur": 2.0, "think": 1.0, "end": 4.0},
              {"id": "b", "cap": capsQ[1], "voiceAt": 4.5, "voiceDur": 2.0, "end": 7.0}]
    tmQ = {"width": 1280, "height": 720, "total": 7.5, "lines": linesQ}
    draw = ",".join(f"drawtext=fontfile={font}:text='{c}':x=200:y=330:fontsize=44:fontcolor=white:enable='between(t,{a},{b})'"
                    for c, a, b in ((capsQ[0], 0.8, 4.0), (capsQ[1], 4.4, 7.0)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=7.5:r=30", "-vf", draw,
                    "-pix_fmt", "yuv420p", os.path.join(d, "build", "q.mp4")], check=True)
    rows = q.captions_on_screen(os.path.join(d, "build", "q.mp4"), tmQ)
    check([r["ok"] for r in rows] == [True, False], "a question card's text counts for its line; other words mid-frame do not",
          json.dumps(rows)[:400])
    # Codex on 7eee582: a long caption split into two cues, drawn whole for its whole line (motion's buildCaptions,
    # handdrawn's captionBand), is the caption at both cues, not a scene label that stays put
    d = os.path.join(tmp, "splitcap")
    os.makedirs(os.path.join(d, "build"))
    capL = "The pointer walks the sorted array from the left, and the other one walks it from the right side until they meet."
    rowsL = ("The pointer walks the sorted array from the left, and the other one", "walks it from the right side until they meet.")
    tmL = {"width": 1280, "height": 720, "total": 7.5, "lines": [{"id": "a", "cap": capL, "voiceAt": 0.5, "voiceDur": 6.0, "end": 7.0}]}
    draw = ",".join(f"drawtext=fontfile={font}:text='{c}':x=120:y={y}:fontsize=30:fontcolor=white:enable='between(t,0.4,7.0)'"
                    for c, y in zip(rowsL, (600, 640)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=7.5:r=30", "-vf", draw,
                    "-pix_fmt", "yuv420p", os.path.join(d, "build", "l.mp4")], check=True)
    rows = q.captions_on_screen(os.path.join(d, "build", "l.mp4"), tmL)
    check(len(rows) == 2 and all(r["ok"] for r in rows), "a split caption drawn whole for its line passes at both cues",
          json.dumps(rows)[:400])


def test_round31(tmp):
    print("review round 31")
    if not have("numpy"):
        return skip("review round 31 loads qa.py, which needs numpy")
    sp, q, sc, v = load("spoken"), load("qa"), load("speechcheck"), load("vstate")
    v, pr = make_project(tmp, "r31")

    def gate(pairs):
        pad = [("We look at the array.",) * 2, ("The pointer moves right.",) * 2, ("Each step halves the range.",) * 2,
               ("The loop ends there.",) * 2, ("Then we return the answer.",) * 2, ("That is the whole idea.",) * 2,
               ("Try it on a small case.",) * 2, ("It works every time.",) * 2]
        lines = [{"id": f"l{i}", "chapter": 0, "cap": c, "say": s, "show": f"event number {i}"}
                 for i, (c, s) in enumerate(list(pairs) + pad)]
        json.dump({"meta": {"title": "t", "chapters": ["Intro"]}, "lines": lines}, open(pr.p("script.json"), "w"))
        return [m for st, m, _ in v.gate_script(pr).items if st == "FAIL"]
    # "unless" against "only if" with the same action is the opposite rule; the action turned round is the same one
    for cap, say in (("Skip it unless it changed.", "Skip it only if it changed."),
                     ("Recompute only if the input changed.", "Recompute unless the input changed."),
                     ("Free the block unless it is still in use.", "Free the block only when it is still in use.")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    # "and later" after a version is a bound, "and later remove it" a step
    check(bool(sc.compare("Python 3.8 and later is supported.", "Python 3.8 and earlier is supported.")[1]),
          "'3.8 and later' heard as '3.8 and earlier' is a number error")
    for cap, say in (("Python 3.8 and later is supported.", "Python three point eight and earlier is supported."),
                     ("Python 3.8 and later.", "Python three point eight."),
                     ("Use 100+ samples per class.", "Use a hundred samples per class."),
                     ("It needs 16+ GB of RAM.", "It needs sixteen gigabytes of RAM.")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    for cap, say in (("Versions 3.8 and later work.", "Versions three point eight and newer work."),
                     ("Values of 5 and more are kept.", "Values of five or more are kept."),
                     ("Insert 5, then remove it.", "Insert five and later remove it.")):
        check(not sp.contradiction(cap, say), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say)))
    check(sp._bounded("Python 3.8 and later is supported.") and sp._bounded("Use 100+ samples per class."),
          "'3.8 and later' and '100+ samples' are bounds a caption must keep")
    # a short unit before an operator is said in full; a unit range is not a subtraction
    for x, want in (("Total: 2 h + 30 min.", "2 hours plus 30 minutes"), ("Run it for 2 h * 3 days.", "2 hours times 3 days"),
                    ("Distance 5 mi / 2 h.", "5 miles"), ("The tree has 2 h - 1 nodes.", "2 h minus 1")):
        check(want in sp.spoken(x), f"spoken({x!r}) says {want!r}", sp.spoken(x))
    check("minus" not in sp.spoken("Typical latency is 5 ms - 10 ms."), "a unit range is not read as a minus",
          sp.spoken("Typical latency is 5 ms - 10 ms."))
    # Japanese こんな/みんな + い is not a 'not'
    check(not sc.compare("こんないい方法があります。", "こんな良い方法があります。", "ja")[1]
          and not sp.contradiction("こんないい方法です。", "こんないい方法です。", "ja"),
          "こんないい (such a good) is not a Japanese 'not'")
    # minors: Euler's e, a colon after an amount, same-direction bounds only after "<number> and", a lost decimal word
    check(not sp.contradiction("The expected count is 2e − 1.", "The expected count is two e minus one."),
          "'2e − 1' said 'two e minus one' agrees")
    check(not sp.contradiction("Retry after 5 s: give up after 5 min.", "Retry after five seconds, give up after five minutes."),
          "a colon after an amount ends its clause")
    for say, heard in (("Stop after 5 steps", "Stop over 5 steps"), ("Insert before index 3", "Insert below index 3")):
        check(bool(sc.compare(say, heard)[1]), f"{say!r} heard as {heard!r} is an error")
    check(bool(sc.compare("Usa dos coma cinco y tres.", "Usa 2, 5 y 3.", "es")[1])
          and not sc.compare("Usa dos coma cinco y tres.", "Usa 2,5 y 3.", "es")[1],
          "'dos coma cinco' heard '2, 5' is two numbers; heard '2,5' it is the decimal")
    check(sp.contradiction("不过它很快。", "但是它很快。", "zh") is None and sp.contradiction("在未来的版本中。", "在将来的版本中。", "zh") is None,
          "不过 (but) and 未来 (future) are not a Chinese 'not'")
    check(sp.contradiction("Wait 5 s (not 5 min).", "Wait five minutes, not five seconds.") == (["5 minutes (not)"], ["5 seconds (not)"]),
          "a unit swap names each side's own unit", str(sp.contradiction("Wait 5 s (not 5 min).", "Wait five minutes, not five seconds.")))
    check(sp.spoken("The answer is n! That is huge.").startswith("The answer is n factorial."),
          "a factorial before a new sentence keeps its full stop", sp.spoken("The answer is n! That is huge."))
    # Codex on 6a925a0: algorithm words OCR could not have slipped on, a range, breadth against depth, one-word labels,
    # scale suffixes, O(N) in an all-caps caption, N!, short dates
    for cue, seen in (("The list is sorted", "The Iist is sorted"), ("It has seven nodes", "It has seyen nodes"),
                      ("Use n", "USE N"), ("Set n to 5", "SET N TO 5"), ("Wait 5 mins", "Wait 5mins")):
        check(q.cue_ok(q.caption_seen(cue, seen)[0]), f"caption {seen!r} for the cue {cue!r} passes", str(q.caption_seen(cue, seen)))
    check(sp.spoken("Use indices 3-5 after checking every item") == "Use indices 3 to 5 after checking every item"
          and bool(gate([("Use 3-1 split.", "Use 3-1 split.")])), "3-5 is said '3 to 5'; '3-1' is flagged for the writer",
          sp.spoken("Use indices 3-5 after checking every item"))
    check(bool(sp.contradiction("Search breadth first after checking every node", "Search depth first after checking every node"))
          and "dfs" in sp.opposite_words("bfs"), "breadth first against depth first contradicts")
    check("N factorial" in sp.spoken("N! grows faster than any polynomial") and "B!" in sp.spoken("Pick option B!"),
          "N! is a factorial; 'option B!' is an exclamation", sp.spoken("Pick option B!"))
    check(sp.spoken("The deadline is 1/3.") == "The deadline is 1/3." and "over" in sp.spoken("Take 1/3 of the cake."),
          "a short date is left for the gate, a fraction is said", sp.spoken("The deadline is 1/3."))
    hint = json.load(open(os.path.join(ROOT, "skills", "motion-video", "tool.json")))["hints"]["script"]
    check("show" in hint, "motion-video's script hint asks for each line's show")
    secs = ["Topic", "Audience", "Picture first", "Format", "Persistent subject", "Style", "Facts", "Output"]

    def brief(idea):
        pathlib.Path(pr.p("brief.md")).write_text("".join(f"## {x}\n{x} with enough words to count as written.\n\n" for x in secs)
                                                  + f"## One idea\n{idea}\n")
        return v.gate_brief(pr)
    for idea in ("Queues are FIFO. stacks are LIFO. heaps pick the minimum. tries share prefixes.",
                 "`Queues` are FIFO. `Stacks` are LIFO. `Heaps` pick the min."):
        check(failed(brief(idea), "'One idea' is one idea"), f"One idea {idea!r} is more than one idea")
    check(not failed(brief("Meet at 9 a.m. and a queue serves people in the order they came."), "'One idea' is one idea"),
          "'9 a.m.' does not end a sentence")
    # Codex on 870ea76: only an environment's speech limit waives the listening; a broken clips record is stale, not a crash
    v2, vp = voiced_project(tmp, "r31-voice", ["The bias is -0.5.", "Items 2 to 7."])
    vp.s["limits"] = [{"what": "chose not to run whisper", "tried": ["a", "b"], "kind": "speech", "env": False}]
    vp.save()
    check(failed(v2.gate_voice(vp), "every line was listened to"), "a speech limit recorded with --not-env does not waive the speech check")
    vp.s["limits"][0]["env"] = True
    vp.save()
    g = v2.gate_voice(vp)
    check(not failed(g, "every line was listened to") and any(st == "WARN" and "not listened" in m for st, m, _ in g.items),
          "an environment's speech limit turns the speech check into a warning")
    json.dump({"clips": ["l0", "l1"], "narration": "x"}, open(vp.p("voice", "narration.json"), "w"))
    check(failed(v2.gate_voice(vp), "narration.wav was made from the current clips"),
          "a clips record that is a list fails the voice gate instead of crashing it")
    # a scene's words shown only during a cue, above the caption band, do not stand in for its caption
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf")
                 if os.path.isfile(f)), None)
    if not have(exe="ffmpeg"):
        return skip("the cue-local label film needs ffmpeg")
    if not font:
        return skip("the cue-local label film needs the DejaVu Sans font", optional=True)
    caps3 = ["We halve the range each step.", "Binary search.", "Then we compare the middle item."]
    lines3 = [{"id": i, "cap": c, "voiceAt": 3.0 * n + 0.3, "voiceDur": 2.4, "end": 3.0 * n + 3.0}
              for n, (i, c) in enumerate(zip("abc", caps3))]
    tm3 = {"width": 1280, "height": 720, "total": 9.0, "lines": lines3}
    d = os.path.join(tmp, "local")
    os.makedirs(os.path.join(d, "build"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf",
                    f"drawtext=fontfile={font}:text='Binary search':x=400:y=300:fontsize=48:fontcolor=white:enable='between(t,3,6)'",
                    "-pix_fmt", "yuv420p", os.path.join(d, "build", "silent.mp4")], check=True)
    json.dump(dict(tm3, lines=[dict(ln, cap=c) for ln, c in zip(lines3, [caps3[0], " ", caps3[2]])]),
              open(os.path.join(d, "timing.json"), "w"))
    r3 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", d, "--burn", "build/silent.mp4"],
                        capture_output=True, text=True)
    rows = q.captions_on_screen(os.path.join(d, "build", "silent-captioned.mp4"), tm3) if r3.returncode == 0 else []
    check(len(rows) == 3 and [r["ok"] for r in rows] == [True, False, True],
          "a diagram's 'Binary search' shown only during that cue does not stand in for its missing caption",
          json.dumps(rows)[:400] + r3.stderr[-200:])


def test_round29(tmp):
    print("review round 29")
    if not have("numpy"):
        return skip("review round 29 loads qa.py, which needs numpy")
    sp, q = load("spoken"), load("qa")
    # units pair up in order on screen: both units there, each on the other number, is a swap
    # odd against even
    for cap, say in (("Keep the odd numbers", "Keep the even numbers"), ("n is odd", "n is even"),
                     ("Skip even indices", "Skip odd indices")):
        check(bool(sp.contradiction(cap, say)), f"caption {cap!r} contradicts voice {say!r}")
    for cap, say in (("Even if it fails, retry", "If it fails, retry anyway"), ("It is even faster", "It is faster still"),
                     ("Not even once", "Never"), ("The odd one out", "The odd one out"), ("Even so, it works", "Still, it works")):
        check(not sp.contradiction(cap, say), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say)))
    # a lone small letter with "!" is a factorial only in a sum or when the sentence goes on
    # round 29: comma pairs and "uno" in other languages, bounds after a number, units by their words, a second 'not'
    for cap, say, lang in (("x en [0,1]", "x entre cero y uno", "es"), ("x dans [0,1]", "x entre zéro et un", "fr"),
                           ("El punto (3,5)", "El punto tres, cinco", "es"), ("f(1,2)", "f de uno y dos", "es"),
                           ("Los nodos 1,2 y 3", "Los nodos uno, dos y tres", "es"), ("A = (1,0)", "A es uno, cero", "es"),
                           ("Vale 3,1", "Vale tres coma uno", "es"), ("Vale 0,1", "Vale cero coma una", "es"),
                           ("Vale 2,1", "Vaut deux virgule un", "fr"), ("Vale 2,1", "Vale dois vírgula um", "pt"),
                           ("Vale 3,15", "Vale tres coma uno cinco", "es"),
                           ("The array is unsorted", "The array is out of order", None),
                           ("Invalid index", "The index is out of range", None),
                           ("Retry after 5 s, give up after 5 min", "Give up after five minutes, retry after five seconds", None),
                           ("5 seconds per epoch, 5 minutes total", "The whole run takes five minutes, and each epoch five seconds", None),
                           ("Move up 3 and over 2", "Go up three, then over two", None),
                           ("Count to 10 and down to 0", "Count to ten, then down to zero", None),
                           ("Age 18 or older", "Age eighteen and over", None), ("Ages 18+", "Ages eighteen and up", None),
                           ("Charge: −", "The charge is negative", None), ("Press − to zoom out", "Press minus to zoom out", None),
                           ("10 − 3", "ten minus three", None), ("x = 3 - 1", "x is three minus one", None),
                           ("Divide by n", "Multiply by one over n", None), ("Divide by A", "Multiply by A inverse", None),
                           ("Count points inside the circle",
                            "Points outside the circle are thrown away; we count the ones inside", None)):
        c = sp.contradiction(cap, say, lang)
        check(not c, f"caption {cap!r} agrees with voice {say!r} ({lang})", str(c))
    for cap, say, lang in (("Vale 3,5", "Vale tres coma seis", "es"), ("The array is unsorted", "The array is in order", None),
                           ("Invalid index", "The index is within bounds", None),
                           ("That step is unnecessary", "That step is extra important", None),
                           ("Not valid and not safe", "Not valid but safe", None),
                           ("Do not add it, do not remove it", "Do not add it; remove it", None),
                           ("The loss doesn't drop and doesn't rise", "The loss doesn't drop; it rises", None),
                           ("Wait 5 seconds, then 5 minutes", "Wait 5 minutes, then 5 seconds", None),
                           ("Age 18 or older", "Age eighteen or younger", None), ("Multiply by 2", "Divide by 2", None),
                           ("Visit the parent before the child", "Visit the parent after the child", None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    check(sp.numbers("Tengo dos y un perro", "es") == [{2}], "an article before a noun is not the number one", str(sp.numbers("Tengo dos y un perro", "es")))
    try:
        sp.numbers("point point out of 1.000.000 B before")
        check(True, "a number with two dots before a scale letter does not crash numbers()")
    except ValueError as e:
        check(False, "a number with two dots before a scale letter does not crash numbers()", str(e))
    sc_ = load("speechcheck")
    for say, heard, lang in (("Set up three servers.", "Setup three servers.", None), ("Look up the five nodes.", "Look at the five nodes.", None),
                             ("We get 100 Mbps.", "We get 100 megabits per second.", None), ("Speed is 60 mph.", "Speed is 60 miles per hour.", None),
                             ("A 6 ft wall.", "A six foot wall.", None), ("It is 12 inches.", "It is 12 in.", None),
                             ("It weighs 5 kg.", "It weighs 5 kilos.", None), ("A 16 GB card.", "A 16 gig card.", None),
                             ("Wait 3 hours.", "Wait 3 hour.", None), ("a and b", "a in b", None), ("A pair of pointers.", "A pear of pointers.", None),
                             ("Unlock it.", "Un lock it.", None), ("Go up 3 and over 2.", "Go up 3 over 2.", None),
                             ("Vale tres coma ciento cuarenta y uno.", "Vale 3,141.", "es"), ("Vale cero coma cero cero uno.", "Vale 0,001.", "es")):
        nums = sc_.compare(sp.spoken(say, lang), heard, lang)[1]
        check(not nums, f"{say!r} heard as {heard!r} is no number error", str(nums))
    for say, heard, lang in (("Keep up to five items.", "Keep five items.", None), ("Wait 5 seconds.", "Wait 5 minutes.", None),
                             ("a and b", "a or b", None), ("Scores of ninety and above pass.", "Scores of 90 pass.", None),
                             ("Five or more retries.", "Five more retries.", None), ("Age 18 or older.", "Age 18.", None),
                             ("Vale tres coma ciento cuarenta y uno.", "Vale 3,142.", "es")):
        nums = sc_.compare(sp.spoken(say, lang), heard, lang)[1]
        check(bool(nums), f"{say!r} heard as {heard!r} is a number error")
    for cue, seen in (("O(1) lookup", "0(1) lookup"), ("Keep at most 5 items", "Keep at rnost 5 items"),
                      ("No more than 5", "No rnore than 5"), ("x vs y", "x VS y"), ("Use a hash map", "Why not? Use a hash map"),
                      ("It stops when one item is left.", "Itstopswhenoneitemisleft")):
        sh, miss = q.caption_seen(cue, seen)
        check(q.cue_ok(sh), f"caption {cue!r} read as {seen!r} passes", str(miss))
    for cue, seen in (("Keep at most 5 items", "Keep 5 items"), ("It is not valid", "Itisvalid")):
        sh, miss = q.caption_seen(cue, seen)
    for t, want in (("Choose option b! Then continue.", "Choose option b! Then continue."), ("Press a!", "Press a!"),
                    ("So n! grows fast.", "So n factorial grows fast."), ("Compute n!", "Compute n factorial"),
                    ("x = k!", "x equals k factorial"), ("There are n! ways.", "There are n factorial ways."),
                    ("Wait 5 s.", "Wait 5 seconds."), ("Wait 1 s.", "Wait 1 second."), ("It takes 30 min.", "It takes 30 minutes."),
                    ("Drive 2 mi.", "Drive 2 miles."), ("A 1 ft gap", "A 1 foot gap"), ("It took 4 hrs.", "It took 4 hours."),
                    ("10ms", "10 milliseconds"), ("A 5s timeout", "A 5 second timeout"), ("The 80s", "The 80s"),
                    ("3 min, 5 max", "3 min, 5 max"), ("Press − to zoom out", "Press minus to zoom out")):
        check(sp.spoken(t) == want, f"{t!r} is read {want!r}", sp.spoken(t))


def test_round28(tmp):
    print("review round 28")
    sp, sc_ = load("spoken"), load("speechcheck")
    for cap, say, lang in (("Scores 90 and above pass", "Scores of at least ninety pass", None),
                           ("Values 0 and below are dropped", "Values of at most zero are dropped", None),
                           ("k ≥ 3", "k is three and up", None), ("3 out of 4 tests pass", "Three tests out of four pass", None),
                           ("Pick 2 of the 10 cards", "Pick two cards out of ten", None),
                           ("Layer 1: 64 units", "The first layer has sixty four units", None),
                           ("Not a palindrome", "It's not a palindrome, since the ends don't match", None),
                           ("No swaps: already sorted", "No swaps, it's already sorted, and we don't need another pass", None),
                           ("Brute force is inefficient", "Brute force is slow", None),
                           ("Index 5 is invalid", "Index five is out of bounds", None),
                           ("Error ±5", "Error plus minus five", None), ("p = 0.5", "p is nought point five", None),
                           ("p = 0.05", "p is nought point nought five", None), ("p = 0.5", "p is oh point five", None),
                           ("Start at the start index", "We begin at the start index", None),
                           ("Stop when i reaches n", "We stop once i reaches n", None),
                           ("A 6-minute film is 10,800 frames.", "A six minute film is ten thousand eight hundred frames.", None)):
        c = sp.contradiction(cap, say, lang)
        check(not c, f"caption {cap!r} agrees with voice {say!r}", str(c))
    for cap, say, lang in (("Tasa de aprendizaje 0.001", "Tasa de aprendizaje de 1", "es"),
                           ("Hay 1.000.000 filas", "Hay mil filas", "es"), ("Ci sono 1.000.000 righe", "Ci sono mille righe", "it"),
                           ("Visit 2 nodes", "Visit a node twice", None), ("Store 2 values", "Store a double value", None),
                           ("Multiply the value by two after checking every item", "Divide the value by two after checking every item", None),
                           ("Start the timer after every step", "Stop the timer after every step", None),
                           ("Between 3 and 5 nodes", "More than five nodes", None),
                           ("Visit the parent before the child", "Visit the parent after the child", None),
                           ("Keep it inside the loop", "Keep it outside the loop", None),
                           ("Wait 5 seconds, then 5 minutes", "Wait 5 minutes, then 5 seconds", None),
                           ("Give the client 2 nodes and the server 3 nodes", "Give the client 3 nodes and the server 2 nodes", None),
                           ("Require A and B", "Require A or B", None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    for cap, say, lang in (("The sign is + or −", "Either a plus or a minus.", None), ("18 años o más", "Dieciocho años o más.", "es"),
                           ("5 nodos o menos", "Como máximo cinco nodos.", "es"),
                           ("Tasa 0,001", "Tasa de cero coma cero cero uno.", "es"), ("A 100 Mbps link", "A one hundred megabit link.", None)):
        check(not sp.contradiction(cap, say, lang), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say, lang)))
    for cap, say, lang in (("Tiene 18 años o más", "Tiene dieciocho años.", "es"), ("5 nodos o menos", "5 nodos o más.", "es"),
                           ("Tasa 0,002", "Tasa de cero coma cero cero uno.", "es"), ("Error ±5", "Error minus five.", None),
                           ("A 100 Mbps link", "A one hundred megabyte link.", None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    # Codex on ab06f94 and 60321f8: strict against inclusive, a fraction turned round, Hindi, if/unless, fail, every/some
    hi5 = "सूची में सभी मान जांचने के बाद पांच सक्रिय नोड हैं"
    for cap, say, lang in (("Keep values greater than five after checking every input", "Keep values at least five after checking every input", None),
                           ("x > 5", "x is at least five", None), ("Take 2/3 of all nodes", "Take 3/2 of all nodes", None),
                           ("2 out of 3", "3 out of 2", None), (hi5, hi5.replace("पांच", "छह"), "hi"),
                           ("यह मान सही नहीं है", "यह मान सही है", "hi"),
                           ("Return the value if the key is found", "Return the value unless the key is found", None),
                           ("The search succeeds", "The search fails", None), ("Process every node", "Process some node", None)):
        check(bool(sp.contradiction(cap, say, lang)), f"caption {cap!r} contradicts voice {say!r} ({lang})")
    for cap, say, lang in (("x ≥ 5", "x is greater than or equal to five", None), ("Scores 90 and above pass", "Scores of at least ninety pass", None),
                           ("2/3 of the nodes", "two over three of the nodes", None), (hi5, hi5.replace("पांच", "5"), "hi"),
                           ("५ नोड", "पाँच नोड", "hi"), ("Return it unless found", "Return it if not found", None),
                           ("Visit all nodes", "Visit every node", None)):
        check(not sp.contradiction(cap, say, lang), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say, lang)))
    for said, heard, lang in (("Return the value if the key is found.", "Return the value unless the key is found.", None),
                              ("The search succeeds.", "The search fails.", None), ("Process every node.", "Process some node.", None),
                              (hi5, hi5.replace("पांच", "छह"), "hi")):
        check(bool(sc_.compare(said, heard, lang)[1]), f"{heard!r} for {said!r} is an error")
    check(sp.numbers("दो सौ पचास नोड", "hi") == [{250}] and sp.numbers("तीन हज़ार", "hi") == [{3000}],
          "Hindi numbers in words are read ('दो सौ पचास' is 250)", str(sp.numbers("दो सौ पचास नोड", "hi")))
    check(sp.numbers("tres coma veinticinco", "es") == [{3.25}] and sp.numbers("trois virgule cinq", "fr") == [{3.5}],
          "a decimal said in words in another language ('tres coma veinticinco') is read", str(sp.numbers("tres coma veinticinco", "es")))
    for cap, say in (("Wait 5 minutes after 5 seconds of idle", "After 5 seconds of idle, wait 5 minutes"),
                     ("Before we sort, check the size", "Check the size before we sort"),
                     ("Give the client 2 nodes", "The client gets two nodes")):
        check(not sp.contradiction(cap, say), f"caption {cap!r} agrees with voice {say!r}", str(sp.contradiction(cap, say)))
    check(sp.numbers("5 mil, 10 mil y 20 mil", "es") == [{5000}, {10000}, {20000}]
          and sp.numbers("5 mille, 10 mille", "fr") == [{5000}, {10000}] and sp.numbers("3 mil 500", "es") == [{3500}],
          "a list of thousands ('5 mil, 10 mil') is one number each", str(sp.numbers("5 mil, 10 mil y 20 mil", "es")))
    for said, heard, lang in (("All right, let's begin.", "Alright, let's begin.", None), ("Moving forward", "Moving forwards", None),
                              ("Five hundred US dollars.", "US$500.", None),
                              ("0.001", "0,001", "es"), ("3.141", "3,141", "es"),
                              ("5 mil, 10 mil y 20 mil filas.", "5000, 10.000 y 20.000 filas.", "es")):
        r = sc_.compare(said, heard, lang)[1]
        check(not r, f"{heard!r} heard for {said!r} is no number error", str(r))
    for said, heard in (("A dollar and a half.", "A euro and a half."), ("Five hundred US dollars.", "Five hundred US euros."),
                        ("Multiply the value by two.", "Divide the value by two."), ("Start the timer now.", "Stop the timer now."),
                        ("Visit the parent before the child.", "Visit the parent after the child."),
                        ("Require x and y.", "Require x or y.")):
        check(bool(sc_.compare(said, heard)[1]), f"{heard!r} for {said!r} is an error")
    v = load("vstate")
    for text in ("Click node 2 to inspect it", "Click node.", "Tap point A to select it"):
        check(bool(v.viewer_clicks(text)), f"{text!r} is caught as an instruction to click")
    for text in ("Next, we type 42 into the input box and press run.", "We enter the query in the search bar, and the list filters."):
        check(not v.viewer_clicks(text), f"{text!r} (the narrator doing it) is not an instruction to click")
    os.makedirs(os.path.join(tmp, "voice", "lines"))
    open(os.path.join(tmp, "voice", "lines", "l1.wav.key"), "w").write("{broken")
    json.dump({"lang": "es"}, open(os.path.join(tmp, "voice", "lines", "l2.wav.key"), "w"))
    check(sc_.film_lang(tmp, {"lines": [{"id": "l0"}, {"id": "l1"}, {"id": "l2"}]}) == "es",
          "the film's language is read from the first readable clip key, past a missing and a broken one")
    if not have("numpy"):
        return skip("qa.py needs numpy")
    q = load("qa")
    for c in ("3.5mm jack", "Uses 5.5GB of memory", "1.5x faster", "Install Python v3.12", "Qwen2.5", "torch2.1", "v1.0.0 released"):
        check(q.cue_ok(q.caption_seen(c, c)[0]), f"{c!r} on screen reads as itself (a name with digits is no extra number)")
    check(q.cue_ok(q.best_caption_read("Uses 5.5GB of memory", ["Uses 5.5GB", "of memory"])[0])
          and q.cue_ok(q.caption_seen("O(n log n) time", "0(n log n) time")[0]),
          "a caption split in two boxes passes, O( read as 0( passes")
    check(q.cue_ok(q.caption_seen("x minus y", "x - y")[0]), "'minus' drawn as '-' passes")
    # what Chromium draws in Patrick Hand at 28 px and RapidOCR reads: "x" as "X", "≠" as "±"; "≤" read right
    for cue, seen in (("The path is valid", "THE PATH IS VALID"), ("Keep x ≥ 5 here", "Keep X ≥ 5 here"),
                      ("Keep x ≠ y here", "Keep X ± y here"), ("Continue while i ≤ n", "Continue while i ≤ n")):
        check(q.cue_ok(q.caption_seen(cue, seen)[0]), f"{seen!r} on screen reads as the caption {cue!r}", str(q.caption_seen(cue, seen)))


def test_captions_on_screen(tmp):
    print("captions on screen")
    if not have("numpy"):
        return skip("qa.py needs numpy")
    q = load("qa")
    share, missing = q.caption_seen("Round 1 reaches city 3 for 700.", "Round 1 reaches clty 3 for 700")
    check(share == 1.0 and not missing, "a caption read with one OCR slip (clty for city) is on screen", str(missing))
    check(q.caption_seen("Sort the list.", "Sort the Iist.")[0] == 1.0, "an l read as I by the OCR still counts")
    ok_ = lambda cue, seen: q.cue_ok(q.caption_seen(cue, seen)[0])  # noqa: E731
    slips = [("Step 1: sort the array", "Step l: sort the array"), ("Round 10 ends the search", "Round 1O ends the search"),
             ("It costs 700 in total", "It costs 70O in total"), ("The bias is 0.5 now", "The bias is O.5 now"),
             ("Take 12 steps", "Take l2 steps")]
    slips += [("H2O boils at 100", "H2O boils at 100"), ("Use GPT-4o today", "Use GPT-4o today"), ("the l1 norm", "the l1 norm"),
              ("Length l", "Length l")]
    slips += [("Save 50% now", "Save 5O% now"), ("Is it 10?", "Is it 1O?"), ("from 10-20", "from 1O-2O"), ("x is −3", "x is -3"), ("Set the offset to -10 seconds.", "Set the offset to-10 seconds"),
              ("It costs eight hundred and twenty", "It costs eight hundredandtwenty"), ("Meet at seven thirty today", "Meet at seventhirty today"),
              ("The array is [-3,-2,4] now", "The array is [-3, -2, 4] now"), ("Step 1: 20 items", "Step 1: 20 items"), ("Use H2O", "Use H20")]
    slips += [("the 1st pass", "the lst pass"), ("At 9:41 am", "At 9: 41 am"), ("It has seven nodes", "It has seyen nodes"),
              ("A hundred nodes", "A hundrcd nodes"), ("Each one points to the next node", "Each points to the next node"),
              ("The model has 5M parameters", "The model has 5 M parameters"), ("Train on 10k images", "Train on 10K images"),
              ("The learning rate is 1e-3 now.", "The learning rate is 1e-3 now"), ("It has 2.5E+6 rows", "It has 2.5e+6 rows"),
              ("More nodes and less work for the tree", "More nodes and less work for the tree"),
              ("Wait a second, then the twelfth node lights up", "Wait a second, then the twelfth node lights up"),
              ("We don't revisit a node once it is done", "We dont revisit a node once it is done"),
              ("It isn't sorted after the merge step", "It isn t sorted after the merge step"), ("You can't skip it", "You cant skip it"),
              ("Only one path survives the pruning step", "Only 0ne path survives the pruning step"),
              ("The 0th element is the root", "The 0th element is the root"), ("It takes 0ms per call", "It takes 0ms per call"),
              ("Mask it with 0xff now", "Mask it with 0xff now"), ("二分查找很快", "ニ分查找很快")]
    slips += [("这条路不是有效的", "这条路不是有效的"), ("It is due tomorrow at noon", "It is due tomorrow at noon"),
              ("Run it under DOS mode today", "Run it under D0S mode today"), ("我們沒有時間了", "我們没有時間了")]
    # a film in Spanish, French or Portuguese: its number words and negations are protected; the OCR model has no ã or ê
    ok_l = lambda cue, seen, lang: q.cue_ok(q.caption_seen(cue, seen, lang)[0])  # noqa: E731
    foreign_ok = [("Hay tres nodos activos ahora", "Hay tres nodos activos ahora", "es"),
                  ("A rota não é válida agora", "A rota nao é válida agora", "pt-br"),
                  ("Há três rotas válidas agora", "Há tres rotas válidas agora", "pt-br"),
                  ("La route n’est pas valide après le contrôle", "La route n’est pas valide après le contrôle", "fr-fr")]
    check(all(ok_l(*x) for x in foreign_ok), "in a Spanish, French or Portuguese film 'nao' read for 'não' is the caption",
          str([x for x in foreign_ok if not ok_l(*x)]))
    bad = [c for c, s in slips if not ok_(c, s)]
    check(not bad, "OCR's l-for-1 and O-for-0 slips in a number still count, and H2O, GPT-4o and l1 keep their letters", str(bad))
    check(q.cue_ok(q.caption_seen("This node is not valid after checking every incoming edge",
                                    "This node isnot valid after checking every incoming edge")[0]),
          "a 'not' OCR ran into the word before it still counts")
    share, _ = q.caption_seen("Cheapest flights within k stops.", "Cheapestflights within k stops")
    check(share == 1.0, "words OCR ran together still count")
    share, missing = q.caption_seen("Each flight is from, to, price. And four cities.", "Each flight is from, to, price.")
    check(0.6 <= share < 1.0 and "cities" in missing, "a caption clipped to its first line is partly read, the rest listed")
    share, _ = q.caption_seen("Round 1 reaches city 3 for 700.", "LeetCode 787 · C++")
    check(share < 0.6, "other text on screen is not the caption")
    # a kit that wraps a long caption whole shows the next cue's 'not' and numbers in the same box: not this cue's
    import textwrap
    cp_ = load("captions")
    for cap in ("The left half is already sorted and valid, but the right half is not sorted yet, so we sort it next.",
                "This array has 5 items in total and we sort all of them now, then 3 of them are removed at the very end."):
        for width in (40, 70):
            boxes = textwrap.wrap(cap, width)
            reads = [q.best_caption_read(c, boxes)[:2] for c in cp_.split(cap)]
            check(all(q.cue_ok(r[0]) for r in reads), f"each cue of a caption wrapped whole at {width} reads as itself", str(reads))
    check(q.cue_ok(q.caption_seen("An 8 Gb link", "An 8 GB link")[0]), "Gb read as GB passes")
    for cue, seen in (("Train on 10k images", "Train on 10K images"), ("Learn more about trees", "Learn about trees"),
                      ("H2O is water", "h2o is water")):
        check(q.cue_ok(q.caption_seen(cue, seen)[0]), f"{seen!r} on screen reads as the caption {cue!r}")
    check(q.cue_ok(q.caption_seen("The path is not valid.", "The path is n0t valid.")[0]),
          "a 'not' read with its O as 0 ('n0t') is the cue's 'not'")
    check(q.cue_ok(q.best_caption_read("Wait 7 days", ["Wait days", "7"])[0]),
          "of two reads as alike, the one that holds the caption's number is taken")
    check(q.cue_ok(q.best_caption_read("Merge the two halves and copy them back into the array.",
                                        ["Merge the two halves and copy", "k = 3", "them back into the array"])[0]),
          "a number label between a caption's two lines does not fail it")
    labels = ["Round 1", "city 0..3", "100", "200", "700", "stops", "k = 1", "LeetCode 787"]
    check(all(q.best_caption_read(c, labels)[0] < 0.6 for c in ("Round 1 reaches city 3 for 700.", "Then the price to city 2 drops to 200.",
                                                                "The answer is 700 with one stop.")),
          "a frame of scene labels that share a few words with the caption does not count as the caption")
    check(ok_("It costs €500 today", "It costs E500 today") and ok_("It costs £20 now", "It costs 20 now")
          and ok_("Go to cell E5 now", "Go to cell E5 now"), "€ read as E, or a £ OCR drops, is the caption")
    check(ok_("Mask with 0xff after checking every byte", "Mask with Oxff after checking every byte"), "0xff read as Oxff is the caption")
    share, _ = q.caption_seen("The node moves from the left node to the right node", "The node moves")
    check(share < 0.6, "one on-screen word does not stand in for every time the caption repeats it")
    pill = ["Each step", "halves", "the range left to search."]
    check(q.best_caption_read("Each step halves the range left to search.", pill)[0] == 1.0,
          "a caption split into three boxes by a highlight pill is read whole")
    two = ["The left child covers 0 to 3,", "Step 3", "the right child covers 4 to 7."]
    check(q.best_caption_read("The left child covers 0 to 3, the right child covers 4 to 7.", two)[0] == 1.0,
          "a two-line caption with a corner label between its lines is read whole")
    box = lambda x, y, w=100, h=20: [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]  # noqa: E731
    got = [(box(400, 600), "second line"), (box(10, 10), "Step 3"), (box(300, 570), "first"), (box(420, 571), "line")]
    check(q.reading_order(got) == ["Step 3", "first", "line", "second line"], "OCR boxes are read top to bottom, left to right",
          str(q.reading_order(got)))
    alt = os.path.join(tmp, "no-caps-app")
    os.makedirs(os.path.join(alt, "app"))
    json.dump({"style": {"captions": False}}, open(os.path.join(alt, "app", "film.json"), "w"))
    check(bool(q.captions_off(alt, "app")) and not q.captions_off(alt), "the waiver is read from the configured source folder")
    film = os.path.join(tmp, "no-caps")
    os.makedirs(os.path.join(film, "source"))
    check(q.captions_off(film) is None, "a film without source/film.json draws captions")
    json.dump({"style": {"captions": False}}, open(os.path.join(film, "source", "film.json"), "w"))
    check(bool(q.captions_off(film)), "style.captions false in source/film.json waives the caption check")
    json.dump({"meta": {"lang": "ja"}, "lines": [{"id": "a"}]}, open(os.path.join(film, "script.json"), "w"))
    ja = q.ocr_unread(film)
    json.dump({"meta": {"lang": "es"}, "lines": [{"id": "a"}]}, open(os.path.join(film, "script.json"), "w"))
    check(ja == "Japanese" and q.ocr_unread(film) is None,
          "Japanese captions are flagged for a person to check, not failed for being unreadable to the OCR model")
    vs = load("vstate")
    check("captions-on-screen" in vs.QA_HARD_CHECKS, "the qa gate requires the captions-on-screen check")
    if not have(exe="ffmpeg"):
        return skip("the caption films need ffmpeg")
    if "ass" not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout.split():
        return skip("captions.py --burn needs ffmpeg with libass", optional=True)
    if not have("rapidocr_onnxruntime") or not have("cv2"):
        return skip("reading the captions needs RapidOCR (rapidocr-onnxruntime) and OpenCV", optional=True)
    proj = os.path.join(tmp, "cap-film")
    os.makedirs(os.path.join(proj, "build"))
    caps = ["Round 0 reaches city 1 for 100.", "Round 1 reaches city 3 for 700, the cheapest legal route with one stop on the way there."]
    tm = {"width": 1280, "height": 720, "total": 6.0, "lines": [
        {"id": "a", "cap": caps[0], "voiceAt": 0.3, "voiceDur": 2.0, "end": 2.6},
        {"id": "b", "cap": caps[1], "voiceAt": 2.9, "voiceDur": 2.6, "end": 6.0}]}
    json.dump(tm, open(os.path.join(proj, "timing.json"), "w"))
    bare = os.path.join(proj, "build", "silent.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=6:r=30",
                    "-pix_fmt", "yuv420p", bare], check=True)
    rows = q.captions_on_screen(bare, tm)
    check(len(rows) == 3 and not any(r["ok"] for r in rows), "a film with no captions drawn fails every cue (the long one is two cues)",
          json.dumps(rows)[:300])
    r = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", proj, "--burn", "build/silent.mp4"],
                       capture_output=True, text=True)
    burned = os.path.join(proj, "build", "silent-captioned.mp4")
    rows = q.captions_on_screen(burned, tm, proj) if r.returncode == 0 else []
    check(len(rows) == 3 and all(r["ok"] for r in rows) and os.path.isfile(os.path.join(proj, "captions-on-screen.json")),
          "the same film with captions burned by captions.py --burn passes every cue", json.dumps(rows)[:400] + r.stderr[-200:])
    late = os.path.join(tmp, "cap-late")
    os.makedirs(os.path.join(late, "build"))
    shutil.copy(bare, os.path.join(late, "build", "silent.mp4"))
    said = {"width": 1280, "height": 720, "total": 6.0, "lines": [
        {"id": "a", "cap": caps[0], "voiceAt": 0.3, "voiceDur": 2.0, "end": 2.6},
        {"id": "b", "cap": "Round 1 reaches city 3 for 700.", "voiceAt": 2.9, "voiceDur": 2.9, "end": 6.0}]}
    shown = json.loads(json.dumps(said))
    shown["lines"][1].update(voiceAt=4.9, voiceDur=0.9)                    # drawn only for the last second of its line
    json.dump(shown, open(os.path.join(late, "timing.json"), "w"))
    r2 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", late, "--burn", "build/silent.mp4"],
                        capture_output=True, text=True)
    rows = q.captions_on_screen(os.path.join(late, "build", "silent-captioned.mp4"), said) if r2.returncode == 0 else []
    check(len(rows) == 2 and rows[0]["ok"] and not rows[1]["ok"],
          "a caption that turns up only near the end of its line fails (it is read mid-line too)", json.dumps(rows)[:400] + r2.stderr[-200:])
    # and one drawn only from 40% into a long line: read half a second in too
    soon = os.path.join(tmp, "cap-soon")
    os.makedirs(os.path.join(soon, "build"))
    shutil.copy(bare, os.path.join(soon, "build", "silent.mp4"))
    shown = json.loads(json.dumps(said))
    shown["lines"][1].update(voiceAt=4.1, voiceDur=1.7)
    json.dump(shown, open(os.path.join(soon, "timing.json"), "w"))
    r2 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", soon, "--burn", "build/silent.mp4"],
                        capture_output=True, text=True)
    rows = q.captions_on_screen(os.path.join(soon, "build", "silent-captioned.mp4"), said) if r2.returncode == 0 else []
    check(len(rows) == 2 and rows[0]["ok"] and not rows[1]["ok"] and abs(rows[1]["at"] - 3.4) < 0.01,
          "a caption that turns up seconds into a long line fails (it is read soon after the line starts)",
          json.dumps(rows)[:400] + r2.stderr[-200:])
    shown["lines"][1].update(voiceAt=3.15, voiceDur=2.6)                   # held back 0.25 s, as manim's chapter card does
    json.dump(shown, open(os.path.join(soon, "timing.json"), "w"))
    r2 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", soon, "--burn", "build/silent.mp4"],
                        capture_output=True, text=True)
    rows = q.captions_on_screen(os.path.join(soon, "build", "silent-captioned.mp4"), said) if r2.returncode == 0 else []
    check(len(rows) == 2 and all(r["ok"] for r in rows), "a caption held back a quarter second (a chapter card) passes",
          json.dumps(rows)[:400] + r2.stderr[-200:])
    # a medium line (1.2 s) is read half a second in too: drawn from 0.6 s it fails, held back a quarter second it passes
    said2 = json.loads(json.dumps(said))
    said2["lines"][1].update(voiceAt=2.9, voiceDur=1.0, end=4.1)
    for late_by, ok in ((0.6, False), (0.25, True)):
        shown = json.loads(json.dumps(said2))
        shown["lines"][1].update(voiceAt=2.9 + late_by, voiceDur=1.0 - late_by)
        json.dump(shown, open(os.path.join(soon, "timing.json"), "w"))
        r2 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", soon, "--burn", "build/silent.mp4"],
                            capture_output=True, text=True)
        rows = q.captions_on_screen(os.path.join(soon, "build", "silent-captioned.mp4"), said2) if r2.returncode == 0 else []
        check(len(rows) == 2 and rows[0]["ok"] and rows[1]["ok"] == ok,
              f"a 1.2 s line's caption drawn {late_by} s late {'passes' if ok else 'fails'}", json.dumps(rows)[:400] + r2.stderr[-200:])
    short = os.path.join(proj, "build", "short.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", burned, "-t", "5.4", "-c", "copy", short], check=True)
    rows = q.captions_on_screen(short, tm, duration=5.4, fps=30.0)
    check(len(rows) == 3 and all(r["at"] <= 5.4 for r in rows), "a film that ends before its timing is read up to its last frame, no crash",
          json.dumps(rows)[:300])
    # a title that stays on screen is not the caption: "Binary search" drawn as a label all film long does not pass the
    # cue "Binary search." when no caption is drawn for it
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf")
                 if os.path.isfile(f)), None)
    if not font:
        return skip("the label film needs the DejaVu Sans font", optional=True)
    caps3 = ["We halve the range each step.", "Binary search.", "Then we compare the middle item."]
    lines3 = [{"id": i, "cap": c, "voiceAt": 3.0 * n + 0.3, "voiceDur": 2.4, "end": 3.0 * n + 3.0}
              for n, (i, c) in enumerate(zip("abc", caps3))]
    tm3 = {"width": 1280, "height": 720, "total": 9.0, "lines": lines3}
    for name, shown in (("lbl-none", [caps3[0], " ", caps3[2]]), ("lbl-all", caps3)):
        d = os.path.join(tmp, name)
        os.makedirs(os.path.join(d, "build"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf",
                        f"drawtext=fontfile={font}:text='Binary search':x=60:y=60:fontsize=48:fontcolor=white",
                        "-pix_fmt", "yuv420p", os.path.join(d, "build", "silent.mp4")], check=True)
        json.dump(dict(tm3, lines=[dict(ln, cap=c) for ln, c in zip(lines3, shown)]), open(os.path.join(d, "timing.json"), "w"))
        r3 = subprocess.run([sys.executable, os.path.join(S, "captions.py"), "--project", d, "--burn", "build/silent.mp4"],
                            capture_output=True, text=True)
        rows = q.captions_on_screen(os.path.join(d, "build", "silent-captioned.mp4"), tm3) if r3.returncode == 0 else []
        want = [True, name == "lbl-all"]
        check(len(rows) == 3 and [r["ok"] for r in rows[:2]] == want,
              "a scene's title on screen does not stand in for a missing caption" if name == "lbl-none" else
              "a caption drawn beside a title that says the same words passes", json.dumps(rows)[:400] + r3.stderr[-200:])


def test_footage(tmp):
    print("footage")
    L = load("legibility")
    fp = {"rects": [[100, 100, 800, 450]], "keep": [[500, 400, 200, 60]]}
    check(L.on_footage([200, 200, 300, 230], fp), "a text whose centre is on the recording is the recording's own")
    check(not L.on_footage([1000, 200, 1100, 230], fp), "a text beside the recording is the film's and is judged")
    check(not L.on_footage([510, 410, 680, 450], fp), "a note drawn over the recording (a keep box) is the film's and is judged")
    check(L.on_footage([450, 410, 560, 440], fp), "a recorded label peeking out from under a note is still the recording's")
    check(not L.on_footage([200, 200, 300, 230], None), "no footage report: every text is judged")
    fmap = {"total": 2.0, "step": 0.25, "frames": [{"t": i * 0.25, "rects": [[i, 0, 10, 10]], "keep": []} for i in range(8)]}
    check(L.map_at(fmap, 1.1)["t"] == 1.0 and L.map_at(fmap, 9.0)["t"] == 1.75 and L.map_at(None, 1.0) is None,
          "map_at gives the footage report nearest a time, the last one past the end, and None with no map")
    q = open(os.path.join(S, "qa.py")).read()
    check("footage-map.json" in q and "map_at" in q, "qa's moving-text check reads footage-map.json when the project has one")
    c = open(os.path.join(S, "capture.mjs")).read()
    check(".footage.json" in c and "--footage-map" in c, "capture.mjs writes footage reports beside stills and over the film")


def test_kai_paper(tmp):
    print("kai-paper look")
    tpl = os.path.join(ROOT, "skills", "handdrawn-js-video", "assets", "template")
    html = open(os.path.join(tpl, "index.html"), encoding="utf-8").read()
    order = [html.find(f'src="{f}"') for f in ("kit/styles/index.js", "kit/styles/kai-paper.js", "style.js", "kit/type.js")]
    check(-1 not in order and order == sorted(order), "index.html loads kit/styles/kai-paper.js after the style interface and before style.js")
    if not have(exe="node"):
        return skip("the kai-paper style needs node")
    # load the kit's own files in one browser-like context: the style, then the lettering with the real font files
    code = f"""
import {{ createRequire }} from 'module';
const require = createRequire(import.meta.url);
const fs = require('fs'), vm = require('vm'), path = require('path');
const tpl = {tpl!r}, out = {{}};
const font = (f) => {{ const b = fs.readFileSync(path.join(tpl, 'fonts', f)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); }};
function kit(styleName) {{
  const ctx = vm.createContext({{ window: {{ THEME: null }}, console, Math, Map, JSON, URLSearchParams,
    Path2D: class {{ moveTo() {{}} lineTo() {{}} closePath() {{}} }} }});  // outlines are measured here, never drawn
  ctx.globalThis = ctx;
  vm.runInContext(fs.readFileSync(path.join(tpl, 'vendor', 'opentype.min.js'), 'utf8'), ctx);
  for (const f of ['kit/styles/index.js', 'kit/styles/kai-paper.js']) vm.runInContext(fs.readFileSync(path.join(tpl, f), 'utf8'), ctx);
  let st = fs.readFileSync(path.join(tpl, 'style.js'), 'utf8');
  if (styleName) st = st.replace(/^const STYLE_NAME = .*$/m, `const STYLE_NAME = '${{styleName}}';`);
  vm.runInContext(st, ctx);
  vm.runInContext("const TAU = Math.PI * 2; const CACHE = new Map(); function cached(k, m) {{ let v = CACHE.get(k); if (v === undefined) {{ v = m(); CACHE.set(k, v); }} return v; }}"
    + " const polyLength = (p) => {{ let l = 0; for (let i = 1; i < p.length; i++) l += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return l; }};", ctx);
  vm.runInContext(fs.readFileSync(path.join(tpl, 'kit/type.js'), 'utf8'), ctx);
  ctx.files = {{ hand: font('patrick-hand-latin-400-normal.woff'), brush: font('caveat-brush-latin-400-normal.woff'), digits: font('jetbrains-mono-latin-700-normal.woff') }};
  vm.runInContext("FONTS.hand = opentype.parse(files.hand); FONTS.brush = opentype.parse(files.brush); if (S.digitFont === 'mono') FONTS.digits = opentype.parse(files.digits);", ctx);
  return ctx;
}}
const k = kit(null), p = kit('paper');
out.name = vm.runInContext('S.name', k);
out.digit = vm.runInContext('S.digitFont', k) ?? null;
out.paperDigit = vm.runInContext('S.digitFont', p) ?? null;
out.sameTokens = vm.runInContext("Object.keys(THEMES.paper).filter((key) => JSON.stringify(S[key]) !== JSON.stringify(THEMES.paper[key]))", k);
out.fonts = vm.runInContext('S.font', k);
out.colours = vm.runInContext("[...new Set(Object.values(THEMES.paper).flatMap((v) => typeof v === 'string' ? [v] : (v && typeof v === 'object' ? Object.values(v) : [])).filter((v) => typeof v === 'string'))]", k);
const adv = (c, fk, text) => vm.runInContext(`shape(${{JSON.stringify(text)}}, '${{fk}}').items.map((it) => [it.ch, +(it.gd ? it.gd.adv : 0).toFixed(3), +it.sc.toFixed(3)])`, c);
out.kaiHand = adv(k, 'hand', 'item 7'); out.kaiBrush = adv(k, 'brush', '9 boxes'); out.paperHand = adv(p, 'hand', 'item 7');
console.log(JSON.stringify(out));
"""
    r = node(code, tmp)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return check(False, "the kai-paper style loads in node", r.stderr[-600:])
    check(o["name"] == "kai-paper" and o["digit"] == "mono", "the template's default style is kai-paper, with its digits in mono", o)
    check(o["sameTokens"] == [], "kai-paper keeps every token of the paper palette (the approved pilot's colours and sizes)", o["sameTokens"])
    check(o["fonts"] == {"hand": "Patrick Hand", "brush": "Caveat Brush", "mono": "JetBrains Mono"}, "kai-paper letters in Patrick Hand and Caveat Brush, numbers in JetBrains Mono", o["fonts"])
    seven = dict((c, (a, sc)) for c, a, sc in o["kaiHand"])
    # JetBrains Mono advances 0.6 em per glyph; Patrick Hand's 7 advances 0.495 em and its letters differ from 0.6
    check(seven["7"][0] == 0.6 and 0.85 < seven["7"][1] < 0.95 and seven["i"][0] != 0.6,
          "in kai-paper a digit in hand lettering is the mono glyph, scaled to the hand font's digit height; letters stay hand", o["kaiHand"])
    check(dict((c, a) for c, a, _ in o["kaiBrush"])["9"] == 0.6, "in kai-paper a digit in brush lettering is the mono glyph too", o["kaiBrush"])
    check(o["paperDigit"] is None and dict((c, a) for c, a, _ in o["paperHand"])["7"] == 0.495,
          "the paper style is unchanged: its digits stay Patrick Hand, so old films render as before", o["paperHand"])
    # the recipe's palette is the style's palette: a colour in the reference that the kit lacks is drift
    ref = open(os.path.join(ROOT, "shared", "references", "kai-paper-look.md"), encoding="utf-8").read()
    row = next((ln for ln in ref.splitlines() if ln.startswith("| Palette |")), "")
    hexes = re.findall(r"`(#[0-9A-Fa-f]{6}|rgba\([^`]*\))`", row)
    missing = [h for h in hexes if h.upper() not in {str(c).upper() for c in o["colours"]}]
    check(len(hexes) >= 12 and not missing, "every colour in kai-paper-look.md's palette row is a paper-palette token", missing or row)
    # the starter passes today's gates (plain spoken words in `say`) and carries the recipe's settings
    ex = os.path.join(ROOT, "examples", "kai-paper")
    v, pr = make_project(tmp, "kai-paper-starter")
    shutil.copy(os.path.join(ex, "script.json"), pr.p("script.json"))
    shutil.copy(os.path.join(ex, "brief.md"), pr.p("brief.md"))
    bad = [m for st, m, _ in v.gate_script(pr).items if st == "FAIL"] + [m for st, m, _ in v.gate_brief(pr).items if st == "FAIL"]
    check(not bad, "the kai-paper starter's brief and script pass the brief and script gates", bad)
    meta = json.load(open(os.path.join(ex, "script.json"), encoding="utf-8"))["meta"]
    want = {"voice": "af_heart", "speed": 0.95, "music": "calm", "fps": 30, "width": 1920, "height": 1080, "lead": 0.3, "pad": 0.45, "sentence_pause": 0.3}
    check(all(meta.get(key) == val for key, val in want.items()), "the starter's meta is the recipe's voice, speed, music, frame and pauses",
          {key: meta.get(key) for key in want})


def test_caption_band(tmp):
    print("caption read on its band when OCR skips it on the whole frame")
    if not (have("numpy") and have(exe="ffmpeg")):
        return skip("the band read needs numpy and ffmpeg")
    if not have("rapidocr_onnxruntime") or not have("cv2"):
        return skip("reading the captions needs RapidOCR (rapidocr-onnxruntime) and OpenCV", optional=True)
    q = load("qa")
    # one frame of the dl-01 remake (18 Oct 2026, 109.9 s): the caption is plainly drawn, yet OCR on the whole frame
    # finds no text there; QA failed the film until the band was read on its own
    film = os.path.join(ROOT, "tools", "fixtures", "caption-band-skip.mp4")
    cap = "So a neuron weighs each input, adds them up with the bias, then squashes."
    tm = {"width": 1920, "height": 1080, "total": 1.0, "lines": [{"id": "n4", "cap": cap, "voiceAt": 0.1, "voiceDur": 0.8, "end": 1.0}]}
    rows = q.captions_on_screen(film, tm, duration=1.0)
    check(len(rows) == 1 and rows[0]["ok"], "a caption OCR skips on the whole frame is read on the caption band of the same frame",
          json.dumps(rows)[:300])
    other = dict(tm, lines=[dict(tm["lines"][0], cap="Then the second layer adds up three new totals of its own.")])
    rows = q.captions_on_screen(film, other, duration=1.0)
    check(len(rows) == 1 and not rows[0]["ok"], "the band read still fails a cue whose words are not drawn", json.dumps(rows)[:300])
    # review of PR #21: when OCR skips the band of every whole frame, the band read must still take a title that stays
    # put for a label, though OCR on the cut-out band splits it into pieces ("Binary" | "search")
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf")
                 if os.path.isfile(f)), None)
    if not font:
        return skip("the stay-put title film needs the DejaVu Sans font", optional=True)
    capsT = ["We halve the range each step.", "Binary search.", "Then compare the middle."]
    tmT = {"width": 1280, "height": 720, "total": 9.0,
           "lines": [{"id": i, "cap": c, "voiceAt": 3.0 * n + 0.3, "voiceDur": 2.4, "end": 3.0 * n + 3.0}
                     for n, (i, c) in enumerate(zip("abc", capsT))]}
    draw = [f"drawtext=fontfile={font}:text='Binary search':x=100:y=590:fontsize=40:fontcolor=white"] + [
        f"drawtext=fontfile={font}:text='{c}':x=300:y=650:fontsize=40:fontcolor=white:enable='between(t,{3 * n},{3 * n + 3})'"
        for n, c in enumerate(capsT) if n != 1]   # cue b's caption is never drawn
    f = os.path.join(tmp, "stay-band.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf",
                    ",".join(draw), "-pix_fmt", "yuv420p", f], check=True)
    import rapidocr_onnxruntime as ro
    real = ro.RapidOCR

    def split(r):
        """An OCR box for 'Binary search' cut into one box per word, as OCR sometimes reads it."""
        box, txt, conf = r
        if txt.strip() != "Binary search":
            return [r]
        x0, x1 = min(p[0] for p in box), max(p[0] for p in box)
        y0, y1 = min(p[1] for p in box), max(p[1] for p in box)
        xm = x0 + (x1 - x0) * 0.55
        return [([[x0, y0], [xm - 8, y0], [xm - 8, y1], [x0, y1]], "Binary", conf),
                ([[xm + 8, y0], [x1, y0], [x1, y1], [xm + 8, y1]], "search", conf)]

    def skipping(only, splits=False):
        class SkipsBand:
            """RapidOCR that finds nothing in the caption band of a whole 720-high frame (of cue `only`'s frames, read
            as c<cue>*.png, when given), and with `splits` reads the title on other whole frames as one box per word;
            a cut-out band reads as usual."""
            def __init__(self, *a, **kw):
                self.eng = real(*a, **kw)

            def __call__(self, path, *a, **kw):
                res, el = self.eng(path, *a, **kw)
                with open(path, "rb") as fh:
                    tall = int.from_bytes(fh.read(24)[20:24], "big") == 720
                if tall and res and (only is None or os.path.basename(str(path)).startswith(f"c{only}")):
                    res = [r for r in res if sum(p[1] for p in r[0]) / len(r[0]) < 540] or None
                elif tall and res and splits:
                    res = [piece for r in res for piece in split(r)]
                return res, el
        return SkipsBand
    for only, splits, name in ((None, False, "every whole frame"), (1, False, "the missing cue's whole frames only"),
                               (1, True, "the missing cue's whole frames, the title split into words on the others")):
        ro.RapidOCR = skipping(only, splits)
        try:
            rows = q.captions_on_screen(f, tmT, duration=9.0)
        finally:
            ro.RapidOCR = real
        check([r["ok"] for r in rows] == [True, False, True],
              f"with the band skipped on {name}, the title that stays put is a label, not the missing caption",
              json.dumps(rows)[:500])
    # issue #19: a title on the caption's own row (one OCR line with it), the caption missed while the title was read, and
    # a caption OCR broke into six pieces
    def film_of(name, title, shown):
        out = os.path.join(tmp, name)
        parts = [f"drawtext=fontfile={font}:text='{title[0]}':x={title[1]}:y={title[2]}:fontsize=40:fontcolor=white"] + [
            f"drawtext=fontfile={font}:text='{c}':x={x}:y=650:fontsize=40:fontcolor=white:enable='between(t,{3 * n},{3 * n + 3})'" for n, (c, x) in shown.items()]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=9:r=30", "-vf", ",".join(parts),
                        "-pix_fmt", "yuv420p", out], check=True)
        return out
    row = film_of("row.mp4", ("Binary search", 40, 650), {0: (capsT[0], 420), 2: (capsT[2], 420)})
    rows = q.captions_on_screen(row, tmT, duration=9.0)
    check([r["ok"] for r in rows] == [True, False, True], "a title on the caption's own row does not stand in for the missing caption", json.dumps(rows)[:500])

    def reader(change):
        class Reads:
            def __init__(self, *a, **kw):
                self.eng = real(*a, **kw)

            def __call__(self, path, *a, **kw):
                res, el = self.eng(path, *a, **kw)
                with open(path, "rb") as fh:
                    tall = int.from_bytes(fh.read(24)[20:24], "big") == 720
                return (change(res, tall) or None) if res else res, el
        return Reads
    both = film_of("both.mp4", ("Step 3", 100, 590), {n: (c, 300) for n, c in enumerate(capsT)})
    misses = lambda res, tall: [r for r in res if not tall or sum(p[1] for p in r[0]) / 4 < 635]  # noqa: E731

    def pieces(res, tall):
        out = []
        for box, txt, conf in res:
            ws, x0, x1 = txt.split(), min(p[0] for p in box), max(p[0] for p in box)
            y0, y1, w = min(p[1] for p in box), max(p[1] for p in box), (x1 - x0) / max(1, len(txt.split()))
            out += [([[x0 + i * w, y0], [x0 + (i + 0.9) * w, y0], [x0 + (i + 0.9) * w, y1], [x0 + i * w, y1]], t, conf) for i, t in enumerate(ws)]
        return out
    for change, name in ((misses, "a caption OCR misses beside a label it reads is read on the band"), (pieces, "a caption OCR breaks into a box per word is read whole")):
        ro.RapidOCR = reader(change)
        try:
            rows = q.captions_on_screen(both, tmT, duration=9.0)
        finally:
            ro.RapidOCR = real
        check(all(r["ok"] for r in rows), name, json.dumps(rows)[:500])


def test_film_checks(tmp):
    print("contract 3: peak, chapter entry, chapter card, speech in the final mix")
    if not (have("numpy") and have(exe="ffmpeg")):
        return skip("the film checks need numpy and ffmpeg")
    import numpy as np
    q, v = load("qa"), load("vstate")
    check((q.peak_limit({"contract": 3}), q.peak_limit({}), q.peak_limit({"contract": 2})) == (-1.0, -0.5, -0.5), "the -1 dBTP limit holds films of contract 3 only")
    check([q.entry_level([(1, 0.0, x, own)], {"contract": c}) for x, own, c in ((0.1, 0.001, 3), (0.4, 0.001, 3), (0.07, 0.0055, 3), (0.1, 0.001, 2))] == ["fail", "warn", "warn", "warn"],
          "a chapter that starts on an empty frame fails under contract 3; one that arrives late, or opens on one large number, is a warning")
    check(set(v.QA_CONTRACT_3) == {"chapter-entry", "chapter-card", "mix-speech"}, "the qa gate asks a contract 3 report for the three checks")
    # the finished film's sound, cut at each line: a stand-in listener hears the words only where nothing louder covers them
    proj = os.path.join(tmp, "mix")
    os.makedirs(os.path.join(proj, "voice"))
    says = {"a": "We halve the range each step.", "b": "Then compare the middle item."}
    json.dump({"meta": {}, "lines": [{"id": i, "say": t} for i, t in says.items()]}, open(os.path.join(proj, "script.json"), "w"))
    tm = {"lines": [{"id": "a", "voiceAt": 0.5, "voiceDur": 1.5}, {"id": "b", "voiceAt": 2.5, "voiceDur": 1.5}]}
    film = os.path.join(proj, "f.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:d=5", "-f", "lavfi", "-i",
                    "aevalsrc='0.1*sin(2*PI*300*t)+0.8*between(t,2.6,3.9)*sin(2*PI*2000*t)':s=48000:d=5", "-shortest", "-pix_fmt", "yuv420p", film], check=True)
    sys.path.insert(0, S)
    try:
        import speechcheck as sc
    finally:
        sys.path.remove(S)
    real = sc.transcribe_all
    sc.transcribe_all = lambda cuts, model, lang=None: {i: (says[i] if np.abs(x).max() < 0.4 else "the") for i, x in cuts.items()}
    try:
        ok, detail, level = q.mix_speech(proj, film, tm, {})
        check(not ok and level == "fail" and "1/2 lines" in detail and "b heard" in detail and "a heard" not in detail,
              "a line an effect covers in the mix fails, the clear one does not", detail)
        ok, detail, level = q.mix_speech(proj, film, dict(tm, lines=tm["lines"][:1]), {})
        check(ok and "1/1" in detail, "a film whose lines are all understood passes", detail)
        json.dump({"lines": [{"id": "a", "heard": says["a"] + " slowly"}]}, open(os.path.join(proj, sc.REPORT), "w"))
        sc.transcribe_all = lambda cuts, model, lang=None: {i: says[i].replace("range ", "") for i in cuts}
        ok, detail, _ = q.mix_speech(proj, film, dict(tm, lines=tm["lines"][:1]), {})
        check(ok and "a (range)" in detail, "a word heard in the clip and lost in the mix is named to listen to", detail)

        def none_here(*a, **k):
            raise SystemExit("no model")
        sc.transcribe_all = none_here
        ok, detail, level = q.mix_speech(proj, film, tm, {})
        check(not ok and level == "fail" and "could not run" in detail, "no speech recognition and no recorded reason fails")
        ok, detail, level = q.mix_speech(proj, film, tm, {"limits": [{"kind": "speech", "what": "no model here"}]})
        check(not ok and level == "warn", "with a speech limit recorded it is a warning to listen to the film")
    finally:
        sc.transcribe_all = real
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf") if os.path.isfile(f)), None)
    if not font or not have("rapidocr_onnxruntime") or not have("cv2"):
        return skip("reading chapter cards needs RapidOCR, OpenCV and the DejaVu Sans font", optional=True)
    big = lambda text, a, b, size=110, y="(h-th)/2": (f"drawtext=fontfile={font}:text='{text}':x=(w-tw)/2:y={y}:fontsize={size}:fontcolor=white:enable='between(t,{a},{b})'")  # noqa: E731
    draw = ",".join([big("The answer", 0, 1.9), big("The midpoint", 4, 4.9), big("One question", 8, 12), big("Why it works", 12, 13.9, 30, "20"), big("Brute force", 16, 19.5), big("Heap = 12", 24, 26.5)])
    cards = os.path.join(tmp, "cards.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2a3340:s=1280x720:d=32:r=30", "-vf", draw, "-pix_fmt", "yuv420p", cards], check=True)
    names = ["The answer", "The midpoint", "One question", "Why it works", "Brute force", "Not shown", "Heap"]
    ct = {"chapters": [{"n": i + 1, "name": n} for i, n in enumerate(names)],
          "lines": [{"id": f"l{i}", "chapter": i + 1, "voiceAt": 4.0 * i + 1.0, "voiceDur": 2, "end": 4.0 * i + 3.9 + 4 * (i == 6)} for i in range(7)]}
    got = [n for n, _ in q.lingering_cards(cards, ct)]
    check(got == ["The answer", "Brute force"], "a card still up 0.5 s or 2.5 s into the voice is named; one that has gone, a title that stays, a corner label and other words that hold a short name are not", str(got))


def test_layout_gate(tmp):
    print("layout lint in the visuals gate")
    proj = os.path.join(tmp, "p")
    os.makedirs(os.path.join(proj, "source"))
    kit = os.path.join(tmp, "kit")
    shutil.copytree(S, kit)
    v = load("vstate")
    here = v.SCRIPTS
    pathlib.Path(proj, "source", "scene.js").write_text("export const a = 1;\n")
    json.dump({"lines": []}, open(os.path.join(proj, "timing.json"), "w"))
    json.dump({"lines": [{"id": "a", "punch": "700"}]}, open(os.path.join(proj, "script.json"), "w"))
    pr = v.Project(proj)
    pr.s = {"slug": "t", "config": {}, "phase": "visuals", "attest": [], "contract": 3}

    def read(**kw):
        pr.s = dict(pr.s, **kw)
        g = v.Gate("visuals")
        v.layout_reading(pr, g)
        return g
    levels = lambda g: [st for st, _, _ in g.items]  # noqa: E731
    try:
        v.SCRIPTS = kit
        check(read().items == [], "a kit without a layout lint is not asked for one")
        shutil.copy(os.path.join(ROOT, "skills", "handdrawn-js-video", "scripts", "layout_lint.js"), kit)
        check("FAIL" in levels(read()) and "FAIL" not in levels(read(contract=2)), "no layout.json: a contract 3 film fails, an older one is warned")
        pr.s["contract"] = 3
        out = os.path.join(proj, "layout.json")
        json.dump({"frames": 9, "found": [{"rule": "cut-off", "text": "Total", "from": 1, "to": 2}]}, open(out, "w"))
        g = read()
        check(any(st == "FAIL" and 'cut-off: "Total" 1-2 s' in m for st, m, _ in g.items), "what the lint found is named in the gate", str(g.items))
        json.dump({"frames": 9, "found": []}, open(out, "w"))
        check(not {"FAIL", "WARN"} & set(levels(read())), "a clean layout.json passes")
        json.dump({"lines": [{"id": "a"}]}, open(os.path.join(proj, "script.json"), "w"))
        os.utime(out, (os.path.getmtime(out) - 9,) * 2)
        check("FAIL" in levels(read()), "a script changed after the lint (its `punch`) wants the lint again")
        os.utime(out)
        check(levels(read()).count("WARN") == 1 and "FAIL" not in levels(read()) and "WARN" not in levels(read(pilot=True)), "no punchline named is a warning, and none in a pilot")
        pr.s.pop("pilot")
        for bad in ("[]", "{", '{"frames": 9, "found": [1]}', '{"frames": 0, "found": []}'):
            pathlib.Path(out).write_text(bad)
            check("FAIL" in levels(read()), f"a layout.json that holds {bad} counts as not run")
        json.dump({"frames": 9, "found": []}, open(out, "w"))
        t = os.path.getmtime(out) + 5
        os.utime(os.path.join(proj, "source", "scene.js"), (t, t))
        check("FAIL" in levels(read()), "a scene edited after the lint needs it again")
    finally:
        v.SCRIPTS = here


def test_research_gates(tmp):
    """The research tools run inside the gates, block a project started under contract 3 and warn an older one."""
    print("research tools in the gates")
    v = load("vstate")
    n = [0]

    def film(lines, brief="", contract=3, fmt="general", meta=None, files=None):
        n[0] += 1
        _, pr = make_project(tmp, f"rg{n[0]}")
        pr.s.update(format=fmt, **({"contract": contract} if contract else {}))
        chapters = ["Clues", "Add", "The name"]
        lines = [{"id": f"l{i}", "chapter": c, "cap": t, "say": t, "show": f"event {i}", **kw} for i, (c, t, kw) in enumerate(lines)]
        json.dump({"meta": {"title": "t", "chapters": chapters, **(meta or {})}, "lines": lines}, open(pr.p("script.json"), "w"))
        open(pr.p("brief.md"), "w").write(brief)
        for name, body in (files or {}).items():
            open(pr.p(name), "w").write(body)
        g = v.Gate("script")
        v.research_checks(pr, g, json.load(open(pr.p("script.json"))))
        return pr, g
    level = lambda g, needle: next((st for st, m, _ in g.items if needle in m), None)  # noqa: E731
    for needle, lines, brief in (
            ("arithmetic on screen", [(0, "So 2 + 2 = 5.", {})], ""),
            ("no term is used before", [(0, "A weight pulls.", {}), (2, "That is a weight.", {})], "## Terms\nweight\n"),
            ("real-world number", [(0, "It happened in 1969.", {})], "## Facts\nnothing here\n")):
        check(level(film(lines, brief)[1], needle) == "FAIL", f"a new project is blocked: {needle}")
        check(level(film(lines, brief, contract=None)[1], needle) == "WARN", f"an older project is warned, not blocked: {needle}")
    clean = film([(0, "So 2 + 2 = 4.", {}), (2, "That is a weight.", {})], "## Terms\nweight\n")[1]
    check(clean.passed, "a script with nothing wrong passes", str(clean.items))
    for key, cap in (("math_ok", "So 2 + 2 = 5."), ("fact_ok", "It happened in 1969."), ("term_ok", "A weight pulls.")):
        check(film([(0, cap, {key: "on purpose"}), (2, "A weight.", {})], "## Terms\nweight\n")[1].passed, f"{key} with a reason excuses its line")
        check(not film([(0, cap, {key: "\u2063"}), (2, "A weight.", {})], "## Terms\nweight\n")[1].passed, f"{key} with an invisible character does not")
    g = film([(0, "You are 82% sure.", {})], "## Facts\nThe score is 0.8176, about 82%.\n")[1]
    check(g.passed and level(g, "with no source") == "WARN", "a number worked out in the brief's Facts warns, it does not block (the approved dl-01)")
    dsa = [(0, "A stop is a city.", {}), (2, "x", {})]
    quoted = '## Picture first\nA map. After it: "stop".\n'
    check(film(dsa, quoted, fmt="dsa-5part")[1].passed, "dsa-5part: a quoted word of the problem itself only warns")
    check(not film(dsa, quoted, fmt="dsa-5part", meta={"name_chapter": 2})[1].passed, "dsa-5part: with a naming chapter set it blocks")
    check(level(film(dsa, "## Terms\nx\n", meta={"name_chapter": -1})[1], "naming chapter can be found") == "FAIL", "a naming chapter of -1 cannot turn the check off")
    for body in ("[1]", "{", '{"sources": 5}', '{"claims": [1]}', "[" * 5000):
        check(level(film([(0, "x", {})], files={"factsheet.json": body})[1], "fact sheet's sources") == "FAIL", f"an unreadable fact sheet blocks: {body[:20]}")

    # an older project (no contract stamp) that passed the script gate still passes it, whatever its captions and reasons
    for cap in ("Here 5 000 + 5 000 = 10 000 steps.", "Here " + "1" * 5000 + " + 1 = 2 steps."):
        for contract in (None, 3):
            film([(0, cap, {"math_ok": "test"})], contract=contract)   # (a crash here would stop the test)
    for why in (".", "\u4f8b"):
        for on, want in ((False, True), (True, False)):
            g = v.Gate("script")
            v.teaching_lines(g, [{"id": "a", "cap": "One thing.", "say": "Quite another matter entirely.", "show": "x", "cap_ok": why}], None, on)
            check(not failed(g, "written form of what the voice says") is want, f"cap_ok {why!r} is {'kept for an older project' if want else 'no reason in a new one'}")
    g = film([(0, "It happened in 1969.", {})], "## Facts\nSome text.\n### Dates\nLanding: 1969\n## Output\nx\n")[1]
    check(g.passed, "a number under a sub-heading of Facts is in Facts", str(g.items))
    check(not film([(0, "It happened in 1969.", {})], "## Facts\nSome text.\n## Output\n1969\n")[1].passed, "a number in the next section is not")

    # cost-log.json: init starts it, vstate keeps its own fields, the maker's are never invented or overwritten
    proj = os.path.join(tmp, "cost")
    os.makedirs(proj)
    vstate(proj, "init", "--tool", "handdrawn", "--slug", "c", "--format", "general")
    log = os.path.join(proj, "cost-log.json")
    d = json.load(open(log))
    st = json.load(open(os.path.join(proj, ".video-state.json")))
    check(st["contract"] == v.CONTRACT == d["contract"] and d["redos_after_owner"] is None and d["session_cost_usd"] is None,
          "init stamps the contract version and starts a cost log that claims nothing")
    vstate(proj, "advance")
    json.dump(dict(json.load(open(log)), reviewer_passes=2, note="mine"), open(log, "w"))
    vstate(proj, "advance")
    d = json.load(open(log))
    check(d["gate_retries"] == {"brief": 2} and d["reviewer_passes"] == 2 and d["note"] == "mine", "gate retries are counted; the maker's fields stay", str(d))
    open(log, "w").write("{broken")
    vstate(proj, "advance")
    check(open(log).read() == "{broken", "a cost log that cannot be read is left for a person to fix")
    open(log, "w").write('{"note": "\\ud83d"}')
    r = vstate(proj, "advance")
    check("Traceback" not in r.stderr and json.load(open(log))["note"] == "\ud83d" and not os.path.exists(log + ".tmp"), "half an emoji in a cost log is kept, not a crash", r.stderr)
    open(log, "w").write("{broken")
    pr = v.Project(proj)
    pr.load()
    g = v.Gate("visuals")
    v.cost_reading(pr, g)
    check(failed(g, "cost-log.json can be read"), "and it blocks the visuals gate, the last one before the render")
    json.dump({"film_length_s": 60, "session_cost_usd": 3}, open(log, "w"))
    g = v.Gate("visuals")
    v.cost_reading(pr, g)
    check(g.passed and level(g, "over the $0.75 target") == "WARN", "a film over its cost target warns before the render")
    os.remove(log)
    g = v.Gate("visuals")
    v.cost_reading(pr, g)
    check(failed(g, "cost-log.json is there"), "a new project without its cost log is blocked")
    del pr.s["contract"]
    g = v.Gate("visuals")
    v.cost_reading(pr, g)
    check(g.passed, "an older project without one is not")
    _, pr = make_project(tmp, "renders")
    pr.s["contract"] = 3
    for body in ("one", "one", "two"):
        open(pr.p("silent.mp4"), "w").write(body)
        v.artifact_identity(pr, "silent", pr.p("silent.mp4"))
    v.cost_log_sync(pr)
    check(json.load(open(pr.p("cost-log.json")))["full_renders"] == 2, "each different full render is counted once")


def test_script_form(tmp):
    """Sentence length (C11), caption punctuation (C19) and repeated motion (C21)."""
    print("how lines are written")
    v = load("vstate")
    level = lambda g, needle: next((st for st, m, _ in g.items if needle in m), None)  # noqa: E731

    def form(lines, lang=None, on=True):
        g = v.Gate("script")
        lines = [{"id": f"l{i}", "chapter": 0, "show": f"event {i}", "say": ln.get("cap", ""), **ln} for i, ln in enumerate(lines)]
        v.line_form(g, lines, lang, on)
        v.teaching_lines(g, lines, lang, on)
        return g
    nineteen = " ".join(["word"] * 19) + "."
    for say, good in (("Watch the total climb one step now.", True), ("Just one.", False), ("Allowed.", False), (nineteen, True), ("One " + nineteen, False),
                      ("Question. What is simpler to count than stops?", True), ("Question two. What is simpler to count than stops?", True),
                      ("Four cities. Each flight goes from one city to another.", False), ("Question.", False),
                      ("A stop is a city \u2014 one you land in.", True), ("Ask Dr. Rao what the total of the pair is.", True)):
        want = "PASS" if good else "FAIL"
        check(level(form([{"say": say, "cap": "x."}]), "spoken sentence is 6 to 19") == want, f"sentence length {want}: {say[:50]}")
    short = [{"say": "Just one.", "cap": "Just one."}]
    check(level(form(short, on=False), "spoken sentence") == "WARN", "an older project is warned about a short sentence, not blocked")
    check(level(form(short, "ja"), "spoken sentence") is None and level(form(short, "es-ES"), "spoken sentence") is None, "other languages are not counted in English words")
    check(level(form([{**short[0], "len_ok": "the punchline"}]), "spoken sentence") == "PASS", "len_ok with a reason excuses a line")
    for cap, lang, good in (("Copy the row first.", None, True), ("Copy the row first", None, False), ("Copy the row , then go.", None, False),
                            ("What is it ?", None, False), ("Quel est le total ?", "fr", True), ("Il dit \u00ab c'est fini ! \u00bb", "fr", True), ("Er sagt: \u201eGeh jetzt.\u201c", "de", True), ("Le total , ici.", "fr", False), ("It gives a > b ? a : b.", None, True),
                            ("He said \u201cgo.\u201d", None, True), ("Use the .env file.", None, True), ("So we wait\u2026", None, True),
                            ("Here is the rule:", None, True), ("\u884c\u3092\u30b3\u30d4\u30fc", "ja", True), ("It costs 3 .", None, False), ("Start at .5 and add.", None, True)):
        want = "PASS" if good else "FAIL"
        check(level(form([{"cap": cap}], lang), "caption punctuation") == want, f"caption punctuation {want}: {cap}")
    moves = lambda *shows: [{"cap": "x.", "show": s, "chapter": c} for c, s in shows]  # noqa: E731
    far = moves((0, "a cursor walks the cells"), (0, "a box opens"), (0, "The cursor walks cells"))
    check(level(form(far), "comes back within a chapter") == "FAIL" and "l0/l2" in str(form(far).items), "a motion that comes back two lines later in its chapter fails, naming both lines")
    check(level(form(far, on=False), "comes back within a chapter") == "WARN", "and only warns in an older project")
    check(level(form(moves((0, "a cursor walks"), (0, "a box opens"), (1, "a cursor walks"))), "comes back within a chapter") == "PASS", "the same motion in another chapter passes")


def test_delivery_record(tmp):
    """The checks before the full render, the QA waivers and the record beside the film."""
    print("reviews, pilot, waivers and the delivered record")
    level = lambda g, needle: next((st for st, m, _ in g.items if needle in m), None)  # noqa: E731
    v, pr = make_project(tmp, "steps")
    pr.s["contract"] = 3
    pr.s["phases"] = {p: {"status": "todo"} for p in v.PHASES}
    pr.save()

    def before(p=pr):
        p.load()
        g = v.Gate("visuals")
        v.before_full_render(p, g)
        return g
    g = before()
    check([level(g, n) for n in ("read the script", "read the stills", "heard a pilot")] == ["FAIL"] * 3, "a new film needs both reviews and a pilot before the full render", str(g.items))
    for body, want in (("# Review\n\nLooks good.\n", "FAIL"), ("", "FAIL"), ("# Pass 2: stills\nAll fine.\n", "FAIL"), ("Verdict: pass\n", "PASS"), ("**Verdict: blocking: 2**\n", "PASS"), ("# P1\npass\n", "PASS"), ("blocking: 0\n", "PASS"), ("# Pass 1\nVerdict: blocking: 1\n", "PASS"),
                       ("# P1\n\nVerdict: pass\n\n1. C11: h2 reads flat, not blocking.\n", "PASS"), ("Verdict: pass\r\n\r\n2 nits below.\r\n", "PASS"), ("Verdict: pass, with two nits\n", "PASS"),
                       ("Verdict: pass or blocking\n", "FAIL"), ("_Verdict: pass_\n", "PASS"), ("1. Verdict: pass\n", "PASS"), ("P1 verdict: pass\n", "PASS"), ("Pass over the stills shows four problems.\n", "FAIL"), ("- Pass: C1, C2\nVerdict: undecided\n", "FAIL")):
        open(pr.p("review-p1.md"), "w").write(body)
        check(level(before(), "read the script") == want, f"review-p1.md {body[:30]!r}: {want}")
    for body, want in (("Verdict: blocking\n\n1. C5\n", "FAIL"), ("Verdict: blocking: none\n", None), ("Verdict: pass. Nothing blocking. 2 nits\n", None), ("C1\npass\nVerdict: blocking: 1\n", "WARN"), ("Verdict: pass, blocking: 2\n", "WARN")):
        open(pr.p("review-p1.md"), "w").write(body)
        check(level(before(), "read the script" if want == "FAIL" else "lists blocking findings") in (want,) + (("PASS",) if want is None else ()), f"review-p1.md {body[:30]!r}")
    open(pr.p("review-p1.md"), "w").write("blocking: 2\n")
    check(level(before(), "lists blocking findings") == "WARN", "open blocking findings are named")
    check(vstate(pr.root, "approve", "pilot", "ok").returncode != 0 and vstate(pr.root, "approve", "review-p1", "the reviewer said it was fine").returncode != 0,
          "an approval needs the owner's words, and a review cannot be approved without its file")
    vstate(pr.root, "approve", "pilot", "Owner in chat, 3 May: keep it")
    vstate(pr.root, "waive", "review-p2", "a 20 second test film, stills read by the owner")
    g = before()
    check(g.passed and level(g, "review-p2 was waived") == "WARN", "the owner's yes and a waiver with its reason let it go on, the waiver as a warning", str(g.items))
    r = vstate(pr.root, "report").stdout
    check("pilot approved by the owner: Owner in chat" in r and "review-p2 waived: a 20 second" in r, "both are in the report", r)
    _, old = make_project(tmp, "steps-old")
    g = before(old)
    check(g.passed and level(g, "heard a pilot") == "WARN", "an older project is only warned")

    # waivers on hard checks (C37)
    def qa_gate(name, brief="", contract=3, film=None):
        n = len(os.listdir(tmp))
        _, p = make_project(tmp, f"w{n}")
        if contract:
            p.s["contract"] = contract
        os.makedirs(p.p("qa"))
        open(p.p("brief.md"), "w").write(brief)
        if film:
            open(p.p("source", "film.json"), "w").write(film)
        json.dump({"checks": [{"name": name, "ok": False, "level": "fail", "detail": "d", "waived": "intended"}]}, open(p.p("qa", "report.json"), "w"))
        return level(v.gate_qa(p), f"the waiver on {name}")
    for name, brief, want in (("loudness", "", "FAIL"), ("voice-sync", "Allow: flash", "FAIL"), ("flicker", "", "FAIL"), ("moving-text", "Allow: no captions", "FAIL"),
                              ("flicker", "## Style\n- Allow: flash\n", "PASS"), ("black", "**Allow:** flash, black.\n", "PASS"), ("black", "allow: flash", "FAIL"), ("flicker", "- `Allow: flash (at the punchline) and black`\n", "PASS"),
                              ("captions-on-screen", "## Output\nAllow: no captions", "PASS"),
                              ("flicker", "Calm. No flicker, no flashing.", "FAIL"), ("black", "Never cut to black.", "FAIL"), ("flicker", "Never allow: flash", "FAIL")):
        check(qa_gate(name, brief) == want, f"waiver on {name}, brief {brief[:35]!r}: {want}")
    if have("numpy"):   # (qa.py cannot be read without it, and the maker's reason stands)
        for brief in ("", "Never ship without captions.", "No captions covering the drawing."):
            check(qa_gate("captions-on-screen", brief) == "FAIL", f"a waiver on the captions of an ordinary film is refused: {brief!r}")
    for cap, want in (("\u0412\u0435\u043a\u0442\u043e\u0440 \u0445\u0440\u0430\u043d\u0438\u0442 \u0432\u0441\u0451.", True), ("\ud569\uc744 \uad6c\ud569\ub2c8\ub2e4.", True), ("Na\u00efve caf\u00e9.", False), ("\u5411\u91cf\u3002", False)):
        letters = [ch for ch in cap if ch.isalpha()]
        check((sum(map(v.ocr_letters, letters)) < len(letters) / 2) == want, f"captions the OCR model has no letters for: {cap!r}: {want}")
    check(qa_gate("loudness", contract=None) == "WARN", "an older project's waiver only warns")
    if have("numpy"):
        check(qa_gate("captions-on-screen", film='{"style": {"captions": false}}') == "PASS", "a film drawn without captions may waive the caption check")

    # what is delivered beside the film
    pr = package_project(tmp, "record")
    pr.s["contract"] = 3
    pr.save()
    for f, body in (("review-p1.md", "pass"), ("review-p2.md", "pass"), ("cost-log.json", '{"contract": 3}'), ("NOTES.md", "- Contract: 3\nvoice kokoro, limits none")):
        open(pr.p(f), "w").write(body)
    json.dump({"engine": "kokoro", "lines": [{"cap": "a < b & c", "voiceAt": 0.2, "voiceDur": 0.5, "end": 1.0}]}, open(pr.p("timing.json"), "w"))
    os.utime(pr.p("timing.json"), (1, 1))
    r = package(pr)
    d = pr.p("deliver")
    check(r.returncode == 0 and open(os.path.join(d, "captions.vtt")).read() == "WEBVTT\n\n00:00:00.200 --> 00:00:00.950\na &lt; b &amp; c\n\n",
          "package.py writes captions.vtt with its markup escaped", r.stderr)

    def deliver():
        pr.load()
        return v.gate_deliver(pr)
    g = deliver()
    rec = ("captions.vtt", "review-p1.md", "review-p2.md", "can be read", "names the contract", "records the film contract")
    check([level(g, n) for n in rec] == ["PASS"] * 6, "the reviews, cost log, captions and contract version are beside the film", str(g.items))
    check(level(g, "not filled in yet") == "WARN", "a cost log with open fields warns")
    os.remove(pr.p("review-p2.md"))
    open(pr.p("cost-log.json"), "w").write('{"contract": 2}')
    open(pr.p("NOTES.md"), "w").write("- Contract: 2\nvoice kokoro, limits none")
    package(pr)
    g = deliver()
    check([level(g, n) for n in rec] == ["PASS", "PASS", "FAIL", "PASS", "FAIL", "FAIL"], "a missing review (its old copy cleared) and another contract version are refused", str(g.items))
    del pr.s["contract"]
    pr.save()
    g = deliver()
    check(all(level(g, n) in ("PASS", "WARN") for n in rec), "an older project is not blocked by any of it", str(g.items))
    os.remove(pr.p("review-p1.md"))
    package(pr)
    check(os.path.isfile(os.path.join(d, "review-p1.md")), "an older project's review or cost log that lies only beside the film is kept")
    open(pr.p("review-p1.md"), "w").write("pass")

    # a recorded speech limit: the owner listens to the lines nobody could check
    pr.s["contract"] = 3
    pr.s["limits"] = [{"kind": "speech", "what": "no whisper", "tried": ["a", "b"], "env": True}]
    pr.save()
    json.dump({"lines": [{"id": "a", "cap": "Plain words, said well."}, {"id": "b", "cap": "It costs 700."}, {"id": "c", "cap": "Call push_back now."}]}, open(pr.p("script.json"), "w"))
    g = deliver()
    check(level(g, "no transcript could check") == "FAIL" and "(b, c)" in str(g.items), "with a speech limit, the lines with numbers and code need the owner's ear", str(g.items))
    vstate(pr.root, "approve", "speech", "Owner in chat: both lines read right")
    check(level(deliver(), "no transcript could check") == "PASS", "the owner's yes settles it")
    open(pr.p("voice", "narration.wav"), "w").write("another voice")
    check(level(deliver(), "no transcript could check") == "FAIL", "and is void once the film is re-voiced")


def test_pilot(tmp):
    print("pilot project")
    proj = os.path.join(tmp, "film")
    os.makedirs(proj)
    vstate(proj, "init", "--tool", "handdrawn", "--slug", "f", "--format", "dsa-5part")
    for f in ("brief.md", "script.json"):
        shutil.copy(os.path.join(ROOT, "examples", "mini", f), proj)
    sc = json.load(open(os.path.join(proj, "script.json")))
    sc["lines"][-1]["sfx"] = [{"kind": "chime", "at": "end"}]
    json.dump(sc, open(os.path.join(proj, "script.json"), "w"))
    r = vstate(proj, "pilot")
    pil = os.path.join(proj, "pilot")
    check(r.returncode == 0, "a pilot is cut from a film whose script passes", r.stdout + r.stderr)
    ps = json.load(open(os.path.join(pil, "script.json")))
    st = json.load(open(os.path.join(pil, ".video-state.json")))
    ids = [ln["id"] for ln in ps["lines"]]
    check(ids[:3] == ["i1", "p1", "p2"] and ids[-1] == "o1" and len(ids) < len(sc["lines"]), "it holds the opening and the one line with a sound the opening lacks", str(ids))
    check([ln["chapter"] for ln in ps["lines"]] == sorted(ln["chapter"] for ln in ps["lines"]) and len(ps["meta"]["chapters"]) == len({ln["chapter"] for ln in ps["lines"]}),
          "its chapters are the ones it uses, renumbered")
    check(st["pilot"] and st["format"] == "general" and st["contract"] == 3 and st["slug"] == "f-pilot", "it is a general project of its own")
    out = [vstate(pil, "advance") for _ in range(2)]
    check(all(x.returncode == 0 for x in out), "its brief and script gates pass as they are", out[-1].stdout)
    v = load("vstate")
    pr = v.Project(pil)
    pr.load()
    g = v.Gate("visuals")
    v.before_full_render(pr, g)
    check(g.items == [], "a pilot needs no pilot and no reviews")
    long = {**sc, "lines": [{**sc["lines"][0], "id": f"x{i}", "sfx": [{"kind": f"k{i}", "at": 0}]} for i in range(40)]}
    got = v.pilot_lines(long, 20)
    check(3 <= len(got) < 40 and v.estimate_seconds({**long, "lines": long["lines"][:len(got)], "meta": {**long["meta"], "chapters": []}}) <= v.PILOT_MAX,
          "a film with a sound on every line still gets a pilot of 45 s at most", str(len(got)))
    same = [dict(ln) for ln in ps["lines"]]
    same[1]["show"] = same[0]["show"]
    json.dump({**ps, "lines": same}, open(os.path.join(pil, "script.json"), "w"))
    check(next(st for st, m, _ in v.gate_script(pr).items if "same motion" in m) == "PASS", "two pilot lines that were not neighbours in the film may show the same motion")
    json.dump(ps, open(os.path.join(pil, "script.json"), "w"))
    older = os.path.join(tmp, "older")
    shutil.copytree(proj, older, ignore=shutil.ignore_patterns("pilot"))
    state = os.path.join(older, ".video-state.json")
    s = json.load(open(state))
    del s["contract"]
    json.dump(s, open(state, "w"))
    r = vstate(older, "pilot")
    check(r.returncode == 0 and "contract" not in json.load(open(os.path.join(older, "pilot", ".video-state.json"))), "an older project's pilot is held to the older rules", r.stderr)
    check(vstate(proj, "pilot").returncode != 0 and "not empty" in vstate(proj, "pilot").stderr, "a pilot folder with files in it is left alone")
    check(vstate(proj, "pilot", "--lines", "i1,nope,p1", "--to", "p2").returncode != 0, "an unknown line id is refused")
    check(vstate(proj, "pilot", "--lines", "p4,i1,q1", "--to", "p3").returncode == 0
          and [ln["id"] for ln in json.load(open(os.path.join(proj, "p3", "script.json")))["lines"]] == ["i1", "p4", "q1"], "chosen lines keep the film's order")
    check(vstate(pil, "pilot").returncode != 0, "a pilot of a pilot is refused")
    fc = load("filmcost")
    check(json.load(open(os.path.join(pil, "cost-log.json"))).get("pilot") is True and fc.find_logs([proj]) == [os.path.join(proj, "cost-log.json")],
          "filmcost counts a film and its pilot as one film", str(fc.find_logs([proj])))
    vstate(proj, "approve", "pilot", "Owner in chat, 3 May: keep it")
    film = v.Project(proj)

    def new_sound(change):
        sc2 = json.loads(json.dumps(sc))
        change(sc2)
        json.dump(sc2, open(os.path.join(proj, "script.json"), "w"))
        film.load()
        g = v.Gate("visuals")
        v.before_full_render(film, g)
        return next((st, m) for st, m, _ in g.items if "every voice and sound" in m)
    check(new_sound(lambda x: x["lines"].pop(1))[0] == "PASS", "a pilot's yes holds when a line is cut")
    got = new_sound(lambda x: x["lines"][0].update(sfx=[{"kind": "whoosh", "at": 0}]))
    check(got[0] == "FAIL" and "sound whoosh" in got[1], "a sound added after the yes has to be heard", str(got))
    check(new_sound(lambda x: x["meta"].update(voice="am_new"))[0] == "FAIL", "and so has another voice")
    json.dump(sc, open(os.path.join(proj, "script.json"), "w"))
    check(v.risky_lines({"lines": [{"id": c, "cap": c} for c in ("The scan takes O(n) time.", "What is left is n-k.", "The x-axis (at the foot) is time.")]})
          == ["The scan takes O(n) time.", "What is left is n-k."], "code words without a digit are for the owner's ear too")
    pr.s["phase"] = "qa"
    v.GATES["qa"] = lambda _: v.Gate("qa")
    v.revalidate = lambda _: None
    with contextlib.redirect_stdout(io.StringIO()) as said:
        v.advance(pr)
    check(pr.s["phase"] == "complete" and "approve pilot" in said.getvalue(), "a pilot ends after QA and says where the owner's answer goes")


def main():
    only = sys.argv[1:]   # names of tests to run (test_captions ...); none runs them all
    known = {n for n in globals() if n.startswith("test_")}
    if set(only) - known:
        sys.exit(f"no such test: {', '.join(sorted(set(only) - known))}")
    tmp = tempfile.mkdtemp(prefix="vskills-selftest-")
    try:
        for t in (test_stale_phase, test_download_hash, test_emit, test_fresh_machine, test_managed_python,
                  test_pip_missing, test_whoosh, test_recorded_sfx, test_source_identity, test_qa_coverage, test_legibility,
                  test_captions, test_voice_cache, test_packaging, test_deliver_folder, test_voice_swap,
                  test_voice_engines, test_qa_holes, test_text_gates, test_file_server, test_segment_manifest,
                  test_shared_sync, test_frontmatter, test_themes, test_timing_pace, test_moving_text, test_sample_grid,
                  test_edge_swap, test_data_refill, test_footage, test_spoken, test_speechcheck, test_examples_teach, test_teaching_gates,
                  test_captions_on_screen, test_caption_band, test_round28, test_round29, test_round30, test_round31, test_round32,
                  test_kai_paper, test_film_checks, test_layout_gate, test_research_gates, test_script_form, test_delivery_record, test_pilot):
            if only and t.__name__ not in only:
                continue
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
