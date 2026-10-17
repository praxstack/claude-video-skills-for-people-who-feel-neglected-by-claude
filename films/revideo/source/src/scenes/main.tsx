import {Circle, Grid, Gradient, Line, makeScene2D, Node, Rect, Txt} from '@revideo/2d';
import {
  all, delay, easeInCubic, easeInOutCubic, easeOutBack, easeOutCubic, linear, sequence,
  tween, Vector2, waitFor, ThreadGenerator, createSignal,
} from '@revideo/core';
import {
  ACC, BG, CTX, DIM, DISPLAY, DUR, GP, INK, LINE, MINT, MONO, MUTED, PANEL, ROSE, TEXT, TOTAL,
  badge, beat, clearRoutes, cue, fadeOut, kinetic, label, makeCode, makeGraph, makeStrip, measure,
  popIn, travel, Graph,
} from '../lib';

const B = (id: string, fn: () => ThreadGenerator) => beat(id, fn());

/** Big-O with a real superscript, e.g. O(n^(k+1)). */
function bigO(base: string, sup: string, size: number, color: string) {
  const root = new Node({});
  const w1 = measure(base, size), w2 = measure(sup, size * 0.55), w3 = measure(')', size);
  const total = w1 + w2 + w3 + 14;
  let x = -total / 2;
  const t1 = new Txt({text: base, fontFamily: DISPLAY, fontWeight: 700, fontSize: size, fill: color, offset: [-1, 0], x});
  x += w1 + 2;
  const t2 = new Txt({text: sup, fontFamily: DISPLAY, fontWeight: 700, fontSize: size * 0.55, fill: color, offset: [-1, 0], x, y: -size * 0.36});
  x += w2 + 12;
  const t3 = new Txt({text: ')', fontFamily: DISPLAY, fontWeight: 700, fontSize: size, fill: color, offset: [-1, 0], x});
  root.add(t1); root.add(t2); root.add(t3);
  return root;
}

function card(n: string, title: string, x: number, y: number) {
  const r = new Rect({x, y, width: 300, height: 176, radius: 16, fill: PANEL, stroke: LINE, lineWidth: 2, opacity: 0, scale: 0.85});
  r.add(new Txt({text: n, fontFamily: MONO, fontWeight: 700, fontSize: 22, fill: ACC, offset: [-1, -1], x: -126, y: -66}));
  r.add(new Txt({text: title, fontFamily: DISPLAY, fontWeight: 700, fontSize: 34, fill: INK, offset: [-1, 1], x: -126, y: 62}));
  return r;
}

