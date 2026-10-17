#!/usr/bin/env python3
"""build_sfx.py: rebuild shared/assets/sfx/ (the recorded effects music.py places) from their CC0 sources.

Run it only to change or re-pick a sound; the built files are committed, so renders never touch the network.
Each source is downloaded once, checked against its pinned SHA-256, cut, faded, resampled to 48 kHz and matched
in level to the code-built effect it replaces (so mix.py's --sfx-db balance still holds). It writes one .ogg per
effect kind plus sounds.json, which music.py reads: the file, its "hit" (seconds from the file's start to the
moment that lands on the on-screen event: the centre of its loudest 10 ms, a few ms in for a pop, the swell of a
whoosh, the top of a rise; measured on the encoded file by music.hit_of, the same measure music.py uses) and its
credit. SOUNDS.md is the human-readable copy of the credits.

Every pick is CC0, so films need no credit line. Freesound (via Openverse) has more choice, but freesound.org
refused cloud sandboxes when these were picked (HTTP 403), so the picks come from OpenGameArt and Kenney, which
were reachable. To use a Freesound recording, add it to SOURCES with its SHA-256 and run this on a laptop.

Usage: python3 tools/build_sfx.py [--cache ~/.cache/video-skills/sfx-src]   (needs numpy, soundfile, ffmpeg)
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "shared", "assets", "sfx")
sys.path.insert(0, os.path.join(ROOT, "shared", "scripts"))

SOURCES = {
    "oga-air-whoosh": {
        "url": "https://opengameart.org/sites/default/files/whoosh2_0.wav",
        "sha256": "d3fbff5bb78b289af16b2dfa29083f07ef83b0cbaff4514c48dfda16d082b468",
        "page": "https://opengameart.org/content/air-whoosh", "author": "pyranostudios", "title": "Air whoosh"},
    "kenney-interface": {
        "url": "https://kenney.nl/media/pages/assets/interface-sounds/fa43c1dd4d-1677589452/kenney_interface-sounds.zip",
        "sha256": "f2193d072726d6758a5f7871b2dcc54dcce0d5c35c6f0a62f92549b327c81232",
        "page": "https://kenney.nl/assets/interface-sounds", "author": "Kenney (kenney.nl)", "title": "Interface Sounds"},
    "kenney-impact": {
        "url": "https://kenney.nl/media/pages/assets/impact-sounds/87b4ddecda-1677589768/kenney_impact-sounds.zip",
        "sha256": "029d734af1582474edf3a694d1b0cebc97c1c152f2f39fa34d4c2bafc5de77f8",
        "page": "https://kenney.nl/assets/impact-sounds", "author": "Kenney (kenney.nl)", "title": "Impact Sounds"},
}

# kind: (source, file inside a zip or None, window in seconds or None, how it is shaped)
#   whoosh  one pass of the air whoosh loop (the second of its five swells)
#   rise    the same pass reversed and slowed, so it builds to the event instead of falling away from it
PICKS = {
    "whoosh": ("oga-air-whoosh", None, (0.88, 1.92), "one pass cut from the loop"),
    "rise": ("oga-air-whoosh", None, (0.88, 1.92), "that pass reversed, cut at its loudest point and slowed to 1.4 s"),
    "pop": ("kenney-interface", "Audio/drop_003.ogg", None, "as recorded"),
    "chime": ("kenney-interface", "Audio/glass_001.ogg", None, "as recorded"),
    "tick": ("kenney-interface", "Audio/tick_002.ogg", None, "as recorded"),
    "click": ("kenney-interface", "Audio/click_001.ogg", None, "as recorded"),
    "thud": ("kenney-impact", "Audio/impactSoft_heavy_000.ogg", None, "as recorded"),
}
SR = 48000


def fetch(name, cache):
    src = SOURCES[name]
    path = os.path.join(cache, os.path.basename(src["url"]))
    if not os.path.exists(path):
        os.makedirs(cache, exist_ok=True)
        req = urllib.request.Request(src["url"], headers={"User-Agent": "video-skills-build-sfx/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        open(path + ".part", "wb").write(data)
        os.replace(path + ".part", path)
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != src["sha256"]:
        os.remove(path)
        sys.exit(f"{src['url']} does not match its pinned SHA-256 (got {got}); deleted it. Check the source.")
    return path


def decode(blob):
    """Any audio file as float stereo at 48 kHz, via ffmpeg (handles wav, ogg and resampling in one step)."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
                       input=blob, capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def env(y, win=0.01):
    import numpy as np
    w = max(1, int(win * SR))
    p = np.convolve((y ** 2).mean(1), np.ones(w) / w, "same")
    return np.sqrt(p)


