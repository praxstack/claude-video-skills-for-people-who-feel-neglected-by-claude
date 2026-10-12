"""Render every scene, join them into one film, and write the timeline and captions.

usage:
  python build.py                 # 1080p30 render of all scenes, then join
  python build.py --draft         # 480p15 preview
  python build.py --join-only     # skip rendering, join what is already rendered
Needs: manim (Community 0.21+), ffmpeg. Voice WAVs come from make_voice.py.
Set MEDIA=<dir> to choose where Manim writes its renders (default ./media).
"""
import glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES = ["Intro", "Problem", "Brute", "Intuition", "Approaches", "DryRun"]
MEDIA = os.environ.get("MEDIA", os.path.join(HERE, "media"))
draft = "--draft" in sys.argv
qual = ["-ql"] if draft else ["--resolution", "1920,1080", "--frame_rate", "30"]


def need_voice():
    # lc787.py skips a beat's sound when its WAV is missing, which would render a silent film
    vdir = os.path.join(HERE, "voice")
    keys = json.load(open(os.path.join(vdir, "durations.json")))
    missing = [k for k in keys if not os.path.exists(os.path.join(vdir, f"{k}.wav"))]
    if missing:
        sys.exit(f"{len(missing)} narration WAVs missing from voice/ (first: {missing[0]}.wav); "
                 "run: python make_voice.py <kokoro-v1.0.onnx> <voices-v1.0.bin>")


FONTS = ["Inter", "Inter Display", "DejaVu Sans Mono"]  # FONT, DISPLAY and MONO in lc787.py


def need_fonts():
    # Pango quietly swaps in another face when a family is missing, which shifts every tightly placed label
    try:
        import manimpango
        have = set(manimpango.list_fonts())
    except ImportError:
        try:
            out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
        except FileNotFoundError:
            return
        have = {f.strip() for line in out.splitlines() for f in line.split(",")}
    missing = [f for f in FONTS if f not in have]
    if missing:
        sys.exit(f"fonts missing: {', '.join(missing)}. Install Inter, which includes Inter Display "
                 "(https://rsms.me/inter/), and DejaVu Sans Mono (https://dejavu-fonts.github.io/)")


def render(sc):
    # a separate media dir per scene avoids races on Manim's shared text cache
    cmd = ["manim", *qual, "--media_dir", os.path.join(MEDIA, f"m_{sc}"), "lc787.py", sc]
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    return sc, r.returncode, r.stderr[-2000:]


def found(sc):
    hits = [p for p in glob.glob(os.path.join(MEDIA, f"m_{sc}", "videos", "lc787", "*", f"{sc}.mp4"))]
    want = "480p15" if draft else "1080p30"
    hits = [p for p in hits if want in p]
    if not hits:
        sys.exit(f"no render for {sc}")
    return hits[0]


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", path]).decode())


def ts(t):
    ms = round(t * 1000)   # whole milliseconds first, so a ,1000 carries into the seconds
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    if "--join-only" not in sys.argv:
        need_voice()
        need_fonts()
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
            for sc, code, err in ex.map(render, SCENES):
                print(sc, "ok" if code == 0 else "FAILED")
                if code:
                    sys.exit(err)
    files = [found(sc) for sc in SCENES]
    lst = os.path.join(HERE, "build", "concat.txt")
    with open(lst, "w") as f:
        # ffconcat quoting: a ' inside the path is written as '\''
        f.writelines("file '" + p.replace("'", "'\\''") + "'\n" for p in files)
    out = os.path.join(HERE, "lc787-manim.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out], check=True)

    timeline, offset = [], 0.0
    for sc, path in zip(SCENES, files):
        part = json.load(open(os.path.join(HERE, "build", f"timeline_{sc}.json")))
        for b in part["beats"]:
            timeline.append({"start": round(offset + b["start"], 3), "dur": b["dur"], "voice": b["voice"], "chapter": part["chapter"],
                             "key": b["key"], "text": b["text"], "spoken": b["spoken"]})
        offset += dur(path)
    json.dump(timeline, open(os.path.join(HERE, "timeline.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(HERE, "captions.srt"), "w") as f:
        for i, b in enumerate(timeline, 1):
            f.write(f"{i}\n{ts(b['start'] + 0.1)} --> {ts(b['start'] + b['dur'])}\n{b['text']}\n\n")
    print(f"wrote {out} ({offset:.1f}s), timeline.json, captions.srt")