export default makeScene2D('main', function* (view) {
  // ---------- static backdrop ----------
  view.add(new Rect({width: 1920, height: 1080, fill: new Gradient({
    type: 'radial', from: [0, -120], to: [0, -120], fromRadius: 0, toRadius: 1250,
    stops: [{offset: 0, color: '#16130F'}, {offset: 1, color: BG}],
  })}));
  view.add(new Grid({width: 1920, height: 1080, spacing: 80, stroke: '#FFFFFF', lineWidth: 1, opacity: 0.03}));
  const glow = new Circle({size: 1300, x: 0, y: -60, fill: new Gradient({
    type: 'radial', fromRadius: 0, toRadius: 650,
    stops: [{offset: 0, color: 'rgba(255,91,46,0.10)'}, {offset: 1, color: 'rgba(255,91,46,0)'}],
  })});
  view.add(glow);
  const stage = new Node({});
  view.add(stage);
  const g: Graph = makeGraph();
  g.root.position([300, -40]);
  view.add(g.root);

  // ---------- HUD ----------
  const hud = new Node({opacity: 0});
  view.add(hud);
  const hudL = label('LC 787', {x: -880, y: -490, fill: INK, weight: 700});
  hudL.offset([-1, 0]);
  const hudT = label('CHEAPEST FLIGHTS WITHIN K STOPS', {x: -756, y: -490});
  hudT.offset([-1, 0]);
  const chapName = label('', {x: 516, y: -490, fill: INK});
  chapName.offset([1, 0]);
  hud.add(hudL); hud.add(hudT); hud.add(chapName);
  const segs: Rect[] = [];
  for (let i = 0; i < 5; i++) {
    const s = new Rect({x: 560 + i * 66 + 28, y: -490, width: 56, height: 5, radius: 3, fill: DIM});
    hud.add(s); segs.push(s);
  }
  const progress = new Rect({x: -960, y: 537, width: 0, height: 4, fill: ACC, offset: [-1, 0]});
  view.add(progress);

  // ---------- captions ----------
  const capBox = new Rect({layout: true, y: 452, padding: [12, 28], radius: 16, fill: 'rgba(10,10,12,0.82)',
    stroke: 'rgba(255,255,255,0.06)', lineWidth: 1, opacity: 0, alignItems: 'center', justifyContent: 'center'});
  const cap = new Txt({text: '', fontFamily: TEXT, fontWeight: 500, fontSize: 33, lineHeight: 46, fill: INK,
    textWrap: true, maxWidth: 1460, textAlign: 'center'});
  capBox.add(cap);
  view.add(capBox);
  CTX.cap = cap; CTX.capBox = capBox;

  // ---------- chapter wipe ----------
  const NAMES = ['THE PROBLEM', 'BRUTE FORCE', 'INTUITION', 'APPROACHES', 'CODE + DRY RUN'];
  let chapterNode: Node | null = null;
  function* wipe(n: number, title: string, sub: string, setup: () => void) {
    const panel = new Rect({width: 1920, height: 1080, fill: ACC, x: -1920});
    view.insert(panel, view.children().indexOf(capBox));
    const num = kinetic(`0${n}`, {size: 300, fill: BG, y: -90});
    const ttl = kinetic(title, {size: 92, fill: BG, y: 120});
    const sb = label(sub, {y: 222, fill: BG, size: 22, weight: 700});
    sb.opacity(0);
    panel.add(num.root); panel.add(ttl.root); panel.add(sb);
    yield* panel.x(0, 0.5, easeInOutCubic);
    chapterNode?.remove();
    chapterNode = new Node({});
    stage.add(chapterNode);
    setup();
    chapName.text(`0${n} · ${NAMES[n - 1]}`);
    segs.forEach((s, i) => s.fill(i < n - 1 ? INK : i === n - 1 ? ACC : DIM));
    yield* all(num.in(0.6, 0.08), delay(0.15, ttl.in(0.6, 0.06)), delay(0.4, sb.opacity(1, 0.3)));
    yield* waitFor(Math.max(0.3, DUR[`${['p', 'b', 'q', 'a', 'c'][n - 1]}1`] - 2.4));
    yield* panel.x(1920, 0.55, easeInOutCubic);
    panel.remove();
  }
  const C = () => chapterNode!;

  // ====================== INTRO ======================
  chapterNode = new Node({});
  stage.add(chapterNode);
  const t1 = kinetic('Cheapest\nflights.', {size: 200, y: -110, lead: 200});
  const t2 = kinetic('within *k* stops.', {size: 86, y: 150, fill: MUTED});
  const t3 = label('LEETCODE 787  ·  GRAPH  ·  MEDIUM', {y: 250, size: 22});
  t3.opacity(0);
  C().add(t1.root); C().add(t2.root); C().add(t3);
  yield progress.width(1920, TOTAL, linear);
  yield* B('i1', function* () {
    yield* t1.in(0.8, 0.12);
    yield* all(t2.in(0.6, 0.08), delay(0.4, t3.opacity(1, 0.5)));
  });
  const cards = [['01', 'Problem'], ['02', 'Brute force'], ['03', 'Intuition'], ['04', 'Approaches'], ['05', 'C++ + dry run']]
    .map(([n, t], i) => card(n, t, -680 + i * 340, 0));
  yield* B('i2', function* () {
    yield* all(t1.out(), t2.out(), t3.opacity(0, 0.3));
    cards.forEach(c => C().add(c));
    const keys = ['the problem', 'brute force', 'the intuition', 'every approach', 'the final'];
    yield* all(...cards.map((c, i) => delay(cue('i2', keys[i]) - 0.5, all(c.opacity(1, 0.35), c.scale(1, 0.5, easeOutBack)))));
    yield* waitFor(0.5);
    yield* all(
      hud.opacity(1, 0.5),
      ...cards.map((c, i) => all(
        c.position([segs[i].x(), -490], 0.7, easeInOutCubic), c.scale([0.19, 0.03], 0.7, easeInOutCubic),
        c.opacity(0, 0.7, easeInCubic))),
    );
  });

  // ====================== 1. PROBLEM ======================
  yield* beat('p1', wipe(1, 'The problem', 'PART 1 OF 5', () => {}));
  yield* B('p2', function* () {
    const k = kinetic('*n* = 4', {size: 150, x: -560, y: -110});
    const sub = label('CITIES  0 · 1 · 2 · 3', {x: -560, y: 10, size: 22});
    sub.opacity(0);
    C().add(k.root); C().add(sub);
    yield* all(k.in(), delay(0.3, sub.opacity(1, 0.4)),
      delay(cue('p2', 'numbered') - 0.6, sequence(0.25, ...g.nodes.map(n => popIn(n)))));
    yield* waitFor(0.5);
    yield* all(k.out(), sub.opacity(0, 0.3));
  });
  // the triple, annotated
  const cw = 64 * 0.6, trip = new Node({x: -560, y: -90});
  const tripTxt = new Txt({text: '[0, 1, 100]', fontFamily: MONO, fontWeight: 600, fontSize: 64, fill: INK, opacity: 0});
  trip.add(tripTxt);
  const marks = [[1, 'FROM'], [4, 'TO'], [8, 'PRICE']].map(([ci, t]) => {
    const x = -(11 * cw) / 2 + ((ci as number) + 0.5) * cw;
    const n = new Node({x, opacity: 0});
    n.add(new Line({points: [[0, 42], [0, 74]], stroke: ACC, lineWidth: 2}));
    n.add(label(t as string, {y: 96, fill: ACC, size: 20, weight: 700}));
    trip.add(n);
    return n;
  });
  yield* B('p3', function* () {
    C().add(trip);
    yield* tripTxt.opacity(1, 0.4);
    yield* all(
      delay(cue('p3', 'from,') - 0.6, all(marks[0].opacity(1, 0.3), (function* () { marks[0].y(-12); yield* marks[0].y(0, 0.3); })())),
      delay(cue('p3', 'to,') - 0.6, all(marks[1].opacity(1, 0.3))),
      delay(cue('p3', 'price.') - 0.6, all(marks[2].opacity(1, 0.3))),
      delay(cue('p3', 'fly from') - 0.6, all(
        g.edges['01'].base.end(1, 0.9, easeInOutCubic), delay(0.6, popIn(g.edges['01'].tag)),
        g.nodes[0].stroke(ACC, 0.3).wait(1.2).to(INK, 0.4), delay(0.8, g.nodes[1].stroke(ACC, 0.3).wait(0.6).to(INK, 0.4)),
      )),
    );
  });
  // flight list
  const list = new Node({x: -600, y: -230});
  const listHead = label('FLIGHTS', {x: -150, y: -60, fill: MUTED});
  listHead.offset([-1, 0]);
  const rows = ['[0, 1, 100]', '[1, 2, 100]', '[2, 0, 100]', '[1, 3, 600]', '[2, 3, 200]'].map((s, i) => {
    const t = new Txt({text: s, fontFamily: MONO, fontWeight: 500, fontSize: 34, fill: INK, offset: [-1, 0], x: -150, y: i * 54, opacity: 0});
    list.add(t);
    return t;
  });
  list.add(listHead);
  listHead.opacity(0);
  yield* B('p4', function* () {
    C().add(list);
    yield* all(
      trip.position([-600 - 150 + (11 * 34 * 0.6) / 2, -230], 0.6, easeInOutCubic), trip.scale(34 / 64, 0.6, easeInOutCubic),
      ...marks.map(m => m.opacity(0, 0.3)), listHead.opacity(1, 0.5),
    );
    rows[0].opacity(1); trip.remove();
    const order = ['12', '20', '13', '23'];
    yield* sequence(0.42, ...order.map((k, i) => all(
      rows[i + 1].opacity(1, 0.3), (function* () { rows[i + 1].x(-170); yield* rows[i + 1].x(-150, 0.35, easeOutCubic); })(),
      g.edges[k].base.end(1, 0.6, easeInOutCubic), delay(0.35, popIn(g.edges[k].tag)),
    )));
  });
  const srcB = badge('SRC', GP[0].add([0, -88]), ACC), dstB = badge('DST', GP[3].add([0, -88]), MINT);
  g.badges.add(srcB); g.badges.add(dstB);
  yield* B('p5', function* () {
    yield* all(
      delay(cue('p5', 'source') - 0.4, all(g.rings[0].end(1, 0.7, easeInOutCubic), popIn(srcB))),
      delay(cue('p5', 'destination') - 0.4, all((function* () { g.rings[3].stroke(MINT); yield* g.rings[3].end(1, 0.7, easeInOutCubic); })(), popIn(dstB))),
    );
  });
  const kk = kinetic('*k* = 1', {size: 120, x: -560, y: 150});
  const kdef = new Txt({text: 'stop = a city you land in, between', fontFamily: TEXT, fontWeight: 500, fontSize: 28, fill: MUTED, x: -560, y: 250, opacity: 0});
  yield* B('p6', function* () {
    C().add(kk.root); C().add(kdef);
    yield* all(kk.in(), delay(cue('p6', 'A stop') - 0.3, kdef.opacity(1, 0.4)));
    [1, 2].forEach(i => g.nodes[i].lineDash([10, 8]));
    yield* all(...[1, 2].map(i => g.nodes[i].stroke(ACC, 0.4)));
  });
  // readout under the graph
  const ro = new Node({x: 300, y: 300});
  const roRoute = new Txt({text: '', fontFamily: MONO, fontWeight: 600, fontSize: 34, fill: INK, x: -390, offset: [-1, 0]});
  const roStops = new Txt({text: '', fontFamily: MONO, fontWeight: 600, fontSize: 34, fill: INK, x: 40, offset: [-1, 0]});
  const cost = createSignal(0);
  const roCost = new Txt({text: () => `COST ${Math.round(cost())}`, fontFamily: MONO, fontWeight: 700, fontSize: 34, fill: INK, x: 260, offset: [-1, 0]});
  const strike = new Line({points: [[250, 0], [470, 0]], stroke: ROSE, lineWidth: 5, end: 0});
  ro.add(roRoute); ro.add(roStops); ro.add(roCost); ro.add(strike);
  ro.opacity(0);
  const stopB1 = badge('STOP', GP[1].add([0, -88]), ACC), stopB2 = badge('STOP', GP[2].add([0, 88]), ROSE);
  g.badges.add(stopB1); g.badges.add(stopB2);
  yield* B('p7', function* () {
    view.add(ro);
    ro.reparent(C());
    roRoute.text('0→1→3'); roStops.text('STOPS 1');
    g.nodes[1].lineDash([]); g.nodes[2].lineDash([]);
    yield* all(
      g.nodes[1].stroke(INK, 0.3), g.nodes[2].stroke(INK, 0.3),
      ro.opacity(1, 0.4),
      travel(g, [0, 1, 3], ACC, 0.9),
      delay(cue('p7', 'in city 1') - 0.4, popIn(stopB1)),
      delay(cue('p7', 'It costs') - 0.3, cost(700, 1.4, easeOutCubic)),
    );
    roStops.fill(MINT);
  });
  yield* B('p8', function* () {
    yield* all(clearRoutes(g, 0.3), stopB1.opacity(0, 0.3));
    stopB1.fill(ROSE); stopB1.scale(0);
    roRoute.text('0→1→2→3'); roStops.text('STOPS 2').fill(INK); cost(0);
    yield* all(
      travel(g, [0, 1, 2, 3], ROSE, 0.75),
      delay(0.4, cost(400, 1.6, easeOutCubic)),
      delay(cue('p8', 'lands in city 1') - 0.3, sequence(0.5, popIn(stopB1), popIn(stopB2))),
      delay(cue('p8', 'two stops') - 0.3, all(roStops.fill(ROSE, 0.3), roStops.scale(1.15, 0.2).to(1, 0.2))),
      delay(cue('p8', 'not allowed') - 0.4, all(strike.end(1, 0.4, easeOutCubic), roCost.opacity(0.45, 0.4))),
    );
  });
  const ans = kinetic('~700.~', {size: 180, x: -560, y: 170});
  const ansSub = label('NO ROUTE FITS?  RETURN -1', {x: -560, y: 285, size: 20});
  ansSub.opacity(0);
  yield* B('p9', function* () {
    yield* all(kk.out(), kdef.opacity(0, 0.3), clearRoutes(g, 0.3), stopB1.opacity(0, 0.3), stopB2.opacity(0, 0.3), strike.opacity(0, 0.3));
    roRoute.text('0→1→3'); roStops.text('STOPS 1').fill(MINT); roCost.opacity(1); cost(700); roCost.fill(MINT);
    C().add(ans.root); C().add(ansSub);
    for (const k of ['01', '13']) { g.edges[k].hi.stroke(MINT); }
    yield* all(ans.in(0.7), g.edges['01'].hi.end(1, 0.5), delay(0.3, g.edges['13'].hi.end(1, 0.5)),
      delay(cue('p9', 'If no route') - 0.3, ansSub.opacity(1, 0.4)));
  });
  // k dial
  const tiles = [['k = 0', '-1', ROSE], ['k = 1', '700', MINT], ['k = 2', '400', MINT]].map(([k, v, c], i) => {
    const r = new Rect({x: -760 + i * 200, y: 170, width: 180, height: 150, radius: 14, fill: PANEL, stroke: LINE, lineWidth: 2, opacity: 0, scale: 0.8});
    r.add(label(k, {y: -42, size: 22, fill: MUTED}));
    const t = new Txt({text: v, fontFamily: DISPLAY, fontWeight: 700, fontSize: 64, fill: c, y: 18});
    r.add(t);
    return r;
  });
  const noDirect = new Line({points: [GP[0].add([60, 0]), GP[3].add([-60, 0])], stroke: ROSE, lineWidth: 3, lineDash: [12, 10], end: 0});
  const noDirectX = new Txt({text: '✕  no direct flight', fontFamily: MONO, fontWeight: 600, fontSize: 24, fill: ROSE, y: 36, opacity: 0});
  yield* B('p10', function* () {
    yield* all(ans.out(), ansSub.opacity(0, 0.3), ro.opacity(0, 0.3));
    tiles.forEach(t => C().add(t));
    yield* sequence(0.12, ...tiles.map(t => all(t.opacity(1, 0.3), t.scale(1, 0.4, easeOutBack))));
    tiles[1].stroke(MINT, 0.3);
    yield* all(
      delay(cue('p10', 'k equals 2') - 1.2, all(
        tiles[1].stroke(LINE, 0.3), tiles[2].stroke(MINT, 0.3), tiles[2].scale(1.08, 0.3),
        clearRoutes(g, 0.3), delay(0.35, travel(g, [0, 1, 2, 3], MINT, 0.5)),
      )),
      delay(cue('p10', 'k equals 0') - 1.2, all(
        tiles[2].stroke(LINE, 0.3), tiles[2].scale(1, 0.3), tiles[0].stroke(ROSE, 0.3), tiles[0].scale(1.08, 0.3),
        clearRoutes(g, 0.3),
        (function* () { g.root.add(noDirect); g.root.add(noDirectX); yield* all(noDirect.end(1, 0.6), delay(0.4, noDirectX.opacity(1, 0.3))); })(),
      )),
    );
  });

  // ====================== 2. BRUTE FORCE ======================
  yield* beat('b1', wipe(2, 'Brute force', 'PART 2 OF 5', () => {
    noDirect.remove(); noDirectX.remove();
    for (const e of Object.values(g.edges)) { e.hi.end(0); e.tag.stroke(LINE); }
    g.root.position([-640, -190]).scale(0.42);
    for (const b of [stopB1, stopB2]) b.opacity(0);
    glow.position([250, -60]);
  }));
  const tree = new Node({x: 250, y: 0});
  type TN = {c: Circle; edge?: Line; tag: Txt};
  const tnode = (d: number, x: number, y: number, cost: string, parent?: Vector2, ghost = false): TN => {
    const c = new Circle({x, y, size: 64, fill: PANEL, stroke: ghost ? DIM : INK, lineWidth: 3, scale: 0, opacity: 0, lineDash: ghost ? [8, 6] : []});
    c.add(new Txt({text: String(d), fontFamily: DISPLAY, fontWeight: 700, fontSize: 30, fill: ghost ? MUTED : INK}));
    const tag = new Txt({text: cost, fontFamily: MONO, fontSize: 22, fontWeight: 600, fill: MUTED, x: x + 58, y, offset: [-1, 0], opacity: 0});
    let edge: Line | undefined;
    if (parent) {
      const dir = new Vector2(x, y).sub(parent).normalized;
      edge = new Line({points: [parent.add(dir.scale(36)), new Vector2(x, y).sub(dir.scale(38))], stroke: ghost ? DIM : '#6A655E',
        lineWidth: 3, endArrow: true, arrowSize: 12, end: 0, lineDash: ghost ? [8, 6] : []});
      tree.add(edge);
    }
    tree.add(c); tree.add(tag);
    return {c, edge, tag};
  };
  const P = (x: number, y: number) => new Vector2(x, y);
  const T0 = tnode(0, 0, -310, '0');
  const T1 = tnode(1, 0, -160, '100', P(0, -310));
  const T2 = tnode(2, -200, -10, '200', P(0, -160));
  const T3 = tnode(3, 200, -10, '700', P(0, -160));
  const G0 = tnode(0, -330, 140, '300', P(-200, -10), true);
  const G3 = tnode(3, -70, 140, '400', P(-200, -10), true);
  const lvl = ['FLIGHT 1', 'FLIGHT 2', 'FLIGHT 3'].map((t, i) => {
    const l = label(t, {x: -520, y: -85 + i * 150 - 150, size: 18});
    l.offset([-1, 0]); l.opacity(0); tree.add(l);
    return l;
  });
  const limit = new Line({points: [[-560, 65], [560, 65]], stroke: ROSE, lineWidth: 2, lineDash: [10, 8], end: 0});
  const limitL = label('LIMIT  k + 1 = 2 FLIGHTS', {x: 560, y: 40, fill: ROSE, size: 18, weight: 700});
  limitL.offset([1, 0]); limitL.opacity(0);
  tree.add(limit); tree.add(limitL);
  const grow = (n: TN, d = 0.4) => all(n.edge ? n.edge.end(1, d, easeOutCubic) : waitFor(0), delay(d * 0.6, popIn(n.c, 0.35)), delay(d * 0.8, n.tag.opacity(1, 0.3)));
  yield* B('b2', function* () {
    C().add(tree);
    yield* all(
      sequence(0.5, popIn(T0.c), T0.tag.opacity(1, 0.3)),
      delay(cue('b2', 'try every flight out') - 0.3, all(grow(T1), lvl[0].opacity(1, 0.3))),
      delay(cue('b2', 'From each city') - 0.2, all(sequence(0.25, grow(T2), grow(T3)), lvl[1].opacity(1, 0.3))),
      delay(cue('b2', 'Stop after') - 0.4, all(limit.end(1, 0.7, easeInOutCubic), delay(0.3, limitL.opacity(1, 0.3)),
        delay(0.5, all(sequence(0.2, grow(G0), grow(G3)), lvl[2].opacity(0.5, 0.3))))),
    );
  });
  yield* B('b3', function* () {
    T3.tag.text('700 ✓'); G3.tag.text('400 ✕ too many flights');
    yield* all(
      T3.c.stroke(MINT, 0.3), T3.c.scale(1.15, 0.25).to(1, 0.3), T3.tag.fill(MINT, 0.3),
      T2.c.opacity(0.6, 0.3), G3.tag.fill(ROSE, 0.3),
      delay(0.2, travel(g, [0, 1, 3], MINT, 0.5)),
    );
  });
  // exponential fan
  const fan = new Node({x: 250, y: 0, opacity: 0});
  const levels: Node[] = [];
  const BR = 3, DEPTH = 5, TOP = -340, STEP = 92, SPAN = 1240;
  let prev: Vector2[] = [new Vector2(0, TOP)];
  for (let d = 0; d <= DEPTH; d++) {
    const L = new Node({opacity: 0});
    const cur: Vector2[] = [];
    if (d === 0) {
      L.add(new Circle({position: prev[0], size: 22, fill: INK}));
      cur.push(prev[0]);
    } else {
      const count = Math.pow(BR, d), sp = SPAN / count;
      for (let i = 0; i < count; i++) {
        const p = new Vector2(-SPAN / 2 + sp / 2 + i * sp, TOP + d * STEP);
        const par = prev[Math.floor(i / BR)];
        L.add(new Line({points: [par, p], stroke: d > 2 ? ACC : '#6A655E', lineWidth: d > 3 ? 1 : 2, opacity: d > 3 ? 0.55 : 0.9}));
        L.add(new Circle({position: p, size: Math.max(5, 20 - d * 3.4), fill: d > 2 ? ACC : INK}));
        cur.push(p);
      }
    }
    fan.add(L); levels.push(L); prev = cur;
  }
  const bo = bigO('O(n', 'k+1', 112, ACC);
  bo.position([250, 250]); bo.opacity(0); bo.scale(0.9);
  const boSub = label('TIME            O(k) SPACE', {x: 250, y: 345, size: 20, fill: MUTED});
  boSub.opacity(0);
  yield* B('b4', function* () {
    C().add(fan); C().add(bo); C().add(boSub);
    yield* all(tree.opacity(0, 0.4), fan.opacity(1, 0.3));
    tree.remove();
    yield* all(
      sequence(0.32, ...levels.map((L, i) => L.opacity(1, 0.3 - i * 0.03))),
      delay(cue('b4', "That's O") - 0.8, all(bo.opacity(1, 0.4), bo.scale(1, 0.6, easeOutBack))),
      delay(cue('b4', 'and O of k') - 0.5, boSub.opacity(1, 0.4)),
    );
  });
  const rep = new Node({});
  const repL = label('SAME SUBPROBLEMS, SOLVED AGAIN AND AGAIN', {x: 250, y: 345, size: 20, fill: ACC, weight: 700});
  repL.opacity(0);
  yield* B('b5', function* () {
    fan.add(rep);
    const lv = levels[3].children().filter(n => n instanceof Circle) as Circle[];
    const picks = [1, 4, 7, 10, 13, 16, 19, 22, 25].map(i => lv[i]);
    const rings = picks.map(p => new Circle({position: p.position(), size: 16, stroke: MINT, lineWidth: 3, opacity: 0}));
    rings.forEach(r => rep.add(r));
    C().add(repL);
    yield* all(boSub.opacity(0, 0.3), delay(0.3, repL.opacity(1, 0.4)),
      sequence(0.12, ...rings.map(r => all(r.opacity(1, 0.2), r.size(44, 0.5, easeOutCubic)))),
      delay(1.5, levels[3].opacity(0.4, 0.4)));
  });

  // ====================== 3. INTUITION ======================
  yield* beat('q1', wipe(3, 'Intuition', 'THREE QUESTIONS', () => {
    g.root.opacity(0); for (const e of Object.values(g.edges)) { e.hi.end(0); e.tag.stroke(LINE); }
    glow.position([0, -40]);
  }));
  const qhead = (n: number, text: string, size = 92) => {
    const q = new Node({});
    const ql = label(`QUESTION ${n}`, {y: -190, fill: ACC, weight: 700, size: 24});
    ql.opacity(0);
    const k = kinetic(text, {size, y: 0});
    q.add(ql); q.add(k.root);
    C().add(q);
    return {q, ql, k};
  };
  const Q1 = qhead(1, 'What does *at* *most* *k* *stops*\nreally limit?');
  yield* B('q2', function* () {
    yield* all(Q1.ql.opacity(1, 0.4), Q1.k.in(0.75, 0.09));
  });
  // route strip 0 → 1 → 3
  const rs = new Node({y: 0});
  const rp = [-420, 0, 420];
  const rc = rp.map((x, i) => {
    const c = new Circle({x, size: 116, fill: PANEL, stroke: INK, lineWidth: 3, scale: 0, opacity: 0});
    c.add(new Txt({text: ['0', '1', '3'][i], fontFamily: DISPLAY, fontWeight: 700, fontSize: 52, fill: INK}));
    rs.add(c);
    return c;
  });
  const re = [0, 1].map(i => {
    const l = new Line({points: [[rp[i] + 70, 0], [rp[i + 1] - 72, 0]], stroke: MINT, lineWidth: 6, endArrow: true, arrowSize: 18, end: 0});
    rs.add(l);
    return l;
  });
  const fl = [0, 1].map(i => { const l = label(`FLIGHT ${i + 1}`, {x: (rp[i] + rp[i + 1]) / 2, y: -40, fill: MINT, weight: 700}); l.opacity(0); rs.add(l); return l; });
  const stopTag = badge('STOP', new Vector2(0, 100), ACC);
  const endTags = [label('SRC', {x: -420, y: 100}), label('DST', {x: 420, y: 100})];
  endTags.forEach(t => { t.opacity(0); rs.add(t); });
  rs.add(stopTag);
  const eq = kinetic('*k* stops = at most ~k+1~ flights', {size: 64, y: 250});
  yield* B('q3', function* () {
    C().add(rs); C().add(eq.root);
    yield* all(Q1.q.position([0, -330], 0.6, easeInOutCubic), Q1.q.scale(0.5, 0.6, easeInOutCubic),
      delay(0.2, sequence(0.15, ...rc.map(c => popIn(c)))), delay(0.5, all(...re.map(l => l.end(1, 0.6))), ...endTags.map(t => t.opacity(1, 0.4))));
    yield* all(
      delay(cue('q3', 'Stops are') - 1.4, popIn(stopTag)),
      delay(cue('q3', 'Flights are') - 1.4, sequence(0.2, ...fl.map(f => f.opacity(1, 0.3)))),
      delay(cue('q3', 'So k stops') - 1.6, eq.in(0.6, 0.06)),
    );
  });
  const Q2 = qhead(2, 'Cheapest price with *i* flights.\nHow do you get *i+1?*', 84);
  Q2.q.opacity(0);
  yield* B('q4', function* () {
    yield* all(Q1.q.opacity(0, 0.4), rs.opacity(0, 0.4), eq.out());
    rs.remove(); Q1.q.remove();
    Q2.q.opacity(1);
    yield* all(Q2.ql.opacity(1, 0.4), Q2.k.in(0.75, 0.08));
  });
  // rows as a table
  g.root.position([600, -10]).scale(0.5);
  const rowY = [-200, -50, 100];
  const row0 = makeStrip(['0', '∞', '∞', '∞'], {label: 'ROW 0', x: -170, y: rowY[0], cell: 96});
  const row1 = makeStrip(['0', '100', '∞', '∞'], {label: 'ROW i', x: -170, y: rowY[1], cell: 96, idx: false});
  const row2 = makeStrip(['0', '100', '∞', '∞'], {label: 'ROW i+1', x: -170, y: rowY[2], cell: 96, idx: false});
  const formula = new Txt({text: 'next[v] = min(next[v], dist[u] + w)', fontFamily: MONO, fontWeight: 600, fontSize: 32, fill: INK, x: -170, y: 260, opacity: 0});
  const chip = (txt: string, color: string) => {
    const r = new Rect({fill: color, radius: 10, padding: [6, 12], layout: true, opacity: 0});
    r.add(new Txt({text: txt, fontFamily: MONO, fontWeight: 700, fontSize: 22, fill: BG}));
    return r;
  };
  const cellX = (i: number) => -170 - (4 * 96 + 36) / 2 + 48 + i * 108;
  yield* B('q5', function* () {
    yield* all(Q2.q.position([0, -350], 0.6, easeInOutCubic), Q2.q.scale(0.46, 0.6, easeInOutCubic));
    for (const r of [row1, row2]) { r.root.opacity(0); C().add(r.root); }
    C().add(formula);
    yield* all(row1.root.opacity(1, 0.4), delay(0.2, row2.root.opacity(1, 0.4)), g.root.opacity(1, 0.5));
    const fly = function* (u: number, v: number, w: number, val: string, e: string) {
      const c = chip(`+${w}`, ACC);
      C().add(c);
      c.position([cellX(u), rowY[1]]);
      g.edges[e].hi.stroke(ACC);
      yield* all(row1.cells[u].stroke(ACC, 0.2), c.opacity(1, 0.2), g.edges[e].hi.end(1, 0.5));
      yield* c.position([cellX(v), rowY[2]], 0.6, easeInOutCubic);
      yield* all(c.opacity(0, 0.15), row2.set(v, val, ACC), row1.cells[u].stroke(LINE, 0.3));
      c.remove();
    };
    yield* fly(1, 2, 100, '200', '12');
    yield* all(fly(1, 3, 600, '700', '13'), delay(0.3, formula.opacity(1, 0.5)));
  });
  const flightsL = ['≤ 0 FLIGHTS', '≤ 1 FLIGHT', '≤ 2 FLIGHTS'].map((t, i) => {
    const l = label(t, {x: 130, y: rowY[i], size: 18, fill: MUTED}); l.offset([-1, 0]); l.opacity(0); return l;
  });
  yield* B('q6', function* () {
    flightsL.forEach(l => C().add(l));
    row0.root.opacity(0); C().add(row0.root);
    (row1.root.children().find(n => n instanceof Txt && (n as Txt).text() === 'ROW i') as Txt)?.text('ROW 1');
    (row2.root.children().find(n => n instanceof Txt && (n as Txt).text() === 'ROW i+1') as Txt)?.text('ROW 2');
    yield* all(formula.opacity(0, 0.3), clearRoutes(g, 0.3), row0.root.opacity(1, 0.4), ...flightsL.map(l => l.opacity(1, 0.4)));
    const pulse = (s: typeof row0, edges: string[], color: string) => all(
      ...s.cells.map(c => c.stroke(color, 0.25).wait(0.9).to(LINE, 0.4)),
      ...edges.map(e => { g.edges[e].hi.stroke(color); return g.edges[e].hi.end(1, 0.5); }),
    );
    yield* all(
      delay(cue('q6', 'Row zero') - 1.0, all(pulse(row0, [], ACC), g.nodes[0].stroke(ACC, 0.3).wait(1).to(INK, 0.3))),
      delay(cue('q6', 'Row one') - 1.0, pulse(row1, ['01'], ACC)),
      delay(cue('q6', 'Row two') - 1.0, pulse(row2, ['12', '13'], MINT)),
    );
  });
  const Q3 = qhead(3, 'Why not update *one* *array*\nin place?');
  Q3.q.opacity(0);
  yield* B('q7', function* () {
    yield* all(...[row0, row1, row2].map(r => r.root.opacity(0, 0.4)), ...flightsL.map(l => l.opacity(0, 0.3)), Q2.q.opacity(0, 0.4),
      g.root.opacity(0, 0.4), clearRoutes(g, 0.3));
    [row0, row1, row2].forEach(r => r.root.remove());
    Q3.q.opacity(1);
    yield* all(Q3.ql.opacity(1, 0.4), Q3.k.in(0.75, 0.08));
  });
  const one = makeStrip(['0', '∞', '∞', '∞'], {label: 'dist', x: -170, y: -60, cell: 104});
  const roundL = label('ONE ROUND, IN PLACE', {x: -170, y: -190, fill: ACC, weight: 700});
  const flightsUsed = createSignal(0);
  const fu = new Txt({text: () => `flights in dist[3]'s route: ${flightsUsed()}`, fontFamily: MONO, fontWeight: 600, fontSize: 28, fill: INK, x: -170, y: 90, opacity: 0});
  const ox = (i: number) => -170 - (4 * 104 + 36) / 2 + 52 + i * 116;
  yield* B('q8', function* () {
    yield* all(Q3.q.position([0, -350], 0.6, easeInOutCubic), Q3.q.scale(0.46, 0.6, easeInOutCubic));
    one.root.opacity(0); roundL.opacity(0);
    C().add(one.root); C().add(roundL); C().add(fu);
    yield* all(one.root.opacity(1, 0.4), roundL.opacity(1, 0.4), g.root.opacity(1, 0.4));
    const arc = (a: number, b: number) => {
      const l = new Line({points: [[ox(a), -112], [(ox(a) + ox(b)) / 2, -150], [ox(b), -112]], radius: 40, stroke: ACC, lineWidth: 4, endArrow: true, arrowSize: 12, end: 0});
      C().add(l);
      return l;
    };
    const step = (e: string, i: number, v: string, from?: number) => all(
      (function* () { g.edges[e].hi.stroke(ACC); yield* g.edges[e].hi.end(1, 0.5); })(),
      from !== undefined ? arc(from, i).end(1, 0.5) : waitFor(0),
      delay(0.4, one.set(i, v, ACC)),
    );
    yield* all(
      delay(cue('q8', '0 to 1 writes') - 1.0, step('01', 1, '100')),
      delay(cue('q8', 'Then 1 to 2') - 1.0, step('12', 2, '200', 1)),
      delay(cue('q8', 'Then 2 to 3') - 1.0, all(step('23', 3, '400', 2), delay(0.6, all(fu.opacity(1, 0.3), flightsUsed(3, 0.8, linear))))),
    );
  });
  const bad = kinetic('1 round = 3 flights', {fill: ROSE, size: 84, x: -170, y: 220});
  yield* B('q9', function* () {
    C().add(bad.root);
    yield* all(bad.in(0.55, 0.06), one.cells[3].stroke(ROSE, 0.2), one.txts[3].fill(ROSE, 0.2),
      delay(0.3, one.root.x(-160, 0.05).to(-180, 0.07).to(-164, 0.06).to(-170, 0.06)));
  });
  const rd = makeStrip(['0', '∞', '∞', '∞'], {label: 'dist · READ', x: -170, y: -120, cell: 104});
  const wr = makeStrip(['0', '∞', '∞', '∞'], {label: 'next · WRITE', x: -170, y: 60, cell: 104, idx: false, labelColor: ACC});
  const rule = kinetic('Read *old.* Write *new.*', {size: 70, x: -170, y: 240});
  yield* B('q10', function* () {
    yield* all(bad.out(), fu.opacity(0, 0.3), one.root.opacity(0, 0.3), roundL.opacity(0, 0.3), clearRoutes(g, 0.3),
      ...C().children().filter(n => n instanceof Line).map(n => n.opacity(0, 0.3)));
    one.root.remove();
    rd.root.opacity(0); wr.root.opacity(0);
    C().add(rd.root); C().add(wr.root); C().add(rule.root);
    yield* all(rd.root.opacity(1, 0.4), delay(0.2, wr.root.opacity(1, 0.4)));
    const down = new Line({points: [[ox(0), -70], [ox(1), 10]], stroke: ACC, lineWidth: 4, endArrow: true, arrowSize: 12, end: 0});
    C().add(down);
    g.edges['01'].hi.stroke(MINT);
    yield* all(down.end(1, 0.5), g.edges['01'].hi.end(1, 0.5), delay(0.4, wr.set(1, '100', MINT)));
    const skip = chip('1→2 reads old ∞: skip', MUTED);
    C().add(skip); skip.position([ox(2) + 40, -10]);
    yield* all(skip.opacity(1, 0.3), rule.in(0.6, 0.07));
  });

  // ====================== 4. APPROACHES ======================
  yield* beat('a1', wipe(4, 'Every approach', 'TIME · SPACE · VERDICT', () => {
    for (const e of Object.values(g.edges)) { e.hi.end(0); e.tag.stroke(LINE); }
    g.root.position([705, -40]).scale(0.46).opacity(0.0);
    glow.position([-200, -60]);
  }));
  const COLS = {name: -860, time: -330, space: 10, bar: 230};
  const head = new Node({y: -330});
  [['APPROACH', COLS.name], ['TIME', COLS.time], ['SPACE', COLS.space], ['COST', COLS.bar]].forEach(([t, x]) => {
    const l = label(t as string, {x: x as number, size: 18}); l.offset([-1, 0]); head.add(l);
  });
  head.add(new Line({points: [[-860, 30], [420, 30]], stroke: LINE, lineWidth: 2}));
  head.opacity(0);
  const RY = (i: number) => -250 + i * 92;
  const mkRow = (i: number, name: string, time: string, space: string, bar: number, color: string) => {
    const r = new Node({y: RY(i), opacity: 0, x: 40});
    const bgr = new Rect({x: -220, width: 1300, height: 76, radius: 12, fill: color, opacity: 0});
    r.add(bgr);
    r.add(new Txt({text: name, fontFamily: TEXT, fontWeight: 600, fontSize: 30, fill: INK, offset: [-1, 0], x: COLS.name}));
    r.add(new Txt({text: time, fontFamily: MONO, fontWeight: 600, fontSize: 26, fill: color === ROSE ? ROSE : INK, offset: [-1, 0], x: COLS.time}));
    r.add(new Txt({text: space, fontFamily: MONO, fontWeight: 600, fontSize: 26, fill: INK, offset: [-1, 0], x: COLS.space}));
    const b = new Rect({x: COLS.bar, width: 0, height: 14, radius: 7, fill: color, offset: [-1, 0]});
    r.add(b);
    C().add(r);
    return {r, b, bgr, bar};
  };
  const R1 = mkRow(0, 'Brute-force DFS', 'O(n^(k+1))', 'O(k)', 190, ROSE);
  const R2 = mkRow(1, 'DFS + memo (city, flights)', 'O(k·E)', 'O(n·k)', 46, INK);
  const R3 = mkRow(2, 'BFS by levels', 'O(k·E)', 'O(n+E)', 46, INK);
  const R4 = mkRow(3, 'Dijkstra + stops in state', 'O(E·k·log(E·k))', 'O(n·k)', 84, INK);
  const R5 = mkRow(4, 'Plain Dijkstra', '—', '—', 0, ROSE);
  const R6 = mkRow(5, 'Bellman-Ford, k+1 rounds', 'O(k·E)', 'O(n)', 46, MINT);
  const wrong = new Txt({text: '✕  WRONG ANSWER', fontFamily: MONO, fontWeight: 700, fontSize: 24, fill: ROSE, offset: [-1, 0], x: COLS.bar, opacity: 0});
  R5.r.add(wrong);
  const showRow = (R: ReturnType<typeof mkRow>) => all(R.r.opacity(1, 0.35), R.r.x(0, 0.5, easeOutCubic), delay(0.35, R.b.width(R.bar, 0.7, easeOutCubic)));
  const overflow = new Txt({text: '→ ∞', fontFamily: MONO, fontWeight: 700, fontSize: 24, fill: ROSE, x: COLS.bar + 200, offset: [-1, 0], opacity: 0});
  R1.r.add(overflow);
  yield* B('a2', function* () {
    C().add(head);
    yield* all(head.opacity(1, 0.4), g.root.opacity(1, 0.5), delay(0.3, showRow(R1)), delay(1.0, overflow.opacity(1, 0.3)),
      delay(cue('a2', 'Exponential') - 0.3, R1.bgr.opacity(0.1, 0.3).wait(0.8).to(0, 0.4)));
  });
  yield* B('a3', function* () { yield* showRow(R2); });
  yield* B('a4', function* () { yield* showRow(R3); });
  yield* B('a5', function* () { yield* showRow(R4); });
  const lbl400 = new Txt({text: '400 · 3 flights ✕', fontFamily: MONO, fontWeight: 700, fontSize: 58, fill: ROSE, y: 340, opacity: 0});
  yield* B('a6', function* () {
    g.root.add(lbl400);
    yield* all(showRow(R5), delay(0.4, wrong.opacity(1, 0.3)), R5.bgr.opacity(0.1, 0.3),
      delay(cue('a6', 'It finds') - 0.6, travel(g, [0, 1, 2, 3], ROSE, 0.45)),
      delay(cue('a6', 'but that uses') - 0.3, lbl400.opacity(1, 0.3)));
  });
  const pick = badge('INTERVIEW PICK', new Vector2(0, 0), MINT);
  yield* B('a7', function* () {
    R6.r.add(pick); pick.position([COLS.bar + 150, 0]);
    yield* all(R5.bgr.opacity(0, 0.3), lbl400.opacity(0, 0.3), clearRoutes(g, 0.3), showRow(R6));
    yield* all(
      R6.bgr.opacity(0.12, 0.4),
      ...[R1, R2, R3, R4, R5].map(R => R.r.opacity(0.32, 0.5)),
      delay(cue('a7', 'Simple') - 1.4, popIn(pick)),
      delay(0.3, travel(g, [0, 1, 3], MINT, 0.5)),
    );
  });

  // ====================== 5. CODE + DRY RUN ======================
  const code = makeCode({x: -470, y: -30});
  const dist = makeStrip(['∞', '∞', '∞', '∞'], {label: 'dist', x: 560, y: -40, cell: 88});
  const next = makeStrip(['∞', '∞', '∞', '∞'], {label: 'next', x: 560, y: 110, cell: 88, idx: false, labelColor: ACC});
  const roundLbl = new Txt({text: '', fontFamily: MONO, fontWeight: 700, fontSize: 24, fill: ACC, x: 560, y: -140, letterSpacing: 2});
  const log = new Txt({text: '', fontFamily: MONO, fontWeight: 600, fontSize: 25, fill: INK, x: 560, y: 225});
  yield* beat('c1', wipe(5, 'C++ + dry run', 'BELLMAN-FORD, k + 1 ROUNDS', () => {
    for (const e of Object.values(g.edges)) { e.hi.end(0); e.tag.stroke(LINE); }
    g.root.position([560, -300]).scale(0.42).opacity(1);
    glow.position([-300, -40]);
    C().add(code.root); C().add(roundLbl); C().add(log);
    dist.root.opacity(0); next.root.opacity(0);
    C().add(dist.root); C().add(next.root);
  }));
  const dIdx = (s: typeof dist, i: number) => 560 - (4 * 88 + 36) / 2 + 44 + i * 100;
  yield* B('c2', function* () {
    yield* sequence(0.05, ...code.lines.map(l => all(l.opacity(1, 0.3), l.x(0, 0.4, easeOutCubic))));
    yield* all(code.show(2, 3), dist.root.opacity(1, 0.4),
      delay(cue('c2', 'except the source') - 1.4, dist.set(0, '0', MINT)));
  });
  yield* B('c3', function* () {
    roundLbl.text('k + 1 = 2 ROUNDS'); roundLbl.opacity(0);
    yield* all(code.show(5), roundLbl.opacity(1, 0.4));
  });
  yield* B('c4', function* () {
    yield* code.show(6);
    const ghost = dist.root.clone() as Node;
    view.add(ghost); ghost.reparent(C());
    yield* ghost.y(110, 0.6, easeInOutCubic);
    next.txts[0].text('0').fill(MINT); next.root.opacity(1); ghost.remove();
  });
  yield* B('c5', function* () {
    log.text('relax:  dist[u] + w < next[v] ?');
    log.opacity(0);
    yield* all(code.show(9, 2), log.opacity(1, 0.4));
  });
  const runFlight = function* (u: number, v: number, w: number, ok: string | null, why: string, color = MUTED, t = 0.55) {
    const e = g.edges[`${u}${v}`];
    log.text(`${u}→${v}:  ${why}`).fill(color);
    e.hi.stroke(ok ? ACC : DIM);
    yield* all(e.hi.end(1, t * 0.6), dist.cells[u].stroke(ok ? ACC : DIM, 0.15));
    if (ok) yield* next.set(v, ok, ACC);
    else yield* waitFor(t * 0.4);
    yield* dist.cells[u].stroke(LINE, 0.15);
  };
  const copyDown = function* () {
    yield* code.show(12);
    yield* all(...[0, 1, 2, 3].map(i => next.txts[i].text() !== dist.txts[i].text()
      ? dist.set(i, next.txts[i].text(), MINT) : waitFor(0)));
  };
  yield* B('c6', function* () {
    roundLbl.text('ROUND 0');
    yield* code.show(7, 5);
    yield* runFlight(0, 1, 100, '100', '0 + 100 < ∞  ✓', ACC, 1.2);
    yield* runFlight(1, 2, 100, null, 'dist[1] = ∞, skip', MUTED, 0.6);
    yield* runFlight(2, 0, 100, null, 'dist[2] = ∞, skip', MUTED, 0.5);
    yield* runFlight(1, 3, 600, null, 'dist[1] = ∞, skip', MUTED, 0.5);
    yield* runFlight(2, 3, 200, null, 'dist[2] = ∞, skip', MUTED, 0.5);
    log.text('next = [0, 100, ∞, ∞]').fill(INK);
    yield* copyDown();
  });
  yield* B('c7', function* () {
    yield* clearRoutes(g, 0.2);
    roundLbl.text('ROUND 1');
    yield* code.show(7, 5);
    yield* runFlight(0, 1, 100, null, '0 + 100 = 100, no better', MUTED, 0.5);
    yield* runFlight(1, 2, 100, '200', '100 + 100 = 200  ✓', ACC, 0.9);
    yield* runFlight(2, 0, 100, null, 'old dist[2] = ∞, skip', MUTED, 0.4);
    yield* runFlight(1, 3, 600, '700', '100 + 600 = 700  ✓', ACC, 0.9);
    yield* waitFor(Math.max(0, cue('c7', '2 to 3 is skipped') - 4.6));
    yield* all(runFlight(2, 3, 200, null, 'old dist[2] = ∞ → skip', ROSE, 1.4), dist.cells[2].stroke(ROSE, 0.2).wait(1.6).to(LINE, 0.3));
    yield* copyDown();
  });
  const ret = kinetic('return ~700~', {size: 80, x: 560, y: 260, font: MONO, weight: 700});
  yield* B('c8', function* () {
    yield* all(log.opacity(0, 0.3), code.show(14), clearRoutes(g, 0.2));
    C().add(ret.root);
    for (const k of ['01', '13']) g.edges[k].hi.stroke(MINT);
    yield* all(ret.in(0.6, 0.1), dist.cells[3].stroke(MINT, 0.3), dist.cells[3].scale(1.1, 0.3).to(1, 0.3),
      g.edges['01'].hi.end(1, 0.5), delay(0.3, g.edges['13'].hi.end(1, 0.5)));
  });
  // outro
  const o1 = kinetic('*k* stops = *k+1* flights.', {size: 90, y: -90});
  const o2 = kinetic('Read ~old.~ Write ~new.~', {size: 90, y: 40});
  const o3 = label('BELLMAN-FORD  ·  O(k·E) TIME  ·  O(n) SPACE', {y: 160, size: 24, fill: MUTED});
  o3.opacity(0);
  yield* B('c9', function* () {
    yield* all(code.root.opacity(0, 0.5), dist.root.opacity(0, 0.5), next.root.opacity(0, 0.5), roundLbl.opacity(0, 0.4),
      ret.out(), g.root.position([0, -40], 0.9, easeInOutCubic), g.root.scale(1.1, 0.9, easeInOutCubic), g.root.opacity(0.14, 0.9),
      glow.position([0, -60], 0.9));
    C().add(o1.root); C().add(o2.root); C().add(o3);
    yield* all(o1.in(0.7, 0.07), delay(cue('c9', 'And read') - 1.6, o2.in(0.7, 0.07)), delay(cue('c9', 'And read') - 0.8, o3.opacity(1, 0.5)));
  });
  yield* all(hud.opacity(0, 0.4), capBox.opacity(0, 0.4));
});
