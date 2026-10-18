// timing.js: helpers that turn narration line ids into seconds. Every time in src/film/shots.js comes from here,
// so the picture follows the voice: re-voice, rebuild, and every keyframe moves with its line.
//
//   T.at('p3')          the moment the voice starts line p3
//   T.at('p3', 0.5)     halfway through the spoken words of p3
//   T.after('p3', 0.2)  0.2 s after the voice of p3 finishes (think pauses start here)
//   T.start('p3') / T.end('p3')   the line's whole slot (lead, voice, pad, think)
//   T.word('p4', 'seven hundred')  when that phrase is spoken (estimated from its position in the voiced text, `spoken` or else `say`)
//   T.think('q1')       { t, dur }: the silent pause after a question
//   T.chapter(2)        { n, name, start, end }
// a phrase written as in `say` ("0.5"): its place in the voice ("zero point five"), by the line's sayMap
const fromSay = (l, q, n, end = false, whole = false) => {
  // (a whole number or word first: "5" is not the 5 inside "1.5"; with `end`, where the phrase ends in the voice)
  const say = String(l.say || '').toLowerCase(), w = (c) => /[a-z0-9]/.test(c || '');
  let j = -1;
  for (let k = say.indexOf(q); k >= 0 && j < 0; k = say.indexOf(q, k + 1))
    if (!(w(q[0]) && (w(say[k - 1]) || say[k - 1] === '.')) && !(w(q[q.length - 1]) && w(say[k + q.length]))) j = k;
  if (j < 0 && !whole) j = say.indexOf(q);   // (with `whole`, a whole match only)
  if (j < 0 || !Array.isArray(l.sayMap)) return -1;
  if (end) { const e = j + q.length; for (const [x, y] of l.sayMap) if (x >= e) return Math.max(0, y - (x - e)); return n; }
  let a = 0, b = 0;
  for (const [x, y] of l.sayMap) if (x <= j) { a = x; b = y; }
  return Math.min(Math.max(0, n - 1), b + (j - a));
};
// where the voice says `q` (s: the voiced text, in lower case): at the place `say` has it, through sayMap ("five"
// in "5 then five" is the second one), else the first place the voice has it ("zero point five"); a whole word or
// number first ("5" is not the 5 in "15")
const voicedAt = (l, q, s) => {
  if (!q) return 0;
  const m = fromSay(l, q, s.length, false, true), w = (c) => /[a-z0-9]/.test(c || '');
  const whole = (k) => !(w(q[0]) && (w(s[k - 1]) || (s[k - 1] === '.' && /\d/.test(s[k - 2] || ''))))
    && !(w(q[q.length - 1]) && w(s[k + q.length]));
  let best = -1, first = -1;
  for (let k = s.indexOf(q); k >= 0; k = s.indexOf(q, k + 1)) {
    if (first < 0) first = k;
    if (!whole(k)) continue;
    if (m < 0) return k;
    if (best < 0 || Math.abs(k - m) < Math.abs(best - m)) best = k;
  }
  // (a part of a word in `say` too, as "1.5" in "1.5s", only when the voice has the phrase nowhere whole:
  // "point" in "Endpoint returns 0.5" is the voiced "zero point five")
  if (m < 0) { const p = fromSay(l, q, s.length); return p >= 0 ? p : first; }
  return best >= 0 && Math.abs(best - m) <= Math.max(6, q.length) ? best : m;
};
export function timeline(TIMING) {
  const byId = new Map(TIMING.lines.map((l) => [l.id, l]));
  const line = (id) => {
    const l = byId.get(id);
    if (!l) throw new Error(`shots: unknown line id "${id}". Lines in timing.js: ${[...byId.keys()].join(', ')}`);
    return l;
  };
  const T = {
    total: TIMING.total, fps: TIMING.fps || 30, title: TIMING.title || "", hash: TIMING.hash, lines: TIMING.lines, chapters: TIMING.chapters, scenes: TIMING.scenes,
    line, has: (id) => byId.has(id),
    at: (id, frac = 0) => line(id).voiceAt + frac * line(id).voiceDur,
    after: (id, sec = 0) => line(id).voiceAt + line(id).voiceDur + sec,
    start: (id, sec = 0) => line(id).start + sec,
    end: (id, sec = 0) => line(id).end + sec,
    dur: (id) => line(id).voiceDur,
    think: (id) => ({ t: line(id).voiceAt + line(id).voiceDur, dur: line(id).think || 0 }),
    word(id, phrase) {
      const l = line(id), say = String(l.spoken || l.say).toLowerCase();  // as voiced
      const i = voicedAt(l, phrase.toLowerCase(), say);   // as in `say` ("0.5") or as voiced
      if (i < 0) throw new Error(`shots: T.word: "${phrase}" is not in the say text of ${id} as voiced: "${l.spoken || l.say}"`);
      return l.voiceAt + l.voiceDur * (i / Math.max(1, say.length));
    },
    chapter(n) {
      const c = TIMING.chapters.find((x) => x.n === n);
      if (!c) throw new Error(`shots: no chapter ${n}`);
      return c;
    },
    scene(id) {
      const s = TIMING.scenes.find((x) => x.id === id);
      if (!s) throw new Error(`shots: no scene "${id}"`);
      return s;
    },
    /** the line on screen at time t (the last line that has started) */
    lineAt(t) {
      let cur = null;
      for (const l of TIMING.lines) { if (l.start <= t + 1e-6) cur = l; else break; }
      return cur;
    },
    chapterAt(t) {
      let cur = TIMING.chapters[0];
      for (const c of TIMING.chapters) if (c.start <= t + 1e-6) cur = c;
      return cur;
    },
  };
  return T;
}
