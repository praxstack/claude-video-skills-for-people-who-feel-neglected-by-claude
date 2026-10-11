// Builds src/timeline.json from narration lengths and src/theatre-state.json from the camera shots.
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const script = JSON.parse(fs.readFileSync(path.join(root, 'src/script.json')));
const dur = JSON.parse(fs.readFileSync(path.join(root, 'src/durations.json')));
const { SHOTS } = await import(path.join(root, 'src/shots.mjs'));
// extra silence after a line: thinking time after questions, room for visuals elsewhere
const EXTRA = { s00: 1.6, s04: 0.6, s15: 0.6, s16: 0.2, s17: 1.8, s19: 1.6, s22: 1.8, s25: 1.8, s33: 0.8, s40: 1.6, s41: 1.8, s42: 0.8, s43: 3.2 };
const MIN = { s40: 10, s41: 11 };
let t = 0, lastCh = -1; const TL = [];
for (const s of script) {
  const lead = s.ch !== lastCh ? (s.ch === 0 ? 0.6 : 1.5) : 0.15; lastCh = s.ch;
  const audio = dur[s.id];
  const d = Math.max(lead + audio + 0.55 + (EXTRA[s.id] || 0), MIN[s.id] || 0);
  TL.push({ id: s.id, ch: s.ch, start: +t.toFixed(3), dur: +d.toFixed(3), voiceAt: +(t + lead).toFixed(3), audio, text: s.text });
  t += d;
}
fs.writeFileSync(path.join(root, 'src/timeline.json'), JSON.stringify(TL, null, 1));
const total = t;
// Theatre.js project state: one sheet "Film", one object "Camera", keyframed tracks
const SC = Object.fromEntries(TL.map(s => [s.id, s]));
const keys = SHOTS.map(([id, off, pos, tgt, fov, ease]) => ({ time: off < 0 ? SC[id].start + SC[id].dur + off : SC[id].start + off, pos, tgt, fov, ease }))
  .sort((a, b) => a.time - b.time);
const props = { 'pos.x': k => k.pos[0], 'pos.y': k => k.pos[1], 'pos.z': k => k.pos[2], 'target.x': k => k.tgt[0], 'target.y': k => k.tgt[1], 'target.z': k => k.tgt[2], 'fov': k => k.fov };
const H = { io: [0.35, 1, 0.65, 0], soft: [0.6, 1, 0.45, 0] };
const trackData = {}, trackIdByPropPath = {};
let n = 0;
for (const [p, get] of Object.entries(props)) {
  const tid = 'track_' + p.replace('.', '_'), pp = JSON.stringify(p.split('.'));
  trackIdByPropPath[pp] = tid;
  trackData[tid] = { type: 'BasicKeyframedTrack', __debugName: 'Camera:' + pp, keyframes: keys.map((k, i) => {
    const nxt = keys[i + 1];
    // incoming handle from this key's ease, outgoing handle from the next key's ease
    const inH = H[k.ease].slice(0, 2), outH = nxt ? H[nxt.ease].slice(2) : [0.65, 0];
    return { id: 'kf' + (n++), position: +k.time.toFixed(3), connectedRight: true, handles: [...inH, ...outH], type: 'bezier', value: get(k) };
  }) };
}
const state = { sheetsById: { Film: { staticOverrides: { byObject: {} }, sequence: { subUnitsPerUnit: 30, length: +total.toFixed(3), type: 'PositionalSequence', tracksByObject: { Camera: { trackData, trackIdByPropPath } } } } }, definitionVersion: '0.4.0', revisionHistory: ['lc787-generated'] };
fs.writeFileSync(path.join(root, 'src/theatre-state.json'), JSON.stringify(state, null, 1));
console.log('scenes', TL.length, 'total', total.toFixed(2), 's  keys', keys.length);
