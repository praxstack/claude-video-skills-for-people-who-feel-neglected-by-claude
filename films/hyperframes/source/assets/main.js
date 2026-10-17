/* LC 787 explainer: one deterministic GSAP timeline, keyed to the voiced script (timing.js). */
gsap.registerPlugin(DrawSVGPlugin, MotionPathPlugin, SplitText);

const TM = window.TIMING;
const L = (id) => TM.lines[id].start, LE = (id) => TM.lines[id].end, LD = (id) => LE(id) - L(id);
const S = (id) => TM.scenes[id].start, SE = (id) => TM.scenes[id].end;
const NS = "http://www.w3.org/2000/svg";
const C = { bg: "#090b0f", panel: "#10141b", panel2: "#151a23", line: "#262e3b", line2: "#3a4456", ink: "#edeff3",
  mute: "#8b94a5", dim: "#5a6375", amber: "#ffb547", teal: "#34e0a1", coral: "#ff6b5e", blue: "#7cb2ff" };
const tl = gsap.timeline({ paused: true });
const HTML = document.getElementById("html");
const OVER = document.getElementById("overlay");
const MAP = document.getElementById("map");
const WORLD = document.getElementById("world");
const STAGE = document.getElementById("stage");

// ---------- small DOM helpers ----------
function sv(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function H(tag, cls, parent, css, html) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (css) for (const k in css) e.style[k] = typeof css[k] === "number" && !/opacity|zIndex|fontWeight/.test(k) ? css[k] + "px" : css[k];
  if (html != null) e.innerHTML = html;
  (parent || HTML).appendChild(e);
  return e;
}
function stext(parent, x, y, str, attrs) {
  const t = sv("text", Object.assign({ x, y, "text-anchor": "middle", "dominant-baseline": "central" }, attrs || {}), parent);
  t.textContent = str;
  return t;
}
const ZERO = { x: 0, y: 0, xPercent: 0, yPercent: 0, rotation: 0, scale: 1, scaleX: 1, scaleY: 1, filter: "blur(0px)" };
function restOf(from) { const o = {}; for (const k in from) o[k] = ZERO[k]; return o; }

// "in" moves use fromTo with immediateRender:false; "out" moves use to(). Initial hidden state is set at build.
function hide(e) { gsap.set(e, { opacity: 0 }); return e; }
function fin(e, t, d = 0.55, from = { y: 24 }, ease = "power3.out") {
  tl.fromTo(e, Object.assign({ opacity: 0 }, from), Object.assign({ opacity: 1, duration: d, ease, immediateRender: false }, restOf(from)), t);
}
function fout(e, t, d = 0.35, to = {}, ease = "power2.in") {
  tl.to(e, Object.assign({ opacity: 0, duration: d, ease }, to), t);
}
function pop(e, t, d = 0.5, s0 = 0.4) {
  tl.fromTo(e, { opacity: 0, scale: s0, transformOrigin: "50% 50%" },
    { opacity: 1, scale: 1, duration: d, ease: "back.out(2.2)", immediateRender: false }, t);
}
function pulse(e, t, s = 1.18, d = 0.5) {
  tl.to(e, { scale: s, transformOrigin: "50% 50%", duration: d * 0.4, ease: "power2.out" }, t);
  tl.to(e, { scale: 1, duration: d * 0.6, ease: "power2.inOut" }, t + d * 0.4);
}
// typewriter via clip-path
function typeIn(e, t, n, cps = 38) {
  const d = Math.max(0.35, n / cps);
  tl.fromTo(e, { clipPath: "inset(0% 100% 0% 0%)", opacity: 1 },
    { clipPath: "inset(0% 0% 0% 0%)", opacity: 1, duration: d, ease: `steps(${Math.max(4, n)})`, immediateRender: false }, t);
  return d;
}

// ---------- background, chrome, stage drift ----------
tl.to("#glowA", { x: 900, y: 420, duration: TM.total, ease: "sine.inOut" }, 0);
tl.to("#glowB", { x: -760, y: -260, duration: TM.total, ease: "sine.inOut" }, 0);
tl.fromTo("#progressBar", { scaleX: 0 }, { scaleX: 1, duration: TM.total, ease: "none" }, 0);

const CHAPTERS = [
  { id: "c1", n: "01", name: "Problem", title: "The problem", sub: "Decode the input, the output and every example" },
  { id: "c2", n: "02", name: "Brute force", title: "Brute force", sub: "Try every route, and see why it explodes" },
  { id: "c3", n: "03", name: "Intuition", title: "Intuition", sub: "Four questions that build the algorithm" },
  { id: "c4", n: "04", name: "Approaches", title: "Every approach", sub: "Time, space, and how each one improves" },
  { id: "c5", n: "05", name: "Code", title: "C++ & dry run", sub: "Bellman-Ford, k + 1 rounds, traced by hand" },
];
const chWrap = document.getElementById("chapters");
const ticks = CHAPTERS.map((c) => {
  const e = H("div", "ch", chWrap, null, `<span>${c.n}</span><b>${c.name}</b>`);
  return e;
});
CHAPTERS.forEach((c, i) => {
  tl.to(ticks[i], { color: C.amber, duration: 0.4 }, S(c.id) + 0.2);
  if (i > 0) tl.to(ticks[i - 1], { color: C.mute, duration: 0.4 }, S(c.id) + 0.2);
});
// slow push-in on content between chapter cards; reset while a card covers the frame
{
  const edges = [0, ...CHAPTERS.map((c) => SE(c.id))];
  const ends = [...CHAPTERS.map((c) => S(c.id)), TM.total];
  edges.forEach((s, i) => {
    if (i > 0) tl.set(STAGE, { scale: 1 }, S(CHAPTERS[i - 1].id) + 0.45);
    tl.to(STAGE, { scale: 1.022, duration: Math.max(1, ends[i] - s), ease: "none" }, s);
  });
}

// ---------- chapter cards (foreground fly-through) ----------
const CARD = document.getElementById("card");
CARD.innerHTML = "";
const scrim = H("div", "scrim", CARD);
CHAPTERS.forEach((c) => {
  const s = S(c.id), e = SE(c.id);
  const inner = H("div", "cardInner", CARD);
  const kick = H("div", "kicker mono", inner, null, `PART ${c.n} / 05`);
  const num = H("div", "num", inner, null, c.n);
  const ti = H("div", "title", inner, null, c.title);
  const sub = H("div", "sub", inner, null, c.sub);
  const chars = new SplitText(ti, { type: "chars", charsClass: "char" }).chars;
  gsap.set(chars, { opacity: 0 });
  hide(kick); hide(num); hide(sub);
  tl.to(scrim, { opacity: 1, duration: 0.32, ease: "power2.out" }, s);
  tl.set(inner, { opacity: 1 }, s + 0.05);
  fin(num, s + 0.12, 0.8, { x: -90 }, "expo.out");
  fin(kick, s + 0.2, 0.5, { y: 12 });
  tl.fromTo(chars, { opacity: 0, yPercent: 70, rotation: 6 },
    { opacity: 1, yPercent: 0, rotation: 0, stagger: 0.024, duration: 0.6, ease: "power3.out", immediateRender: false }, s + 0.22);
  fin(sub, s + 0.6, 0.5, { y: 14 });
  const ft = e - 0.62;
  tl.to(inner, { scale: 1.04, x: 14, duration: Math.max(0.3, ft - (s + 0.3)), ease: "none" }, s + 0.3);
  tl.to(inner, { scale: 2.9, opacity: 0, filter: "blur(16px)", duration: 0.62, ease: "power2.in" }, ft);
  tl.to(scrim, { opacity: 0, duration: 0.5, ease: "power1.in" }, ft + 0.1);
});

// ---------- captions ----------
const CAPS = document.getElementById("captions");
{
  const ids = Object.keys(TM.lines);
  function split(cap) {
    if (cap.length <= 76) return [cap];
    const mid = cap.length / 2;
    let best = -1, bd = 1e9;
    const re = /[.:;,?] |… /g;
    let m;
    while ((m = re.exec(cap))) { const i = m.index + 1; const dd = Math.abs(i - mid); if (dd < bd) { bd = dd; best = i; } }
    if (best < 0 || bd > cap.length * 0.28) {
      best = -1; bd = 1e9;
      for (let i = 0; i < cap.length; i++) if (cap[i] === " " && Math.abs(i - mid) < bd) { bd = Math.abs(i - mid); best = i; }
    }
    return [cap.slice(0, best).trim(), cap.slice(best).trim()];
  }
  const all = [];
  ids.forEach((id, k) => {
    const ln = TM.lines[id];
    const parts = split(ln.cap);
    const tot = parts.reduce((a, p) => a + p.length, 0);
    let t = ln.start;
    parts.forEach((p, j) => {
      const d = (ln.end - ln.start) * (p.length / tot);
      all.push({ text: p, start: t, end: j === parts.length - 1 ? ln.end + (ln.pause || 0) : t + d });
      t += d;
    });
  });
  all.forEach((c, i) => {
    const e = H("div", "cap", CAPS, null, c.text.replace(/\b(k \+ 1|k = [01]|700|400|200|500|-1)\b/g, "<em>$1</em>"));
    gsap.set(e, { xPercent: -50 });
    const next = all[i + 1];
    let off = next && next.start - c.end < 1.0 ? next.start - 0.04 : c.end + 0.45;
    tl.fromTo(e, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.16, ease: "power2.out", immediateRender: false }, c.start - 0.04);
    tl.to(e, { opacity: 0, duration: 0.12, ease: "power1.in" }, off);
  });
}

// =====================================================================
// THE MAP (persistent actor). World coordinates; the camera moves #world.
// =====================================================================
const defs = sv("defs", {}, MAP);
const blur = sv("filter", { id: "blur8", filterUnits: "userSpaceOnUse", x: -400, y: -400, width: 4400, height: 1900 }, defs);
sv("feGaussianBlur", { stdDeviation: 7 }, blur);
const defs2 = sv("defs", {}, OVER);
const blur2 = sv("filter", { id: "blurO", filterUnits: "userSpaceOnUse", x: -200, y: -200, width: 2400, height: 1500 }, defs2);
sv("feGaussianBlur", { stdDeviation: 7 }, blur2);

const gEdges = sv("g", {}, MAP), gRoutes = sv("g", {}, MAP), gChips = sv("g", {}, MAP),
  gNodes = sv("g", {}, MAP), gBadges = sv("g", {}, MAP), gPlanes = sv("g", {}, MAP);
const oEdges = sv("g", {}, OVER), oRoutes = sv("g", {}, OVER), oNodes = sv("g", {}, OVER), oPlanes = sv("g", {}, OVER);

