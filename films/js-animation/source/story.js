// story.js: the film. Every layer is a pure function of time t (seconds),
// so any frame can be rendered on its own, in any order, by any worker.
'use strict';
let T = {}, TOTAL = 0, CAPS = [], SFX = [], SHAKES = [];
const CH_TITLES = ['', 'The problem', 'Brute force', 'The intuition', 'Every approach', 'Code + dry run'];
const at = (id, off = 0) => T[id].start + off;
const endOf = (id) => T[id].end;
const inS = (t, id) => t >= T[id].start && t < T[id].end;
const sfx = (t, type, v = 1) => SFX.push({ t: +t.toFixed(3), type, v });

// Example 1 map: city positions (map units) and flights [from, to, price]
const CP = [[-420, 80], [-60, -240], [0, 240], [420, -20]];
const EDGES = [[0, 1, 100], [1, 2, 100], [2, 0, 100], [1, 3, 600], [2, 3, 200]];

// ============================================================ map
function mapXf(t) {
  const [x, y, s] = track(t, [
    [0, 1632, 512, 1.6], [at('c1_cities', 0.3), 1632, 512, 1.6], [at('c1_cities', 3.2), 1290, 500, 1],
    [at('c2_tree', 0.3), 1290, 500, 1], [at('c2_tree', 2.0), 1600, 300, 0.5],
    [at('c4_brute', 0.4), 1600, 300, 0.5], [at('c4_brute', 2.2), 1500, 770, 0.42],
    [at('c5_init', 0.4), 1500, 770, 0.42], [at('c5_init', 2.2), 1460, 300, 0.5],
    [at('c5_end', 2.6), 1460, 300, 0.5], [at('c5_end', 4.6), 1290, 520, 1],
  ]);
  const a = 1 - 0.78 * env(t, at('c1_ex2', 0.2), endOf('c1_ex2') - 0.3, 0.6, 0.6);
  return { x, y, s, a };
}
function cityPos(i, t, M = mapXf(t)) {
  const b = Math.sin(t * 0.9 + i * 1.7) * 5, bx = Math.cos(t * 0.6 + i) * 2;
  return [M.x + (CP[i][0] + bx) * M.s, M.y + (CP[i][1] + b) * M.s];
}
function cityPop(i, t) { return i === 0 ? 1 : P(t, at('c1_cities', 1.2 + 0.5 * i), 0.55, Ease.back); }
function edgeGeom(a, b, s, bend = 0.14, gapA = 80, gapB = 88) {
  a = [a[0], a[1] - 30 * s]; b = [b[0], b[1] - 30 * s];
  let dx = b[0] - a[0], dy = b[1] - a[1]; const L = Math.hypot(dx, dy); dx /= L; dy /= L;
  const p0 = [a[0] + dx * gapA * s, a[1] + dy * gapA * s], p1 = [b[0] - dx * gapB * s, b[1] - dy * gapB * s];
  const c = [(p0[0] + p1[0]) / 2 + dy * L * bend, (p0[1] + p1[1]) / 2 - dx * L * bend];
  const pts = quadPts(p0, c, p1, 36);
  const mid = polyAt(pts, 0.5), tag = [mid[0] + dy * 26 * s * Math.sign(bend), mid[1] - dx * 26 * s * Math.sign(bend)];
  return { pts, tag };
}
function edgeAt(e, t, M = mapXf(t)) { return edgeGeom(cityPos(EDGES[e][0], t, M), cityPos(EDGES[e][1], t, M), M.s); }
function edgeProg(e, t) { return P(t, at('c1_flights', 1.6 + e * 1.9), 1.25, Ease.inOut); }
function arrowHead(ctx, pts, s, color, alpha = 1) {
  const n = pts.length - 1, a = pts[n], b = pts[n - 2], ang = Math.atan2(a[1] - b[1], a[0] - b[0]), L = 15 * s + 3;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.strokeStyle = color; ctx.lineWidth = 4 * s + 1; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.moveTo(a[0] - Math.cos(ang - 0.55) * L, a[1] - Math.sin(ang - 0.55) * L); ctx.lineTo(a[0], a[1]);
  ctx.lineTo(a[0] - Math.cos(ang + 0.55) * L, a[1] - Math.sin(ang + 0.55) * L); ctx.stroke(); ctx.restore();
}
function hlLine(ctx, pts, prog, color, s, alpha = 1, dash = null) {
  if (prog <= 0 || alpha <= 0) return;
  ctx.save(); ctx.shadowColor = color; ctx.shadowBlur = 14;
  wobbleLine(ctx, pts, prog, { color, width: 8 * s + 1.5, alpha, dash });
  ctx.restore();
}
// which flights glow, per scene
function mapHighlights(t) {
  const H = [];
  const leg = (e, t0, d) => P(t, t0, d, Ease.inOut);
  // route A (coral) and ghost route B (red, dashed)
  if (t >= at('c1_routeA') && t < at('c2_tree', 1)) {
    const fade = 1 - P(t, at('c1_routeB', 11), 1.2) * 0.7, gone = 1 - P(t, at('c2_tree', 0), 0.8);
    H.push({ e: 0, c: C.coral, p: leg(0, at('c1_routeA', 0.95), 1.65), a: fade * gone });
    H.push({ e: 3, c: C.coral, p: leg(3, at('c1_routeA', 3.3), 1.7), a: fade * gone });
  }
  if (t >= at('c1_routeB') && t < at('c2_tree', 1)) {
    const a = (1 - P(t, at('c1_routeB', 8), 1.2)) * 0.9;
    [[0, 0.6], [1, 2.6], [4, 4.6]].forEach(([e, o]) => H.push({ e, c: C.red, p: leg(e, at('c1_routeB', o), 1.6), a, dash: [14, 10] }));
  }
  // Q3: the five flights examined in order; Q4: in-place chain 0->1->2->3
  if (inS(t, 'c3_a3')) Q3_CHECKS.forEach((c, j) => { const t0 = at('c3_a3', 2.0 + j * 1.9); H.push({ e: c.e, c: c.ok ? C.mustard : C.gray, p: P(t, t0, 0.6), a: 1 - P(t, t0 + 1.6, 0.3) }); });
  if (inS(t, 'c3_a4')) {
    Q4_STEPS.forEach((c) => { const t0 = at('c3_a4', c.t); H.push({ e: c.e, c: c.chain ? C.red : C.gray, p: P(t, t0, 0.6), a: c.chain ? 1 - P(t, at('c3_a4', 10.5), 0.6) : 1 - P(t, t0 + 1.2, 0.3) }); });
  }
  // chapter 4: one animation per approach
  if (inS(t, 'c4_brute')) { const k = Math.floor((t - at('c4_brute', 3)) / 0.45); if (k >= 0) H.push({ e: k % 5, c: C.mustard, p: 1, a: 0.9 }); }
  if (inS(t, 'c4_memo')) [0, 3].forEach((e, j) => H.push({ e, c: C.teal, p: P(t, at('c4_memo', 1.5 + j * 1.2), 1), a: 1 }));
  if (inS(t, 'c4_dij')) [0, 1, 4].forEach((e, j) => H.push({ e, c: C.red, p: P(t, at('c4_dij', 1.0 + j * 0.9), 0.8), a: 1 - P(t, at('c4_dij', 8.5), 0.8) }));
  if (inS(t, 'c4_dij')) [0, 3].forEach((e, j) => H.push({ e, c: C.teal, p: P(t, at('c4_dij', 9.2 + j * 0.8), 0.7), a: 1 }));
  if (inS(t, 'c4_bf')) {
    [1.2, 3.0].forEach((o) => [0, 1, 2, 3, 4].forEach((e) => H.push({ e, c: C.mustard, p: 1, a: env(t, at('c4_bf', o), at('c4_bf', o + 0.9), 0.2, 0.4) })));
    [0, 3].forEach((e, j) => H.push({ e, c: C.mustard, p: P(t, at('c4_bf', 5 + j * 0.8), 0.7), a: 1 }));
  }
  // chapter 5 dry run: the flight being checked
  DRY.forEach((c) => { if (t >= c.t0 - 0.05 && t < c.t0 + c.d) H.push({ e: c.e, c: c.ok ? C.mustard : C.gray, p: P(t, c.t0, 0.45), a: 1 - P(t, c.t0 + c.d - 0.3, 0.3) }); });
  if (inS(t, 'c5_end')) [[0, 5.0, 1.4], [3, 6.8, 1.4]].forEach(([e, o, d]) => H.push({ e, c: C.coral, p: P(t, at('c5_end', o), d), a: 1 }));
  return H;
}
function drawMap(ctx, t) {
  if (t >= at('c5_end') + T.c5_end.dur) return;
  const M = mapXf(t); if (M.a <= 0.01) return;
  ctx.save(); ctx.globalAlpha = M.a;
  const order = [1, 3, 0, 2];
  for (const i of order) {
    const pop = cityPop(i, t); if (pop <= 0.01) continue;
    const [x, y] = cityPos(i, t, M);
    blit(ctx, SP.island[i], x, y, M.s * pop);
    islandLive(ctx, i, x, y, M.s * pop, t);
  }
  // flights
  for (let e = 0; e < 5; e++) {
    const pr = edgeProg(e, t); if (pr <= 0) continue;
    const g = edgeAt(e, t, M);
    wobbleLine(ctx, g.pts, pr, { color: C.cream, width: 3.4 * M.s + 0.8, dash: [12 * M.s + 2, 10 * M.s + 2], dashOffset: -t * 22 * M.s, alpha: 0.85 });
    if (pr >= 1) arrowHead(ctx, g.pts, M.s, C.cream, 0.9);
  }
  for (const h of mapHighlights(t)) {
    const g = edgeAt(h.e, t, M);
    hlLine(ctx, g.pts, h.p, h.c, M.s, h.a, h.dash ? h.dash.map((d) => d * M.s + 2) : null);
    if (h.p >= 1) arrowHead(ctx, g.pts, M.s, h.c, h.a);
  }
  for (let e = 0; e < 5; e++) {
    const k = P(t, at('c1_flights', 1.6 + e * 1.9 + 1.0), 0.4, Ease.back); if (k <= 0) continue;
    const g = edgeAt(e, t, M);
    blit(ctx, cached('tag' + EDGES[e][2], () => tagSprite(String(EDGES[e][2]))), g.tag[0], g.tag[1], Math.max(M.s, 0.62) * k);
  }
  // badges, src/dst labels, destination star
  for (let i = 0; i < 4; i++) {
    const pop = cityPop(i, t); if (pop <= 0.01) continue;
    const [x, y] = cityPos(i, t, M), bs = Math.max(M.s, 0.55) * pop;
    blit(ctx, SP.badge[i], x, y + 58 * M.s, bs);
  }
  const lab = (i, s, t0) => { const k = P(t, t0, 0.4, Ease.back); if (k <= 0) return; const [x, y] = cityPos(i, t, M); text(ctx, s, x, y + 58 * M.s + 52 * Math.max(M.s, 0.55), { size: 34 * Math.max(M.s, 0.6), align: 'center', color: C.mustard, stroke: 6, strokeColor: C.sky3, alpha: k }); };
  lab(0, 'src', at('c1_sdk', 0.8)); lab(3, 'dst', at('c1_sdk', 2.6));
  const ks = P(t, at('c1_sdk', 2.6), 0.6, Ease.back);
  if (ks > 0) {
    const [x, y] = cityPos(3, t, M);
    ctx.save(); ctx.fillStyle = C.mustard; ctx.strokeStyle = C.cream; ctx.lineWidth = 3;
    star5(ctx, x, y - 200 * M.s, 22 * M.s * ks + 2, 10 * M.s * ks + 1, Math.sin(t * 1.5) * 0.2); ctx.fill(); ctx.stroke(); ctx.restore();
  }
  drawMapExtras(ctx, t, M);
  ctx.restore();
}
function burst(ctx, x, y, t, t0, R = 60, color = C.mustard) {
  const u = (t - t0) / 0.7; if (u < 0 || u > 1) return;
  ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = 4; ctx.lineCap = 'round'; ctx.globalAlpha *= 1 - u;
  for (let k = 0; k < 10; k++) { const a = (k / 10) * 6.283 + 0.3, r0 = R * (0.4 + Ease.out(u) * 0.8), r1 = r0 + 18 * (1 - u); ctx.beginPath(); ctx.moveTo(x + Math.cos(a) * r0, y + Math.sin(a) * r0); ctx.lineTo(x + Math.cos(a) * r1, y + Math.sin(a) * r1); ctx.stroke(); }
  ctx.restore();
}
// labels that live on the map: stop markers, costs, stamps, BFS ripples, Dijkstra trap
function drawMapExtras(ctx, t, M) {
  const s = Math.max(M.s, 0.6);
  const note = (i, str, t0, t1, color, dy = -150) => {
    const a = env(t, t0, t1, 0.35, 0.4); if (a <= 0) return; const [x, y] = cityPos(i, t, M);
    text(ctx, str, x + 70 * M.s, y + dy * M.s, { size: 34 * s, color, stroke: 6, strokeColor: C.sky3, alpha: a, reveal: P(t, t0, 0.4) });
  };
  if (t < at('c2_tree', 1)) {
    const A = 'c1_routeA', B = 'c1_routeB';
    note(1, 'stop 1', at(A, 2.6), at(B, 0.3), C.cream, 75);
    if (t >= at(A, 5.0)) { const [x, y] = cityPos(3, t, M); burst(ctx, x, y - 60, t, at(A, 5.1), 70); }
    const k = P(t, at(A, 5.2), 0.45, Ease.back) * (1 - P(t, at(B, 11), 0.8));
    if (k > 0) { const [x, y] = cityPos(3, t, M); blit(ctx, cached('tag700g', () => tagSprite('700 ✓', '#c9ecc4')), x - 200, y - 130, 1.15 * k); }
    note(1, 'stop 1', at(B, 2.2), at(B, 8), '#ff9d8a', 75);
    note(2, 'stop 2', at(B, 4.2), at(B, 8), '#ff9d8a', 75);
    const k2 = P(t, at(B, 6.2), 0.45, Ease.back) * (1 - P(t, at(B, 11), 0.8));
    if (k2 > 0) { const [x, y] = cityPos(3, t, M); blit(ctx, cached('tag400r', () => tagSprite('400', '#f6c6bd')), x + 140, y + 30, 1.15 * k2); }
    if (t < at(B, 11.5)) { const [x, y] = cityPos(3, t, M); stamp(ctx, '2 stops > k', x - 40, y + 205, at(B, 6.8), t, { alpha: 1 - P(t, at(B, 10.8), 0.6), size: 40 }); }
  }
  // BFS ripples: level 1 reaches city 1, level 2 reaches cities 2 and 3
  if (inS(t, 'c4_bfs')) {
    [[0, 1.5], [1, 3.5]].forEach(([i, o]) => {
      for (let r = 0; r < 2; r++) {
        const u = (t - at('c4_bfs', o) - r * 0.35) / 1.4; if (u < 0 || u > 1) continue;
        const [x, y] = cityPos(i, t, M); ctx.save(); ctx.strokeStyle = C.mustard; ctx.lineWidth = 4; ctx.globalAlpha *= (1 - u);
        ctx.beginPath(); ctx.ellipse(x, y, 40 + u * 330 * M.s, (40 + u * 330 * M.s) * 0.55, 0, 0, 7); ctx.stroke(); ctx.restore();
      }
    });
    [[1, 'level 1', 2.2], [2, 'level 2', 4.2], [3, 'level 2', 4.4]].forEach(([i, s2, o]) => note(i, s2, at('c4_bfs', o), endOf('c4_bfs'), C.mustard, -10));
  }
  if (inS(t, 'c4_dij')) {
    const [x, y] = cityPos(3, t, M);
    const k = P(t, at('c4_dij', 3.6), 0.4, Ease.back) * (1 - P(t, at('c4_dij', 8.6), 0.5));
    if (k > 0) blit(ctx, cached('tagD400', () => tagSprite('400 · 3 flights', '#f6c6bd')), x - 40, y - 150, k);
    stamp(ctx, 'locked too early', x - 60, y - 70, at('c4_dij', 4.6), t, { size: 30, alpha: 1 - P(t, at('c4_dij', 8.6), 0.5) });
    const k2 = P(t, at('c4_dij', 10.8), 0.4, Ease.back);
    if (k2 > 0) blit(ctx, cached('tagD700', () => tagSprite('700 · 2 flights ✓', '#c9ecc4')), x - 60, y - 150, k2);
  }
}

