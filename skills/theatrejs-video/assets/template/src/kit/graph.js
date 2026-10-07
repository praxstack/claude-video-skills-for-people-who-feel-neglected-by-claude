// graph.js: the persistent subject. A directed weighted graph drawn as glowing pucks and curved arrows, laid out
// from data, with travelling tokens (a plane by default) that fly routes, edge "fires", rings, tags and value badges.
//
//   new Graph({ nodes: [{ id: 0, x: 820, y: 520 }], edges: [{ from: 0, to: 1, w: 100, bend: 0.15 }], tokens: 2 })
//
// Theatre objects (all start hidden; shots.js brings them in):
//   Graph                    x, y, s (move/scale the whole graph around its centre), in (opacity)
//   Graph / node <id>        in (pop in), glow, hot, good, bad, dim, ring (0..1 expanding ring), tag (text chip
//                            under the node, e.g. "START"), tagIn, badge (text above, e.g. a dist value), badgeIn
//   Graph / edge <a>-<b>     draw (0..1 stroke draws on), glow, hot, good, bad, dim, fire (0..1 pulse travelling
//                            along it), strike (0..1 rejection cross), label (weight chip visibility)
//   Graph / token <i>        route ("0-1-3"), u (0..1 progress along the whole route), in, sum (running total chip)
import { C, FONT } from './tokens.js';
import { clamp, lerp, mix, css, svg, setAttr, setText } from './util.js';

export class Graph {
  constructor({ id = 'Graph', nodes, edges, r = 54, tokens = 1, glyph = 'plane', layer = 'subject' }) {
    Object.assign(this, { id, nodes, edges, r, tokens, glyph, layerName: layer });
    this.N = new Map(nodes.map((n) => [String(n.id), n]));
    for (const e of edges) Object.assign(e, this.geometry(e));
    const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
    this.cx = (Math.min(...xs) + Math.max(...xs)) / 2; this.cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  }

  nodeKey(id) { return `${this.id} / node ${id}`; }
  edgeKey(a, b) { return `${this.id} / edge ${a}-${b}`; }
  tokenKey(i = 0) { return `${this.id} / token ${i}`; }
  edge(a, b) { return this.edges.find((e) => String(e.from) === String(a) && String(e.to) === String(b)); }

  objects() {
    const o = { [this.id]: { x: 0, y: 0, s: 1, in: 1 } };
    for (const n of this.nodes) o[this.nodeKey(n.id)] = { in: 0, glow: 0, hot: 0, good: 0, bad: 0, dim: 0, ring: 0, tag: '', tagIn: 0, badge: '', badgeIn: 0 };
    for (const e of this.edges) o[this.edgeKey(e.from, e.to)] = { draw: 0, glow: 0, hot: 0, good: 0, bad: 0, dim: 0, fire: 0, strike: 0, label: 1 };
    for (let i = 0; i < this.tokens; i++) o[this.tokenKey(i)] = { route: '', u: 0, in: 0, sum: 0 };
    return o;
  }

  /** bounding box [x0, y0, x1, y1] of some nodes (default all) for a Graph placement {x, y, s}: for R.focus() */
  rect(ids = null, place = {}, pad = null) {
    const { x = 0, y = 0, s = 1 } = place, p = pad ?? this.r + 30;
    const ns = ids ? ids.map((i) => this.N.get(String(i))) : this.nodes;
    const X = ns.map((n) => (n.x - this.cx) * s + this.cx + x), Y = ns.map((n) => (n.y - this.cy) * s + this.cy + y);
    return [Math.min(...X) - p * s, Math.min(...Y) - p * s, Math.max(...X) + p * s, Math.max(...Y) + (p + 70) * s];
  }

