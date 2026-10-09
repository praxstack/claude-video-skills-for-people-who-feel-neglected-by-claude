#!/usr/bin/env python3
"""build_dist.py: sync the shared pipeline, validate every skill and zip each one into dist/<name>.skill.

A .skill file is a zip of one skill folder. Upload it to claude.ai (Skills settings), or unzip it into
~/.claude/skills/ for Claude Code (install.sh does that straight from the repo).

Usage: python3 tools/build_dist.py [skill-name ...]
"""
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", "build", "dist", "out", "media", ".cache", ".vite",
             "segments", "stills", ".git"}
SKIP_EXT = (".pyc", ".mp4", ".mov", ".webm", ".DS_Store")
ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        if re.match(r"^[A-Za-z_-]+:", line):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


FALLBACK_USED = False


def yaml_errors(text):
    """Strict YAML problems in the frontmatter. Claude Code reads it leniently, but strict parsers (the skills
    CLI, uploads) reject a plain value containing ": " (hyperframes and revideo did, until 2026-10-07)."""
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return []
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml is not None:
        try:
            d = yaml.safe_load(m.group(1))
            return [] if isinstance(d, dict) else ["frontmatter is not a YAML mapping"]
        except yaml.YAMLError as e:
            return [f"frontmatter is not valid YAML: {str(e).splitlines()[0]}"]
    global FALLBACK_USED
    FALLBACK_USED = True
    errs = []
    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_-]+):[ \t]*(.*)$", line)
        if not km or not km.group(2) or km.group(2)[0] in "|>":
            continue
        v = km.group(2)
        if v[0] in "\"'":
            q = v[0]
            body = v[1:]
            # a quoted scalar ends with the same quote (an inner quote is doubled for ' or backslash-escaped for ")
            ok = (re.fullmatch(r'(?:[^"\\]|\\.)*"', body) if q == '"' else re.fullmatch(r"(?:[^']|'')*'", body))
            if not ok:
                errs.append(f"frontmatter {km.group(1)!r}: unterminated or badly escaped {q}-quoted value")
            continue
        if ": " in v or v.endswith(":") or " #" in v or v[0] in "-?:,[]{}#&*!%@`":
            errs.append(f"frontmatter {km.group(1)!r} needs quotes: a plain YAML value cannot contain ': ' or ' #'")
    return errs


def validate(path):
    """The same rules the skill-creator validator and the claude.ai upload apply."""
    errs = []
    md = os.path.join(path, "SKILL.md")
    if not os.path.exists(md):
        return ["SKILL.md missing"]
    fm = frontmatter(open(md, encoding="utf-8").read())
    if fm is None:
        return ["no YAML frontmatter"]
    if set(fm) - ALLOWED_KEYS:
        errs.append(f"unexpected frontmatter keys {sorted(set(fm) - ALLOWED_KEYS)}")
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", name) or len(name) > 64:
        errs.append(f"bad name {name!r}")
    if name != os.path.basename(path):
        errs.append(f"name {name!r} differs from folder {os.path.basename(path)!r}")
    if not desc or len(desc) > 1024 or "<" in desc or ">" in desc:
        errs.append(f"description missing, over 1024 chars, or has angle brackets ({len(desc)} chars)")
    errs += yaml_errors(open(md, encoding="utf-8").read())
    if "{{" in open(md, encoding="utf-8").read():
        errs.append("unfilled {{...}} placeholder in SKILL.md")
    nested = [os.path.join(dp, "SKILL.md") for dp, dns, fns in os.walk(path)
              if "SKILL.md" in fns and dp != path and not (set(os.path.relpath(dp, path).split(os.sep)) & SKIP_DIRS)]
    if nested:
        errs.append(f"nested SKILL.md files: {nested}")
    return errs


def main():
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sync_shared.py")], check=True)
    skills_dir = os.path.join(ROOT, "skills")
    names = sys.argv[1:] or sorted(d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d)))
    dist = os.path.join(ROOT, "dist")
    os.makedirs(dist, exist_ok=True)
    bad = 0
    for n in names:
        p = os.path.join(skills_dir, n)
        errs = validate(p)
        if errs:
            bad += 1
            print(f"FAIL {n}: " + "; ".join(errs))
            continue
        out = os.path.join(dist, f"{n}.skill")
        count = 0
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for dp, dns, fns in os.walk(p):
                dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
                for f in sorted(fns):
                    if f.endswith(SKIP_EXT):
                        continue
                    full = os.path.join(dp, f)
                    z.write(full, os.path.relpath(full, skills_dir))
                    count += 1
        print(f"ok   {n}: {count} files, {os.path.getsize(out) / 1e6:.2f} MB -> dist/{n}.skill")
    if FALLBACK_USED:
        print("note: PyYAML is not installed, so the frontmatter was checked with the built-in fallback (quoted values"
              " terminated, plain values without ': ' or ' #'); install pyyaml for the full parser, as CI does")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
