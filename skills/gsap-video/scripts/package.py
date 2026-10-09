#!/usr/bin/env python3
"""package.py: assemble the deliverable folder from a project that passed QA.

Copies into the deliver folder (default <project>/deliver, or --to <dir>):
  <slug>.mp4           the exact file that passed QA (checked by hash)
  captions.srt         from timing.json
  timeline.json        every line's start, duration, chapter, caption and spoken text
  NOTES.md             your project NOTES.md (tool + versions, voice, style, re-render commands, limits)
  contact-sheet.png    from qa/
  bed.m4a              music + effects without voice
  edge_voice_swap.py   re-voice on a laptop with any Microsoft neural voice
  voice/narration.wav  the narration that source/'s preview and editor play
  source/              the re-renderable project (brief, script, timing, scene code; no node_modules or caches)

Usage: python3 package.py --project . [--to /path/to/share/folder]
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = {"node_modules", "media", "build", "dist", "out", ".cache", "__pycache__", ".venv", "venv", "stills",
        "segments", ".parcel-cache", ".vite", "output", "renders", ".git"}


def sha(path, n=16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def symlinks_under(src):
    """Symlinks anywhere in the source tree (outside the skipped caches): copying through them would put files
    from outside the project into a folder meant to be shared."""
    out = []
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in SKIP]
        for n in dn + fn:
            if os.path.islink(os.path.join(dp, n)):
                out.append(os.path.relpath(os.path.join(dp, n), src))
    return out


def unsafe_dest(root, dest, inside):
    """Why the deliver folder must not be written to, or None. Checked before anything is copied: the folder is
    emptied and refilled, so a symlink in its path would redirect deletes and writes outside the project.
    A relative deliver path (the default) must resolve inside the project; an absolute one the user chose with --to
    may live anywhere, but neither the folder nor its source/ may be a symlink."""
    sd = os.path.join(dest, "source")
    for p in (dest, sd):
        if os.path.islink(p):
            return f"{p} is a symlink; refusing to delete or write through it"
    if inside:
        real_root, real_dest = os.path.realpath(root), os.path.realpath(dest)
        if os.path.commonpath([real_root, real_dest]) != real_root:
            return f"the deliver folder resolves outside the project ({real_dest}); refusing to write there"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--to", default=None, help="deliver folder (recorded in the state as config.deliver)")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    sp = os.path.join(root, ".video-state.json")
    st = json.load(open(sp))
    slug, cfg = st["slug"], st["config"]
    if a.to:
        cfg["deliver"] = os.path.abspath(a.to)
        json.dump(st, open(sp, "w"), indent=1, ensure_ascii=False)
    dest = cfg.get("deliver", "deliver")
    inside = not os.path.isabs(dest)
    dest = dest if os.path.isabs(dest) else os.path.join(root, dest)
    why = unsafe_dest(root, dest, inside)
    if why:
        sys.exit(why)
    final = os.path.join(root, cfg.get("final", f"out/{slug}.mp4"))
    rep = json.load(open(os.path.join(root, "qa", "report.json")))
    if rep.get("video_sha") != sha(final) or not rep.get("pass"):
        sys.exit("the final video has not passed QA in its current form; run qa.py first")
    notes = os.path.join(root, "NOTES.md")
    if not os.path.exists(notes):
        sys.exit("write NOTES.md first (start from: python3 vstate.py notes-md > NOTES.md, then fill it in)")
    if "fill in" in open(notes, encoding="utf-8").read():
        sys.exit("NOTES.md still has '(fill in)' placeholders")
    os.makedirs(dest, exist_ok=True)

    shutil.copy2(final, os.path.join(dest, f"{slug}.mp4"))
    sys.path.insert(0, HERE)
    import captions
    tm = json.load(open(os.path.join(root, "timing.json"), encoding="utf-8"))
    captions.write_srt(tm, os.path.join(dest, "captions.srt"))
    for src, name in [("timeline.json", "timeline.json"), ("NOTES.md", "NOTES.md"), ("qa/contact-sheet.png", "contact-sheet.png"),
                      ("audio/bed.m4a", "bed.m4a")]:
        shutil.copy2(os.path.join(root, src), os.path.join(dest, name))
    shutil.copy2(os.path.join(HERE, "edge_voice_swap.py"), os.path.join(dest, "edge_voice_swap.py"))

    src = os.path.join(root, cfg.get("source", "source"))
    links = symlinks_under(src)
    if links:
        sys.exit("the scene source holds symlinks, which would copy files from outside the project into the deliverable; "
                 "replace them with real files: " + ", ".join(links[:5]))
    sd = os.path.join(dest, "source")
    if os.path.isdir(sd):
        shutil.rmtree(sd)  # unsafe_dest() already refused a symlinked deliver/ or deliver/source
    shutil.copytree(src, sd, symlinks=True, ignore=lambda d, names: [n for n in names if n in SKIP or n.endswith((".mp4", ".mov"))])
    for f in ("brief.md", "script.json", "timing.json"):
        shutil.copy2(os.path.join(root, f), os.path.join(sd, f))
    if os.path.exists(os.path.join(root, "script.template.json")):  # a data clip's narration template (motion_fill.py)
        shutil.copy2(os.path.join(root, "script.template.json"), os.path.join(sd, "script.template.json"))
    vs = os.path.join(sd, "pipeline")
    os.makedirs(vs, exist_ok=True)
    for f in sorted(os.listdir(HERE)):  # the whole pipeline, including the skill's own render scripts
        if f.endswith((".py", ".mjs", ".js", ".sh")):
            shutil.copy2(os.path.join(HERE, f), os.path.join(vs, f))
    kit = os.path.join(os.path.dirname(HERE), "tool.json")  # the kit's settings, which captions.py reads (rich_captions)
    if os.path.isfile(kit):
        shutil.copy2(kit, os.path.join(vs, "tool.json"))
    nar = os.path.join(root, "voice", "narration.wav")  # source/ pages play ../voice/narration.wav (preview, editor)
    if os.path.isfile(nar):
        vd = os.path.join(dest, "voice")
        out = os.path.join(vd, "narration.wav")
        # a symlink at voice/ or voice/narration.wav would send the copy outside the deliver folder: remove the
        # link itself (never what it points to) and write a real folder and file in its place
        if os.path.islink(vd):
            os.unlink(vd)
        os.makedirs(vd, exist_ok=True)
        if os.path.islink(out):
            os.unlink(out)
        shutil.copy2(nar, out)
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(sd) for f in fs)
    print(f"delivered to {dest}  (source {size / 1e6:.1f} MB)")
    for f in sorted(os.listdir(dest)):
        print("  ", f)


if __name__ == "__main__":
    main()
