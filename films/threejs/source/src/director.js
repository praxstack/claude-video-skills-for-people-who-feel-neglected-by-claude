// The director: given a time t, sets every actor's state. All beats are tied to scene/narration times.
import * as THREE from 'three';
import { st, en, as, av, p, ease, easeOut, backOut, clamp, lerp, win, TOTAL } from './util.js';
import { CITY_POS, CITY_COL, LOOK, buildCities, buildEdge, buildPlane, buildTrail, buildFlag, waveFlag, buildTree, buildRings, buildMemo, buildHeap, setSprite, setCity } from './actors.js';

export function createDirector(scene) {
  const cities = buildCities(scene);
  const E = {
    '01': buildEdge(scene, 0, 1, 100, 0, 0.42), '12': buildEdge(scene, 1, 2, 100, 0, 0.62), '20': buildEdge(scene, 2, 0, 100, 0, 0.5),
    '13': buildEdge(scene, 1, 3, 600, 0, 0.5), '23': buildEdge(scene, 2, 3, 200, 0, 0.58), 'x02': buildEdge(scene, 0, 2, 500, 1.6, 0.5),
  };
  const EX1 = ['01', '12', '20', '13', '23'];
  const plane = buildPlane(scene), trail = buildTrail(scene);
  const ghosts = [buildPlane(scene, true), buildPlane(scene, true)], gtrails = [buildTrail(scene, 18, '#7fe8ff'), buildTrail(scene, 18, '#7fe8ff')];
  const fStart = buildFlag(scene, 'START', '#2fd6b5', true), fGoal = buildFlag(scene, 'GOAL', '#ffd23f');
  const tree = buildTree(scene); tree.g.position.set(0, 9.2, -2); tree.g.scale.setScalar(2.1);
  const rings = buildRings(scene, 4), memo = buildMemo(scene), heap = buildHeap(scene);

  // ---------- plane paths ----------
  const edgeKey = (a, b, ex2) => (ex2 && a === 0 && b === 2 ? 'x02' : `${a}${b}`);
  const routeFn = (cities_, ex2 = false) => {
    const legs = []; for (let i = 0; i + 1 < cities_.length; i++) legs.push(E[edgeKey(cities_[i], cities_[i + 1], ex2)].curve);
    const L = legs.length, dwell = L > 1 ? 0.1 : 0, ld = (1 - dwell * (L - 1)) / L;
    return u => {
      for (let i = 0; i < L; i++) {
        const a = i * (ld + dwell);
        if (u < a + ld || i === L - 1) return legs[i].getPoint(ease(clamp((u - a) / ld)));
        if (u < a + ld + dwell) return legs[i].getPoint(1);
      }
    };
  };
  const loopFn = (r, h, a0, turns, rz = r, cz = 0) => u => { const a = a0 + u * turns * Math.PI * 2; return new THREE.Vector3(Math.cos(a) * r, h + Math.sin(a * 2) * 0.6, cz + Math.sin(a) * rz); };
  const startOf = k => E[k].curve.getPoint(0);
  // a path list; 'glide' segments start wherever the previous one ended
  function makePath(segs) {
    let last = segs[0].fn ? segs[0].fn(0) : new THREE.Vector3();
    for (const s of segs) {
      if (s.to) { const S = last.clone(), T = s.to.clone(), h = 2.2 + S.distanceTo(T) * 0.22; const C = S.clone().lerp(T, 0.5).add(new THREE.Vector3(0, h, 0)); s.fn = u => { const v = ease(u); return S.clone().multiplyScalar((1 - v) ** 2).add(C.clone().multiplyScalar(2 * v * (1 - v))).add(T.clone().multiplyScalar(v * v)); }; }
      s.end = s.fn(1); s.begin = s.fn(0); last = s.end;
    }
    return t => {
      let s = null; for (const x of segs) if (x.t0 <= t) s = x;
      if (!s) return { pos: segs[0].begin.clone(), moving: false, seg: null };
      if (t <= s.t1) return { pos: s.fn(clamp((t - s.t0) / (s.t1 - s.t0))), moving: true, seg: s };
      return { pos: s.end.clone(), moving: false, seg: s };
    };
  }
  const scan = (id, i) => av(id, id === 's40' ? [0.25, 0.4, 0.52, 0.64, 0.76][i] : [0.03, 0.14, 0.27, 0.37, 0.56][i]);
  const P = makePath([
    { t0: 0, t1: as('s01', -1.4), fn: (() => { const c = new THREE.CatmullRomCurve3([[40, 20, -10], [24, 9, 6], [13, 6.5, 13], [2, 6, 17], [-10, 6, 12], [-15, 6.5, 0], [-10, 6, -11], [2, 6.5, -14], [12, 6, -8]].map(v => new THREE.Vector3(...v))); return u => c.getPointAt(u); })() },
    { t0: as('s01', -1.4), t1: av('s02', 0.85), to: startOf('01') },
    { t0: av('s07', 0.02), t1: av('s07', 0.62), fn: routeFn([0, 1, 3]) },
    { t0: av('s07', 0.86), t1: av('s08', 0.06), to: startOf('01') },
    { t0: av('s08', 0.08), t1: av('s08', 0.62), fn: routeFn([0, 1, 2, 3]) },
    { t0: st('s11'), t1: av('s11', 0.1), to: startOf('01') },
    { t0: av('s11', 0.12), t1: av('s11', 0.45), fn: routeFn([0, 1, 2]) },
    { t0: av('s11', 0.8), t1: av('s12', 0.1), to: startOf('x02') },
    { t0: av('s12', 0.15), t1: av('s12', 0.55), fn: routeFn([0, 2], true) },
    { t0: st('s13'), t1: as('s13', 1.4), to: startOf('01') },
    { t0: av('s18', 0.0), t1: av('s18', 0.5), fn: routeFn([0, 1, 3]) },
    { t0: st('s22'), t1: as('s22', 1.6), to: startOf('01') },
    { t0: av('s23', 0.02), t1: av('s23', 0.66), fn: routeFn([0, 1, 2, 3]) },
    { t0: st('s25'), t1: as('s25', 1.6), to: startOf('01') },
    { t0: av('s26', 0.12), t1: av('s26', 0.8), fn: routeFn([0, 1, 2, 3]) },
    { t0: st('s28'), t1: as('s28', 1.6), to: loopFn(12, 5.5, 0.0, 0, 7.5, -3.5)(0) },
    { t0: as('s28', 1.6), t1: en('s33'), fn: loopFn(12, 5.5, 0.0, -(en('s33') - as('s28', 1.6)) / 24, 7.5, -3.5) },
    { t0: en('s33'), t1: as('s34', 1.8), to: startOf('01') },
    { t0: scan('s40', 0), t1: scan('s40', 0) + 1.3, fn: routeFn([0, 1]) },
    { t0: scan('s41', 3), t1: scan('s41', 3) + 1.4, fn: routeFn([1, 3]) },
    { t0: as('s43', 0.6), t1: en('s43') + 0.5, to: new THREE.Vector3(45, 12, -75) },
  ]);
  const G0 = makePath([
    { t0: av('s13', 0.25), t1: av('s13', 0.5), fn: routeFn([0, 1]) },
    { t0: av('s13', 0.55), t1: av('s13', 0.85), fn: routeFn([1, 3]) },
  ]);
  const G1 = makePath([
    { t0: av('s13', 0.55), t1: av('s13', 0.85), fn: routeFn([1, 2]) },
    { t0: scan('s41', 1), t1: scan('s41', 1) + 1.3, fn: routeFn([1, 2]) },
  ]);
  const ghostVis = [t => win(t, av('s13', 0.2), en('s15'), 0.3, 0.6), t => win(t, av('s13', 0.52), en('s15'), 0.3, 0.6) + win(t, scan('s41', 1) - 0.2, en('s42'), 0.3, 0.6)];

  // A flyer faces along its motion; parked, along its last 0.3 s of motion, level; parked longer, the way it faced
  // the frame before. That frame-before heading comes from a table of every 30 fps frame from 0, built once per path,
  // not from state the previous frame left on the object, so a render worker whose chunk starts mid-park (or a still)
  // poses a flyer exactly as a one-worker render does, instead of facing +X.
  const HFPS = 30, headings = new Map();
  function heading(path, t, prev) {
    const now = path(t), ahead = path(t + 0.04);
    let dir = ahead.pos.clone().sub(now.pos);
    if (dir.lengthSq() < 1e-6) { // parked: face along the last motion, level
      const back = path(t - 0.3); dir = now.pos.clone().sub(back.pos);
      if (dir.lengthSq() < 1e-6) { const h = prev(); dir = h ? h.clone() : new THREE.Vector3(1, 0, 0); }
      dir.y = 0;
    }
    return dir.normalize();
  }
  function headingBefore(path, t) { // the heading of the last 30 fps frame before t
    let H = headings.get(path);
    if (!H) { H = []; for (let f = 0; f <= Math.ceil(TOTAL * HFPS); f++) H.push(heading(path, f / HFPS, () => H[f - 1])); headings.set(path, H); }
    const k = Math.min(H.length - 1, Math.ceil(t * HFPS - 1e-6) - 1);
    return k >= 0 ? H[k] : null;
  }

  function poseFlyer(obj, path, t, trailMesh, vis = 1) {
    const now = path(t);
    const bob = now.moving ? 0 : Math.sin(t * 2.2) * 0.08;
    obj.position.copy(now.pos).add(new THREE.Vector3(0, bob, 0));
    const dir = heading(path, t, () => headingBefore(path, t));
    obj.lookAt(obj.position.clone().add(dir));
    obj.visible = vis > 0.02;
    obj.traverse(o => { if (o.material && o.material.transparent && o !== obj) o.material.opacity = 0.55 * vis; });
    const dummy = new THREE.Object3D(); const n = trailMesh.count;
    for (let i = 0; i < n; i++) {
      const q = path(t - (i + 1) * 0.035).pos; const moved = q.distanceTo(now.pos) > 0.05;
      dummy.position.copy(q); dummy.scale.setScalar(moved && vis > 0.02 ? (1 - i / n) * 1.3 : 0.0001); dummy.updateMatrix(); trailMesh.setMatrixAt(i, dummy.matrix);
    }
    trailMesh.instanceMatrix.needsUpdate = true;
  }

  // ---------- edge looks ----------
  const LK = [];
  const hl = (t0, t1, keys, look) => LK.push({ t0, t1, keys, look });
  const allBut = ks => Object.keys(E).filter(k => !ks.includes(k));
  hl(av('s07', 0.02), av('s07', 0.62), ['01', '13'], 'hot'); hl(av('s07', 0.62), en('s07'), ['01', '13'], 'good');
  hl(st('s08'), en('s08'), ['13'], 'dim');
  hl(av('s08', 0.07), av('s08', 0.62), ['01', '12', '23'], 'hot'); hl(av('s08', 0.62), en('s08'), ['01', '12', '23'], 'bad');
  hl(st('s09'), en('s09'), ['01', '13'], 'good'); hl(st('s09'), en('s09'), ['12', '20', '23'], 'dim');
  hl(st('s10'), en('s10'), EX1, 'dim'); hl(av('s10', 0.14), av('s10', 0.5), ['01', '12', '23'], 'good');
  hl(st('s11'), en('s12'), ['x02'], 'idle');
  hl(av('s11', 0.12), av('s11', 0.45), ['01', '12'], 'hot'); hl(av('s11', 0.45), en('s11'), ['01', '12'], 'good');
  hl(st('s12'), en('s12'), ['01', '12'], 'dim'); hl(av('s12', 0.15), av('s12', 0.55), ['x02'], 'hot'); hl(av('s12', 0.55), en('s12'), ['x02'], 'good');
  hl(st('s13'), en('s15'), EX1, 'dim'); hl(av('s13', 0.25), en('s15'), ['01'], 'cool'); hl(av('s13', 0.55), en('s15'), ['12', '13'], 'cool');
  hl(av('s14', 0.1), en('s14'), ['12'], 'dim'); hl(av('s14', 0.55), en('s14'), ['01', '13'], 'good');
  hl(av('s18', 0.0), av('s18', 0.5), ['01', '13'], 'hot'); hl(av('s18', 0.5), en('s18'), ['01', '13'], 'good');
  hl(av('s19', 0.45), en('s21'), ['01'], 'good'); hl(av('s19', 0.45), en('s21'), ['20', '23'], 'dim');
  hl(av('s20', 0.2), av('s20', 0.4), ['12', '13'], 'hot'); hl(av('s20', 0.4), en('s21'), ['12', '13'], 'good');
  hl(av('s23', 0.02), av('s23', 0.66), ['01', '12', '23'], 'hot'); hl(av('s23', 0.66), en('s23'), ['01', '12', '23'], 'bad'); hl(st('s23'), en('s23'), ['13', '20'], 'dim');
  hl(st('s24'), en('s24'), ['12', '20', '13', '23'], 'dim'); hl(av('s24', 0.4), en('s24'), ['01'], 'good');
  hl(st('s26'), en('s27'), ['13', '20'], 'dim'); hl(av('s26', 0.12), av('s26', 0.8), ['01', '12', '23'], 'hot'); hl(av('s26', 0.8), en('s27'), ['01', '12', '23'], 'bad');
  for (const f of [0.08, 0.32]) hl(av('s33', f), av('s33', f + 0.14), EX1, 'hot');
  // dry run scans: flight order is 01, 12, 20, 13, 23
  const fired = { s40: [true, false, false, false, false], s41: [false, true, false, true, false] };
  for (const id of ['s40', 's41']) EX1.forEach((k, i) => {
    hl(scan(id, i), scan(id, i) + 0.7, [k], 'hot');
    hl(scan(id, i) + 0.7, en(id), [k], fired[id][i] ? 'good' : 'dim');
  });
  hl(st('s42'), en('s42'), ['12', '20', '23'], 'dim'); hl(st('s42'), en('s42'), ['01', '13'], 'good');
  const lookAt = (k, t) => { let L = 'idle'; for (const x of LK) if (x.keys.includes(k) && x.t0 <= t && t < x.t1) L = x.look; return L; };
  const lastChange = (k, t) => { let b = -1; for (const x of LK) if (x.keys.includes(k)) { if (x.t0 <= t && x.t0 > b) b = x.t0; if (x.t1 <= t && x.t1 > b) b = x.t1; } return b; };
  const mixLook = (k, t) => {
    const now = LOOK[lookAt(k, t)], b = lastChange(k, t);
    if (b < 0) return { col: now[0], i: now[1], o: lookAt(k, t) === 'dim' ? 0.45 : 1 };
    const prevName = lookAt(k, b - 1e-4), prev = LOOK[prevName], u = easeOut(p(t, b, 0.35));
    const c = new THREE.Color(prev[0]).lerp(new THREE.Color(now[0]), u);
    const o0 = prevName === 'dim' ? 0.45 : 1, o1 = lookAt(k, t) === 'dim' ? 0.45 : 1;
    return { col: '#' + c.getHexString(), i: lerp(prev[1], now[1], u), o: lerp(o0, o1, u) };
  };
  const drawProg = (k, t) => {
    if (k === 'x02') return ease(p(t, av('s11', 0.5), 0.9)) * (1 - ease(p(t, st('s13'), 0.6)));
    const i = EX1.indexOf(k), base = ease(p(t, av('s04', [0.0, 0.2, 0.4, 0.6, 0.8][i]), 0.9));
    if (['20', '13', '23'].includes(k)) return base * (1 - ease(p(t, st('s11'), 0.7)) + ease(p(t, st('s13') + 0.3 + i * 0.12, 0.8)) * (t > st('s13') ? 1 : 0));
    return base;
  };

  // ---------- value boards above cities ----------
  const BD = [];
  const bd = (t, vals, sty) => BD.push({ t, vals, sty });
  const I = '∞';
  bd(0, null);
  bd(av('s19', 0.5), ['0', '100', I, I], 'nnii');
  bd(av('s20', 0.35), ['0', '100', '200', '700'], 'nnNN'); bd(av('s21', 0), ['0', '100', '200', '700'], 'nnnn');
  bd(st('s22'), ['0', I, I, I], 'niii');
  bd(av('s23', 0.2), ['0', '100', I, I], 'nNii'); bd(av('s23', 0.43), ['0', '100', '200', I], 'nnBi'); bd(av('s23', 0.66), ['0', '100', '200', '400'], 'nnBB');
  bd(st('s24'), ['0', I, I, I], 'niii'); bd(av('s24', 0.45), ['0', '100', I, I], 'nNii');
  bd(st('s25'), ['0', I, I, I], 'niii');
  bd(av('s26', 0.12 + 0.68 * 0.3), ['0', '100', I, I], 'nNii'); bd(av('s26', 0.12 + 0.68 * 0.63), ['0', '100', '200', I], 'nnNi'); bd(av('s26', 0.8), ['0', '100', '200', '400'], 'nnnB');
  bd(st('s28'), null);
  bd(av('s34', 0.15), [I, I, I, I], 'iiii'); bd(av('s34', 0.75), ['0', I, I, I], 'Niii');
  bd(st('s35'), ['0', I, I, I], 'niii');
  bd(scan('s40', 0) + 0.35, ['0', '100', I, I], 'nNii');
  bd(st('s41'), ['0', '100', I, I], 'nnii');
  bd(scan('s41', 1) + 0.35, ['0', '100', '200', I], 'nnNi'); bd(scan('s41', 3) + 0.35, ['0', '100', '200', '700'], 'nnnN');
  bd(st('s42'), ['0', '100', '200', '700'], 'nnnG');
  bd(as('s43', 1.2), null);
  const STY = { n: { bg: 'rgba(24,14,48,0.92)', fg: '#fff7ea' }, i: { bg: 'rgba(24,14,48,0.8)', fg: '#a796c4' }, N: { bg: '#4ff0a0', fg: '#0d2a1d' }, B: { bg: '#ff4f66', fg: '#fff' }, G: { bg: '#ffd23f', fg: '#2a1a00' } };

  // ---------- pulses on cities (stops, arrivals) ----------
  const PU = [];
  const pulse = (t, c, col) => PU.push({ t, c, col });
  pulse(av('s05', 0.05), 0, '#2fd6b5'); pulse(av('s05', 0.55), 3, '#ffd23f');
  pulse(av('s06', 0.62), 1, '#ffd23f');
  pulse(av('s07', 0.32), 1, '#ffd23f'); pulse(av('s07', 0.62), 3, '#4ff0a0');
  pulse(av('s08', 0.25), 1, '#ffd23f'); pulse(av('s08', 0.44), 2, '#ff4f66');
  pulse(av('s09', 0.1), 3, '#4ff0a0');
  pulse(av('s18', 0.25), 1, '#ffd23f');
  pulse(av('s42', 0.5), 3, '#ffd23f');

  // ---------- wave rings ----------
  const RG = [];
  const ring = (t, c, col, r = 9, d = 1.8) => RG.push({ t, c, col, r, d });
  ring(av('s20', 0.15), 0, '#ffd23f'); ring(av('s21', 0.1), 0, '#ffd23f'); ring(av('s21', 0.32), 0, '#ffd23f');
  for (const f of [0.08, 0.3, 0.52]) ring(av('s31', f), 0, '#7fd8ff', 11, 2.0);
  for (const f of [0.08, 0.32]) ring(av('s33', f), 0, '#ffd23f', 13, 1.6);

  return {
    update(t, cam) {
      // cities rise in s02, city 3 sinks for example 2/3
      cities.forEach((C, i) => {
        let s = backOut(p(t, av('s02', 0.32 + i * 0.13), 0.75));
        if (i === 3) s *= 1 - ease(p(t, st('s11'), 0.8)) + ease(p(t, st('s13') + 0.1, 0.8)) * (t > st('s13') ? 1 : 0);
        C.g.visible = s > 0.01; C.g.scale.set(Math.max(s, 0.001), Math.max(s, 0.001), Math.max(s, 0.001));
        C.body.position.y = (1 - Math.min(1, s)) * -1.5;
        const isDst = (t >= st('s11') && t < st('s13')) ? i === 2 : i === 3;
        // city badge, with its current cost attached when the dry-run boards are on
        let cur = null, prev = null; for (const b of BD) if (b.t <= t) { prev = cur; cur = b; }
        let val = null, sty = null, sq = 1;
        if (cur && cur.vals) {
          val = cur.vals[i]; sty = { border: CITY_COL[i], ...STY[cur.sty[i]] };
          const changed = !prev || !prev.vals || prev.vals[i] !== cur.vals[i] || prev.sty[i] !== cur.sty[i];
          if (changed) sq = 1 + 0.3 * Math.sin(Math.PI * p(t, cur.t, 0.4));
        }
        const ls = clamp(cam.position.distanceTo(C.g.position) / 22, 0.45, 1.1);
        setCity(C.badge, i, val, sty, 1, sq * ls);
        C.board.visible = false;
        // pulses
        let pu = null; for (const x of PU) if (x.c === i && x.t <= t && t < x.t + 1.4) pu = x;
        if (pu) { const u = p(t, pu.t, 1.4); C.glow.material.color.set(pu.col).multiplyScalar(2.2); C.glow.material.opacity = (1 - u) * 0.9; C.glow.scale.setScalar(0.8 + u * 0.9); }
        else C.glow.material.opacity = 0;
        C.ringMat.color.set(isDst && t > av('s05', 0.5) ? '#ffd23f' : CITY_COL[i]).multiplyScalar(1.6 + 0.4 * Math.sin(t * 3));
      });
      // flags
      const fs = backOut(p(t, av('s05', 0.05), 0.6)); fStart.visible = fs > 0.01; fStart.scale.setScalar(Math.max(0.001, fs));
      fStart.position.copy(CITY_POS[0]).add(new THREE.Vector3(-1.2, 0.3, 0.9)); waveFlag(fStart, t);
      const fg = backOut(p(t, av('s05', 0.55), 0.6)); fGoal.visible = fg > 0.01;
      const ex2 = clamp(ease(p(t, st('s11'), 0.9)) - ease(p(t, st('s13'), 0.9)) * (t > st('s13') ? 1 : 0));
      fGoal.position.copy(CITY_POS[3].clone().lerp(CITY_POS[2], ex2)).add(new THREE.Vector3(1.0, 0.3, -1.1)); fGoal.scale.setScalar(Math.max(0.001, fg)); waveFlag(fGoal, t + 1);
      // edges
      for (const k of Object.keys(E)) E[k].set(drawProg(k, t), mixLook(k, t), t, k === 'x02' || t < st('s13') || t > en('s15') ? 1 : 0.35, clamp(cam.position.distanceTo(E[k].label.position) / 22, 0.45, 1.1));
      // plane + ghosts
      poseFlyer(plane, P, t, trail);
      poseFlyer(ghosts[0], G0, t, gtrails[0], ghostVis[0](t));
      poseFlyer(ghosts[1], G1, t, gtrails[1], Math.min(1, ghostVis[1](t)));
      // brute-force tree hologram
      const tv = win(t, as('s13', 0.6), en('s15'), 0.6, 0.6); tree.g.visible = tv > 0.01;
      if (tree.g.visible) {
        tree.g.quaternion.copy(cam.quaternion); // face the camera
        const show = { r: p(t, av('s13', 0.05), 0.5), a: p(t, av('s13', 0.4), 0.5), b: p(t, av('s13', 0.75), 0.5), c: p(t, av('s13', 0.75), 0.5) };
        const lab = { r: 0, a: 1, b: 2, c: 3 };
        for (const k of Object.keys(show)) {
          const s = backOut(show[k]) * tv; tree.nodes[k].scale.setScalar(Math.max(0.001, s)); tree.nodes[k].material.color.set(CITY_COL[lab[k]]).multiplyScalar(1.5);
          setSprite(tree.lbl[k], String(lab[k]), { font: '800 60px "Space Grotesk"', circle: true, h: 96, bg: CITY_COL[lab[k]], fg: '#1a1030', border: '#fff' }, tv * show[k], show[k]);
        }
        const ln = (m, u) => { m.visible = u > 0.01; m.material.opacity = tv * u; };
        ln(tree.links.ra, show.a); ln(tree.links.ab, show.b); ln(tree.links.ac, show.c);
        setSprite(tree.depth[0], 'flight 1', { font: '600 44px Inter', h: 70, bg: 'rgba(24,14,48,0.75)', border: null }, tv * show.a, 1);
        setSprite(tree.depth[1], 'flight 2  =  k + 1', { font: '600 44px Inter', h: 70, bg: 'rgba(24,14,48,0.75)', border: null }, tv * show.b, 1);
        const lb = p(t, av('s14', 0.08), 0.4), lc = p(t, av('s14', 0.55), 0.4);
        setSprite(tree.leafB, '200 · ends at 2 ✗', { font: '600 44px Inter', h: 72, bg: 'rgba(60,30,60,0.9)', fg: '#ffb3bf', border: '#ff4f66' }, tv * lb, 1);
        setSprite(tree.leafC, '700 · reaches 3 ✓', { font: '700 44px Inter', h: 72, bg: 'rgba(20,60,45,0.92)', fg: '#c9ffe6', border: '#4ff0a0' }, tv * lc, 1 + 0.15 * Math.sin(Math.PI * lc));
        const d = new THREE.Object3D();
        tree.ghosts.forEach((g, i) => {
          const u = easeOut(p(t, av('s15', 0.12 + g.L * 0.1), 0.5)) * tv;
          d.position.set(g.x * u + (g.x > 0 ? 2.3 : -2.3) * (1 - u) * 0, g.y * u, 0); d.scale.setScalar(Math.max(0.001, u * (1.2 - g.L * 0.18))); d.updateMatrix(); tree.gm.setMatrixAt(i, d.matrix);
        });
        tree.gm.instanceMatrix.needsUpdate = true;
      }
      // rings
      rings.forEach(r => (r.visible = false));
      let ri = 0;
      for (const R of RG) if (t >= R.t && t < R.t + R.d && ri < rings.length) {
        const m = rings[ri++], u = p(t, R.t, R.d); m.visible = true; m.position.set(CITY_POS[R.c].x, 0.08, CITY_POS[R.c].z);
        m.scale.setScalar(1.6 + easeOut(u) * R.r); m.material.color.set(R.col).multiplyScalar(2); m.material.opacity = (1 - u) * 0.85;
      }
      // memo cubes (DFS + memo row)
      memo.forEach(({ m, i, k }) => {
        const a = av('s30', 0.12 + i * 0.07 + k * 0.1), u = backOut(p(t, a, 0.45)) * (1 - p(t, st('s31'), 0.5));
        m.visible = u > 0.01; m.scale.setScalar(Math.max(0.001, u));
      });
      // heap discs (Dijkstra with stops row)
      heap.forEach(h => {
        const a = av('s32', 0.05 + h.k * 0.07), pop = av('s32', 0.5 + h.k * 0.08);
        const u = easeOut(p(t, a, 0.4)) * (1 - p(t, st('s33'), 0.5));
        const lift = easeIn2(p(t, pop, 0.6)) * 3, gone = 1 - p(t, pop + 0.3, 0.3);
        const order = 4 - h.k; // first item sits on top
        h.m.visible = u * gone > 0.01; h.m.position.set(h.base.x, 0.12 + order * 0.28 + lift + (1 - u) * 2, h.base.z); h.m.scale.setScalar(Math.max(0.001, u));
        h.s.position.copy(h.m.position).add(new THREE.Vector3(1.9, 0, 0.6));
        setSprite(h.s, h.txt, { font: '600 46px "JetBrains Mono"', h: 70, bg: 'rgba(24,14,48,0.85)', border: null }, u * gone * (h.k < 4 ? 1 : 0.9), 1);
      });
    },
    scan,
  };
}
const easeIn2 = u => u * u;
