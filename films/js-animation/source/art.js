// art.js: every illustrated thing in the film, drawn with canvas paths.
// Static pieces are baked into sprites once; moving parts are drawn live each frame.
'use strict';
const CACHE = new Map();
function cached(key, make) { if (!CACHE.has(key)) CACHE.set(key, make()); return CACHE.get(key); }
let SP = {};

// ---------------- sky ----------------
function skySprite() {
  return sprite(W, H, 0, 0, (g) => {
    g.fillStyle = C.sky; g.fillRect(0, 0, W, H);
    texture(g, [0, 0, W, H], 0.8, 21);
    const band = (y0, color, seed, amp) => {
      const pts = []; const r = mulberry32(seed);
      for (let x = -40; x <= W + 40; x += 60) pts.push([x, y0 + Math.sin(x / 260 + seed) * amp + (r() - 0.5) * 10]);
      pts.push([W + 60, y0], [W + 60, H + 60], [-60, H + 60], [-60, y0]);
      paper(g, pts, color, { seed, edge: 4, tex: 0.8 });
    };
    band(360, C.sky2, 31, 14);
    band(720, C.sky3, 47, 18);
  }, 1);
}
function cloudSprite(seed, w) {
  const r = mulberry32(seed), pts = [];
  for (let i = 0; i <= 5; i++) {
    const cx = -w / 2 + (i / 5) * w, cr = w * (0.13 + r() * 0.08);
    for (let a = Math.PI; a <= Math.PI * 2.001; a += Math.PI / 10) pts.push([cx + Math.cos(a) * cr, -4 + Math.sin(a) * cr * (0.9 + r() * 0.4)]);
  }
  pts.push([w / 2 + 10, 8], [-w / 2 - 10, 8]);
  return sprite(w + 120, w * 0.6, w / 2 + 60, w * 0.42, (g) => paper(g, pts, '#33429a', { seed, edge: 3, tex: 0.9, shadow: 12 }), 1);
}
function moonSprite() {
  return sprite(160, 160, 80, 80, (g) => {
    const outer = ellipsePts(0, 0, 50, 50, 60), pts = [];
    for (let i = 0; i <= 40; i++) { const a = -Math.PI / 2 + (i / 40) * Math.PI; pts.push([Math.cos(a + Math.PI) * 50 + 0, Math.sin(a + Math.PI) * 50]); }
    for (let i = 40; i >= 0; i--) { const a = -Math.PI / 2 + (i / 40) * Math.PI; pts.push([Math.cos(a + Math.PI) * 30 - 6, Math.sin(a + Math.PI) * 44]); }
    const body = paper(g, pts, '#f4ead0', { seed: 9, edge: 3, shadow: 10 });
    g.save(); pathPts(g, body); g.clip(); g.strokeStyle = 'rgba(120,140,200,.35)'; g.lineWidth = 1;
    for (let k = -60; k < 60; k += 9) { g.beginPath(); g.moveTo(k, -60); g.lineTo(k, 60); g.stroke(); g.beginPath(); g.moveTo(-60, k); g.lineTo(60, k); g.stroke(); }
    g.restore(); void outer;
  }, 2);
}
let STARS = [];
function initStars() {
  const r = mulberry32(5);
  for (let i = 0; i < 90; i++) STARS.push({ x: r() * W, y: r() * H * 0.95, R: 3 + r() * 6, ph: r() * 6.28, sp: 0.6 + r() * 1.6, cross: r() < 0.35 });
}
function drawSky(ctx, t) {
  blit(ctx, SP.sky, 0, 0, 1);
  // drifting paper clouds
  [[SP.cloud1, 300, 250, 7], [SP.cloud2, 1150, 520, 5], [SP.cloud3, 1700, 860, 6], [SP.cloud1, 600, 930, 4]].forEach(([sp, x, y, v], i) => {
    const xx = ((x + t * v + 400) % (W + 800)) - 400;
    blit(ctx, sp, xx, y, i === 3 ? 0.8 : 1, 0, 0.9);
  });
  for (const s of STARS) {
    const tw = 0.55 + 0.45 * Math.sin(t * s.sp + s.ph);
    ctx.save(); ctx.globalAlpha = 0.35 + 0.65 * tw; ctx.fillStyle = C.mustard;
    if (s.cross) { ctx.fillRect(s.x - s.R * 0.6, s.y - 1, s.R * 1.2, 2); ctx.fillRect(s.x - 1, s.y - s.R * 0.6, 2, s.R * 1.2); }
    else { star5(ctx, s.x, s.y, s.R * (0.8 + 0.2 * tw), s.R * 0.45, s.ph); ctx.fill(); }
    ctx.restore();
  }
  blit(ctx, SP.moon, 1830, 96, 0.9, 0.2);
}