// ============================================================ Pip
function hop(p0, p1, u, h) { return { x: lerp(p0.x, p1.x, u), y: lerp(p0.y, p1.y, u) - Math.sin(Math.PI * u) * h, s: lerp(p0.s, p1.s, u) }; }
function onCity(i, dx, t, M = mapXf(t)) { const [x, y] = cityPos(i, t, M); return { x: x + dx * M.s, y: y - 2 * M.s, s: M.s }; }
function flight(t, legs, M) { // legs: [[edge, t0, t1]]; returns plane pose or null
  for (let j = 0; j < legs.length; j++) {
    const [e, t0, t1] = legs[j], next = legs[j + 1];
    if (t >= t0 && t <= t1) { const g = edgeAt(e, t, M), [x, y, a] = polyAt(g.pts, Ease.inOut((t - t0) / (t1 - t0))); return { x, y, ang: a }; }
    if (next && t > t1 && t < next[1]) { const g = edgeAt(e, t, M), [x, y, a] = polyAt(g.pts, 1); return { x, y: y + Math.sin(t * 4) * 3, ang: a * 0.3 }; }
  }
  return null;
}
const CH3_PIP = { x: 1610, y: 935, s: 1.45 }, CH4_PIP = { x: 250, y: 938, s: 1.25 }, TREE_PIP = { x: 560, y: 268, s: 1 };
function pipPose(t) {
  const M = mapXf(t), A = 'c1_routeA';
  if (t < at(A, 0.6)) {
    const dx = lerp(-14, 42, P(t, 0.8, 2.2, Ease.inOut));
    let arms = 'down', expr = 'happy', look = null;
    if (t > 3.3 && t < 6.6) arms = 'wave';
    if (inS(t, 'c1_flights')) look = [3, -3];
    if (t > at('c1_sdk', 0.8) && t < at('c1_sdk', 5)) arms = 'point';
    return { ...onCity(0, dx, t, M), face: 1, walk: t > 0.8 && t < 3.0 ? t * 9 : 0, arms, expr, look };
  }
  if (t < at(A, 5.4)) {
    const legs = [[0, at(A, 0.95), at(A, 2.6)], [3, at(A, 3.3), at(A, 5.0)]];
    if (t < at(A, 0.95)) { const p0 = onCity(0, 42, t, M), g = edgeAt(0, t, M).pts[0], u = P(t, at(A, 0.6), 0.35); return { ...hop(p0, { x: g[0], y: g[1] + 14 * M.s, s: M.s }, u, 30), face: 1, expr: 'cheer', arms: 'down', plane: u > 0.5 ? { ang: -0.5 } : null }; }
    const f = flight(t, legs, M);
    if (f) return { x: f.x, y: f.y, s: M.s, plane: { ang: f.ang }, expr: 'cheer' };
    const g = edgeAt(3, t, M).pts.at(-1), p1 = onCity(3, -6, t, M), u = P(t, at(A, 5.0), 0.4);
    return { ...hop({ x: g[0], y: g[1] + 14 * M.s, s: M.s }, p1, u, 26), face: 1, expr: 'cheer', arms: 'cheer' };
  }
  const B = 'c1_routeB';
  if (t < at('c2_tree', 0.4)) {
    let expr = 'happy', arms = 'down', face = -1;
    if (t < at(B, 0.5)) { expr = 'cheer'; arms = 'cheer'; }
    if (t > at(B, 6.6) && t < at(B, 8.4)) expr = 'wow';
    if (t > at(B, 8.6) && t < at(B, 10.5)) { expr = 'cheer'; arms = 'cheer'; }
    return { ...onCity(3, -6, t, M), face, expr, arms };
  }
  if (t < at('c3_intro', 0.4)) {
    const C2 = 'c2_cut';
    let expr = 'happy', arms = 'down', look = null;
    if (inS(t, 'c2_tree') && t > at('c2_tree', 2)) { expr = 'happy'; look = [3, 2]; }
    if (t > at(C2, 1.8) && t < at(C2, 3.4)) expr = 'wow';
    if (t > at(C2, 5.0) && t < at(C2, 8)) { expr = 'cheer'; arms = 'cheer'; }
    if (t > at('c2_cost', 3) && t < at('c2_cost', 9)) expr = 'wow';
    if (t < at('c2_tree', 1.8)) { const u = P(t, at('c2_tree', 0.4), 1.4), p0 = onCity(3, -6, t, M); return { ...hop(p0, TREE_PIP, u, 160), face: -1, expr: 'cheer', arms: 'cheer' }; }
    return { ...TREE_PIP, face: 1, expr, arms, look };
  }
  if (t < at('c4_brute', 0.6)) {
    if (t < at('c3_intro', 1.8)) { const u = P(t, at('c3_intro', 0.4), 1.4); return { ...hop(TREE_PIP, CH3_PIP, u, 200), face: 1, expr: 'happy', arms: 'down' }; }
    let expr = 'happy', arms = 'down', look = null;
    for (const q of ['c3_q1', 'c3_q2', 'c3_q3', 'c3_q4']) if (inS(t, q)) { expr = 'think'; arms = 'chin'; if (t > endOf(q) - T[q].think) look = [4, -5]; }
    for (const a of ['c3_a1', 'c3_a2', 'c3_a3', 'c3_a4']) if (inS(t, a)) { arms = t - at(a) < 6 ? 'point' : 'down'; expr = t - at(a) < 1.2 ? 'cheer' : 'happy'; }
    if (inS(t, 'c3_a4') && t > at('c3_a4', 7.4) && t < at('c3_a4', 10)) expr = 'wow';
    return { ...CH3_PIP, face: -1, expr, arms, look };
  }
  if (t < at('c5_init', 0.6)) {
    if (t < at('c4_brute', 1.8)) { const u = P(t, at('c4_brute', 0.6), 1.2); return { ...hop(CH3_PIP, CH4_PIP, u, 220), face: -1, expr: 'happy', arms: 'down' }; }
    let expr = 'happy', arms = 'point';
    if (inS(t, 'c4_dij') && t > at('c4_dij', 3) && t < at('c4_dij', 8)) expr = 'wow';
    if (inS(t, 'c4_bf') && t > at('c4_bf', 6)) { expr = 'cheer'; arms = 'cheer'; }
    return { ...CH4_PIP, face: 1, expr, arms };
  }
  const E = 'c5_end';
  if (t < at(E, 4.7)) {
    if (t < at('c5_init', 2.2)) { const u = P(t, at('c5_init', 0.6), 1.6); return { ...hop(CH4_PIP, onCity(0, 40, t, M), u, 260), face: 1, expr: 'cheer', arms: 'down' }; }
    return { ...onCity(0, 40, t, M), face: 1, expr: inS(t, E) ? 'cheer' : 'happy', arms: inS(t, E) && t > at(E, 0.5) ? 'cheer' : 'down', look: [3, -2] };
  }
  const legs = [[0, at(E, 5.0), at(E, 6.4)], [3, at(E, 6.8), at(E, 8.2)]];
  if (t < at(E, 5.0)) { const p0 = onCity(0, 40, t, M), g = edgeAt(0, t, M).pts[0], u = P(t, at(E, 4.7), 0.3); return { ...hop(p0, { x: g[0], y: g[1] + 14 * M.s, s: M.s }, u, 30), face: 1, expr: 'cheer', plane: u > 0.5 ? { ang: -0.5 } : null }; }
  const f = flight(t, legs, M);
  if (f) return { x: f.x, y: f.y, s: M.s, plane: { ang: f.ang }, expr: 'cheer' };
  const g = edgeAt(3, t, M).pts.at(-1), u = P(t, at(E, 8.2), 0.4);
  return { ...hop({ x: g[0], y: g[1] + 14 * M.s, s: M.s }, onCity(3, -6, t, M), u, 26), face: 1, expr: 'cheer', arms: 'cheer' };
}
function drawPipLayer(ctx, t) {
  const p = pipPose(t); const hide = env(t, at('c1_ex2', 0.1), endOf('c1_ex2') - 0.2, 0.4, 0.4);
  ctx.save(); ctx.globalAlpha *= 1 - hide;
  if (p.plane) drawPlane(ctx, p.x, p.y, p.plane.ang, p.s * 1.05, { pip: true, t, expr: p.expr });
  else drawPip(ctx, p.x, p.y, p.s, { t, face: p.face, expr: p.expr, arms: p.arms, walk: p.walk, look: p.look, seed: 0.7 });
  ctx.restore();
  // ghost Pip for the too-many-stops route
  const B = 'c1_routeB';
  if (t > at(B, 0.3) && t < at(B, 7.4)) {
    const M = mapXf(t), f = flight(t, [[0, at(B, 0.6), at(B, 2.2)], [1, at(B, 2.6), at(B, 4.2)], [4, at(B, 4.6), at(B, 6.2)]], M);
    const a = env(t, at(B, 0.3), at(B, 6.6), 0.3, 0.6) * 0.55;
    if (f) drawPlane(ctx, f.x, f.y, f.ang, M.s * 1.05, { pip: true, t, alpha: a, expr: 'happy' });
    else { const g = edgeAt(4, t, M).pts.at(-1); drawPlane(ctx, g[0], g[1], -0.3, M.s * 1.05, { pip: true, t, alpha: a, expr: 'sad' }); }
  }
}

