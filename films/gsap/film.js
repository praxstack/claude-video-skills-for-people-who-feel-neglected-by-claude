// Cheapest Flights Within K Stops: one paused GSAP timeline, seeked frame by frame by render.mjs.
gsap.registerPlugin(DrawSVGPlugin, MorphSVGPlugin, MotionPathPlugin, ScrambleTextPlugin, TextPlugin, CustomEase);

const COL = { paper: '#F4ECDC', card: '#FBF6EC', ink: '#1F2A44', ink2: '#3A4766', coral: '#E4572E', coralD: '#B8401F',
  teal: '#1F8A84', mustard: '#F2B134', sea: '#BCD9D5', seaD: '#9FC4BF', wave: '#D6EAE6', red: '#C8341F', grey: '#8E97A8' };
const NS = 'http://www.w3.org/2000/svg';
const SVG = document.getElementById('svg');
const UI = document.getElementById('ui');
const VO = 0.35;          // voice starts this long after a scene begins
const TAIL = 0.45;        // breathing room after each line

// ---------- small helpers ----------
function S(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
  (parent || SVG).appendChild(e);
  return e;
}
function H(tag, cls, html, parent, style) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html != null) e.innerHTML = html;
  if (style) Object.assign(e.style, style);
  (parent || UI).appendChild(e);
  return e;
}
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function closedCR(p) {
  const n = p.length, f = v => v.toFixed(1);
  let d = `M${f(p[0][0])},${f(p[0][1])}`;
  for (let i = 0; i < n; i++) {
    const p0 = p[(i - 1 + n) % n], p1 = p[i], p2 = p[(i + 1) % n], p3 = p[(i + 2) % n];
    d += `C${f(p1[0] + (p2[0] - p0[0]) / 6)},${f(p1[1] + (p2[1] - p0[1]) / 6)} ${f(p2[0] - (p3[0] - p1[0]) / 6)},${f(p2[1] - (p3[1] - p1[1]) / 6)} ${f(p2[0])},${f(p2[1])}`;
  }
  return d + 'Z';
}
function blob(cx, cy, rx, ry, seed, n = 18, jit = 0.13) {
  const r = rng(seed), pts = [];
  for (let i = 0; i < n; i++) {
    const a = i / n * Math.PI * 2, k = 1 + (r() - 0.5) * 2 * jit;
    pts.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]);
  }
  return closedCR(pts);
}
const qp = (P0, C, P1, t) => [(1 - t) * (1 - t) * P0[0] + 2 * (1 - t) * t * C[0] + t * t * P1[0], (1 - t) * (1 - t) * P0[1] + 2 * (1 - t) * t * C[1] + t * t * P1[1]];
const qd = (P0, C, P1, t) => [2 * (1 - t) * (C[0] - P0[0]) + 2 * t * (P1[0] - C[0]), 2 * (1 - t) * (C[1] - P0[1]) + 2 * t * (P1[1] - C[1])];
const dist2 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

// ---------- timing ----------
const SC = {};
let T = 0;
for (const s of SCRIPT) {
  const a = AUDIO[s.id];
  const say = s.say || s.cap;
  const sc = { ...s, say, a, t0: T, dur: VO + a + TAIL + (s.hold || 0) };
  sc.end = sc.t0 + sc.dur;
  sc.vEnd = sc.t0 + VO + a;
  sc.at = (str, n = 1) => {
    let i = -1;
    for (let k = 0; k < n; k++) { i = say.indexOf(str, i + 1); }
    if (i < 0) throw new Error(`"${str}" not in ${s.id}`);
    return sc.t0 + VO + a * (i / say.length);
  };
  SC[s.id] = sc;
  T += sc.dur;
}
const TOTAL = T;
const CH_START = {}; for (const s of SCRIPT) if (CH_START[s.ch] == null) CH_START[s.ch] = SC[s.id].t0;

const tl = gsap.timeline({ paused: true, defaults: { ease: 'power3.out' } });
const set = (el, v, t) => tl.set(el, v, t);
const to = (el, v, t) => tl.to(el, v, t);
const show = (el, t, d = 0.4) => tl.to(el, { autoAlpha: 1, duration: d, ease: 'power1.out' }, t);
const hide = (el, t, d = 0.35) => tl.to(el, { autoAlpha: 0, duration: d, ease: 'power1.in' }, t);
const popIn = (el, t, d = 0.55, ease = 'back.out(1.9)') => tl.fromTo(el, { autoAlpha: 0, scale: 0.2, transformOrigin: '50% 50%' }, { autoAlpha: 1, scale: 1, duration: d, ease }, t);
const hidden = (...els) => els.flat().forEach(e => gsap.set(e, { autoAlpha: 0 }));

// ---------- SVG defs ----------
const defs = S('defs');
defs.innerHTML = `
  <filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="6" stdDeviation="5" flood-color="#1F2A44" flood-opacity=".28"/></filter>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`;

// ---------- world (the map the camera moves over) ----------
const world = S('g', { id: 'world' });
gsap.set(world, { svgOrigin: '0 0' });
const CAM = {
  full: { s: 1, tx: 0, ty: -10 },
  title: { s: 1.06, tx: -54, ty: -30 },
  ch1: { s: 0.82, tx: 502, ty: 57 },
  ex2: { s: 0.95, tx: 1180 - 0.95 * 2520, ty: 500 - 0.95 * 520 },
  thumb: { s: 0.36, tx: 6, ty: 64 },
  l3: { s: 0.62, tx: 2, ty: 150 },
  l5: { s: 0.46, tx: 1026, ty: 66 },
  end: { s: 0.92, tx: -40, ty: 40 },
};
const scr = (cam, p) => [cam.tx + cam.s * p[0], cam.ty + cam.s * p[1]];
function cam(t, c, d = 1.5, ease = 'power3.inOut') { to(world, { x: c.tx, y: c.ty, scale: c.s, duration: d, ease }, t); }
gsap.set(world, { x: CAM.title.tx, y: CAM.title.ty, scale: CAM.title.s });

// sea texture: wave marks and faint chart lines, spread over the whole world
const seaG = S('g', {}, world);
for (let x = -900; x < 4200; x += 300) S('line', { x1: x, y1: -700, x2: x, y2: 1800, stroke: COL.wave, 'stroke-width': 2, 'stroke-dasharray': '2 12', opacity: .9 }, seaG);
for (let y = -600; y < 1800; y += 300) S('line', { x1: -900, y1: y, x2: 4200, y2: y, stroke: COL.wave, 'stroke-width': 2, 'stroke-dasharray': '2 12', opacity: .9 }, seaG);
const wavesG = S('g', {}, world);
{
  const r = rng(7);
  for (let i = 0; i < 260; i++) {
    const x = -900 + r() * 5000, y = -600 + r() * 2300;
    if (((x - 900) / 700) ** 2 + ((y - 540) / 460) ** 2 < 1) continue;
    if (((x - 2520) / 590) ** 2 + ((y - 520) / 390) ** 2 < 1) continue;
    S('path', { d: `M${x.toFixed(0)},${y.toFixed(0)} q9,-8 18,0 q9,-8 18,0`, fill: 'none', stroke: COL.wave, 'stroke-width': 3.2, 'stroke-linecap': 'round' }, wavesG);
  }
}
function island(cx, cy, rx, ry, seed) {
  const g = S('g', {}, world);
  const d = blob(cx, cy, rx, ry, seed);
  S('path', { d, fill: COL.seaD, transform: 'translate(12,14)' }, g);
  S('path', { d, fill: COL.paper, stroke: COL.ink, 'stroke-width': 3 }, g);
  S('path', { d: blob(cx, cy, rx * 0.93, ry * 0.9, seed), fill: 'none', stroke: COL.ink, 'stroke-width': 1.6, 'stroke-dasharray': '3 9', opacity: .28 }, g);
  // a few contour hills
  const r = rng(seed + 3);
  for (let i = 0; i < 4; i++) {
    const hx = cx + (r() - .5) * rx * 1.1, hy = cy + (r() - .5) * ry * 1.0;
    S('path', { d: blob(hx, hy, 70 + r() * 50, 40 + r() * 30, seed + i * 11, 12, .2), fill: 'none', stroke: '#D9CBB0', 'stroke-width': 2.2 }, g);
  }
  return g;
}
const isl1 = island(900, 540, 640, 400, 21);
const isl2 = island(2520, 520, 540, 330, 44);

