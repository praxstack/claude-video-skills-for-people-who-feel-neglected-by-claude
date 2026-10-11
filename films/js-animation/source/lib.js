// lib.js: math, easing, seeded randomness, paper-cut drawing primitives.
// Everything is plain Canvas 2D. No animation or drawing libraries.
'use strict';
const W = 1920, H = 1080;

const C = {
  sky: '#1d2667', sky2: '#232e78', sky3: '#18205a', skyLine: '#2b3888',
  cream: '#f7f0df', paper: '#faf5e8', ink: '#1d2559', pen: '#3459c4',
  coral: '#e2725b', mustard: '#f2c14e', teal: '#2fa58f', lilac: '#9a7ad6',
  pink: '#f29b9b', red: '#d64545', green: '#58a55c', grass: '#79bd63',
  earth: '#8d5b45', earth2: '#6f4436', skin: '#f2c29b', hair: '#3b2a2a',
  navy: '#2b3166', rule: '#b9cbec', margin: '#ea9f9f', gray: '#8a8fa8',
};
const CITY = [C.coral, C.teal, C.mustard, C.lilac];
const CITY_TXT = [C.cream, C.cream, C.ink, C.cream];
const FONT = { hand: "'Patrick Hand'", brush: "'Caveat Brush'", mono: "'JetBrains Mono'" };

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const hash = (n) => mulberry32((n * 2654435761) | 0)();
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const Ease = {
  lin: (t) => t,
  in: (t) => t * t * t,
  out: (t) => 1 - Math.pow(1 - t, 3),
  out5: (t) => 1 - Math.pow(1 - t, 5),
  inOut: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  sine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
  back: (t) => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  backSoft: (t) => { const c1 = 0.9, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  elastic: (t) => (t === 0 || t === 1 ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * (2 * Math.PI) / 3) + 1),
};
// progress of t through [a, a+d], eased
function P(t, a, d, e = Ease.inOut) { return e(clamp((t - a) / d)); }
// in-hold-out envelope: 0 -> 1 during [a, a+fi], 1 until b, -> 0 during [b, b+fo]
function env(t, a, b, fi = 0.4, fo = 0.4) { return Math.min(P(t, a, fi, Ease.out), 1 - P(t, b, fo, Ease.in)); }
// keyframe track: keys = [[time, value(s)...]], eased per segment
function track(t, keys, e = Ease.inOut) {
  if (t <= keys[0][0]) return keys[0].slice(1);
  for (let i = 1; i < keys.length; i++) {
    if (t < keys[i][0]) {
      const a = keys[i - 1], b = keys[i], u = e((t - a[0]) / (b[0] - a[0]));
      return a.slice(1).map((v, j) => lerp(v, b[j + 1], u));
    }
  }
  return keys[keys.length - 1].slice(1);
}

// ---------- polygons ----------
function ellipsePts(cx, cy, rx, ry, n = 48, a0 = 0) {
  const p = [];
  for (let i = 0; i < n; i++) { const a = a0 + (i / n) * Math.PI * 2; p.push([cx + Math.cos(a) * rx, cy + Math.sin(a) * ry]); }
  return p;
}
function rrPts(x, y, w, h, r, seg = 5) {
  r = Math.min(r, w / 2, h / 2);
  const p = [], corners = [[x + w - r, y + r, -Math.PI / 2], [x + w - r, y + h - r, 0], [x + r, y + h - r, Math.PI / 2], [x + r, y + r, Math.PI]];
  for (const [cx, cy, a0] of corners) for (let i = 0; i <= seg; i++) { const a = a0 + (i / seg) * Math.PI / 2; p.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); }
  return p;
}
function resample(pts, step) {
  const out = [], n = pts.length;
  for (let i = 0; i < n; i++) {
    const a = pts[i], b = pts[(i + 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]), m = Math.max(1, Math.ceil(L / step));
    for (let j = 0; j < m; j++) { const u = j / m; out.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]); }
  }
  return out;
}
function signedArea(p) { let s = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; s += a[0] * b[1] - b[0] * a[1]; } return s; }
function normalsOf(p) {
  const n = p.length, sg = signedArea(p) > 0 ? 1 : -1;
  return p.map((_, i) => {
    const a = p[(i - 1 + n) % n], b = p[(i + 1) % n]; let tx = b[0] - a[0], ty = b[1] - a[1]; const l = Math.hypot(tx, ty) || 1;
    tx /= l; ty /= l; return sg > 0 ? [ty, -tx] : [-ty, tx];
  });
}
function offsetPts(p, d) { const N = normalsOf(p); return p.map((q, i) => [q[0] + N[i][0] * d, q[1] + N[i][1] * d]); }
// torn-paper edge: resample, then push each point out by a random amount
function tear(p, amp, seed, step = 5, bias = 0.5) {
  const r = mulberry32(seed), q = resample(p, step), N = normalsOf(q);
  return q.map((pt, i) => {
    let d = (r() - bias) * 2 * amp; if (r() < 0.06) d += amp * 1.4 * r();
    return [pt[0] + N[i][0] * d, pt[1] + N[i][1] * d];
  });
}
function pathPts(ctx, p) { ctx.beginPath(); ctx.moveTo(p[0][0], p[0][1]); for (let i = 1; i < p.length; i++) ctx.lineTo(p[i][0], p[i][1]); ctx.closePath(); }
function bbox(p) { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const [x, y] of p) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); } return [x0, y0, x1, y1]; }

