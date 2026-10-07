// Code panel: monospace on an exact grid, ligatures off (no != -> ≠), syntax colours from the palette,
// chunked reveal and an active-line highlight that follows the narration.
//
//   const code = new CodePanel({code: CPP, x: -330, y: -40});
//   st.fg.add(code.root);
//   yield* code.in();
//   yield* code.reveal(0, 4);              // lines 0..4 slide in
//   yield* code.focus(9, 2);               // highlight lines 9-10, dim the rest
import {Circle, Node, Rect, Txt} from '@revideo/2d';
import {all, easeInOutCubic, easeOutCubic, sequence, ThreadGenerator, waitFor} from '@revideo/core';
import {C, F, S} from './theme';
import {measure} from './text';

export const CODE_COLORS = {
  kw: '#FF8A5C',      // keywords
  type: '#7CC4FF',    // types
  num: '#7BE3B5',     // numbers
  str: '#FFC94A',     // strings
  com: '#857F76',     // comments
  fn: '#FFD27A',      // function names
  punct: '#B3ACA0',   // operators and brackets
  id: C.ink,          // identifiers
};
const KW = new Set(['if', 'else', 'for', 'while', 'return', 'const', 'auto', 'break', 'continue', 'new', 'delete', 'class',
  'struct', 'public', 'private', 'static', 'def', 'in', 'not', 'and', 'or', 'lambda', 'None', 'True', 'False', 'let', 'var',
  'function', 'using', 'namespace', 'template', 'typename', 'this', 'nullptr', 'true', 'false', 'do', 'switch', 'case']);
const TYPES = new Set(['int', 'long', 'double', 'float', 'bool', 'char', 'void', 'string', 'vector', 'pair', 'map', 'set',
  'unordered_map', 'unordered_set', 'queue', 'priority_queue', 'deque', 'array', 'size_t', 'List', 'Dict', 'Integer']);

