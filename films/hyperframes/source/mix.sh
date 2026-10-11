#!/usr/bin/env bash
# Mix narration + music + whooshes and mux onto the silent render.
# Usage: ./mix.sh <silent.mp4> <out.mp4>
set -euo pipefail
in="$1"; out="$2"; here="$(cd "$(dirname "$0")" && pwd)"
# music bed + whooshes at their final levels (also shipped as audio/bed.m4a for re-voicing)
ffmpeg -v error -y -i "$here/audio/music.wav" -i "$here/audio/sfx.wav" -filter_complex \
  "[0:a]volume=-14dB[m];[1:a]volume=-13dB[s];[m][s]amix=inputs=2:normalize=0[b]" -map "[b]" -c:a aac -b:a 192k "$here/audio/bed.m4a"
ffmpeg -v error -y -i "$in" -i "$here/audio/narration.wav" -i "$here/audio/bed.m4a" -filter_complex \
  "[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=7dB[v];[v][2:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -movflags +faststart -shortest "$out"
echo "wrote $out"