// ---------- textures ----------
let STREAK, GRAIN;
function makeCanvas(w, h) { const c = document.createElement('canvas'); c.width = Math.ceil(w); c.height = Math.ceil(h); return c; }
function initTextures() {
  STREAK = makeCanvas(1024, 1024);
  const g = STREAK.getContext('2d'), r = mulberry32(7);
  g.lineCap = 'round';
  for (let i = 0; i < 1500; i++) {
    const light = r() < 0.55, x = r() * 1024, y = r() * 1024, L = 40 + r() * 200, a = (r() - 0.5) * 0.08, bend = (r() - 0.5) * 4;
    g.strokeStyle = light ? `rgba(255,255,255,${0.03 + r() * 0.08})` : `rgba(10,10,40,${0.03 + r() * 0.06})`;
    g.lineWidth = 3 + r() * 11;
    // wrap so the tile is seamless
    for (const dx of [-1024, 0, 1024]) for (const dy of [-1024, 0, 1024]) {
      g.beginPath(); g.moveTo(x + dx, y + dy); g.quadraticCurveTo(x + dx + L / 2, y + dy + Math.sin(a) * L / 2 + bend, x + dx + Math.cos(a) * L, y + dy + Math.sin(a) * L); g.stroke();
    }
  }
  for (let i = 0; i < 9000; i++) { g.fillStyle = r() < 0.5 ? 'rgba(255,255,255,.10)' : 'rgba(0,0,30,.10)'; g.fillRect(r() * 1024, r() * 1024, 1 + r() * 1.5, 1 + r() * 1.5); }

  // full-frame grain + vignette overlay
  GRAIN = makeCanvas(W, H);
  const q = GRAIN.getContext('2d'), r2 = mulberry32(11);
  for (let i = 0; i < 60000; i++) { q.fillStyle = r2() < 0.5 ? 'rgba(255,250,235,.05)' : 'rgba(10,8,30,.06)'; q.fillRect(r2() * W, r2() * H, 1.3, 1.3); }
  for (let i = 0; i < 260; i++) { q.strokeStyle = `rgba(255,250,235,${0.015 + r2() * 0.02})`; q.lineWidth = 1; const x = r2() * W, y = r2() * H; q.beginPath(); q.moveTo(x, y); q.lineTo(x + (r2() - 0.5) * 40, y + (r2() - 0.5) * 12); q.stroke(); }
  const vg = q.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05);
  vg.addColorStop(0, 'rgba(5,6,25,0)'); vg.addColorStop(1, 'rgba(5,6,25,.38)');
  q.fillStyle = vg; q.fillRect(0, 0, W, H);
}
function texture(ctx, b, strength = 1, seed = 1) {
  const r = mulberry32(seed), pat = ctx.createPattern(STREAK, 'repeat');
  pat.setTransform(new DOMMatrix().translate(r() * 1024, r() * 1024));
  ctx.save(); ctx.globalAlpha *= strength; ctx.fillStyle = pat; ctx.fillRect(b[0] - 2, b[1] - 2, b[2] - b[0] + 4, b[3] - b[1] + 4); ctx.restore();
}
// A paper cut-out: optional shadow, torn cream border, colored body with brush texture.
function paper(ctx, pts, color, o = {}) {
  const seed = o.seed ?? 1, ew = o.edge ?? 5;
  const edgePts = ew > 0 ? tear(offsetPts(pts, ew * 0.75), ew * 0.45, seed, 4.5, 0.35) : null;
  if (o.shadow) {
    ctx.save(); ctx.shadowColor = o.shadowColor || 'rgba(6,8,35,.38)'; ctx.shadowBlur = o.shadow; ctx.shadowOffsetY = o.shadow * 0.4;
    pathPts(ctx, edgePts || pts); ctx.fillStyle = o.edgeColor || C.cream; ctx.fill(); ctx.restore();
  }
  if (edgePts) { pathPts(ctx, edgePts); ctx.fillStyle = o.edgeColor || C.cream; ctx.fill(); }
  const body = o.smooth ? pts : tear(pts, 0.9, seed + 3, 6);
  pathPts(ctx, body); ctx.fillStyle = color; ctx.fill();
  if ((o.tex ?? 1) > 0) { ctx.save(); pathPts(ctx, body); ctx.clip(); texture(ctx, bbox(body), o.tex ?? 1, seed); ctx.restore(); }
  return body;
}