// ============================================================ notebook (chapter 1)
const NB_X = 70, NB_Y = 112;
function nbLines() {
  const F = 'c1_flights', S = 'c1_sdk', B = 'c1_routeB';
  const L = [
    { s: 'n = 4', x: 96, row: 0, t: at('c1_cities', 2.4) },
    { s: 'flights:', x: 96, row: 1, t: at(F, 0.5) },
    ...EDGES.map(([u, v, w], i) => ({ s: `[${u}, ${v}, ${w}]`, x: 140, row: 2 + i, t: at(F, 1.6 + i * 1.9) })),
    { s: 'src = 0', x: 96, row: 7, t: at(S, 0.8) },
    { s: 'dst = 3', x: 300, row: 7, t: at(S, 2.6) },
    { s: 'k = 1', x: 96, row: 8, t: at(S, 5.0) },
    { s: '(max stops)', x: 210, row: 8, t: at(S, 5.6), size: 30, color: C.gray },
    { s: 'answer = 700', x: 96, row: 10, t: at(B, 8.6), color: C.ink },
    { s: 'no route?  -1', x: 96, row: 11, t: at(B, 10.6), size: 34, color: C.gray },
  ];
  const X = 'c1_ex2';
  const L2 = [
    { s: 'Example 2', x: 96, row: 0, t: at(X, 0.7), f: 'brush', size: 46, color: C.coral },
    { s: 'n = 3', x: 96, row: 1, t: at(X, 1.2) },
    { s: '[0, 1, 100]', x: 140, row: 2, t: at(X, 1.6) }, { s: '[1, 2, 100]', x: 140, row: 3, t: at(X, 1.9) }, { s: '[0, 2, 500]', x: 140, row: 4, t: at(X, 2.2) },
    { s: 'src = 0   dst = 2', x: 96, row: 5, t: at(X, 2.6) },
    { s: 'k = 1  →  200', x: 96, row: 7, t: at(X, 6.4), color: C.ink },
    { s: 'k = 0  →  500', x: 96, row: 9, t: at(X, 10.0), color: C.ink },
  ];
  return { L, L2 };
}
let NB;
function drawNotebook(ctx, t) {
  const tin = at('c1_cities', 0.1), tout = at('c2_tree', 0.1);
  if (t < tin || t > tout + 1.2) return;
  const x = NB_X + lerp(-760, 0, P(t, tin, 0.9, Ease.out5)) + lerp(0, -760, P(t, tout, 0.9, Ease.in));
  const rot = -0.018 + lerp(-0.08, 0, P(t, tin, 0.9, Ease.out));
  // page turn for example 2: squash around the left edge
  const ft = at('c1_ex2', 0.15), u = (t - ft) / 0.6, sx = u > 0 && u < 1 ? Math.abs(Math.cos(u * Math.PI)) : 1, page2 = u >= 0.5;
  ctx.save(); ctx.translate(x, NB_Y); ctx.rotate(rot); ctx.scale(Math.max(sx, 0.02), 1);
  blit(ctx, SP.note1, 0, 0);
  const lines = page2 ? NB.L2 : NB.L;
  const F = 'c1_flights';
  // marker on the flight being drawn
  if (!page2) EDGES.forEach((_, i) => { const t0 = at(F, 1.6 + i * 1.9); const a = env(t, t0, t0 + 1.9, 0.2, 0.3); if (a > 0) { ctx.save(); ctx.globalAlpha = a; highlighter(ctx, 128, 96 + (2 + i) * 52 - 40, 190, 38, P(t, t0, 0.4)); ctx.restore(); } });
  for (const l of lines) {
    const r = P(t, l.t, 0.7, Ease.lin); if (r <= 0) continue;
    text(ctx, l.s, l.x, 96 + l.row * 52 - 9, { f: l.f || 'hand', size: l.size || 40, color: l.color || C.pen, reveal: r });
  }
  if (!page2) penCircle(ctx, 190, 96 + 10 * 52 - 22, 120, 32, P(t, at('c1_routeB', 9.3), 0.8), { seed: 4 });
  if (page2) { penCircle(ctx, 200, 96 + 7 * 52 - 22, 125, 30, P(t, at('c1_ex2', 7.0), 0.7), { seed: 6, color: C.teal }); penCircle(ctx, 200, 96 + 9 * 52 - 22, 125, 30, P(t, at('c1_ex2', 10.6), 0.7), { seed: 8, color: C.teal }); }
  ctx.restore();
}

// ============================================================ example 2 postcard
const PC = { x: 700, y: 150, cities: [[230, 470], [560, 290], [890, 470]], edges: [[0, 1, 100, 0.14], [1, 2, 100, 0.14], [0, 2, 500, -0.16]] };
function drawPostcard(ctx, t) {
  const X = 'c1_ex2', tin = at(X, 0.3), tout = endOf(X) - 0.1;
  if (t < tin || t > tout + 1) return;
  const x = PC.x + lerp(1300, 0, P(t, tin, 0.9, Ease.out5)) + lerp(0, 1400, P(t, tout, 0.9, Ease.in));
  ctx.save(); ctx.translate(x, PC.y); ctx.rotate(0.012);
  blit(ctx, SP.postcard, 0, 0);
  // little night-sky window inside the card
  ctx.save(); pathPts(ctx, rrPts(30, 140, 1060, 450, 14)); ctx.fillStyle = C.sky; ctx.fill(); ctx.clip(); texture(ctx, [30, 140, 1090, 590], 0.8, 77);
  STARS.slice(0, 26).forEach((s) => { ctx.fillStyle = C.mustard; ctx.globalAlpha = 0.4 + 0.4 * Math.sin(t * s.sp + s.ph); star5(ctx, 40 + (s.x % 1040), 150 + (s.y % 420), s.R * 0.8, s.R * 0.35); ctx.fill(); });
  ctx.globalAlpha = 1;
  const s = 0.62, cp = (i) => [PC.cities[i][0], PC.cities[i][1] + Math.sin(t * 0.9 + i * 1.7) * 3];
  PC.cities.forEach((c, i) => { const k = P(t, at(X, 1.0 + i * 0.3), 0.5, Ease.back); const [cx, cy] = cp(i); blit(ctx, SP.island[i], cx, cy, s * k); islandLive(ctx, i, cx, cy, s * k, t); });
  const geo = PC.edges.map(([u, v, , b]) => edgeGeom(cp(u), cp(v), s, b, 90, 96));
  geo.forEach((g, j) => {
    const pr = P(t, at(X, 1.7 + j * 0.45), 0.8); if (pr <= 0) return;
    const dim = j < 2 ? 1 - 0.6 * P(t, at(X, 7.2), 0.5) : 1;
    wobbleLine(ctx, g.pts, pr, { color: C.cream, width: 3.2, dash: [10, 9], dashOffset: -t * 16, alpha: 0.85 * dim });
    if (pr >= 1) arrowHead(ctx, g.pts, s, C.cream, 0.9 * dim);
  });
  // route k=1 (0->1->2) then k=0 (0->2)
  const legs1 = [[0, at(X, 3.4), at(X, 4.6)], [1, at(X, 5.0), at(X, 6.2)]], leg0 = [[2, at(X, 8.0), at(X, 9.8)]];
  [[0, 3.4, 1.2], [1, 5.0, 1.2]].forEach(([j, o, d]) => hlLine(ctx, geo[j].pts, P(t, at(X, o), d), C.coral, s, 1 - P(t, at(X, 7.2), 0.5)));
  hlLine(ctx, geo[2].pts, P(t, at(X, 8.0), 1.8), C.teal, s, 1);
  geo.forEach((g, j) => { const k = P(t, at(X, 2.4 + j * 0.45), 0.4, Ease.back); if (k > 0) blit(ctx, cached('tag' + PC.edges[j][2], () => tagSprite(String(PC.edges[j][2]))), g.tag[0], g.tag[1] + (j === 2 ? 14 : 0), 0.75 * k); });
  PC.cities.forEach((c, i) => { const k = P(t, at(X, 1.0 + i * 0.3), 0.5, Ease.back); const [cx, cy] = cp(i); blit(ctx, SP.badge[i], cx, cy + 36, 0.7 * k); });
  const fly = (legs, alpha) => {
    for (const [j, t0, t1] of legs) if (t >= t0 - 0.3 && t <= t1 + 0.6) {
      const [px, py, a] = polyAt(geo[j].pts, Ease.inOut(clamp((t - t0) / (t1 - t0))));
      drawPlane(ctx, px, py, a, 0.62, { pip: true, t, alpha: alpha * env(t, t0 - 0.3, t1 + 0.3, 0.3, 0.3), expr: 'cheer' });
    }
  };
  fly(legs1, 1); fly(leg0, 1);
  const n1 = env(t, at(X, 4.6), at(X, 7.0), 0.3, 0.3); if (n1 > 0) { const [cx, cy] = cp(1); text(ctx, 'stop', cx + 50, cy - 60, { size: 30, color: C.cream, alpha: n1 }); }
  stamp(ctx, 'needs a stop', cp(1)[0] + 40, cp(1)[1] - 40, at(X, 7.4), t, { size: 32, alpha: 1 - P(t, at(X, 9.5), 0.5) });
  ctx.restore();
  text(ctx, 'Example 2', 50, 82, { f: 'brush', size: 60, color: C.coral });
  text(ctx, 'src 0  →  dst 2', 50, 124, { size: 34, color: C.ink, alpha: 0.75 });
  const r1 = P(t, at(X, 6.3), 0.6, Ease.lin), r0 = P(t, at(X, 9.9), 0.6, Ease.lin);
  text(ctx, 'k = 1:  0 → 1 → 2  =  200  ✓', 60, 650, { size: 40, color: C.ink, reveal: r1 });
  text(ctx, 'k = 0:  0 → 2  =  500  ✓', 60, 700, { size: 40, color: C.teal, reveal: r0 });
  ctx.restore();
}

