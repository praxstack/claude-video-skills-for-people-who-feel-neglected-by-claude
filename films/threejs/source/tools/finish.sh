#!/bin/sh
# Mux the rendered video with the soundtrack and export the deliverables.
# Usage: sh tools/finish.sh [outdir]   (default: out/). Stops at the first failing step.
set -e
O=$(mkdir -p "${1:-out}" && cd "${1:-out}" && pwd)   # absolute, so it still points there after the cd
cd "$(dirname "$0")/.."
# the bundle below replaces $O/source, so an outdir whose source/ is this project would delete it
[ "$(cd "$O" && pwd -P)/source" != "$(pwd -P)" ] || { echo "finish.sh: pick an outdir other than this project's parent" >&2; exit 1; }
# and one inside src/ or tools/ would be written into the folders it copies: src/timeline.json overwritten, then src copied into itself
case "$(cd "$O" && pwd -P)/" in "$(pwd -P)/src/"* | "$(pwd -P)/tools/"*) echo "finish.sh: pick an outdir outside src/ and tools/" >&2; exit 1 ;; esac
# and it only replaces a source/ it made itself (marked by source/.finish-sh), never another folder's source/
if { [ -e "$O/source" ] || [ -L "$O/source" ]; } && [ ! -f "$O/source/.finish-sh" ]; then
  echo "finish.sh: $O/source exists and was not written by finish.sh, so it is left alone; move it or pick another outdir" >&2; exit 1
fi
ffmpeg -loglevel error -y -i build/video.mp4 -i build/mix.wav -map 0:v -map 1:a -c:v copy -af loudnorm=I=-16:TP=-1.5 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$O/cheapest-flights-threejs.mp4"
ffmpeg -loglevel error -y -i build/music.wav -c:a aac -b:a 128k "$O/music.m4a"
# the outdir reaches node through the environment, so a path with a quote in it cannot break the script
O="$O" node -e "
const T=require('./src/timeline.json'), S=require('./src/script.json'), fs=require('fs');
const names=['Intro','Problem','Brute force','Intuition','Approaches','C++ and dry run'];
fs.writeFileSync(process.env.O+'/timeline.json', JSON.stringify(T.map((s,i)=>({start:s.start,dur:s.dur,chapter:names[s.ch],text:s.text,voiceAt:s.voiceAt,audio:s.audio,say:S[i].say||S[i].text})),null,1));
const ts=x=>{const ms=Math.round(x*1000),p=(n,w=2)=>String(n).padStart(w,'0');return p(Math.floor(ms/3600000))+':'+p(Math.floor(ms/60000)%60)+':'+p(Math.floor(ms/1000)%60)+','+p(ms%1000,3);};
fs.writeFileSync(process.env.O+'/captions.srt', T.map((s,i)=>(i+1)+'\n'+ts(s.voiceAt)+' --> '+ts(s.start+s.dur-0.1)+'\n'+s.text+'\n').join('\n'));
"
# the voice-swap helper sits beside source/ in the delivered folder
if [ -f ../add_voice_edge.py ]; then cp ../add_voice_edge.py "$O/add_voice_edge.py"; else echo "note: ../add_voice_edge.py not found, so it was not copied" >&2; fi
rm -rf "$O/source" && mkdir -p "$O/source" && : > "$O/source/.finish-sh" && cp -r src tools package.json "$O/source/" && rm -f "$O/source/tools/bench.mjs" "$O/source/tools/bench2.mjs"
# one frame every 8 s, four across, with as many rows as the (possibly rebuilt) film needs
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$O/cheapest-flights-threejs.mp4")
ROWS=$(awk -v d="$D" 'BEGIN { n = int(d / 8) + 1; print int((n + 3) / 4) }')
ffmpeg -loglevel error -y -i "$O/cheapest-flights-threejs.mp4" -vf "fps=1/8,scale=480:-1,tile=4x$ROWS" -frames:v 1 "$O/contact-sheet.png"
ls -la "$O"