def loudness(y):
    """RMS of the loudest 50 ms: close to how loud a short effect seems (the ear sums a click's energy over ~50 ms)."""
    return float(env(y, 0.05).max())


def shape(kind, y):
    import numpy as np
    e = env(y)
    keep = np.nonzero(e > e.max() * 10 ** (-45 / 20))[0]  # trim the silence around it
    y = y[max(0, keep[0] - int(0.002 * SR)): keep[-1] + 1]
    if kind == "rise":
        y = y[::-1]
        y = y[: int(env(y).argmax() + 0.06 * SR)]  # end just past its top: a rise stops at the event, no tail
        n = int(1.4 * SR)
        x = np.linspace(0, len(y) - 1, n)
        y = np.stack([np.interp(x, np.arange(len(y)), y[:, c]) for c in range(2)], 1)
    fi, fo = min(int(0.004 * SR), len(y) // 8), min(int(0.03 * SR), len(y) // 4)  # a tick is only 20 ms long
    y[:fi] *= np.linspace(0, 1, fi)[:, None]
    y[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return y


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=os.path.expanduser("~/.cache/video-skills/sfx-src"))
    a = ap.parse_args()
    import numpy as np
    import music  # the code-built effects: each recording is matched to its level
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(787)
    manifest = {}
    for kind in music.SFX_KINDS:
        name, inner, window, how = PICKS[kind]
        path = fetch(name, a.cache)
        blob = zipfile.ZipFile(path).read(inner) if inner else open(path, "rb").read()
        y = decode(blob)
        if window:
            y = y[int(window[0] * SR): int(window[1] * SR)]
        y = shape(kind, y)
        y *= loudness(music.sfx_kind(kind, rng)) / loudness(y)
        if np.abs(y).max() > 0.95:
            y *= 0.95 / np.abs(y).max()
        out = os.path.join(OUT, f"{kind}.ogg")
        wav = io.BytesIO()
        import soundfile as sf
        sf.write(wav, y.astype(np.float32), SR, format="WAV", subtype="FLOAT")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "wav", "-i", "pipe:0", "-map_metadata", "-1",
                        "-c:a", "libvorbis", "-q:a", "6", "-fflags", "+bitexact", "-flags:a", "+bitexact", out],
                       input=wav.getvalue(), check=True)
        hit = music.hit_of(decode(open(out, "rb").read()))  # on what music.py will play: encoding can move a broad peak
        src = SOURCES[name]
        manifest[kind] = {"file": f"{kind}.ogg", "hit": round(hit, 3), "seconds": round(len(y) / SR, 3),
                          "source": src["page"], "download": src["url"] + (f" ({inner})" if inner else ""),
                          "author": src["author"], "title": src["title"], "license": "CC0-1.0", "shaping": how}
        print(f"{kind:6s} {len(y) / SR:5.2f} s  hit {hit:5.3f} s  {os.path.getsize(out) / 1024:5.1f} KB  <- {src['title']}"
              + (f" / {inner}" if inner else ""))
    json.dump(manifest, open(os.path.join(OUT, "sounds.json"), "w"), indent=1)
    open(os.path.join(OUT, "sounds.json"), "a").write("\n")
    rows = "".join(f"| {k} | `{v['file']}` | {v['title']}{' / ' + PICKS[k][1] if PICKS[k][1] else ''} | {v['author']} | "
                   f"[source]({v['source']}) | {v['shaping']} |\n" for k, v in manifest.items())
    open(os.path.join(OUT, "SOUNDS.md"), "w").write(
        "# Recorded sound effects\n\n"
        "Every file here is CC0 1.0 (public domain dedication): free to use, change and ship, no credit required.\n"
        "Built by `tools/build_sfx.py` from the pinned downloads it lists; `sounds.json` is what music.py reads.\n\n"
        "| Kind | File | Recording | Author | Where | Shaping |\n|---|---|---|---|---|---|\n" + rows +
        "\nAll were trimmed, faded (4 ms in, 30 ms out, less on the shortest), resampled to 48 kHz and matched in loudness to the\n"
        "code-built effect they replace (by their loudest 50 ms). `hit` in sounds.json is where in the file the event lands\n"
        "(the centre of its loudest 10 ms).\n")


if __name__ == "__main__":
    main()