// ============================================================ chapter 2: the route tree
const TREE = [
  { c: 0, x: 520, y: 120, cost: 0 }, { c: 1, x: 520, y: 300, cost: 100, p: 0, w: 100 },
  { c: 2, x: 300, y: 480, cost: 200, p: 1, w: 100 }, { c: 3, x: 740, y: 480, cost: 700, p: 1, w: 600 },
  { c: 0, x: 170, y: 660, cost: 300, p: 2, w: 100 }, { c: 3, x: 430, y: 660, cost: 400, p: 2, w: 200 },
];
const TREE_T = [0, 2.0, 3.6, 5.0, 5.6, 7.2, 7.8];
function treeXf(t) {
  const [x, y, s, a] = track(t, [
    [at('c2_tree', 0), 140, 110, 1, 1], [at('c2_cost', 0.3), 140, 110, 1, 1], [at('c2_cost', 1.6), 40, 330, 0.58, 0.32],
    [at('c3_intro', 0), 40, 330, 0.58, 0.32], [at('c3_intro', 1.2), 40, 330, 0.58, 0], [at('c3_q1', 0), 150, 330, 0.85, 0], [at('c3_q1', 0.8), 150, 330, 0.85, 1],
    [at('c3_a1', 12), 150, 330, 0.85, 1], [endOf('c3_a1'), 150, 330, 0.85, 0],
  ]);
  return { x, y, s, a };
}
function drawTree(ctx, t) {
  if (t < at('c2_tree') || t > endOf('c3_a1')) return;
  const X = treeXf(t); if (X.a <= 0.01) return;
  const C2 = 'c2_cut', inCh3 = t >= at('c3_intro');
  ctx.save(); ctx.globalAlpha *= X.a; ctx.translate(X.x, X.y); ctx.scale(X.s, X.s);
  // level labels
  [[300, '1 flight'], [480, '2 flights'], [660, '3 flights']].forEach(([y, s], j) => text(ctx, s, 20, y + 10, { size: 30, color: C.cream, alpha: 0.75 * P(t, at('c2_tree', TREE_T[1 + j * 2] + 0.2), 0.5), align: 'left' }));
  const fall = (i) => (i >= 4 && !inCh3 ? Math.max(0, t - at(C2, 1.9)) : 0);
  const ghost = (i) => (i >= 4 && inCh3 ? 0.45 : 1);
  TREE.forEach((n, i) => {
    if (i === 0) return;
    const p = TREE[n.p], pr = P(t, at('c2_tree', TREE_T[i] - 0.6), 0.6), ft = fall(i);
    if (pr <= 0) return;
    ctx.save(); ctx.globalAlpha *= ghost(i) * (1 - clamp(ft / 1.1));
    ctx.translate(0, ft * ft * 260);
    const pts = quadPts([p.x, p.y + 36], [(p.x + n.x) / 2 + (n.x - p.x) * 0.15, (p.y + n.y) / 2], [n.x, n.y - 38], 24, 1.2, i * 13 + Math.floor(t * 8));
    wobbleLine(ctx, pts, pr, { color: C.cream, width: 4.5, dash: i >= 4 && inCh3 ? [8, 8] : null });
    if (pr >= 1) text(ctx, '+' + n.w, (p.x + n.x) / 2 + (n.x >= p.x ? 26 : -26), (p.y + n.y) / 2 + 8, { size: 28, color: C.mustard, align: n.x >= p.x ? 'left' : 'right' });
    ctx.restore();
  });
  TREE.forEach((n, i) => {
    const k = P(t, at('c2_tree', TREE_T[i]), 0.5, Ease.back), ft = fall(i); if (k <= 0) return;
    ctx.save(); ctx.globalAlpha *= ghost(i) * (1 - clamp(ft / 1.1)); ctx.translate(n.x + ft * 40 * (i === 4 ? -1 : 1), n.y + ft * ft * 260); ctx.rotate(ft * (i === 4 ? -1.4 : 1.4));
    if (n.c === 3) { const glow = i === 3 ? env(t, at(C2, 5.0), at(C2, 9.5)) : 0; if (glow > 0) { ctx.save(); ctx.globalAlpha *= glow; ctx.fillStyle = 'rgba(242,193,78,.4)'; ctx.beginPath(); ctx.arc(0, 0, 58 + Math.sin(t * 6) * 4, 0, 7); ctx.fill(); ctx.restore(); } }
    blit(ctx, SP.node[n.c], 0, 0, k);
    blit(ctx, cached('tag' + n.cost, () => tagSprite(String(n.cost))), 92, 0, 0.8 * k);
    ctx.restore();
  });
  if (!inCh3) {
    burst(ctx, 740, 480, t, at(C2, 5.0), 70);
    // the cut: dashed red line + scissors
    const cp = P(t, at(C2, 0.4), 1.3);
    if (cp > 0 && t < at('c2_cost', 1.5)) {
      wobbleLine(ctx, [[60, 572], [980, 572]], cp, { color: C.red, width: 4, dash: [16, 10], alpha: 1 - P(t, at('c2_cost', 0.6), 0.8) });
      const sx = 60 + 920 * cp;
      if (cp < 1) drawScissors(ctx, sx, 572, t);
      text(ctx, 'stop after k + 1 = 2 flights', 980, 560, { size: 34, color: '#ff9d8a', align: 'right', reveal: P(t, at(C2, 1.4), 0.8, Ease.lin), alpha: 1 - P(t, at('c2_cost', 0.6), 0.8) });
    }
    stamp(ctx, 'best = 700', 900, 400, at(C2, 7.4), t, { color: '#6ad9bd', size: 44, rot: 0.08, alpha: 1 - P(t, at('c2_cost', 0.5), 0.6) });
  } else {
    // chapter 3, question 1: the two visits to city 3
    const A1 = 'c3_a1';
    [[3, 1.0], [5, 1.0]].forEach(([i]) => { const a = env(t, at('c3_q1', 3.0), at(A1, 12)); if (a > 0) { ctx.save(); ctx.globalAlpha *= a; ctx.strokeStyle = C.mustard; ctx.lineWidth = 5; ctx.setLineDash([10, 8]); ctx.lineDashOffset = -t * 30; ctx.beginPath(); ctx.arc(TREE[i].x, TREE[i].y, 52, 0, 7); ctx.stroke(); ctx.restore(); } });
    const chip = (str, x, y, t0, col) => { const r = P(t, at(A1, t0), 0.8, Ease.lin); if (r > 0) text(ctx, str, x, y, { size: 38, color: col, reveal: r, stroke: 7, strokeColor: C.sky3 }); };
    chip('(city 3, 2 flights) = 700  ✓', 800, 432, 3.6, '#bde8b5');
    chip('(city 3, 3 flights) = 400  ✗ over k+1', 486, 742, 6.0, '#ff9d8a');
  }
  ctx.restore();
}
function drawScissors(ctx, x, y, t) {
  const o = Math.abs(Math.sin(t * 14)) * 0.35;
  ctx.save(); ctx.translate(x, y);
  [-1, 1].forEach((sg) => {
    ctx.save(); ctx.rotate(sg * o);
    ctx.fillStyle = '#d9dde8'; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(46, sg * -3); ctx.lineTo(0, sg * 6); ctx.fill();
    ctx.strokeStyle = C.red; ctx.lineWidth = 5; ctx.beginPath(); ctx.ellipse(-18, sg * 12, 11, 8, 0, 0, 7); ctx.stroke();
    ctx.restore();
  });
  ctx.restore();
}
// brute force explosion: 1, n, n^2, n^3 routes
function drawFan(ctx, t) {
  const F = 'c2_cost'; if (t < at(F) || t > at('c3_intro', 1.6)) return;
  const a = 1 - P(t, at('c3_intro', 0.3), 1.0);
  ctx.save(); ctx.globalAlpha *= a;
  const cx = 900, Y = [230, 400, 580, 760], Wd = [0, 360, 700, 900], lv = [1, 3, 9, 27];
  const pos = (L, j) => [cx - Wd[L] / 2 + (lv[L] > 1 ? (j * Wd[L]) / (lv[L] - 1) : Wd[L] / 2), Y[L]];
  for (let L = 1; L < 4; L++) {
    const t0 = at(F, 0.6 + (L - 1) * 1.6);
    for (let j = 0; j < lv[L]; j++) {
      const k = P(t, t0 + j * (0.6 / lv[L]), 0.5, Ease.out); if (k <= 0) continue;
      const [x, y] = pos(L, j), [px, py] = pos(L - 1, Math.floor(j / 3));
      ctx.strokeStyle = 'rgba(247,240,223,.6)'; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(lerp(px, x, k), lerp(py, y, k)); ctx.stroke();
    }
  }
  for (let L = 0; L < 4; L++) {
    const t0 = L === 0 ? at(F, 0.2) : at(F, 0.6 + (L - 1) * 1.6);
    for (let j = 0; j < lv[L]; j++) {
      const k = P(t, t0 + 0.3 + j * (0.6 / lv[L]), 0.4, Ease.back); if (k <= 0) continue;
      const [x, y] = pos(L, j); ctx.fillStyle = CITY[(j + L) % 4]; ctx.strokeStyle = C.cream; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(x, y, (L === 3 ? 11 : 16) * k, 0, 7); ctx.fill(); ctx.stroke();
    }
    if (L > 0) text(ctx, ['', 'n', 'n²', 'n³  …  n^(k+1)'][L], 1390, Y[L] + 12, { size: 46, color: C.mustard, reveal: P(t, t0 + 0.6, 0.5, Ease.lin) });
  }
  const k = P(t, at(F, 7.2), 0.5, Ease.back);
  if (k > 0) blit(ctx, cached('tixBrute', () => ticketSprite('Brute force', 'time  O(n^(k+1))', 'space  O(k)')), 900, 880, k);
  ctx.restore();
}
function ticketSprite(title, a, b) {
  return sprite(900, 120, 450, 60, (g) => {
    const pts = [[-400, -42], [400, -42], [400, -14], [388, 0], [400, 14], [400, 42], [-400, 42], [-400, 14], [-388, 0], [-400, -14]];
    paper(g, pts, C.paper, { seed: 900, edge: 0, shadow: 14, tex: 0.5 });
    g.fillStyle = C.coral; g.fillRect(-400, -42, 18, 84);
    g.setLineDash([6, 6]); g.strokeStyle = C.gray; g.lineWidth = 2; g.beginPath(); g.moveTo(-110, -36); g.lineTo(-110, 36); g.stroke(); g.setLineDash([]);
    g.font = font('brush', 40); g.fillStyle = C.coral; g.textBaseline = 'middle'; g.fillText(title, -360, 2);
    g.font = font('mono', 26); g.fillStyle = C.ink; g.fillText(a, -84, 2); g.fillText(b, 190, 2);
  }, 2);
}

