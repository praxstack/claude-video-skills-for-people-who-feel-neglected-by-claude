#!/bin/sh
# Renders the film in two halves (each under the 2h job limit here), then joins them.
cd "$(dirname "$0")/.."
END=$(node -e "const T=require('./src/timeline.json');const l=T.at(-1);console.log((l.start+l.dur).toFixed(3))")
MID=$(node -e "console.log(($END / 2).toFixed(3))")   # halfway, so a shorter or longer narration still splits evenly
node tools/render.mjs --workers 3 --from 0 --to $MID --out build/partA.mp4 || exit 1
node tools/render.mjs --workers 3 --from $MID --to $END --out build/partB.mp4 || exit 1
printf "file 'partA.mp4'\nfile 'partB.mp4'\n" > build/parts.txt   # ffconcat resolves these beside parts.txt, so the checkout path never enters the list
ffmpeg -loglevel error -y -f concat -safe 0 -i build/parts.txt -c copy build/video.mp4 && echo joined
