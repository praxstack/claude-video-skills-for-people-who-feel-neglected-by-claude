#!/usr/bin/env bash
# install.sh: install the video skills for Claude Code.
#
#   ./install.sh                 install every skill into ~/.claude/skills/
#   ./install.sh gsap-video      install only the named skills
#   ./install.sh --project       install into ./.claude/skills/ of the current project instead
#
# For claude.ai, upload dist/<name>.skill in the Skills section of settings instead
# (build them with: python3 tools/build_dist.py).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="${HOME}/.claude/skills"
names=()
for a in "$@"; do
  case "$a" in
    --project) dest="$(pwd)/.claude/skills" ;;
    -h|--help) sed -n 2,9p "$0"; exit 0 ;;
    *) names+=("$a") ;;
  esac
done
python3 "$here/tools/sync_shared.py" >/dev/null
if [ ${#names[@]} -eq 0 ]; then
  for d in "$here"/skills/*/; do names+=("$(basename "$d")"); done
fi
mkdir -p "$dest"
for n in "${names[@]}"; do
  src="$here/skills/$n"
  [ -f "$src/SKILL.md" ] || { echo "no such skill: $n" >&2; exit 1; }
  rm -rf "${dest:?}/$n"
  mkdir -p "$dest/$n"
  # copy without dependencies or renders; the skill installs what it needs on first use
  (cd "$src" && tar --exclude=node_modules --exclude=__pycache__ --exclude=.venv --exclude='*.mp4' -cf - .) | (cd "$dest/$n" && tar -xf -)
  echo "installed $n -> $dest/$n"
done
cat <<EOF

Requirements on this machine: python3 (3.10+), ffmpeg, node (18+), and Chromium or Chrome.
The first video downloads the Kokoro voice model (~330 MB) to ~/.cache/kokoro.
Try: "Make a video explaining LeetCode 787 (Cheapest Flights Within K Stops) with GSAP."
EOF
