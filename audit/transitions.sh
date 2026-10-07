#!/bin/bash
# transitions.sh <tool> <mp4> : one strip per chapter change, 12 frames from 1.2 s before the
# first line of the chapter to 1.0 s after it (every 0.2 s), so a card covering content or a
# one-frame pop shows up. Chapter starts come from deliver/timeline.json (first line per chapter).
set -u
t=$1; mp4=$2
o=${OUT:-/home/claude/work/audit/transitions}; mkdir -p $o
tl=/home/claude/work/runs/$t/deliver/timeline.json
[ -f "$tl" ] || tl=/home/claude/work/runs/$t/timeline.json
python3 - "$tl" <<'EOF' > /tmp/claude-0/ch-$t.txt
import json, sys
tl = json.load(open(sys.argv[1]))
seen = []
for l in tl:
    if l["chapter"] not in seen:
        seen.append(l["chapter"]); print(len(seen) - 1, l["start"], l["chapter"].replace(" ", "_"))
EOF
while read n start name; do
  [ "$n" = "0" ] && continue
  from=$(python3 -c "print(max(0,$start-1.2))")
  ffmpeg -nostdin -loglevel error -y -ss $from -t 2.4 -i "$mp4" -vf "fps=5,scale=480:270,tile=6x2:padding=4:margin=4" -frames:v 1 $o/$t-ch$n.jpg \
    && echo "$o/$t-ch$n.jpg  ($name at ${start}s, frames from ${from}s)"
done < /tmp/claude-0/ch-$t.txt
