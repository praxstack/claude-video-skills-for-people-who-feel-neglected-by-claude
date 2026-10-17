import {SCENES} from './src/script.ts';
import fs from 'node:fs';
const out = [];
for (const sc of SCENES) sc.beats.forEach((b, i) => {
  const say = b.say ?? b.text;
  if (!b.say && /[→∞≤\[\]^·()]/.test(b.text)) console.error('WARN symbols without say:', sc.id, i, b.text);
  out.push({key: `${sc.id}.${i}`, say});
});
fs.writeFileSync('voice/beats.json', JSON.stringify(out, null, 1));
console.log(out.length, 'beats');
