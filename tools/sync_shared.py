#!/usr/bin/env python3
"""sync_shared.py: copy the shared pipeline into every skill so each skill folder is self-contained.

A skill is installed on its own (one folder under ~/.claude/skills or uploaded as a .skill file), so it cannot
reach ../shared. This copies:
  shared/scripts/*       -> skills/<name>/scripts/       (tool-specific scripts in that folder are left alone)
  shared/references/*    -> skills/<name>/references/    (the tool guide <tool>-guide.md is left alone)
  examples/*             -> skills/<name>/assets/examples/
  shared/assets/sfx/*    -> skills/<name>/assets/sfx/          (the recorded effects music.py places)

tools/shared_manifest.txt lists every path sync has placed in a skill (one per line, relative to skills/<name>/).
Sync rewrites it and deletes copies whose shared source is gone; --check fails on a differing copy, on an orphan
copy (listed in the manifest, missing in shared/, still in a skill) and on a manifest that does not match shared/.

Usage:
  python3 tools/sync_shared.py            copy into every skill, remove orphan copies, rewrite the manifest
  python3 tools/sync_shared.py --check    exit 1 if any skill's copy differs from shared/ or an orphan remains (CI)
"""
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = [("shared/scripts", "scripts"), ("shared/references", "references"), ("examples", "assets/examples"),
         ("shared/assets/sfx", "assets/sfx")]
IGNORE = {"__pycache__", ".DS_Store"}


def files(base):
    for dp, dns, fns in os.walk(base):
        dns[:] = [d for d in dns if d not in IGNORE]
        for f in fns:
            if f not in IGNORE and not f.endswith(".pyc"):
                full = os.path.join(dp, f)
                yield os.path.relpath(full, base), full


MANIFEST = os.path.join(ROOT, "tools", "shared_manifest.txt")


def inventory():
    """Paths (relative to a skill folder) that shared/ currently provides."""
    out = set()
    for src, dst in PAIRS:
        for rel, _ in files(os.path.join(ROOT, src)):
            out.add(os.path.join(dst, rel))
    return out


def read_manifest():
    if not os.path.exists(MANIFEST):
        return None
    return {ln.strip() for ln in open(MANIFEST, encoding="utf-8") if ln.strip() and not ln.startswith("#")}


def main():
    check = "--check" in sys.argv
    skills_dir = os.path.join(ROOT, "skills")
    skills = sorted(d for d in os.listdir(skills_dir) if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md"))
                    or os.path.isdir(os.path.join(skills_dir, d, "assets")))
    current = inventory()
    listed = read_manifest()
    stale, orphans = [], []
    if listed is None:
        if check:
            print("tools/shared_manifest.txt is missing: run python3 tools/sync_shared.py and commit it")
            sys.exit(1)
        listed = set()
    gone = listed - current  # shared files removed since the last sync: their copies are orphans
    for sk in skills:
        for src, dst in PAIRS:
            for rel, full in files(os.path.join(ROOT, src)):
                target = os.path.join(skills_dir, sk, dst, rel)
                if os.path.exists(target) and filecmp.cmp(full, target, shallow=False):
                    continue
                if check:
                    stale.append(os.path.relpath(target, ROOT))
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(full, target)
        for rel in sorted(gone):
            target = os.path.join(skills_dir, sk, rel)
            if not os.path.lexists(target):
                continue
            if check:
                orphans.append(os.path.relpath(target, ROOT))
            else:
                os.remove(target)
                print(f"removed orphan {os.path.relpath(target, ROOT)}")
        print(("checked " if check else "synced  ") + sk)
    manifest_off = check and listed != current
    if not check:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            f.write("# written by tools/sync_shared.py: every path it places in each skill folder; do not edit by hand\n")
            f.write("".join(p + "\n" for p in sorted(current)))
    if manifest_off:
        print("tools/shared_manifest.txt does not match shared/: run python3 tools/sync_shared.py and commit it")
    if stale or orphans or manifest_off:
        if stale:
            print("out of date:\n  " + "\n  ".join(stale))
        if orphans:
            print("orphan copies (their shared source is gone; run sync to remove them):\n  " + "\n  ".join(orphans))
        sys.exit(1)


if __name__ == "__main__":
    main()
