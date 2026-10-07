// film.js: THE SCENES. This is the file a new film replaces (the kit in src/kit/ stays).
// It implements examples/mini/script.json (LC 787 in one minute) line by line: every animation is keyed to a
// line id from timing.js (at('p4', 0.5) = halfway through line p4's voice), never to a hard-coded second.
//
// Shape of a film:
//   1. data for the persistent subject (here the Example 1 flight map) and the code
//   2. camera shots (named, reused)
//   3. buildFilm(): create the subject, the overlay pieces, then one block per chapter registering tweens
//   4. return { tl, things }: main.js seeks tl and applies things every frame
import { Vector3 } from 'three';
import { Timeline, at, word, start, end, TOTAL } from './kit/time.js';
import { C, GLOW } from './kit/style.js';
import { Graph } from './kit/graph3d.js';
import { Token } from './kit/token.js';
import { CameraRig } from './kit/camera.js';
import { frame, Captions, ChapterMarks, TitleCard, Card, QuestionCard, CodePanel, ArrayRow, Ladder, Burst, Decoder, RecTree, chip } from './kit/ui.js';

// ------------------------------------------------------------------ 1. data
const NODES = [{ id: 0, pos: [-9, 1.6] }, { id: 1, pos: [-2.2, -5] }, { id: 2, pos: [-1.4, 5.1] }, { id: 3, pos: [8.6, 0.2] }];
const EDGES = [[0, 1, 100], [1, 2, 100, { labelAt: 0.64 }], [2, 0, 100], [1, 3, 600], [2, 3, 200]];
// The exact code that was compiled (brief.md, Facts); only the spaces before the comments were reduced.
const CODE = `int findCheapestPrice(int n, vector<vector<int>>& flights, int src, int dst, int k) {
    const int INF = 1e9;
    vector<int> dist(n, INF);
    dist[src] = 0;
    for (int round = 0; round <= k; ++round) {  // k stops = k+1 flights
        vector<int> next = dist;  // read old, write new
        for (auto& f : flights) {
            int u = f[0], v = f[1], w = f[2];
            if (dist[u] != INF && dist[u] + w < next[v])
                next[v] = dist[u] + w;
        }
        dist = next;
    }
    return dist[dst] == INF ? -1 : dist[dst];
}`;
const INF = '∞';

// ------------------------------------------------------------------ 2. camera shots
// target = what the camera looks at, dist = how far, az = degrees around (0 = front), el = degrees above
const SHOT = {
  establish: { target: [0, 0, 0], dist: 66, az: -42, el: 33, fov: 30 },
  title: { target: [-5, 0.5, 0.5], dist: 44, az: -26, el: 27, fov: 30 },
  decode: { target: [-6.2, 2.4, 1.2], dist: 38, az: -8, el: 47, fov: 30 },   // graph right of the input card
  ends: { target: [-4.8, 2.2, 0.8], dist: 34, az: 7, el: 38, fov: 30 },
  limit: { target: [-5.2, 2.6, 0.6], dist: 34, az: -5, el: 44, fov: 30 },
  route: { target: [-4.4, 2.6, 0.4], dist: 33, az: -14, el: 38, fov: 30 },
  answer: { target: [6.6, 3.0, 0.6], dist: 27, az: 34, el: 33, fov: 30 },
};
// shots that share the screen with a panel: the whole graph is fitted into a box of the 1920x1080 frame
// [left, top, right, bottom] seen from az/el; cam.fit() solves target, dist and frame (see buildFilm)
const FIT = {
  brute: { box: [60, 150, 1140, 860], az: -16, el: 52 },      // graph left, recursion tree right
  question: { box: [260, 400, 1660, 880], az: -4, el: 42 },   // graph under the question card
  ask2: { box: [800, 460, 1840, 880], az: -8, el: 46 },       // right of the rows, under the question card
  rows: { box: [780, 150, 1840, 880], az: -8, el: 46 },       // right of the rows
  ladder: { box: [70, 170, 980, 880], az: -10, el: 48 },      // graph left, ladder right
  code: { box: [60, 160, 850, 690], az: -8, el: 56 },         // graph top-left, code right, dist row bottom-left
  outro: { box: [300, 430, 1620, 880], az: 20, el: 31 },      // graph under the recap card
};

