#!/usr/bin/env python3
"""sync_shared.py: copy the shared pipeline into every skill so each skill folder is self-contained.

A skill is installed on its own (one folder under ~/.claude/skills or uploaded as a .skill file), so it cannot
reach ../shared. This copies:
  shared/scripts/*       -> skills/<name>/scripts/       (tool-specific scripts in that folder are left alone)
  shared/references/*    -> skills/<name>/references/    (the tool guide <tool>-guide.md is left alone)
  examples/*             -> skills/<name>/assets/examples/

Usage:
  python3 tools/sync_shared.py            copy into every skill
  python3 tools/sync_shared.py --check    exit 1 if any skill's copy differs from shared/ (for CI)
"""
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = [("shared/scripts", "scripts"), ("shared/references", "references"), ("examples", "assets/examples")]
IGNORE = {"__pycache__", ".DS_Store"}


def files(base):
    for dp, dns, fns in os.walk(base):
        dns[:] = [d for d in dns if d not in IGNORE]
        for f in fns:
            if f not in IGNORE and not f.endswith(".pyc"):
                full = os.path.join(dp, f)
                yield os.path.relpath(full, base), full


def main():
    check = "--check" in sys.argv
    skills_dir = os.path.join(ROOT, "skills")
    skills = sorted(d for d in os.listdir(skills_dir) if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md"))
                    or os.path.isdir(os.path.join(skills_dir, d, "assets")))
    stale = []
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
        print(("checked " if check else "synced  ") + sk)
    if stale:
        print("out of date:\n  " + "\n  ".join(stale))
        sys.exit(1)


if __name__ == "__main__":
    main()
