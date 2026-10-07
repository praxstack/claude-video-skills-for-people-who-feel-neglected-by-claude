#!/bin/bash
# sheet.sh <tool> : 3x5 overview of the review stills
d=/home/claude/work/runs/$1/stills; o=/home/claude/work/audit/sheets; mkdir -p $o
ls $d/*.{jpg,png} 2>/dev/null | sort > /tmp/claude-0/list-$1.txt
i=0; rm -f /tmp/claude-0/in-$1.txt; while read f; do echo "file '$f'" >> /tmp/claude-0/in-$1.txt; done < /tmp/claude-0/list-$1.txt
ffmpeg -loglevel error -y -f concat -safe 0 -i /tmp/claude-0/in-$1.txt -vf "scale=640:360,tile=3x5:padding=6" -frames:v 1 $o/$1.jpg && echo $o/$1.jpg