// ------------------------------------------------------------------ 3. the film
export function buildFilm({ stage, ui }) {
  const tl = new Timeline();
  const g = new Graph(stage, ui, { nodes: NODES, edges: EDGES });
  const tok = new Token(stage, g);
  const ghosts = [0, 1, 2, 3].map(() => new Token(stage, g, { ghost: true, color: C.cool, size: 0.8 }));
  const cam = new CameraRig(stage, SHOT.establish);
  for (const [k, { box, ...o }] of Object.entries(FIT)) SHOT[k] = cam.fit(g.bounds(), box, { fov: 30, ...o });
  frame(ui);
  new Captions(ui);
  new ChapterMarks(ui);

  // ---- small verbs used by every chapter
  const allEdges = EDGES.map(([a, b]) => [a, b]);
  const edge = (a, b) => g.e(a, b);
  /** light edges a->b in a meaning (hot, good, bad, cool, idle, dim) */
  const light = (pairs, kind, time, d = 0.35) => {
    for (const [a, b] of pairs) tl.to(edge(a, b), { tone: kind === 'idle' || kind === 'dim' ? C.edge : C[kind], glow: GLOW[kind], dim: kind === 'dim' ? 1 : 0 }, time, d);
  };
  const fire = (a, b, time, d = 0.6, tone = C.hot) => {
    tl.set(edge(a, b), { fire: 0 }, time); tl.to(edge(a, b), { fire: 1 }, time, d, 'inOut');
    tl.to(edge(a, b), { tone, glow: GLOW.hot }, time, 0.15);
  };
  /** fly the token along a route of node ids in d seconds */
  const fly = (t, route, time, d) => { tl.set(t.p, { route, u: 0 }, time); tl.to(t.p, { u: route.length - 1 }, time, d, 'inOut'); };
  /** shrink the token away and pop it back at a node */
  const teleport = (t, node, time) => { tl.to(t.p, { on: 0 }, time, 0.22, 'in'); tl.set(t.p, { route: [node], u: 0 }, time + 0.24); tl.to(t.p, { on: 1 }, time + 0.26, 0.45, 'outBack'); };
  const resetEdges = (time) => { for (const [a, b, w] of EDGES) tl.to(edge(a, b), { tone: C.edge, glow: GLOW.idle, dim: 0, label: String(w), labelTone: '' }, time, 0.4); };
  const badges = (vals, time, tone = '') => vals.forEach((v, i) => tl.to(g.n(i), { value: String(v), valueOn: v === null ? 0 : 1, valueTone: tone }, time, 0.3, 'outBack'));
  const badgesOff = (time) => NODES.forEach((n) => tl.to(g.n(n.id), { valueOn: 0 }, time, 0.25, 'in'));

  // ---- the subject starts flat: pads only, the token waiting on city 0
  for (const n of NODES) tl.set(g.n(n.id), { rise: 0 }, 0);

  // =========================================================== 0 Intro: i1
  {
    cam.shot(tl, 0, SHOT.title, at('i1', 1) + 0.6, 'inOut');
    const title = new TitleCard(ui, { kicker: 'LEETCODE 787 · MEDIUM · GRAPHS', title: 'Cheapest Flights', title2: 'Within K Stops', sub: 'decode it, then build the idea' });
    tl.to(title.p, { on: 1 }, 0.1, 0.4);
    tl.to(title.p, { k: 1 }, 0.15, 1.3, 'linear');
    tl.to(title.p, { on: 0 }, start('p1') - 0.15, 0.35, 'in');
  }

  // =========================================================== 1 The problem: p1 p2 p3 p4
  const dec = new Decoder(ui, [
    ['n = ', ['4', 'n']],
    ['flights = ['],
    ['  ', ['[0, 1, 100]', 'f0']], ['  ', ['[1, 2, 100]', 'f1']], ['  ', ['[2, 0, 100]', 'f2']],
    ['  ', ['[1, 3, 600]', 'f3']], ['  ', ['[2, 3, 200]', 'f4']],
    [']'],
    ['src = ', ['0', 'src'], '   dst = ', ['3', 'dst']],
    ['k = ', ['1', 'k']],
  ], { x: 96, y: 176 });
  {
    // p1: four cities rise out of the board; each flight flies from the input text into its arc
    cam.shot(tl, start('p1') - 0.2, SHOT.decode, 1.6);
    tl.to(dec.p, { on: 1 }, start('p1') - 0.1, 0.45);
    tl.to(dec.row(0), { on: 1 }, at('p1'), 0.35);
    dec.target('n', new Vector3(0, 0.5, 0)).send(tl, 'n', at('p1', 0.02), 0.55);
    NODES.forEach((n, i) => tl.to(g.n(n.id), { rise: 1 }, at('p1', 0.12) + i * 0.13, 0.65, 'outBack'));
    tl.to(dec.row(1), { on: 1 }, word('p1', 'Each flight'), 0.3);
    EDGES.forEach(([a, b], i) => {
      const t0 = word('p1', 'Each flight') + 0.15 + i * 0.32;
      tl.to(dec.row(2 + i), { on: 1 }, t0 - 0.1, 0.3);
      dec.target(`f${i}`, () => g.mid(a, b)).send(tl, `f${i}`, t0, 0.65);
      tl.to(edge(a, b), { draw: 1 }, t0 + 0.6, 0.55, 'out');
      tl.to(edge(a, b), { labelOn: 1 }, t0 + 0.8, 0.4, 'outBack');
    });
    tl.to(dec.row(7), { on: 1 }, word('p1', 'Each flight') + 1.6, 0.3);

    // p2: src and dst land on cities 0 and 3 as START and GOAL flags
    cam.shot(tl, start('p2'), SHOT.ends, 2.2);
    tl.to(dec.row(8), { on: 1 }, at('p2') - 0.1, 0.3);
    dec.target('src', () => g.top(0)).send(tl, 'src', at('p2', 0.02), 0.6);
    tl.to(g.n(0), { tag: 'START', tagOn: 1, tagTone: C.good, glow: 1, tone: C.good }, at('p2', 0.3), 0.45, 'outBack');
    tl.to(tok.p, { jump: 1 }, at('p2', 0.3), 0.55, 'linear');
    dec.target('dst', () => g.top(3)).send(tl, 'dst', word('p2', 'end at'), 0.6);
    tl.to(g.n(3), { tag: 'GOAL', tagOn: 1, tagTone: C.gold, glow: 1, tone: C.gold }, word('p2', 'end at') + 0.65, 0.45, 'outBack');

    // p3: k = 1, the cities in between are "stops"; at most one of them
    cam.shot(tl, start('p3'), SHOT.limit, 2.0);
    tl.to(dec.row(9), { on: 1 }, at('p3') - 0.1, 0.3);
    tl.to(dec.tok('k'), { hi: 1 }, at('p3'), 0.2);
    for (const i of [1, 2]) tl.to(g.n(i), { glow: 1, tone: C.cool, value: 'stop?', valueOn: 1, valueTone: C.cool }, word('p3', 'one stop') - 0.3 + (i - 1) * 0.15, 0.4, 'outBack');
    const kchip = chip(ui, { pos: [1240, 236], text: 'k = 1  →  at most **1** stop', tone: C.gold, cls: 'chip big' });
    tl.to(kchip, { on: 1 }, word('p3', 'at most'), 0.45, 'outBack');
    tl.to(kchip, { on: 0 }, end('p3') - 0.1, 0.3, 'in');
    tl.to(dec.tok('k'), { hi: 0 }, end('p3') - 0.2, 0.2);

    // p4: the token flies 0 -> 1 -> 3; the cost ticks up; 700 lands with a burst
    const t0 = at('p4', 0.02), legA = 0.9, dwell = 0.35, legB = 1.0;
    cam.shot(tl, start('p4'), SHOT.route, 1.4);
    for (const i of [1, 2]) tl.to(g.n(i), { glow: 0, valueOn: 0 }, start('p4'), 0.3);
    tl.set(tok.p, { route: [0, 1, 3], u: 0 }, t0);
    tl.to(tok.p, { u: 1 }, t0, legA, 'inOut');
    fire(0, 1, t0, legA);
    tl.to(tok.p, { u: 2 }, t0 + legA + dwell, legB, 'inOut');
    fire(1, 3, t0 + legA + dwell, legB);
    tl.to(g.n(1), { glow: 1, tone: C.gold, value: '1 stop', valueOn: 1, valueTone: C.gold }, t0 + legA - 0.1, 0.4, 'outBack');
    const cost = chip(ui, { world: () => tok.where(), offset: [0, -30], format: (n) => `cost **${Math.round(n)}**`, tone: C.hot });
    tl.to(cost, { on: 1 }, t0 + 0.1, 0.35, 'outBack');
    tl.to(cost, { n: 100 }, t0 + legA - 0.2, 0.3);
    tl.to(cost, { n: 700 }, t0 + legA + dwell + legB - 0.4, 0.45);
    const land = t0 + legA + dwell + legB;
    light([[0, 1], [1, 3]], 'good', land, 0.4);
    tl.to(g.n(3), { glow: 1.4, tone: C.good }, land, 0.3);
    tl.to(cost, { tone: C.good }, land, 0.2);
    tl.to(tok.p, { jump: 0 }, land - 0.01, 0.01).to(tok.p, { jump: 1 }, land, 0.5, 'linear');
    cam.shot(tl, land - 0.4, SHOT.answer, 1.6);
    tl.to(dec.p, { on: 0 }, land - 0.4, 0.4, 'in');   // the input has done its job: the answer gets the whole frame
    const b700 = new Burst(ui, { text: '700!', tone: C.good, world: () => g.top(3).add({ x: 0, y: 4.2, z: 0 }), size: 1.05 });
    b700.pop(tl, word('p4', 'The answer'), end('p4') - word('p4', 'The answer') - 0.5);
    cam.shake(tl, word('p4', 'The answer'), 0.45);
    tl.to(cost, { on: 0 }, end('p4') - 0.3, 0.3, 'in');
  }

  // =========================================================== 2 Brute force: b1
  {
    const t = start('b1');
    cam.shot(tl, t - 0.8, SHOT.brute, 2.0);
    resetEdges(t - 0.6);
    for (const n of NODES) tl.to(g.n(n.id), { glow: 0, valueOn: 0 }, t - 0.6, 0.3);
    teleport(tok, 0, t - 0.6);
    // ghosts explore every route out of city 0 while the recursion tree grows level by level
    const tree = new RecTree(ui, { tree: [0, [1, [2, [0], [3]], [3]]], title: 'EVERY ROUTE FROM 0', x: 1196, y: 176, w: 560, h: 400 });
    const routes = [[0, 1, 2, 0], [0, 1, 3], [0, 1, 2, 3], [0, 1, 2]];
    const t1 = at('b1', 0.02), hop = 0.62;
    tl.to(tree.p, { on: 1 }, t - 0.2, 0.45);
    [0, 1, 2, 3].forEach((d) => tree.level(tl, d, t1 + d * hop));
    tl.to(tree.node(3), { note: '700 ✓', tone: C.good }, t1 + 2 * hop + 0.3, 0.3);
    tl.to(tree.node(5), { note: '2 stops ✗', tone: C.bad }, t1 + 3 * hop + 0.3, 0.3);
    ghosts.forEach((gh, i) => {
      tl.set(gh.p, { route: [0], u: 0, on: 0 }, 0);
      tl.to(gh.p, { on: 1 }, t1 + i * 0.1, 0.3, 'outBack');
      fly(gh, routes[i], t1 + 0.15 + i * 0.1, (routes[i].length - 1) * hop);
      tl.to(gh.p, { on: 0 }, end('b1') - 0.4, 0.3, 'in');
    });
    [[0, 1, 0], [1, 2, 1], [1, 3, 1], [2, 0, 2], [2, 3, 2]].forEach(([a, b, lvl]) => fire(a, b, t1 + 0.15 + lvl * hop, hop, C.cool));
    light(allEdges, 'cool', t1 + 0.3, 0.3);
    const big = chip(ui, { pos: [1476, 800], text: 'O(n^(k+1)) time', tone: C.bad, cls: 'chip big' });
    tl.to(big, { on: 1 }, word('b1', 'Exponential'), 0.5, 'outBack');
    tl.to(big, { on: 0 }, end('b1') - 0.2, 0.3, 'in');
    tl.to(tree.p, { on: 0 }, end('b1') - 0.1, 0.35, 'in');
    light(allEdges, 'idle', end('b1') - 0.3, 0.4);
  }

  // =========================================================== 3 Intuition: q1 a1 q2 a2
  {
    // q1: what is simpler to count than stops? (the route 0 -> 1 -> 3 waits on the board)
    const q1 = new QuestionCard(ui, { n: 1, text: 'What is simpler to count than stops?' }).countdown(tl, 'q1', at('a1') - 0.1);
    cam.shot(tl, start('q1') - 0.6, SHOT.question, 1.8);
    light([[0, 1], [1, 3]], 'hot', at('q1', 0.5), 0.5);
    tl.to(g.n(1), { glow: 1, tone: C.gold, value: 'stop', valueOn: 1, valueTone: C.gold }, at('q1', 0.6), 0.4, 'outBack');

    // a1: count flights instead: the same route is 2 flights, k + 1
    fly(tok, [0, 1, 3], at('a1'), 1.6);
    tl.to(edge(0, 1), { label: 'flight 1', labelTone: C.gold }, at('a1', 0.1), 0.3);
    tl.to(edge(1, 3), { label: 'flight 2', labelTone: C.gold }, at('a1', 0.1) + 0.8, 0.3);
    const fl = chip(ui, { pos: [960, 240], text: 'k + 1 = **2** flights', tone: C.gold, cls: 'chip big' });
    tl.to(fl, { on: 1 }, word('a1', 'at most'), 0.45, 'outBack');
    tl.to(fl, { on: 0 }, end('a1') - 0.15, 0.3, 'in');

    // q2: why read the old row while writing the new one? dist and next appear under the board
    const dist = new ArrayRow(ui, { label: 'dist', values: [0, INF, INF, INF], heads: ['0', '1', '2', '3'], x: 96, y: 610 });
    const next = new ArrayRow(ui, { label: 'next', values: [0, INF, INF, INF], heads: ['0', '1', '2', '3'], x: 96, y: 770 });
    new QuestionCard(ui, { n: 2, text: 'Why read the old row while writing a new one?' }).countdown(tl, 'q2', at('a2') - 0.1);
    cam.shot(tl, start('q2') - 0.3, SHOT.ask2, 1.6);
    cam.shot(tl, at('a2') - 0.4, SHOT.rows, 1.1);
    resetEdges(start('q2'));
    teleport(tok, 0, start('q2'));
    tl.to(g.n(1), { glow: 0, valueOn: 0 }, start('q2'), 0.3);
    tl.to(dist.p, { on: 1 }, at('q2', 0.35), 0.45, 'outBack');
    tl.to(next.p, { on: 1 }, at('q2', 0.55), 0.45, 'outBack');
    badges([0, INF, INF, INF], at('q2', 0.4));

    // a2: one round: 0 -> 1 fires (reads old dist[0] = 0); 1 -> 3 cannot use the new 100 until the next round
    const r0 = at('a2', 0.05);
    fire(0, 1, r0, 0.6, C.good);
    next.write(tl, 1, 100, r0 + 0.6);
    tl.to(g.n(1), { value: '100', valueTone: C.good, glow: 1, tone: C.good }, r0 + 0.6, 0.3, 'outBack');
    fire(1, 3, r0 + 0.75, 0.5, C.bad);
    light([[1, 3]], 'dim', r0 + 1.3, 0.3);
    const one = chip(ui, { world: () => g.mid(1, 3), offset: [0, 34], text: 'not this round', tone: C.bad, pivot: [-50, 0] });
    tl.to(one, { on: 1 }, r0 + 1.15, 0.35, 'outBack');
    tl.to(one, { on: 0 }, end('a2') - 0.2, 0.3, 'in');
    const rchip = chip(ui, { pos: [408, 470], text: 'one round = **+1 flight**', tone: C.good, cls: 'chip big' });
    tl.to(rchip, { on: 1 }, word('a2', 'exactly'), 0.45, 'outBack');
    tl.to(rchip, { on: 0 }, end('a2') - 0.1, 0.3, 'in');
    dist.write(tl, 1, 100, at('a2', 0.95));
    for (const r of [dist, next]) tl.to(r.p, { on: 0 }, end('a2') + 0.1, 0.4, 'in');
    badgesOff(end('a2'));
  }

  // =========================================================== 4 Every approach: x1 x2
  {
    const lad = new Ladder(ui, {
      x: 1020, y: 196, rungs: [
        { name: 'Brute-force DFS', time: 'O(n^(k+1))', space: 'O(k)', cost: 1.0, tone: C.bad },
        { name: 'DFS + memo', time: 'O(k·E)', space: 'O(n·k)', cost: 0.42, tone: C.cool },
        { name: 'Bellman-Ford, k+1 rounds', time: 'O(k·E)', space: 'O(n)', cost: 0.38, tone: C.good },
      ],
    });
    cam.shot(tl, start('x1') - 0.8, SHOT.ladder, 1.8);
    resetEdges(start('x1') - 0.6);
    for (const n of NODES) tl.to(g.n(n.id), { glow: 0 }, start('x1') - 0.6, 0.3);
    tl.to(lad.p, { on: 1 }, start('x1'), 0.45);
    tl.to(lad.rung(0), { on: 1 }, start('x1') + 0.1, 0.4);
    // x1: DFS + memo: every (city, flights left) pair once: each edge is relaxed k times
    tl.to(lad.rung(1), { on: 1, hi: 1 }, at('x1', 0.05), 0.45);
    for (let lap = 0; lap < 2; lap++) EDGES.forEach(([a, b], i) => fire(a, b, at('x1', 0.25) + lap * 0.9 + i * 0.12, 0.55, C.cool));
    const ek = chip(ui, { pos: [1430, 640], text: 'every edge, k times', tone: C.cool });
    tl.to(ek, { on: 1 }, at('x1', 0.3), 0.4, 'outBack');
    tl.to(ek, { on: 0 }, end('x1') - 0.2, 0.3, 'in');
    light(allEdges, 'idle', end('x1') - 0.2, 0.3);
    // x2: Bellman-Ford: k + 1 rounds over all edges, one number per city
    tl.to(lad.rung(1), { hi: 0 }, at('x2'), 0.3);
    tl.to(lad.rung(2), { on: 1, hi: 1 }, at('x2', 0.02), 0.45);
    [0, 1].forEach((r) => {
      const tr = word('x2', 'k plus one') + r * 1.0;
      EDGES.forEach(([a, b]) => fire(a, b, tr, 0.6, C.good));
      const rc = chip(ui, { world: () => g.top(0), offset: [0, -70], text: `round ${r}`, tone: C.good });
      tl.to(rc, { on: 1 }, tr, 0.3, 'outBack'); tl.to(rc, { on: 0 }, tr + 0.9, 0.2, 'in');
    });
    badges([0, 100, 200, 700], word('x2', 'order n space'), C.good);
    tl.set(lad.p, { pick: 2 }, 0);
    tl.to(lad.p, { pickOn: 1 }, word('x2', 'order n space') + 0.3, 0.4, 'outBack');
    light(allEdges, 'idle', end('x2') - 0.3, 0.3);
    tl.to(lad.p, { on: 0 }, end('x2') + 0.1, 0.4, 'in');
    badgesOff(end('x2') + 0.1);
  }

  // =========================================================== 5 C++ and dry run: c1 o1
  {
    const code = new CodePanel(ui, { code: CODE, x: 880, y: 118, w: 944, size: 26 });
    const dist = new ArrayRow(ui, { label: 'dist', values: [0, INF, INF, INF], heads: ['0', '1', '2', '3'], x: 96, y: 712 });
    const c = start('c1');
    cam.shot(tl, c - 0.8, SHOT.code, 1.8);
    tl.to(code.p, { on: 1 }, c - 0.4, 0.45);
    [4, 6, 11, 15].forEach((n, i) => code.reveal(tl, n, c - 0.3 + i * 0.28, 0.3));
    tl.to(dist.p, { on: 1 }, c, 0.45, 'outBack');
    badges([0, INF, INF, INF], c + 0.2);
    code.focus(tl, 3, at('c1', 0.0));
    // round 0 (k stops = k+1 flights): 0 -> 1 relaxes
    const r0 = word('c1', 'Round zero');
    code.focus(tl, 5, r0 - 0.3);
    code.focus(tl, 9, r0 + 0.15);
    fire(0, 1, r0 + 0.2, 0.6, C.good);
    dist.write(tl, 1, 100, r0 + 0.8);
    tl.to(g.n(1), { value: '100', valueTone: C.good }, r0 + 0.8, 0.3, 'outBack');
    code.focus(tl, 12, r0 + 1.1);
    // round 1: 1 -> 2 and 1 -> 3 relax; 2 -> 3 is skipped (old dist[2] is still infinity)
    const r1 = word('c1', 'Round one');
    code.focus(tl, 5, r1 - 0.3);
    code.focus(tl, 9, r1 + 0.1);
    fire(1, 2, r1 + 0.15, 0.55, C.good);
    dist.write(tl, 2, 200, r1 + 0.7);
    tl.to(g.n(2), { value: '200', valueTone: C.good }, r1 + 0.7, 0.3, 'outBack');
    fire(1, 3, r1 + 0.45, 0.6, C.good);
    dist.write(tl, 3, 700, r1 + 1.05);
    tl.to(g.n(3), { value: '700', valueTone: C.good, glow: 1.3, tone: C.good }, r1 + 1.05, 0.3, 'outBack');
    fire(2, 3, r1 + 0.8, 0.5, C.bad);
    light([[2, 3]], 'dim', r1 + 1.3, 0.3);
    code.focus(tl, 14, at('c1', 0.93));
    const b = new Burst(ui, { text: '700', tone: C.good, world: () => g.top(3).add({ x: 0, y: 4, z: 0 }), size: 0.8 });
    b.pop(tl, at('c1', 0.95), end('c1') - at('c1', 0.95) - 0.2);

    // o1: pull back; recap card; the token celebrates on the goal
    const o = start('o1');
    cam.shot(tl, o - 0.2, SHOT.outro, 2.6);
    tl.to(code.p, { on: 0 }, o - 0.2, 0.4, 'in');
    tl.to(dist.p, { on: 0 }, o - 0.2, 0.4, 'in');
    light(allEdges, 'idle', o, 0.3);
    light([[0, 1], [1, 3]], 'good', o + 0.1, 0.4);
    const recap = new Card(ui, { kicker: 'RECAP', big: 'k stops → k + 1 rounds', small: 'Copy before you update · O(k·E) time · O(n) space', top: 150 });
    tl.to(recap.p, { on: 1 }, at('o1'), 0.5, 'outBack');
    fly(tok, [0, 1, 3], at('o1', 0.1), 1.8);
    tl.to(tok.p, { jump: 0 }, at('o1', 0.75) - 0.01, 0.01).to(tok.p, { jump: 1 }, at('o1', 0.75), 0.55, 'linear');
    tl.to(tok.p, { jump: 0 }, at('o1', 0.75) + 0.6, 0.01).to(tok.p, { jump: 1 }, at('o1', 0.75) + 0.62, 0.55, 'linear');
    tl.to(recap.p, { on: 0 }, TOTAL - 0.5, 0.4, 'in');
  }

  // keep the camera alive between shots, and settle at the end
  tl.set(cam.p, { drift: 1 }, 0);
  return { tl, things: [cam, g, tok, ...ghosts] };
}
