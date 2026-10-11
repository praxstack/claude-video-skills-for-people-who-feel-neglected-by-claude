// 2D overlay drawn on top of each WebGL frame: titles, captions, input card, tables, code, dry run.
import TL from './timeline.json';
import { SC, st, en, as, av, p, win, ease, easeOut, backOut, clamp, sceneAt } from './util.js';
import { CITY_COL } from './actors.js';

const W = 1920, H = 1080;
const F = { disp: '"Space Grotesk", Inter, sans-serif', ui: 'Inter, sans-serif', mono: '"JetBrains Mono", Inter, monospace' };
const C = { ink: '#fff7ea', mute: 'rgba(255,247,234,0.62)', faint: 'rgba(255,247,234,0.38)', gold: '#ffd23f', good: '#4ff0a0', bad: '#ff5468', cool: '#7fd8ff', panel: 'rgba(22,13,46,0.74)', line: 'rgba(255,255,255,0.14)' };
const CH = ['', 'The problem', 'Brute force', 'Intuition', 'Every approach', 'C++ + dry run'];
const INF = '∞';

let X; // the 2D context for this frame
const font = (w, s, f = F.ui) => `${w} ${s}px ${f}`;
function rr(x, y, w, h, r) { X.beginPath(); X.roundRect(x, y, w, h, r); }
function panel(x, y, w, h, a, o = {}) {
  if (a <= 0.001) return;
  X.save(); X.globalAlpha *= a;
  X.shadowColor = 'rgba(8,4,20,0.45)'; X.shadowBlur = 40; X.shadowOffsetY = 14;
  rr(x, y, w, h, o.r ?? 22); X.fillStyle = o.fill ?? C.panel; X.fill();
  X.shadowColor = 'transparent'; X.lineWidth = o.lw ?? 1.5; X.strokeStyle = o.stroke ?? C.line; X.stroke();
  X.restore();
}
function text(s, x, y, f, col = C.ink, align = 'left', a = 1) {
  if (a <= 0.001) return 0; X.save(); X.globalAlpha *= a; X.font = f; X.fillStyle = col; X.textAlign = align; X.textBaseline = 'alphabetic'; X.fillText(s, x, y); const w = X.measureText(s).width; X.restore(); return w;
}
const tw = (s, f) => { X.font = f; return X.measureText(s).width; };
// draws "O(n^{k+1})" style strings with superscripts, returns width
function math(s, x, y, size, col = C.ink, align = 'left', a = 1, fam = F.mono, wt = 600) {
  const parts = []; let i = 0;
  while (i < s.length) { if (s[i] === '^' && s[i + 1] === '{') { const j = s.indexOf('}', i); parts.push([s.slice(i + 2, j), true]); i = j + 1; } else { let j = i; while (j < s.length && !(s[j] === '^' && s[j + 1] === '{')) j++; parts.push([s.slice(i, j), false]); i = j; } }
  const f0 = font(wt, size, fam), f1 = font(wt, Math.round(size * 0.62), fam);
  const total = parts.reduce((w, [t, sup]) => w + tw(t, sup ? f1 : f0), 0);
  let cx = align === 'center' ? x - total / 2 : align === 'right' ? x - total : x;
  for (const [t, sup] of parts) cx += text(t, cx, sup ? y - size * 0.42 : y, sup ? f1 : f0, col, 'left', a);
  return total;
}
function chip(s, cx, y, a, o = {}) {
  if (a <= 0.001) return;
  const size = o.size ?? 34, f = font(o.w ?? 700, size, o.fam ?? F.disp), padX = o.padX ?? 26;
  const w = o.math ? mathW(s, size, o.fam ?? F.mono) : tw(s, f), h = size * 1.75;
  const x = (o.align === 'left' ? cx : cx - (w + padX * 2) / 2), dy = (1 - easeOut(a)) * 18;
  X.save(); X.globalAlpha *= clamp(a);
  panel(x, y + dy, w + padX * 2, h, 1, { r: h / 2, fill: o.bg ?? C.panel, stroke: o.border ?? C.line, lw: o.border ? 2.5 : 1.5 });
  if (o.math) math(s, x + padX, y + dy + h * 0.66, size, o.fg ?? C.ink, 'left', 1, o.fam ?? F.mono);
  else text(s, x + padX, y + dy + h * 0.66, f, o.fg ?? C.ink);
  X.restore();
}
function mathW(s, size, fam) { X.save(); X.globalAlpha = 0; const w = math(s, 0, 0, size, C.ink, 'left', 1, fam); X.restore(); return w; }
function wrap(s, f, maxW) {
  X.font = f; const words = s.split(' '), lines = []; let cur = '';
  for (const w of words) { const tst = cur ? cur + ' ' + w : w; if (X.measureText(tst).width > maxW && cur) { lines.push(cur); cur = w; } else cur = tst; }
  if (cur) lines.push(cur); return lines;
}
// an array row of 4 cells
function cells(x, y, vals, a, o = {}) {
  const cw = o.cw ?? 96, ch = o.ch ?? 58, gap = 10;
  vals.forEach((v, i) => {
    const flash = o.flash?.[i] ?? 0, sty = o.sty?.[i] ?? 'n';
    const bg = sty === 'N' ? `rgba(79,240,160,${0.18 + 0.5 * flash})` : sty === 'B' ? 'rgba(255,84,104,0.35)' : sty === 'G' ? 'rgba(255,210,63,0.45)' : 'rgba(255,255,255,0.06)';
    const bc = sty === 'N' ? C.good : sty === 'B' ? C.bad : sty === 'G' ? C.gold : 'rgba(255,255,255,0.16)';
    const s = 1 + 0.18 * Math.sin(Math.PI * flash);
    X.save(); X.globalAlpha *= a; X.translate(x + i * (cw + gap) + cw / 2, y + ch / 2); X.scale(s, s);
    rr(-cw / 2, -ch / 2, cw, ch, 12); X.fillStyle = bg; X.fill(); X.lineWidth = 2; X.strokeStyle = bc; X.stroke();
    text(v, 0, 11, font(700, v === INF ? 34 : 28, F.mono), v === INF || v === '—' ? C.faint : C.ink, 'center');
    X.restore();
  });
}
function cityHeads(x, y, a, cw = 96) { for (let i = 0; i < 4; i++) text(String(i), x + i * (cw + 10) + cw / 2, y, font(700, 24, F.disp), CITY_COL[i], 'center', a); }

