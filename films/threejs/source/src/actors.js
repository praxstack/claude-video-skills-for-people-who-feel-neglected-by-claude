// Everything that moves or changes: cities, flight arcs, the plane, value boards, holograms.
import * as THREE from 'three';
import { rnd } from './world.js';

export const CITY_COL = ['#2fd6b5', '#ffc94d', '#ff6f9f', '#8c8cff'];
export const CITY_POS = [[-6.6, 0, 1.2], [-1.6, 0, -4.4], [-0.9, 0, 4.4], [6.3, 0, -0.2]].map(a => new THREE.Vector3(...a));
export const LOOK = {
  idle: ['#ffe8c6', 1.25], hot: ['#ffd23f', 2.3], good: ['#4ff0a0', 2.1], bad: ['#ff4f66', 2.1], dim: ['#b9a6c9', 0.5], cool: ['#7fd8ff', 2.0],
};

// ---------- text sprites ----------
const texCache = new Map();
export function labelTex(text, o = {}) {
  const key = JSON.stringify([text, o]);
  if (texCache.has(key)) return texCache.get(key);
  const { font = '700 64px "Space Grotesk"', fg = '#fff7ea', bg = 'rgba(24,14,48,0.88)', h = 104, padX = 34, border = 'rgba(255,255,255,0.22)', circle = false } = o;
  const c = document.createElement('canvas'); const x = c.getContext('2d');
  x.font = font; const tw = Math.ceil(x.measureText(text).width);
  c.width = circle ? h : tw + padX * 2; c.height = h;
  x.font = font; x.textAlign = 'center'; x.textBaseline = 'middle';
  if (bg) {
    x.fillStyle = bg; x.beginPath();
    if (circle) x.arc(h / 2, h / 2, h / 2 - 4, 0, Math.PI * 2); else x.roundRect(3, 3, c.width - 6, h - 6, (h - 6) / 2);
    x.fill();
    if (border) { x.strokeStyle = border; x.lineWidth = 5; x.stroke(); }
  }
  x.fillStyle = fg; x.fillText(text, c.width / 2, h / 2 + 3);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  const r = { tex: t, aspect: c.width / c.height }; texCache.set(key, r); return r;
}
export function cityTex(i, val, sty) {
  const key = 'city|' + i + '|' + val + '|' + JSON.stringify(sty);
  if (texCache.has(key)) return texCache.get(key);
  const h = 120, c = document.createElement('canvas'), x = c.getContext('2d');
  const vf = '700 66px "JetBrains Mono"'; x.font = vf; const vw = val ? Math.ceil(x.measureText(val).width) + 56 : 0;
  c.width = h + (val ? 14 + vw : 0); c.height = h;
  x.fillStyle = CITY_COL[i]; x.beginPath(); x.arc(h / 2, h / 2, h / 2 - 5, 0, Math.PI * 2); x.fill(); x.lineWidth = 6; x.strokeStyle = '#fff'; x.stroke();
  x.fillStyle = '#1a1030'; x.font = '800 70px "Space Grotesk"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(String(i), h / 2, h / 2 + 4);
  if (val) {
    const px = h + 14, ph = 96, py = (h - ph) / 2;
    x.fillStyle = sty.bg; x.beginPath(); x.roundRect(px, py, vw, ph, ph / 2); x.fill(); x.lineWidth = 4; x.strokeStyle = sty.border || 'rgba(255,255,255,0.3)'; x.stroke();
    x.fillStyle = sty.fg; x.font = vf; x.fillText(val, px + vw / 2, h / 2 + 4);
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  const r = { tex: t, aspect: c.width / c.height, cx: (h / 2) / c.width }; texCache.set(key, r); return r;
}
export function setCity(s, i, val, sty, alpha = 1, scale = 1) {
  if (alpha <= 0.001) { s.visible = false; return; }
  const L = cityTex(i, val, sty); s.material.map = L.tex; s.material.opacity = alpha; s.material.needsUpdate = s.userData.last !== L.tex; s.userData.last = L.tex;
  s.center.set(L.cx, 0.5); const h = s.userData.h * scale; s.scale.set(h * L.aspect, h, 1); s.visible = true;
}
export function sprite(hWorld = 1) {
  const m = new THREE.SpriteMaterial({ transparent: true, depthTest: false, depthWrite: false, fog: false });
  const s = new THREE.Sprite(m); s.renderOrder = 10; s.userData.h = hWorld; s.visible = false; return s;
}
export function setSprite(s, text, o, alpha = 1, scale = 1) {
  if (!text || alpha <= 0.001 || scale <= 0.001) { s.visible = false; return; }
  const L = labelTex(text, o); s.material.map = L.tex; s.material.opacity = alpha; s.material.needsUpdate = s.userData.last !== L.tex; s.userData.last = L.tex;
  const h = s.userData.h * scale; s.scale.set(h * L.aspect, h, 1); s.visible = true;
}

// ---------- cities ----------
function windowTex() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 128; const x = c.getContext('2d');
  x.fillStyle = '#000'; x.fillRect(0, 0, 64, 128);
  for (let r = 0; r < 8; r++) for (let k = 0; k < 4; k++) if (rnd() > 0.35) { x.fillStyle = rnd() > 0.3 ? '#ffcf7a' : '#ff9e6b'; x.fillRect(6 + k * 14, 8 + r * 15, 8, 9); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function buildCities(scene) {
  const wt = windowTex();
  return CITY_POS.map((P, i) => {
    const g = new THREE.Group(); g.position.copy(P); scene.add(g);
    const col = new THREE.Color(CITY_COL[i]);
    const body = new THREE.Group(); g.add(body);
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.55, 0.32, 48), new THREE.MeshStandardMaterial({ color: col.clone().lerp(new THREE.Color('#fff2e0'), 0.45), roughness: 0.8 }));
    pad.position.y = 0.16; pad.receiveShadow = true; pad.castShadow = true; body.add(pad);
    const ringMat = new THREE.MeshBasicMaterial({ color: col.clone().multiplyScalar(1.6), transparent: true });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.055, 8, 64), ringMat); ring.rotation.x = Math.PI / 2; ring.position.y = 0.33; body.add(ring);
    const bcols = ['#fff3e3', '#ffe0cc', '#efe2ff', '#fff8ee'];
    const spots = [[-0.55, -0.35, 1.3], [0.35, -0.55, 1.9], [0.55, 0.35, 1.1], [-0.25, 0.55, 1.5], [0.0, 0.0, 2.4]];
    spots.forEach(([x, z, h], j) => {
      const w = j === 4 ? 0.5 : 0.42 + rnd() * 0.12;
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshStandardMaterial({ color: bcols[j % 4], roughness: 0.7, emissive: '#ffffff', emissiveMap: wt, emissiveIntensity: 1.25 }));
      m.position.set(x, 0.32 + h / 2, z); m.castShadow = true; m.receiveShadow = true; body.add(m);
      const roof = new THREE.Mesh(new THREE.BoxGeometry(w + 0.06, 0.1, w + 0.06), new THREE.MeshStandardMaterial({ color: col, roughness: 0.6 }));
      roof.position.set(x, 0.32 + h + 0.05, z); roof.castShadow = true; body.add(roof);
    });
    const badge = sprite(1.0); badge.position.set(0, 3.7, 0); g.add(badge);
    const board = sprite(0.78); board.position.set(0, 4.6, 0); g.add(board);
    const tag = sprite(0.5); tag.position.set(0, -0.0, 1.95); g.add(tag);
    // glow disc used for "stop" pulses and selection
    const glow = new THREE.Mesh(new THREE.RingGeometry(1.6, 2.2, 64), new THREE.MeshBasicMaterial({ color: col.clone().multiplyScalar(2.2), transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
    glow.rotation.x = -Math.PI / 2; glow.position.y = 0.06; g.add(glow);
    return { i, g, body, ring, ringMat, badge, board, tag, glow, col };
  });
}