  // ---------------------------------------------------------------- geometry (pure; the 3D variant reuses it)
  geometry(e) {
    const A = this.N.get(String(e.from)), B = this.N.get(String(e.to));
    if (!A || !B) throw new Error(`graph: edge ${e.from}-${e.to} names a missing node`);
    const dx = B.x - A.x, dy = B.y - A.y, len = Math.hypot(dx, dy), nx = -dy / len, ny = dx / len;
    const bend = e.bend ?? 0.12;
    const cxy = [(A.x + B.x) / 2 + nx * bend * len, (A.y + B.y) / 2 + ny * bend * len];
    const q = (u) => [ // quadratic from centre to centre
      (1 - u) ** 2 * A.x + 2 * (1 - u) * u * cxy[0] + u * u * B.x,
      (1 - u) ** 2 * A.y + 2 * (1 - u) * u * cxy[1] + u * u * B.y];
    // trim the drawn stroke at the rims (and leave room for the arrowhead)
    const cut = (u0, from) => { let u = u0; for (let i = 0; i < 40; i++) { const p = q(u); if (Math.hypot(p[0] - from.x, p[1] - from.y) >= this.r + (from === B ? 26 : 8)) break; u += from === A ? 0.005 : -0.005; } return u; };
    const u0 = cut(0, A), u1 = cut(1, B);
    const pts = []; for (let i = 0; i <= 32; i++) pts.push(q(lerp(u0, u1, i / 32)));
    let L = 0; for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    const d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)} ` + pts.slice(1).map((p) => `L${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ');
    const end = q(u1), pre = q(u1 - 0.02), ang = Math.atan2(end[1] - pre[1], end[0] - pre[0]);
    const mid = q(0.5), sgn = Math.sign(bend) || 1;
    return { q, d, L, end, ang, chip: [mid[0] + nx * 34 * sgn, mid[1] + ny * 34 * sgn], mid };
  }

  /** point and heading of a token at progress u along a route like "0-1-3" (legs take equal time) */
  routePoint(route, u) {
    const ids = String(route).split('-').filter((x) => x !== '');
    if (ids.length < 2) { const n = this.N.get(ids[0] ?? String(this.nodes[0].id)); return { x: n.x, y: n.y, ang: 0, leg: 0, legs: 0, done: 0 }; }
    const legs = ids.length - 1, f = clamp(u) * legs, i = Math.min(legs - 1, Math.floor(f)), v = f - i;
    const e = this.edge(ids[i], ids[i + 1]);
    const A = this.N.get(ids[i]), B = this.N.get(ids[i + 1]);
    const q = e ? e.q : (w) => [lerp(A.x, B.x, w), lerp(A.y, B.y, w)];
    const p = q(v), p2 = q(Math.min(1, v + 0.02)), p1 = q(Math.max(0, v - 0.02));
    let done = 0; for (let k = 0; k < legs; k++) if (f >= k + 0.98) done += this.edge(ids[k], ids[k + 1])?.w ?? 0;
    return { x: p[0], y: p[1], ang: Math.atan2(p2[1] - p1[1], p2[0] - p1[0]), leg: i, legs, done, ids };
  }

  // ---------------------------------------------------------------- DOM
  mount(stage) {
    const root = svg('svg', { class: 'graph', width: 1920, height: 1080, viewBox: '0 0 1920 1080' }, stage.layer(this.layerName));
    const defs = svg('defs', {}, root), U = (this.uid = this.id.replace(/\W/g, '_')); // gradient ids unique per graph
    defs.innerHTML = `
      <radialGradient id="g-halo-${U}"><stop offset="0" stop-color="#fff" stop-opacity="0.9"/><stop offset="0.35" stop-color="#fff" stop-opacity="0.35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
      <radialGradient id="g-shadow-${U}"><stop offset="0" stop-color="#000" stop-opacity="0.75"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
      <linearGradient id="g-shine-${U}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.28"/><stop offset="0.55" stop-color="#fff" stop-opacity="0"/></linearGradient>`;
    this.g = svg('g', {}, root);
    const gEdges = svg('g', {}, this.g), gNodes = svg('g', {}, this.g), gTok = svg('g', {}, this.g);
    for (const e of this.edges) {
      const g = svg('g', { opacity: 0 }, gEdges);
      e.el = {
        g,
        glow: svg('path', { d: e.d, fill: 'none', 'stroke-width': 18, 'stroke-linecap': 'round', opacity: 0 }, g),
        line: svg('path', { d: e.d, fill: 'none', 'stroke-width': 5, 'stroke-linecap': 'round', 'stroke-dasharray': `${e.L.toFixed(1)} ${e.L.toFixed(1)}` }, g),
        head: svg('polygon', { points: '0,0 -24,-11 -18,0 -24,11', transform: `translate(${e.end[0].toFixed(1)},${e.end[1].toFixed(1)}) rotate(${(e.ang * 180 / Math.PI).toFixed(1)})` }, g),
        chip: svg('g', { transform: `translate(${e.chip[0].toFixed(1)},${e.chip[1].toFixed(1)})` }, g),
        fire: svg('g', { opacity: 0 }, g),
        strike: svg('g', { transform: `translate(${e.mid[0].toFixed(1)},${e.mid[1].toFixed(1)})`, opacity: 0 }, g),
      };
      const w = String(e.w ?? '').length * 18 + 26;
      e.el.chipBg = svg('rect', { x: -w / 2, y: -22, width: w, height: 44, rx: 12, fill: 'rgba(14,10,32,0.92)', 'stroke-width': 2 }, e.el.chip);
      e.el.chipTx = svg('text', { x: 0, y: 11, 'text-anchor': 'middle', class: 'mono', 'font-size': 30, 'font-weight': 700, fill: C.ink, text: e.w ?? '' }, e.el.chip);
      svg('circle', { r: 26, fill: `url(#g-halo-${this.uid})`, opacity: 0.55 }, e.el.fire);
      e.el.fireDot = svg('circle', { r: 9, fill: '#fff' }, e.el.fire);
      for (const [a, b] of [[-1, -1], [1, -1]]) svg('line', { x1: 26 * a, y1: 26 * b, x2: -26 * a, y2: -26 * b, stroke: C.bad, 'stroke-width': 9, 'stroke-linecap': 'round' }, e.el.strike);
    }
    for (const n of this.nodes) {
      const g = svg('g', { opacity: 0 }, gNodes), r = this.r;
      const hg = svg('radialGradient', { id: `halo-${this.uid}-${String(n.id).replace(/\W/g, '_')}` }, defs);
      const stops = [[0, 0.85], [0.4, 0.3], [1, 0]].map(([o, a]) => svg('stop', { offset: o, 'stop-color': C.gold, 'stop-opacity': a }, hg));
      n.el = {
        g,
        shadow: svg('ellipse', { cx: 0, cy: r * 1.05, rx: r * 1.15, ry: r * 0.3, fill: `url(#g-shadow-${this.uid})` }, g),
        halo: svg('circle', { r: r * 2.3, fill: `url(#halo-${this.uid}-${String(n.id).replace(/\W/g, '_')})`, opacity: 0 }, g),
        ring: svg('circle', { r, fill: 'none', 'stroke-width': 5, opacity: 0 }, g),
        side: svg('circle', { cy: 10, r, fill: C.nodeSide }, g),
        face: svg('circle', { r, 'stroke-width': 4 }, g),
        shine: svg('ellipse', { cx: 0, cy: -r * 0.32, rx: r * 0.78, ry: r * 0.55, fill: `url(#g-shine-${this.uid})` }, g),
        label: svg('text', { y: 14, 'text-anchor': 'middle', class: 'mono', 'font-size': 40, 'font-weight': 800, fill: C.ink, text: n.label ?? n.id }, g),
        tag: svg('g', { transform: `translate(0,${r + 46})`, opacity: 0 }, g),
        badge: svg('g', { transform: `translate(${r * 0.95},${-r * 1.05})`, opacity: 0 }, g),
        stops,
      };
      n.el.tagBg = svg('rect', { y: -20, height: 40, rx: 8, fill: C.gold, stroke: '#000', 'stroke-width': 3 }, n.el.tag);
      n.el.tagTx = svg('text', { y: 10, 'text-anchor': 'middle', class: 'ui', 'font-size': 26, 'font-weight': 900, 'letter-spacing': 2, fill: '#111' }, n.el.tag);
      n.el.badgeBg = svg('rect', { y: -24, height: 48, rx: 12, fill: 'rgba(14,10,32,0.95)', 'stroke-width': 3 }, n.el.badge);
      n.el.badgeTx = svg('text', { y: 11, 'text-anchor': 'middle', class: 'mono', 'font-size': 32, 'font-weight': 800, fill: C.ink }, n.el.badge);
    }
    this.tok = [];
    for (let i = 0; i < this.tokens; i++) {
      const g = svg('g', { opacity: 0 }, gTok), trail = [];
      for (let k = 0; k < 12; k++) trail.push(svg('circle', { r: 10 - k * 0.7, fill: i ? C.cool : C.gold, opacity: 0 }, g));
      const body = svg('g', {}, g);
      svg('circle', { r: 46, fill: `url(#g-halo-${this.uid})`, opacity: 0.5 }, body);
      const plane = svg('g', {}, body);
      if (this.glyph === 'plane') {
        svg('path', { d: 'M36,0 C36,-4 31,-6 25,-6 L8,-6 L-9,-36 L-19,-36 L-9,-6 L-25,-6 L-33,-18 L-40,-18 L-35,-3 L-35,3 L-40,18 L-33,18 L-25,6 L-9,6 L-19,36 L-9,36 L8,6 L25,6 C31,6 36,4 36,0 Z', fill: i ? C.cool : C.ink, stroke: '#120c2a', 'stroke-width': 3, 'stroke-linejoin': 'round' }, plane);
      } else svg('circle', { r: 16, fill: i ? C.cool : C.gold, stroke: '#120c2a', 'stroke-width': 4 }, plane);
      const sum = svg('g', { opacity: 0 }, g);
      const sumBg = svg('rect', { x: -60, y: -96, width: 120, height: 48, rx: 14, fill: C.gold, stroke: '#000', 'stroke-width': 3 }, sum);
      const sumTx = svg('text', { y: -61, 'text-anchor': 'middle', class: 'mono', 'font-size': 32, 'font-weight': 800, fill: '#111' }, sum);
      this.tok.push({ g, trail, body, plane, sum, sumBg, sumTx });
    }
    return this;
  }

  stateColor(v, base) {
    let c = mix(base, C.accent, v.hot);
    c = mix(c, C.good, v.good);
    return mix(c, C.bad, v.bad);
  }

  apply(V) {
    const G = V[this.id];
    setAttr(this.g, 'transform', `translate(${(G.x + this.cx).toFixed(2)},${(G.y + this.cy).toFixed(2)}) scale(${G.s.toFixed(4)}) translate(${-this.cx},${-this.cy})`);
    setAttr(this.g, 'opacity', clamp(G.in).toFixed(3));
    for (const e of this.edges) {
      const v = V[this.edgeKey(e.from, e.to)], el = e.el;
      const draw = clamp(v.draw);
      setAttr(el.g, 'opacity', draw <= 0.001 ? '0' : (1 - 0.72 * clamp(v.dim)).toFixed(3));
      if (draw <= 0.001) continue;
      const col = this.stateColor(v, C.edge), hotness = clamp(Math.max(v.hot, v.good, v.bad));
      setAttr(el.line, 'stroke', css(col));
      setAttr(el.line, 'stroke-dashoffset', (e.L * (1 - draw)).toFixed(1));
      setAttr(el.line, 'stroke-width', (5 + 2 * hotness).toFixed(2));
      setAttr(el.glow, 'stroke', css(col));
      setAttr(el.glow, 'stroke-dasharray', `${e.L.toFixed(1)} ${e.L.toFixed(1)}`);
      setAttr(el.glow, 'stroke-dashoffset', (e.L * (1 - draw)).toFixed(1));
      setAttr(el.glow, 'opacity', (0.1 + 0.32 * clamp(v.glow + hotness)).toFixed(3));
      const hs = clamp((draw - 0.88) / 0.12);
      setAttr(el.head, 'fill', css(col));
      setAttr(el.head, 'opacity', hs.toFixed(3));
      setAttr(el.chip, 'opacity', (clamp(v.label) * clamp((draw - 0.45) / 0.3)).toFixed(3));
      setAttr(el.chipBg, 'stroke', css(mix('#3a3260', col, hotness)));
      const f = v.fire;
      if (f > 0.001 && f < 0.999) {
        const p = e.q(f);
        setAttr(el.fire, 'opacity', Math.min(1, Math.min(f, 1 - f) * 8).toFixed(3));
        setAttr(el.fire, 'transform', `translate(${p[0].toFixed(1)},${p[1].toFixed(1)})`);
      } else setAttr(el.fire, 'opacity', '0');
      setAttr(el.strike, 'opacity', clamp(v.strike * 1.5).toFixed(3));
      setAttr(el.strike, 'transform', `translate(${e.mid[0].toFixed(1)},${e.mid[1].toFixed(1)}) scale(${(0.4 + 0.6 * clamp(v.strike)).toFixed(3)}) rotate(${(-20 + 20 * clamp(v.strike)).toFixed(1)})`);
    }
    for (const n of this.nodes) {
      const v = V[this.nodeKey(n.id)], el = n.el;
      const s = Math.max(0, v.in);
      setAttr(el.g, 'opacity', s <= 0.001 ? '0' : (clamp(s * 2) * (1 - 0.6 * clamp(v.dim))).toFixed(3));
      if (s <= 0.001) continue;
      setAttr(el.g, 'transform', `translate(${n.x},${n.y}) scale(${s.toFixed(4)})`);
      const col = this.stateColor(v, C.edge), amt = clamp(Math.max(v.hot, v.good, v.bad));
      setAttr(el.face, 'fill', css(mix(C.node, col, amt * 0.75)));
      setAttr(el.face, 'stroke', css(mix('#5b5390', col, Math.max(amt, 0.5 * clamp(v.glow)))));
      setAttr(el.side, 'fill', css(mix(C.nodeSide, col, amt * 0.45)));
      const haloCol = css(amt > 0.05 ? col : C.gold, 1);
      for (const st of el.stops) setAttr(st, 'stop-color', haloCol);
      setAttr(el.halo, 'opacity', (0.6 * clamp(v.glow + amt * 0.6)).toFixed(3));
      setAttr(el.label, 'fill', amt > 0.5 ? '#14102a' : C.ink);
      const rg = v.ring;
      if (rg > 0.001 && rg < 0.999) {
        setAttr(el.ring, 'r', (this.r + 80 * rg).toFixed(1));
        setAttr(el.ring, 'opacity', (1 - rg).toFixed(3));
        setAttr(el.ring, 'stroke', css(amt > 0.1 ? col : C.gold));
      } else setAttr(el.ring, 'opacity', '0');
      if (v.tag) {
        setText(el.tagTx, v.tag);
        const w = v.tag.length * 19 + 34;
        setAttr(el.tagBg, 'x', -w / 2); setAttr(el.tagBg, 'width', w);
      }
      setAttr(el.tag, 'opacity', (v.tag ? clamp(v.tagIn) : 0).toFixed(3));
      setAttr(el.tag, 'transform', `translate(0,${(this.r + 46 + 14 * (1 - clamp(v.tagIn))).toFixed(1)}) rotate(-3)`);
      if (v.badge) {
        setText(el.badgeTx, v.badge);
        const w = [...v.badge].length * 20 + 30;
        setAttr(el.badgeBg, 'x', -w / 2); setAttr(el.badgeBg, 'width', w);
        setAttr(el.badgeBg, 'stroke', css(amt > 0.1 ? col : C.cool));
      }
      setAttr(el.badge, 'opacity', (v.badge ? clamp(v.badgeIn) : 0).toFixed(3));
      setAttr(el.badge, 'transform', `translate(${(this.r * 0.95).toFixed(1)},${(-this.r * 1.05).toFixed(1)}) scale(${(0.6 + 0.4 * Math.min(1.2, v.badgeIn)).toFixed(3)})`);
    }
    for (let i = 0; i < this.tokens; i++) {
      const v = V[this.tokenKey(i)], T = this.tok[i];
      const vis = clamp(v.in);
      setAttr(T.g, 'opacity', vis <= 0.001 || !v.route ? '0' : vis.toFixed(3));
      if (vis <= 0.001 || !v.route) continue;
      const p = this.routePoint(v.route, v.u);
      setAttr(T.body, 'transform', `translate(${p.x.toFixed(1)},${p.y.toFixed(1)})`);
      setAttr(T.plane, 'transform', `rotate(${(p.ang * 180 / Math.PI).toFixed(1)}) scale(${(0.7 + 0.3 * vis).toFixed(3)})`);
      T.trail.forEach((c, k) => {
        const uu = v.u - (k + 1) * 0.012;
        if (uu <= 0 || v.u >= 0.999 || v.u <= 0.001) { setAttr(c, 'opacity', '0'); return; }
        const q = this.routePoint(v.route, uu);
        setAttr(c, 'cx', q.x.toFixed(1)); setAttr(c, 'cy', q.y.toFixed(1));
        setAttr(c, 'opacity', (0.55 * (1 - k / 12)).toFixed(3));
      });
      setAttr(T.sum, 'opacity', clamp(v.sum).toFixed(3));
      if (v.sum > 0.001) {
        setAttr(T.sum, 'transform', `translate(${p.x.toFixed(1)},${p.y.toFixed(1)})`);
        const txt = String(p.done);
        setText(T.sumTx, txt);
        const w = txt.length * 20 + 36; setAttr(T.sumBg, 'x', -w / 2); setAttr(T.sumBg, 'width', w);
      }
    }
  }
}