// ============================================================ chapter 3: questions
const QS = {
  c3_q1: ['City 3 shows up twice in the tree.', 'What makes those two visits different?', '→ only (city, flights used) matters', 'c3_a1'],
  c3_q2: ['If Pip may stop at most k times,', 'how many flights is that?', '→ k stops = at most k + 1 flights', 'c3_a2'],
  c3_q3: ['You know the cheapest price with ≤ 1 flight.', 'How do you get it with ≤ 2 flights?', '→ new row = old row + one more flight', 'c3_a3'],
  c3_q4: ['What breaks if we write new prices', 'into the same row we are still reading?', '→ read the old row, write a fresh copy', 'c3_a4'],
};
function drawQuestion(ctx, t) {
  const ids = Object.keys(QS);
  ids.forEach((q, n) => {
    const [l1, l2, ans, a] = QS[q], tin = at(q), tout = n < 3 ? at(ids[n + 1]) : endOf(a);
    if (t < tin || t > tout + 0.8) return;
    const y = 108 + lerp(-360, 0, P(t, tin, 0.7, Ease.out5)) + lerp(0, -380, P(t, tout - 0.1, 0.6, Ease.in));
    ctx.save(); ctx.translate(80, y); ctx.rotate(-0.008);
    blit(ctx, SP.qcard, 0, 0);
    blit(ctx, cached('qb' + n, () => sprite(120, 120, 60, 60, (g) => { paper(g, ellipsePts(0, 0, 40, 40, 40), C.coral, { seed: 600 + n, edge: 5, shadow: 8 }); g.font = font('brush', 44); g.fillStyle = C.cream; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('Q' + (n + 1), 0, 3); }, 2)), 30, 26, P(t, tin + 0.3, 0.4, Ease.back), -0.1);
    text(ctx, l1, 110, 74 - 9, { size: 42, color: C.pen, reveal: P(t, tin + 0.5, 1.2, Ease.lin) });
    text(ctx, l2, 110, 124 - 9, { size: 42, color: C.pen, reveal: P(t, tin + 1.6, 1.2, Ease.lin) });
    text(ctx, ans, 110, 174 - 9, { size: 42, color: C.red, reveal: P(t, at(a, 0.4), 1.4, Ease.lin) });
    ctx.restore();
  });
}
function drawThought(ctx, t) {
  for (const q of ['c3_q1', 'c3_q2', 'c3_q3', 'c3_q4']) {
    const t0 = endOf(q) - T[q].think, a = env(t, t0 - 0.3, endOf(q) - 0.1, 0.35, 0.3);
    if (a <= 0) continue;
    const k = P(t, t0 - 0.3, 0.45, Ease.back);
    ctx.save(); ctx.globalAlpha *= a; ctx.translate(1420, 640); ctx.scale(k, k);
    blit(ctx, cached('bubble', () => sprite(420, 320, 210, 160, (g) => {
      const pts = []; for (let i = 0; i < 9; i++) { const a0 = (i / 9) * 6.283; ellipsePts(Math.cos(a0) * 118, Math.sin(a0) * 72, 52, 46, 18).forEach((p) => pts.push(p)); }
      const blob = ellipsePts(0, 0, 150, 98, 60).map(([x, y]) => { const a1 = Math.atan2(y / 98, x / 150); return [x + Math.cos(a1) * Math.abs(Math.sin(a1 * 4.5)) * 22, y + Math.sin(a1) * Math.abs(Math.sin(a1 * 4.5)) * 18]; });
      paper(g, blob, C.paper, { seed: 650, edge: 0, shadow: 16, tex: 0.4 });
      [[120, 112, 18], [150, 140, 11]].forEach(([x, y, r], j) => paper(g, ellipsePts(x, y, r, r, 16), C.paper, { seed: 660 + j, edge: 0, shadow: 8 }));
    }, 2)), 0, 0);
    // clock
    const u = clamp((t - t0) / T[q].think);
    ctx.fillStyle = C.cream; ctx.strokeStyle = C.ink; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(-62, -4, 46, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = 'rgba(226,114,91,.35)'; ctx.beginPath(); ctx.moveTo(-62, -4); ctx.arc(-62, -4, 40, -Math.PI / 2, -Math.PI / 2 + u * 6.283); ctx.fill();
    for (let i = 0; i < 12; i++) { const a2 = (i / 12) * 6.283; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-62 + Math.cos(a2) * 36, -4 + Math.sin(a2) * 36); ctx.lineTo(-62 + Math.cos(a2) * 42, -4 + Math.sin(a2) * 42); ctx.stroke(); }
    ctx.lineWidth = 4; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(-62, -4); ctx.lineTo(-62 + Math.cos(-Math.PI / 2 + u * 6.283) * 32, -4 + Math.sin(-Math.PI / 2 + u * 6.283) * 32); ctx.stroke();
    text(ctx, 'pause', 20, -10, { size: 40, color: C.coral, f: 'brush' });
    text(ctx, '& think', 20, 30, { size: 36, color: C.ink });
    ctx.restore();
  }
}
// Q2: stops sit between flights
function drawStrips(ctx, t) {
  if (t < at('c3_q2', 0.4) || t > endOf('c3_a2') + 0.6) return;
  const a = env(t, at('c3_q2', 0.4), endOf('c3_a2') - 0.2, 0.5, 0.6), A2 = 'c3_a2';
  ctx.save(); ctx.globalAlpha *= a;
  const strip = (cities, y, t0, stopsT) => {
    const xs = cities.map((_, j) => 240 + j * (cities.length === 3 ? 330 : 240));
    xs.forEach((x, j) => { if (j === 0) return; const pr = P(t, t0 + j * 0.25, 0.6); wobbleLine(ctx, [[xs[j - 1] + 44, y], [x - 44, y]], pr, { color: C.cream, width: 4, dash: [12, 10], dashOffset: -t * 20 }); });
    xs.forEach((x, j) => blit(ctx, SP.node[cities[j]], x, y, 0.85 * P(t, t0 + j * 0.25, 0.45, Ease.back)));
    // reveal: flights above links, stops under middle cities
    xs.forEach((x, j) => {
      if (j === 0) return; const tf = stopsT + (j - 1) * 0.7, k = P(t, tf, 0.45, Ease.back);
      if (k > 0) { drawPlane(ctx, (xs[j - 1] + x) / 2, y - 48, 0, 0.42 * k, { t }); text(ctx, 'flight ' + j, (xs[j - 1] + x) / 2, y - 86, { size: 32, align: 'center', color: C.cream, alpha: k }); }
      if (j < xs.length - 1) { const ks = P(t, tf + 0.4, 0.4, Ease.back); if (ks > 0) text(ctx, 'stop', x, y + 78, { size: 36, align: 'center', color: '#ff9d8a', alpha: ks }); }
    });
    if (t < at(A2)) xs.forEach((x, j) => { if (j) text(ctx, '?', (xs[j - 1] + x) / 2, y - 40, { f: 'brush', size: 64, align: 'center', color: C.mustard, alpha: 0.6 + 0.4 * Math.sin(t * 4 + j) }); });
  };
  strip([0, 1, 3], 520, at('c3_q2', 0.6), at(A2, 0.4));
  if (t > at(A2, 2.4)) strip([0, 1, 2, 3], 720, at(A2, 2.4), at(A2, 3.2));
  const r = P(t, at(A2, 6.0), 0.9, Ease.lin);
  text(ctx, '1 stop → 2 flights', 1050, 535, { size: 38, color: C.mustard, reveal: P(t, at(A2, 1.6), 0.6, Ease.lin) });
  text(ctx, '2 stops → 3 flights', 1050, 735, { size: 38, color: C.mustard, reveal: P(t, at(A2, 4.4), 0.6, Ease.lin) });
  text(ctx, 'k stops  →  k + 1 flights', 660, 905, { f: 'brush', size: 66, color: C.cream, align: 'center', reveal: r });
  ctx.restore();
}
// price cards: the dist rows used in Q3, Q4 and the dry run
function drawCard(ctx, i, x, y, val, t, flipT = -99, o = {}) {
  const w = o.w || 120, h = o.h || 96, u = (t - flipT) / 0.32;
  let sy = 1; if (u > 0 && u < 1) sy = Math.abs(Math.cos(u * Math.PI));
  ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.scale(o.s || 1, sy * (o.s || 1));
  if (o.alpha != null) ctx.globalAlpha *= o.alpha;
  const flash = u > 0.5 && u < 3 ? 1 - (u - 0.5) / 2.5 : 0;
  if (flash > 0 || o.glow) { ctx.save(); ctx.shadowColor = o.glowColor || C.mustard; ctx.shadowBlur = 30 * Math.max(flash, o.glow || 0); ctx.fillStyle = o.glowColor || C.mustard; ctx.globalAlpha *= Math.max(flash, o.glow || 0); ctx.fillRect(-w / 2 - 4, -h / 2 - 4, w + 8, h + 8); ctx.restore(); }
  blit(ctx, cached(`card${i}_${val}_${w}`, () => cardSprite(w, h, i, val)), -w / 2, -h / 2);
  ctx.restore();
}
const INF = '∞';
function valAt(events, t) { let v = null, ft = -99; for (const e of events) if (t >= e.t) { v = e.v; ft = e.t; } return [v, ft]; }
const Q3_CHECKS = [
  { e: 0, u: 0, v: 1, s: '0 → 1:  0 + 100 = 100,  not cheaper', ok: false },
  { e: 1, u: 1, v: 2, s: '1 → 2:  100 + 100 = 200  ✓', ok: true, val: 200 },
  { e: 2, u: 2, v: 0, s: '2 → 0:  start is ∞, skip', ok: false },
  { e: 3, u: 1, v: 3, s: '1 → 3:  100 + 600 = 700  ✓', ok: true, val: 700 },
  { e: 4, u: 2, v: 3, s: '2 → 3:  start is ∞, skip', ok: false },
];
function drawQ3(ctx, t) {
  const q = 'c3_q3', A = 'c3_a3';
  if (t < at(q, 0.4) || t > endOf(A) + 0.6) return;
  const a = env(t, at(q, 0.4), endOf(A) - 0.2, 0.5, 0.6);
  ctx.save(); ctx.globalAlpha *= a;
  const rows = [[0, INF, INF, INF], [0, 100, INF, INF]], Y = [395, 555, 715], X0 = 430, DX = 150;
  ['≤ 0 flights', '≤ 1 flight', '≤ 2 flights'].forEach((s, r) => text(ctx, s, 110, Y[r] + 60, { size: 40, color: C.cream, alpha: P(t, at(q, 0.6 + r * 0.4), 0.5) }));
  rows.forEach((row, r) => row.forEach((v, i) => { const k = P(t, at(q, 0.8 + r * 0.4 + i * 0.08), 0.4, Ease.back); if (k > 0) drawCard(ctx, i, X0 + i * DX, Y[r], v, t, -99, { s: k }); }));
  // row 2: '?' while asking, then copy of row 1, then updates
  for (let i = 0; i < 4; i++) {
    let v = '?', ft = -99, dy = 0;
    if (t > at(A, 0.6)) { const u = P(t, at(A, 0.6), 0.7, Ease.inOut); dy = (1 - u) * (Y[1] - Y[2]); v = rows[1][i]; }
    Q3_CHECKS.forEach((c, j) => { if (c.ok && c.v === i && t >= at(A, 2.0 + j * 1.9 + 0.8)) { v = c.val; ft = at(A, 2.0 + j * 1.9 + 0.8); } });
    const k = P(t, at(q, 1.8 + i * 0.08), 0.4, Ease.back);
    if (k > 0) drawCard(ctx, i, X0 + i * DX, Y[2] + dy, v, t, ft, { s: k });
  }
  Q3_CHECKS.forEach((c, j) => {
    const t0 = at(A, 2.0 + j * 1.9), al = env(t, t0, t0 + 1.8, 0.25, 0.25); if (al <= 0) return;
    ctx.save(); ctx.globalAlpha *= al;
    const x1 = X0 + c.u * DX + 60, y1 = Y[1] + 96, x2 = X0 + c.v * DX + 60, y2 = Y[2];
    ctx.strokeStyle = c.ok ? C.mustard : C.gray; ctx.lineWidth = 5; ctx.lineCap = 'round';
    const pts = quadPts([x1, y1 + 4], [(x1 + x2) / 2, (y1 + y2) / 2 + 30 * Math.sign(x2 - x1 || 1)], [x2, y2 - 6], 20);
    wobbleLine(ctx, pts, P(t, t0, 0.5), { color: c.ok ? C.mustard : C.gray, width: 5 });
    text(ctx, c.s, 660, 880, { size: 40, color: c.ok ? C.mustard : '#c9cbe0', align: 'center', reveal: P(t, t0 + 0.2, 0.5, Ease.lin) });
    ctx.restore();
  });
  ctx.restore();
}
const Q4_STEPS = [
  { e: 0, t: 0.8, v: 1, val: 100, chain: true, s: 'city 1 = 0 + 100 = 100' },
  { e: 1, t: 2.6, v: 2, val: 200, chain: true, s: 'city 2 reads the NEW 100: 200' },
  { e: 2, t: 4.6, v: 0, val: null, chain: false, s: '2 → 0: 300, not cheaper' },
  { e: 3, t: 5.6, v: 3, val: 700, chain: false, s: 'city 3 = 700 ...' },
  { e: 4, t: 6.6, v: 3, val: 400, chain: true, s: '... then reads the new 200: 400!' },
];
function drawQ4(ctx, t) {
  const q = 'c3_q4', A = 'c3_a4';
  if (t < at(q, 0.4) || t > endOf(A) + 0.6) return;
  const a = env(t, at(q, 0.4), endOf(A) - 0.2, 0.5, 0.6);
  ctx.save(); ctx.globalAlpha *= a;
  const X0 = 430, DX = 150, split = P(t, at(A, 10.3), 0.9);
  const yRow = lerp(520, 440, split);
  text(ctx, split > 0.5 ? 'old (read)' : 'dist', 110, yRow + 60, { size: 40, color: C.cream });
  for (let i = 0; i < 4; i++) {
    let v = i === 0 ? 0 : INF, ft = -99;
    if (split < 0.5) Q4_STEPS.forEach((c) => { if (c.val != null && c.v === i && t >= at(A, c.t + 0.5)) { v = c.val; ft = at(A, c.t + 0.5); } });
    if (split >= 0.5) { v = i === 0 ? 0 : INF; ft = at(A, 10.75); }
    const k = P(t, at(q, 0.8 + i * 0.08), 0.4, Ease.back);
    if (k > 0) drawCard(ctx, i, X0 + i * DX, yRow, v, t, ft, { s: k, glow: split < 0.5 && i === 2 && t > at(A, 2.6) && t < at(A, 4.4) ? 0.7 : 0, glowColor: C.red });
  }
  if (t < at(q, 99) && t < at(A)) {
    text(ctx, 'read ↑ and write ↓ the same row?', 660, 720, { size: 42, color: C.mustard, align: 'center', alpha: P(t, at(q, 2.0), 0.6) });
  }
  Q4_STEPS.forEach((c) => {
    const t0 = at(A, c.t), al = env(t, t0, t0 + 1.5, 0.25, 0.25) * (1 - split); if (al <= 0) return;
    text(ctx, c.s, 660, 760, { size: 42, color: c.chain ? '#ff9d8a' : '#c9cbe0', align: 'center', alpha: al, reveal: P(t, t0, 0.5, Ease.lin) });
  });
  if (split < 1) stamp(ctx, '3 flights in ONE round', 700, 850, at(A, 7.5), t, { alpha: 1 - split, size: 44 });
  if (split > 0) {
    ctx.save(); ctx.globalAlpha *= split;
    text(ctx, 'new (write)', 110, 640 + 60, { size: 40, color: C.mustard });
    [0, 100, INF, INF].forEach((v, i) => drawCard(ctx, i, X0 + i * DX, 640, v, t, i === 1 ? at(A, 11.6) : -99, {}));
    ctx.strokeStyle = C.mustard; ctx.lineWidth = 4; ctx.setLineDash([8, 8]);
    ctx.beginPath(); ctx.moveTo(X0 + 60, 540); ctx.lineTo(X0 + DX + 60, 636); ctx.stroke(); ctx.setLineDash([]);
    text(ctx, 'next = copy of dist, every round', 660, 850, { size: 42, color: C.cream, align: 'center', reveal: P(t, at(A, 11.2), 1.0, Ease.lin) });
    ctx.restore();
  }
  ctx.restore();
}