// ---------- flight arcs ----------
export function buildEdge(scene, a, b, price, lift = 0, lt = 0.5) {
  // arcs leave from the pad edge facing the destination, so a parked plane sits in the open
  const toB = CITY_POS[b].clone().sub(CITY_POS[a]).setY(0).normalize();
  const A = CITY_POS[a].clone().addScaledVector(toB, 1.3).setY(0.6), B = CITY_POS[b].clone().addScaledVector(toB, -1.3).setY(0.6);
  const d = A.distanceTo(B), h = 2.2 + d * 0.3 + lift;
  const dir = B.clone().sub(A), side = new THREE.Vector3(-dir.z, 0, dir.x).normalize().multiplyScalar(0.6);
  const curve = new THREE.CubicBezierCurve3(A,
    A.clone().lerp(B, 0.25).add(new THREE.Vector3(0, h, 0)).add(side),
    A.clone().lerp(B, 0.75).add(new THREE.Vector3(0, h, 0)).add(side), B);
  const SEG = 120, RAD = 10;
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, SEG, 0.065, RAD, false), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true }));
  const halo = new THREE.Mesh(new THREE.TubeGeometry(curve, SEG, 0.17, RAD, false), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true, opacity: 0.12, depthWrite: false }));
  const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.6, 16), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true }));
  const at = 0.86, ap = curve.getPoint(at), tg = curve.getTangent(at);
  arrow.position.copy(ap); arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tg);
  const pulses = [0, 1, 2].map(() => new THREE.Mesh(new THREE.SphereGeometry(0.12, 12, 8), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true })));
  const label = sprite(0.66); label.position.copy(curve.getPoint(lt)).add(new THREE.Vector3(0, 0.55, 0));
  scene.add(tube, halo, arrow, label, ...pulses);
  const e = { a, b, price, curve, tube, halo, arrow, pulses, label, idxPer: RAD * 6 };
  e.set = (prog, look, t, labelAlpha = 1, ls_ = 1, labelStyle = null) => {
    const [hex, inten] = look.col ? [look.col, look.i] : LOOK[look] || LOOK.idle;
    const c = new THREE.Color(hex).multiplyScalar(inten);
    const on = prog > 0.001;
    tube.visible = halo.visible = on;
    const n = Math.floor(prog * SEG) * e.idxPer; tube.geometry.setDrawRange(0, n); halo.geometry.setDrawRange(0, n);
    tube.material.color.copy(c); halo.material.color.copy(c);
    tube.material.opacity = look.o ?? 1; halo.material.opacity = 0.14 * (look.o ?? 1);
    arrow.visible = prog > at; arrow.material.color.copy(c); arrow.material.opacity = look.o ?? 1;
    arrow.scale.setScalar(Math.min(1, (prog - at) / 0.1));
    pulses.forEach((pm, k) => {
      const u = (t * 0.32 + k / 3) % 1; pm.visible = on && u < prog && (look.o ?? 1) > 0.5;
      pm.position.copy(curve.getPoint(u)); pm.material.color.copy(c).multiplyScalar(1.4); pm.scale.setScalar(Math.sin(u * Math.PI) * 1.1 + 0.2);
    });
    const ls = labelStyle || { bg: 'rgba(24,14,48,0.95)', fg: '#fff7ea', border: hex };
    setSprite(label, String(price), { font: '700 60px "JetBrains Mono"', h: 92, padX: 26, ...ls }, labelAlpha * clampN((prog - 0.45) / 0.3), (0.9 + 0.1 * clampN((prog - 0.45) / 0.3)) * ls_);
  };
  return e;
}
const clampN = x => Math.min(1, Math.max(0, x));

