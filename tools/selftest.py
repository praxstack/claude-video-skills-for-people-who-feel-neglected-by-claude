#!/usr/bin/env python3
"""selftest.py: regression tests for defects the 2026-10-07 audit found and fixed (run in CI, no network).

  stale phase      a finished phase whose gate no longer passes sends the project back to it (vstate.py)
  model download   a download that does not match its pinned SHA-256 is refused and deleted (voice.py)
  timing emit      caption text cannot break out of the generated timing.py (voice.py)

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


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(S, name + ".py"))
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


def main():
    tmp = tempfile.mkdtemp(prefix="vskills-selftest-")
    try:
        test_stale_phase(tmp)
        test_download_hash(tmp)
        test_emit(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        sys.exit(f"{len(FAILS)} failed")
    print("all passed")


if __name__ == "__main__":
    main()
