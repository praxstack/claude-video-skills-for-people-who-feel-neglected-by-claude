import {buildTimeline, CHAPTERS} from './src/script.ts';
import fs from 'node:fs';
const durs = JSON.parse(fs.readFileSync('src/durations.json', 'utf8'));
const TL = buildTimeline(durs);
const out = [];
for (const s of TL) s.beats.forEach((b) => out.push({start: +(s.start + b.at).toFixed(3), chapter: s.chapter + 1, chapter_name: CHAPTERS[s.chapter], scene: s.id, key: b.key, text: b.text, say: b.say, speech: +(b.end - b.at).toFixed(3)}));
out.forEach((e, i) => { const end = i + 1 < out.length ? out[i + 1].start : TL.at(-1).start + TL.at(-1).dur; e.dur = +(end - e.start).toFixed(3); });
fs.mkdirSync('out', {recursive: true});   // the render makes it too, but this can run first
fs.writeFileSync('out/timeline.json', JSON.stringify(out, null, 1));
// the captions sidecar: each line from its start for up to 8 s, as the delivered captions.srt
const ts = (x) => { const ms = Math.round(x * 1000), p = (n, w = 2) => String(n).padStart(w, '0');
  return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`; };
fs.writeFileSync('out/captions.srt', out.map((e, i) => `${i + 1}\n${ts(e.start)} --> ${ts(e.start + Math.min(e.dur, 8))}\n${e.text}\n`).join('\n'));
console.log(out.length, 'lines; total', (TL.at(-1).start + TL.at(-1).dur).toFixed(2), 's');