// ---------------- islands ----------------
function house(g, x, by, w, h, wall, roof, seed, o = {}) {
  paper(g, rrPts(x - w / 2, by - h, w, h + 4, 3), wall, { seed, edge: 3.5 });
  paper(g, [[x - w / 2 - 9, by - h + 3], [x, by - h - h * (o.roofH || 0.75)], [x + w / 2 + 9, by - h + 3]], roof, { seed: seed + 1, edge: 3.5 });
  g.fillStyle = C.mustard;
  const ww = Math.max(7, w * 0.17);
  g.fillRect(x - w * 0.3, by - h * 0.72, ww, ww); g.fillRect(x + w * 0.3 - ww, by - h * 0.72, ww, ww);
  if (o.door !== false) { g.fillStyle = '#5a3a3a'; g.fillRect(x - 5, by - 16, 10, 16); }
}
function tree(g, x, by, s, seed) {
  g.fillStyle = C.earth2; g.fillRect(x - 3, by - 20 * s, 6, 20 * s);
  paper(g, ellipsePts(x, by - 30 * s, 17 * s, 19 * s, 24), C.green, { seed, edge: 3 });
}
function islandSprite(i) {
  return sprite(330, 340, 165, 210, (g) => {
    const rock = [[-114, 2], [-92, 38], [-64, 66], [-36, 104], [-4, 128], [22, 98], [56, 74], [94, 36], [114, 2]];
    paper(g, rock, C.earth, { seed: 100 + i, edge: 5, shadow: 22 });
    g.save(); g.globalAlpha = 0.8; paper(g, [[-74, 34], [-44, 74], [-6, 112], [28, 86], [70, 42], [20, 52]], C.earth2, { seed: 110 + i, edge: 0 }); g.restore();
    paper(g, ellipsePts(0, 0, 118, 33, 50), C.grass, { seed: 120 + i, edge: 5 });
    paper(g, ellipsePts(-6, -5, 92, 17, 40), '#94cf78', { seed: 130 + i, edge: 0, tex: 0.6 });
    if (i === 0) {
      tree(g, 72, -2, 1, 141);
      g.fillStyle = C.earth2; g.fillRect(-2, -98, 13, 26);
      house(g, -18, -2, 72, 58, '#f6c9b8', C.coral, 142, { roofH: 0.6 });
    } else if (i === 1) {
      tree(g, -78, 2, 0.9, 151);
      house(g, 62, 0, 44, 34, C.paper, '#237d6c', 152);
      paper(g, rrPts(-14, -128, 44, 130, 3), C.teal, { seed: 153, edge: 4 });
      paper(g, [[-22, -124], [8, -172], [38, -124]], C.navy, { seed: 154, edge: 4 });
      paper(g, ellipsePts(8, -100, 15, 15, 30), C.paper, { seed: 155, edge: 2.5 });
      g.strokeStyle = C.ink; g.lineWidth = 2.5; g.lineCap = 'round';
      g.beginPath(); g.moveTo(8, -100); g.lineTo(8, -110); g.moveTo(8, -100); g.lineTo(15, -97); g.stroke();
      g.fillStyle = C.mustard; g.fillRect(2, -64, 12, 12); g.fillRect(2, -36, 12, 12);
    } else if (i === 2) {
      tree(g, -76, 2, 1, 161);
      house(g, 64, 0, 42, 32, '#f6c9b8', C.lilac, 162);
      paper(g, [[-30, 0], [-18, -92], [18, -92], [30, 0]], C.mustard, { seed: 163, edge: 4 });
      paper(g, ellipsePts(0, -94, 22, 14, 30).filter((p) => p[1] <= -92).concat([[22, -92], [-22, -92]]), C.coral, { seed: 164, edge: 3.5 });
      g.fillStyle = '#5a3a3a'; g.fillRect(-6, -18, 12, 18);
      g.fillStyle = C.paper; g.fillRect(-5, -60, 10, 10);
    } else {
      paper(g, rrPts(-58, -50, 116, 52, 3), C.lilac, { seed: 171, edge: 4 });
      for (let k = -50; k < 50; k += 18) { g.fillStyle = C.lilac; }
      [-46, 46].forEach((x, j) => {
        paper(g, rrPts(x - 19, -104, 38, 106, 3), '#8a68c8', { seed: 172 + j, edge: 4 });
        paper(g, [[x - 26, -100], [x, -142], [x + 26, -100]], C.coral, { seed: 174 + j, edge: 4 });
        g.fillStyle = C.mustard; g.fillRect(x - 6, -84, 12, 14);
      });
      // battlements
      g.fillStyle = C.lilac; for (let k = -24; k <= 24; k += 16) g.fillRect(k - 5, -60, 10, 12);
      g.fillStyle = '#4a2f5a'; g.beginPath(); g.moveTo(-14, 2); g.lineTo(-14, -20); g.arc(0, -20, 14, Math.PI, 0); g.lineTo(14, 2); g.fill();
    }
  }, 2);
}
// live parts of each island (smoke, clock, windmill blades, flags)
function islandLive(ctx, i, x, y, s, t) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  if (i === 0) {
    for (let k = 0; k < 4; k++) {
      const u = ((t * 0.35 + k / 4) % 1), px = 4 + Math.sin(u * 5 + k) * 8 + u * 18, py = -102 - u * 70;
      ctx.globalAlpha = 0.55 * (1 - u); ctx.fillStyle = C.cream;
      ctx.beginPath(); ctx.arc(px, py, 5 + u * 9, 0, 7); ctx.fill();
    }
  } else if (i === 2) {
    ctx.translate(0, -78); ctx.rotate(t * 1.4);
    for (let k = 0; k < 4; k++) {
      ctx.rotate(Math.PI / 2);
      ctx.fillStyle = C.cream; ctx.fillRect(-3, 0, 6, 62);
      ctx.fillStyle = C.paper; ctx.strokeStyle = C.coral; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.rect(3, 14, 15, 46); ctx.fill(); ctx.stroke();
    }
    ctx.fillStyle = C.coral; ctx.beginPath(); ctx.arc(0, 0, 7, 0, 7); ctx.fill();
  } else if (i === 3) {
    [-46, 46].forEach((fx, j) => {
      ctx.strokeStyle = C.cream; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(fx, -140); ctx.lineTo(fx, -168); ctx.stroke();
      ctx.fillStyle = j ? C.mustard : C.teal; ctx.beginPath(); ctx.moveTo(fx, -168);
      for (let q = 0; q <= 6; q++) ctx.lineTo(fx + q * 4, -168 + 5 + Math.sin(t * 6 + q * 0.8 + j) * 2.5 * (q / 6));
      ctx.lineTo(fx, -156); ctx.fill();
    });
  }
  ctx.restore();
}
function badgeSprite(i, label) {
  return sprite(90, 90, 45, 45, (g) => {
    paper(g, ellipsePts(0, 0, 27, 27, 36), CITY[i], { seed: 200 + i, edge: 4.5, shadow: 6 });
    g.font = font('brush', 40); g.fillStyle = CITY_TXT[i]; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(label ?? String(i), 0, 2);
  }, 3);
}

