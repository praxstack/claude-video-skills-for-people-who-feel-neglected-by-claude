// Shared look, timing and building blocks for the LC 787 Revideo explainer.
import {Circle, Line, Node, Rect, Txt} from '@revideo/2d';
import {
  all, delay, easeInCubic, easeOutBack, easeOutCubic, easeOutQuart, sequence,
  tween, useThread, Vector2, waitFor, ThreadGenerator, createSignal, SimpleSignal,
} from '@revideo/core';
import script from '../script.json';
import voice from '../voice/durations.json';

// ---------- palette + type ----------
export const BG = '#0B0B0D';
export const PANEL = '#141417';
export const INK = '#F2EDE4';
export const MUTED = '#8C877F';
export const DIM = '#45423D';
export const LINE = '#2A2927';
export const ACC = '#FF5B2E';   // signal orange: the thing being looked at
export const MINT = '#7BE3B5';  // valid / answer
export const ROSE = '#FF4F6E';  // illegal / wrong
export const DISPLAY = 'Inter Display';
export const TEXT = 'Inter';
export const MONO = "'JetBrains Mono', 'LC787 symbols'";   // LC787 symbols: ✓ and ✕, see fonts/mono-symbols.css

// ---------- timing (driven by the real voice lengths) ----------
export const LEAD = 0.25;   // voice starts this long after a beat starts
const PAD = 0.35;           // breath after each line
const EXTRA: Record<string, number> = {
  i1: 0.8, i2: 0.6, p1: 1.1, b1: 1.1, q1: 1.1, a1: 1.1, c1: 1.1,
  q2: 1.4, q4: 1.4, q7: 1.4, p9: 0.4, b4: 0.5, q9: 0.4, a7: 0.8, c8: 0.6, c9: 1.8,
};
type Line_ = {id: string; ch: number; say: string; cap?: string};
export const LINES: Record<string, Line_> = Object.fromEntries((script as Line_[]).map(l => [l.id, l]));
export const VOICE: Record<string, number> = voice as any;
export const DUR: Record<string, number> = Object.fromEntries(
  (script as Line_[]).map(l => [l.id, +(LEAD + VOICE[l.id] + PAD + (EXTRA[l.id] ?? 0)).toFixed(3)]),
);
export const TOTAL = Object.values(DUR).reduce((a, b) => a + b, 0);

/** Seconds into beat `id` where `phrase` is spoken (estimated from character position). */
export function cue(id: string, phrase: string) {
  const s = LINES[id].say;
  const i = s.indexOf(phrase);
  if (i < 0) throw new Error(`cue: "${phrase}" not in ${id}`);
  return LEAD + VOICE[id] * (i / s.length);
}

// ---------- shared context (caption + hud) ----------
export const CTX: {cap?: Txt; capBox?: Rect; onChapter?: (n: number) => ThreadGenerator} = {};

function* captionSwap(text: string) {
  const cap = CTX.cap!, box = CTX.capBox!;
  if (box.opacity() < 0.5) {
    cap.text(text);
    yield* box.opacity(1, 0.25);
    return;
  }
  yield* cap.opacity(0, 0.1);
  cap.text(text);
  yield* cap.opacity(1, 0.16);
}

/** One narration line: caption + animations, held for exactly the voiced length. */
export function* beat(id: string, ...anims: ThreadGenerator[]) {
  const l = LINES[id];
  console.log(`TL|${id}|${useThread().time().toFixed(3)}|${DUR[id]}`);
  const started = useThread().time();
  yield* all(captionSwap(l.cap ?? l.say), waitFor(DUR[id]), ...anims);
  const over = useThread().time() - started - DUR[id];
  if (over > 0.02) console.log(`OVERRUN|${id}|${over.toFixed(2)}`);
}

// ---------- text measurement ----------
const mctx = document.createElement('canvas').getContext('2d')!;
export function measure(text: string, size: number, font = DISPLAY, weight = 700) {
  mctx.font = `${weight} ${size}px ${font.includes(',') ? font : `"${font}"`}`;   // MONO is already a quoted list
  return mctx.measureText(text).width;
}

// ---------- kinetic type: masked word-rise ----------
export interface KWord {clip: Rect; txt: Txt; h: number}
export interface Kinetic {
  root: Node; words: KWord[];
  in: (dur?: number, stagger?: number) => ThreadGenerator;
  out: (dur?: number, stagger?: number) => ThreadGenerator;
}
const MARK: Record<string, string> = {'*': ACC, '~': MINT, '!': ROSE, '^': MUTED};