// ---------- the plane ----------
export function buildPlane(scene, ghost = false) {
  const g = new THREE.Group();
  const white = ghost ? new THREE.MeshBasicMaterial({ color: new THREE.Color('#7fe8ff').multiplyScalar(1.6), transparent: true, opacity: 0.55, depthWrite: false })
    : new THREE.MeshStandardMaterial({ color: '#fffaf2', roughness: 0.35, metalness: 0.1 });
  const accent = ghost ? white : new THREE.MeshStandardMaterial({ color: '#ff6a4d', roughness: 0.4 });
  const glass = ghost ? white : new THREE.MeshStandardMaterial({ color: '#2b2a5a', roughness: 0.15, metalness: 0.4 });
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.95, 6, 16), white); body.rotation.x = Math.PI / 2; g.add(body);
  const nose = new THREE.Mesh(new THREE.SphereGeometry(0.205, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), accent); nose.rotation.x = Math.PI / 2; nose.position.z = 0.48; g.add(nose);
  const cock = new THREE.Mesh(new THREE.SphereGeometry(0.15, 12, 8), glass); cock.scale.set(1, 0.6, 1.4); cock.position.set(0, 0.12, 0.38); g.add(cock);
  const wing = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.05, 0.36), white); wing.position.set(0, -0.02, 0.05); g.add(wing);
  for (const s of [-1, 1]) { const tip = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.06, 0.38), accent); tip.position.set(s * 0.86, -0.02, 0.05); g.add(tip); }
  const stab = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.04, 0.2), white); stab.position.set(0, 0.02, -0.55); g.add(stab);
  const fin = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.38, 0.26), accent); fin.position.set(0, 0.2, -0.55); g.add(fin);
  const stripe = new THREE.Mesh(new THREE.CylinderGeometry(0.205, 0.205, 0.08, 16, 1, true), accent); stripe.rotation.x = Math.PI / 2; stripe.position.z = -0.2; g.add(stripe);
  g.traverse(o => { if (o.isMesh) o.castShadow = !ghost; });
  g.scale.setScalar(ghost ? 1.15 : 1.5); scene.add(g);
  return g;
}
export function buildTrail(scene, n = 26, color = '#fff2dc') {
  const m = new THREE.InstancedMesh(new THREE.SphereGeometry(0.07, 8, 6), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(1.3), transparent: true, opacity: 0.7, depthWrite: false }), n);
  m.frustumCulled = false; scene.add(m); return m;
}