// ============================================================ chapter 4: departures board
const BOARD = [
  ['c4_brute', 'Brute-force DFS', 'O(n^(k+1))', 'O(k)', 'every path'],
  ['c4_memo', 'DFS + memo', 'O(k·E)', 'O(n·k)', 'Q1: the state'],
  ['c4_bfs', 'BFS by levels', 'O(k·E)', 'O(n+E)', 'level = flight'],
  ['c4_dij', 'Dijkstra + stops', 'O(Ek·log Ek)', 'O(n·k)', 'plain one fails'],
  ['c4_bf', 'Bellman-Ford k+1', 'O(k·E)', 'O(n)', 'Q2 + Q3 + Q4'],
];
const COLS = [70, 610, 1010, 1270];
const GLYPHS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+()·';
function flapText(ctx, s, x, y, t0, t, size, color) {
  ctx.save(); ctx.font = font('mono', size); ctx.textBaseline = 'alphabetic';
  const cw = ctx.measureText('M').width;
  for (let j = 0; j < s.length; j++) {
    const settle = t0 + 0.15 + j * 0.03; if (t < t0 + j * 0.012) break;
    let ch = s[j];
    if (t < settle && ch !== ' ') ch = GLYPHS[Math.floor(hash(j * 31 + Math.floor(t * 24)) * GLYPHS.length)];
    ctx.fillStyle = t < settle ? 'rgba(247,240,223,.55)' : color; ctx.fillText(ch, x + j * cw, y);
  }
  ctx.restore();
}
function boardSprite() {
  return sprite(1760, 520, 40, 40, (g) => {
    paper(g, rrPts(0, 0, 1680, 440, 10), '#141a45', { seed: 801, edge: 6, shadow: 26, tex: 1.2 });
    g.fillStyle = C.mustard; g.fillRect(24, 22, 14, 44);
    g.font = font('mono', 30); g.fillStyle = C.mustard; g.textBaseline = 'middle'; g.fillText('DEPARTURES  ·  every way to fly', 54, 46);
    g.font = font('mono', 22); g.fillStyle = 'rgba(247,240,223,.6)';
    ['APPROACH', 'TIME', 'SPACE', 'IDEA'].forEach((h, j) => g.fillText(h, COLS[j], 104));
    g.strokeStyle = 'rgba(247,240,223,.18)'; g.lineWidth = 2;
    for (let r = 0; r <= 5; r++) { g.beginPath(); g.moveTo(24, 126 + r * 60); g.lineTo(1656, 126 + r * 60); g.stroke(); }
  }, 1.25);
}
const STICKY = {
  c4_brute: ['Explore every route.', 'Each level branches', 'up to n ways.'],
  c4_memo: ['Same (city, flights)?', 'Same answer.', 'Compute once, reuse.'],
  c4_bfs: ['Level 1 = 1 flight,', 'level 2 = 2 flights…', 'stop at level k+1.'],
  c4_dij: ['Cheapest-first locks', 'city 3 too early.', 'Fix: (cost, city, stops)'],
  c4_bf: ['k+1 rounds of', '"one more flight",', 'read old, write new.'],
};
function drawBoard(ctx, t) {
  const t0 = at('c4_brute', 0.3), t1 = at('c5_init', 0.2);
  if (t < t0 || t > t1 + 1.2) return;
  const y = 96 + lerp(-620, 0, P(t, t0, 1.0, Ease.out5)) + lerp(0, -640, P(t, t1, 0.9, Ease.in));
  ctx.save(); ctx.translate(120, y);
  blit(ctx, SP.board || (SP.board = boardSprite()), 0, 0);
  BOARD.forEach(([id, ...cells], r) => {
    const tr = at(id, r === 0 ? 3.0 : 0.4); if (t < tr) return;
    const cur = inS(t, id), yy = 126 + r * 60 + 41;
    if (cur) { ctx.save(); ctx.fillStyle = 'rgba(242,193,78,.16)'; ctx.fillRect(26, 126 + r * 60 + 3, 1628 * P(t, tr, 0.5), 54); ctx.restore(); text(ctx, '▸', 34, yy, { f: 'mono', size: 28, color: C.mustard }); }
    cells.forEach((s, j) => flapText(ctx, s, COLS[j], yy, tr + j * 0.18, t, 28, j === 0 ? C.cream : j === 3 ? '#9fd8c9' : C.mustard));
  });
  const kb = P(t, at('c4_bf', 6.2), 0.25);
  if (kb > 0) {
    ctx.save(); ctx.fillStyle = C.mustard; star5(ctx, 1590, 126 + 4 * 60 + 30, 22 * kb, 10 * kb, 0.2); ctx.fill(); ctx.restore();
    stamp(ctx, 'INTERVIEW PICK', 1380, 470, at('c4_bf', 6.2), t, { color: C.mustard, size: 40, rot: -0.06 });
  }
  ctx.restore();
}
function drawSticky(ctx, t) {
  const ids = Object.keys(STICKY);
  ids.forEach((id, n) => {
    const tin = at(id, n === 0 ? 2.6 : 0.2), tout = n < 4 ? at(ids[n + 1], 0.2) : at('c5_init', 0.2);
    if (t < tin || t > tout + 0.8) return;
    const x = 400 + lerp(0, 0, 0), y = 585 + lerp(500, 0, P(t, tin, 0.7, Ease.out5)) + lerp(0, 560, P(t, tout, 0.7, Ease.in));
    const rot = (n % 2 ? 0.03 : -0.035) + lerp(0, 0.4, P(t, tout, 0.7, Ease.in));
    ctx.save(); ctx.translate(x + 210, y + 150); ctx.rotate(rot); ctx.translate(-210, -150);
    blit(ctx, SP.sticky, 0, 0);
    text(ctx, (n + 1) + '.', 26, 62, { f: 'brush', size: 48, color: C.coral });
    STICKY[id].forEach((s, j) => text(ctx, s, 70, 66 + j * 62, { size: 40, color: C.ink, reveal: P(t, tin + 0.5 + j * 0.45, 0.6, Ease.lin) }));
    ctx.restore();
  });
}
// middle index card: the mechanism of each approach
function drawMechanism(ctx, t) {
  const ids = Object.keys(STICKY);
  ids.forEach((id, n) => {
    const tin = at(id, n === 0 ? 3.2 : 0.6), tout = n < 4 ? at(ids[n + 1], 0.2) : at('c5_init', 0.2);
    if (t < tin || t > tout + 0.6) return;
    const a = env(t, tin, tout, 0.5, 0.5), lt = t - tin;
    ctx.save(); ctx.globalAlpha *= a; ctx.translate(880, 600);
    blit(ctx, cached('mechPanel', () => sprite(520, 420, 50, 50, (g) => paper(g, rrPts(0, 0, 420, 320, 10), '#141a45', { seed: 811, edge: 5, shadow: 18, tex: 1 }), 1.5)), -20, -24);
    if (id === 'c4_brute') {
      for (let L = 1; L < 4; L++) for (let j = 0; j < Math.pow(3, L); j++) {
        const k = clamp((lt - L * 0.7 - j * 0.02) / 0.3); if (k <= 0) continue;
        const w = [0, 140, 260, 340][L], nL = Math.pow(3, L), x = 200 - w / 2 + (j * w) / (nL - 1), y = 30 + L * 85;
        const pw = [0, 0, 140, 260][L], pn = Math.pow(3, L - 1), px = pn > 1 ? 200 - pw / 2 + (Math.floor(j / 3) * pw) / (pn - 1) : 200, py = 30 + (L - 1) * 85;
        ctx.strokeStyle = 'rgba(247,240,223,.6)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(lerp(px, x, k), lerp(py, y, k)); ctx.stroke();
        ctx.fillStyle = CITY[(j + L) % 4]; ctx.beginPath(); ctx.arc(x, y, 8 * k, 0, 7); ctx.fill();
      }
      ctx.fillStyle = C.coral; ctx.beginPath(); ctx.arc(200, 30, 11, 0, 7); ctx.fill();
    } else if (id === 'c4_memo') {
      text(ctx, 'memo[(city, flights)]', 10, 30, { f: 'mono', size: 26, color: C.mustard });
      [['(1, 1)', '100'], ['(2, 2)', '200'], ['(3, 2)', '700']].forEach(([k, v], j) => {
        const r = clamp((lt - 1.0 - j * 1.0) / 0.5); text(ctx, `${k} → ${v}`, 30, 90 + j * 56, { f: 'mono', size: 30, color: C.cream, reveal: r });
      });
      if (lt > 4.6) { text(ctx, 'seen it → reuse', 30, 290, { size: 38, color: '#bde8b5', reveal: clamp((lt - 4.6) / 0.6) }); }
    } else if (id === 'c4_bfs') {
      [['level 0', '{0}'], ['level 1', '{1}'], ['level 2', '{2, 3}']].forEach(([l, s], j) => {
        const r = clamp((lt - 0.6 - j * 1.6) / 0.5); text(ctx, l, 20, 50 + j * 80, { f: 'mono', size: 30, color: C.mustard, reveal: r }); text(ctx, s, 190, 50 + j * 80, { f: 'mono', size: 30, color: C.cream, reveal: r });
      });
      text(ctx, 'stop after level k+1', 20, 290, { size: 36, color: '#bde8b5', reveal: clamp((lt - 5.6) / 0.6) });
    } else if (id === 'c4_dij') {
      text(ctx, 'heap: cheapest first', 10, 30, { f: 'mono', size: 26, color: C.mustard });
      text(ctx, '(400, city 3)  ✗', 30, 100, { f: 'mono', size: 30, color: '#ff9d8a', reveal: clamp((lt - 2.8) / 0.5) });
      if (lt > 3.4) { ctx.strokeStyle = C.red; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(26, 90); ctx.lineTo(26 + 290 * clamp((lt - 3.4) / 0.4), 90); ctx.stroke(); }
      text(ctx, 'with stops in the state:', 10, 175, { size: 32, color: C.cream, reveal: clamp((lt - 8.4) / 0.6) });
      text(ctx, '(700, city 3, 1 stop) ✓', 30, 235, { f: 'mono', size: 28, color: '#bde8b5', reveal: clamp((lt - 9.6) / 0.6) });
    } else {
      [[0, INF, INF, INF], [0, 100, INF, INF], [0, 100, 200, 700]].forEach((row, r) => {
        const k = clamp((lt - 0.6 - r * 1.8) / 0.4);
        text(ctx, 'r' + r, 0, 52 + r * 92, { f: 'mono', size: 26, color: C.mustard, alpha: k });
        row.forEach((v, i) => drawCard(ctx, i, 50 + i * 88, 10 + r * 92, v, t, -99, { w: 78, h: 72, s: Ease.back(k), alpha: k }));
      });
    }
    ctx.restore();
  });
}

