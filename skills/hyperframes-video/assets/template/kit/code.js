/* kit/code.js: a code panel: JetBrains Mono with ligatures off (so != <= ++ stay as typed), syntax colours from the
   palette, line numbers, chunked reveal and an active-line highlight that follows the narration.

   const P = KIT.code({x: 96, y: 170, w: 1240, code: CPP, title: 'solution.cpp', fs: 27})
   P.show(t)                         the window slides in (empty)
   P.reveal(t, 1, 5, 0.06)           lines 1..5 (1-based, inclusive) type in, staggered
   P.focus(t, 9) / P.focus(t, [9, 10])   the highlight bar moves there; other lines dim
   P.unfocus(t) / P.out(t)
   P.lineY(n) -> screen y of a line's centre (to draw arrows from code to the subject)
   The code on screen must be exactly the code that was compiled in the brief. */
(function () {
  'use strict';
  const K = window.KIT, tl = K.tl, tok = K.tok;
  const KW = new Set(['for', 'while', 'if', 'else', 'return', 'const', 'auto', 'break', 'continue', 'new', 'delete', 'class', 'struct', 'public', 'private', 'static', 'def', 'in', 'not', 'and', 'or', 'import', 'from', 'using', 'namespace', 'template', 'typename', 'true', 'false', 'nullptr', 'None', 'True', 'False', 'let', 'var', 'function', 'switch', 'case', 'do', 'lambda', 'yield']);
  const TY = new Set(['int', 'long', 'bool', 'void', 'char', 'double', 'float', 'string', 'vector', 'pair', 'map', 'set', 'unordered_map', 'unordered_set', 'queue', 'priority_queue', 'deque', 'array', 'size_t', 'list', 'dict', 'tuple', 'List', 'Map']);
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  K.highlight = function (line) {
    const out = [];
    const re = /(\/\/.*$|#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(\b\d+(?:\.\d+)?(?:e\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)(\s*\()?|(\s+)|(.)/g;
    let m;
    while ((m = re.exec(line))) {
      const [, cm, st, nu, id, call, sp, op] = m;
      if (cm) out.push(`<span class="tk-cm">${esc(cm)}</span>`);
      else if (st) out.push(`<span class="tk-st">${esc(st)}</span>`);
      else if (nu) out.push(`<span class="tk-nu">${nu}</span>`);
      else if (id) {
        const cls = KW.has(id) ? 'tk-kw' : TY.has(id) ? 'tk-ty' : call ? 'tk-fn' : '';
        out.push(cls ? `<span class="${cls}">${id}</span>` : id);
        if (call) out.push(esc(call));
      } else if (sp) out.push(sp);
      else out.push(`<span class="tk-op">${esc(op)}</span>`);
    }
    return out.join('');
  };

  K.code = function (o) {
    const fs = o.fs || 27, lh = Math.round(fs * (o.lh || 1.52)), cw = fs * tok.mono;
    const src = o.code.replace(/\s+$/, '').split('\n');
    const nw = String(src.length).length + 1, gutter = Math.round((nw + 1.5) * cw);
    const maxLen = Math.max(...src.map((s) => s.length));
    const w = o.w || Math.round(gutter + maxLen * cw + 48), top = 58 + 18, h = o.h || top + src.length * lh + 26;
    const x = o.x ?? 96, y = o.y ?? 170;
    const panel = K.el('div', 'panel code', o.parent || K.layer.hud, { left: x, top: y, width: w, height: h });
    K.el('div', 'bar', panel);
    ['#FF5F57', '#FEBC2E', '#28C840'].forEach((c, i) => K.el('div', 'dot', panel, { left: 28 + i * 24, background: c }));
    K.el('div', 'fname mono', panel, null, o.title || 'solution.cpp');
    const cursor = K.el('div', 'cursor', panel, { width: w - 20, height: lh, top, background: K.tone(o.tone || 'accent') + '24', borderLeft: `4px solid ${K.tone(o.tone || 'accent')}` });
    const rows = src.map((s, i) => K.el('div', 'ln mono', panel, { top: top + i * lh, height: lh, lineHeight: lh + 'px', fontSize: fs },
      `<span class="no" style="width:${gutter}px;padding-right:${Math.round(cw * 1.2)}px">${i + 1}</span>${K.highlight(s)}`));
    K.hidden([panel, ...rows]);
    const P = { el: panel, rows, x, y, w, h, lh, top };
    let focused = null;
    P.show = (t, d = 0.6) => K.show(panel, t, d, { x: -60 }, 'expo.out');
    P.out = (t, d = 0.45) => K.hide(panel, t, d, { x: -80 });
    P.reveal = (t, a = 1, b = src.length, stagger = 0.06) => {
      const els = rows.slice(a - 1, b);
      tl.fromTo(els, { opacity: 0, x: -18 }, { opacity: 1, x: 0, duration: 0.35, stagger, ease: 'power2.out', immediateRender: false }, t);
      return t + 0.35 + stagger * (els.length - 1);
    };
    P.focus = (t, n, d = 0.35) => {
      const [a, b] = Array.isArray(n) ? n : [n, n];
      const vars = { y: (a - 1) * lh, height: (b - a + 1) * lh, duration: d, ease: 'power3.inOut' };
      if (!focused) { tl.set(cursor, { y: (a - 1) * lh, height: (b - a + 1) * lh }, t); tl.to(cursor, { opacity: 1, duration: d }, t); }
      else tl.to(cursor, vars, t);
      rows.forEach((r, i) => tl.to(r, { opacity: i + 1 >= a && i + 1 <= b ? 1 : 0.42, duration: d }, t));
      focused = [a, b];
    };
    P.unfocus = (t, d = 0.35) => { tl.to(cursor, { opacity: 0, duration: d }, t); tl.to(rows, { opacity: 1, duration: d }, t); focused = null; };
    P.lineY = (n) => y + top + (n - 0.5) * lh;
    return P;
  };
})();