export function kinetic(text: string, o: {
  size?: number; font?: string; weight?: number; fill?: string; x?: number; y?: number;
  align?: 'center' | 'left'; lead?: number; gap?: number;
} = {}): Kinetic {
  const size = o.size ?? 120, font = o.font ?? DISPLAY, weight = o.weight ?? 700;
  const lead = o.lead ?? size * 1.08, gap = o.gap ?? size * 0.26, h = size * 1.34;
  const root = new Node({x: o.x ?? 0, y: o.y ?? 0});
  const words: KWord[] = [];
  const lines = text.split('\n');
  lines.forEach((line, li) => {
    const toks = line.split(' ').filter(Boolean).map(t => {
      const m = t.match(/^([*~!^])(.+)\1$/);
      return m ? {t: m[2], c: MARK[m[1]]} : {t, c: o.fill ?? INK};
    });
    const ws = toks.map(t => measure(t.t, size, font, weight));
    const lw = ws.reduce((a, b) => a + b, 0) + gap * (toks.length - 1);
    let x = o.align === 'left' ? 0 : -lw / 2;
    const y = (li - (lines.length - 1) / 2) * lead;
    toks.forEach((t, i) => {
      const clip = new Rect({clip: true, width: ws[i] + size * 0.3, height: h, x: x + ws[i] / 2, y});
      const txt = new Txt({text: t.t, fontFamily: font, fontWeight: weight, fontSize: size, fill: t.c, y: h});
      clip.add(txt);
      root.add(clip);
      words.push({clip, txt, h});
      x += ws[i] + gap;
    });
  });
  return {
    root, words,
    in: (dur = 0.7, stagger = 0.07) =>
      sequence(stagger, ...words.map(w => w.txt.y(0, dur, easeOutQuart))),
    out: (dur = 0.4, stagger = 0.035) =>
      sequence(stagger, ...words.map(w => all(w.txt.y(-w.h * 1.2, dur, easeInCubic), w.clip.opacity(0, dur, easeInCubic)))),
  };
}

/** Small uppercase mono label. */
export function label(text: string, o: {x?: number; y?: number; fill?: string; size?: number; weight?: number} = {}) {
  return new Txt({
    text, x: o.x ?? 0, y: o.y ?? 0, fontFamily: MONO, fontSize: o.size ?? 20, fontWeight: o.weight ?? 500,
    fill: o.fill ?? MUTED, letterSpacing: 2.5,
  });
}

export function* popIn(n: Node, d = 0.45) {
  yield* all(n.scale(1, d, easeOutBack), n.opacity(1, d * 0.6));
}
export function* fadeOut(n: Node, d = 0.35) {
  yield* n.opacity(0, d);
}

// ---------- the flight map (persistent subject) ----------
export const FLIGHTS: [number, number, number][] = [[0, 1, 100], [1, 2, 100], [2, 0, 100], [1, 3, 600], [2, 3, 200]];
export const GP: Record<number, Vector2> = {
  0: new Vector2(-400, 0), 1: new Vector2(0, -215), 2: new Vector2(0, 215), 3: new Vector2(400, 0),
};
const R = 46;
export interface Edge {base: Line; hi: Line; tag: Rect; tagTxt: Txt; u: number; v: number; w: number; fade: SimpleSignal<number, void>}
export interface Graph {
  root: Node; nodes: Circle[]; nodeTxt: Txt[]; rings: Circle[]; edges: Record<string, Edge>;
  badges: Node; dot: Circle;
}