export interface Tok {t: string; c: string; col: number}
/** Split a line into coloured tokens on a column grid. */
export function tokenize(line: string): Tok[] {
  const out: Tok[] = [];
  let ci = line.indexOf('//');
  if (ci < 0 && /^\s*#(?!include|define)/.test(line)) ci = line.indexOf('#');
  const code = ci >= 0 ? line.slice(0, ci) : line;
  const re = /("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[A-Za-z_]\w*|\d+(?:\.\d+)?(?:e\d+)?|\s+|.)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(code))) {
    const t = m[1];
    if (!t.trim()) continue;
    const next = code.slice(m.index + t.length).trimStart()[0];
    const c = KW.has(t) ? CODE_COLORS.kw : TYPES.has(t) ? CODE_COLORS.type : /^\d/.test(t) ? CODE_COLORS.num
      : /^["']/.test(t) ? CODE_COLORS.str : /^[A-Za-z_]/.test(t) ? (next === '(' ? CODE_COLORS.fn : CODE_COLORS.id) : CODE_COLORS.punct;
    out.push({t, c, col: m.index});
  }
  if (ci >= 0) out.push({t: line.slice(ci), c: CODE_COLORS.com, col: ci});
  return out;
}

export class CodePanel {
  readonly root: Rect;
  readonly lines: Node[] = [];
  readonly hl: Rect;
  readonly hlBar: Rect;
  readonly src: string[];
  readonly lh: number;
  readonly top: number;
  readonly left: number;
  private shown = new Set<number>();

  constructor(o: {code: string | string[]; x?: number; y?: number; size?: number; title?: string; width?: number; lineHeight?: number}) {
    const size = o.size ?? S.code;
    this.src = Array.isArray(o.code) ? o.code : o.code.replace(/\n$/, '').split('\n');
    const cw = measure('M', size, F.mono, 500) + 0.01;
    this.lh = o.lineHeight ?? Math.round(size * 1.48);
    const gutter = cw * 3 + 26;
    const longest = Math.max(...this.src.map(s => s.length));
    const width = o.width ?? Math.ceil(gutter + longest * cw + 64);
    const bodyH = this.src.length * this.lh;
    const headH = 58;
    const height = bodyH + headH + 36;
    this.root = new Rect({
      x: o.x ?? 0, y: o.y ?? 0, width, height, radius: 20, fill: 'rgba(17,16,21,0.96)', stroke: C.line, lineWidth: 2,
      shadowColor: 'rgba(0,0,0,0.65)', shadowBlur: 60, shadowOffset: [0, 24], clip: true, opacity: 0,
    });
    // header: three dots and a file name
    const head = new Rect({y: -height / 2 + headH / 2, width, height: headH, fill: 'rgba(255,255,255,0.03)'});
    ['#FF5F57', '#FEBC2E', '#28C840'].forEach((c, i) => head.add(new Circle({size: 14, fill: c, x: -width / 2 + 30 + i * 24, opacity: 0.85})));
    head.add(new Txt({text: o.title ?? 'solution.cpp', fontFamily: F.mono, fontWeight: 600, fontSize: S.tiny, fill: C.muted,
      x: -width / 2 + 112, offset: [-1, 0], letterSpacing: 0.01}));
    this.root.add(head);
    this.top = -height / 2 + headH + 18 + this.lh / 2;
    this.left = -width / 2;
    this.hl = new Rect({x: 0, y: this.top, width: width - 4, height: this.lh, fill: C.accSoft, opacity: 0});
    this.hlBar = new Rect({x: -width / 2 + 4, y: this.top, width: 6, height: this.lh, fill: C.acc, opacity: 0,
      shadowColor: C.acc, shadowBlur: 14});
    this.root.add(this.hl);
    this.root.add(this.hlBar);
    this.src.forEach((s, i) => {
      const ln = new Node({y: this.top + i * this.lh, opacity: 0});
      ln.add(new Txt({text: String(i + 1), fontFamily: F.mono, fontWeight: 500, fontSize: size * 0.82, fill: C.dim,
        x: -width / 2 + gutter - 26, offset: [1, 0], letterSpacing: 0.01}));
      for (const tk of tokenize(s)) {
        ln.add(new Txt({text: tk.t, fontFamily: F.mono, fontWeight: 500, fontSize: size, fill: tk.c, offset: [-1, 0],
          x: -width / 2 + gutter + tk.col * cw, letterSpacing: 0.01}));
      }
      this.root.add(ln);
      this.lines.push(ln);
    });
  }

  *in(d = 0.5): ThreadGenerator {
    const y = this.root.y();
    this.root.y(y + 30);
    yield* all(this.root.opacity(1, d), this.root.y(y, d, easeOutCubic));
  }
  *out(d = 0.3): ThreadGenerator {
    yield* this.root.opacity(0, d);
  }
  /** Reveal lines from..to (inclusive), staggered. */
  *reveal(from: number, to: number, stagger = 0.06): ThreadGenerator {
    const idx = [...Array(to - from + 1).keys()].map(i => i + from);
    idx.forEach(i => this.shown.add(i));
    yield* sequence(stagger, ...idx.map(i => {
      const ln = this.lines[i];
      return all(ln.opacity(1, 0.3), (function* () { ln.x(-18); yield* ln.x(0, 0.4, easeOutCubic); })());
    }));
  }
  revealAll() {
    this.lines.forEach((l, i) => { l.opacity(1); this.shown.add(i); });
  }
  /** Highlight lines i..i+n-1; dim the other revealed lines. */
  *focus(i: number, n = 1, d = 0.35): ThreadGenerator {
    const y = this.top + (i + (n - 1) / 2) * this.lh, h = n * this.lh;
    if (this.hl.opacity() < 0.01) { this.hl.y(y).height(h); this.hlBar.y(y).height(h); }
    yield* all(
      this.hl.y(y, d, easeInOutCubic), this.hl.height(h, d, easeInOutCubic), this.hl.opacity(1, d),
      this.hlBar.y(y, d, easeInOutCubic), this.hlBar.height(h, d, easeInOutCubic), this.hlBar.opacity(1, d),
      ...this.lines.map((l, j) => this.shown.has(j) ? l.opacity(j >= i && j < i + n ? 1 : 0.38, d) : waitFor(0)),
    );
  }
  *unfocus(d = 0.35): ThreadGenerator {
    yield* all(this.hl.opacity(0, d), this.hlBar.opacity(0, d),
      ...this.lines.map((l, j) => this.shown.has(j) ? l.opacity(1, d) : waitFor(0)));
  }
  /** Local y of line i (for annotations next to the panel). */
  lineY(i: number) {
    return this.root.y() + this.top + i * this.lh;
  }
}
