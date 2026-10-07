// recipes.js: the moves DSA films need, written once as shot-list helpers. Each takes the builder `s`, the timing
// helpers `T` and the world, and only adds keyframes, so everything stays keyed to line ids.
import { MOOD, P, W as FW, H as FH, SAFE, CAPTION_H } from '../kit/tokens.js';

export function recipes(s, T, W) {
  const G = W.graph;
  const legs = (route) => { const ids = String(route).split('-'); return ids.slice(1).map((b, i) => [ids[i], b]); };
  const edgeKey = (a, b) => G.edgeKey(a, b);

  const R = {
    /** union of rectangles [x0, y0, x1, y1] */
    union(...rs) { return [Math.min(...rs.map((r) => r[0])), Math.min(...rs.map((r) => r[1])), Math.max(...rs.map((r) => r[2])), Math.max(...rs.map((r) => r[3]))]; },

    /**
     * Point the camera at a rectangle of the subject layer (layer px, e.g. G.rect([0, 1, 3]) or W.code.rect()) so it
     * fills the safe area above the caption band. zoom > 1 pushes in further; orbit/tilt/roll add a 2.5D angle.
     * Framing by rectangles (not raw camera numbers) keeps every panel inside the frame whatever the layout.
     */
    focus(rect, t, dur = 1.2, { zoom = 1, max = 1.45, min = 0.75, orbit = 0, tilt = 0, roll = 0, pad = 30, ease = 'inOut', extra = {} } = {}) {
      const [x0, y0, x1, y1] = rect;
      const aw = FW - 2 * SAFE, ah = FH - CAPTION_H - SAFE - 10;      // usable area: inside the safe margins, above captions
      let k = Math.min(aw / (x1 - x0 + 2 * pad), ah / (y1 - y0 + 2 * pad)) * zoom;
      k = Math.min(max, Math.max(min, k));
      const sy = SAFE + ah / 2;                                       // screen y of the usable area's centre
      const cam = { x: (x0 + x1) / 2 - FW / 2, y: (y0 + y1) / 2 - FH / 2 - (sy - FH / 2) / k, z: P * (1 - 1 / k), orbit, tilt, roll, ...extra };
      s.cam(cam, t, dur, ease);
      return cam;
    },

    /** Sky colours to a mood from tokens.MOOD (dusk, night, neon, ember, dawn) */
    mood(name, t, dur = 1.6) {
      const m = MOOD[name]; if (!m) throw new Error(`recipes.mood: no mood "${name}" in tokens.MOOD`);
      s.to('Sky', { top: m.top, bottom: m.bottom, glow: m.glow }, t, dur, 'inOut');
    },

    /** the chapter swipe, timed into the silence before chapter n's first line, then the corner tag updates */
    chapter(n, { tag = true } = {}) {
      const c = T.chapter(n);
      const first = T.lines.find((l) => l.chapter === n);
      const prevEnd = c.start - 0.8;                     // voice.py adds chapter_gap (0.8 s) before a chapter
      const t0 = Math.max(0.05, prevEnd - 0.1), voice = first.voiceAt;
      const inDur = 0.38, outAt = Math.max(t0 + inDur + 0.25, voice - 0.4);
      s.set('Chapter', { n }, t0);
      s.fromTo('Chapter', { u: 0 }, { u: 0.5 }, t0, inDur, 'expoOut');
      s.to('Chapter', { u: 1 }, outAt, 0.42, 'in');
      if (tag) {
        s.to('ChapterTag', { in: 0 }, t0, 0.2, 'in');
        s.set('ChapterTag', { n }, t0 + 0.25);
        s.to('ChapterTag', { in: 1 }, outAt + 0.2, 0.45, 'expoOut');
      }
      return { t0, end: outAt + 0.42 };
    },

    /** a comic burst in slot i: punch in with overshoot, hold, punch out; optional camera shake */
    burst(i, text, t, { color = 'gold', x = 1420, y = 300, rot = -8, size = 1, hold = 1.1, shake = 0.6 } = {}) {
      const k = `Burst ${i}`;
      s.set(k, { text, color, x, y, rot, size }, t - 0.01);
      s.fromTo(k, { in: 0 }, { in: 1 }, t, 0.42, 'back');
      s.to(k, { in: 0 }, t + 0.42 + hold, 0.25, 'backIn');
      if (shake) s.pulse('Camera', 'shake', t + 0.05, { peak: shake, up: 0.05, hold: 0.05, down: 0.45 });
    },

    /** fly token `i` along a route ("0-1-3"): edges heat up as it passes, then settle to good or bad.
     *  rings: pulse the nodes it passes; land: pulse the last node; heat: false for ghost tokens (no edge colour) */
    fly(i, route, t, dur, { result = 'good', sum = true, rings = true, heat = true, land = true } = {}) {
      const k = G.tokenKey(i), L = legs(route), per = dur / L.length;
      s.set(k, { route, u: 0 }, t - 0.02);
      s.to(k, { in: 1 }, t - 0.3, 0.3, 'out');
      s.to(k, { u: 1 }, t, dur, 'inOut');
      if (sum) s.to(k, { sum: 1 }, t, 0.3, 'out');
      L.forEach(([a, b], j) => {
        const ta = t + j * per;
        if (heat) s.to(edgeKey(a, b), { hot: 1 }, ta, per * 0.6, 'out');
        if (rings && j > 0) s.fromTo(G.nodeKey(a), { ring: 0 }, { ring: 1 }, ta - 0.05, 0.7, 'out');
      });
      const tEnd = t + dur;
      if (heat) for (const [a, b] of L) s.to(edgeKey(a, b), result === 'hot' ? { hot: 1 } : { hot: 0, [result]: 1 }, tEnd, 0.4, 'out');
      if (land) s.fromTo(G.nodeKey(L[L.length - 1][1]), { ring: 0 }, { ring: 1 }, tEnd - 0.05, 0.7, 'out');
      return tEnd;
    },

    /** take a token off the board */
    land(i, t) { s.to(G.tokenKey(i), { in: 0, sum: 0 }, t, 0.35, 'in'); },

    /** clear route colours on edges (back to idle) */
    reset(edges, t, dur = 0.4) { for (const [a, b] of edges) s.to(edgeKey(a, b), { hot: 0, good: 0, bad: 0, dim: 0, strike: 0 }, t, dur, 'inOut'); },

    /** visibly reject a route: edges turn rose and get struck, the camera shakes */
    reject(route, t) {
      for (const [a, b] of legs(route)) s.to(edgeKey(a, b), { hot: 0, bad: 1 }, t, 0.3, 'out');
      const [a, b] = legs(route)[Math.floor(legs(route).length / 2)];
      s.fromTo(edgeKey(a, b), { strike: 0 }, { strike: 1 }, t + 0.1, 0.35, 'back');
      s.pulse('Camera', 'shake', t + 0.1, { peak: 0.7, up: 0.05, hold: 0.05, down: 0.4 });
    },

    /** the question card for line `id`, its countdown over the think pause */
    question(id, n, { flipFrom = false } = {}) {
      const th = T.think(id), t = T.at(id);
      if (flipFrom) { s.set('Question', { q: id, n, timer: 0 }, t - 0.5); s.to('Question', { flip: 0 }, t - 0.5, 0.5, 'inOut'); }
      else { s.set('Question', { q: id, n, flip: 0 }, t - 0.05); s.to('Question', { in: 1 }, t - 0.05, 0.5, 'expoOut'); }
      s.set('Question', { timer: 0 }, t);
      s.to('Question', { timer: 1 }, th.t, Math.max(0.5, th.dur), 'linear');
    },
    /** flip the card to the answer line `id` */
    answer(id) { const t = T.at(id) - 0.1; s.set('Question', { a: id }, t); s.to('Question', { flip: 1 }, t, 0.5, 'inOut'); },
  };
  return R;
}