// small illustrated details: trees, boats, a compass rose
function trees(x, y, n, seed) {
  const g = S('g', {}, world), r = rng(seed);
  for (let i = 0; i < n; i++) {
    const tx = x + (r() - .5) * 90, ty = y + (r() - .5) * 46, s = .75 + r() * .5;
    S('rect', { x: tx - 2.5, y: ty, width: 5, height: 16 * s, fill: COL.ink, rx: 2 }, g);
    S('circle', { cx: tx, cy: ty - 2, r: 15 * s, fill: i % 2 ? '#8DB596' : '#A9C9A4', stroke: COL.ink, 'stroke-width': 2.5 }, g);
  }
  return g;
}
function house(x, y, c) {
  const g = S('g', { transform: `translate(${x},${y})` }, world);
  S('path', { d: 'M-18,0 V-22 L0,-38 L18,-22 V0 Z', fill: COL.card, stroke: COL.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, g);
  S('path', { d: 'M-22,-20 L0,-42 L22,-20', fill: 'none', stroke: c, 'stroke-width': 7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, g);
  S('rect', { x: -5, y: -14, width: 10, height: 14, fill: COL.ink }, g);
  return g;
}
trees(640, 560, 4, 3); trees(300, 790, 3, 8); trees(1505, 760, 3, 12); trees(1180, 545, 2, 15);
house(250, 640, COL.coral); house(1460, 360, COL.teal); house(700, 230, COL.mustard);
trees(2380, 560, 3, 31); trees(2700, 520, 3, 33); house(2900, 780, COL.coral);
const boats = [[140, 990, 3], [1720, 160, 9], [1980, 930, 5], [3150, 300, 2]].map(([x, y, seed]) => {
  const g = S('g', {}, world), gi = S('g', { transform: `translate(${x},${y})` }, g);
  S('path', { d: 'M-30,0 H30 L20,14 H-20 Z', fill: COL.coral, stroke: COL.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, gi);
  S('path', { d: 'M0,-2 V-46 L24,-6 Z', fill: COL.card, stroke: COL.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, gi);
  S('path', { d: 'M-4,-4 V-36 L-22,-6 Z', fill: COL.mustard, stroke: COL.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, gi);
  return { g, x, y, seed };
});
{
  const g = S('g', { transform: 'translate(1640,880)' }, world);
  S('circle', { r: 46, fill: COL.card, stroke: COL.ink, 'stroke-width': 3 }, g);
  S('circle', { r: 36, fill: 'none', stroke: COL.ink, 'stroke-width': 1.5, 'stroke-dasharray': '2 5' }, g);
  S('path', { d: 'M0,-40 L9,0 L0,40 L-9,0 Z', fill: COL.ink }, g);
  S('path', { d: 'M0,-40 L9,0 L-9,0 Z', fill: COL.coral }, g);
  S('path', { d: 'M-40,0 L0,-7 L40,0 L0,7 Z', fill: COL.ink, opacity: .5 }, g);
  S('text', { x: 0, y: -52, 'text-anchor': 'middle', 'font-family': 'Fraunces', 'font-weight': 700, 'font-size': 22, fill: COL.ink }, g).textContent = 'N';
}
const routeLayer = S('g', {}, world);
const hlLayer = S('g', {}, world);
const tagLayer = S('g', {}, world);
const cityLayer = S('g', {}, world);
const markLayer = S('g', {}, world);
const planeLayer = S('g', {}, world);

// map data: example 1 and example 2
const CITY = { 0: [420, 540], 1: [900, 300], 2: [900, 780], 3: [1380, 540] };
const EDGE = { '01': [0, 1, [560, 300], 100], '12': [1, 2, [945, 540], 100], '20': [2, 0, [560, 780], 100], '13': [1, 3, [1240, 300], 600], '23': [2, 3, [1240, 780], 200] };
const ORDER = ['01', '12', '20', '13', '23'];
const XC = { 0: [2160, 600], 1: [2520, 330], 2: [2880, 600] };
const XE = { '01': [0, 1, [2250, 380], 100], '12': [1, 2, [2790, 380], 100], '02': [0, 2, [2520, 800], 500] };
const R = 56;

function trimmedQuad(P0, C, P1, r0, r1) {
  let ta = 0, tb = 1;
  while (ta < 0.5 && dist2(qp(P0, C, P1, ta), P0) < r0) ta += 0.002;
  while (tb > 0.5 && dist2(qp(P0, C, P1, tb), P1) < r1) tb -= 0.002;
  const A = qp(P0, C, P1, ta), B = qp(P0, C, P1, tb);
  const Cc = [0, 1].map(i => (1 - ta) * (1 - tb) * P0[i] + ((1 - ta) * tb + ta * (1 - tb)) * C[i] + ta * tb * P1[i]);
  return { d: `M${A[0].toFixed(1)},${A[1].toFixed(1)} Q${Cc[0].toFixed(1)},${Cc[1].toFixed(1)} ${B[0].toFixed(1)},${B[1].toFixed(1)}`, B, tan: qd(P0, C, P1, tb) };
}
function makeMap(cities, edges, prefix) {
  const m = { city: {}, edge: {}, cities, edges };
  for (const k in edges) {
    const [a, b, C, w] = edges[k];
    const P0 = cities[a], P1 = cities[b];
    const tq = trimmedQuad(P0, C, P1, R + 6, R + 14);
    const path = S('path', { d: tq.d, fill: 'none', 'stroke-width': 4.5, 'stroke-linecap': 'round' }, routeLayer);
    path.style.stroke = COL.ink;
    const ang = Math.atan2(tq.tan[1], tq.tan[0]) * 180 / Math.PI;
    const head = S('g', { transform: `translate(${tq.B[0].toFixed(1)},${tq.B[1].toFixed(1)}) rotate(${ang.toFixed(1)})` }, routeLayer);
    const tri = S('path', { d: 'M8,0 L-14,-11 L-9,0 L-14,11 Z', fill: COL.ink }, head);
    const full = S('path', { d: `M${P0[0]},${P0[1]} Q${C[0]},${C[1]} ${P1[0]},${P1[1]}`, fill: 'none', stroke: 'none' }, routeLayer);
    const mid = qp(P0, C, P1, 0.5);
    const tag = S('g', { transform: `translate(${mid[0].toFixed(1)},${mid[1].toFixed(1)})` }, tagLayer);
    const tagIn = S('g', {}, tag);
    const tw = String(w).length * 15 + 34;
    S('rect', { x: -tw / 2, y: -21, width: tw, height: 42, rx: 21, fill: COL.card, stroke: COL.ink, 'stroke-width': 3 }, tagIn);
    S('text', { x: 0, y: 9, 'text-anchor': 'middle', 'font-family': 'Inter, "GSAP symbols"', 'font-weight': 800, 'font-size': 25, fill: COL.ink }, tagIn).textContent = w;
    m.edge[k] = { path, head, tri, full, tag: tagIn, mid, a, b, w, d: tq.d };
    gsap.set(path, { drawSVG: '0%' });
    gsap.set(head, { autoAlpha: 0 });
    gsap.set(tagIn, { autoAlpha: 0, scale: 0.3, transformOrigin: '50% 50%' });
  }
  for (const c in cities) {
    const [x, y] = cities[c];
    const g = S('g', { transform: `translate(${x},${y})` }, cityLayer);
    const gi = S('g', {}, g);
    S('circle', { r: R + 10, fill: COL.paper, opacity: .9 }, gi);
    const disc = S('circle', { r: R, fill: COL.card, stroke: COL.ink, 'stroke-width': 5 }, gi);
    S('circle', { r: R - 11, fill: 'none', stroke: COL.ink, 'stroke-width': 1.5, opacity: .25 }, gi);
    const num = S('text', { x: 0, y: 19, 'text-anchor': 'middle', 'font-family': 'Fraunces', 'font-weight': 700, 'font-size': 56, fill: COL.ink }, gi);
    num.textContent = c;
    m.city[c] = { g: gi, disc, num, p: [x, y] };
    gsap.set(gi, { autoAlpha: 0, scale: 0.2, transformOrigin: '50% 50%' });
  }
  return m;
}
const M1 = makeMap(CITY, EDGE, 'e');
const M2 = makeMap(XC, XE, 'x');

function drawEdge(m, k, t, d = 0.8) {
  const e = m.edge[k];
  to(e.path, { drawSVG: '100%', duration: d, ease: 'power2.inOut' }, t);
  to(e.head, { autoAlpha: 1, duration: 0.2 }, t + d - 0.12);
  to(e.tag, { autoAlpha: 1, scale: 1, duration: 0.5, ease: 'back.out(2.2)' }, t + d * 0.55);
}
function showCity(m, c, t) { to(m.city[c].g, { autoAlpha: 1, scale: 1, duration: 0.6, ease: 'back.out(1.8)' }, t); }

// flag pills (src / dst)
function flag(text, color, x, y, side) {
  const g = S('g', { transform: `translate(${x},${y})` }, markLayer);
  const gi = S('g', {}, g);
  const w = text.length * 15 + 40;
  const ox = side < 0 ? -w - 70 : 70;
  S('line', { x1: side < 0 ? -58 : 58, y1: 0, x2: side < 0 ? ox + w : ox, y2: 0, stroke: color, 'stroke-width': 4 }, gi);
  S('rect', { x: ox, y: -24, width: w, height: 48, rx: 12, fill: color, stroke: COL.ink, 'stroke-width': 3 }, gi);
  S('text', { x: ox + w / 2, y: 9, 'text-anchor': 'middle', 'font-family': 'Inter, "GSAP symbols"', 'font-weight': 800, 'font-size': 24, fill: '#fff', 'letter-spacing': 2 }, gi).textContent = text;
  gsap.set(gi, { autoAlpha: 0, scale: 0.4, transformOrigin: side < 0 ? '100% 50%' : '0% 50%' });
  return gi;
}
const srcFlag = flag('SRC', COL.coral, 420, 540, -1);
const dstFlag = flag('DST', COL.teal, 1380, 540, 1);
const srcFlag2 = flag('SRC', COL.coral, 2160, 600, -1);
const dstFlag2 = flag('DST', COL.teal, 2880, 600, 1);

// stamps and price labels on the map
function mapStamp(text, color, x, y, rot = -10, size = 26) {
  const g = S('g', { transform: `translate(${x},${y}) rotate(${rot})` }, markLayer);
  const gi = S('g', {}, g);
  const w = text.length * size * 0.66 + 36;
  S('rect', { x: -w / 2, y: -size * 0.95, width: w, height: size * 1.9, rx: 10, fill: 'rgba(251,246,236,.92)', stroke: color, 'stroke-width': 5 }, gi);
  S('text', { x: 0, y: size * 0.36, 'text-anchor': 'middle', 'font-family': 'Inter, "GSAP symbols"', 'font-weight': 800, 'font-size': size, fill: color, 'letter-spacing': 1.5 }, gi).textContent = text;
  gsap.set(gi, { autoAlpha: 0, scale: 2.4, transformOrigin: '50% 50%' });
  return gi;
}
function stampIn(el, t) { to(el, { autoAlpha: 1, scale: 1, duration: 0.42, ease: 'back.out(1.4)' }, t); }
function priceLabel(text, x, y, color = COL.mustard) {
  const g = S('g', { transform: `translate(${x},${y})` }, markLayer);
  const gi = S('g', {}, g);
  const w = text.length * 16 + 30;
  S('rect', { x: -w / 2, y: -22, width: w, height: 44, rx: 10, fill: color, stroke: COL.ink, 'stroke-width': 3 }, gi);
  const tx = S('text', { x: 0, y: 9, 'text-anchor': 'middle', 'font-family': 'JBM, "GSAP symbols"', 'font-weight': 700, 'font-size': 26, fill: COL.ink }, gi);
  tx.textContent = text;
  gsap.set(gi, { autoAlpha: 0, scale: 0.3, transformOrigin: '50% 50%' });
  gi.txt = tx;
  return gi;
}

// highlight overlays for routes
function hl(m, k, color = COL.coral, w = 10, dash) {
  const p = S('path', { d: m.edge[k].d, fill: 'none', stroke: color, 'stroke-width': w, 'stroke-linecap': 'round', opacity: .9 }, hlLayer);
  if (dash) p.setAttribute('stroke-dasharray', dash);
  gsap.set(p, dash ? { autoAlpha: 0 } : { drawSVG: '0%' });
  return p;
}

// the paper plane: the one actor that travels through every scene
function makePlane(parent, scale = 1) {
  const g = S('g', {}, parent);
  const body = S('g', { transform: `scale(${scale})`, filter: 'url(#soft)' }, g);
  S('path', { d: 'M34,0 L-30,-25 L-14,0 Z', fill: COL.coral, stroke: COL.ink, 'stroke-width': 3, 'stroke-linejoin': 'round' }, body);
  S('path', { d: 'M34,0 L-14,0 L-30,25 Z', fill: COL.coralD, stroke: COL.ink, 'stroke-width': 3, 'stroke-linejoin': 'round' }, body);
  S('path', { d: 'M34,0 L-20,7 L-14,0 Z', fill: '#F7A086', stroke: COL.ink, 'stroke-width': 2, 'stroke-linejoin': 'round' }, body);
  gsap.set(g, { autoAlpha: 0 });
  return g;
}
const plane = makePlane(planeLayer, 1.15);
function fly(t, m, keys, leg = 1.0, opts = {}) {
  const pl = opts.plane || plane;
  const first = m.edge[keys[0]];
  set(pl, { x: m.cities[first.a][0], y: m.cities[first.a][1], autoAlpha: 1 }, t);
  keys.forEach((k, i) => {
    const e = m.edge[k];
    to(pl, { motionPath: { path: e.full, autoRotate: true }, duration: leg, ease: opts.ease || 'power1.inOut' }, t + i * leg);
    if (opts.hl && opts.hl[i]) to(opts.hl[i], { drawSVG: '100%', duration: leg, ease: opts.ease || 'power1.inOut' }, t + i * leg);
  });
  return t + keys.length * leg;
}

// ---------- screen-space SVG layers ----------
const cloudLayer = S('g', {});
const clouds = [];
{
  const r = rng(99);
  for (let i = 0; i < 5; i++) {
    const g = S('g', { opacity: .82 }, cloudLayer);
    const s = 0.6 + r() * 0.5;
    S('path', { d: 'M0,0 h150 a30,30 0 0 0 -24,-44 a40,40 0 0 0 -70,-14 a32,32 0 0 0 -52,24 a26,26 0 0 0 -4,34 z', fill: '#FFFFFF', transform: `scale(${s})` }, g);
    clouds.push({ g, x0: r() * 2200, y: 118 + r() * 60 + (i % 2) * 830, v: 9 + r() * 10 });
  }
}
const treeG = S('g', {});     // brute-force tree (screen space)
const fanG = S('g', {});      // the exploding tree

// ---------- UI (HTML) ----------
const grainCv = document.getElementById('grain');
{
  const ctx = grainCv.getContext('2d'), img = ctx.createImageData(1920, 1080), r = rng(5);
  for (let i = 0; i < img.data.length; i += 4) { const v = 200 + r() * 55; img.data[i] = v; img.data[i + 1] = v; img.data[i + 2] = v; img.data[i + 3] = r() * 38; }
  ctx.putImageData(img, 0, 0);
}
// HUD
const hud = H('div', '', '', UI); hud.id = 'hud';
H('div', 'track', '', hud);
const hudFill = H('div', 'fill', '', hud);
const LEGS = ['Problem', 'Brute force', 'Intuition', 'Approaches', 'Code + dry run'];
const hudDots = [], hudLabs = [];
LEGS.forEach((l, i) => {
  const x = (i + 0.5) / 5 * 880;
  hudDots.push(H('div', 'dot', '', hud, { left: x + 'px' }));
  hudLabs.push(H('div', 'lab', l, hud, { left: x + 'px' }));
});
const hudPlane = H('div', '', `<svg viewBox="-36 -28 72 56" width="34" height="28"><path d="M34,0 L-30,-25 L-14,0 Z" fill="${COL.coral}" stroke="${COL.ink}" stroke-width="4"/><path d="M34,0 L-14,0 L-30,25 Z" fill="${COL.coralD}" stroke="${COL.ink}" stroke-width="4"/></svg>`, hud);
hudPlane.id = 'hudPlane';
gsap.set(hud, { autoAlpha: 0 });

// captions
const cap = H('div', '', '', UI); cap.id = 'cap';
const CAPS = [];
for (const s of SCRIPT) {
  const sc = SC[s.id];
  if (s.id.match(/^q\d$/)) continue;
  let parts = s.cap.split(/(?<=[.?!])\s+(?=[A-Z0-9(\[−“"]|dist|k |flights|next)/);
  const merged = [];
  for (const p of parts) {
    if (merged.length && (merged[merged.length - 1].length + p.length < 70)) merged[merged.length - 1] += ' ' + p;
    else merged.push(p);
  }
  const total = merged.reduce((a, p) => a + p.length, 0);
  let acc = 0;
  merged.forEach((p, i) => {
    const st = i === 0 ? sc.t0 : sc.t0 + VO + sc.a * (acc / total) - 0.1;
    acc += p.length;
    const en = i === merged.length - 1 ? sc.end : sc.t0 + VO + sc.a * (acc / total) - 0.1;
    CAPS.push({ st, en, text: p });
  });
}

// ---------- ambient: clouds, waves, HUD, captions (pure functions of time) ----------
function ambient(t) {
  clouds.forEach(c => { const x = ((c.x0 + c.v * t) % 2300) - 200; c.g.setAttribute('transform', `translate(${x.toFixed(1)},${c.y.toFixed(1)})`); });
  boats.forEach(b => b.g.setAttribute('transform', `translate(${(Math.sin(t * 0.25 + b.seed) * 30).toFixed(1)},${(Math.sin(t * 1.3 + b.seed) * 3).toFixed(1)}) rotate(${(Math.sin(t * 1.1 + b.seed) * 2.5).toFixed(2)} ${b.x} ${b.y})`));
  wavesG.setAttribute('transform', `translate(${(Math.sin(t * 0.7) * 6).toFixed(2)},${(Math.cos(t * 0.5) * 2).toFixed(2)})`);
  // HUD progress across legs 1..5
  let leg = 0, p = 0;
  for (let c = 1; c <= 5; c++) {
    const a = CH_START[c], b = c < 5 ? CH_START[c + 1] : TOTAL;
    if (t >= a) { leg = c; p = Math.min(1, (t - a) / (b - a)); }
  }
  const x = leg ? ((leg - 1) + p) / 5 * 880 : 0;
  hudFill.style.width = x + 'px';
  hudPlane.style.left = x + 'px';
  hudDots.forEach((d, i) => d.classList.toggle('on', leg > 0 && (i + 1) <= leg));
  hudLabs.forEach((d, i) => d.classList.toggle('on', leg === i + 1));
  hud.classList.toggle('night', t > SC.leg4.t0 + 0.6 && t < SC.leg5.t0 + 0.9);
  // captions
  const c = CAPS.find(c => t >= c.st && t < c.en);
  if (c) {
    if (cap.textContent !== c.text) cap.textContent = c.text;
    const fade = Math.min(1, (t - c.st) / 0.18, (c.en - t) / 0.18);
    cap.style.opacity = Math.max(0, fade).toFixed(3);
  } else cap.style.opacity = 0;
}

// ---------- title board ----------
const board = H('div', '', '', UI); board.id = 'board';
H('div', 'lbl caps', '<span>Departures</span><span>LeetCode 787 · Graphs</span>', board);
const titleTiles = [];
['CHEAPEST FLIGHTS', 'WITHIN K STOPS'].forEach(line => {
  const row = H('div', 'row', '', board);
  for (const ch of line) {
    const tile = H('div', 'tile' + (ch === ' ' ? ' gap' : ''), '', row);
    if (ch !== ' ') { titleTiles.push({ tile, ch }); tile.textContent = 'XKQZJVWBMHRTPSLNDGFC'[(titleTiles.length * 7) % 20]; }
  }
});
H('div', 'sub', 'five legs: <b>problem</b> · <b>brute force</b> · <b>intuition</b> · <b>approaches</b> · <b>C++ dry run</b>', board);

// ---------- boarding pass (chapter cards) ----------
const pass = H('div', '', '', UI); pass.id = 'pass';
const passMain = H('div', 'main', '', pass);
H('div', 'band', '', passMain);
const passK = H('div', 'caps k1', 'Boarding pass · Leg 1 of 5', passMain);
const passLeg = H('div', 'leg', 'The problem', passMain);
const fields = H('div', 'fields', '', passMain);
[['Flight', 'LC 787'], ['From', 'src'], ['To', 'dst'], ['Stops', '≤ k']].forEach(([a, b]) => { const f = H('div', 'f', '', fields); H('div', 'caps', a, f); H('div', 'v', b, f); });
const passStub = H('div', 'stub', '', pass);
H('div', 'caps', 'Leg', passStub);
const passN = H('div', 'bign', '1', passStub);
const bars = H('div', 'bars', '', passStub);
{ const r = rng(3); for (let i = 0; i < 26; i++) H('i', '', '', bars, { width: (2 + Math.floor(r() * 6)) + 'px' }); }
H('div', 'notch', '', pass, { top: '-22px' });
H('div', 'notch', '', pass, { top: '378px' });
gsap.set(pass, { autoAlpha: 0 });
const LEG_NAMES = ['The problem', 'Brute force', 'Intuition', 'Every approach', 'C++ + dry run'];
function legCard(n, sc) {
  const t = sc.t0, e = sc.end;
  set(passK, { text: `Boarding pass · Leg ${n} of 5` }, t);
  set(passLeg, { text: LEG_NAMES[n - 1] }, t);
  set(passN, { text: String(n) }, t);
  set(passMain, { y: 0, rotation: 0 }, t);
  set(passStub, { x: 0, y: 0, rotation: 0, autoAlpha: 1 }, t);
  set(pass, { y: 760, rotation: 5, autoAlpha: 1 }, t);
  to(pass, { y: 0, rotation: 0, duration: 0.95, ease: 'expo.out' }, t);
  to(passStub, { rotation: 22, x: 80, y: 520, autoAlpha: 0, duration: 0.75, ease: 'power2.in', transformOrigin: '0% 0%' }, e - 1.0);
  to(passMain, { y: -820, rotation: -4, duration: 0.7, ease: 'power3.in' }, e - 0.8);
  set(pass, { autoAlpha: 0 }, e);
}

// ---------- input card ----------
const inputCard = H('div', 'card', '', UI); inputCard.id = 'input';
H('div', 'caps ttl', 'Input · example 1', inputCard);
const inTtl = inputCard.firstChild;
function inputPage(lines) {
  const pg = H('div', 'page', '', inputCard);
  const els = lines.map(l => {
    if (l === '---') return H('div', 'rule', '', pg);
    const d = H('div', 'ln', '', pg);
    H('span', 'h', '', d);
    H('span', '', l.replace(/(\d+)/g, '<span class="num">$1</span>'), d);
    return d;
  });
  return { pg, els };
}
const IN1 = inputPage(['n = 4', 'flights = [', '  [0, 1, 100],', '  [1, 2, 100],', '  [2, 0, 100],', '  [1, 3, 600],', '  [2, 3, 200] ]', 'src = 0   dst = 3', 'k = 1', '---', 'answer = ?']);
const IN2 = inputPage(['n = 3', 'flights = [', '  [0, 1, 100],', '  [1, 2, 100],', '  [0, 2, 500] ]', 'src = 0   dst = 2', 'k = 1', '---', 'answer = ?']);
const lnHi = (el, t, d = 1.6) => { const h = el.querySelector('.h'); to(h, { opacity: 0.55, duration: 0.25 }, t); to(h, { opacity: 0, duration: 0.5 }, t + d); };
const lnText = (el) => el.lastChild;
gsap.set(inputCard, { autoAlpha: 0, x: -700 });
IN1.els.forEach(e => gsap.set(e, { autoAlpha: 0, x: -30 }));
gsap.set(IN2.pg, { autoAlpha: 0, y: 60 });

// token that flies from the card to the map
function token(text, t, from, toP, d = 0.9, cls = 'pill mono') {
  const el = H('div', cls, text, UI, { left: 0, top: 0 });
  gsap.set(el, { xPercent: -50, yPercent: -50, x: from[0], y: from[1], autoAlpha: 0 });
  const mid = [(from[0] + toP[0]) / 2, Math.min(from[1], toP[1]) - 140];
  set(el, { autoAlpha: 1, x: from[0], y: from[1], scale: 0.8 }, t);
  to(el, { motionPath: { path: [{ x: from[0], y: from[1] }, { x: mid[0], y: mid[1] }, { x: toP[0], y: toP[1] }], curviness: 1.3 }, scale: 1, duration: d, ease: 'power2.inOut' }, t);
  to(el, { autoAlpha: 0, scale: 0.6, duration: 0.25, ease: 'power1.in' }, t + d - 0.05);
  return el;
}
const elCenter = (el) => { let x = 0, y = 0, e = el; while (e && e !== UI) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; } return [x + el.offsetWidth / 2, y + el.offsetHeight / 2]; };
const elBox = (el) => { let x = 0, y = 0, e = el; while (e && e !== UI) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; } return { x, y, w: el.offsetWidth, h: el.offsetHeight }; };

// ---------- question overlay ----------
const qov = H('div', '', '', UI); qov.id = 'qov';
const qNum = H('div', 'caps qn', 'Question 1', qov);
const qBox = H('div', '', '', qov, { position: 'relative', width: '1400px', height: '260px' });
const qTexts = {};
const QS = { q1: "If you're allowed k stops, how many flights is that?", q2: 'You know the cheapest price to every city using ≤ 1 flight. How do you get the prices for ≤ 2?', q3: 'What goes wrong if you write new prices into the same row you are reading from?', q4: 'Why not just run plain Dijkstra?' };
for (const q in QS) {
  const d = H('div', 'qt', '', qBox, { position: 'absolute', left: 0, right: 0, top: '50%', transform: 'translateY(-50%)' });
  QS[q].split(' ').forEach((w, i) => H('span', '', w + ' ', d));
  qTexts[q] = d;
  gsap.set(d, { autoAlpha: 0 });
}
const qRing = document.createElementNS(NS, 'svg');
qRing.setAttribute('width', 120); qRing.setAttribute('height', 120); qRing.setAttribute('viewBox', '-60 -60 120 120');
qov.appendChild(qRing);
S('circle', { r: 44, fill: 'none', stroke: 'rgba(251,246,236,.15)', 'stroke-width': 8 }, qRing);
const qArc = S('circle', { r: 44, fill: 'none', stroke: COL.mustard, 'stroke-width': 8, 'stroke-linecap': 'round', transform: 'rotate(-90)' }, qRing);
S('text', { x: 0, y: 12, 'text-anchor': 'middle', 'font-family': 'Fraunces', 'font-weight': 700, 'font-size': 38, fill: COL.card }, qRing).textContent = '?';
const qThink = H('div', 'caps', 'pause and think', qov, { color: 'rgba(251,246,236,.55)', marginTop: '14px', fontSize: '14px' });
gsap.set(qov, { autoAlpha: 0 });
gsap.set(qArc, { drawSVG: '0%' });
function question(id, n, title) {
  const sc = SC[id], t = sc.t0, q = qTexts[id];
  set(qNum, { text: title }, t);
  to(qov, { autoAlpha: 1, duration: 0.45, ease: 'power2.out' }, t);
  set(q, { autoAlpha: 1 }, t);
  tl.fromTo(q.children, { y: 50, autoAlpha: 0, rotationX: -50 }, { y: 0, autoAlpha: 1, rotationX: 0, duration: 0.7, ease: 'expo.out', stagger: 0.05 }, t + 0.25);
  set(qArc, { drawSVG: '0%' }, t);
  to(qArc, { drawSVG: '100%', duration: sc.end - sc.vEnd + 0.2, ease: 'none' }, sc.vEnd - 0.2);
  to(q.children, { y: -60, autoAlpha: 0, duration: 0.45, ease: 'power3.in', stagger: 0.015 }, sc.end - 0.35);
  set(q, { autoAlpha: 0 }, sc.end + 0.2);
  to(qov, { autoAlpha: 0, duration: 0.5, ease: 'power2.inOut' }, sc.end - 0.15);
}

// ---------- price board (intuition) ----------
function priceBoard(x, y, rows, opts = {}) {
  const pb = H('div', 'pb', '', UI, { left: x + 'px', top: y + 'px' });
  const hdr = H('div', 'hdr', '', pb);
  (opts.cities || [0, 1, 2, 3]).forEach(c => H('div', '', 'CITY ' + c, hdr));
  const R = rows.map(([label, sub, vals]) => {
    const row = H('div', 'prow', '', pb);
    const rl = H('div', 'rl', `${label}${sub ? `<small>${sub}</small>` : ''}`, row);
    const cells = vals.map(v => H('div', 'cell' + (v === '∞' ? ' inf' : ''), v, row));
    return { row, rl, cells };
  });
  return { pb, hdr, rows: R };
}
function flipCell(cell, t, val, flash = COL.coral) {
  to(cell, { rotationX: -90, duration: 0.15, ease: 'power2.in' }, t);
  to(cell, { text: val, duration: 0 }, t + 0.15);
  to(cell, { color: val === '∞' ? 'rgba(251,246,236,.45)' : COL.mustard, duration: 0 }, t + 0.15);
  to(cell, { rotationX: 0, duration: 0.35, ease: 'back.out(2.4)' }, t + 0.15);
  if (flash) { to(cell, { backgroundColor: flash, duration: 0.05 }, t + 0.15); to(cell, { backgroundColor: COL.ink, duration: 0.8, ease: 'power1.in' }, t + 0.55); }
}
function ringAt(box, t, d = 1.4, color = COL.coral, pad = 8) {
  const r = H('div', 'ring', '', UI, { left: box.x - pad + 'px', top: box.y - pad + 'px', width: box.w + pad * 2 + 'px', height: box.h + pad * 2 + 'px', borderColor: color });
  gsap.set(r, { autoAlpha: 0 });
  tl.fromTo(r, { autoAlpha: 0, scale: 1.4 }, { autoAlpha: 1, scale: 1, duration: 0.35, ease: 'back.out(2)' }, t);
  to(r, { autoAlpha: 0, duration: 0.3 }, t + d);
  return r;
}
function pill(html, x, y, cls = 'pill') {
  const p = H('div', cls, html, UI, { left: x + 'px', top: y + 'px' });
  gsap.set(p, { autoAlpha: 0 });
  return p;
}
function glowEdge(m, k, t, d = 0.9, color = COL.coral) {
  const e = m.edge[k];
  to(e.path, { stroke: color, strokeWidth: 9, duration: 0.18 }, t);
  to(e.tri, { fill: color, duration: 0.18 }, t);
  to(e.path, { stroke: COL.ink, strokeWidth: 4.5, duration: 0.4 }, t + d);
  to(e.tri, { fill: COL.ink, duration: 0.4 }, t + d);
}

// ============================================================================
// SCENES
// ============================================================================

// ---- title ----
{
  const sc = SC.title;
  titleTiles.forEach(({ tile, ch }, i) => {
    to(tile, { scrambleText: { text: ch, chars: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', speed: 0.8 }, duration: 0.7 + (i % 16) * 0.07, ease: 'none' }, 0.3 + i * 0.045);
  });
  // plane sweeps under the board, drawing a contrail
  const trail = S('path', { d: 'M-120,880 C300,760 700,980 1100,860 S1700,700 2080,780', fill: 'none', stroke: COL.card, 'stroke-width': 6, 'stroke-dasharray': '18 16', 'stroke-linecap': 'round' }, cloudLayer);
  const trailMask = S('mask', { id: 'trailMask' }, defs);
  const tm = S('path', { d: 'M-120,880 C300,760 700,980 1100,860 S1700,700 2080,780', fill: 'none', stroke: '#fff', 'stroke-width': 14 }, trailMask);
  trail.setAttribute('mask', 'url(#trailMask)');
  gsap.set(tm, { drawSVG: '0%' });
  const tplane = makePlane(cloudLayer, 1.5);
  set(tplane, { autoAlpha: 1 }, 1.4);
  to(tplane, { motionPath: { path: tm, autoRotate: true }, duration: 3.2, ease: 'power1.inOut' }, 1.4);
  to(tm, { drawSVG: '100%', duration: 3.2, ease: 'power1.inOut' }, 1.4);
  to(trail, { autoAlpha: 0, duration: 0.6 }, sc.end - 0.6);
  set(tplane, { autoAlpha: 0 }, 4.7);
  // board exits by flipping tiles away
  to(titleTiles.map(o => o.tile), { rotationX: 90, duration: 0.3, ease: 'power2.in', stagger: 0.012 }, sc.end - 0.9);
  to(board, { y: -60, autoAlpha: 0, duration: 0.5, ease: 'power3.in' }, sc.end - 0.5);
  cam(sc.end - 0.6, CAM.ch1, 2.2);
}

// ---- leg 1 ----
legCard(1, SC.leg1);
show(hud, SC.leg1.t0 + 0.4, 0.6);
{
  const sc = SC.cities;
  to(inputCard, { autoAlpha: 1, x: 0, duration: 0.9, ease: 'expo.out' }, sc.t0 - 0.3);
  [0, 1, 2, 3].forEach((c, i) => showCity(M1, c, sc.at('numbered') + i * 0.16));
  // the 0..n-1 idea: a bracket under the cities
  const lab = pill('0 … n − 1 = 0 … 3', 1060, 860, 'pill dark mono');
  to(lab, { autoAlpha: 1, duration: 0.4 }, sc.at('zero to') - 0.1);
  hide(lab, SC.flights.t0 + 0.3);
  to(IN1.els[0], { autoAlpha: 1, x: 0, duration: 0.5 }, sc.at('Here'));
  lnHi(IN1.els[0], sc.at('Here'), 1.4);
}
{
  const sc = SC.flights;
  to(IN1.els[1], { autoAlpha: 1, x: 0, duration: 0.5 }, sc.t0 + 0.2);
  // the first row becomes the first arrow
  const t1 = sc.at('Zero, one');
  to(IN1.els[2], { autoAlpha: 1, x: 0, duration: 0.5 }, t1 - 0.6);
  lnHi(IN1.els[2], t1, 2.6);
  const from = elCenter(IN1.els[2]);
  token('100', t1 + 0.2, [from[0] + 120, from[1]], scr(CAM.ch1, M1.edge['01'].mid), 1.0);
  drawEdge(M1, '01', t1 + 0.6, 0.9);
  const tf = sc.at('fly from');
  fly(tf, M1, ['01'], 1.6);
  set(plane, { autoAlpha: 0 }, tf + 2.1);
  to(plane, { autoAlpha: 0, duration: 0.3 }, tf + 1.75);
}
{
  const sc = SC.srcdst;
  const t = sc.t0 + 0.1;
  ['12', '20', '13', '23'].forEach((k, i) => {
    const row = IN1.els[3 + i], tt = t + i * 0.42;
    to(row, { autoAlpha: 1, x: 0, duration: 0.4 }, tt);
    lnHi(row, tt, 0.7);
    drawEdge(M1, k, tt + 0.15, 0.7);
  });
  to(IN1.els[6], { autoAlpha: 1, x: 0, duration: 0.4 }, t + 1.7);
  to(IN1.els[7], { autoAlpha: 1, x: 0, duration: 0.4 }, sc.at('source') - 0.2);
  lnHi(IN1.els[7], sc.at('source'), 3.0);
  to(srcFlag, { autoAlpha: 1, scale: 1, duration: 0.6, ease: 'back.out(2)' }, sc.at('source'));
  to(dstFlag, { autoAlpha: 1, scale: 1, duration: 0.6, ease: 'back.out(2)' }, sc.at('destination'));
  to(M1.city[0].disc, { fill: '#FCE3D9', duration: 0.4 }, sc.at('source'));
  to(M1.city[3].disc, { fill: '#D5ECE9', duration: 0.4 }, sc.at('destination'));
}
const stop1 = mapStamp('STOP', COL.coralD, 900, 196, -8, 24);
{
  const sc = SC.stops;
  to(IN1.els[8], { autoAlpha: 1, x: 0, duration: 0.4 }, sc.t0);
  lnHi(IN1.els[8], sc.t0 + 0.2, 2.2);
  const h1 = hl(M1, '01'), h2 = hl(M1, '13');
  const tf = sc.at('On zero');
  fly(tf, M1, ['01', '13'], 1.25, { hl: [h1, h2] });
  stampIn(stop1, sc.at('city one is'));
  to(plane, { autoAlpha: 0, duration: 0.3 }, sc.end - 0.5);
  to([h1, h2], { autoAlpha: 0, duration: 0.4 }, sc.end - 0.4);
  to(stop1, { autoAlpha: 0, duration: 0.3 }, sc.end - 0.4);
}
{
  const sc = SC.output;
  to(IN1.els[9], { autoAlpha: 1, x: 0, duration: 0.4 }, sc.t0 + 0.1);
  to(IN1.els[10], { autoAlpha: 1, x: 0, duration: 0.5 }, sc.t0 + 0.2);
  lnHi(IN1.els[10], sc.t0 + 0.3, sc.dur - 0.3);
  const q = pill('cheapest price with ≤ k stops', 1015, 880, 'pill dark');
  to(q, { autoAlpha: 1, duration: 0.4 }, sc.at('cheapest'));
  const m1 = pill('no route? → −1', 1100, 880, 'pill coral');
  to(q, { autoAlpha: 0, duration: 0.3 }, sc.at('or minus') - 0.1);
  to(m1, { autoAlpha: 1, duration: 0.4 }, sc.at('or minus'));
  hide(m1, sc.end - 0.2);
}
// example 1: the cheap route that breaks the rule, then the legal one
const costA = [priceLabel('100', 900, 196), priceLabel('200', 900, 884), priceLabel('400', 1380, 436, '#F6B9A6')];
const stA = [mapStamp('STOP 1', COL.coralD, 760, 230, -8, 22), mapStamp('STOP 2', COL.coralD, 760, 850, 8, 22)];
const badStamp = mapStamp('2 STOPS > k', COL.red, 1180, 640, -9, 34);
const costB = [priceLabel('100', 900, 196), priceLabel('700', 1380, 436, '#BFE3DE')];
const okStamp = mapStamp('1 STOP ✓', COL.teal, 1180, 640, -7, 34);
{
  const sc = SC.ex1bad;
  const hs = ['01', '12', '23'].map(k => hl(M1, k, COL.coral));
  const t = sc.at('Zero, one, two');
  fly(t, M1, ['01', '12', '23'], 1.05, { hl: hs });
  to(costA[0], { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 1.0);
  to(costA[1], { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 2.05);
  to(costA[2], { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 3.1);
  stampIn(stA[0], sc.at('two stops') - 0.3);
  stampIn(stA[1], sc.at('two stops') + 0.15);
  stampIn(badStamp, sc.at('Not allowed'));
  to(hs, { stroke: COL.grey, duration: 0.4 }, sc.at('Not allowed'));
  const e = sc.end;
  to([...hs, ...costA, ...stA, badStamp], { autoAlpha: 0, duration: 0.35 }, e - 0.35);
  to(plane, { autoAlpha: 0, duration: 0.3 }, e - 0.35);
}
{
  const sc = SC.ex1good;
  const hs = ['01', '13'].map(k => hl(M1, k, COL.teal));
  const t = sc.t0 + 0.4;
  fly(t, M1, ['01', '13'], 1.2, { hl: hs });
  to(costB[0], { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 1.15);
  to(costB[1], { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 2.35);
  stampIn(okStamp, sc.at('one stop') + 0.2);
  const ans = lnText(IN1.els[10]);
  to(ans, { text: 'answer = <span class="num">700</span>', duration: 0 }, sc.at('The answer'));
  lnHi(IN1.els[10], sc.at('The answer'), 1.5);
  ringAt(elBox(IN1.els[10]), sc.at('The answer'), 1.6, COL.teal);
  const e = sc.end;
  to([...hs, ...costB, okStamp], { autoAlpha: 0, duration: 0.4 }, e - 0.2);
  to(plane, { autoAlpha: 0, duration: 0.3 }, e - 0.2);
}
// examples 2 and 3 live on the next island; the camera pans there
const ex1Done = pill('example 1 → <b>700</b>', 1440, 140, 'pill teal');
{
  const sc = SC.ex2;
  cam(sc.t0 - 0.1, CAM.ex2, 1.8);
  to(IN1.pg, { autoAlpha: 0, y: -60, duration: 0.45, ease: 'power3.in' }, sc.t0);
  to(inTtl, { text: 'Input · example 2', duration: 0 }, sc.t0 + 0.4);
  to(IN2.pg, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'expo.out' }, sc.t0 + 0.45);
  to(ex1Done, { autoAlpha: 1, duration: 0.4 }, sc.t0 + 0.6);
  [0, 1, 2].forEach((c, i) => showCity(M2, c, sc.t0 + 0.9 + i * 0.14));
  ['01', '12', '02'].forEach((k, i) => drawEdge(M2, k, sc.t0 + 1.2 + i * 0.25, 0.7));
  to([srcFlag2, dstFlag2], { autoAlpha: 1, scale: 1, duration: 0.5, ease: 'back.out(2)' }, sc.t0 + 1.8);
  to(M2.city[0].disc, { fill: '#FCE3D9', duration: 0.4 }, sc.t0 + 1.8);
  to(M2.city[2].disc, { fill: '#D5ECE9', duration: 0.4 }, sc.t0 + 1.8);
  lnHi(IN2.els[6], sc.at('k is one'), 1.4);
  const hs = ['01', '12'].map(k => hl(M2, k, COL.teal));
  const t = sc.at('Zero, one, two');
  fly(t, M2, ['01', '12'], 1.05, { hl: hs });
  const p200 = priceLabel('200', 2880, 496, '#BFE3DE');
  to(p200, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 2.1);
  const hd = hl(M2, '02', COL.grey, 7, '4 14');
  to(hd, { autoAlpha: 1, duration: 0.4 }, sc.at('direct'));
  const ans = lnText(IN2.els[8]);
  to(ans, { text: 'answer = <span class="num">200</span>', duration: 0 }, sc.at('beats'));
  lnHi(IN2.els[8], sc.at('beats'), 1.4);
  // example 3: k flips to 0
  const s3 = SC.ex3;
  to(inTtl, { text: 'Input · example 3', duration: 0 }, s3.at('k equal'));
  const kLine = lnText(IN2.els[6]);
  to(kLine, { text: 'k = <span class="num">0</span>', duration: 0 }, s3.at('k equal'));
  lnHi(IN2.els[6], s3.at('k equal'), 2.0);
  ringAt(elBox(IN2.els[6]), s3.at('k equal'), 1.8);
  const no = mapStamp('1 STOP > 0', COL.red, 2700, 250, -8, 30);
  stampIn(no, s3.at('No stops'));
  to(hs, { stroke: COL.grey, duration: 0.4 }, s3.at('No stops'));
  to(p200, { autoAlpha: 0, duration: 0.3 }, s3.at('No stops'));
  to(plane, { autoAlpha: 0, duration: 0.3 }, s3.at('No stops') - 0.4);
  const hd2 = hl(M2, '02', COL.teal);
  fly(s3.at('only the direct'), M2, ['02'], 1.5, { hl: [hd2] });
  const p500 = priceLabel('500', 2880, 496, '#BFE3DE');
  to(p500, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, s3.at('only the direct') + 1.5);
  to(ans, { text: 'answer = <span class="num">500</span>', duration: 0 }, s3.at('The answer'));
  lnHi(IN2.els[8], s3.at('The answer'), 1.4);
  ringAt(elBox(IN2.els[8]), s3.at('The answer'), 1.4, COL.teal);
  // clear the stage for leg 2
  const e = s3.end;
  to([...hs, hd, hd2, no, p500, plane], { autoAlpha: 0, duration: 0.4 }, e - 0.3);
  to(inputCard, { x: -700, duration: 0.7, ease: 'power3.in' }, e - 0.2);
  to(ex1Done, { autoAlpha: 0, duration: 0.3 }, e - 0.2);
  const m2els = [isl2, srcFlag2, dstFlag2, ...Object.values(M2.city).map(c => c.g), ...Object.values(M2.edge).flatMap(x => [x.path, x.head, x.tag])];
  to(m2els, { autoAlpha: 0, duration: 0.5 }, e + 0.4);
}

// ---- leg 2: brute force ----
legCard(2, SC.leg2);
cam(SC.leg2.t0 + 0.5, CAM.thumb, 1.6);
const thumbLbl = pill('example 1 · k = 1', 70, 410, 'pill dark');
// the real search tree for example 1
const TN = { r: [1180, 220], a: [1180, 430], b: [940, 650], c: [1420, 650] };
const TE = [['r', 'a', '+100'], ['a', 'b', '+100'], ['a', 'c', '+600']];
const tnodes = {}, tedges = [];
function tnode(id, label, p, rr = 40, parent = treeG) {
  const g = S('g', { transform: `translate(${p[0]},${p[1]})` }, parent);
  const gi = S('g', {}, g);
  const disc = S('circle', { r: rr, fill: COL.card, stroke: COL.ink, 'stroke-width': 4 }, gi);
  S('text', { x: 0, y: rr * 0.36, 'text-anchor': 'middle', 'font-family': 'Fraunces', 'font-weight': 700, 'font-size': rr * 1.0, fill: COL.ink }, gi).textContent = label;
  gsap.set(gi, { autoAlpha: 0 });
  return { g: gi, disc, p };
}
tnodes.r = tnode('r', '0', TN.r); tnodes.a = tnode('a', '1', TN.a); tnodes.b = tnode('b', '2', TN.b); tnodes.c = tnode('c', '3', TN.c);
const tEdgeLayer = S('g', {}, treeG); treeG.insertBefore(tEdgeLayer, treeG.firstChild);
TE.forEach(([u, v, w]) => {
  const P0 = TN[u], P1 = TN[v], C = [(P0[0] + P1[0]) / 2 + (P1[0] - P0[0]) * 0.15, (P0[1] + P1[1]) / 2 - 10];
  const tq = trimmedQuad(P0, C, P1, 46, 52);
  const p = S('path', { d: tq.d, fill: 'none', stroke: COL.ink, 'stroke-width': 4.5, 'stroke-linecap': 'round' }, tEdgeLayer);
  const full = S('path', { d: `M${P0} Q${C} ${P1}`, fill: 'none', stroke: 'none' }, tEdgeLayer);
  const mid = qp(P0, C, P1, 0.5);
  const lab = S('text', { x: mid[0] + (P1[0] >= P0[0] ? 34 : -34), y: mid[1] + 6, 'text-anchor': 'middle', 'font-family': 'JBM, "GSAP symbols"', 'font-weight': 700, 'font-size': 24, fill: COL.ink2 }, tEdgeLayer);
  lab.textContent = w;
  gsap.set(p, { drawSVG: '0%' }); gsap.set(lab, { autoAlpha: 0 });
  tedges.push({ p, full, lab, u, v });
});
const tCost = { a: priceLabelS('100', 1290, 430), b: priceLabelS('200', 940, 735), c: priceLabelS('700', 1420, 735, '#BFE3DE') };
function priceLabelS(text, x, y, color = COL.mustard) {
  const g = S('g', { transform: `translate(${x},${y})` }, treeG);
  const gi = S('g', {}, g);
  const w = text.length * 16 + 30;
  S('rect', { x: -w / 2, y: -22, width: w, height: 44, rx: 10, fill: color, stroke: COL.ink, 'stroke-width': 3 }, gi);
  S('text', { x: 0, y: 9, 'text-anchor': 'middle', 'font-family': 'JBM, "GSAP symbols"', 'font-weight': 700, 'font-size': 26, fill: COL.ink }, gi).textContent = text;
  gsap.set(gi, { autoAlpha: 0, scale: 0.3, transformOrigin: '50% 50%' });
  return gi;
}
const lvlLabs = [['0 flights', 220], ['1 flight', 430], ['2 flights = k + 1', 650]].map(([t, y]) => {
  const e = S('text', { x: 1660, y: y + 8, 'font-family': 'Inter, "GSAP symbols"', 'font-weight': 700, 'font-size': 22, fill: COL.ink2 }, treeG); e.textContent = t; gsap.set(e, { autoAlpha: 0 }); return e;
});
const limitLine = S('line', { x1: 700, y1: 790, x2: 1880, y2: 790, stroke: COL.red, 'stroke-width': 3.5, 'stroke-dasharray': '14 10' }, treeG);
const limitLab = S('text', { x: 1880, y: 775, 'text-anchor': 'end', 'font-family': 'Inter, "GSAP symbols"', 'font-weight': 800, 'font-size': 20, fill: COL.red, 'letter-spacing': 1.5 }, treeG);
limitLab.textContent = 'FLIGHT LIMIT REACHED · STOP';
const ghosts = [['0', [860, 875]], ['3', [1020, 875]]].map(([l, p]) => { const n = tnode('g' + l, l, p, 30); n.g.setAttribute('opacity', 1); return n; });
const ghostLines = ghosts.map(gn => { const l = S('line', { x1: 940, y1: 690, x2: gn.p[0], y2: gn.p[1] - 32, stroke: COL.grey, 'stroke-width': 3, 'stroke-dasharray': '6 8' }, tEdgeLayer); gsap.set(l, { autoAlpha: 0 }); return l; });
gsap.set([limitLine, limitLab], { autoAlpha: 0 });
gsap.set(limitLine, { drawSVG: '0%' });
const tplane = makePlane(treeG, 1.0);
const bestPill = pill('cheapest that lands on dst: <b>700</b>', 1010, 870, 'pill teal');
{
  const sc = SC.dfs;
  to(thumbLbl, { autoAlpha: 1, duration: 0.4 }, sc.t0);
  // root node flies out of the thumbnail map
  const from = scr(CAM.thumb, CITY[0]);
  set(tnodes.r.g, { x: from[0] - TN.r[0], y: from[1] - TN.r[1], scale: 0.5, autoAlpha: 1 }, sc.t0 + 0.1);
  to(tnodes.r.g, { x: 0, y: 0, scale: 1, duration: 1.1, ease: 'expo.inOut' }, sc.t0 + 0.1);
  to(lvlLabs[0], { autoAlpha: 1, duration: 0.4 }, sc.t0 + 1);
  const t1 = sc.at('follow each');
  to(tedges[0].p, { drawSVG: '100%', duration: 0.6, ease: 'power2.inOut' }, t1);
  to(tedges[0].lab, { autoAlpha: 1, duration: 0.3 }, t1 + 0.4);
  popIn(tnodes.a.g, t1 + 0.5);
  to(lvlLabs[1], { autoAlpha: 1, duration: 0.4 }, t1 + 0.6);
  to(tCost.a, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t1 + 0.8);
  const t2 = sc.at('then each');
  [1, 2].forEach((i, j) => {
    to(tedges[i].p, { drawSVG: '100%', duration: 0.6, ease: 'power2.inOut' }, t2 + j * 0.3);
    to(tedges[i].lab, { autoAlpha: 1, duration: 0.3 }, t2 + j * 0.3 + 0.4);
  });
  popIn(tnodes.b.g, t2 + 0.5); popIn(tnodes.c.g, t2 + 0.8);
  to(lvlLabs[2], { autoAlpha: 1, duration: 0.4 }, t2 + 0.9);
  to(tCost.b, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t2 + 1.0);
  const t3 = sc.at('stop once');
  to(ghostLines, { autoAlpha: 1, duration: 0.3 }, t3);
  ghosts.forEach((g, i) => tl.to(g.g, { autoAlpha: 0.45, duration: 0.4 }, t3 + 0.1 + i * 0.15));
  to(limitLine, { autoAlpha: 1, drawSVG: '100%', duration: 0.7, ease: 'power2.inOut' }, t3 + 0.4);
  to(limitLab, { autoAlpha: 1, duration: 0.4 }, t3 + 0.8);
}
{
  const sc = SC.dfsbest;
  // the plane walks the tree depth-first: down, back up, down again
  const t = sc.t0 + 0.2;
  set(tplane, { x: TN.r[0], y: TN.r[1], autoAlpha: 1 }, t);
  to(tplane, { motionPath: { path: tedges[0].full, autoRotate: true }, duration: 0.8, ease: 'power1.inOut' }, t);
  to(tplane, { motionPath: { path: tedges[1].full, autoRotate: true }, duration: 0.8, ease: 'power1.inOut' }, t + 0.8);
  to(tnodes.b.disc, { fill: '#E3E6EC', duration: 0.3 }, t + 1.6);
  to(tplane, { motionPath: { path: tedges[1].full, autoRotate: true, start: 1, end: 0 }, duration: 0.7, ease: 'power1.inOut' }, t + 1.75);
  to(tplane, { motionPath: { path: tedges[2].full, autoRotate: true }, duration: 0.8, ease: 'power1.inOut' }, t + 2.45);
  to(tnodes.c.disc, { fill: '#BFE3DE', duration: 0.3 }, t + 3.2);
  to(tCost.c, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, sc.at('note its price'));
  to(bestPill, { autoAlpha: 1, duration: 0.4 }, sc.at('costs seven'));
  to(tplane, { autoAlpha: 0, duration: 0.3 }, sc.end - 0.4);
  // clear the real tree
  const e = sc.end;
  to([treeG], { autoAlpha: 0, duration: 0.5 }, e - 0.3);
  to([bestPill, thumbLbl], { autoAlpha: 0, duration: 0.3 }, e - 0.3);
}
// the exploding tree: complete graph on 4 cities, 4 levels deep
const FAN = [];
{
  const depthY = [190, 350, 510, 660, 800], rad = [28, 21, 15, 8, 4.5];
  const leaves = [];
  function build(city, depth, parent) {
    const n = { city, depth, parent, kids: [] };
    FAN.push(n);
    if (depth < 4) for (let c = 0; c < 4; c++) if (c !== city) n.kids.push(build(c, depth + 1, n));
    if (!n.kids.length) leaves.push(n);
    return n;
  }
  const root = build(0, 0, null);
  leaves.forEach((n, i) => { n.x = 660 + i * (1180 / (leaves.length - 1)); });
  (function px(n) { if (n.kids.length) { n.kids.forEach(px); n.x = n.kids.reduce((a, k) => a + k.x, 0) / n.kids.length; } })(root);
  const lineG = S('g', {}, fanG), nodeG = S('g', {}, fanG);
  FAN.forEach(n => {
    n.y = depthY[n.depth];
    n.r = rad[n.depth];
    if (n.parent) {
      n.line = S('line', { x1: n.parent.x, y1: n.parent.y + n.parent.r, x2: n.x, y2: n.y - n.r, stroke: COL.ink, 'stroke-width': n.depth < 3 ? 3 : 1.6, opacity: n.depth < 3 ? 0.75 : 0.5 }, lineG);
      gsap.set(n.line, { drawSVG: '0%' });
    }
    const g = S('g', { transform: `translate(${n.x.toFixed(1)},${n.y})` }, nodeG);
    n.g = S('g', {}, g);
    n.disc = S('circle', { r: n.r, fill: n.depth < 4 ? COL.card : COL.ink, stroke: COL.ink, 'stroke-width': n.depth < 3 ? 3.5 : 2 }, n.g);
    if (n.depth <= 2) S('text', { x: 0, y: n.r * 0.38, 'text-anchor': 'middle', 'font-family': 'Fraunces', 'font-weight': 700, 'font-size': n.r * 1.05, fill: COL.ink }, n.g).textContent = n.city;
    gsap.set(n.g, { autoAlpha: 0, scale: 0.2, transformOrigin: '50% 50%' });
  });
}
const fanCount = H('div', '', '', UI, { position: 'absolute', left: '90px', top: '210px', width: '470px' });
H('div', 'caps', 'routes explored', fanCount, { color: COL.grey });
const fanNum = H('div', 'serif', '1', fanCount, { fontWeight: 700, fontSize: '150px', lineHeight: '1', marginTop: '8px', color: COL.ink });
const fanSub = H('div', '', 'after 0 flights', fanCount, { fontSize: '26px', fontWeight: 600, marginTop: '6px', color: COL.ink2 });
const cxTime = pill('O(n<sup>k+1</sup>) time', 90, 560, 'pill coral mono');
const cxSpace = pill('O(k) stack space', 90, 650, 'pill dark mono');
gsap.set(fanCount, { autoAlpha: 0 });
{
  const sc = SC.explode;
  to(world, { autoAlpha: 0, duration: 0.4 }, sc.t0);
  to(fanCount, { autoAlpha: 1, duration: 0.5 }, sc.t0 + 0.3);
  const lvls = [0, 1, 2, 3, 4].map(d => FAN.filter(n => n.depth === d));
  const counts = [1, 3, 9, 27, 81];
  const tl0 = sc.t0 + 0.3, step = Math.min(1.6, (sc.at('O of n') - tl0) / 5);
  lvls.forEach((ns, d) => {
    const t = tl0 + d * step;
    if (d > 0) to(ns.map(n => n.line), { drawSVG: '100%', duration: 0.5, ease: 'power2.out', stagger: 0.6 / ns.length }, t);
    to(ns.map(n => n.g), { autoAlpha: 1, scale: 1, duration: 0.45, ease: 'back.out(2)', stagger: 0.6 / ns.length }, t + 0.2);
    to(fanNum, { text: String(counts[d]), duration: 0 }, t + 0.3);
    to(fanSub, { text: `after ${d} flight${d === 1 ? '' : 's'}`, duration: 0 }, t + 0.3);
    tl.fromTo(fanNum, { scale: 1.25 }, { scale: 1, duration: 0.4, ease: 'back.out(2)', immediateRender: false }, t + 0.3);
  });
  to(cxTime, { autoAlpha: 1, duration: 0.4 }, sc.at('O of n'));
  tl.fromTo(cxTime, { x: -40 }, { x: 0, duration: 0.5, ease: 'expo.out', immediateRender: false }, sc.at('O of n'));
  to(cxSpace, { autoAlpha: 1, duration: 0.4 }, sc.at('stack'));
}
{
  const sc = SC.repeat;
  // the two depth-2 nodes for city 2: identical subtrees
  const twins = FAN.filter(n => n.depth === 2 && n.city === 2);
  const inTwin = n => { for (let p = n; p; p = p.parent) if (twins.includes(p)) return true; return false; };
  const others = FAN.filter(n => !inTwin(n));
  const t = sc.t0 + 0.4;
  to(others.map(n => n.g), { opacity: 0.18, duration: 0.6 }, t);
  to(others.filter(n => n.line).map(n => n.line), { opacity: 0.12, duration: 0.6 }, t);
  const tw = FAN.filter(inTwin);
  to(tw.map(n => n.disc), { fill: COL.coral, duration: 0.5 }, t + 0.3);
  to(tw.filter(n => n.line && !twins.includes(n)).map(n => n.line), { stroke: COL.coral, opacity: 1, duration: 0.5 }, t + 0.3);
  const link = S('path', { d: `M${twins[0].x},${twins[0].y - 34} C${twins[0].x},${twins[0].y - 150} ${twins[1].x},${twins[1].y - 150} ${twins[1].x},${twins[1].y - 34}`, fill: 'none', stroke: COL.coral, 'stroke-width': 4, 'stroke-dasharray': '10 9' }, fanG);
  gsap.set(link, { autoAlpha: 0 });
  to(link, { autoAlpha: 1, duration: 0.4 }, sc.at('Same city'));
  const lab = pill('city 2, 2 flights left · computed twice', 980, 300, 'pill coral');
  to(lab, { autoAlpha: 1, duration: 0.4 }, sc.at('Same city') + 0.2);
  const e = sc.end;
  to([fanG, fanCount, cxTime, cxSpace, lab], { autoAlpha: 0, duration: 0.45 }, e - 0.2);
}

// ---- leg 3: intuition ----
legCard(3, SC.leg3);
set(world, { x: CAM.l3.tx, y: CAM.l3.ty, scale: CAM.l3.s }, SC.leg3.t0 + 0.5);
to(world, { autoAlpha: 1, duration: 0.6 }, SC.leg3.t0 + 0.6);
question('q1', 1, 'Question 1 of 4');
{
  const sc = SC.a1;
  const st = H('div', '', '', UI, { position: 'absolute', left: '1060px', top: '250px', width: '800px' });
  const l1 = H('div', 'big', '1 stop', st);
  const l1b = H('div', 'big', '= <em>2 flights</em>', st);
  const l2 = H('div', 'big', 'k stops', st, { marginTop: '50px' });
  const l2b = H('div', 'big', '= <em>k + 1 flights</em>', st);
  const u = H('div', '', '', st, { height: '8px', background: COL.coral, width: '0px', marginTop: '6px', borderRadius: '4px' });
  hidden(l1, l1b, l2, l2b);
  const hs = ['01', '13'].map(k => hl(M1, k));
  const t = sc.t0 + 0.2;
  fly(t, M1, ['01', '13'], 1.1, { hl: hs });
  const f1 = priceLabel('✈ 1', 640, 260, COL.card), f2 = priceLabel('✈ 2', 1180, 250, COL.card);
  to(f1, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 0.6);
  to(f2, { autoAlpha: 1, scale: 1, duration: 0.4, ease: 'back.out(2)' }, t + 1.7);
  const sp = mapStamp('STOP', COL.coralD, 900, 196, -8, 26);
  stampIn(sp, t + 1.1);
  tl.fromTo(l1, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'expo.out' }, sc.at('One stop'));
  tl.fromTo(l1b, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'expo.out' }, sc.at('two flights'));
  tl.fromTo(l2, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'expo.out' }, sc.at('So k'));
  tl.fromTo(l2b, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.6, ease: 'expo.out' }, sc.at('at most'));
  to(u, { width: '560px', duration: 0.6, ease: 'power2.inOut' }, sc.at('Count flights'));
  const e = sc.end;
  to([st, ...hs, f1, f2, sp, plane], { autoAlpha: 0, duration: 0.35 }, e - 0.1);
}
question('q2', 2, 'Question 2 of 4');
const PB = priceBoard(1000, 200, [['≤ 0 flights', 'start', ['0', '∞', '∞', '∞']], ['≤ 1 flight', 'after round 0', ['0', '100', '∞', '∞']], ['≤ 2 flights', 'after round 1', ['0', '100', '∞', '∞']]]);
gsap.set(PB.pb, { autoAlpha: 0 });
PB.rows.forEach(r => gsap.set(r.row, { autoAlpha: 0, x: 40 }));
PB.rows.forEach(r => gsap.set(r.rl.querySelector('small'), { autoAlpha: 0 }));
{
  const sc = SC.a2;
  const t = sc.t0;
  to(PB.pb, { autoAlpha: 1, duration: 0.3 }, t);
  to(PB.rows[0].row, { autoAlpha: 1, x: 0, duration: 0.5, ease: 'expo.out' }, t + 0.1);
  to(PB.rows[1].row, { autoAlpha: 1, x: 0, duration: 0.5, ease: 'expo.out' }, t + 0.35);
  // all edges dim except the ones we use
  to(PB.rows[2].row, { autoAlpha: 1, x: 0, duration: 0.5, ease: 'expo.out' }, sc.at('Take each'));
  glowEdge(M1, '12', sc.at('Take each'), 2.0, COL.mustard);
  ringAt(elBox(PB.rows[1].cells[1]), sc.at('price to reach u'), 1.6);
  const fpill = pill('price[u] + w &lt; price[v] ?', 1210, 610, 'pill dark mono');
  to(fpill, { autoAlpha: 1, duration: 0.4 }, sc.at('price to reach u'));
  ringAt(elBox(PB.rows[2].cells[2]), sc.at('If that beats'), 1.4, COL.teal);
  const t12 = sc.at('One to two');
  glowEdge(M1, '12', t12, 1.4);
  to(fpill, { text: '100 + 100 = 200 &lt; ∞  ✓', duration: 0 }, t12);
  token('200', t12 + 0.1, scr(CAM.l3, M1.edge['12'].mid), elCenter(PB.rows[2].cells[2]), 0.9);
  flipCell(PB.rows[2].cells[2], t12 + 0.95, '200');
  const t13 = sc.at('One to three');
  glowEdge(M1, '13', t13, 1.4);
  to(fpill, { text: '100 + 600 = 700 &lt; ∞  ✓', duration: 0 }, t13);
  token('700', t13 + 0.1, scr(CAM.l3, M1.edge['13'].mid), elCenter(PB.rows[2].cells[3]), 0.9);
  flipCell(PB.rows[2].cells[3], t13 + 0.95, '700');
  to(fpill, { autoAlpha: 0, duration: 0.3 }, sc.end - 0.2);
}
{
  const sc = SC.rounds;
  // a sweep over every flight, in order
  const t = sc.t0 + 0.2;
  ORDER.forEach((k, i) => glowEdge(M1, k, t + i * 0.28, 0.3, COL.mustard));
  const rp = pill('one round = relax every flight once', 1100, 610, 'pill dark');
  to(rp, { autoAlpha: 1, duration: 0.4 }, t + 0.3);
  PB.rows.forEach((r, i) => to(r.rl.querySelector('small'), { autoAlpha: 1, duration: 0.4 }, sc.at('each round') + i * 0.3));
  const kp = pill('k = 1 → run k + 1 = 2 rounds', 1100, 700, 'pill coral');
  to(kp, { autoAlpha: 1, duration: 0.4 }, sc.at('So, run'));
  tl.fromTo(kp, { scale: 0.7 }, { scale: 1, duration: 0.5, ease: 'back.out(2)', immediateRender: false }, sc.at('So, run'));
  to([PB.pb, rp, kp], { autoAlpha: 0, duration: 0.35 }, sc.end - 0.1);
}
question('q3', 3, 'Question 3 of 4');
const IP = priceBoard(1000, 250, [['dist', 'one array, in place', ['0', '∞', '∞', '∞']]]);
gsap.set(IP.pb, { autoAlpha: 0 });
const roundChip = pill('round 0', 1210, 140, 'pill dark');
const fcount = pill('flights used this round: 0', 1210, 450, 'pill mono');
{
  const sc = SC.inplace;
  const c = IP.rows[0].cells;
  to(IP.pb, { autoAlpha: 1, duration: 0.4 }, sc.t0);
  to(roundChip, { autoAlpha: 1, duration: 0.4 }, sc.at('Watch'));
  to(fcount, { autoAlpha: 1, duration: 0.4 }, sc.at('Watch') + 0.2);
  const h01 = hl(M1, '01'), h12 = hl(M1, '12'), h23 = hl(M1, '23');
  const ta = sc.at('Zero to one');
  fly(ta, M1, ['01'], 0.9, { hl: [h01] });
  token('100', ta + 0.5, scr(CAM.l3, M1.edge['01'].mid), elCenter(c[1]), 0.8);
  flipCell(c[1], ta + 1.3, '100');
  to(fcount, { text: 'flights used this round: 1', duration: 0 }, ta + 1.3);
  const tb = sc.at('Then one to two');
  ringAt(elBox(c[1]), tb, 1.5, COL.mustard);
  const fresh = pill('fresh!', 1338, 385, 'pill coral');
  to(fresh, { autoAlpha: 1, duration: 0.3 }, tb + 0.1); to(fresh, { autoAlpha: 0, duration: 0.3 }, tb + 1.6);
  set(plane, { autoAlpha: 1 }, tb);
  to(plane, { motionPath: { path: M1.edge['12'].full, autoRotate: true }, duration: 0.9, ease: 'power1.inOut' }, tb + 0.3);
  to(h12, { drawSVG: '100%', duration: 0.9, ease: 'power1.inOut' }, tb + 0.3);
  token('200', tb + 0.8, scr(CAM.l3, M1.edge['12'].mid), elCenter(c[2]), 0.8);
  flipCell(c[2], tb + 1.6, '200');
  to(fcount, { text: 'flights used this round: 2', duration: 0 }, tb + 1.6);
  // 2->0 and 1->3 pass quickly
  const tq = sc.at('and sets two') + 0.6;
  glowEdge(M1, '20', tq, 0.35, COL.grey);
  glowEdge(M1, '13', tq + 0.4, 0.35, COL.mustard);
  flipCell(c[3], tq + 0.6, '700');
  const tc = sc.at('Then two to three');
  to(plane, { motionPath: { path: M1.edge['23'].full, autoRotate: true }, duration: 0.9, ease: 'power1.inOut' }, tc + 0.1);
  to(h23, { drawSVG: '100%', duration: 0.9, ease: 'power1.inOut' }, tc + 0.1);
  token('400', tc + 0.6, scr(CAM.l3, M1.edge['23'].mid), elCenter(c[3]), 0.8);
  flipCell(c[3], tc + 1.4, '400', COL.red);
  to(fcount, { text: 'flights used this round: 3', duration: 0 }, tc + 1.4);
  to(fcount, { backgroundColor: '#F6B9A6', duration: 0.3 }, tc + 1.4);
  const s2 = SC.copyfix;
  const bad = H('div', 'stamp', '3 flights in 1 round', UI, { left: '1150px', top: '600px' });
  gsap.set(bad, { autoAlpha: 0, rotation: -8 });
  tl.fromTo(bad, { autoAlpha: 0, scale: 2.4 }, { autoAlpha: 1, scale: 1, duration: 0.42, ease: 'back.out(1.4)' }, s2.at('Three flights'));
  ringAt(elBox(c[3]), s2.at('illegal'), 1.6, COL.red);
  // the fix: copy the row, read the old one, write the new one
  const tf = s2.at('The fix');
  to([bad, fcount, plane, h01, h12, h23], { autoAlpha: 0, duration: 0.35 }, tf);
  to(IP.rows[0].rl, { innerHTML: 'dist<small>read · old</small>', duration: 0 }, tf + 0.2);
  [['0', '∞', '∞', '∞']].forEach(() => c.forEach((cell, i) => flipCell(cell, tf + 0.2 + i * 0.08, ['0', '∞', '∞', '∞'][i], null)));
  const NX = priceBoard(1000, 250, [['next', 'write · new', ['0', '∞', '∞', '∞']]]);
  NX.hdr.style.visibility = 'hidden';
  gsap.set(NX.pb, { autoAlpha: 0 });
  set(NX.pb, { autoAlpha: 1 }, s2.at('copy the row'));
  tl.fromTo(NX.pb, { y: 0 }, { y: 110, duration: 0.7, ease: 'expo.out', immediateRender: false }, s2.at('copy the row'));
  const tr = s2.at('Read old');
  glowEdge(M1, '01', tr, 0.8);
  token('100', tr + 0.1, scr(CAM.l3, M1.edge['01'].mid), [elCenter(NX.rows[0].cells[1])[0], elCenter(NX.rows[0].cells[1])[1] + 110], 0.8);
  flipCell(NX.rows[0].cells[1], tr + 0.9, '100', COL.teal);
  const ok = pill('round 0 now allows exactly 1 flight', 1080, 600, 'pill teal');
  to(ok, { autoAlpha: 1, duration: 0.4 }, tr + 1.1);
  to([IP.pb, NX.pb, ok, roundChip], { autoAlpha: 0, duration: 0.35 }, s2.end - 0.1);
}
question('q4', 4, 'Question 4 of 4');
{
  const sc = SC.a4;
  const hp = H('div', '', '', UI, { position: 'absolute', left: '1060px', top: '150px', width: '780px', height: '600px' });
  H('div', 'caps', 'min-heap (cost, city)', hp, { color: COL.grey });
  H('div', 'caps', 'settled', hp, { color: COL.grey, position: 'absolute', left: '430px', top: '0' });
  gsap.set(hp, { autoAlpha: 0 });
  to(hp, { autoAlpha: 1, duration: 0.4 }, sc.t0);
  const steps = [['(0, 0)', '0 → 0'], ['(100, 1)', '1 → 100'], ['(200, 2)', '2 → 200'], ['(400, 3)', '3 → 400']];
  const extra = ['(700, 3)'];
  const t = sc.t0 + 0.3, dt = (sc.at('forgets') - t) / 4.2;
  const settledY = 50;
  const hs = ['01', '12', '23'].map(k => hl(M1, k));
  steps.forEach(([chip, set_], i) => {
    const c = H('div', 'chip', chip, hp, { left: '0', top: '50px' });
    gsap.set(c, { autoAlpha: 0 });
    to(c, { autoAlpha: 1, duration: 0.3 }, t + i * dt - 0.3);
    tl.fromTo(c, { x: -40 }, { x: 0, duration: 0.4, ease: 'expo.out', immediateRender: false }, t + i * dt - 0.3);
    to(c, { x: 430, y: settledY + i * 70 - 50, duration: 0.6, ease: 'power3.inOut' }, t + i * dt + 0.2);
    to(c, { text: set_, duration: 0 }, t + i * dt + 0.8);
    if (i < 3) to(hs[i], { drawSVG: '100%', duration: dt * 0.8, ease: 'power1.inOut' }, t + i * dt + 0.4);
  });
  const c7 = H('div', 'chip', extra[0], hp, { left: '0', top: '120px', color: COL.grey });
  gsap.set(c7, { autoAlpha: 0 });
  to(c7, { autoAlpha: 1, duration: 0.3 }, t + 1 * dt + 0.3);
  to(c7, { y: -70, duration: 0.4 }, t + 3 * dt + 0.5);
  to(c7, { textDecoration: 'line-through', duration: 0 }, t + 4 * dt);
  const bad = mapStamp('2 STOPS > k', COL.red, 1180, 640, -9, 34);
  stampIn(bad, sc.at('forgets'));
  // the state needs a third field
  const stc = H('div', 'chip', '(cost, city)', UI, { left: '1060px', top: '640px', height: '84px', fontSize: '40px', padding: '0 30px' });
  gsap.set(stc, { autoAlpha: 0 });
  to(stc, { autoAlpha: 1, duration: 0.4 }, sc.at('The stop count'));
  to(stc, { text: '(cost, city, <span style="color:#E4572E">stops</span>)', duration: 0 }, sc.at('part of the state'));
  tl.fromTo(stc, { scale: 1.15 }, { scale: 1, duration: 0.5, ease: 'back.out(2)', immediateRender: false }, sc.at('part of the state'));
  const e = sc.end;
  to([hp, stc, bad, ...hs], { autoAlpha: 0, duration: 0.4 }, e - 0.1);
}

// ---- leg 4: approaches board ----
legCard(4, SC.leg4);
const night = H('div', '', '', UI, { position: 'absolute', inset: '0', background: COL.ink });
gsap.set(night, { autoAlpha: 0 });
UI.insertBefore(night, UI.firstChild);
to(night, { autoAlpha: 1, duration: 0.6 }, SC.leg4.t0 + 0.6);
const ab = H('div', '', '', UI); ab.id = 'ab';
const abH = H('div', 'h caps', '<span>#</span><span>Approach</span><span>Time</span><span>Space</span><span>Key idea</span>', ab);
const APS = [
  ['Brute-force DFS', 'O(n<sup>k+1</sup>)', 'O(k)', 'try every route'],
  ['DFS + memo', 'O(k·E)', 'O(n·k)', 'cache (city, flights left)'],
  ['BFS by levels', 'O(k·E)', 'O(n + E)', 'one level = one more flight'],
  ['Dijkstra + stops', 'O(E·k·log Ek)', 'O(n·k)', 'stops join the state'],
  ['Bellman-Ford, k+1 rounds', 'O(k·E)', 'O(n)', 'copy the row each round'],
];
const AROWS = APS.map((a, i) => {
  const r = H('div', 'arow', '', ab);
  const n = H('div', 'n', '0' + (i + 1), r);
  const nm = H('div', 'nm', '', r);
  const tm = H('div', 'cx', a[1], r);
  const sp = H('div', 'cx', a[2], r);
  const idea = H('div', 'idea', '', r);
  gsap.set(r, { autoAlpha: 0, rotationX: -70, transformOrigin: '50% 0%' });
  gsap.set([tm, sp], { autoAlpha: 0, y: 20 });
  return { r, nm, tm, sp, idea, a };
});
gsap.set(ab, { autoAlpha: 0 });
const abPlane = H('div', '', `<svg viewBox="-36 -28 72 56" width="56" height="44"><path d="M34,0 L-30,-25 L-14,0 Z" fill="${COL.coral}" stroke="${COL.card}" stroke-width="3"/><path d="M34,0 L-14,0 L-30,25 Z" fill="${COL.coralD}" stroke="${COL.card}" stroke-width="3"/></svg>`, UI, { position: 'absolute', left: '22px', top: '0' });
gsap.set(abPlane, { autoAlpha: 0 });
const pick = H('div', 'stamp ok', 'interview pick', UI, { left: '1420px', top: '832px', background: COL.card, fontSize: '34px' });
gsap.set(pick, { autoAlpha: 0, rotation: -7 });
['ap1', 'ap2', 'ap3', 'ap4', 'ap5'].forEach((id, i) => {
  const sc = SC[id], r = AROWS[i];
  const t = sc.t0 + 0.05;
  if (i === 0) { to(ab, { autoAlpha: 1, duration: 0.3 }, t - 0.2); }
  to(r.r, { autoAlpha: 1, rotationX: 0, duration: 0.7, ease: 'back.out(1.6)' }, t);
  to(r.nm, { scrambleText: { text: r.a[0], chars: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', speed: 0.7 }, duration: 0.9, ease: 'none' }, t + 0.15);
  const tTime = sc.at(' time') - 0.9;
  to(r.tm, { autoAlpha: 1, y: 0, duration: 0.45, ease: 'back.out(2)' }, tTime);
  to(r.sp, { autoAlpha: 1, y: 0, duration: 0.45, ease: 'back.out(2)' }, sc.at('space') - 0.5);
  to(r.idea, { scrambleText: { text: r.a[3], chars: 'lowerCase', speed: 0.7 }, duration: 0.9, ease: 'none' }, t + 0.5);
  const y = 130 + 46 + 12 + i * 130 + 59 - 22;
  if (i === 0) set(abPlane, { autoAlpha: 1, y }, t + 0.3);
  else to(abPlane, { y, duration: 0.7, ease: 'power3.inOut' }, t);
  if (i > 0) to(AROWS[i - 1].r, { opacity: 0.55, duration: 0.5 }, t);
});
{
  const sc = SC.ap5;
  to(AROWS[4].r, { backgroundColor: COL.coral, duration: 0.5 }, sc.at('two arrays'));
  to(AROWS[4].r.querySelectorAll('.cx'), { color: '#fff', duration: 0.5 }, sc.at('two arrays'));
  to(AROWS.slice(0, 4).map(r => r.r), { opacity: 0.4, duration: 0.5 }, sc.at('two arrays'));
  tl.fromTo(pick, { autoAlpha: 0, scale: 2.6 }, { autoAlpha: 1, scale: 1, duration: 0.45, ease: 'back.out(1.4)' }, sc.at('interview pick'));
  const e = sc.end;
  to([ab, abPlane, pick], { autoAlpha: 0, duration: 0.4 }, e - 0.1);
}

// ---- leg 5: code + dry run ----
legCard(5, SC.leg5);
to(night, { autoAlpha: 0, duration: 0.6 }, SC.leg5.t0 + 0.7);
set(world, { x: CAM.l5.tx, y: CAM.l5.ty, scale: CAM.l5.s }, SC.leg5.t0 + 0.5);
// hide the intuition-only glows; keep the map clean
const CODE = [
  '<span class="ty">int</span> <span class="fn">findCheapestPrice</span>(<span class="ty">int</span> n, <span class="ty">vector</span>&lt;<span class="ty">vector</span>&lt;<span class="ty">int</span>&gt;&gt;&amp; flights,',
  '                      <span class="ty">int</span> src, <span class="ty">int</span> dst, <span class="ty">int</span> k) {',
  '    <span class="kw">const</span> <span class="ty">int</span> INF = <span class="nu">1e9</span>;',
  '    <span class="ty">vector</span>&lt;<span class="ty">int</span>&gt; dist(n, INF);',
  '    dist[src] = <span class="nu">0</span>;',
  '    <span class="kw">for</span> (<span class="ty">int</span> round = <span class="nu">0</span>; round &lt;= k; ++round) {',
  '        <span class="ty">vector</span>&lt;<span class="ty">int</span>&gt; next = dist;   <span class="cm">// read old, write new</span>',
  '        <span class="kw">for</span> (<span class="kw">auto</span>&amp; f : flights) {',
  '            <span class="ty">int</span> u = f[<span class="nu">0</span>], v = f[<span class="nu">1</span>], w = f[<span class="nu">2</span>];',
  '            <span class="kw">if</span> (dist[u] != INF &amp;&amp; dist[u] + w &lt; next[v])',
  '                next[v] = dist[u] + w;',
  '        }',
  '        dist = next;',
  '    }',
  '    <span class="kw">return</span> dist[dst] == INF ? <span class="nu">-1</span> : dist[dst];',
  '}',
];
const codeCard = H('div', 'card', '', UI); codeCard.id = 'code';
const codeBar = H('div', 'bar', '', codeCard);
const CL = CODE.map((l, i) => { const d = H('div', 'cl', `<span class="no">${i + 1}</span>${l}`, codeCard); gsap.set(d, { clipPath: 'inset(0 100% 0 0)' }); return d; });
gsap.set(codeCard, { autoAlpha: 0, x: -80 });
gsap.set(codeBar, { autoAlpha: 0, top: 26 });
const barTo = (line, t, span = 1) => { to(codeBar, { autoAlpha: 1, top: 26 + (line - 1) * 42, height: span * 42, duration: 0.35, ease: 'power3.inOut' }, t); };
const reveal = (from, toL, t, step = 0.12) => { for (let i = from; i <= toL; i++) to(CL[i - 1], { clipPath: 'inset(0 0% 0 0)', duration: 0.45, ease: 'power2.out' }, t + (i - from) * step); };
const DR = priceBoard(1080, 560, [['dist', 'read', ['∞', '∞', '∞', '∞']], ['next', 'write', ['∞', '∞', '∞', '∞']]]);
DR.pb.style.transform = 'scale(.92)'; DR.pb.style.transformOrigin = '0 0';
gsap.set(DR.pb, { autoAlpha: 0 });
gsap.set(DR.rows[1].row, { autoAlpha: 0 });
const evalPill = pill('', 1090, 860, 'pill mono');
const rChip = pill('round 0 of k = 1', 1500, 500, 'pill dark');
{
  const sc = SC.c1;
  to(codeCard, { autoAlpha: 1, x: 0, duration: 0.8, ease: 'expo.out' }, sc.t0 - 0.4);
  reveal(1, 5, sc.t0);
  barTo(1, sc.t0 + 0.3, 2);
  to(DR.pb, { autoAlpha: 1, duration: 0.4 }, sc.at('Start every') - 0.3);
  barTo(4, sc.at('Start every'));
  barTo(5, sc.at('and the source'));
  flipCell(DR.rows[0].cells[0], sc.at('at zero'), '0');
}
{
  const sc = SC.c2;
  reveal(6, 7, sc.t0);
  barTo(6, sc.at('Run'));
  to(rChip, { autoAlpha: 1, duration: 0.4 }, sc.at('Run') + 0.3);
  barTo(7, sc.at('copying'));
  set(DR.rows[1].row, { autoAlpha: 1, y: -98 }, sc.at('copying'));
  to(DR.rows[1].row, { y: 0, duration: 0.7, ease: 'expo.out' }, sc.at('copying'));
  flipCell(DR.rows[1].cells[0], sc.at('copying') + 0.3, '0', null);
}
{
  const sc = SC.c3;
  reveal(8, 13, sc.t0, 0.1);
  reveal(14, 16, sc.t0 + 0.8, 0.1);
  barTo(8, sc.at('For every'));
  barTo(10, sc.at('if u'));
  barTo(11, sc.at('update next'));
  barTo(13, sc.at('After the loop'));
}
// one flight of the dry run: glow it, say the check, write the result
function relax(t, k, txt, ok, cellIdx, val, d = 1.0) {
  barTo(10, t);
  glowEdge(M1, k, t, d * 0.8, ok ? COL.teal : COL.grey);
  to(evalPill, { autoAlpha: 1, text: txt, duration: 0 }, t);
  to(evalPill, { borderColor: ok ? COL.teal : COL.ink, color: ok ? COL.teal : COL.grey, duration: 0 }, t);
  if (ok) { barTo(11, t + 0.45); flipCell(DR.rows[1].cells[cellIdx], t + 0.5, val, COL.teal); }
}
function copyBack(t, vals) {
  barTo(13, t);
  vals.forEach((v, i) => flipCell(DR.rows[0].cells[i], t + 0.15 + i * 0.07, v, COL.mustard));
}
{
  const sc = SC.r0;
  barTo(6, sc.t0 + 0.1);
  to(rChip, { text: 'round 0 of k = 1', duration: 0 }, sc.t0);
  relax(sc.at('Only zero'), '01', '0→1: 0 + 100 = 100 < ∞  ✓', true, 1, '100', 1.2);
  const te = sc.at('Every other');
  relax(te, '12', '1→2: dist[1] = ∞  skip', false);
  relax(te + 0.7, '20', '2→0: dist[2] = ∞  skip', false);
  relax(te + 1.4, '13', '1→3: dist[1] = ∞  skip', false);
  relax(te + 2.1, '23', '2→3: dist[2] = ∞  skip', false);
  copyBack(sc.end - 0.9, ['0', '100', '∞', '∞']);
}
{
  const sc = SC.r1;
  to(rChip, { text: 'round 1 of k = 1', duration: 0 }, sc.t0);
  tl.fromTo(rChip, { scale: 1.2 }, { scale: 1, duration: 0.4, ease: 'back.out(2)', immediateRender: false }, sc.t0);
  barTo(7, sc.t0 + 0.1);
  relax(sc.at("Zero to one"), '01', "0→1: 0 + 100 = 100, not < 100", false);
  relax(sc.at('One to two'), '12', '1→2: 100 + 100 = 200 < ∞  ✓', true, 2, '200');
  relax(sc.at('Two to zero'), '20', '2→0: dist[2] = ∞  skip', false);
  relax(sc.at('One to three'), '13', '1→3: 100 + 600 = 700 < ∞  ✓', true, 3, '700');
  const tt = sc.at('Two to three');
  relax(tt, '23', '2→3: dist[2] is still ∞ (old row)  skip', false);
  ringAt(elBox(DR.rows[0].cells[2]), sc.at('because'), 2.0, COL.red);
  copyBack(sc.end - 0.9, ['0', '100', '200', '700']);
}
{
  const sc = SC.ret;
  to(evalPill, { autoAlpha: 0, duration: 0.3 }, sc.t0);
  barTo(15, sc.t0 + 0.3);
  ringAt(elBox(DR.rows[0].cells[3]), sc.at('dist of three'), 2.4, COL.teal);
  const ans = pill('return 700', 1500, 860, 'pill teal mono');
  tl.fromTo(ans, { autoAlpha: 0, scale: 0.5 }, { autoAlpha: 1, scale: 1, duration: 0.5, ease: 'back.out(2)' }, sc.at('so return'));
  const m1 = pill('∞ → return −1', 1090, 860, 'pill mono');
  to(m1, { autoAlpha: 1, duration: 0.4 }, sc.at('Had it'));
  to([ans, m1], { autoAlpha: 0, duration: 0.3 }, sc.end - 0.2);
}
{
  const sc = SC.outro;
  to([codeCard, DR.pb, rChip], { autoAlpha: 0, duration: 0.5 }, sc.t0);
  cam(sc.t0 + 0.1, CAM.end, 1.6);
  const hs = ['01', '13'].map(k => hl(M1, k, COL.coral, 11));
  fly(sc.t0 + 1.2, M1, ['01', '13'], 1.4, { hl: hs });
  const lab7 = priceLabel('700', 1380, 436, '#BFE3DE');
  to(lab7, { autoAlpha: 1, scale: 1, duration: 0.45, ease: 'back.out(2)' }, sc.t0 + 4.0);
  const endCard = H('div', 'card', '', UI, { left: '1300px', top: '230px', width: '560px', padding: '40px 44px' });
  H('div', 'caps', 'Bellman-Ford · k + 1 rounds', endCard, { color: COL.coral });
  H('div', 'serif', '700', endCard, { fontWeight: 700, fontSize: '150px', lineHeight: '1', marginTop: '10px' });
  H('div', '', 'cheapest price with ≤ 1 stop', endCard, { fontSize: '24px', fontWeight: 600, color: COL.ink2 });
  H('div', 'rule', '', endCard, { height: '2px', background: COL.ink, opacity: 0.2, margin: '26px 0' });
  H('div', 'mono', 'O(k·E) time', endCard, { fontSize: '30px', fontWeight: 700 });
  H('div', 'mono', 'O(n) space', endCard, { fontSize: '30px', fontWeight: 700, marginTop: '6px' });
  H('div', '', 'copy the row every round', endCard, { fontSize: '24px', fontWeight: 600, color: COL.teal, marginTop: '18px' });
  tl.fromTo(endCard, { autoAlpha: 0, x: 80 }, { autoAlpha: 1, x: 0, duration: 0.9, ease: 'expo.out' }, sc.at('k plus one') + 0.6);
  tl.fromTo(endCard.children, { autoAlpha: 0, y: 20 }, { autoAlpha: 1, y: 0, duration: 0.5, stagger: 0.12, ease: 'expo.out' }, sc.at('k plus one') + 0.8);
}

UI.appendChild(hud); UI.appendChild(cap);

// ---------- seeking API for the renderer ----------
tl.set({}, {}, TOTAL);
window.DURATION = TOTAL;
window.SCENES = SCRIPT.map(s => ({ id: s.id, start: +SC[s.id].t0.toFixed(3), dur: +SC[s.id].dur.toFixed(3), voiceAt: +(SC[s.id].t0 + VO).toFixed(3), voiceEnd: +SC[s.id].vEnd.toFixed(3), chapter: s.ch, text: s.say || s.cap, caption: s.cap }));
window.seek = (t) => { tl.time(t, false); ambient(t); };
window.seek(0);
document.fonts.ready.then(() => { window.READY = true; });  // the renderer starts capturing at READY