// ---------- flags ----------
export function buildFlag(scene, text, color, left = false) {
  const g = new THREE.Group();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 2.2, 8), new THREE.MeshStandardMaterial({ color: '#f5efe6' }));
  pole.position.y = 1.1; pole.castShadow = true; g.add(pole);
  const L = labelTex(text, { font: '700 54px "Space Grotesk"', bg: color, fg: '#1a1030', border: null, h: 84, padX: 24 });
  const fm = new THREE.Mesh(new THREE.PlaneGeometry(0.6 * L.aspect, 0.6, 16, 1), new THREE.MeshStandardMaterial({ map: L.tex, side: THREE.DoubleSide, roughness: 0.6, emissive: '#ffffff', emissiveMap: L.tex, emissiveIntensity: 0.35 }));
  fm.geometry.translate((left ? -0.3 : 0.3) * L.aspect, 0, 0); fm.position.y = 1.85; fm.castShadow = true; g.add(fm);
  g.userData.flag = fm; g.userData.base = fm.geometry.attributes.position.array.slice();
  scene.add(g); return g;
}
export function waveFlag(f, t) {
  const pos = f.userData.flag.geometry.attributes.position, b = f.userData.base;
  for (let i = 0; i < pos.count; i++) { const x = Math.abs(b[i * 3]); pos.setZ(i, Math.sin(x * 3 - t * 5) * 0.06 * x); }
  pos.needsUpdate = true;
}