// ---------- pieces ----------
function captions(t) {
  const s = sceneAt(t); if (t < s.voiceAt - 0.1) return;
  const a = Math.min(p(t, s.voiceAt - 0.1, 0.25), 1 - p(t, s.start + s.dur - 0.2, 0.2));
  if (a <= 0) return;
  const f = font(600, 38), lines = wrap(s.text, f, 1460), lh = 52;
  X.font = f; const mw = Math.max(...lines.map(l => X.measureText(l).width));
  const h = lines.length * lh + 30, y0 = 1040 - h;
  panel(W / 2 - mw / 2 - 30, y0, mw + 60, h, a * 0.95, { r: 20, fill: 'rgba(14,8,30,0.66)', stroke: 'rgba(255,255,255,0.08)' });
  // karaoke: words already spoken are bright
  const u = clamp((t - s.voiceAt) / s.audio), total = s.text.length; let seen = 0;
  lines.forEach((l, li) => {
    let x = W / 2 - X.measureText(l).width / 2; const y = y0 + 15 + lh * li + 38;
    for (const w of l.split(' ')) {
      seen += w.length + 1; const spoken = seen / total <= u + 0.04;
      x += text(w + ' ', x, y, f, spoken ? C.ink : 'rgba(255,247,234,0.5)', 'left', a);
    }
  });
}
function chapterTag(t) {
  const ch = sceneAt(t).ch; if (ch === 0) return;
  const first = TL.find(s => s.ch === ch), a = p(t, first.voiceAt, 0.5) * (1 - p(t, en(TL[TL.length - 1].id) - 0.6, 0.5));
  if (a <= 0) return;
  const lab = CH[ch].toUpperCase(), f = font(700, 22, F.disp), w = tw(lab, f) + 92, dx = (1 - easeOut(a)) * -30;
  panel(56 + dx, 46, w, 50, a, { r: 25, fill: 'rgba(22,13,46,0.7)' });
  X.save(); X.globalAlpha *= a; rr(62 + dx, 52, 50, 38, 19); X.fillStyle = C.gold; X.fill(); X.restore();
  text('0' + ch, 87 + dx, 78, font(700, 20, F.mono), '#2a1a00', 'center', a);
  text(lab, 124 + dx, 79, f, C.ink, 'left', a);
  // chapter progress bar
  const total = en(TL[TL.length - 1].id), x0 = 56, wBar = W - 112;
  X.save(); X.globalAlpha *= a * 0.9;
  for (let c = 1; c <= 5; c++) {
    const s0 = TL.find(s => s.ch === c).start, s1 = c < 5 ? TL.find(s => s.ch === c + 1).start : total;
    const xa = x0 + wBar * (s0 - TL.find(s => s.ch === 1).start) / (total - TL.find(s => s.ch === 1).start), xb = x0 + wBar * (s1 - TL.find(s => s.ch === 1).start) / (total - TL.find(s => s.ch === 1).start) - 6;
    rr(xa, 1058, xb - xa, 5, 2.5); X.fillStyle = 'rgba(255,255,255,0.14)'; X.fill();
    const f2 = clamp((t - s0) / (s1 - s0)); if (f2 > 0) { rr(xa, 1058, (xb - xa) * f2, 5, 2.5); X.fillStyle = c === ch ? C.gold : 'rgba(255,210,63,0.55)'; X.fill(); }
  }
  X.restore();
}
function chapterCard(t) {
  for (let ch = 1; ch <= 5; ch++) {
    const s = TL.find(x => x.ch === ch); const a = win(t, s.start - 0.05, s.voiceAt + 0.9, 0.35, 0.5);
    if (a <= 0) continue;
    X.save(); X.globalAlpha = a * 0.55; const g = X.createRadialGradient(W / 2, H / 2, 100, W / 2, H / 2, 900); g.addColorStop(0, 'rgba(10,5,25,0.85)'); g.addColorStop(1, 'rgba(10,5,25,0.2)'); X.fillStyle = g; X.fillRect(0, 0, W, H); X.restore();
    const k = easeOut(p(t, s.start, 0.7));
    text('0' + ch, W / 2, 470 - (1 - k) * 20, font(700, 40, F.mono), C.gold, 'center', a);
    X.save(); X.globalAlpha *= a; X.translate(W / 2, 590); X.scale(0.94 + 0.06 * k, 0.94 + 0.06 * k);
    X.shadowColor = 'rgba(0,0,0,0.4)'; X.shadowBlur = 30; text(CH[ch], 0, 0, font(700, 112, F.disp), C.ink, 'center'); X.restore();
  }
}
function intro(t) {
  // title over the opening flythrough
  const a = win(t, 0.9, as('s01', 0.9), 0.5, 0.7);
  if (a > 0) {
    const k = (d) => easeOut(p(t, 1.0 + d, 0.9));
    chip('LEETCODE 787  ·  MEDIUM  ·  GRAPHS', 118, 352, a * k(0), { align: 'left', size: 22, fam: F.mono, w: 600, bg: 'rgba(255,210,63,0.95)', fg: '#2a1a00', border: null });
    X.save(); X.globalAlpha *= a; X.shadowColor = 'rgba(20,0,40,0.5)'; X.shadowBlur = 30;
    text('Cheapest Flights', 112, 520 - (1 - k(0.25)) * 40, font(700, 124, F.disp), C.ink, 'left', k(0.25));
    text('Within K Stops', 112, 650 - (1 - k(0.5)) * 40, font(700, 124, F.disp), C.gold, 'left', k(0.5));
    X.restore();
  }
  // agenda
  const items = ['Decode the problem', 'Brute force', 'Intuition', 'Every approach', 'C++ + dry run'];
  const b = win(t, av('s01', 0.0), en('s01') + 0.4, 0.4, 0.6);
  if (b > 0) {
    const fz = font(600, 28, F.disp); const ws = items.map(s => tw(s, fz) + 100); const tot = ws.reduce((x, y) => x + y, 0) + 18 * 4; let x = W / 2 - tot / 2;
    items.forEach((s, i) => {
      const c = backOut(p(t, av('s01', 0.05 + i * 0.13), 0.5)) * b; const w = ws[i];
      if (c > 0.01) {
        X.save(); X.globalAlpha *= clamp(c); X.translate(x + w / 2, 820); X.scale(clamp(c, 0, 1.2), clamp(c, 0, 1.2));
        panel(-w / 2, -32, w, 64, 1, { r: 32 }); rr(-w / 2 + 8, -24, 48, 48, 24); X.fillStyle = C.gold; X.fill();
        text(String(i + 1), -w / 2 + 32, 9, font(700, 24, F.mono), '#2a1a00', 'center'); text(s, -w / 2 + 70, 10, fz, C.ink); X.restore();
      }
      x += w + 18;
    });
  }
}
function inputCard(t) {
  const a = win(t, av('s02', 0.55), en('s12'), 0.5, 0.5); if (a <= 0) return;
  const ex = t >= st('s12') ? 3 : t >= st('s11') ? 2 : 1;
  const ca = ex === 1 ? 1 : Math.min(1, Math.abs(t - (ex === 2 ? st('s11') : st('s12'))) / 0.35);
  const x = 1392, y = 118, w = 470, rowH = 44;
  const fl = ex === 1 ? [[0, 1, 100], [1, 2, 100], [2, 0, 100], [1, 3, 600], [2, 3, 200]] : [[0, 1, 100], [1, 2, 100], [0, 2, 500]];
  const h = 92 + rowH * (4 + fl.length) + 30;
  panel(x, y + (1 - easeOut(a)) * 24, w, h, a);
  X.save(); X.globalAlpha *= a * ca; const Y = y + (1 - easeOut(a)) * 24;
  text('INPUT', x + 30, Y + 50, font(700, 20, F.mono), C.gold); text('Example ' + ex, x + w - 30, Y + 50, font(600, 22, F.ui), C.mute, 'right');
  const rows = [];
  rows.push({ s: `n = ${ex === 1 ? 4 : 3}`, at: av('s02', 0.6), hi: [av('s02', 0.6), en('s02')] });
  rows.push({ s: 'flights = [', at: av('s03', 0.0), hi: [av('s03', 0.0), en('s03')] });
  const fr = [0.0, 0.2, 0.4, 0.6, 0.8];
  fl.forEach((f, i) => rows.push({ s: `  [${f[0]}, ${f[1]}, ${f[2]}]`, at: ex === 1 ? av('s04', fr[i]) : 0, hi: ex === 1 ? [av('s04', fr[i]), av('s04', fr[i]) + 1.7] : (ex === 2 && i === 2 ? [av('s11', 0.45), av('s11', 0.75)] : null), f }));
  rows.push({ s: `src = 0`, at: av('s05', 0.05), hi: [av('s05', 0.05), av('s05', 0.5)] });
  rows.push({ s: `dst = ${ex === 1 ? 3 : 2}`, at: av('s05', 0.55), hi: [av('s05', 0.55), en('s05')] });
  const kNow = ex === 3 ? 0 : (t >= av('s10', 0.14) && t < st('s11')) ? (t < av('s10', 0.5) ? 2 : 0) : 1;
  rows.push({ s: `k = ${kNow}`, at: av('s06', 0.02), hi: [av('s06', 0.02), en('s06')], k: true });
  rows.forEach((r, i) => {
    const ra = ex === 1 ? easeOut(p(t, r.at, 0.4)) : 1; if (ra <= 0) return;
    const ry = Y + 92 + i * rowH;
    const hi = r.hi ? win(t, r.hi[0], r.hi[1], 0.25, 0.4) : 0;
    const khi = r.k && t >= av('s10', 0.14) && t < st('s11') ? 1 : 0;
    if (hi + khi > 0) { X.save(); X.globalAlpha *= Math.max(hi, khi) * ra; rr(x + 18, ry - 30, w - 36, 40, 10); X.fillStyle = 'rgba(255,210,63,0.16)'; X.fill(); rr(x + 18, ry - 30, 5, 40, 3); X.fillStyle = C.gold; X.fill(); X.restore(); }
    const dx = (1 - ra) * 20;
    if (r.f) {
      let cx = x + 44 + dx; cx += text('[', cx, ry, font(500, 28, F.mono), C.mute, 'left', ra);
      cx += text(String(r.f[0]), cx, ry, font(700, 28, F.mono), CITY_COL[r.f[0]], 'left', ra); cx += text(', ', cx, ry, font(500, 28, F.mono), C.mute, 'left', ra);
      cx += text(String(r.f[1]), cx, ry, font(700, 28, F.mono), CITY_COL[r.f[1]], 'left', ra); cx += text(', ', cx, ry, font(500, 28, F.mono), C.mute, 'left', ra);
      cx += text(String(r.f[2]), cx, ry, font(700, 28, F.mono), C.ink, 'left', ra); text(']', cx, ry, font(500, 28, F.mono), C.mute, 'left', ra);
      text(`${r.f[0]} → ${r.f[1]}`, x + w - 34, ry, font(500, 22, F.ui), C.faint, 'right', ra);
    } else text(r.s, x + 34 + dx, ry, font(600, 28, F.mono), C.ink, 'left', ra);
  });
  text(']', x + 34, Y + 92 + (2 + fl.length) * rowH - rowH + 4 - 0, font(600, 28, F.mono), 'rgba(0,0,0,0)');
  X.restore();
}
function routeCard(t) {
  const R = [
    { id: 's07', route: [0, 1, 3], cost: ['100', '600'], total: '700', stops: '1 ≤ k = 1', ok: true, legEnd: [0.29, 0.62] },
    { id: 's08', route: [0, 1, 2, 3], cost: ['100', '100', '200'], total: '400', stops: '2 > k = 1', ok: false, legEnd: [0.22, 0.42, 0.62] },
  ];
  for (const r of R) {
    const a = win(t, av(r.id, 0.0), en(r.id), 0.35, 0.3); if (a <= 0) continue;
    const x = 64, y = 740, w = 660, h = 168; panel(x, y + (1 - easeOut(a)) * 20, w, h, a);
    X.save(); X.globalAlpha *= a;
    let cx = x + 32; text('ROUTE', cx, y + 46, font(700, 18, F.mono), C.gold); cx += 110;
    r.route.forEach((c, i) => { cx += text(String(c), cx, y + 48, font(700, 32, F.disp), CITY_COL[c]); if (i < r.route.length - 1) cx += text('  →  ', cx, y + 46, font(500, 26, F.ui), C.mute); });
    cx = x + 32; text('COST', cx, y + 96, font(700, 18, F.mono), C.gold); cx += 110;
    r.cost.forEach((c, i) => { const ca = easeOut(p(t, av(r.id, r.legEnd[i]) - 0.2, 0.35)); cx += text((i ? ' + ' : '') + c, cx, y + 98, font(600, 30, F.mono), C.ink, 'left', ca); });
    const ta = easeOut(p(t, av(r.id, r.legEnd[r.legEnd.length - 1]), 0.4)); text(' = ' + r.total, cx, y + 98, font(700, 30, F.mono), r.ok ? C.good : C.ink, 'left', ta);
    const sa = easeOut(p(t, av(r.id, r.ok ? 0.68 : 0.72), 0.4));
    text('STOPS', x + 32, y + 144, font(700, 18, F.mono), C.gold); text(r.stops + (r.ok ? '   allowed' : '   too many'), x + 142, y + 146, font(700, 30, F.mono), r.ok ? C.good : C.bad, 'left', sa);
    X.restore();
  }
}
function centerChips(t) {
  const cx = 720;
  chip('answer  =  700', cx, 120, win(t, av('s09', 0.08), en('s09'), 0.4, 0.3), { size: 44, bg: 'rgba(20,60,45,0.92)', border: C.good, fg: '#d6ffec', fam: F.mono });
  chip('no valid route  →  −1', cx, 225, win(t, av('s09', 0.72), en('s09'), 0.4, 0.3), { size: 28, fam: F.mono, w: 600 });
  chip('k = 2  →  400', cx, 120, win(t, av('s10', 0.14), en('s10'), 0.4, 0.3), { size: 38, fam: F.mono, bg: 'rgba(20,60,45,0.9)', border: C.good });
  chip('k = 0  →  −1', cx, 215, win(t, av('s10', 0.5), en('s10'), 0.4, 0.3), { size: 38, fam: F.mono, bg: 'rgba(70,20,40,0.9)', border: C.bad });
  chip('Example 2  ·  k = 1  →  200', cx, 120, win(t, av('s11', 0.75), en('s11'), 0.4, 0.3), { size: 34, fam: F.mono, bg: 'rgba(20,60,45,0.9)', border: C.good });
  chip('Example 3  ·  k = 0  →  500', cx, 120, win(t, av('s12', 0.6), en('s12'), 0.4, 0.3), { size: 34, fam: F.mono, bg: 'rgba(20,60,45,0.9)', border: C.good });
  // brute force
  const ba = win(t, av('s13', 0.05), en('s14'), 0.4, 0.4);
  if (ba > 0) {
    const x = 1440, y = 130; panel(x, y, 420, 196, ba);
    text('DFS', x + 30, y + 48, font(700, 20, F.mono), C.gold, 'left', ba);
    ['from src, try every flight', 'recurse from where you land', 'depth ≤ k + 1 flights', 'keep the cheapest at dst'].forEach((s, i) => text(s, x + 30, y + 90 + i * 32, font(500, 24, F.ui), i === 2 ? C.ink : C.mute, 'left', ba * easeOut(p(t, av('s13', 0.1 + i * 0.2), 0.4))));
  }
  chip('time  O(n^{k+1})', W / 2 - 230, 120, win(t, av('s15', 0.25), en('s15'), 0.4, 0.3), { size: 40, math: true, bg: 'rgba(70,20,40,0.9)', border: C.bad });
  chip('space  O(k)', W / 2 + 250, 120, win(t, av('s15', 0.55), en('s15'), 0.4, 0.3), { size: 40, math: true });
}
function questions(t) {
  const Q = [['s17', 1, 'What does k really limit?'], ['s19', 2, 'You know the cheapest cost to every city using at most 1 flight. Can you get the cheapest using at most 2?'], ['s22', 3, 'What breaks if you update the same array during a round?'], ['s25', 4, 'Why not plain Dijkstra?']];
  for (const [id, n, q] of Q) {
    const a = win(t, SC[id].voiceAt - 0.1, en(id) + (id === 's19' ? 0 : 0.2), 0.45, 0.45); if (a <= 0) continue;
    const f = font(600, 46, F.disp), lines = wrap(q, f, 1140), h = 92 + lines.length * 58 + 22, w = 1240, x = W / 2 - w / 2, y = 112;
    const s = 0.96 + 0.04 * easeOut(a);
    X.save(); X.translate(W / 2, y + h / 2); X.scale(s, s); X.translate(-W / 2, -(y + h / 2));
    panel(x, y, w, h, a, { fill: 'rgba(22,13,46,0.82)', stroke: 'rgba(255,210,63,0.5)', lw: 2 });
    text('QUESTION ' + n, x + 50, y + 62, font(700, 22, F.mono), C.gold, 'left', a);
    lines.forEach((l, i) => text(l, x + 50, y + 126 + i * 58, f, C.ink, 'left', a));
    X.restore();
  }
}
function intuition(t) {
  // Q1 answer
  chip('k stops   =   k + 1 flights', W / 2, 120, win(t, av('s18', 0.0), en('s18'), 0.4, 0.3), { size: 44, fam: F.mono, bg: 'rgba(22,13,46,0.85)', border: C.gold });
  const fa = win(t, av('s18', 0.0), en('s18'), 0.3, 0.3);
  if (fa > 0) {
    const flights = (t >= av('s18', 0.0) ? 1 : 0) + (t >= av('s18', 0.28) ? 1 : 0), stops = t >= av('s18', 0.25) ? 1 : 0;
    panel(64, 790, 420, 110, fa); text('FLIGHTS', 96, 838, font(700, 18, F.mono), C.cool, 'left', fa); text(String(flights), 96, 882, font(700, 40, F.mono), C.ink, 'left', fa);
    text('STOPS', 280, 838, font(700, 18, F.mono), C.gold, 'left', fa); text(String(stops), 280, 882, font(700, 40, F.mono), C.ink, 'left', fa);
  }
  // Q2: table of rounds
  const ta = win(t, av('s19', 0.3), en('s21'), 0.4, 0.4);
  if (ta > 0) {
    const x = 1240, y = 452, w = 620, h = 330; panel(x, y, w, h, ta);
    text('CHEAPEST COST USING ≤ i FLIGHTS', x + 30, y + 46, font(700, 18, F.mono), C.gold, 'left', ta);
    cityHeads(x + 150, y + 92, ta);
    const rows = [['≤ 0', ['0', INF, INF, INF], av('s19', 0.3), 'nnnn'], ['≤ 1', ['0', '100', INF, INF], av('s19', 0.5), 'nNnn'], ['≤ 2', ['0', '100', '200', '700'], av('s20', 0.35), 'nnNN']];
    rows.forEach(([lab, v, at, sty], i) => {
      const ra = easeOut(p(t, at, 0.4)) * ta; if (ra <= 0) return;
      text(lab, x + 40, y + 148 + i * 72, font(700, 28, F.mono), C.mute, 'left', ra);
      cells(x + 150, y + 112 + i * 72, v, ra, { sty: sty.split(''), flash: [0, 1, 2, 3].map(() => p(t, at, 0.5)) });
    });
    chip('+1 flight', x - 100, y + 222, win(t, av('s20', 0.15), en('s20'), 0.3, 0.3), { size: 24, fam: F.mono, bg: 'rgba(255,210,63,0.95)', fg: '#2a1a00', border: null });
  }
  chip('k + 1 = 2 rounds   →   Bellman-Ford', W / 2 - 160, 120, win(t, av('s21', 0.45), en('s21'), 0.4, 0.3), { size: 38, fam: F.mono, bg: 'rgba(22,13,46,0.85)', border: C.gold });
  // Q3: in-place chain
  const ia = win(t, av('s23', 0.0), en('s23'), 0.3, 0.3);
  if (ia > 0) {
    const x = 64, y = 740, w = 900, h = 170; panel(x, y, w, h, ia);
    text('ROUND 0  ·  UPDATING IN PLACE', x + 30, y + 44, font(700, 18, F.mono), C.bad, 'left', ia);
    [['0 → 1', '100', 0.2, C.good], ['1 → 2', '200', 0.43, C.bad], ['2 → 3', '400', 0.66, C.bad]].forEach(([e, v, f, col], i) => {
      const ca = backOut(p(t, av('s23', f) - 0.15, 0.45)) * ia; if (ca <= 0.01) return;
      const cx = x + 30 + i * 285; X.save(); X.globalAlpha *= clamp(ca); rr(cx, y + 64, 260, 76, 14); X.fillStyle = 'rgba(255,255,255,0.06)'; X.fill(); X.strokeStyle = col; X.lineWidth = 2; X.stroke(); X.restore();
      text(e, cx + 22, y + 112, font(600, 26, F.mono), C.mute, 'left', clamp(ca)); text('= ' + v, cx + 130, y + 112, font(700, 30, F.mono), col, 'left', clamp(ca));
    });
  }
  chip('3 flights in ONE round', W / 2, 120, win(t, av('s23', 0.7), en('s23'), 0.4, 0.3), { size: 40, bg: 'rgba(70,20,40,0.92)', border: C.bad, fg: '#ffd0d6' });
  // Q3 fix: two arrays
  const da = win(t, av('s24', 0.05), en('s24'), 0.4, 0.3);
  if (da > 0) {
    const x = 1280, y = 360, w = 580, h = 300; panel(x, y, w, h, da);
    text('READ OLD, WRITE NEW', x + 30, y + 46, font(700, 18, F.mono), C.gold, 'left', da);
    cityHeads(x + 150, y + 92, da);
    text('dist', x + 30, y + 150, font(700, 28, F.mono), C.cool, 'left', da); text('read', x + 30, y + 176, font(500, 18, F.ui), C.faint, 'left', da);
    cells(x + 150, y + 112, ['0', INF, INF, INF], da);
    const na = easeOut(p(t, av('s24', 0.25), 0.4)) * da;
    text('next', x + 30, y + 236, font(700, 28, F.mono), C.gold, 'left', na); text('write', x + 30, y + 262, font(500, 18, F.ui), C.faint, 'left', na);
    const up = t >= av('s24', 0.45);
    cells(x + 150, y + 198, ['0', up ? '100' : INF, INF, INF], na, { sty: ['n', up ? 'N' : 'n', 'n', 'n'], flash: [0, p(t, av('s24', 0.45), 0.5), 0, 0] });
  }
  // Q4: Dijkstra
  const ja = win(t, av('s26', 0.05), en('s27'), 0.4, 0.4);
  if (ja > 0) {
    const x = 64, y = 700, w = 760, h = 214; panel(x, y, w, h, ja);
    text('PLAIN DIJKSTRA SETTLES BY COST', x + 30, y + 44, font(700, 18, F.mono), C.gold, 'left', ja);
    const items = [['0', '0', '0 flights', 0.12], ['1', '100', '1 flight', 0.12 + 0.68 * 0.3], ['2', '200', '2 flights', 0.12 + 0.68 * 0.63], ['3', '400', '3 flights  >  k + 1', 0.8]];
    items.forEach(([c, v, fl, f], i) => {
      const ia2 = easeOut(p(t, av('s26', f), 0.4)) * ja; if (ia2 <= 0) return;
      const cx = x + 30 + i * 180, bad = i === 3;
      X.save(); X.globalAlpha *= ia2; rr(cx, y + 66, 164, 120, 14); X.fillStyle = bad ? 'rgba(255,84,104,0.18)' : 'rgba(255,255,255,0.06)'; X.fill(); X.strokeStyle = bad ? C.bad : 'rgba(255,255,255,0.16)'; X.lineWidth = 2; X.stroke(); X.restore();
      text('city ' + c, cx + 18, y + 102, font(700, 22, F.disp), CITY_COL[+c], 'left', ia2);
      text(v, cx + 18, y + 142, font(700, 32, F.mono), bad ? C.bad : C.ink, 'left', ia2);
      text(fl, cx + 18, y + 172, font(500, 17, F.ui), bad ? '#ffb3bf' : C.mute, 'left', ia2);
    });
  }
  chip('state  =  (city, flights used)', W / 2, 120, win(t, av('s27', 0.35), en('s27') + 0.3, 0.4, 0.4), { size: 42, fam: F.mono, bg: 'rgba(22,13,46,0.88)', border: C.gold });
}
function approaches(t) {
  const a = win(t, av('s28', 0.1), en('s33') + 0.2, 0.5, 0.5); if (a <= 0) return;
  const rows = [
    ['s29', 'Brute-force DFS', 'tries every route', 'O(n^{k+1})', 'O(k)'],
    ['s30', 'DFS + memo', 'each (city, flights left) once', 'O(k·E)', 'O(n·k)'],
    ['s31', 'BFS by levels', 'one level per flight', 'O(k·E)', 'O(n+E)'],
    ['s32', 'Dijkstra + stops', 'heap of (cost, city, stops)', 'O(E·k·log(E·k))', 'O(n·k)'],
    ['s33', 'Bellman-Ford', 'k + 1 rounds, read old / write new', 'O(k·E)', 'O(n)'],
  ];
  const x = 1010, y = 140, w = 860, rh = 96, h = 86 + rh * 5 + 14;
  panel(x, y + (1 - easeOut(a)) * 24, w, h, a);
  X.save(); X.globalAlpha *= a;
  const cN = x + 34, cT = x + 470, cS = x + 740;
  text('APPROACH', cN, y + 56, font(700, 18, F.mono), C.gold); text('TIME', cT, y + 56, font(700, 18, F.mono), C.gold); text('SPACE', cS, y + 56, font(700, 18, F.mono), C.gold);
  rows.forEach(([id, name, sub, tm, sp], i) => {
    const ra = easeOut(p(t, SC[id].voiceAt - 0.1, 0.45)); if (ra <= 0) return;
    const ry = y + 80 + i * rh, active = win(t, SC[id].voiceAt - 0.1, en(id), 0.3, 0.3), best = i === 4 ? p(t, av('s33', 0.6), 0.5) : 0;
    X.save(); X.globalAlpha *= ra;
    if (active > 0 || best > 0) { rr(x + 14, ry, w - 28, rh - 8, 14); X.fillStyle = best > 0 ? `rgba(255,210,63,${0.1 + 0.08 * best})` : `rgba(255,255,255,${0.07 * active})`; X.fill(); if (best > 0) { X.lineWidth = 2.5; X.strokeStyle = `rgba(255,210,63,${best})`; X.stroke(); } rr(x + 14, ry, 5, rh - 8, 3); X.fillStyle = `rgba(255,210,63,${Math.max(active, best)})`; X.fill(); }
    const dx = (1 - ra) * 24;
    text(name, cN + dx, ry + 40, font(700, 30, F.disp), C.ink); text(sub, cN + dx, ry + 72, font(500, 19, F.ui), C.mute);
    const bad = i === 0;
    math(tm, cT + dx, ry + 52, tm.length > 10 ? 23 : 28, bad ? '#ff8a99' : C.ink); math(sp, cS + dx, ry + 52, 28, i === 4 ? C.good : C.ink);
    if (best > 0) chip('★ INTERVIEW PICK', cN + dx + tw(name, font(700, 30, F.disp)) + 18, ry + 12, best, { align: 'left', size: 16, fam: F.mono, bg: C.gold, fg: '#2a1a00', border: null, padX: 14 });
    X.restore();
  });
  X.restore();
  // little 3D captions for what the island is doing
  chip('memo: (city, flights left)', 520, 860, win(t, av('s30', 0.1), en('s30'), 0.4, 0.3) * 0, {});
}
const CODE = [
  'int findCheapestPrice(int n, vector<vector<int>>& flights,',
  '                      int src, int dst, int k) {',
  '    const int INF = 1e9;',
  '    vector<int> dist(n, INF);',
  '    dist[src] = 0;',
  '    for (int round = 0; round <= k; ++round) { // k+1 flights',
  '        vector<int> next = dist;          // read old, write new',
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
const KW = /\b(int|const|vector|for|auto|if|return)\b/g;
function codeLine(s, x, y, a) {
  const f = font(500, 21, F.mono); X.font = f; const cw = X.measureText('M').width;
  const ci = s.indexOf('//'); const code = ci >= 0 ? s.slice(0, ci) : s, com = ci >= 0 ? s.slice(ci) : '';
  // base text then overlay tokens by column position (monospace)
  text(code, x, y, f, '#e9e2ff', 'left', a);
  const over = (re, col) => { let m; re.lastIndex = 0; while ((m = re.exec(code))) text(m[0], x + m.index * cw, y, f, col, 'left', a); };
  over(KW, '#ff7ab6'); over(/\b\d+(e\d+)?\b/g, '#ffb86b'); over(/\b(dist|next)\b/g, '#7fd8ff'); over(/\b(INF)\b/g, '#c9a7ff');
  if (com) text(com, x + ci * cw, y, f, '#8fd19e', 'left', a);
}
function codePanel(t, scan) {
  const a = win(t, av('s34', 0.0), en('s42') + 0.3, 0.5, 0.5); if (a <= 0) return;
  const x = 1000, y = 112, w = 880, lh = 33, h = 70 + CODE.length * lh + 20, Y = y + (1 - easeOut(a)) * 30;
  panel(x, Y, w, h, a, { fill: 'rgba(16,10,34,0.86)' });
  X.save(); X.globalAlpha *= a;
  [C.bad, C.gold, C.good].forEach((c, i) => { X.beginPath(); X.arc(x + 30 + i * 22, Y + 30, 7, 0, Math.PI * 2); X.fillStyle = c; X.fill(); });
  text('solution.cpp', x + w / 2, Y + 37, font(600, 20, F.mono), C.mute, 'center');
  // which lines are lit
  const R = [];
  const add = (a0, a1, l0, l1) => R.push([a0, a1, l0, l1]);
  add(av('s34', 0.15), en('s34'), 3, 5); add(st('s35'), en('s35'), 6, 6); add(st('s36'), av('s36', 0.55), 7, 7); add(av('s36', 0.55), en('s36'), 13, 13);
  add(st('s37'), av('s37', 0.25), 8, 9); add(av('s37', 0.25), av('s37', 0.75), 10, 10); add(av('s37', 0.75), en('s37'), 11, 11); add(st('s38'), en('s38'), 15, 15);
  add(st('s39'), en('s39'), 4, 5);
  for (const id of ['s40', 's41']) { add(st(id), scan(id, 0) - 0.05, 6, 7); for (let i = 0; i < 5; i++) { const fire = (id === 's40' && i === 0) || (id === 's41' && (i === 1 || i === 3)); add(scan(id, i), scan(id, i) + 0.45, 10, 10); if (fire) add(scan(id, i) + 0.45, scan(id, i) + 0.85, 11, 11); } }
  add(st('s42'), en('s42'), 15, 15);
  for (const [a0, a1, l0, l1] of R) {
    const ha = win(t, a0, a1, 0.18, 0.18); if (ha <= 0) continue;
    X.save(); X.globalAlpha *= ha; const ly = Y + 62 + (l0 - 1) * lh; rr(x + 12, ly, w - 24, (l1 - l0 + 1) * lh + 4, 8); X.fillStyle = 'rgba(255,210,63,0.15)'; X.fill(); rr(x + 12, ly, 4, (l1 - l0 + 1) * lh + 4, 2); X.fillStyle = C.gold; X.fill(); X.restore();
  }
  CODE.forEach((l, i) => { text(String(i + 1).padStart(2), x + 26, Y + 88 + i * lh, font(500, 18, F.mono), C.faint); codeLine(l, x + 66, Y + 88 + i * lh, 1); });
  X.restore();
}
function dryRun(t, scan) {
  const a = win(t, av('s39', 0.0), en('s42') + 0.3, 0.45, 0.5); if (a <= 0) return;
  const x = 64, y = 664, w = 900, h = 250, Y = y + (1 - easeOut(a)) * 24;
  panel(x, Y, w, h, a, { fill: 'rgba(16,10,34,0.84)' });
  X.save(); X.globalAlpha *= a;
  const r1 = t >= st('s41');
  text(t >= st('s40') ? (r1 ? 'ROUND 1' : 'ROUND 0') : 'START', x + 30, Y + 44, font(700, 20, F.mono), C.gold);
  if (t >= st('s40')) text(r1 ? 'flights ≤ 2' : 'flights ≤ 1', x + 160, Y + 44, font(500, 20, F.ui), C.mute);
  cityHeads(x + 150, Y + 80, 1);
  // dist row
  let dist = ['0', INF, INF, INF], dsty = 'nnnn', dflash = [0, 0, 0, 0];
  if (r1) { dist = ['0', '100', INF, INF]; dflash = [0, p(t, st('s41'), 0.5), 0, 0]; }
  if (t >= st('s42')) { dist = ['0', '100', '200', '700']; dsty = 'nnnG'; dflash = [0, 0, p(t, st('s42'), 0.5), p(t, st('s42'), 0.5)]; }
  text('dist', x + 30, Y + 136, font(700, 28, F.mono), C.cool); cells(x + 150, Y + 100, dist, 1, { sty: dsty.split(''), flash: dflash });
  // next row
  let next = ['—', '—', '—', '—'], nsty = 'nnnn', nfl = [0, 0, 0, 0];
  if (t >= av('s40', 0.1)) { next = ['0', INF, INF, INF]; nfl = [0, 1, 2, 3].map(() => p(t, av('s40', 0.1), 0.4)); }
  if (t >= scan('s40', 0) + 0.35) { next[1] = '100'; nsty = 'nNnn'; nfl = [0, p(t, scan('s40', 0) + 0.35, 0.5), 0, 0]; }
  if (r1) { next = ['0', '100', INF, INF]; nsty = 'nnnn'; nfl = [0, 1, 2, 3].map(() => p(t, st('s41') + 0.2, 0.4)); }
  if (r1 && t >= scan('s41', 1) + 0.35) { next[2] = '200'; nsty = 'nnNn'; nfl = [0, 0, p(t, scan('s41', 1) + 0.35, 0.5), 0]; }
  if (r1 && t >= scan('s41', 3) + 0.35) { next[3] = '700'; nsty = 'nnNN'; nfl = [0, 0, 0, p(t, scan('s41', 3) + 0.35, 0.5)]; }
  if (t >= st('s42')) { next = ['0', '100', '200', '700']; nsty = 'nnnn'; nfl = [0, 0, 0, 0]; }
  text('next', x + 30, Y + 214, font(700, 28, F.mono), C.gold); cells(x + 150, Y + 178, next, 1, { sty: nsty.split(''), flash: nfl });
  // the check being made right now
  const LOG = {
    s40: [['0 → 1', 'dist[0] + 100 = 100 < ∞', 'update', C.good], ['1 → 2', 'dist[1] = ∞', 'skip', C.faint], ['2 → 0', 'dist[2] = ∞', 'skip', C.faint], ['1 → 3', 'dist[1] = ∞', 'skip', C.faint], ['2 → 3', 'dist[2] = ∞', 'skip', C.faint]],
    s41: [['0 → 1', '0 + 100 is not < 100', 'no change', C.faint], ['1 → 2', '100 + 100 = 200 < ∞', 'update', C.good], ['2 → 0', 'old dist[2] = ∞', 'skip', C.faint], ['1 → 3', '100 + 600 = 700 < ∞', 'update', C.good], ['2 → 3', 'old dist[2] = ∞', 'skip', C.bad]],
  };
  for (const id of ['s40', 's41']) for (let i = 0; i < 5; i++) {
    const t0 = scan(id, i), t1 = i < 4 ? scan(id, i + 1) : en(id) - 0.2, la = win(t, t0, t1, 0.15, 0.15); if (la <= 0) continue;
    const [e, why, res, col] = LOG[id][i], lx = x + 600;
    text('flight ' + (i + 1) + ' / 5', lx, Y + 92, font(600, 18, F.mono), C.faint, 'left', la);
    text(e, lx, Y + 134, font(700, 32, F.mono), C.ink, 'left', la);
    text(why, lx, Y + 172, font(500, 21, F.mono), C.mute, 'left', la);
    text(res, lx, Y + 214, font(700, 26, F.mono), col === C.faint ? 'rgba(255,247,234,0.55)' : col, 'left', la);
  }
  if (t >= st('s42')) text('dist[3] = 700', x + 600, Y + 150, font(700, 40, F.mono), C.gold, 'left', easeOut(p(t, av('s42', 0.45), 0.5)));
  X.restore();
}
function outro(t) {
  const a = p(t, av('s43', 0.0), 0.6); if (a <= 0) return;
  const k = d => easeOut(p(t, av('s43', 0.0) + d, 0.7));
  const w = 980, h = 300, x = W / 2 - w / 2, y = 150;
  panel(x, y + (1 - k(0)) * 30, w, h, a, { fill: 'rgba(22,13,46,0.82)', stroke: 'rgba(255,210,63,0.45)', lw: 2 });
  text('BELLMAN-FORD  ·  k + 1 ROUNDS', W / 2, y + 74, font(700, 24, F.mono), C.gold, 'center', k(0.1));
  math('O(k·E) time   ·   O(n) space', W / 2, y + 156, 50, C.ink, 'center', k(0.3), F.disp, 700);
  text('Think in flights.  Read old, write new.', W / 2, y + 236, font(600, 36, F.ui), C.mute, 'center', k(0.7));
}

export function drawHUD(ctx, t, scan) {
  X = ctx;
  intro(t); inputCard(t); routeCard(t); centerChips(t); questions(t); intuition(t); approaches(t);
  codePanel(t, scan); dryRun(t, scan); outro(t);
  chapterTag(t); chapterCard(t); captions(t);
}