export function makeGraph(): Graph {
  const root = new Node({});
  const edgeLayer = new Node({}), nodeLayer = new Node({}), badges = new Node({});
  root.add(edgeLayer); root.add(nodeLayer); root.add(badges);
  const edges: Record<string, Edge> = {};
  for (const [u, v, w] of FLIGHTS) {
    const a = GP[u], b = GP[v];
    const dir = b.sub(a).normalized;
    const p0 = a.add(dir.scale(R + 8)), p1 = b.sub(dir.scale(R + 10));
    const base = new Line({points: [p0, p1], stroke: '#5C5852', lineWidth: 4, endArrow: true, arrowSize: 15, end: 0});
    const hi = new Line({points: [p0, p1], stroke: ACC, lineWidth: 9, endArrow: true, arrowSize: 22, end: 0, lineCap: 'round'});
    const fade = createSignal(1);
    hi.opacity(() => (hi.end() > 0.002 ? fade() : 0));
    const mid = a.add(b).scale(0.5);
    let n = new Vector2(-dir.y, dir.x);
    if (n.dot(mid) < 0 || (Math.abs(n.dot(mid)) < 1 && n.x < 0)) n = n.scale(-1);
    const tag = new Rect({position: mid.add(n.scale(44)), fill: PANEL, stroke: LINE, lineWidth: 2, radius: 10,
      width: 88, height: 42, scale: 0, opacity: 0});
    const tagTxt = new Txt({text: String(w), fontFamily: MONO, fontWeight: 500, fontSize: 23, fill: INK});
    tag.add(tagTxt);
    edgeLayer.add(base); edgeLayer.add(hi); edgeLayer.add(tag);
    edges[`${u}${v}`] = {base, hi, tag, tagTxt, u, v, w, fade};
  }
  const nodes: Circle[] = [], nodeTxt: Txt[] = [], rings: Circle[] = [];
  for (let i = 0; i < 4; i++) {
    const ring = new Circle({position: GP[i], size: 2 * R + 30, stroke: ACC, lineWidth: 3, end: 0, startAngle: -90, endAngle: 270});
    ring.opacity(() => (ring.end() > 0.002 ? 1 : 0));
    const c = new Circle({position: GP[i], size: 2 * R, fill: PANEL, stroke: INK, lineWidth: 3, scale: 0, opacity: 0});
    const t = new Txt({text: String(i), fontFamily: DISPLAY, fontWeight: 700, fontSize: 44, fill: INK});
    c.add(t);
    nodeLayer.add(ring); nodeLayer.add(c);
    nodes.push(c); nodeTxt.push(t); rings.push(ring);
  }
  const dot = new Circle({size: 22, fill: ACC, opacity: 0, shadowColor: ACC, shadowBlur: 24});
  root.add(dot);
  return {root, nodes, nodeTxt, rings, edges, badges, dot};
}

/** Draw a route edge by edge with a travelling dot. */
export function* travel(g: Graph, path: number[], color: string, perEdge = 0.55) {
  g.dot.fill(color).shadowColor(color);
  g.dot.position(GP[path[0]]);
  yield* g.dot.opacity(1, 0.15);
  for (let i = 0; i + 1 < path.length; i++) {
    const e = g.edges[`${path[i]}${path[i + 1]}`];
    e.hi.stroke(color);
    yield* all(
      e.hi.end(1, perEdge, easeOutCubic),
      tween(perEdge, t => g.dot.position(e.hi.getPointAtPercentage(easeOutCubic(t)).position)),
      e.tag.stroke(color, 0.2),
    );
    g.dot.position(GP[path[i + 1]]);
    yield* g.nodes[path[i + 1]].scale(1.12, 0.1).to(1, 0.18);
  }
  yield* g.dot.opacity(0, 0.2);
}

export function* clearRoutes(g: Graph, d = 0.35) {
  yield* all(...Object.values(g.edges).map(e => all(e.fade(0, d), e.tag.stroke(LINE, d))));
  for (const e of Object.values(g.edges)) { e.hi.end(0); e.fade(1); }
}

export function badge(text: string, pos: Vector2, color: string) {
  const r = new Rect({position: pos, fill: color, radius: 8, padding: [6, 12], layout: true, scale: 0, opacity: 0});
  r.add(new Txt({text, fontFamily: MONO, fontWeight: 700, fontSize: 18, fill: BG, letterSpacing: 2}));
  return r;
}

// ---------- array strip ----------
export interface Strip {root: Node; cells: Rect[]; txts: Txt[]; set: (i: number, v: string, c?: string) => ThreadGenerator}
export function makeStrip(values: string[], o: {label?: string; cell?: number; x?: number; y?: number; labelColor?: string; idx?: boolean} = {}): Strip {
  const cw = o.cell ?? 104, gap = 12;
  const root = new Node({x: o.x ?? 0, y: o.y ?? 0});
  const total = values.length * cw + (values.length - 1) * gap;
  const cells: Rect[] = [], txts: Txt[] = [];
  values.forEach((v, i) => {
    const x = -total / 2 + cw / 2 + i * (cw + gap);
    const c = new Rect({x, width: cw, height: cw * 0.78, radius: 12, fill: PANEL, stroke: LINE, lineWidth: 2});
    const t = new Txt({text: v, fontFamily: MONO, fontWeight: 600, fontSize: cw * 0.3, fill: v === '∞' ? MUTED : INK});
    c.add(t);
    if (o.idx !== false) root.add(label(String(i), {x, y: -cw * 0.62, size: 18}));
    root.add(c);
    cells.push(c); txts.push(t);
  });
  if (o.label) {
    const l = label(o.label, {y: 0, fill: o.labelColor ?? MUTED, size: 20});
    l.offset([1, 0]);
    l.x(-total / 2 - 26);
    root.add(l);
  }
  const set = function* (i: number, v: string, c = MINT) {
    yield* txts[i].scale(0, 0.12, easeInCubic);
    txts[i].text(v).fill(c);
    yield* all(txts[i].scale(1, 0.32, easeOutBack), cells[i].stroke(c, 0.15).to(LINE, 0.9));
  };
  return {root, cells, txts, set};
}

