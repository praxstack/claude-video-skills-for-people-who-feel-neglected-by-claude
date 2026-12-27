// layout_lint.js: the layout rules a hand-drawn film can be held to from its own draw calls, before the full render.
// capture.mjs --layout runs it in the film's page: it listens to the kit's drawText, drawMono, inkLine and blit,
// draws the film four times a second and writes what it finds. No OCR and no encoding, so it takes seconds.
//   cut-off      a text runs over the edge of the frame for 0.5 s or more (C22: a lean-in crops the title)
//   crossed      a drawn line runs through a word for 0.5 s or more (C23). Strikes are left alone: what strike() draws, or a
//                level line along the whole text or word. So is a ring round a word of that text
//   empty-half   one half of the picture holds nothing for 8 s or more while the other half is in use (C25)
//   punchline    the text a line names in `punch` is not drawn while that line is said, or another text is larger (C26)
// A text that breaks a rule on purpose goes in window.LAYOUT_OK = { "<the text>": "<why>" } in scenes.js.
// Letters inside a card, tag, burst or stamp count as text too: the kit letters those into sprites, which are read here.
// It sees what goes through the kit's functions; what a scene draws with bare canvas calls is the reviewer's to check.
(({ step, lines }) => {
  const FW = 1920, FH = 1080, HOLD = 0.5, EMPTY = 8, CAP_TOP = 900;
  let recs = [];
  const apply = (m, [x, y]) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f];
  const mul = (p, q) => ({ a: p.a * q.a + p.c * q.b, b: p.b * q.a + p.d * q.b, c: p.a * q.c + p.c * q.d, d: p.b * q.c + p.d * q.d, e: p.a * q.e + p.c * q.f + p.e, f: p.b * q.e + p.d * q.f + p.f });
  const inverse = (m) => { const D = m.a * m.d - m.b * m.c || 1e-9; return { a: m.d / D, b: -m.b / D, c: -m.c / D, d: m.a / D, e: (m.c * m.f - m.d * m.e) / D, f: (m.b * m.e - m.a * m.f) / D }; };
  // where the kit's drawing units land on a 1920x1080 frame
  const toFrame = (ctx) => mul({ a: FW / ctx.canvas.width, b: 0, c: 0, d: FH / ctx.canvas.height, e: 0, f: 0 }, ctx.getTransform());
  const corners = ([x0, y0, x1, y1]) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  const boxOf = (p) => [Math.min(...p.map((q) => q[0])), Math.min(...p.map((q) => q[1])), Math.max(...p.map((q) => q[0])), Math.max(...p.map((q) => q[1]))];
  const onFrame = (ctx) => ctx.canvas === document.querySelector(window.CAPTURE_SELECTOR || 'canvas');
  let quiet = 0; const making = [];   // inside hatch(); the sprites being drawn
  const wrap = (name, note) => {
    const f = window[name]; if (typeof f !== 'function') return;
    window[name] = function (ctx, ...a) { if (!quiet && (onFrame(ctx) || making.length)) note(ctx, ...a); return f.call(this, ctx, ...a); };
  };
  // a text keeps its own upright box and words, and the transform that puts them on the frame (a tilted label's upright
  // box on the frame is far larger than its letters)
  const lay = (r, m, alpha) => { if (r.size * Math.hypot(m.c, m.d) < 4 || r.size * Math.hypot(m.a, m.b) < 4) return; const p = corners(r.own).map((q) => apply(m, q)); recs.push({ kind: 'text', text: r.text, size: r.size, own: r.own, words: r.words, m, box: boxOf(p), px: r.size * Math.hypot(m.c, m.d), alpha, z: recs.length }); };
  const text = (mono) => (ctx, s, x, y, o = {}) => {
    const alpha = ctx.globalAlpha * (o.alpha ?? 1), str = String(s);
    if (alpha <= 0.5 || (o.write ?? 1) < 0.95 || !str.trim() || (!mono && o.font === 'mono')) return;   // (drawText hands mono on)
    const font = mono ? 'mono' : o.font || 'hand', asked = o.size || (mono ? S.size.code : S.size.body), size = !mono && S.fontSize ? S.fontSize(font, asked) : asked;   // (measureText scales it too)
    let w = measureText(str, font, asked), k = 1;
    if (o.maxW && w > o.maxW) { k = o.maxW / w; w = o.maxW; }
    const x0 = o.align === 'center' ? x - w / 2 : o.align === 'right' ? x - w : x;
    const y0 = mono ? y : o.base === 'middle' ? y + size * k * 0.3 : o.base === 'top' ? y + size * k * 0.78 : y;
    const top = y0 - size * k * 0.62, foot = y0 + size * k * 0.06;
    const words = [...str.matchAll(/\S+/g)].map((q) => { const a = x0 + k * (q.index ? measureText(str.slice(0, q.index), font, asked) : 0); return [a, top, a + k * measureText(q[0], font, asked), foot]; });
    const r = { text: str.trim(), own: [x0, top, x0 + w, foot], words, size: size * k };
    if (making.length) { const { res, ox, oy, texts } = making[making.length - 1]; texts.push({ ...r, m: mul({ a: 1 / res, b: 0, c: 0, d: 1 / res, e: -ox, f: -oy }, ctx.getTransform()) }); } else lay(r, toFrame(ctx), alpha);
  };
  wrap('drawText', text(false)); wrap('drawMono', text(true));
  // sprites are kept by the kit: drop those made before this ran, so that each is drawn again and its letters are read
  if (typeof window.sprite === 'function' && typeof CACHE !== 'undefined') {
    const make = window.sprite, keep = window.cached; CACHE.clear();
    window.sprite = (w, h, ox, oy, fn, res = 2) => { const texts = []; making.push({ res, ox, oy, texts }); try { const sp = make(w, h, ox, oy, fn, res); sp.texts = texts; return sp; } finally { making.pop(); } };
    if (typeof keep === 'function') window.cached = (key, f) => { const v = keep(key, f); if (v && v.c && /^(?:hill|cloud):/.test(key)) v.scenery = true; return v; };
  }
// a filled shape's hatching is clipped to it, and the paper plane is a character that takes off from its node: neither is a line
  // through a word
  for (const name of ['hatch', 'drawPlane']) if (typeof window[name] === 'function') { const f = window[name]; window[name] = function (...a) { quiet++; try { return f.apply(this, a); } finally { quiet--; } }; }
  let ringing = 0;
  if (typeof window.inkEllipse === 'function') { const f = window.inkEllipse; window.inkEllipse = function (...a) { ringing++; try { return f.apply(this, a); } finally { ringing--; } }; }
  // a cut-out drawn straight on the frame fills its part of the picture
  wrap('cutout', (ctx, pts) => { if (making.length || ctx.globalAlpha <= 0.5 || !pts || !pts.length) return; const m = toFrame(ctx); recs.push({ kind: 'shape', box: boxOf(pts.map((q) => apply(m, q))), z: recs.length }); });
  wrap('inkLine', (ctx, pts, o = {}) => {
    const alpha = ctx.globalAlpha * (o.alpha ?? 1), a = o.from ?? 0, b = o.prog ?? 1;
    if (making.length || o.strike || alpha <= 0.5 || b - a < 0.05 || pts.length < 2) return;
    const part = a > 0 || b < 1 ? polySlice(pts, a, b) : pts;
    const m = toFrame(ctx), p = part.map((q) => apply(m, q));
    recs.push({ kind: 'line', ring: ringing > 0, pts: p, box: boxOf(p), z: recs.length });
  });
  // every card, tag, stamp and slip is a sprite laid down by blit()
  wrap('blit', (ctx, sp, x, y, o = {}) => {
    const alpha = ctx.globalAlpha * (o.alpha ?? 1), kx = (o.sx ?? 1) * (o.s ?? 1), ky = (o.sy ?? 1) * (o.s ?? 1), rot = o.rot || 0;
    if (!sp || sp.scenery || alpha <= 0.5 || Math.abs(kx) < 0.002 || Math.abs(ky) < 0.002) return;
    const own = { a: Math.cos(rot) * kx, b: Math.sin(rot) * kx, c: -Math.sin(rot) * ky, d: Math.cos(rot) * ky, e: x, f: y };
    if (making.length) { for (const r of sp.texts || []) { const { res, ox, oy, texts } = making[making.length - 1]; texts.push({ ...r, m: mul(mul(mul({ a: 1 / res, b: 0, c: 0, d: 1 / res, e: -ox, f: -oy }, ctx.getTransform()), own), r.m) }); } return; }
    const m = mul(toFrame(ctx), own);
    recs.push({ kind: 'card', box: boxOf(corners([-sp.ox, -sp.oy, sp.w - sp.ox, sp.h - sp.oy]).map((q) => apply(m, q))), z: recs.length });
    for (const r of sp.texts || []) lay(r, mul(m, r.m), alpha);
  });

  const inside = (a, b, pad = 0) => a[0] >= b[0] - pad && a[1] >= b[1] - pad && a[2] <= b[2] + pad && a[3] <= b[3] + pad;
  // whether a line runs through a word, in the text's own upright box, shrunk by a sixth so that a line touching a letter's
  // foot or a ring round one word of the text passes
  function through(line, r) {
    const inv = inverse(r.m), pts = line.pts.map((p) => apply(inv, p)), dots = [];
    const near = ([x0, y0, x1, y1]) => { const e = r.size; return Math.min(...pts.map((p) => p[0])) < x1 + e && Math.max(...pts.map((p) => p[0])) > x0 - e && Math.min(...pts.map((p) => p[1])) < y1 + e && Math.max(...pts.map((p) => p[1])) > y0 - e; };
    if (!near(r.own)) return false;
    const gap = r.size / 12;
    for (let k = 1; k < pts.length; k++) {
      const [x1, y1] = pts[k - 1], [x2, y2] = pts[k], n = Math.min(4000, Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / gap)));
      for (let i = 0; i <= n; i++) dots.push([x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n]);
    }
    const span = (v) => Math.max(...v) - Math.min(...v);
    // a ring drawn round a word of this text may brush the word beside it
    const lb = boxOf(pts); if (line.ring && r.words.some(([x0, y0, x1, y1]) => lb[0] < x0 && lb[2] > x1 && lb[1] < (y0 + y1) / 2 && lb[3] > (y0 + y1) / 2)) return false;
    const hits = ([x0, y0, x1, y1]) => { const h = y1 - y0, pad = Math.min(x1 - x0, h) / 6, b = [x0 + pad, y0 + h / 6, x1 - pad, y1 - h / 6], hit = dots.filter(([x, y]) => x > b[0] && x < b[2] && y > b[1] && y < b[3]);
      return hit.length < 3 ? 0 : span(hit.map((p) => p[0])) >= 0.7 * (b[2] - b[0]) && span(hit.map((p) => p[1])) < 0.35 * h ? 'strike' : 'cross'; };   // level, along all of it: a strike
    return hits(r.own) !== 'strike' && r.words.some((w) => hits(w) === 'cross');
  }
  const ok = window.LAYOUT_OK || {}, excused = (t) => { const why = ok[t]; return typeof why === 'string' && new Set(why.match(/[\p{L}\p{N}]/gu) || []).size >= 2; };
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const open = new Map(), found = [], punch = new Map(), waived = new Set();
  const see = (t, key, rule, what, hold) => { const o = open.get(key); if (o && t - o.last <= step * 1.5) o.last = t; else { if (o) close(key); open.set(key, { rule, what, first: t, last: t, hold }); } };
  const close = (key) => { const o = open.get(key); open.delete(key); if (o.last - o.first >= o.hold) found.push({ rule: o.rule, text: o.what, from: +o.first.toFixed(2), to: +(o.last + step).toFixed(2) }); };
  // the texts that say the punchline: one, or up to four drawn one after the other (a punchline on two lines)
  const says = (texts, want) => {
    const w = ` ${norm(want)} `;
    for (let n = 1; n <= 4; n++) {
      const runs = texts.map((_, i) => texts.slice(i, i + n)).filter((q) => q.length === n && ` ${norm(q.map((r) => r.text).join(' '))} `.includes(w));
      if (runs.length) return runs.sort((a, b) => Math.min(...b.map((r) => r.px)) - Math.min(...a.map((r) => r.px)))[0];
    }
    return [];
  };
  if (!(window.TOTAL > 0)) throw new Error('window.TOTAL is not set: the page did not build its film');
  let frames = 0;
  for (let t = 0; t < window.TOTAL; t += step) {
    recs = []; window.renderFrame(t); frames++;
    const texts = recs.filter((r) => r.kind === 'text' && r.box[2] > 0 && r.box[0] < FW && r.box[3] > 0 && r.box[1] < FH);
    const cards = recs.filter((r) => r.kind === 'card'), inks = recs.filter((r) => r.kind === 'line');
    const covered = (r, from) => cards.some((c) => c.z > from && c.z !== r.z && inside(r.box, c.box, 2));
    const seen = texts.filter((r) => !covered(r, r.z));                       // a card laid over a text hides it
    for (const r of seen) {
      if (r.box[0] < -2 || r.box[1] < -2 || r.box[2] > FW + 2 || r.box[3] > FH + 2) excused(r.text) ? waived.add(r.text) : see(t, 'cut ' + r.text, 'cut-off', r.text, HOLD);
      for (const l of inks) {
        if (l.z < r.z && cards.some((c) => c.z > l.z && c.z < r.z && inside(r.box, c.box, 6))) continue;   // its card covers the line
        if (through(l, r)) { excused(r.text) ? waived.add(r.text) : see(t, 'line ' + r.text, 'crossed', r.text, HOLD); break; }
      }
    }
    // what the picture holds, without the caption, the chapter's corner label and the scenery
    const body = recs.filter((r) => r.box[1] < CAP_TOP && (r.box[1] + r.box[3]) / 2 < CAP_TOP && !(r.box[2] < 900 && r.box[3] < 230));
    const share = ([x0, y0, x1, y1]) => { let n = 0, all = 0; for (let x = x0 + 24; x < x1; x += 48) for (let y = y0 + 24; y < y1; y += 48) { all++; if (body.some((r) => x >= r.box[0] - 24 && x <= r.box[2] + 24 && y >= r.box[1] - 24 && y <= r.box[3] + 24)) n++; } return n / all; };
    const halves = { top: share([0, 96, FW, 498]), bottom: share([0, 498, FW, CAP_TOP]), left: share([0, 96, FW / 2, CAP_TOP]), right: share([FW / 2, 96, FW, CAP_TOP]) };
    for (const [a, b] of [['top', 'bottom'], ['bottom', 'top'], ['left', 'right'], ['right', 'left']]) if (halves[a] < 0.02 && halves[b] > 0.1) see(t, 'half ' + a, 'empty-half', `the ${a} half`, EMPTY);
    for (const l of lines) {
      if (!l.punch || t < l.voiceAt || t >= l.end) continue;
      const mine = says(seen.filter((r) => r.box[1] < CAP_TOP), l.punch), p = punch.get(l.id) || { held: 0, small: 0, by: '' };
      punch.set(l.id, p);
      if (!mine.length) continue;
      const px = Math.min(...mine.map((r) => r.px)), rest = seen.filter((r) => !mine.includes(r) && r.box[1] < CAP_TOP).sort((a, b) => b.px - a.px)[0];
      p.held += step; if (rest && rest.px > px * 1.02) { p.small += step; p.by = rest.text; }
    }
  }
  for (const key of [...open.keys()]) close(key);
  for (const l of lines) if (l.punch) {
    if (excused(l.punch)) { waived.add(l.punch); continue; }
    const p = punch.get(l.id) || { held: 0, small: 0 }, at = { from: l.voiceAt, to: l.end };
    if (p.held < HOLD) found.push({ rule: 'punchline', text: l.punch, why: `not drawn while line ${l.id} is said`, ...at });
    else if (p.held - p.small < HOLD) found.push({ rule: 'punchline', text: l.punch, why: `"${p.by}" is larger`, ...at });
  }
  return { frames, step, found, waived: [...waived].map((t) => ({ text: t, why: ok[t] })) };
})
