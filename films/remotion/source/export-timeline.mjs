import {buildTimeline, CHAPTERS} from './src/script.ts';
import fs from 'node:fs';
const durs = JSON.parse(fs.readFileSync('src/durations.json', 'utf8'));
const TL = buildTimeline(durs);
const out = [];
for (const s of TL) s.beats.forEach((b) => out.push({start: +(s.start + b.at).toFixed(3), chapter: s.chapter + 1, chapter_name: CHAPTERS[s.chapter], scene: s.id, key: b.key, text: b.text, say: b.say}));
out.forEach((e, i) => { const end = i + 1 < out.length ? out[i + 1].start : TL.at(-1).start + TL.at(-1).dur; e.dur = +(end - e.start).toFixed(3); });
fs.writeFileSync('out/timeline.json', JSON.stringify(out, null, 1));
console.log(out.length, 'lines; total', (TL.at(-1).start + TL.at(-1).dur).toFixed(2), 's');
