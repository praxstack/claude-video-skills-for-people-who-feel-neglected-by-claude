// shots.js: WHEN things happen. Every keyframe of the film, keyed to narration line ids (never to raw seconds), so
// re-voicing re-times the whole film on the next `npm run build`. tools/build.mjs compiles this into
// theatre-state.json (Theatre.js keyframes with bezier handles). This demo implements all 14 lines of
// examples/mini/script.json; a new film rewrites this file and world.js.
//
//   s.to(obj, props, t, dur, ease)   tween        s.set(obj, props, t)        jump / hold (text, numbers that step)
//   s.fromTo(obj, from, to, t, ...)  reset+tween  s.pulse(obj, prop, t, {...}) up and back down
//   s.stagger([objs], props, t, dur, gap, ease)   s.cam(props, t, dur, ease)  raw Camera moves
//   T.at(id, frac)  T.after(id, sec)  T.word(id, 'phrase')  T.start(id)  T.end(id)  T.think(id)  T.chapter(n)
//   R.* recipes (src/theatre/recipes.js): R.focus(rect) camera framing, R.chapter(n) swipe, R.burst, R.fly a route,
//       R.reject, R.question / R.answer, R.mood (sky), R.reset, R.land
import { recipes } from '../theatre/recipes.js';

export default function shots(s, T, W) {
  const R = recipes(s, T, W);
  const G = W.graph, node = (i) => G.nodeKey(i), edge = (a, b) => G.edgeKey(a, b);
  const ALL = G.edges.map((e) => [e.from, e.to]);
  // where the graph sits in each part of the film (it never leaves; it moves and shrinks to make room)
  const PLACE = {
    full: { x: 0, y: 0, s: 1 },
    question: { x: 60, y: 110, s: 0.82 },
    rows: { x: 220, y: 110, s: 0.82 },
    ladder: { x: -470, y: 40, s: 0.7 },
    code: { x: -560, y: -120, s: 0.6 },
  };
  const place = (p, t, dur = 1.0) => s.to('Graph', p, t, dur, 'inOut');

  // ------------------------------------------------------------------ 0 · intro: title over a dolly-in
  s.set('Sky', { top: '#0B0820', bottom: '#3A1740', glow: '#FF7A3D' }, 0);
  s.set('Camera', { z: -340, y: -70, dof: 0.15 }, 0);
  s.cam({ z: 30, y: 0, dof: 0.75 }, 0, T.after('i1', 0.7), 'inOut');
  s.set('Caption', { in: 0 }, 0);
  s.to('Title', { in: 1 }, 0.25, 1.1, 'expoOut');
  s.to('Title', { out: 1 }, T.after('i1', 0.2), 0.5, 'in');
  s.to('Caption', { in: 1 }, T.at('i1', 0.3), 0.5, 'out');

  // ------------------------------------------------------------------ 1 · the problem: decode the input
  R.chapter(1);
  R.mood('night', T.start('p1'), 2.5);
  const wide = R.union(W.decoder.rect(), G.rect());
  R.focus(wide, T.start('p1'), 1.6, { orbit: -2 });
  s.stagger([0, 1, 2, 3].map(node), { in: 1 }, T.at('p1'), 0.55, 0.12, 'back');
  const each = T.word('p1', 'each flight');
  s.to('Decoder', { in: 1 }, each - 0.45, 0.6, 'expoOut');
  s.to('Decoder', { rows: 8 }, each - 0.25, 0.9, 'out');
  // each flight entry flies from the text into the map; its arrow draws as it lands
  const flyAt = each + 0.35;
  [2, 3, 4, 5, 6].forEach((row, j) => {
    const t = flyAt + j * 0.24, [a, b] = W.decoder.rows[row].to.edge.split('-');
    s.to('Decoder', { hl: row }, t - 0.1, 0.18, 'out');
    s.to(`Decoder / fly ${row}`, { u: 1 }, t, 0.7, 'inOut');
    s.to(edge(a, b), { draw: 1 }, t + 0.45, 0.55, 'out');
  });
  s.to('Decoder', { hl: -1 }, flyAt + 5 * 0.24 + 0.3, 0.3, 'in');

  // src and dst land on their cities
  s.to('Decoder', { rows: 11 }, T.at('p2') - 0.25, 0.5, 'out');
  s.to('Decoder', { hl: 8 }, T.at('p2'), 0.3, 'out');
  s.to('Decoder / fly 8', { u: 1 }, T.at('p2', 0.05), 0.65, 'inOut');
  s.set(node(0), { tag: 'START' }, T.at('p2', 0.3));
  s.to(node(0), { tagIn: 1, glow: 0.9 }, T.at('p2', 0.3), 0.45, 'back');
  s.fromTo(node(0), { ring: 0 }, { ring: 1 }, T.at('p2', 0.3), 0.8, 'out');
  const endAt = T.word('p2', 'end at');
  s.to('Decoder', { hl: 9 }, endAt, 0.3, 'inOut');
  s.to('Decoder / fly 9', { u: 1 }, endAt + 0.05, 0.75, 'inOut');
  s.set(node(3), { tag: 'GOAL' }, endAt + 0.6);
  s.to(node(3), { tagIn: 1, glow: 0.9 }, endAt + 0.6, 0.45, 'back');
  s.fromTo(node(3), { ring: 0 }, { ring: 1 }, endAt + 0.6, 0.8, 'out');
  R.focus(wide, T.at('p2'), 2.4, { orbit: 2, zoom: 1.04 });

  // k = 1: a stop is a city in between
  s.to('Decoder', { hl: 10 }, T.at('p3'), 0.3, 'inOut');
  for (const i of [1, 2]) {
    s.set(node(i), { tag: 'STOP?' }, T.at('p3', 0.45));
    s.to(node(i), { tagIn: 1, glow: 0.6 }, T.at('p3', 0.45), 0.4, 'back');
    s.fromTo(node(i), { ring: 0 }, { ring: 1 }, T.at('p3', 0.45), 0.8, 'out');
  }
  R.burst(0, 'MAX 1 STOP', T.at('p3', 0.72), { color: 'gold', x: 1600, y: 740, size: 0.55, hold: 1.0, shake: 0.3 }); // lower right, once the push has settled
  R.focus(G.rect([1, 2]), T.at('p3', 0.3), 1.8, { orbit: 3, tilt: 1.5, max: 1.25 });
  // the input is decoded: fade it as the camera pushes past it (a panel half off the frame reads as a mistake)
  s.to('Decoder', { hl: -1, in: 0 }, T.at('p3', 0.4), 0.5, 'inOut');

  // the route 0 -> 1 -> 3 flies: one stop, 700
  s.to(node(2), { tagIn: 0, glow: 0 }, T.at('p4'), 0.3, 'in');
  s.to(node(1), { glow: 0 }, T.at('p4'), 0.3, 'in');
  s.set(node(1), { tag: 'STOP 1' }, T.at('p4', 0.3));
  for (const [a, b] of [[1, 2], [2, 0], [2, 3]]) s.to(edge(a, b), { dim: 1 }, T.at('p4'), 0.5, 'inOut');
  const landed = R.fly(0, '0-1-3', T.at('p4', 0.04), 2.3);
  s.to(node(3), { good: 1 }, landed, 0.4, 'out');
  R.burst(1, '700!', T.word('p4', 'the answer'), { color: 'good', x: 1500, y: 740, size: 0.85, hold: 1.3, shake: 0.8 }); // lower right: the camera pulls back and leaves room there
  R.focus(G.rect([0, 1, 3]), T.at('p4', 0.04), 2.3, { orbit: -4, max: 1.4 });
  R.focus(G.rect(), landed + 0.3, 1.6, { orbit: 0 });

  // ------------------------------------------------------------------ 2 · brute force: every route at once
  const c2 = R.chapter(2);
  R.mood('ember', c2.t0, 1.6);
  R.land(0, c2.t0);
  s.to('Decoder', { in: 0 }, c2.t0, 0.4, 'in');
  for (const i of [0, 1, 2, 3]) s.to(node(i), { tagIn: 0, good: 0, glow: 0 }, c2.t0, 0.3, 'in');
  R.reset(ALL, c2.t0 + 0.2);
  R.focus(G.rect(), c2.t0, 1.0);
  const b = T.at('b1', 0.02);
  R.fly(0, '0-1-3', b, 1.5, { result: 'hot', sum: false, rings: false });
  R.fly(1, '0-1-2-3', b + 0.25, 1.9, { sum: false, rings: false, heat: false, land: false });
  R.fly(2, '0-1-2-0-1', b + 0.5, 2.2, { sum: false, rings: false, heat: false, land: false });
  for (const [a, c] of [[1, 2], [2, 3], [2, 0]]) s.to(edge(a, c), { hot: 1 }, b + 0.9, 0.5, 'out');
  ALL.forEach(([a, c], j) => { for (const k of [0, 1]) s.fromTo(edge(a, c), { fire: 0 }, { fire: 1 }, b + 0.3 + j * 0.18 + k * 1.0, 0.7, 'inOut'); });
  R.burst(0, 'EXPONENTIAL!', T.word('b1', 'exponential'), { color: 'bad', x: 1430, y: 200, size: 0.78, hold: 1.0, shake: 0.9 });
  R.focus(G.rect(), b, 3.0, { orbit: 6, tilt: 2, zoom: 1.12 });

  // ------------------------------------------------------------------ 3 · intuition: questions with a countdown
  const c3 = R.chapter(3);
  R.mood('night', c3.t0, 1.6);
  for (const i of [0, 1, 2]) R.land(i, c3.t0);
  R.reset(ALL, c3.t0 + 0.2);
  place(PLACE.question, c3.t0);
  R.focus(R.union(W.question.rect(), G.rect(null, PLACE.question)), c3.t0, 1.0, { extra: { scrim: 0.3, dof: 1 } });
  R.question('q1', 1);
  R.focus(R.union(W.question.rect(), G.rect(null, PLACE.question)), T.think('q1').t, T.think('q1').dur + 0.4, { zoom: 1.06, orbit: -2, ease: 'soft' });
  // answer 1: count flights, not stops
  R.answer('a1');
  s.to('Camera', { scrim: 0 }, T.at('a1'), 0.5, 'inOut');
  R.fly(0, '0-1-3', T.at('a1', 0.05), 1.6, { sum: false });
  s.set(node(1), { badge: 'flight 1' }, T.at('a1', 0.3));
  s.to(node(1), { badgeIn: 1 }, T.at('a1', 0.3), 0.4, 'back');
  s.set(node(3), { badge: 'flight 2' }, T.at('a1', 0.75));
  s.to(node(3), { badgeIn: 1 }, T.at('a1', 0.75), 0.4, 'back');
  // question 2: read the old row, write a new one
  R.land(0, T.start('q2'));
  s.to(node(1), { badgeIn: 0 }, T.start('q2'), 0.3, 'in');
  s.to(node(3), { badgeIn: 0 }, T.start('q2'), 0.3, 'in');
  R.reset([[0, 1], [1, 3]], T.start('q2'));
  R.question('q2', 2, { flipFrom: true });
  s.to('Camera', { scrim: 0.25 }, T.at('q2'), 0.5, 'inOut');
  place(PLACE.rows, T.at('q2'), 0.9);
  s.to('Rows', { in: 1 }, T.at('q2', 0.4), 0.6, 'expoOut');
  R.focus(R.union(W.question.rect(), W.rows.rect(), G.rect(null, PLACE.rows)), T.at('q2'), 2.0, { orbit: 2 });
  R.answer('a2');
  s.to('Camera', { scrim: 0 }, T.at('a2'), 0.5, 'inOut');
  s.fromTo(edge(0, 1), { fire: 0 }, { fire: 1 }, T.at('a2', 0.1), 0.8, 'inOut');
  s.to(edge(0, 1), { good: 1 }, T.at('a2', 0.45), 0.4, 'out');
  s.set('Rows', { step: 1 }, T.at('a2', 0.5));
  s.set('Rows', { col: 1 }, T.at('a2', 0.45)); // set, not to: a glide from -1 would sweep in from the row label
  s.pulse('Rows', 'flash', T.at('a2', 0.5), { up: 0.15, hold: 0.6, down: 0.6 });
  s.set(node(1), { badge: '100' }, T.at('a2', 0.5));
  s.to(node(1), { badgeIn: 1, good: 1 }, T.at('a2', 0.5), 0.4, 'back');
  R.focus(R.union(W.rows.rect(), G.rect([0, 1], PLACE.rows)), T.at('a2', 0.3), 1.6, { max: 1.3 });

  // ------------------------------------------------------------------ 4 · every approach: the ladder
  const c4 = R.chapter(4);
  R.mood('neon', c4.t0, 1.6);
  s.to('Question', { in: 0 }, c4.t0, 0.35, 'in');
  s.to('Rows', { in: 0 }, c4.t0, 0.35, 'in');
  s.to(node(1), { badgeIn: 0, good: 0 }, c4.t0, 0.3, 'in');
  R.reset(ALL, c4.t0);
  place(PLACE.ladder, c4.t0);
  const ladderWide = R.union(W.ladder.rect(), G.rect(null, PLACE.ladder));
  R.focus(ladderWide, c4.t0, 1.0, { extra: { scrim: 0, dof: 0.7 } });
  s.to('Ladder', { in: 1, shown: 1, hl: 0 }, T.at('x1') - 0.5, 0.6, 'expoOut');
  s.to('Ladder', { shown: 2 }, T.at('x1', 0.1), 0.7, 'out');
  s.to('Ladder', { hl: 1 }, T.at('x1', 0.1), 0.5, 'inOut');
  R.focus(ladderWide, T.at('x1'), 2.6, { orbit: -3, zoom: 1.05 });
  s.to('Ladder', { shown: 3 }, T.at('x2', 0.02), 0.7, 'out');
  s.to('Ladder', { hl: 2 }, T.at('x2', 0.02), 0.5, 'inOut');
  for (let r = 0; r < 2; r++) ALL.forEach(([a, c], j) => s.fromTo(edge(a, c), { fire: 0 }, { fire: 1 }, T.at('x2', 0.1) + r * 1.1 + j * 0.06, 0.8, 'inOut'));
  s.to('Ladder', { pick: 1 }, T.word('x2', 'order n space'), 0.45, 'back');
  s.pulse('Camera', 'shake', T.word('x2', 'order n space') + 0.1, { peak: 0.5, up: 0.05, hold: 0.05, down: 0.4 });
  R.focus(ladderWide, T.at('x2', 0.3), 2.6, { orbit: -5, zoom: 1.06 }); // the whole graph stays in frame

  // ------------------------------------------------------------------ 5 · C++ and the dry run
  const c5 = R.chapter(5);
  R.mood('night', c5.t0, 1.6);
  s.to('Ladder', { in: 0 }, c5.t0, 0.35, 'in');
  place(PLACE.code, c5.t0);
  const desk = R.union(W.code.rect(), W.table.rect(), G.rect(null, PLACE.code));
  R.focus(desk, c5.t0, 1.0, { extra: { dof: 0.85 } });
  const code = W.code, ln = (txt) => code.find(txt);
  s.to('Code', { in: 1 }, T.start('c1'), 0.7, 'expoOut');
  s.to('Code', { reveal: code.lines.length }, T.start('c1') + 0.1, 1.4, 'out');
  s.set('Code', { line: ln('dist[src] = 0') }, T.start('c1'));
  s.to('Table', { in: 1 }, T.at('c1', 0.05), 0.6, 'expoOut');
  s.set(node(0), { badge: '0' }, T.at('c1', 0.05));
  s.to(node(0), { badgeIn: 1 }, T.at('c1', 0.05), 0.4, 'back');
  // round 0: only 0 -> 1 fires
  const r0 = T.word('c1', 'round zero');
  s.to('Code', { line: ln('if (dist[u] != INF') }, r0 - 0.1, 0.5, 'inOut');
  s.fromTo(edge(0, 1), { fire: 0 }, { fire: 1 }, r0, 0.7, 'inOut');
  s.to(edge(0, 1), { good: 1 }, r0 + 0.6, 0.3, 'out');
  s.set('Table', { step: 1, col: 1 }, r0 + 0.65);
  s.pulse('Table', 'flash', r0 + 0.65, { up: 0.12, hold: 0.5, down: 0.5 });
  s.set(node(1), { badge: '100' }, r0 + 0.65);
  s.to(node(1), { badgeIn: 1 }, r0 + 0.65, 0.4, 'back');
  R.focus(desk, r0 - 0.2, 2.2, { zoom: 1.07, orbit: 3 });
  // round 1: 1 -> 2 and 1 -> 3 fire; 2 -> 3 is skipped (the old dist[2] was still infinity)
  const r1 = T.word('c1', 'round one');
  s.to('Code', { line: ln('next[v] = dist[u] + w') }, r1 - 0.1, 0.5, 'inOut');
  for (const [a, c] of [[1, 2], [1, 3]]) {
    s.fromTo(edge(a, c), { fire: 0 }, { fire: 1 }, r1, 0.7, 'inOut');
    s.to(edge(a, c), { good: 1 }, r1 + 0.6, 0.3, 'out');
  }
  s.set('Table', { step: 2 }, r1 + 0.65);
  s.pulse('Table', 'flash', r1 + 0.65, { up: 0.12, hold: 0.7, down: 0.5 });
  s.set(node(2), { badge: '200' }, r1 + 0.65);
  s.set(node(3), { badge: '700' }, r1 + 0.65);
  s.to(node(2), { badgeIn: 1 }, r1 + 0.65, 0.4, 'back');
  s.to(node(3), { badgeIn: 1, good: 1 }, r1 + 0.65, 0.4, 'back');
  s.to('Table', { col: 3 }, r1 + 0.7, 0.4, 'out');
  R.burst(1, '700!', T.after('c1', -0.4), { color: 'good', x: 600, y: 240, size: 0.85, hold: 1.0, shake: 0.6 }); // over the graph, clear of the code

  // outro: the one line to remember, then pull back to the whole desk
  R.mood('dawn', T.start('o1'), 2.0);
  R.focus(desk, T.start('o1'), 1.6, { zoom: 1.1, orbit: -4 });
  s.to('Code', { line: ln('vector<int> next = dist') }, T.word('o1', 'copy'), 0.5, 'inOut');
  R.burst(0, 'COPY FIRST!', T.word('o1', 'copy') + 0.1, { color: 'accent', x: 470, y: 330, size: 0.62, hold: 1.6, shake: 0.5 }); // clear of the code
  for (const [a, c] of [[0, 1], [1, 3]]) s.to(edge(a, c), { glow: 1 }, T.at('o1'), 0.6, 'out');
  R.focus(desk, T.after('o1', -0.6), T.total - T.after('o1', -0.6) - 0.1, { zoom: 0.94 });
  s.to('ChapterTag', { in: 0 }, T.total - 1.0, 0.5, 'in');
}
