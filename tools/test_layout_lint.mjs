// test_layout_lint.mjs: planted layout mistakes are found and good frames pass, with a stand-in for the kit (no browser).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const src = fs.readFileSync(path.join(ROOT, 'skills/handdrawn-js-video/scripts/layout_lint.js'), 'utf8').trim().replace(/;$/, '');
let failed = 0;

function lint(draw, { total = 12, lines = [], ok, fontSize } = {}) {
  const canvas = { width: 1920, height: 1080 };
  const ctx = { canvas, globalAlpha: 1, getTransform: () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }) };
  const g = globalThis;
  g.window = g; g.document = { querySelector: () => canvas }; g.CAPTURE_SELECTOR = '#c'; g.TOTAL = total; g.LAYOUT_OK = ok;
  g.S = { size: { body: 40, code: 32 } };
  g.measureText = (s, f, size) => String(s).length * size * 0.5;
  g.polySlice = (p) => p;
  g.drawText = g.drawMono = g.inkLine = g.blit = () => {};
  g.inkEllipse = (c, pts) => g.inkLine(c, pts); g.drawPlane = (c, pts) => g.inkLine(c, pts); g.cutout = () => {};
  if (fontSize) { g.S.fontSize = fontSize; const m = g.measureText; g.measureText = (s, f, size) => m(s, f, fontSize(f, size)); }   // (as the kit does)
  g.renderFrame = (t) => draw(ctx, t);
  return (0, eval)(src)({ step: 0.25, lines });
}
function expect(name, draw, rules, o) {
  const got = [...new Set(lint(draw, o).found.map((f) => f.rule))].sort().join(' ');
  if (got === rules) console.log(`  ok   ${name}`); else { failed++; console.log(`  FAIL ${name}: found "${got}", expected "${rules}"`); }
}
const fill = (c) => { blit(c, { ox: 0, oy: 0, w: 1500, h: 700 }, 210, 150); };   // a picture that uses the whole frame
const say = (c, s, x, y, o) => drawText(c, s, x, y, o);
const line = (c, pts, o) => inkLine(c, pts, o);