// ============================================================ chapter 5: code + dry run
const CODE = [
  'int findCheapestPrice(int n, vector<vector<int>>& flights,',
  '                      int src, int dst, int k) {',
  '    const int INF = 1e9;',
  '    vector<int> dist(n, INF);',
  '    dist[src] = 0;',
  '    for (int round = 0; round <= k; ++round) { // k+1 flights',
  '        vector<int> next = dist;   // read old, write new',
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
const KW = /\b(int|const|for|auto|if|return)\b/g, TY = /\b(vector)\b/g;
function codeLine(ctx, s, x, y, size, reveal) {
  ctx.save(); ctx.font = font('mono', size); const cw = ctx.measureText('M').width;
  if (reveal < 1) { ctx.beginPath(); ctx.rect(x - 2, y - size * 1.2, cw * s.length * reveal + 4, size * 1.8); ctx.clip(); }
  const ci = s.indexOf('//'), code = ci >= 0 ? s.slice(0, ci) : s;
  const colors = new Array(s.length).fill(C.ink);
  let m; KW.lastIndex = 0; while ((m = KW.exec(code))) for (let j = 0; j < m[0].length; j++) colors[m.index + j] = '#2f4bb0';
  TY.lastIndex = 0; while ((m = TY.exec(code))) for (let j = 0; j < m[0].length; j++) colors[m.index + j] = C.coral;
  const NUM = /\b\d+(e\d+)?\b|INF/g; while ((m = NUM.exec(code))) for (let j = 0; j < m[0].length; j++) colors[m.index + j] = '#1d8a76';
  if (ci >= 0) for (let j = ci; j < s.length; j++) colors[j] = '#9097ad';
  let j = 0;
  // one glyph at a time: no font ligatures (so != stays !=, <= stays <=)
  for (; j < s.length; j++) { if (s[j] === ' ') continue; ctx.fillStyle = colors[j]; ctx.font = (colors[j] === '#2f4bb0' ? 'bold ' : '') + font('mono', size); ctx.fillText(s[j], x + j * cw, y); }
  ctx.restore();
  return cw;
}
// highlighted lines per moment
function codeMarks(t) {
  const M = [];
  const add = (lines, t0, t1) => { if (t >= t0 && t < t1) lines.forEach((l) => M.push([l, P(t, t0, 0.5)])); };
  add([2, 3, 4], at('c5_init', 3.6), endOf('c5_init'));
  add([5], at('c5_loop', 0.3), endOf('c5_loop')); add([6], at('c5_loop', 2.4), endOf('c5_loop')); add([12], at('c5_loop', 5.6), endOf('c5_loop'));
  add([7, 8, 9, 10], at('c5_relax', 0.3), at('c5_relax', 7.4)); add([14], at('c5_relax', 7.4), endOf('c5_relax'));
  DRY.forEach((c) => add([9, 10], c.t0, c.t0 + c.d - 0.1));
  COPY.forEach((c) => add([12], c, c + 1.6));
  add([6], at('c5_r0', 0.8), at('c5_r0', 2.2)); add([6], at('c5_r1', 0.5), at('c5_r1', 1.9));
  add([14], at('c5_end', 0.3), at('c5_end', 3.0));
  return M;
}
let DRY = [], COPY = [], LEDGER = { dist: [], next: [] };
function buildDryRun() {
  const R0 = [
    { e: 0, ok: true, s: '0 → 1:  0 + 100 < ∞   next[1] = 100' },
    { e: 1, ok: false, s: '1 → 2:  dist[1] = ∞   skip' },
    { e: 2, ok: false, s: '2 → 0:  dist[2] = ∞   skip' },
    { e: 3, ok: false, s: '1 → 3:  dist[1] = ∞   skip' },
    { e: 4, ok: false, s: '2 → 3:  dist[2] = ∞   skip' },
  ];
  const R1 = [
    { e: 0, ok: false, s: '0 → 1:  0 + 100 = 100, not < 100' },
    { e: 1, ok: true, s: '1 → 2:  100 + 100 < ∞   next[2] = 200' },
    { e: 2, ok: false, s: '2 → 0:  old dist[2] = ∞   skip' },
    { e: 3, ok: true, s: '1 → 3:  100 + 600 < ∞   next[3] = 700' },
    { e: 4, ok: false, s: '2 → 3:  old dist[2] = ∞   skip' },
  ];
  R0.forEach((c, j) => DRY.push({ ...c, round: 0, t0: at('c5_r0', 2.6 + j * 1.95), d: 1.95 }));
  R1.forEach((c, j) => DRY.push({ ...c, round: 1, t0: at('c5_r1', 2.0 + j * 2.2), d: 2.2 }));
  COPY = [at('c5_r0', 12.6), at('c5_r1', 13.4)];
  const D = LEDGER.dist, N = LEDGER.next;
  for (let i = 0; i < 4; i++) { D.push({ i, t: at('c5_init', 5.0 + i * 0.12), v: INF }); }
  D.push({ i: 0, t: at('c5_init', 6.6), v: 0 });
  // c5_loop: show next appearing as a copy
  for (let i = 0; i < 4; i++) N.push({ i, t: at('c5_loop', 3.0), v: i === 0 ? 0 : INF });
  for (let i = 0; i < 4; i++) N.push({ i, t: at('c5_r0', 1.0), v: i === 0 ? 0 : INF });
  N.push({ i: 1, t: DRY[0].t0 + 0.9, v: 100 });
  D.push({ i: 1, t: COPY[0] + 0.7, v: 100 });
  for (let i = 0; i < 4; i++) N.push({ i, t: at('c5_r1', 0.8), v: [0, 100, INF, INF][i] });
  N.push({ i: 2, t: DRY[6].t0 + 0.9, v: 200 }); N.push({ i: 3, t: DRY[8].t0 + 0.9, v: 700 });
  D.push({ i: 2, t: COPY[1] + 0.7, v: 200 }); D.push({ i: 3, t: COPY[1] + 0.7, v: 700 });
}
function ledgerVal(row, i, t) { return valAt(LEDGER[row].filter((e) => e.i === i), t); }
function drawCode(ctx, t) {
  const t0 = at('c5_init', 0.2), t1 = at('c5_end', 2.4);
  if (t < t0 || t > t1 + 1.2) return;
  const x = 36 + lerp(-1100, 0, P(t, t0, 1.0, Ease.out5)) + lerp(0, -1150, P(t, t1, 0.9, Ease.in));
  ctx.save(); ctx.translate(x, 98); ctx.rotate(-0.006);
  blit(ctx, SP.code, 0, 0);
  text(ctx, 'C++', 870, 58, { f: 'brush', size: 44, color: C.coral });
  const marks = codeMarks(t);
  marks.forEach(([l, p]) => highlighter(ctx, 70, 100 - 10 + l * 42 - 30, 900, 38, p, 'rgba(242,193,78,.5)', l + 3));
  CODE.forEach((s, j) => codeLine(ctx, s, 76, 100 - 10 + j * 42, 23.5, P(t, at('c5_init', 0.7 + j * 0.11), 0.35, Ease.lin)));
  ctx.restore();
}
function drawLedger(ctx, t) {
  const t0 = at('c5_init', 4.6), t1 = at('c5_end', 2.4);
  if (t < t0 || t > t1 + 1) return;
  const a = env(t, t0, t1, 0.4, 0.8);
  ctx.save(); ctx.globalAlpha *= a;
  const X0 = 1220, DX = 162, YD = 600, YN = 760;
  // round label
  let round = null; if (t >= at('c5_r0', 0.3) && t < at('c5_r1', 0.2)) round = 0; else if (t >= at('c5_r1', 0.2) && t < endOf('c5_r1')) round = 1;
  if (round != null) {
    const rt = round ? at('c5_r1', 0.2) : at('c5_r0', 0.3);
    blit(ctx, cached('round' + round, () => tagSprite('round ' + round, C.mustard)), 1120, 548, 1.25 * P(t, rt, 0.4, Ease.back));
    text(ctx, `flight ${round + 1} of k+1 = 2`, 1220, 560, { size: 34, color: C.cream, alpha: P(t, rt + 0.3, 0.4) });
  }
  text(ctx, 'dist', 1080, YD + 64, { f: 'mono', size: 32, color: C.mustard });
  const nextVis = env(t, at('c5_loop', 2.8), at('c5_relax', 0), 0.3, 0.4) + env(t, at('c5_r0', 0.8), endOf('c5_r1'), 0.3, 0.4);
  const checking = DRY.find((c) => t >= c.t0 && t < c.t0 + c.d);
  for (let i = 0; i < 4; i++) {
    const [v, ft] = ledgerVal('dist', i, t);
    if (v == null) continue;
    const read = checking && EDGES[checking.e][0] === i ? 0.8 : 0, fin = i === 3 && t > at('c5_end', 0.3) ? 0.9 : 0;
    drawCard(ctx, i, X0 + i * DX, YD, v, t, ft, { w: 130, h: 104, glow: Math.max(read, fin), glowColor: fin ? C.mustard : '#9fd8c9', s: 1 + fin * 0.12 * P(t, at('c5_end', 0.3), 0.5, Ease.back) });
  }
  if (nextVis > 0) {
    ctx.save(); ctx.globalAlpha *= clamp(nextVis);
    text(ctx, 'next', 1080, YN + 64, { f: 'mono', size: 32, color: C.cream });
    for (let i = 0; i < 4; i++) {
      const [v, ft] = ledgerVal('next', i, t); if (v == null) continue;
      const write = checking && checking.ok && EDGES[checking.e][1] === i ? 0.8 : 0;
      // copy: next cards fly up into dist
      let dy = 0; COPY.forEach((c) => { const u = (t - c) / 0.7; if (u > 0 && u < 1.6) dy = -(YN - YD) * Ease.inOut(clamp(u)) * (u < 1 ? 1 : 0); });
      const ca = COPY.some((c) => t > c + 0.7 && t < c + 1.6) ? 0 : 1;
      drawCard(ctx, i, X0 + i * DX, YN + dy, v, t, ft, { w: 130, h: 104, glow: write, alpha: ca });
    }
    ctx.restore();
  }
  if (checking) {
    const al = env(t, checking.t0, checking.t0 + checking.d - 0.05, 0.2, 0.2);
    text(ctx, checking.s, 1080, 915, { f: 'mono', size: 27, color: checking.ok ? C.mustard : '#c9cbe0', alpha: al, reveal: P(t, checking.t0, 0.5, Ease.lin) });
  }
  COPY.forEach((c) => { const al = env(t, c, c + 1.6, 0.2, 0.3); if (al > 0) text(ctx, 'dist = next', 1080, 915, { f: 'mono', size: 30, color: C.cream, alpha: al }); });
  if (t > at('c5_end', 0.6)) text(ctx, 'return dist[3] = 700', 1080, 915, { f: 'mono', size: 32, color: C.mustard, reveal: P(t, at('c5_end', 0.6), 0.8, Ease.lin) });
  ctx.restore();
}
function drawEnding(ctx, t) {
  const E = 'c5_end'; if (t < at(E, 8.0)) return;
  const [x, y] = cityPos(3, t);
  burst(ctx, x, y - 80, t, at(E, 8.3), 110);
  const r = mulberry32(99);
  for (let i = 0; i < 90; i++) {
    const t0 = at(E, 8.3) + r() * 0.3, age = t - t0; if (age < 0) continue;
    const vx = (r() - 0.5) * 900, vy = -400 - r() * 600, px = x + vx * age, py = y - 60 + vy * age + 700 * age * age;
    if (py > H + 20) continue;
    ctx.save(); ctx.translate(px, py); ctx.rotate(age * (4 + r() * 8)); ctx.fillStyle = [C.coral, C.mustard, C.teal, C.lilac, C.paper][i % 5];
    ctx.fillRect(-7, -4 * Math.abs(Math.cos(age * 9 + i)), 14, 8 * Math.abs(Math.cos(age * 9 + i)) + 1); ctx.restore();
  }
  stamp(ctx, 'answer: 700', x - 440, y + 70, at(E, 8.5), t, { color: '#6ad9bd', size: 64, rot: -0.08 });
}

// ============================================================ titles, chapter cards, tab, captions
function drawTitle(ctx, t) {
  const a = 1 - P(t, at('c1_cities', 0.1), 0.6); if (a <= 0) return;
  const k = P(t, 0.3, 0.9, Ease.back);
  ctx.save(); ctx.globalAlpha *= a; ctx.translate(560, 300 + (1 - k) * -400); ctx.rotate(-0.03);
  blit(ctx, cached('titleCard', () => notebookSprite(900, 330, 720, { spacing: 56, first: 110 })), -450, -165);
  text(ctx, 'LeetCode 787', -380, -64, { size: 40, color: C.coral });
  text(ctx, 'Cheapest Flights', -380, 32, { f: 'brush', size: 104, color: C.ink, reveal: P(t, 0.9, 1.0, Ease.lin) });
  text(ctx, 'Within K Stops', -300, 124, { f: 'brush', size: 88, color: C.pen, reveal: P(t, 1.8, 0.9, Ease.lin) });
  ctx.restore();
  // hello from Pip
  const hi = env(t, 3.4, 6.8, 0.4, 0.4);
  if (hi > 0) { const p = pipPose(t); text(ctx, 'hi, I\'m Pip!', p.x + 50 * p.s, p.y - 160 * p.s, { size: 46, color: C.cream, alpha: hi, stroke: 8, strokeColor: C.sky3 }); }
}
const CH_START = { 1: 'c1_cities', 2: 'c2_tree', 3: 'c3_intro', 4: 'c4_brute', 5: 'c5_init' };
function drawChapterCard(ctx, t) {
  for (const [n, id] of Object.entries(CH_START)) {
    const t0 = at(id); if (t < t0 || t > t0 + 3.2) continue;
    const dim = env(t, t0, t0 + 2.5, 0.35, 0.5);
    ctx.save(); ctx.fillStyle = `rgba(8,10,35,${0.42 * dim})`; ctx.fillRect(0, 0, W, H); ctx.restore();
    const kin = P(t, t0, 0.6, Ease.back), kout = P(t, t0 + 2.45, 0.55, Ease.in);
    ctx.save(); ctx.translate(960, 520 + (1 - kin) * 760 - kout * 860); ctx.rotate(lerp(0.18, -0.025, kin) - kout * 0.12);
    blit(ctx, SP.chapter, -490, -200);
    text(ctx, `Chapter ${n} of 5`, -400, -78, { size: 48, color: C.pen });
    text(ctx, CH_TITLES[n], -400, 70, { f: 'brush', size: 132, color: C.ink, reveal: P(t, t0 + 0.4, 0.9, Ease.lin) });
    drawPlane(ctx, 340, -96, -0.2, 0.9, { t });
    ctx.restore();
  }
}
function chapterAt(t) { let c = 0; for (const s of TIMELINE) if (t >= s.start) c = s.chapter; return c; }
function drawTab(ctx, t) {
  const ch = chapterAt(t); if (ch === 0) return;
  const k = P(t, at('c1_cities', 2.8), 0.5, Ease.out);
  ctx.save(); ctx.translate(-420 * (1 - k), 0);
  blit(ctx, cached('tab' + ch, () => sprite(460, 100, 20, 20, (g) => {
    paper(g, rrPts(0, 0, 420, 58, 6), C.paper, { seed: 950 + ch, edge: 0, shadow: 10, tex: 0.4 });
    g.font = font('hand', 32); g.fillStyle = C.ink; g.textBaseline = 'middle'; g.fillText(`${ch} · ${CH_TITLES[ch]}`, 20, 31);
    for (let i = 1; i <= 5; i++) { g.fillStyle = i <= ch ? CITY[(i - 1) % 4] : 'rgba(29,37,89,.18)'; g.beginPath(); g.arc(290 + i * 22, 30, 7, 0, 7); g.fill(); }
  }, 2)), 30, 24, 1, -0.01);
  ctx.restore();
}
function buildCaptions() {
  for (const s of TIMELINE) {
    let parts = s.caption.split(/(?<=[.!?:])\s+(?=[A-Z0-9(])/);
    const out = [];
    for (const p of parts) {
      if (out.length && (out[out.length - 1] + ' ' + p).length <= 62) out[out.length - 1] += ' ' + p;
      else if (p.length > 74) { const mid = p.lastIndexOf(', ', Math.floor(p.length * 0.6)); if (mid > 10) { out.push(p.slice(0, mid + 1)); out.push(p.slice(mid + 2)); } else out.push(p); }
      else out.push(p);
    }
    const t0 = s.start + 0.35, span = s.spoken, total = out.reduce((a, b) => a + b.length + 8, 0);
    let c = t0;
    out.forEach((p, j) => { const d = span * (p.length + 8) / total; CAPS.push({ s: p, t0: c, t1: j === out.length - 1 ? Math.min(c + d + 1.0, s.start + s.dur - 0.05) : c + d }); c += d; });
  }
}
function drawCaption(ctx, t) {
  const c = CAPS.find((c) => t >= c.t0 - 0.12 && t < c.t1 + 0.12); if (!c) return;
  const a = env(t, c.t0 - 0.12, c.t1, 0.12, 0.12);
  const sp = cached('cap' + c.s, () => {
    const w = measure(CTX, c.s, 'hand', 40) + 80;
    return sprite(w + 40, 110, w / 2 + 20, 55, (g) => {
      paper(g, [[-w / 2, -32], [w / 2, -30], [w / 2 + 4, 31], [-w / 2 - 3, 32]], C.paper, { seed: c.s.length, edge: 0, shadow: 14, tex: 0.35 });
      g.font = font('hand', 40); g.fillStyle = C.ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(c.s, 0, 2);
    }, 1.5);
  });
  blit(ctx, sp, 960, 1012 + (1 - a) * 8, 1, 0, a);
}
function buildSfx() {
  sfx(0.3, 'whoosh', 0.6); sfx(0.9, 'write'); sfx(1.8, 'write');
  for (let i = 1; i < 4; i++) sfx(at('c1_cities', 1.2 + 0.5 * i), 'pop');
  sfx(at('c1_cities', 0.1), 'page'); sfx(at('c1_cities', 2.4), 'write', 0.6);
  EDGES.forEach((_, e) => { sfx(at('c1_flights', 1.6 + e * 1.9), 'swish', 0.5); sfx(at('c1_flights', 2.6 + e * 1.9), 'pop', 0.7); sfx(at('c1_flights', 1.6 + e * 1.9), 'write', 0.5); });
  sfx(at('c1_sdk', 0.8), 'pop', 0.6); sfx(at('c1_sdk', 2.6), 'chime', 0.6);
  [[0.95], [3.3]].forEach(([o]) => sfx(at('c1_routeA', o), 'whoosh'));
  sfx(at('c1_routeA', 5.1), 'chime');
  [0.6, 2.6, 4.6].forEach((o) => sfx(at('c1_routeB', o), 'whoosh', 0.5));
  sfx(at('c1_routeB', 6.8), 'stamp'); sfx(at('c1_routeB', 8.6), 'write', 0.6); sfx(at('c1_routeB', 9.3), 'write', 0.4);
  sfx(at('c1_ex2', 0.15), 'page'); sfx(at('c1_ex2', 0.3), 'whoosh', 0.6);
  [3.4, 5.0, 8.0].forEach((o) => sfx(at('c1_ex2', o), 'whoosh', 0.5)); sfx(at('c1_ex2', 7.4), 'stamp', 0.7); sfx(at('c1_ex2', 6.3), 'chime', 0.6); sfx(at('c1_ex2', 9.9), 'chime', 0.6);
  for (const id of Object.values(CH_START)) sfx(at(id), 'page');
  sfx(at('c2_tree', 0.4), 'boing'); TREE_T.forEach((o, i) => i && sfx(at('c2_tree', o), 'pop', 0.7));
  sfx(at('c2_cut', 0.4), 'snip'); sfx(at('c2_cut', 1.9), 'fall'); sfx(at('c2_cut', 5.0), 'chime'); sfx(at('c2_cut', 7.4), 'stamp');
  [0.9, 2.5, 4.1].forEach((o) => sfx(at('c2_cost', o), 'pops')); sfx(at('c2_cost', 7.2), 'pop');
  sfx(at('c3_intro', 0.4), 'boing');
  for (const q of ['c3_q1', 'c3_q2', 'c3_q3', 'c3_q4']) {
    sfx(at(q), 'whoosh', 0.5); sfx(at(q, 0.5), 'write', 0.5);
    for (let k = 0; k < Math.floor(T[q].think); k++) sfx(endOf(q) - T[q].think + k, 'tick');
  }
  for (const a of ['c3_a1', 'c3_a2', 'c3_a3', 'c3_a4']) { sfx(at(a, 0.1), 'chime', 0.7); sfx(at(a, 0.4), 'write', 0.5); }
  Q3_CHECKS.forEach((c, j) => { if (c.ok) sfx(at('c3_a3', 2.0 + j * 1.9 + 0.8), 'flip'); });
  Q4_STEPS.forEach((c) => { if (c.val != null) sfx(at('c3_a4', c.t + 0.5), 'flip'); });
  sfx(at('c3_a4', 7.5), 'stamp'); sfx(at('c3_a4', 10.3), 'whoosh', 0.5);
  sfx(at('c4_brute', 0.6), 'boing');
  BOARD.forEach(([id], r) => sfx(at(id, r === 0 ? 3.0 : 0.4), 'flap'));
  sfx(at('c4_dij', 4.6), 'stamp'); sfx(at('c4_bf', 6.2), 'stamp'); sfx(at('c4_bf', 6.3), 'chime');
  sfx(at('c5_init', 0.6), 'boing'); sfx(at('c5_init', 0.7), 'type', 1);
  DRY.forEach((c) => { sfx(c.t0, 'tick', 0.6); if (c.ok) sfx(c.t0 + 0.9, 'flip'); });
  COPY.forEach((c) => sfx(c, 'whoosh', 0.5));
  sfx(at('c5_end', 0.4), 'chime'); [5.0, 6.8].forEach((o) => sfx(at('c5_end', o), 'whoosh')); sfx(at('c5_end', 8.3), 'tada'); sfx(at('c5_end', 8.5), 'stamp');
  SFX.sort((a, b) => a.t - b.t);
  SHAKES = SFX.filter((s) => s.type === 'stamp').map((s) => s.t);
}
function initStory() {
  for (const s of TIMELINE) T[s.id] = { ...s, end: s.start + s.dur };
  TOTAL = TIMELINE[TIMELINE.length - 1].start + TIMELINE[TIMELINE.length - 1].dur;
  NB = nbLines(); buildDryRun(); buildCaptions(); buildSfx();
  window.TOTAL = TOTAL; window.SFX = SFX;
}
function drawFrame(ctx, t) {
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  let sx = 0, sy = 0;
  for (const s of SHAKES) { const u = t - s; if (u > 0 && u < 0.3) { sx += Math.sin(u * 70) * 7 * (1 - u / 0.3); sy += Math.cos(u * 55) * 5 * (1 - u / 0.3); } }
  ctx.save(); ctx.translate(sx, sy);
  drawSky(ctx, t);
  drawMap(ctx, t);
  drawTree(ctx, t); drawFan(ctx, t);
  drawStrips(ctx, t); drawQ3(ctx, t); drawQ4(ctx, t);
  drawMechanism(ctx, t);
  drawPipLayer(ctx, t);
  drawEnding(ctx, t);
  drawThought(ctx, t);
  drawPostcard(ctx, t);
  drawNotebook(ctx, t);
  drawBoard(ctx, t); drawSticky(ctx, t);
  drawCode(ctx, t); drawLedger(ctx, t);
  drawQuestion(ctx, t);
  drawTitle(ctx, t);
  drawChapterCard(ctx, t);
  drawTab(ctx, t);
  ctx.restore();
  drawCaption(ctx, t);
  ctx.drawImage(GRAIN, 0, 0);
  // fade in / out
  const f = Math.max(1 - P(t, 0, 0.8, Ease.lin), P(t, TOTAL - 1.0, 1.0, Ease.lin));
  if (f > 0) { ctx.fillStyle = `rgba(5,6,25,${f})`; ctx.fillRect(0, 0, W, H); }
}