// ---------- brute-force tree hologram ----------
export function buildTree(scene) {
  const g = new THREE.Group(); scene.add(g);
  const nodeMat = c => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(1.8), transparent: true });
  const N = { r: [0, 3.6, 0], a: [0, 1.8, 0], b: [-2.3, 0, 0], c: [2.3, 0, 0] };
  const nodes = {}; const lbl = {};
  for (const [k, v] of Object.entries(N)) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(0.3, 20, 14), nodeMat('#ffffff')); m.position.set(...v); g.add(m); nodes[k] = m;
    const s = sprite(0.62); s.position.set(v[0], v[1], v[2] + 0.5); g.add(s); lbl[k] = s;
  }
  const link = (p, q) => {
    const A = new THREE.Vector3(...N[p]), B = new THREE.Vector3(...N[q]);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 1, 8), nodeMat('#ffe8c6'));
    m.position.copy(A.clone().add(B).multiplyScalar(0.5)); m.scale.y = A.distanceTo(B);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize()); g.add(m); return m;
  };
  const links = { ra: link('r', 'a'), ab: link('a', 'b'), ac: link('a', 'c') };
  const leafB = sprite(0.5); leafB.position.set(-2.3, -0.85, 0.5); g.add(leafB);
  const leafC = sprite(0.5); leafC.position.set(2.3, -0.85, 0.5); g.add(leafC);
  const depth = [sprite(0.42), sprite(0.42)]; depth[0].position.set(-4.4, 2.7, 0); depth[1].position.set(-4.4, 0.9, 0); depth.forEach(s => g.add(s));
  // the "explosion": deeper ghost levels, branching three ways each
  const ghosts = []; let level = [[-2.3, 0], [2.3, 0]];
  for (let L = 1; L <= 3; L++) {
    const next = [];
    for (const [x] of level) for (let k = -1; k <= 1; k++) next.push([x + k * 1.55 / Math.pow(2.6, L - 1), -1.25 * L]);
    for (const [x, y] of next) ghosts.push({ x, y, L });
    level = next;
  }
  const gm = new THREE.InstancedMesh(new THREE.SphereGeometry(0.16, 10, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color('#ff7a8a').multiplyScalar(1.8), transparent: true }), ghosts.length);
  gm.frustumCulled = false; g.add(gm);
  return { g, nodes, lbl, links, leafB, leafC, depth, ghosts, gm };
}

// ---------- rings (BFS / rounds wavefronts) ----------
export function buildRings(scene, n = 3) {
  return Array.from({ length: n }, () => {
    const m = new THREE.Mesh(new THREE.RingGeometry(0.975, 1.0, 128), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.y = 0.08; m.visible = false; scene.add(m); return m;
  });
}

// ---------- memo cubes and heap discs ----------
export function buildMemo(scene) {
  const cubes = [];
  CITY_POS.forEach((P, i) => {
    for (let k = 0; k < 3; k++) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.38, 0.38), new THREE.MeshStandardMaterial({ color: CITY_COL[i], emissive: CITY_COL[i], emissiveIntensity: 0.6, roughness: 0.4 }));
      m.position.set(P.x + 1.9, 0.19 + k * 0.42, P.z + 0.9); m.castShadow = true; m.visible = false; scene.add(m); cubes.push({ m, i, k });
    }
  });
  return cubes;
}
export function buildHeap(scene) {
  const base = new THREE.Vector3(-3.2, 0, -7.6);
  const items = ['(0, 0, 0)', '(100, 1, 1)', '(200, 2, 2)', '(700, 3, 2)', '(400, 3, 3)'];
  return items.map((txt, k) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.24, 40), new THREE.MeshStandardMaterial({ color: ['#ffd23f', '#ffc94d', '#ff6f9f', '#8c8cff', '#ff4f66'][k], roughness: 0.5, emissive: '#3a1a40', emissiveIntensity: 0.3 }));
    m.castShadow = true; m.visible = false; scene.add(m);
    const s = sprite(0.42); scene.add(s);
    return { m, s, txt, base, k };
  });
}