expect('a plain frame passes', (c) => { fill(c); say(c, 'eight prices', 900, 500); }, '');
for (const [x, y] of [[-60, 500], [1800, 500], [900, 10], [900, 1090]]) expect(`a text cut by the frame's edge at ${x},${y}`, (c) => { fill(c); say(c, 'eight prices', x, y, { size: 80 }); }, 'cut-off');
expect('a text that only flies past the edge', (c, t) => { fill(c); say(c, 'eight prices', 1800 - 2000 * t, 500); }, '');
for (const dy of [-200, -100, 100, 200]) expect(`a line through a label (slope ${dy})`, (c) => { fill(c); say(c, 'items 3-4', 900, 500); line(c, [[800, 490 - dy], [1180, 490 + dy]]); }, 'crossed');
expect('a line under a label', (c) => { fill(c); say(c, 'items 3-4', 900, 500); line(c, [[880, 510], [1100, 510]]); }, '');
expect('a line that ends beside a label', (c) => { fill(c); say(c, 'items 3-4', 900, 500); line(c, [[600, 300], [890, 490]]); }, '');
expect('a strike along the whole text', (c) => { fill(c); say(c, '400', 900, 500); line(c, [[880, 488], [1000, 488]]); }, '');
expect('a line hidden by the label\'s own card', (c) => { fill(c); line(c, [[800, 300], [1180, 700]]); blit(c, { ox: 0, oy: 0, w: 260, h: 80 }, 880, 450); say(c, 'items 3-4', 900, 500); }, '');
expect('a line drawn over a label on a card', (c) => { fill(c); blit(c, { ox: 0, oy: 0, w: 260, h: 80 }, 880, 450); say(c, 'items 3-4', 900, 500); line(c, [[800, 300], [1180, 700]]); }, 'crossed');
expect('a faint line, or one passing by for a moment', (c, t) => { fill(c); say(c, 'items 3-4', 900, 500); line(c, [[800, 300], [1180, 700]], { alpha: t === 3 ? 1 : 0.2 }); }, '');
expect('a crossed label with a reason', (c) => { fill(c); say(c, 'x', 900, 500, { size: 90 }); line(c, [[880, 420], [1010, 530]]); }, '', { ok: { x: 'crossed out on purpose' } });
expect('a blank reason does not count', (c) => { fill(c); say(c, 'xx', 900, 500, { size: 90 }); line(c, [[880, 420], [1010, 530]]); }, 'crossed', { ok: { xx: '.' } });
const low = (c) => blit(c, { ox: 0, oy: 0, w: 1500, h: 300 }, 210, 560), right = (c) => blit(c, { ox: 0, oy: 0, w: 700, h: 700 }, 1100, 150);
expect('an empty top half for 12 s', low, 'empty-half');
expect('an empty left half for 12 s', right, 'empty-half');
expect('an empty top half for 6 s', (c, t) => (t < 6 ? low(c) : fill(c)), '');
const L = [{ id: 'h6', voiceAt: 2, end: 8, punch: '4 boxes' }];
expect('the punchline is the largest text', (c, t) => { fill(c); say(c, 'a tree of sums', 500, 300, { size: 60 }); if (t > 3) say(c, '4 boxes, not 6 numbers', 600, 600, { size: 90 }); }, '', { lines: L });
expect('a larger text beside the punchline', (c, t) => { fill(c); say(c, 'a tree of sums', 500, 300, { size: 90 }); if (t > 3) say(c, '4 boxes, not 6 numbers', 600, 600, { size: 40 }); }, 'punchline', { lines: L });
expect('a punchline that lands after its line', (c, t) => { fill(c); if (t > 9) say(c, '4 boxes', 600, 600, { size: 90 }); }, 'punchline', { lines: L });
expect('a punchline that is never drawn (its caption does not count)', (c) => { fill(c); say(c, '4 boxes', 900, 1000); }, 'punchline', { lines: L });
// the kit's own helpers, as the kit draws them
const kit = (c, { a = 1, b = 0, c: cc = 0, d = 1, e = 0, f = 0 }) => ({ ...c, getTransform: () => ({ a, b, c: cc, d, e, f }) });
const tilt = (g) => ({ a: Math.cos(g), b: Math.sin(g), c: -Math.sin(g), d: Math.cos(g), e: 900, f: 500 });
expect('an edge beside a tilted label', (c) => { fill(c); say(kit(c, tilt(-0.7)), 'flight 1', 0, 0); line(c, [[930, 520], [1100, 377]]); }, '');
expect('a line through a tilted label', (c) => { fill(c); say(kit(c, tilt(-0.7)), 'flight 1', 0, 0); line(c, [[900, 380], [1010, 500]]); }, 'crossed');
const ring = (cx, cy, rx, ry) => Array.from({ length: 65 }, (_, i) => [cx + Math.cos(i / 10) * rx, cy + Math.sin(i / 10) * ry]);
expect('a ring round one word of a text', (c) => { fill(c); say(c, 'answer = 700', 900, 500); line(c, ring(1110, 488, 40, 26)); }, '');
expect('a ring through a word', (c) => { fill(c); say(c, 'answer = 700', 900, 500); line(c, ring(1060, 488, 50, 40)); }, 'crossed');
expect('a text not popped up yet', (c) => { fill(c); say(kit(c, { a: 0, d: 0, e: 900, f: 500 }), 'x', 0, 0); line(c, [[800, 400], [1000, 600]]); }, '');
expect('the corner label and nothing else on top', (c) => { low(c); blit(c, { ox: 0, oy: 0, w: 460, h: 132 }, 73, 76); }, 'empty-half');
expect('a punchline drawn on two lines', (c) => { fill(c); say(c, '4 boxes,', 600, 400, { size: 110 }); say(c, 'not 6 numbers', 600, 540, { size: 110 }); }, '', { lines: [{ ...L[0], punch: '4 boxes, not 6 numbers' }] });
expect('a punchline that is small on purpose', (c) => { fill(c); say(c, 'a tree', 500, 300, { size: 90 }); say(c, '4 boxes', 600, 600); }, '', { lines: L, ok: { '4 boxes': 'the tree is the point' } });
expect("the kit's ring round a word, brushing the word beside it", (c) => { fill(c); say(c, 'answer = 700', 900, 500); inkEllipse(c, ring(1105, 488, 58, 30)); }, '');
expect("the kit's ring round a drawing, through a label", (c) => { fill(c); say(c, 'answer', 900, 500); inkEllipse(c, ring(1000, 560, 80, 72)); }, 'crossed');
expect('a slanted strike()', (c) => { fill(c); say(c, 'items 3-4', 900, 500); line(c, [[880, 520], [1100, 450]], { strike: true }); }, '');
expect('the paper plane over a node', (c) => { fill(c); say(c, '0', 900, 500, { size: 90 }); drawPlane(c, [[850, 420], [1000, 530]]); }, '');
expect('a board that slides past the edge for 0.44 s', (c, t) => { fill(c); say(c, 'eight prices', t >= 2 && t < 2.44 ? -60 : 900, 500, { size: 80 }); }, '');
for (const [k, x, want] of [[1.2, 1600, ''], [1.2, 1650, 'cut-off'], [0.8, 1720, ''], [0.8, 1740, 'cut-off']]) expect(`a style that scales its letters by ${k}, at ${x}`, (c) => { fill(c); say(c, 'eight prices', x, 500, { size: 40 }); }, want, { fontSize: (f, s) => s * k });
expect('cut-outs drawn straight on the frame fill their half', (c) => { right(c); cutout(c, [[200, 200], [700, 200], [700, 800], [200, 800]]); }, '');
console.log(failed ? `${failed} failed` : 'all passed');
process.exit(failed ? 1 : 0);