function mkNode(parent, label, x, y, r = 44) {
  const g = sv("g", { transform: `translate(${x},${y})` }, parent);
  const b = sv("g", {}, g);
  const halo = sv("circle", { r: r + 13, fill: "none", stroke: C.amber, "stroke-width": 2.5, opacity: 0 }, b);
  const c = sv("circle", { r, fill: "#121720", stroke: C.line2, "stroke-width": 2.5 }, b);
  const t = stext(b, 0, 1, label, { "font-size": Math.round(r * 0.74), "font-weight": 600, fill: C.ink });
  return { g, b, halo, c, t, x, y, r };
}
function mkEdge(parents, a, b, price, opt = {}) {
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy), ux = dx / len, uy = dy / len;
  const x1 = a.x + ux * (a.r + 8), y1 = a.y + uy * (a.r + 8), x2 = b.x - ux * (b.r + 16), y2 = b.y - uy * (b.r + 16);
  const p = sv("path", { d: `M${x1},${y1} L${x2},${y2}`, stroke: C.line2, "stroke-width": opt.w || 3, fill: "none", "stroke-linecap": "round" }, parents.e);
  const flow = sv("path", { d: `M${x1},${y1} L${x2},${y2}`, stroke: "#c9d3e6", "stroke-width": 2.2, fill: "none", "stroke-linecap": "round",
    "stroke-dasharray": "1.5 15", opacity: 0 }, parents.e);
  FLOWS.push(flow);
  const ah = sv("path", { d: "M2,0 L-15,-8 L-15,8 Z", fill: C.line2,
    transform: `translate(${x2 + ux * 6},${y2 + uy * 6}) rotate(${(Math.atan2(dy, dx) * 180) / Math.PI})` }, parents.e);
  const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
  const cg = sv("g", { transform: `translate(${mx},${my})` }, parents.c);
  const ci = sv("g", {}, cg);
  const fs = opt.fs || 22;
  const w = String(price).length * fs * 0.6 + 30;
  const rect = sv("rect", { x: -w / 2, y: -fs * 0.86, width: w, height: fs * 1.72, rx: fs * 0.86, fill: "#141922", stroke: C.line2, "stroke-width": 1.5 }, ci);
  const tx = stext(ci, 0, 1, String(price), { "font-size": fs, fill: "#c9ced6", class: "mono" });
  return { p, ah, flow, chip: ci, rect, tx, mx, my, a, b, price, d: `M${a.x},${a.y} L${b.x},${b.y}` };
}
function mkBadge(parent, n, text, color, dy = -80, ink = "#140e04") {
  const g = sv("g", { transform: `translate(${n.x},${n.y + dy})` }, parent);
  const i = sv("g", { opacity: 0 }, g);
  const w = text.length * 11.4 + 30;
  sv("rect", { x: -w / 2, y: -17, width: w, height: 34, rx: 9, fill: color }, i);
  stext(i, 0, 1, text, { "font-size": 19, "font-weight": 700, fill: ink, class: "mono", "letter-spacing": 1.2 });
  return i;
}
const FLOWS = [];
const PLANE_D = "M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5z";
function mkRoute(parent, pts, color, width = 7) {
  const d = "M" + pts.map((n) => `${n.x},${n.y}`).join(" L");
  const glow = sv("path", { d, stroke: color, "stroke-width": width + 12, fill: "none", opacity: 0.45, "stroke-linecap": "round", "stroke-linejoin": "round",
    filter: parent.ownerSVGElement === OVER || parent === OVER ? "url(#blurO)" : "url(#blur8)" }, parent);
  const p = sv("path", { d, stroke: color, "stroke-width": width, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, parent);
  gsap.set([p, glow], { drawSVG: "0%" });
  return { p, glow, d, color, parent };
}
function fly(planesParent, d, t, dur, color, ease = "power2.inOut", size = 1.6) {
  const g = sv("g", { opacity: 0 }, planesParent);
  const sh = sv("circle", { r: 22, fill: color, opacity: 0.35, filter: planesParent.ownerSVGElement === OVER ? "url(#blurO)" : "url(#blur8)" }, g);
  const inner = sv("g", { transform: `rotate(90) translate(${-12 * size},${-12 * size}) scale(${size})` }, g);
  sv("path", { d: PLANE_D, fill: color }, inner);
  const path = sv("path", { d, fill: "none", stroke: "none" }, planesParent);
  tl.set(g, { opacity: 1 }, t);
  tl.to(g, { motionPath: { path, align: path, alignOrigin: [0.5, 0.5], autoRotate: true }, duration: dur, ease }, t);
  tl.to(g, { opacity: 0, duration: 0.25 }, t + dur - 0.05);
}
function drawRoute(r, t, dur, o = {}) {
  tl.fromTo([r.p, r.glow], { drawSVG: "0%" }, { drawSVG: "100%", duration: dur, ease: o.ease || "power2.inOut", immediateRender: false }, t);
  if (o.plane !== false) fly(o.planes || (r.parent.ownerSVGElement === OVER ? oPlanes : gPlanes), r.d, t, dur, r.color, o.ease || "power2.inOut", o.size || 1.6);
}
function clearRoute(r, t, d = 0.4) { tl.to([r.p, r.glow], { opacity: 0, duration: d }, t); }

// --- Example 1 map ---
const N = [[420, 560], [820, 330], [820, 790], [1220, 560]].map((p, i) => mkNode(gNodes, String(i), p[0], p[1]));
const F1 = [[0, 1, 100], [1, 2, 100], [2, 0, 100], [1, 3, 600], [2, 3, 200]];
const E = F1.map(([u, v, w]) => mkEdge({ e: gEdges, c: gChips }, N[u], N[v], w));
const eOf = (u, v) => E[F1.findIndex((f) => f[0] === u && f[1] === v)];
const bStart = mkBadge(gBadges, N[0], "START · src", C.amber, -82);
const bDest = mkBadge(gBadges, N[3], "DEST · dst", C.ink, -82);
const bStop1 = mkBadge(gBadges, N[1], "STOP", C.coral, -82);
const bStop2 = mkBadge(gBadges, N[2], "STOP", C.coral, 82);
// --- Example 2 map, to the right on the same canvas ---
const N2 = [[2300, 720], [2700, 420], [3100, 720]].map((p, i) => mkNode(gNodes, String(i), p[0], p[1]));
const F2 = [[0, 1, 100], [1, 2, 100], [0, 2, 500]];
const E2 = F2.map(([u, v, w]) => mkEdge({ e: gEdges, c: gChips }, N2[u], N2[v], w));
const b2Start = mkBadge(gBadges, N2[0], "START", C.amber, -82);
const b2Dest = mkBadge(gBadges, N2[2], "DEST", C.ink, -82);

function hideEdges(list, t) {
  list.forEach((e) => {
    if (t == null) { gsap.set(e.p, { drawSVG: "0%" }); gsap.set([e.ah, e.chip, e.flow], { opacity: 0 }); }
    else { tl.set(e.p, { drawSVG: "0%" }, t); tl.set([e.ah, e.chip, e.flow], { opacity: 0 }, t); }
  });
}
function drawEdge(e, t, d = 0.7) {
  tl.fromTo(e.p, { drawSVG: "0%" }, { drawSVG: "100%", duration: d, ease: "power2.inOut", immediateRender: false }, t);
  tl.fromTo(e.ah, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, t + d - 0.12);
  tl.fromTo(e.flow, { opacity: 0 }, { opacity: 0.55, duration: 0.6, immediateRender: false }, t + d);
}
function edgeFlash(e, t, color, d = 0.9) { // a bright pulse travelling along one edge
  const r = mkRoute(gRoutes, [e.a, e.b], color, 6);
  tl.fromTo([r.p, r.glow], { drawSVG: "0% 0%" }, { drawSVG: "0% 100%", duration: d * 0.55, ease: "power2.out", immediateRender: false }, t);
  tl.to([r.p, r.glow], { drawSVG: "100% 100%", duration: d * 0.45, ease: "power2.in" }, t + d * 0.55);
  return r;
}
function chipColor(e, t, color, d = 0.3) {
  tl.to(e.rect, { attr: { stroke: color }, duration: d }, t);
  tl.to(e.tx, { attr: { fill: color }, duration: d }, t);
}
function nodeColor(n, t, color, d = 0.3) { tl.to(n.c, { attr: { stroke: color }, duration: d }, t); }

// Camera presets: world point (cx,cy) lands on screen (sx,sy) at scale s.
const CAM = {
  hook0: { cx: 820, cy: 560, s: 1.1, sx: 960, sy: 590 },
  hook1: { cx: 820, cy: 560, s: 1.0, sx: 960, sy: 590 },
  title: { cx: 820, cy: 560, s: 0.9, sx: 960, sy: 560 },
  pin: { cx: 820, cy: 560, s: 1.0, sx: 960, sy: 668 },
  pex: { cx: 820, cy: 560, s: 0.85, sx: 610, sy: 600 },
  pex2: { cx: 2700, cy: 570, s: 1.0, sx: 760, sy: 600 },
  brute: { cx: 820, cy: 560, s: 0.36, sx: 300, sy: 300 },
  q: { cx: 820, cy: 560, s: 0.6, sx: 470, sy: 650 },
  dij: { cx: 820, cy: 560, s: 0.72, sx: 1260, sy: 620 },
  code: { cx: 820, cy: 560, s: 0.42, sx: 1515, sy: 300 },
  outro: { cx: 820, cy: 560, s: 1.02, sx: 960, sy: 560 },
};
const camV = (c) => ({ x: c.sx - c.cx * c.s, y: c.sy - c.cy * c.s, scale: c.s });
const scr = (x, y, c) => [c.sx + (x - c.cx) * c.s, c.sy + (y - c.cy) * c.s];
function cam(t, c, d = 1.2, ease = "power3.inOut") {
  if (d === 0) tl.set(WORLD, camV(c), t);
  else tl.to(WORLD, Object.assign(camV(c), { duration: d, ease }), t);
}
gsap.set(WORLD, camV(CAM.hook0));

// =====================================================================
// HOOK
// =====================================================================
{
  hideEdges(E); hideEdges(E2);
  gsap.set(N2.map((n) => n.g), { opacity: 0 });
  tl.to(WORLD, Object.assign(camV(CAM.hook1), { duration: L("h4"), ease: "sine.inOut" }), 0);
  const kicker = H("div", "lbl", null, { left: 0, width: 1920, top: 150, textAlign: "center", fontSize: 20, color: C.mute }, "4 cities &nbsp;·&nbsp; 5 one-way flights &nbsp;·&nbsp; at most k stops");
  N.forEach((n, i) => pulse(n.b, L("h1") + 0.1 + i * 0.16, 1.16, 0.5));
  N.forEach((n, i) => tl.to(n.c, { attr: { stroke: "#56627a" }, duration: 0.3 }, L("h1") + 0.1 + i * 0.16));
  E.forEach((e, i) => { drawEdge(e, L("h1") + 1.0 + i * 0.13, 0.6); pop(e.chip, L("h1") + 1.35 + i * 0.13, 0.45); });
  pop(bStart, L("h2") + 0.3); pop(bDest, L("h2") + 1.1);
  const r = mkRoute(gRoutes, [N[0], N[1], N[2], N[3]], C.amber);
  drawRoute(r, L("h2") + 0.9, 3.3, { ease: "power1.inOut" });
  pop(bStop1, L("h3") + 0.7); pop(bStop2, L("h3") + 1.0);
  tl.to(kicker, { opacity: 0, duration: 0.3 }, L("h4") - 0.3);
  // title over the dimmed map
  const dimT = L("h4");
  tl.to(WORLD, Object.assign(camV(CAM.title), { duration: 1.6, ease: "power3.inOut" }), dimT);
  tl.to(MAP, { opacity: 0.13, duration: 0.8 }, dimT);
  fout([bStop1, bStop2, bStart, bDest], dimT, 0.4);
  const lab = H("div", "lbl", null, { left: 0, width: 1920, top: 386, textAlign: "center", color: C.amber, fontSize: 22, letterSpacing: "0.3em" }, "LEETCODE 787 · MEDIUM");
  const t1 = H("div", "", null, { left: 0, width: 1920, top: 432, textAlign: "center", fontSize: 128, fontWeight: 800, letterSpacing: "-0.045em", lineHeight: "1.05" }, "Cheapest Flights");
  const t2 = H("div", "", null, { left: 0, width: 1920, top: 566, textAlign: "center", fontSize: 128, fontWeight: 800, letterSpacing: "-0.045em", lineHeight: "1.05" },
    'Within <span style="color:#ffb547">K Stops</span>');
  hide(lab);
  fin(lab, dimT + 0.2, 0.6, { y: 16 });
  [t1, t2].forEach((el, j) => {
    const ch = new SplitText(el, { type: "chars" }).chars;
    gsap.set(ch, { opacity: 0 });
    tl.fromTo(ch, { opacity: 0, yPercent: 60, filter: "blur(10px)" }, { opacity: 1, yPercent: 0, filter: "blur(0px)", stagger: 0.025, duration: 0.7, ease: "power3.out", immediateRender: false }, dimT + 0.35 + j * 0.35);
  });
  // cleared under the chapter card
  const clr = S("c1") + 0.4;
  tl.set([lab, t1, t2], { opacity: 0 }, clr);
  clearRoute(r, clr, 0.01);
  tl.set([bStop1, bStop2, bStart, bDest], { opacity: 0 }, clr);
  hideEdges(E, clr);
  tl.set(MAP, { opacity: 1 }, clr);
  N.forEach((n) => tl.set(n.c, { attr: { stroke: C.line2 } }, clr));
  cam(clr, CAM.pin, 0);
}

// =====================================================================
// PART 1: THE PROBLEM
// =====================================================================
// --- input panel: hand-laid mono tokens (30px JetBrains Mono = 18px per char) ---
const CW = 18, X0 = 375, R1 = 126, R2 = 192;
const inPanel = H("div", "panel", null, { left: 330, top: 104, width: 1260, height: 182 });
const inner = H("div", "", null, { left: 0, top: 0, width: 1920, height: 300 });
hide(inPanel); hide(inner);
function tok(x, y, html, chars) {
  const e = H("div", "tok", inner, { left: x, top: y }, html);
  e._x = x; e._y = y; e._n = chars;
  return e;
}
const tN = tok(X0, R1, '<span class="k">n</span> = 4', 5);
const tSrc = tok(X0 + 15 * CW, R1, '<span class="k">src</span> = 0', 7);
const tDst = tok(X0 + 30 * CW, R1, '<span class="k">dst</span> = 3', 7);
const tK = tok(X0 + 45 * CW, R1, '<span class="k">k</span> = 1', 5);
const tFl = tok(X0, R2, '<span class="k">flights</span> = [', 11);
const triples = F1.map((f, i) => tok(X0 + (11 + i * 11) * CW, R2, `[${f[0]},${f[1]},${f[2]}]`, 9));
F1.forEach((f, i) => { if (i < 4) tok(X0 + (20 + i * 11) * CW, R2, ",", 1); });
tok(X0 + 64 * CW, R2, "]", 1);
function hlBox(tk, color = C.amber) {
  const e = H("div", "hl", null, { left: tk._x - 8, top: tk._y - 2, width: tk._n * CW + 16, height: 48 });
  if (color !== C.amber) { e.style.background = color + "22"; e.style.borderColor = color + "99"; }
  return e;
}
function hlOn(h, t, d = 0.3) { tl.fromTo(h, { opacity: 0, scale: 0.92 }, { opacity: 1, scale: 1, duration: d, ease: "power2.out", immediateRender: false }, t); }
{
  const s = S("p_in");
  // shell first, then its tokens
  fin(inPanel, s + 0.1, 0.6, { y: -30 }, "expo.out");
  tl.set(inner, { opacity: 1 }, s + 0.1);
  const toks = Array.from(inner.children);
  gsap.set(toks, { opacity: 0 });
  tl.fromTo(toks, { opacity: 0, y: 10 }, { opacity: 1, y: 0, stagger: 0.03, duration: 0.4, ease: "power2.out", immediateRender: false }, L("p1") + 0.2);

  // n = 4: the four cities light up in turn, each with an index tag
  const hN = hlBox(tN); hlOn(hN, L("p2"));
  N.forEach((n, i) => { pulse(n.b, L("p2") + 1.1 + i * 0.32, 1.2, 0.55); tl.to(n.c, { attr: { stroke: "#56627a" }, duration: 0.3 }, L("p2") + 1.1 + i * 0.32); });
  const nTag = H("div", "chip", null, { left: 0, top: 0 }, '<span style="color:#ffb547">n = 4</span>&nbsp;cities: 0, 1, 2, 3');
  { const [x, y] = scr(820, 560, CAM.pin); gsap.set(nTag, { left: x, top: y, xPercent: -50, yPercent: -50 }); }
  hide(nTag); pop(nTag, L("p2") + 1.0, 0.5, 0.7); fout(nTag, L("p3") - 0.1, 0.3);
  fout(hN, L("p3"), 0.3);

  // flights: annotate the first triple
  const hF = hlBox(triples[0]); hlOn(hF, L("p3"));
  const ann = H("div", "chip", null, { left: triples[0]._x - 6, top: R2 + 104, color: C.amber, borderColor: "#ffb54788", fontSize: 24, zIndex: 4 },
    '[ <span style="color:#edeff3">from</span>, <span style="color:#edeff3">to</span>, <span style="color:#edeff3">price</span> ]');
  hide(ann);
  fin(ann, L("p3") + 1.2, 0.5, { y: -14 }, "expo.out");
  // the triple lifts off the panel and becomes the edge 0 -> 1
  function launch(i, t, d = 1.1) {
    const tk = triples[i], e = E[i];
    const clone = H("div", "tok", null, { left: tk._x, top: tk._y, color: C.amber, zIndex: 5 }, tk.textContent);
    hide(clone);
    const [tx, ty] = scr(e.mx, e.my, CAM.pin);
    const cx = tk._x + (tk._n * CW) / 2, cy = tk._y + 22;
    tl.set(clone, { opacity: 1 }, t);
    tl.to(tk, { opacity: 0.28, duration: 0.3 }, t);
    tl.to(clone, { x: tx - cx, y: ty - cy, scale: 0.72, duration: d, ease: "power3.inOut" }, t);
    tl.to(clone, { opacity: 0, duration: 0.2 }, t + d - 0.12);
    drawEdge(e, t + d * 0.35, d * 0.7);
    pop(e.chip, t + d - 0.15, 0.4, 0.7);
    pulse(e.a.b, t + d * 0.35, 1.12, 0.45);
    pulse(e.b.b, t + d * 1.0, 1.12, 0.45);
  }
  launch(0, L("p4") + 0.6, 1.3);
  fly(gPlanes, E[0].d, L("p4") + 1.0, 1.1, C.amber);
  fout(ann, L("p5") - 0.2, 0.3); fout(hF, L("p5") - 0.2, 0.3);
  [1, 2, 3, 4].forEach((i, j) => launch(i, L("p5") + 0.1 + j * 0.42, 1.0));

  // src / dst
  const hS = hlBox(tSrc), hD = hlBox(tDst);
  hlOn(hS, L("p6")); pop(bStart, L("p6") + 0.6); tl.to(N[0].halo, { opacity: 1, duration: 0.4 }, L("p6") + 0.6);
  hlOn(hD, L("p6") + 2.3); pop(bDest, L("p6") + 2.8); tl.to(N[3].halo, { attr: { stroke: C.ink }, opacity: 0.9, duration: 0.4 }, L("p6") + 2.8);
  fout([hS, hD], LE("p6") + 0.3, 0.3);
  tl.to(triples, { opacity: 1, duration: 0.4 }, LE("p6") + 0.3);
}

// --- what a stop is ---
{
  const hK = hlBox(tK);
  hlOn(hK, L("p7") + 0.2);
  // a route lands in city 1 between start and end
  const r = mkRoute(gRoutes, [N[0], N[1], N[3]], C.teal);
  drawRoute(r, L("p8") + 0.4, 2.6, { ease: "power1.inOut" });
  const stopB = mkBadge(gBadges, N[1], "STOP = land in between", C.coral, -82);
  pop(stopB, L("p8") + 1.4);
  pulse(N[1].b, L("p8") + 1.4, 1.22, 0.6);
  // equation panel: k = 1 stop -> at most 2 flights
  const eq = H("div", "panel", null, { left: 560, top: 104, width: 800, height: 182 });
  hide(eq);
  H("div", "", eq, { position: "absolute", left: 0, right: 0, top: 30, textAlign: "center", fontSize: 54, fontWeight: 800, letterSpacing: "-0.03em" },
    '<span style="color:#ffb547">k = 1</span> stop <span style="color:#5a6375">→</span> ≤ <span style="color:#34e0a1">2</span> flights');
  H("div", "lbl", eq, { position: "absolute", left: 0, right: 0, top: 118, textAlign: "center", fontSize: 18 }, "flights = stops + 1");
  tl.to([inPanel, inner, hK], { opacity: 0, y: -40, duration: 0.45, ease: "power2.in" }, L("p9") - 0.1);
  fin(eq, L("p9") + 0.25, 0.6, { y: 30, scale: 0.96 }, "expo.out");
  // count the flights on the route
  const f1 = mkBadge(gBadges, { x: E[0].mx, y: E[0].my }, "flight 1", C.teal, -56);
  const f2 = mkBadge(gBadges, { x: E[3].mx, y: E[3].my }, "flight 2", C.teal, -56);
  pop(f1, L("p9") + 2.2); pop(f2, L("p9") + 2.7);
  const clr = L("p10") - 0.1;
  fout([f1, f2, stopB], clr, 0.3); clearRoute(r, clr);
  tl.to(eq, { opacity: 0, y: -30, duration: 0.4 }, clr);
  r._stop = stopB;
}

// --- the two routes as boarding passes ---
function ticket(x, y, label, route, math, stops, ok) {
  const t = H("div", "ticket", null, { left: x, top: y });
  hide(t);
  H("div", "lbl t-lbl", t, { fontSize: 15 }, label);
  H("div", "route", t, null, route);
  H("div", "math", t, null, math);
  const stub = H("div", "stub", t);
  H("div", "lbl", stub, { fontSize: 14 }, "stops");
  H("div", "stops", stub, { color: ok ? C.teal : C.coral }, stops);
  const price = H("div", "bigprice", stub, { color: ok ? C.ink : C.mute }, "");
  const stamp = H("div", "stamp", t, { right: 210, top: 14, color: ok ? C.teal : C.coral, borderColor: ok ? C.teal : C.coral }, ok ? "ALLOWED" : "NOT ALLOWED");
  return { t, stamp, price };
}
{
  cam(L("p10") - 0.3, CAM.pex, 1.1);
  const A = ticket(1180, 214, "route a", '0 <span style="color:#5a6375">→</span> 1 <span style="color:#5a6375">→</span> 3', "100 + 600 = <b style='color:#edeff3'>700</b>", "1 ≤ k", true);
  A.price.textContent = "700";
  const B = ticket(1180, 474, "route b", '0 <span style="color:#5a6375">→</span> 1 <span style="color:#5a6375">→</span> 2 <span style="color:#5a6375">→</span> 3', "100 + 100 + 200 = <b style='color:#edeff3'>400</b>", "2 &gt; k", false);
  B.price.innerHTML = "<s>400</s>";
  const rA = mkRoute(gRoutes, [N[0], N[1], N[3]], C.teal);
  const rB = mkRoute(gRoutes, [N[0], N[1], N[2], N[3]], C.coral);
  drawRoute(rA, L("p10") + 0.3, 2.2);
  fin(A.t, L("p10") + 0.5, 0.7, { x: 80 }, "expo.out");
  tl.fromTo(A.stamp, { opacity: 0, scale: 1.8, rotation: -14 }, { opacity: 1, scale: 1, rotation: -8, duration: 0.35, ease: "power3.in", immediateRender: false }, L("p10") + 3.0);
  tl.to(rA.p, { opacity: 0.35, duration: 0.4 }, L("p11"));
  tl.to(rA.glow, { opacity: 0, duration: 0.4 }, L("p11"));
  drawRoute(rB, L("p11") + 0.2, 2.6);
  fin(B.t, L("p11") + 0.5, 0.7, { x: 80 }, "expo.out");
  const s2 = mkBadge(gBadges, N[2], "STOP 2", C.coral, 82), s1 = mkBadge(gBadges, N[1], "STOP 1", C.coral, -82);
  pop(s1, L("p11") + 1.0); pop(s2, L("p11") + 1.7);
  tl.fromTo(B.stamp, { opacity: 0, scale: 1.8, rotation: 12 }, { opacity: 1, scale: 1, rotation: 6, duration: 0.35, ease: "power3.in", immediateRender: false }, L("p11") + 3.6);
  // output
  const out = H("div", "panel", null, { left: 1180, top: 734, width: 640, height: 120 });
  hide(out);
  H("div", "lbl", out, { position: "absolute", left: 32, top: 26, fontSize: 15 }, "output");
  H("div", "", out, { position: "absolute", left: 30, top: 46, fontSize: 52, fontWeight: 800, color: C.teal, letterSpacing: "-0.03em" }, "700");
  H("div", "", out, { position: "absolute", left: 200, top: 40, width: 420, fontSize: 22, color: C.mute, lineHeight: "1.4" },
    'cheapest with ≤ k stops<br>no route fits → <span style="color:#ffb547">-1</span>');
  tl.to(B.t, { opacity: 0.45, duration: 0.4 }, L("p12"));
  tl.to(rB.p, { opacity: 0.25, duration: 0.4 }, L("p12"));
  tl.to(rB.glow, { opacity: 0, duration: 0.4 }, L("p12"));
  tl.to(rA.p, { opacity: 1, duration: 0.4 }, L("p12"));
  fin(out, L("p12") + 0.3, 0.6, { y: 30 }, "expo.out");
  // leave: tickets slide off left, the camera pans to the second map
  const lv = S("p_ex2");
  tl.to([A.t, B.t, out], { x: -1400, opacity: 0, duration: 0.8, ease: "power3.in", stagger: 0.05 }, lv);
  fout([s1, s2], lv, 0.3);
  clearRoute(rA, lv + 0.2); clearRoute(rB, lv + 0.2);
}

// --- examples 2 and 3 on the second map (continuous canvas pan) ---
{
  const t0 = S("p_ex2") + 0.2;
  tl.set(N2.map((n) => n.g), { opacity: 1 }, t0);
  cam(t0, CAM.pex2, 1.4, "power3.inOut");
  const lab = H("div", "panel", null, { left: 140, top: 128, width: 520, height: 96 });
  hide(lab);
  H("div", "", lab, { position: "absolute", left: 28, top: 22, fontSize: 36, fontWeight: 700, letterSpacing: "-0.02em" }, 'Example 2 <span style="color:#5a6375;font-weight:500">· n = 3</span>');
  fin(lab, L("p13"), 0.5, { x: -30 });
  const d = LD("p13");
  [0, 1, 2].forEach((i) => { drawEdge(E2[i], L("p13") + d * (0.3 + i * 0.22), 0.7); pop(E2[i].chip, L("p13") + d * (0.3 + i * 0.22) + 0.55, 0.4); });
  pop(b2Start, L("p13") + 1.2); pop(b2Dest, L("p13") + 1.6);
  // right column: k switch and output
  const box = H("div", "panel", null, { left: 1300, top: 300, width: 480, height: 420 });
  hide(box);
  H("div", "lbl", box, { position: "absolute", left: 34, top: 34 }, "stops allowed");
  const k1 = H("div", "", box, { position: "absolute", left: 32, top: 64, fontSize: 64, fontWeight: 800, color: C.amber, letterSpacing: "-0.03em" }, "k = 1");
  const k0 = H("div", "", box, { position: "absolute", left: 32, top: 64, fontSize: 64, fontWeight: 800, color: C.amber, letterSpacing: "-0.03em" }, "k = 0");
  hide(k0);
  H("div", "lbl", box, { position: "absolute", left: 34, top: 196 }, "cheapest route");
  const rt1 = H("div", "mono", box, { position: "absolute", left: 32, top: 228, fontSize: 30, color: C.ink }, "0 → 1 → 2");
  const rt0 = H("div", "mono", box, { position: "absolute", left: 32, top: 228, fontSize: 30, color: C.ink }, "0 → 2  (direct)");
  hide(rt0);
  H("div", "lbl", box, { position: "absolute", left: 34, top: 300 }, "output");
  const o1 = H("div", "", box, { position: "absolute", left: 32, top: 326, fontSize: 60, fontWeight: 800, color: C.teal }, "200");
  const o0 = H("div", "", box, { position: "absolute", left: 32, top: 326, fontSize: 60, fontWeight: 800, color: C.teal }, "500");
  hide(o0); hide(o1); hide(rt1);
  fin(box, L("p14"), 0.6, { x: 60 }, "expo.out");
  const r1 = mkRoute(gRoutes, [N2[0], N2[1], N2[2]], C.teal);
  drawRoute(r1, L("p14") + 0.6, 2.0);
  fin(rt1, L("p14") + 1.0, 0.4, { y: 10 });
  fin(o1, L("p14") + 2.6, 0.5, { y: 20 });
  // flip to k = 0
  const ex3 = H("div", "", lab, { position: "absolute", left: 28, top: 22, fontSize: 36, fontWeight: 700, letterSpacing: "-0.02em", background: "#151a23" }, 'Example 3 <span style="color:#5a6375;font-weight:500">· same map</span>');
  hide(ex3);
  const f = L("p15") + 0.3;
  tl.to(k1, { yPercent: -60, opacity: 0, duration: 0.2, ease: "power2.in" }, f);
  tl.fromTo(k0, { yPercent: 60, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 0.3, ease: "power3.out", immediateRender: false }, f + 0.15);
  fin(ex3, f, 0.4, { y: 10 });
  tl.to(r1.p, { attr: { stroke: C.coral }, opacity: 0.4, duration: 0.4 }, f + 1.4);
  tl.to(r1.glow, { opacity: 0, duration: 0.4 }, f + 1.4);
  const nos = mkBadge(gBadges, N2[1], "1 stop > 0", C.coral, -82);
  pop(nos, f + 1.6);
  fout([rt1, o1], f + 1.6, 0.25);
  const r0 = mkRoute(gRoutes, [N2[0], N2[2]], C.teal);
  drawRoute(r0, f + 2.4, 1.5);
  fin(rt0, f + 2.6, 0.4, { y: 10 });
  fin(o0, L("p15") + LD("p15") - 1.4, 0.5, { y: 20 });
  // cleared under card 2
  const clr = S("c2") + 0.4;
  tl.set([lab, box, nos, b2Start, b2Dest, bStart, bDest, N[0].halo, N[3].halo], { opacity: 0 }, clr);
  clearRoute(r1, clr, 0.01); clearRoute(r0, clr, 0.01);
  tl.set(N2.map((n) => n.g), { opacity: 0 }, clr);
  hideEdges(E2, clr);
  cam(clr, CAM.brute, 0);
}

// =====================================================================
// PART 2: BRUTE FORCE
// =====================================================================
{
  const T = sv("g", {}, OVER);
  const tE = sv("g", {}, T), tN = sv("g", {}, T);
  const P = { r: [1060, 250], a: [1060, 440], b: [830, 620], c: [1290, 620], d: [700, 810], e: [960, 810] };
  const lab = { r: "0", a: "1", b: "2", c: "3", d: "0", e: "3" };
  const cost = { r: "0", a: "100", b: "200", c: "700", d: "300", e: "400" };
  const nodes = {}, chips = {};
  for (const k in P) {
    nodes[k] = mkNode(tN, lab[k], P[k][0], P[k][1], 34);
    gsap.set(nodes[k].g, { opacity: 0 });
    const g = sv("g", { transform: `translate(${P[k][0] + 74},${P[k][1]})` }, tN);
    const w = cost[k].length * 12 + 26;
    sv("rect", { x: -w / 2, y: -16, width: w, height: 32, rx: 16, fill: "#141922", stroke: C.line2 }, g);
    stext(g, 0, 1, cost[k], { "font-size": 20, fill: "#c9ced6", class: "mono" });
    gsap.set(g, { opacity: 0 });
    chips[k] = g;
  }
  const links = [["r", "a", 100], ["a", "b", 100], ["a", "c", 600], ["b", "d", 100], ["b", "e", 200]];
  const L2 = {};
  links.forEach(([p, q, w]) => {
    const e = mkEdge({ e: tE, c: tE }, nodes[p], nodes[q], "+" + w, { w: 2.5, fs: 17 });
    gsap.set(e.p, { drawSVG: "0%" }); gsap.set([e.ah, e.chip], { opacity: 0 });
    L2[q] = e;
  });
  const grow = (q, t) => { drawEdge(L2[q], t, 0.5); pop(L2[q].chip, t + 0.35, 0.35); tl.set(nodes[q].g, { opacity: 1 }, t + 0.35); pop(nodes[q].b, t + 0.35, 0.45); pop(chips[q], t + 0.5, 0.4); };
  // root comes out of city 0 on the small map
  const [mx, my] = scr(420, 560, CAM.brute);
  tl.set(nodes.r.g, { opacity: 1 }, L("b1") + 0.3);
  tl.fromTo(nodes.r.b, { x: mx - P.r[0], y: my - P.r[1], scale: 0.4 }, { x: 0, y: 0, scale: 1, duration: 0.9, ease: "power3.inOut", immediateRender: false }, L("b1") + 0.3);
  pop(chips.r, L("b1") + 1.1, 0.4);
  pulse(N[0].b, L("b1") + 0.2, 1.25, 0.5);
  grow("a", L("b1") + 1.6);
  grow("b", L("b1") + 3.0); grow("c", L("b1") + 3.3);
  grow("d", L("b2") + 0.4); grow("e", L("b2") + 0.7);
  // depth cut
  const cut = sv("path", { d: "M520,715 L1600,715", stroke: C.coral, "stroke-width": 2.5, "stroke-dasharray": "10 10", fill: "none" }, T);
  gsap.set(cut, { drawSVG: "0%" });
  const cutL = stext(T, 1600, 690, "max k + 1 = 2 flights", { "text-anchor": "end", "font-size": 20, fill: C.coral, class: "mono" });
  gsap.set(cutL, { opacity: 0 });
  tl.fromTo(cut, { drawSVG: "0%" }, { drawSVG: "100%", duration: 0.8, ease: "power2.inOut", immediateRender: false }, L("b2") + 1.5);
  fin(cutL, L("b2") + 1.9, 0.4, { y: 8 });
  const deep = [nodes.d.g, nodes.e.g, chips.d, chips.e, L2.d.p, L2.e.p, L2.d.ah, L2.e.ah, L2.d.chip, L2.e.chip];
  tl.to(deep, { opacity: 0.18, duration: 0.5 }, L("b2") + 2.2);
  // candidate at depth 2
  tl.to(nodes.c.c, { attr: { stroke: C.teal, fill: "#0f2a20" }, duration: 0.4 }, L("b3") + 1.4);
  pulse(nodes.c.b, L("b3") + 1.4, 1.25, 0.6);
  const best = H("div", "chip", null, { left: 1430, top: 596, color: C.teal, borderColor: C.teal }, "best = 700 ✓");
  hide(best); pop(best, LE("b3") - 1.2, 0.5, 0.7);

  // ---- b_cost: the explosion ----
  const tOut = L("b4");
  tl.to(T, { opacity: 0, duration: 0.45 }, tOut);
  fout(best, tOut, 0.3);
  const G = sv("g", {}, OVER), gE = sv("g", {}, G), gN = sv("g", {}, G);
  const lv = [{ y: 200, n: 1, w: 0, r: 16 }, { y: 370, n: 4, w: 780, r: 11 }, { y: 540, n: 16, w: 1120, r: 8 }, { y: 710, n: 64, w: 1220, r: 5 }];
  const pos = lv.map((l) => Array.from({ length: l.n }, (_, i) => [1060 - l.w / 2 + (l.n === 1 ? 0 : (i * l.w) / (l.n - 1)), l.y]));
  const dots = [];
  lv.forEach((l, li) => {
    const row = [];
    pos[li].forEach(([x, y], i) => {
      if (li > 0) {
        const [px, py] = pos[li - 1][Math.floor(i / 4)];
        const ln = sv("path", { d: `M${px},${py + lv[li - 1].r} L${x},${y - l.r}`, stroke: "#2f3747", "stroke-width": li === 3 ? 1 : 1.6, fill: "none" }, gE);
        gsap.set(ln, { drawSVG: "0%" });
        tl.fromTo(ln, { drawSVG: "0%" }, { drawSVG: "100%", duration: 0.45, ease: "power2.out", immediateRender: false }, tOut + 0.3 + li * 0.75 + i * (0.5 / l.n));
      }
      const c = sv("circle", { cx: x, cy: y, r: l.r, fill: li === 0 ? C.amber : "#1a2030", stroke: li === 0 ? C.amber : "#4a5568", "stroke-width": 1.5 }, gN);
      gsap.set(c, { opacity: 0 });
      tl.fromTo(c, { opacity: 0, scale: 0.2, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(2)", immediateRender: false }, tOut + 0.55 + li * 0.75 + i * (0.5 / l.n));
      row.push(c);
    });
    dots.push(row);
  });
  tl.fromTo(G, { scale: 1, svgOrigin: "1060 460" }, { scale: 1.035, svgOrigin: "1060 460", duration: SE("b_cost") - tOut, ease: "none", immediateRender: false }, tOut);
  const lvlLab = ["1 route", "× n", "× n²", "× n³ … n^(k+1)"];
  lvlLab.forEach((s, i) => {
    const t = stext(OVER, i === 3 ? 1700 : 1740, lv[i].y, s, { "text-anchor": i === 3 ? "start" : "start", "font-size": 20, fill: i === 3 ? C.coral : C.mute, class: "mono" });
    if (i === 3) t.setAttribute("x", 1700);
    gsap.set(t, { opacity: 0 });
    fin(t, tOut + 0.7 + i * 0.75, 0.4, { x: -10 });
    dots.push && (t._lv = 1);
    tl.to(t, { opacity: 0 }, S("c3") + 0.4);
  });
  // complexity
  const cxT = H("div", "chip", null, { left: 70, top: 520, fontSize: 26, padding: "12px 22px", color: C.coral, borderColor: "#ff6b5e88" }, '<span style="color:#5a6375;font-size:16px;letter-spacing:.14em">TIME</span>O(n^(k+1))');
  const cxS = H("div", "chip", null, { left: 70, top: 600, fontSize: 26, padding: "12px 22px", color: C.teal, borderColor: "#34e0a188" }, '<span style="color:#5a6375;font-size:16px;letter-spacing:.14em">SPACE</span>O(k)');
  hide(cxT); hide(cxS);
  fin(cxT, L("b5") + 0.6, 0.5, { x: -30 }, "expo.out");
  fin(cxS, L("b5") + 3.0, 0.5, { x: -30 }, "expo.out");
  // the same subproblem, solved again
  const same = [[2, 1], [2, 6], [2, 11], [2, 14]];
  same.forEach(([li, i], j) => {
    tl.to(dots[li][i], { attr: { fill: C.amber, stroke: C.amber }, duration: 0.3 }, L("b6") + 0.9 + j * 0.3);
    pulse(dots[li][i], L("b6") + 0.9 + j * 0.3, 1.7, 0.5);
  });
  const sameL = H("div", "chip", null, { left: 1060, top: 800, color: C.amber, borderColor: "#ffb54788" }, "same (city, depth) → solved again");
  gsap.set(sameL, { xPercent: -50 }); hide(sameL);
  pop(sameL, L("b6") + 1.8, 0.5, 0.7);
  const clr = S("c3") + 0.4;
  tl.set([G, cxT, cxS, sameL], { opacity: 0 }, clr);
  cam(clr, CAM.q, 0);
}

// =====================================================================
// PART 3: INTUITION (questions)
// =====================================================================
const prompt = H("div", "panel prompt", null, { left: 210, top: 118, width: 1500 });
hide(prompt);
const pBadge = H("div", "badge", prompt);
const think = H("div", "", prompt, { position: "absolute", right: 30, top: 28, width: 260, height: 56 });
const thinkSvg = sv("svg", { width: 56, height: 56, viewBox: "0 0 56 56", style: "position:absolute;right:0;top:0" }, think);
sv("circle", { cx: 28, cy: 28, r: 22, fill: "none", stroke: "#2a3140", "stroke-width": 4 }, thinkSvg);
const ring = sv("circle", { cx: 28, cy: 28, r: 22, fill: "none", stroke: C.amber, "stroke-width": 4, transform: "rotate(-90 28 28)", "stroke-linecap": "round" }, thinkSvg);
const thinkL = H("div", "lbl", think, { position: "absolute", right: 72, top: 18, color: C.amber, fontSize: 16 }, "pause · think");
gsap.set(ring, { drawSVG: "0%" }); hide(think);

// table on the right
const TB = { x: 900, cx: 1150, cw: 150, gap: 15, yH: 412, y1: 470, y2: 586, y3: 740 };
const colX = (i) => TB.cx + i * (TB.cw + TB.gap);
function mkCell(x, y, init, cls) {
  const c = H("div", "cell", null, { left: x, top: y });
  const v = H("div", "v" + (cls ? " " + cls : ""), c, null, init);
  c._cur = v;
  return c;
}
function flip(c, text, t, color) {
  const nv = H("div", "v", c, { color: color || C.ink }, text);
  gsap.set(nv, { opacity: 0 });
  tl.to(c._cur, { yPercent: -55, opacity: 0, duration: 0.16, ease: "power2.in" }, t);
  tl.fromTo(nv, { yPercent: 55, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 0.24, ease: "power3.out", immediateRender: false }, t + 0.12);
  c._cur = nv;
}
function cellGlow(c, t, color, d = 0.35) { tl.to(c, { borderColor: color, boxShadow: `0 0 0 1px ${color}, 0 0 28px ${color}55`, duration: d }, t); }
function cellCalm(c, t) { tl.to(c, { borderColor: C.line2, boxShadow: "0 0 0 0px rgba(0,0,0,0), 0 0 0px rgba(0,0,0,0)", duration: 0.4 }, t); }

const qs = [
  { id: "q1", n: "Q1", q: "Stops or flights: what is the real limit?" },
  { id: "q2", n: "Q2", q: "Cheapest cost to each city, using at most 1 flight?" },
  { id: "q3", n: "Q3", q: "Next row: old routes, or only the old row?" },
  { id: "q4", n: "Q4", q: "What breaks if you update the same row in place?" },
];
const qEls = qs.map((q) => { const e = H("div", "q", prompt, null, q.q); hide(e); return e; });
const qBadges = qs.map((q) => { const e = H("div", "", pBadge, { position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }, q.n); hide(e); return e; });
qs.forEach((q, i) => {
  const a = L(q.id + "a");
  if (i === 0) fin(prompt, S("q1") + 0.05, 0.6, { y: -30 }, "expo.out");
  else { tl.to(qEls[i - 1], { y: -40, opacity: 0, duration: 0.3, ease: "power2.in" }, a - 0.1); tl.to(qBadges[i - 1], { opacity: 0, duration: 0.2 }, a - 0.1); }
  tl.fromTo(qBadges[i], { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(2)", immediateRender: false }, a + 0.05);
  tl.set(qEls[i], { y: 0 }, a);
  typeIn(qEls[i], a + 0.15, q.q.length, 30);
  // the think ring runs through the pause
  const p0 = LE(q.id + "a") + 0.05, pd = TM.lines[q.id + "a"].pause - 0.15;
  tl.fromTo(think, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, p0 - 0.1);
  tl.fromTo(ring, { drawSVG: "0%" }, { drawSVG: "100%", duration: pd, ease: "none", immediateRender: false }, p0);
  tl.to(think, { opacity: 0, duration: 0.25 }, p0 + pd);
});
const ansEl = (id, html, x = 372, y = 254) => { const e = H("div", "", null, { left: x, top: y, fontSize: 30, fontWeight: 600, color: C.ink, whiteSpace: "nowrap" }, html); hide(e); return e; };

// ---- Q1: flights, not stops ----
{
  const a1 = ansEl("q1", '<span style="color:#34e0a1">Flights.</span> k stops → at most <span style="color:#ffb547">k + 1</span> flights. Here: <span style="color:#ffb547">2</span>.');
  fin(a1, L("q1b") + 0.1, 0.5, { y: 14 });
  // a linear strip on the right: start -(flight 1)- stop -(flight 2)- end
  const strip = sv("g", {}, OVER);
  gsap.set(strip, { opacity: 0 });
  const sp = [[1000, 600], [1340, 600], [1680, 600]];
  const sn = sp.map(([x, y], i) => mkNode(strip, ["0", "1", "3"][i], x, y, 40));
  const se = [mkEdge({ e: strip, c: strip }, sn[0], sn[1], "flight 1", { fs: 19 }), mkEdge({ e: strip, c: strip }, sn[1], sn[2], "flight 2", { fs: 19 })];
  ["start", "stop", "end"].forEach((w, i) => stext(strip, sp[i][0], sp[i][1] + 76, w, { "font-size": 20, fill: i === 1 ? C.coral : C.mute, class: "mono" }));
  se.forEach((e) => { gsap.set(e.p, { drawSVG: "0%" }); gsap.set([e.ah, e.chip], { opacity: 0 }); });
  tl.set(strip, { opacity: 1 }, L("q1b") + 0.3);
  sn.forEach((n, i) => pop(n.b, L("q1b") + 0.3 + i * 0.25, 0.4));
  se.forEach((e, i) => { drawEdge(e, L("q1b") + 1.0 + i * 0.6, 0.5); pop(e.chip, L("q1b") + 1.3 + i * 0.6, 0.4); });
  tl.to(sn[1].c, { attr: { stroke: C.coral }, duration: 0.3 }, L("q1b") + 0.8);
  const r = mkRoute(gRoutes, [N[0], N[1], N[3]], C.amber, 6);
  drawRoute(r, L("q1b") + 0.9, 1.8);
  const out = S("q2") + 0.1;
  tl.to([strip, a1], { opacity: 0, duration: 0.35 }, out);
  clearRoute(r, out);
}
// ---- table ----
const thead = ["city 0", "city 1", "city 2", "city 3"].map((s, i) => { const e = H("div", "lbl", null, { left: colX(i), top: TB.yH, width: TB.cw, textAlign: "center", fontSize: 16 }, s); hide(e); return e; });
const rl1 = H("div", "", null, { left: TB.x, top: TB.y1 + 26, fontSize: 28, fontWeight: 600, whiteSpace: "nowrap" }, '≤ 1 flight');
const rl2 = H("div", "", null, { left: TB.x, top: TB.y2 + 26, fontSize: 28, fontWeight: 600, whiteSpace: "nowrap" }, '≤ 2 flights');
const rl3 = H("div", "", null, { left: TB.x - 10, top: TB.y3 + 14, fontSize: 24, fontWeight: 600, color: C.coral, lineHeight: "1.2", whiteSpace: "nowrap" }, 'same row,<br>in place ✗');
hide(rl1); hide(rl2); hide(rl3);
const row1 = [0, 1, 2, 3].map((i) => mkCell(colX(i), TB.y1, "", ""));
const row2 = [0, 1, 2, 3].map((i) => mkCell(colX(i), TB.y2, "", ""));
const row3 = [0, 1, 2, 3].map((i) => mkCell(colX(i), TB.y3, "", ""));
[...row1, ...row2, ...row3].forEach(hide);
{
  // Q2: row 1
  const a = L("q2a");
  thead.forEach((e, i) => fin(e, a + 0.3 + i * 0.05, 0.4, { y: 8 }));
  fin(rl1, a + 0.4, 0.4, { x: -16 });
  row1.forEach((c, i) => fin(c, a + 0.45 + i * 0.07, 0.45, { y: 16 }));
  const b = L("q2b"), d = LD("q2b");
  flip(row1[0], "0", b + 0.2, C.ink);
  edgeFlash(E[0], b + d * 0.22, C.teal, 1.0);
  flip(row1[1], "100", b + d * 0.36, C.teal);
  cellGlow(row1[1], b + d * 0.36, C.teal);
  flip(row1[2], "∞", b + d * 0.62, C.dim);
  flip(row1[3], "∞", b + d * 0.7, C.dim);
  cellCalm(row1[1], LE("q2b") + 0.3);
  const a2 = ansEl("q2", 'Row 1: <span class="mono" style="color:#34e0a1">[0, 100, ∞, ∞]</span>');
  fin(a2, b + d * 0.8, 0.4, { y: 12 });
  tl.to(a2, { opacity: 0, duration: 0.3 }, L("q3a") - 0.1);

  // Q3: row 2 from row 1 + one flight
  const a3 = L("q3a");
  fin(rl2, a3 + 0.4, 0.4, { x: -16 });
  row2.forEach((c, i) => fin(c, a3 + 0.45 + i * 0.07, 0.45, { y: 16 }));
  const q3b = L("q3b");
  const a3el = ansEl("q3", '<span style="color:#34e0a1">Only the old row.</span> Best cost so far + one more flight.');
  fin(a3el, q3b + 0.1, 0.4, { y: 12 });
  // copy-down arrows
  [0, 1].forEach((i, j) => {
    const ar = H("div", "", null, { left: colX(i) + TB.cw / 2 - 1, top: TB.y1 + 96, width: 2, height: 20, background: C.mute });
    hide(ar);
    tl.fromTo(ar, { opacity: 0, scaleY: 0, transformOrigin: "50% 0%" }, { opacity: 1, scaleY: 1, duration: 0.3, immediateRender: false }, q3b + 1.0 + j * 0.25);
    flip(row2[i], ["0", "100"][i], q3b + 1.2 + j * 0.25, C.ink);
    tl.to(ar, { opacity: 0, duration: 0.3 }, q3b + 2.2);
  });
  // city 2 = 100 + 100, city 3 = 100 + 600: a token leaves row-1 city 1 and lands in the new cell
  const c3 = L("q3c"), d3 = LD("q3c");
  [[2, "100 + 100", "200", E[1], 0.05], [3, "100 + 600", "700", E[3], 0.52]].forEach(([col, eq, val, edge, f]) => {
    const t = c3 + d3 * f;
    const tk = H("div", "chip", null, { left: colX(1) + TB.cw / 2, top: TB.y1 + 48, color: C.amber, borderColor: "#ffb54788", zIndex: 6 }, eq);
    gsap.set(tk, { xPercent: -50, yPercent: -50 }); hide(tk);
    tl.fromTo(tk, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2)", immediateRender: false }, t);
    tl.to(tk, { left: colX(col) + TB.cw / 2, top: TB.y2 + 48, duration: 0.9, ease: "power3.inOut" }, t + 0.35);
    tl.to(tk, { opacity: 0, scale: 0.8, duration: 0.2 }, t + 1.2);
    edgeFlash(edge, t + 0.2, C.amber, 1.1);
    cellGlow(row1[1], t, C.amber, 0.25); cellCalm(row1[1], t + 1.2);
    flip(row2[col], val, t + 1.2, col === 3 ? C.teal : C.ink);
    if (col === 3) cellGlow(row2[3], t + 1.25, C.teal);
  });
  tl.to(a3el, { opacity: 0, duration: 0.3 }, L("q4a") - 0.1);

  // Q4: the in-place trap
  const q4b = L("q4b"), d4 = LD("q4b");
  fin(rl3, q4b + 0.1, 0.4, { x: -16 });
  row3.forEach((c, i) => { fin(c, q4b + 0.15 + i * 0.05, 0.35, { y: 12 }); tl.to(c, { borderColor: "#ff6b5e66", duration: 0.2 }, q4b + 0.2); });
  flip(row3[0], "0", q4b + 0.6, C.ink);
  flip(row3[1], "100", q4b + 1.0, C.ink);
  // 1 -> 2 then 2 -> 3 in the same round
  const r = mkRoute(gRoutes, [N[0], N[1], N[2], N[3]], C.coral, 6);
  drawRoute(r, q4b + 0.9, d4 * 0.75, { ease: "none" });
  flip(row3[2], "200", q4b + d4 * 0.35, C.ink);
  flip(row3[3], "400", q4b + d4 * 0.72, C.coral);
  cellGlow(row3[3], q4b + d4 * 0.72, C.coral);
  const hop = (from, to, t) => {
    const ar = H("div", "", null, { left: colX(from) + TB.cw - 4, top: TB.y3 - 26, width: TB.gap + 8 + TB.cw * 0, height: 0 });
    const svgA = sv("svg", { width: 200, height: 40, style: "position:absolute;left:0;top:0;overflow:visible" }, ar);
    const p = sv("path", { d: `M0,24 Q${(TB.cw + TB.gap) / 2},-10 ${TB.cw + TB.gap},24`, stroke: C.coral, "stroke-width": 3, fill: "none", "stroke-linecap": "round" }, svgA);
    gsap.set(p, { drawSVG: "0%" });
    gsap.set(ar, { left: colX(from) + TB.cw / 2 });
    tl.fromTo(p, { drawSVG: "0%" }, { drawSVG: "100%", duration: 0.45, ease: "power2.out", immediateRender: false }, t);
    return p;
  };
  const h1 = hop(1, 2, q4b + d4 * 0.3), h2 = hop(2, 3, q4b + d4 * 0.66);
  const badge3 = H("div", "chip", null, { left: colX(3) + TB.cw / 2, top: TB.y3 + 110, color: C.coral, borderColor: "#ff6b5e88" }, "3 flights in 1 round");
  gsap.set(badge3, { xPercent: -50 }); hide(badge3);
  pop(badge3, L("q4c") + 0.3, 0.5, 0.7);
  // fix: read old, write new
  const fix = ansEl("q4", '<span class="mono" style="color:#34e0a1">next = dist</span>&nbsp; read the old row, write a new one');
  fin(fix, L("q4c") + 2.2, 0.5, { y: 12 });
  tl.to([...row3, rl3], { opacity: 0.35, duration: 0.5 }, L("q4c") + 2.4);
  const clr = S("c4") + 0.4;
  tl.set([prompt, fix, badge3, h1, h2, rl1, rl2, rl3, ...thead, ...row1, ...row2, ...row3], { opacity: 0 }, clr);
  clearRoute(r, clr, 0.01);
  tl.set(WORLD, { opacity: 0 }, clr);
}

// =====================================================================
// PART 4: APPROACHES
// =====================================================================
{
  const rowsG = H("div", "", null, { left: 0, top: 0, width: 1920, height: 1080 });
  const Y = [186, 318, 450, 582, 714];
  const data = [
    ["Brute-force DFS", "try every route with ≤ k + 1 flights", "O(n^(k+1))", C.coral, "O(k)"],
    ["DFS + memo", "cache (city, flights): each state once", "O(k·E)", C.amber, "O(n·k)"],
    ["BFS by levels", "level i = cheapest with i flights", "O(k·E)", C.amber, "O(n + E)"],
    ["Dijkstra + flights in state", "heap of (cost, city, flights)", "O(E·k·log(E·k))", C.amber, "O(n·k)"],
    ["Bellman-Ford, k + 1 rounds", "keep one row, copy it every round", "O(k·E)", C.teal, "O(n)"],
  ];
  const keys = ["a1", "a2", "a4", "a5", "a7"];
  const rows = data.map((d, i) => {
    const r = H("div", "panel row", rowsG, { position: "absolute", left: 150, top: Y[i] });
    H("div", "idx", r, null, "0" + (i + 1));
    H("div", "nm", r, null, d[0]);
    H("div", "sb", r, null, d[1]);
    const t = H("div", "cx", r, { left: 720, width: 270 });
    H("div", "t", t, null, "TIME");
    H("div", "val", t, { color: d[3] }, d[2]);
    const s = H("div", "cx", r, { left: 1005, width: 175 });
    H("div", "t", s, null, "SPACE");
    H("div", "val", s, { color: i === 4 ? C.teal : C.ink }, d[4]);
    hide(r);
    return r;
  });
  rows.forEach((r, i) => {
    fin(r, L(keys[i]) + 0.05, 0.6, { x: -60 }, "expo.out");
    if (i > 0 && i < 4) tl.to(rows[i - 1], { opacity: 0.55, duration: 0.4 }, L(keys[i]));
  });
  // selector rail: the active row
  const sel = H("div", "", null, { left: 136, top: Y[0] + 18, width: 5, height: 76, borderRadius: 3, background: C.amber, boxShadow: "0 0 18px #ffb547aa" });
  hide(sel);
  tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, L("a1") + 0.3);
  keys.forEach((k, i) => { if (i > 0) tl.to(sel, { top: Y[i] + 18, duration: 0.55, ease: "power3.inOut" }, L(k)); });
  // "that memo table is the rows we drew"
  const th = H("div", "panel", null, { left: 1430, top: 286, width: 400, height: 200 });
  hide(th);
  H("div", "lbl", th, { position: "absolute", left: 22, top: 16, fontSize: 14 }, "the rows we drew");
  const mini = [["0", "100", "∞", "∞"], ["0", "100", "200", "700"]];
  const miniRows = mini.map((rw, ri) => {
    const g = H("div", "", th, { position: "absolute", left: 22, top: 50 + ri * 70, width: 356, height: 60 });
    rw.forEach((v, ci) => H("div", "", g, { position: "absolute", left: ci * 90, top: 0, width: 80, height: 58, borderRadius: 10, border: "1px solid #3a4456",
      background: "#10141b", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: "JBM, monospace", fontSize: 24,
      color: v === "∞" ? C.dim : ri === 1 && ci === 3 ? C.teal : C.ink }, v));
    return g;
  });
  const link = H("div", "", null, { left: 1350, top: Y[1] + 55, width: 80, height: 2, background: C.amber });
  hide(link);
  tl.fromTo(link, { opacity: 0, scaleX: 0, transformOrigin: "0% 50%" }, { opacity: 1, scaleX: 1, duration: 0.4, immediateRender: false }, L("a3") + 0.1);
  fin(th, L("a3") + 0.3, 0.6, { x: 40 }, "expo.out");
  // BFS: each level is one row
  tl.to(link, { top: Y[2] + 55, duration: 0.5, ease: "power3.inOut" }, L("a4"));
  miniRows.forEach((g, i) => { tl.to(g, { boxShadow: "0 0 0 2px #ffb547", borderRadius: 12, duration: 0.25 }, L("a4") + 1.2 + i * 1.0); tl.to(g, { boxShadow: "0 0 0 0px #ffb547", duration: 0.3 }, L("a4") + 2.0 + i * 1.0); });
  tl.to([th, link], { opacity: 0, duration: 0.4 }, L("a5"));

  // plain Dijkstra fails: the map comes back
  const fd = S("a_dij");
  tl.to(rowsG, { opacity: 0.16, x: -40, filter: "blur(3px)", duration: 0.5 }, fd);
  tl.to(sel, { opacity: 0, duration: 0.3 }, fd);
  cam(fd, CAM.dij, 0);
  E.forEach((e) => { tl.set(e.p, { drawSVG: "100%" }, fd); tl.set([e.ah, e.chip], { opacity: 1 }, fd); tl.set(e.flow, { opacity: 0.55 }, fd); });
  tl.fromTo(WORLD, { opacity: 0 }, { opacity: 1, duration: 0.5, immediateRender: false }, fd + 0.1);
  const card = H("div", "panel", null, { left: 860, top: 160, width: 800, height: 120 });
  hide(card);
  H("div", "", card, { position: "absolute", left: 30, top: 20, fontSize: 36, fontWeight: 700 }, 'Plain Dijkstra <span style="color:#ff6b5e">✗</span>');
  H("div", "mono", card, { position: "absolute", left: 32, top: 72, fontSize: 21, color: C.mute }, 'ignores flights used → returns <span style="color:#ff6b5e">400</span> (3 flights)');
  fin(card, fd + 0.3, 0.5, { y: -20 }, "expo.out");
  const r = mkRoute(gRoutes, [N[0], N[1], N[2], N[3]], C.coral, 7);
  drawRoute(r, L("a6") + 1.6, 2.4);
  const fl = [E[0], E[1], E[4]].map((e, i) => { const b = mkBadge(gBadges, { x: e.mx, y: e.my }, "✈ " + (i + 1), C.coral, i === 1 ? 0 : -44); return b; });
  fl.forEach((b, i) => pop(b, L("a6") + 2.2 + i * 0.7));
  const bf = S("a_bf");
  tl.to([card, ...fl], { opacity: 0, duration: 0.35 }, bf);
  clearRoute(r, bf);
  tl.to(WORLD, { opacity: 0, duration: 0.4 }, bf);
  tl.to(rowsG, { opacity: 1, x: 0, filter: "blur(0px)", duration: 0.5 }, bf + 0.1);
  tl.to(rows.slice(0, 4), { opacity: 0.4, duration: 0.4 }, bf + 0.1);
  tl.to(sel, { opacity: 1, duration: 0.3 }, bf + 0.2);
  // the pick
  tl.to(rows[4], { borderColor: C.amber, boxShadow: "0 0 0 1px #ffb547, 0 0 50px #ffb54733", duration: 0.5 }, L("a8") + 2.4);
  const pick = H("div", "chip", null, { left: 1372, top: Y[4] + 32, color: "#140e04", background: C.amber, borderColor: C.amber, fontWeight: 700 }, "★ INTERVIEW PICK");
  hide(pick); pop(pick, LE("a8") - 1.6, 0.5, 0.6);
  const clr = S("c5") + 0.4;
  tl.set([rowsG, sel, pick], { opacity: 0 }, clr);
  cam(clr, CAM.code, 0);
  tl.set(WORLD, { opacity: 1 }, clr);
}

// =====================================================================
// PART 5: CODE + DRY RUN
// =====================================================================
{
  const SRC = [
    "int findCheapestPrice(int n, vector<vector<int>>& flights,",
    "                      int src, int dst, int k) {",
    "    const int INF = 1e9;",
    "    vector<int> dist(n, INF);",
    "    dist[src] = 0;",
    "    for (int round = 0; round <= k; ++round) {  // k stops = k+1 flights",
    "        vector<int> next = dist;                // read old, write new",
    "        for (auto& f : flights) {",
    "            int u = f[0], v = f[1], w = f[2];",
    "            if (dist[u] != INF && dist[u] + w < next[v])",
    "                next[v] = dist[u] + w;",
    "        }",
    "        dist = next;",
    "    }",
    "    return dist[dst] == INF ? -1 : dist[dst];",
    "}",
  ];
  const KW = /\b(const|for|auto|if|return)\b/g, TY = /\b(int|vector)\b/g;
  function hiC(s) {
    const esc = (x) => x.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    let code = s, cm = "";
    const ci = s.indexOf("//");
    if (ci >= 0) { code = s.slice(0, ci); cm = s.slice(ci); }
    // tokenise code part
    const out = code.split(/(\b\w+\b)/).map((t) => {
      if (/^(const|for|auto|if|return)$/.test(t)) return `<span class="kw">${t}</span>`;
      if (/^(int|vector)$/.test(t)) return `<span class="ty">${t}</span>`;
      if (/^\d+(e\d+)?$/.test(t)) return `<span class="nu">${t}</span>`;
      if (t === "findCheapestPrice") return `<span class="fn">${t}</span>`;
      return esc(t);
    }).join("");
    return out + (cm ? `<span class="cm">${esc(cm)}</span>` : "");
  }
  const P = H("div", "panel code", null, { left: 60, top: 150 });
  hide(P);
  H("div", "bar", P);
  ["#ff5f57", "#febc2e", "#28c840"].forEach((c, i) => H("div", "dot", P, { left: 24 + i * 22, background: c, opacity: 0.8 }));
  H("div", "fname", P, null, "cheapest_flights.cpp");
  const cursor = H("div", "cursor", P, { top: 76 });
  const lines = SRC.map((s, i) => {
    const e = H("div", "ln", P, { top: 76 + i * 38 }, `<span class="no">${i + 1}</span>` + hiC(s));
    hide(e);
    return e;
  });
  const s = S("code");
  fin(P, s + 0.05, 0.6, { y: 30, scale: 0.97 }, "expo.out");
  lines.forEach((e, i) => fin(e, s + 0.35 + i * 0.045, 0.35, { x: -14 }));
  const lineY = (n) => 76 + (n - 1) * 38;
  let curOn = false;
  function at(n, t, span = 1) {
    if (!curOn) { tl.fromTo(cursor, { opacity: 0, top: lineY(n), height: 38 * span }, { opacity: 1, top: lineY(n), height: 38 * span, duration: 0.25, immediateRender: false }, t); curOn = true; }
    else tl.to(cursor, { top: lineY(n), height: 38 * span, duration: 0.35, ease: "power3.inOut" }, t);
  }

  // right column: map (camera), flight chips, round, board
  const chipsF = F1.map((f, i) => {
    const e = H("div", "chip", null, { left: 1180 + i * 136, top: 448, width: 126, justifyContent: "center", fontSize: 19, padding: "8px 0" }, `${f[0]}→${f[1]} <span style="color:#8b94a5">${f[2]}</span>`);
    hide(e); return e;
  });
  const roundC = H("div", "chip", null, { left: 1180, top: 520, width: 300, height: 46, color: C.amber, borderColor: "#ffb54788", fontSize: 20 }, "");
  const rTxt = [H("div", "", roundC, null, "before round 0")];
  hide(roundC);
  const colH = [0, 1, 2, 3].map((i) => { const e = H("div", "lbl", null, { left: 1300 + i * 142, top: 588, width: 128, textAlign: "center", fontSize: 15 }, "city " + i); hide(e); return e; });
  const dl = H("div", "", null, { left: 1180, top: 640, fontFamily: "JBM, monospace", fontSize: 24, color: C.ink }, "dist");
  const nl = H("div", "", null, { left: 1180, top: 770, fontFamily: "JBM, monospace", fontSize: 24, color: C.blue }, "next");
  const dSub = H("div", "lbl", null, { left: 1180, top: 674, fontSize: 12 }, "old row");
  const nSub = H("div", "lbl", null, { left: 1180, top: 804, fontSize: 12 }, "new row");
  [dl, nl, dSub, nSub].forEach(hide);
  const D = [0, 1, 2, 3].map((i) => mkCell(1300 + i * 142, 616, "", ""));
  const X = [0, 1, 2, 3].map((i) => mkCell(1300 + i * 142, 746, "–", "dimv"));
  [...D, ...X].forEach((c) => { hide(c); c.style.width = "128px"; });
  const ret = H("div", "chip", null, { left: 1180, top: 872, fontSize: 26, color: C.teal, borderColor: "#34e0a188" }, "return dist[3] = 700");
  hide(ret);

  // k1: init
  const k1 = L("k1");
  at(3, k1 + 0.1, 3);
  tl.set(WORLD, { opacity: 1 }, s);
  [dl, dSub].forEach((e) => fin(e, k1 + 0.2, 0.4, { x: -10 }));
  colH.forEach((e, i) => fin(e, k1 + 0.2 + i * 0.05, 0.4, { y: 6 }));
  D.forEach((c, i) => fin(c, k1 + 0.3 + i * 0.07, 0.4, { y: 14 }));
  D.forEach((c, i) => flip(c, "∞", k1 + 1.0 + i * 0.08, C.dim));
  at(5, k1 + LD("k1") * 0.7);
  flip(D[0], "0", k1 + LD("k1") * 0.72, C.ink);
  pulse(N[0].b, k1 + LD("k1") * 0.72, 1.25, 0.5);
  // k2: rounds + copy
  const k2 = L("k2");
  at(6, k2 + 0.1);
  fin(roundC, k2 + 0.3, 0.4, { x: -10 });
  at(7, k2 + LD("k2") * 0.42);
  [nl, nSub].forEach((e) => fin(e, k2 + LD("k2") * 0.42, 0.4, { x: -10 }));
  X.forEach((c, i) => fin(c, k2 + LD("k2") * 0.45 + i * 0.07, 0.4, { y: 14 }));
  // k3: the relax loop
  const k3 = L("k3");
  at(8, k3 + 0.1);
  chipsF.forEach((e, i) => fin(e, k3 + 0.2 + i * 0.08, 0.4, { y: 10 }));
  at(10, k3 + LD("k3") * 0.4, 2);
  // k4
  const k4 = L("k4");
  at(13, k4 + 0.1);
  at(15, k4 + LD("k4") * 0.5);

  // ---- dry run ----
  const chipState = (i, t, mode) => { // mode: on | ok | skip | idle
    const e = chipsF[i];
    const col = { on: [C.amber, "#ffb54788"], ok: [C.teal, "#34e0a188"], skip: [C.dim, "#3a4456"], idle: [C.ink, "#3a4456"] }[mode];
    tl.to(e, { color: col[0], borderColor: col[1], duration: 0.2 }, t);
    if (mode === "on") pulse(e, t, 1.08, 0.35);
  };
  const setRound = (t, txt) => {
    const nv = H("div", "", roundC, { position: "absolute", left: 18, top: 8 }, txt);
    gsap.set(nv, { opacity: 0 });
    tl.to(rTxt[rTxt.length - 1], { opacity: 0, yPercent: -40, duration: 0.15 }, t);
    tl.fromTo(nv, { opacity: 0, yPercent: 40 }, { opacity: 1, yPercent: 0, duration: 0.25, immediateRender: false }, t + 0.1);
    rTxt.push(nv);
  };
  // the round chip uses absolute children after the first label
  rTxt[0].style.position = "relative";
  const copyDown = (vals, t) => vals.forEach((v, i) => flip(X[i], v, t + i * 0.05, v === "∞" ? C.dim : C.blue));
  const copyUp = (vals, t, colors) => vals.forEach((v, i) => flip(D[i], v, t + i * 0.06, v === "∞" ? C.dim : (colors && colors[i]) || C.ink));
  const relax = (i, t, res, val, cellIdx) => {
    chipState(i, t, "on");
    const e = E[i];
    if (res === "ok") {
      edgeFlash(e, t, C.teal, 1.0);
      flip(X[cellIdx], val, t + 0.6, C.teal);
      cellGlow(X[cellIdx], t + 0.6, C.teal);
      cellCalm(X[cellIdx], t + 1.6);
      tl.to(chipsF[i], { color: C.teal, borderColor: "#34e0a188", duration: 0.2 }, t + 0.7);
    } else {
      tl.to(chipsF[i], { color: C.dim, borderColor: C.line2, opacity: 0.6, duration: 0.2 }, t + 0.3);
    }
  };
  const resetChips = (t) => chipsF.forEach((e) => tl.to(e, { color: C.ink, borderColor: C.line2, opacity: 1, duration: 0.25 }, t));

  // round 0
  const d1 = L("d1"), dd1 = LD("d1");
  setRound(d1 + 0.2, "round 0 of k + 1 = 2");
  at(7, d1 + 0.3);
  copyDown(["0", "∞", "∞", "∞"], d1 + 0.4);
  at(10, d1 + dd1 * 0.3, 2);
  relax(0, d1 + dd1 * 0.3, "ok", "100", 1);
  [1, 2, 3, 4].forEach((i, j) => relax(i, d1 + dd1 * 0.72 + j * 0.32, "skip"));
  at(13, LE("d1") + 0.1);
  copyUp(["0", "100", "∞", "∞"], LE("d1") + 0.15);
  // round 1
  const d2 = L("d2"), dd2 = LD("d2");
  resetChips(d2);
  setRound(d2 + 0.05, "round 1 of k + 1 = 2");
  at(7, d2 + 0.1);
  copyDown(["0", "100", "∞", "∞"], d2 + 0.15);
  at(10, d2 + 0.6, 2);
  relax(0, d2 + 0.45, "skip");
  relax(1, d2 + dd2 * 0.18, "ok", "200", 2);
  relax(2, d2 + dd2 * 0.48, "skip");
  relax(3, d2 + dd2 * 0.6, "ok", "700", 3);
  // 2 -> 3 skipped: the old row still says infinity for city 2
  const d3 = L("d3"), dd3 = LD("d3");
  chipState(4, d3 + 0.1, "on");
  edgeFlash(E[4], d3 + 0.1, C.coral, 1.0);
  cellGlow(D[2], d3 + dd3 * 0.36, C.coral);
  const ghost = H("div", "", null, { left: 1300 + 3 * 142 + 64, top: 730, fontFamily: "JBM, monospace", fontSize: 26, color: C.coral, textDecoration: "line-through", zIndex: 4 }, "400");
  gsap.set(ghost, { xPercent: -50 }); hide(ghost);
  tl.fromTo(ghost, { opacity: 0, y: 0 }, { opacity: 1, y: -16, duration: 0.4, immediateRender: false }, d3 + dd3 * 0.78);
  tl.to(ghost, { opacity: 0, y: -40, duration: 0.5 }, d3 + dd3 * 0.78 + 1.4);
  tl.to(chipsF[4], { color: C.dim, borderColor: C.line2, opacity: 0.6, duration: 0.2 }, d3 + dd3 * 0.5);
  cellCalm(D[2], LE("d3") - 0.3);
  at(13, LE("d3") + 0.1);
  copyUp(["0", "100", "200", "700"], LE("d3") + 0.15, [C.ink, C.ink, C.ink, C.teal]);
  // answer
  const d4 = L("d4");
  at(15, d4 + 0.2);
  cellGlow(D[3], d4 + 0.6, C.teal);
  pop(ret, d4 + 0.9, 0.5, 0.7);
  const rA = mkRoute(gRoutes, [N[0], N[1], N[3]], C.teal, 7);
  drawRoute(rA, d4 + 0.5, 1.8);

  // ---- outro: recap over the map ----
  const o = S("outro");
  tl.to([P, ...chipsF, roundC, ...colH, dl, nl, dSub, nSub, ...D, ...X, ret], { opacity: 0, y: 20, duration: 0.5, stagger: 0.01, ease: "power2.in" }, o);
  cam(o + 0.3, CAM.outro, 1.6);
  tl.to(MAP, { opacity: 0.16, filter: "blur(2px)", duration: 1.0 }, o + 0.5);
  const rc = [
    ['<span style="color:#ffb547">k</span> stops → <span style="color:#ffb547">k + 1</span> rounds', 0.0],
    ["copy before you update", 0.32],
    ['<span style="color:#34e0a1">O(k·E)</span> time · <span style="color:#34e0a1">O(n)</span> space', 0.62],
  ].map(([h, f], i) => {
    const e = H("div", "", null, { left: 0, width: 1920, top: 300 + i * 92, textAlign: "center", fontSize: 58, fontWeight: 800, letterSpacing: "-0.03em" }, h);
    hide(e);
    fin(e, L("o1") + LD("o1") * f, 0.6, { y: 30, filter: "blur(8px)" });
    return e;
  });
  const last = H("div", "", null, { left: 0, width: 1920, top: 640, textAlign: "center", fontSize: 30, fontWeight: 500, color: C.mute }, "Now close this. Write it yourself, from memory.");
  hide(last);
  fin(last, L("o2") + 0.1, 0.6, { y: 16 });
  fly(gPlanes, `M${N[0].x},${N[0].y} L${N[1].x},${N[1].y} L${N[3].x},${N[3].y} L${N[3].x + 1100},${N[3].y - 420}`, L("o2") + 0.2, 3.4, C.amber, "power2.in", 2.0);
}

tl.fromTo(FLOWS, { attr: { "stroke-dashoffset": 0 } }, { attr: { "stroke-dashoffset": -16.5 * 420 }, duration: TM.total, ease: "none" }, 0);
window.__LC787_TL = tl;