// sprite: draw once into an offscreen canvas (with resolution factor), blit each frame
function sprite(w, h, ox, oy, fn, res = 2) {
  const c = makeCanvas(w * res, h * res), g = c.getContext('2d');
  g.scale(res, res); g.translate(ox, oy); fn(g);
  return { c, w, h, ox, oy };
}
function blit(ctx, sp, x, y, s = 1, rot = 0, alpha = 1, sx = 1) {
  if (alpha <= 0.002 || s <= 0.001) return;
  ctx.save(); ctx.translate(x, y); if (rot) ctx.rotate(rot); ctx.scale(s * sx, s); ctx.globalAlpha *= alpha;
  ctx.drawImage(sp.c, -sp.ox, -sp.oy, sp.w, sp.h); ctx.restore();
}

// ---------- text ----------
function font(kind, size) { return `${size}px ${FONT[kind]}, sans-serif`; }
function text(ctx, s, x, y, o = {}) {
  ctx.save();
  ctx.font = font(o.f || 'hand', o.size || 40); ctx.fillStyle = o.color || C.ink;
  ctx.textAlign = o.align || 'left'; ctx.textBaseline = o.base || 'alphabetic';
  if (o.alpha != null) ctx.globalAlpha *= o.alpha;
  if (o.reveal != null && o.reveal < 1) {
    const w = ctx.measureText(s).width, x0 = o.align === 'center' ? x - w / 2 : o.align === 'right' ? x - w : x;
    ctx.beginPath(); ctx.rect(x0 - 4, y - (o.size || 40) * 1.4, (w + 8) * clamp(o.reveal), (o.size || 40) * 2); ctx.clip();
  }
  if (o.stroke) { ctx.lineJoin = 'round'; ctx.lineWidth = o.stroke; ctx.strokeStyle = o.strokeColor || C.cream; ctx.strokeText(s, x, y); }
  ctx.fillText(s, x, y);
  ctx.restore();
}
function measure(ctx, s, f, size) { ctx.save(); ctx.font = font(f, size); const w = ctx.measureText(s).width; ctx.restore(); return w; }

// hand-drawn stroke along a polyline (wobble + optional partial draw)
function wobbleLine(ctx, pts, prog = 1, o = {}) {
  if (prog <= 0) return;
  const n = pts.length, upto = (n - 1) * clamp(prog), k = Math.floor(upto);
  ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.strokeStyle = o.color || C.cream; ctx.lineWidth = o.width || 4;
  if (o.dash) { ctx.setLineDash(o.dash); ctx.lineDashOffset = o.dashOffset || 0; }
  if (o.alpha != null) ctx.globalAlpha *= o.alpha;
  ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i <= k; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  if (k < n - 1) { const a = pts[k], b = pts[k + 1], u = upto - k; ctx.lineTo(lerp(a[0], b[0], u), lerp(a[1], b[1], u)); }
  ctx.stroke(); ctx.restore();
}
function quadPts(a, c, b, n = 40, jitter = 0, seed = 1) {
  const p = [], r = mulberry32(seed);
  for (let i = 0; i <= n; i++) {
    const t = i / n, x = (1 - t) * (1 - t) * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0], y = (1 - t) * (1 - t) * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1];
    p.push([x + (r() - 0.5) * jitter, y + (r() - 0.5) * jitter]);
  }
  return p;
}
function polyAt(pts, u) { // point + angle at fraction u along polyline (by index)
  const n = pts.length - 1, f = clamp(u) * n, k = Math.min(n - 1, Math.floor(f)), v = f - k, a = pts[k], b = pts[k + 1];
  return [lerp(a[0], b[0], v), lerp(a[1], b[1], v), Math.atan2(b[1] - a[1], b[0] - a[0])];
}
// red-pen circle around something, drawn progressively
function penCircle(ctx, cx, cy, rx, ry, prog, o = {}) {
  if (prog <= 0) return;
  const r = mulberry32(o.seed || 3), pts = [], turns = 1.12, N = 70;
  for (let i = 0; i <= N; i++) {
    const t = i / N, a = -2.2 + t * turns * Math.PI * 2, wob = 1 + (r() - 0.5) * 0.03 + t * 0.06;
    pts.push([cx + Math.cos(a) * rx * wob, cy + Math.sin(a) * ry * wob]);
  }
  wobbleLine(ctx, pts, prog, { color: o.color || C.red, width: o.width || 5 });
}
function highlighter(ctx, x, y, w, h, prog, color = 'rgba(242,193,78,.55)', seed = 5) {
  if (prog <= 0) return;
  const r = mulberry32(seed), ww = w * clamp(prog);
  ctx.save(); ctx.fillStyle = color; ctx.beginPath();
  ctx.moveTo(x + r() * 4, y + r() * 3); ctx.lineTo(x + ww, y + r() * 3); ctx.lineTo(x + ww - 3, y + h - r() * 3); ctx.lineTo(x + 2, y + h - r() * 3);
  ctx.closePath(); ctx.fill(); ctx.restore();
}
function star5(ctx, x, y, R, r, rot = 0) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) { const a = rot - Math.PI / 2 + (i * Math.PI) / 5, q = i % 2 ? r : R; ctx.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); }
  ctx.closePath();
}