// ---------- C++ code panel ----------
export const CODE = [
  'int findCheapestPrice(int n, vector<vector<int>>& flights,',
  '                      int src, int dst, int k) {',
  '    const int INF = 1e9;',
  '    vector<int> dist(n, INF);',
  '    dist[src] = 0;',
  '    for (int round = 0; round <= k; ++round) { // k+1 flights',
  '        vector<int> next = dist;       // read old, write new',
  '        for (auto& f : flights) {',
  '            int u = f[0], v = f[1], w = f[2];',
  '            if (dist[u] != INF && dist[u] + w < next[v])',
  '                next[v] = dist[u] + w;',
  '        }',
  '        dist = next;',
  '    }',
  '    return dist[dst] == INF ? -1 : dist[dst];',
  '}',
];
const KW = new Set(['int', 'const', 'for', 'auto', 'if', 'return', 'vector']);
function tokens(line: string): {t: string; c: string}[] {
  const out: {t: string; c: string}[] = [];
  const ci = line.indexOf('//');
  const code = ci >= 0 ? line.slice(0, ci) : line;
  const re = /([A-Za-z_]\w*|\d+e?\d*|\s+|.)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(code))) {
    const t = m[1];
    const c = KW.has(t) ? ACC : /^\d/.test(t) ? MINT : /^[A-Za-z_]/.test(t) ? INK : '#A49E95';
    out.push({t, c});
  }
  if (ci >= 0) out.push({t: line.slice(ci), c: MUTED});
  return out;
}
export interface CodePanel {root: Node; lines: Node[]; hl: Rect; show: (i: number, n?: number) => ThreadGenerator}
export function makeCode(o: {size?: number; x?: number; y?: number; lh?: number} = {}): CodePanel {
  const size = o.size ?? 23, cw = size * 0.6, lh = o.lh ?? size * 1.62;
  const root = new Node({x: o.x ?? 0, y: o.y ?? 0});
  const top = -((CODE.length - 1) * lh) / 2;
  const hl = new Rect({x: -40, width: 960, height: lh, y: top, fill: ACC, opacity: 0, radius: 6});
  const hlBar = new Rect({x: -40 - 480 + 3, width: 6, height: lh, y: top, fill: ACC, opacity: 0});
  root.add(hl);
  root.add(hlBar);
  const lines: Node[] = [];
  CODE.forEach((src, i) => {
    const ln = new Node({y: top + i * lh, opacity: 0, x: -20});
    ln.add(new Txt({text: String(i + 1).padStart(2, ' '), fontFamily: MONO, fontSize: size * 0.85, fill: DIM, x: -480 + 30}));
    let col = 0;
    for (const tk of tokens(src)) {
      if (tk.t.trim()) {
        const t = new Txt({text: tk.t, fontFamily: MONO, fontSize: size, fill: tk.c, fontWeight: 500,
          offset: [-1, 0], x: -480 + 70 + col * cw});
        ln.add(t);
      }
      col += tk.t.length;
    }
    root.add(ln);
    lines.push(ln);
  });
  const show = function* (i: number, n = 1) {
    const y = top + (i + (n - 1) / 2) * lh, h = n * lh;
    if (hl.opacity() < 0.01) { hl.y(y).height(h); hlBar.y(y).height(h); }
    yield* all(
      hl.y(y, 0.4, easeOutCubic), hl.height(h, 0.4, easeOutCubic), hl.opacity(0.13, 0.3),
      hlBar.y(y, 0.4, easeOutCubic), hlBar.height(h, 0.4, easeOutCubic), hlBar.opacity(1, 0.3),
      ...lines.map((l, j) => l.opacity(j >= i && j < i + n ? 1 : 0.38, 0.35)),
    );
  };
  return {root, lines, hl, show};
}

export {delay, all, sequence, waitFor, easeOutCubic, easeOutBack, easeInCubic, easeOutQuart};