// ---------------- Pip ----------------
function armPath(ctx, sx, sy, a1, a2, L = 17) {
  const ex = sx + Math.sin(a1) * L, ey = sy + Math.cos(a1) * L, hx = ex + Math.sin(a2) * L, hy = ey + Math.cos(a2) * L;
  return [ex, ey, hx, hy];
}
const ARMS = {
  down: [[0.18, 0.1], [-0.12, -0.05]], point: [[0.25, 0.1], [1.35, 1.55]], wave: [[0.2, 0.1], [2.2, 2.9]],
  cheer: [[-2.5, -2.8], [2.5, 2.8]], chin: [[0.2, 0.1], [0.55, -2.6]], hips: [[0.6, -0.6], [0.6, -0.6]],
};
function drawPip(ctx, x, y, s, o = {}) {
  const t = o.t || 0, face = o.face || 1, expr = o.expr || 'happy';
  const walk = o.walk || 0, bob = o.bob ?? Math.sin(t * 2.2) * 1.2;
  let arms = ARMS[o.arms || 'down'];
  ctx.save(); ctx.translate(x, y); ctx.scale(s * face, s);
  if (o.alpha != null) ctx.globalAlpha *= o.alpha;
  if (o.shadow !== false) { ctx.fillStyle = 'rgba(10,12,40,.28)'; ctx.beginPath(); ctx.ellipse(0, 0, 26, 5, 0, 0, 7); ctx.fill(); }
  const legA = Math.sin(walk) * 0.55, hop = walk ? Math.abs(Math.cos(walk)) * 3 : 0;
  ctx.translate(0, -hop + bob * 0.3);
  const wave = o.arms === 'wave' ? Math.sin(t * 9) * 0.35 : 0, swing = walk ? Math.sin(walk) * 0.5 : 0;
  const backArm = [arms[0][0] - swing, arms[0][1] - swing], frontArm = [arms[1][0] + swing + wave, arms[1][1] + swing + wave * 1.4];
  const parts = (pass) => {
    const out = pass === 0, fill = (col) => (out ? C.cream : col);
    const shape = (fn, col) => { fn(); if (out) { ctx.lineWidth = 9; ctx.strokeStyle = C.cream; ctx.lineJoin = 'round'; ctx.stroke(); } ctx.fillStyle = fill(col); ctx.fill(); };
    // backpack
    shape(() => pathPts(ctx, rrPts(-33, -76, 22, 42, 8)), C.coral);
    // legs
    [[-8, -legA], [8, legA]].forEach(([lx, a]) => {
      ctx.save(); ctx.translate(lx, -32); ctx.rotate(a);
      shape(() => pathPts(ctx, rrPts(-7, 0, 14, 30, 6)), '#2b2f5e');
      shape(() => { ctx.beginPath(); ctx.ellipse(3, 30, 10, 6, 0, 0, 7); }, '#4a2f2f');
      ctx.restore();
    });
    // back arm
    const arm = (sx, a) => {
      const [ex, ey, hx, hy] = armPath(ctx, sx, -66, a[0], a[1]);
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.moveTo(sx, -66); ctx.lineTo(ex, ey); ctx.lineTo(hx, hy);
      ctx.lineWidth = out ? 21 : 12; ctx.strokeStyle = out ? C.cream : '#28917d'; ctx.stroke();
      ctx.beginPath(); ctx.arc(hx, hy, out ? 10.5 : 6.5, 0, 7); ctx.fillStyle = fill(C.skin); ctx.fill();
    };
    arm(-10, backArm);
    // coat
    shape(() => { ctx.beginPath(); ctx.moveTo(-19, -74); ctx.quadraticCurveTo(0, -78, 19, -74); ctx.lineTo(26, -30); ctx.quadraticCurveTo(0, -26, -26, -30); ctx.closePath(); }, C.teal);
    if (!out) { ctx.fillStyle = C.cream; ctx.beginPath(); ctx.arc(6, -56, 2.6, 0, 7); ctx.arc(6, -44, 2.6, 0, 7); ctx.fill(); }
    // scarf
    shape(() => pathPts(ctx, rrPts(-20, -80, 40, 12, 6)), C.coral);
    shape(() => pathPts(ctx, rrPts(-18, -74, 10, 24 + Math.sin(t * 4) * 2, 4)), C.coral);
    // hair (back), head
    shape(() => { ctx.beginPath(); ctx.ellipse(-7, -95, 25, 23, 0, 0, 7); }, C.hair);
    shape(() => { ctx.beginPath(); ctx.arc(3, -97, 26, 0, 7); }, C.skin);
    // beanie
    shape(() => { ctx.beginPath(); ctx.ellipse(2, -106, 29, 25, 0, Math.PI, 0); ctx.closePath(); }, C.mustard);
    shape(() => pathPts(ctx, rrPts(-27, -112, 58, 12, 6)), '#e0a63a');
    shape(() => { ctx.beginPath(); ctx.arc(2, -133, 8, 0, 7); }, C.paper);
    arm(12, frontArm);
  };
  parts(0); parts(1);
  // face
  if (o.ghost !== true) {
    const [lx, ly] = o.look || (expr === 'think' ? [3, -3] : [0, 0]);
    const blink = ((t + (o.seed || 0)) % 3.7) < 0.12;
    ctx.fillStyle = C.pink; ctx.globalAlpha *= 0.85;
    ctx.beginPath(); ctx.ellipse(-8, -88, 5.5, 3.6, 0, 0, 7); ctx.ellipse(21, -88, 5.5, 3.6, 0, 0, 7); ctx.fill();
    ctx.globalAlpha /= 0.85;
    ctx.fillStyle = '#1a1530'; ctx.strokeStyle = '#1a1530'; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
    const eyes = [[-1 + lx, -97 + ly], [14 + lx, -97 + ly]];
    if (expr === 'cheer') { eyes.forEach(([ex, ey]) => { ctx.beginPath(); ctx.arc(ex, ey + 2, 4.5, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke(); }); }
    else if (blink) { eyes.forEach(([ex, ey]) => { ctx.beginPath(); ctx.moveTo(ex - 3.5, ey); ctx.lineTo(ex + 3.5, ey); ctx.stroke(); }); }
    else {
      const er = expr === 'wow' ? 4.4 : 3.5;
      eyes.forEach(([ex, ey]) => { ctx.beginPath(); ctx.arc(ex, ey, er, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(ex + 1.2, ey - 1.3, er * 0.34, 0, 7); ctx.fill(); ctx.fillStyle = '#1a1530'; });
    }
    if (expr === 'sad') { ctx.beginPath(); ctx.moveTo(-5, -105); ctx.lineTo(2, -107); ctx.moveTo(11, -107); ctx.lineTo(18, -105); ctx.stroke(); }
    ctx.beginPath();
    if (expr === 'wow') { ctx.ellipse(7, -85, 3.6, 4.6, 0, 0, 7); ctx.stroke(); }
    else if (expr === 'cheer') { ctx.moveTo(0, -88); ctx.quadraticCurveTo(7, -77, 14, -88); ctx.closePath(); ctx.fill(); }
    else if (expr === 'think') { ctx.moveTo(4, -85); ctx.lineTo(11, -86.5); ctx.stroke(); }
    else if (expr === 'sad') { ctx.arc(7, -81, 5, Math.PI * 1.2, Math.PI * 1.8); ctx.stroke(); }
    else { ctx.arc(7, -90, 5.5, Math.PI * 0.2, Math.PI * 0.8); ctx.stroke(); }
  }
  ctx.restore();
}

// paper plane, nose at +x. Optionally carries Pip.
function drawPlane(ctx, x, y, ang, s, o = {}) {
  ctx.save(); ctx.translate(x, y);
  const left = Math.cos(ang) < 0;
  if (left) { ctx.scale(-1, 1); ang = Math.PI - ang; }
  ctx.rotate(ang + Math.sin((o.t || 0) * 5) * 0.04); ctx.scale(s, s);
  if (o.alpha != null) ctx.globalAlpha *= o.alpha;
  const poly = (p, col) => { pathPts(ctx, p); ctx.fillStyle = col; ctx.fill(); };
  ctx.save(); ctx.shadowColor = 'rgba(5,8,30,.35)'; ctx.shadowBlur = 10; ctx.shadowOffsetY = 8;
  poly([[66, 0], [-34, -2], [-46, 20]], '#d6c9ad'); ctx.restore();
  if (o.pip) {
    ctx.save(); ctx.beginPath(); ctx.rect(-80, -200, 200, 196); ctx.clip();
    drawPip(ctx, -8, 26, 0.62, { t: o.t, expr: o.expr || 'happy', arms: o.arms || 'down', shadow: false, seed: 1, ghost: o.ghost });
    ctx.restore();
  }
  poly([[66, 0], [-34, -2], [-22, 9]], '#ece3cc');
  poly([[66, 0], [-50, -26], [-30, -1]], C.paper);
  ctx.strokeStyle = 'rgba(90,80,60,.45)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(66, 0); ctx.lineTo(-30, -1); ctx.stroke();
  // wind lines
  ctx.strokeStyle = 'rgba(247,240,223,.55)'; ctx.lineWidth = 2.5; ctx.lineCap = 'round';
  for (let k = 0; k < 3; k++) { const ph = ((o.t || 0) * 3 + k * 0.33) % 1; ctx.globalAlpha = 0.6 * (1 - ph); ctx.beginPath(); ctx.moveTo(-60 - ph * 40, -14 + k * 12); ctx.lineTo(-84 - ph * 40, -14 + k * 12); ctx.stroke(); }
  ctx.restore();
}

// ---------------- paper props ----------------
function notebookSprite(w, h, seed, o = {}) {
  const pad = 40;
  return sprite(w + pad * 2, h + pad * 2, pad, pad, (g) => {
    const top = [];
    for (let x = 0; x <= w; x += 8) top.push([x, (mulberry32(seed + x)() - 0.5) * 6]);
    const pts = [...top, [w, h], [0, h]];
    const body = paper(g, pts, o.color || C.paper, { seed, edge: 0, shadow: 24, tex: 0.35, smooth: true });
    g.save(); pathPts(g, body); g.clip();
    const sp = o.spacing || 52;
    if (o.rules !== false) {
      g.strokeStyle = C.rule; g.lineWidth = 1.6;
      for (let y = (o.first || 96); y < h - 10; y += sp) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
      g.strokeStyle = C.margin; g.lineWidth = 2; g.beginPath(); g.moveTo(o.margin || 64, 0); g.lineTo(o.margin || 64, h); g.stroke();
    }
    if (o.holes) { g.fillStyle = 'rgba(29,38,103,.9)'; for (let y = 60; y < h - 30; y += 90) { g.beginPath(); g.arc(26, y, 9, 0, 7); g.fill(); } }
    g.restore();
    if (o.tape !== false) {
      [[w * 0.12, -4, -0.3], [w * 0.88, -4, 0.28]].forEach(([tx, ty, a], j) => {
        g.save(); g.translate(tx, ty); g.rotate(a); g.globalAlpha = 0.72;
        paper(g, rrPts(-46, -15, 92, 30, 2), '#f3d27a', { seed: seed + 50 + j, edge: 0 }); g.restore();
      });
    }
  }, 1.25);
}
function tagSprite(label, color = C.paper, ink = C.ink) {
  return sprite(150, 80, 75, 40, (g) => {
    const w = Math.max(64, 16 + label.length * 15);
    const pts = [[-w / 2, -16], [w / 2, -16], [w / 2, 16], [-w / 2, 16], [-w / 2 - 14, 0]];
    paper(g, pts, color, { seed: label.length * 7 + 3, edge: 3, shadow: 6, tex: 0.5 });
    g.fillStyle = 'rgba(29,37,89,.5)'; g.beginPath(); g.arc(-w / 2 - 3, 0, 3.2, 0, 7); g.fill();
    g.font = font('hand', 28); g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(label, 6, 2);
  }, 2.5);
}
function stampSprite(label, color = C.red, size = 46) {
  const g0 = makeCanvas(10, 10).getContext('2d'); g0.font = font('hand', size); const tw = g0.measureText(label).width;
  const w = tw + 44, h = size + 30;
  const sp = sprite(w + 30, h + 30, w / 2 + 15, h / 2 + 15, (g) => {
    g.strokeStyle = color; g.lineWidth = 5; g.strokeRect(-w / 2, -h / 2, w, h);
    g.lineWidth = 2; g.strokeRect(-w / 2 + 7, -h / 2 + 7, w - 14, h - 14);
    g.font = font('hand', size); g.fillStyle = color; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(label, 0, 3);
    g.globalCompositeOperation = 'destination-out'; const r = mulberry32(label.length);
    for (let i = 0; i < 220; i++) { g.globalAlpha = 0.25 + r() * 0.5; g.fillRect(-w / 2 + r() * w, -h / 2 + r() * h, 1 + r() * 3, 1 + r() * 2); }
  }, 2);
  return sp;
}
function stamp(ctx, label, x, y, t0, t, o = {}) {
  if (t < t0) return;
  const u = clamp((t - t0) / 0.22), s = lerp(1.8, 1, Ease.out(u)) * (o.s || 1), a = (o.alpha ?? 1) * u;
  blit(ctx, cached('stamp' + label + (o.color || ''), () => stampSprite(label, o.color || '#ff7d6b', o.size || 46)), x, y, s, o.rot ?? -0.12, a * 0.92);
}
function stickySprite(w, h, color, seed) {
  return sprite(w + 60, h + 60, 30, 30, (g) => {
    paper(g, rrPts(0, 0, w, h, 4), color, { seed, edge: 0, shadow: 18, tex: 0.7 });
    g.save(); g.translate(w / 2, -2); g.rotate(-0.05); g.globalAlpha = 0.65; paper(g, rrPts(-50, -14, 100, 28, 2), '#f7f0df', { seed: seed + 1, edge: 0 }); g.restore();
  }, 1.5);
}
function nodeSprite(i) {
  return sprite(110, 110, 55, 55, (g) => {
    paper(g, ellipsePts(0, 0, 36, 36, 40), CITY[i], { seed: 300 + i, edge: 5, shadow: 10 });
    g.font = font('brush', 50); g.fillStyle = CITY_TXT[i]; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(i), 0, 3);
  }, 2);
}
function cardSprite(w, h, i, val) { // ledger price card: city label + value
  return sprite(w + 30, h + 30, 15, 15, (g) => {
    paper(g, rrPts(0, 0, w, h, 6), C.paper, { seed: 400 + i * 7 + String(val).length, edge: 0, shadow: 8, tex: 0.4 });
    g.fillStyle = CITY[i]; g.fillRect(0, 0, w, 24);
    g.font = font('hand', 21); g.fillStyle = CITY_TXT[i]; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('city ' + i, w / 2, 13);
    g.font = font('hand', val === '∞' ? 50 : 42); g.fillStyle = val === '?' ? C.gray : C.ink; g.fillText(String(val), w / 2, 24 + (h - 24) / 2 + 3);
  }, 2);
}
function initArt() {
  SP.sky = skySprite();
  SP.cloud1 = cloudSprite(61, 300); SP.cloud2 = cloudSprite(62, 220); SP.cloud3 = cloudSprite(63, 260);
  SP.moon = moonSprite();
  SP.island = [0, 1, 2, 3].map(islandSprite);
  SP.badge = [0, 1, 2, 3].map((i) => badgeSprite(i));
  SP.node = [0, 1, 2, 3].map(nodeSprite);
  SP.note1 = notebookSprite(560, 760, 701, {});
  SP.code = notebookSprite(990, 830, 702, { spacing: 42, first: 100, margin: 56 });
  SP.qcard = notebookSprite(1160, 210, 703, { spacing: 50, first: 74 });
  SP.postcard = notebookSprite(1120, 720, 704, { rules: false, color: '#f6ecd6' });
  SP.sticky = stickySprite(420, 300, '#f6d873', 705);
  SP.chapter = notebookSprite(980, 400, 706, { spacing: 60, first: 110 });
  initStars();
}
