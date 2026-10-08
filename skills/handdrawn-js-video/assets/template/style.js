// style.js: every colour, font, size and texture setting in one place.
// Pick the look with STYLE_NAME. Scenes never hard-code colours: they use S.* (and S.node[i] for the subject).
//   'paper'     warm paper cut-outs with torn white edges and drop shadows, hand lettering   (default)
//   'chalk'     slate chalkboard, chalk strokes drawn on, no shadows
//   'blueprint' deep blue drafting paper with a grid, white line work
// A preview can override it with index.html?style=chalk (the render always uses STYLE_NAME).
'use strict';
const STYLE_NAME = 'paper';

const FONT = { hand: 'Patrick Hand', brush: 'Caveat Brush', mono: 'JetBrains Mono' };

const THEMES = {
  paper: {
    kind: 'paper',
    // backdrop
    bg: '#F0E0C1', bgDeep: '#E2C99D', bgLight: '#FCF4E3', fiber: 'rgba(140,100,50,.045)', fiberLight: 'rgba(255,252,240,.16)',
    vignette: 'rgba(90,55,20,.28)', grain: 0.45, deepBlob: 0.6,   // deepBlob scales the dark mottling (text sits on it)
    // ink and cards (inkFaint is for lines and rings only, never text: it is under 3:1; inkSoft is the darkest secondary
    // ink that still reaches 4.5:1 measured on the darkest paper under a label, so it is nearly the ink itself)
    ink: '#24284A', inkSoft: '#292A3A', inkFaint: 'rgba(36,40,74,.32)',
    card: '#FCF8EE', cardEdge: '#FFFFFF', cardInk: '#24284A', rule: '#C3D3EC', margin: '#EBA8A4',
    sticky: '#F7D774', kraft: '#D6B98A', tape: 'rgba(240,205,120,.80)',
    shadow: 'rgba(70,45,20,.34)', shadowBlur: 16, shadowY: 9, shadowX: 4, tornEdge: 5,
    // meaning colours
    accent: '#E2603F', cool: '#1F9A86', gold: '#F0B23A', lilac: '#8A6BD0', sky: '#4F86D9',
    good: '#2F9A58', bad: '#D63D35', hl: 'rgba(255,208,70,.55)', glow: 'rgba(255,196,80,.55)',
    // text in a meaning colour is drawn in its deep shade (drawText swaps it in). Every shade reaches 4.5:1 measured by
    // legibility.py on the darkest paper a label sits on (the mottled tan under the vignette, about #C0B298); shapes
    // (trails, rings, fills) keep the bright colour
    txt: { accent: '#501A0C', cool: '#0A312B', gold: '#3A2805', lilac: '#331F5E', sky: '#122B53', good: '#0F321D', bad: '#541511' },
    node: ['#E2725B', '#2FA58F', '#F2B544', '#8E6FD1', '#4F86D9', '#E58FB0', '#7DBA5A', '#C9824A'],
    nodeInk: ['#24284A', '#24284A', '#24284A', '#24284A', '#24284A', '#24284A', '#24284A', '#24284A'],  // 3.6-7.8:1 on the discs
    burst: ['#E2503A', '#FFD34D'],
    // code colours: every one is at least 8:1 on the card (thin 32 px mono strokes measure well under their colour's
    // ratio); codeDim is the one colour of de-emphasised lines, the focused lines keep these colours and turn bold
    syntax: { kw: '#1C4592', type: '#7E2D1A', num: '#0B513C', str: '#633288', com: '#45475D', fn: '#723C0C', txt: '#24284A' },
    codeDim: '#45475D',
    // line work
    stroke: { w: 3.6, rough: 1.5, passes: 2, chalk: false },
    boilFps: 10, boilAmp: 1.0, jitter: 0.55,   // line boil changes 10x a second; cut-outs jitter like stop motion
    grainBoil: false,                          // true: grain flickers with the boil (livelier, ~1.5x bigger MP4)
    mascot: true,
  },
  chalk: {
    kind: 'chalk',
    bg: '#25312D', bgDeep: '#1B2421', bgLight: '#33423C', fiber: 'rgba(230,240,230,.035)', fiberLight: 'rgba(230,240,230,.05)',
    vignette: 'rgba(5,10,8,.55)', grain: 0.45,
    ink: '#F3F1E7', inkSoft: '#BFC6BC', inkFaint: 'rgba(243,241,231,.30)',
    card: '#2E3B36', cardEdge: '#F3F1E7', cardInk: '#F3F1E7', rule: 'rgba(243,241,231,.10)', margin: 'rgba(240,140,130,.35)',
    sticky: '#3A4A44', kraft: '#2E3B36', tape: 'rgba(243,241,231,.0)',
    shadow: 'rgba(0,0,0,0)', shadowBlur: 0, shadowY: 0, shadowX: 0, tornEdge: 0,
    accent: '#FF9C7A', cool: '#7FE0C8', gold: '#FFE08A', lilac: '#C9B2FF', sky: '#9CC8FF',
    good: '#9BE39B', bad: '#FF8A80', hl: 'rgba(255,224,138,.22)', glow: 'rgba(255,240,180,.35)',
    node: ['#FF9C7A', '#7FE0C8', '#FFE08A', '#C9B2FF', '#9CC8FF', '#FFB3D1', '#B9E58C', '#E8B98A'],
    nodeInk: ['#25312D', '#25312D', '#25312D', '#25312D', '#25312D', '#25312D', '#25312D', '#25312D'],
    burst: ['#FF9C7A', '#FFE08A'],
    syntax: { kw: '#9CC8FF', type: '#FF9C7A', num: '#B9E58C', str: '#FFB3D1', com: '#A9B4AD', fn: '#FFE08A', txt: '#F3F1E7' },
    codeDim: '#AEB7AE',
    stroke: { w: 3.8, rough: 1.7, passes: 2, chalk: true },
    boilFps: 8, boilAmp: 1.1, jitter: 0,
    mascot: false,
  },
  blueprint: {
    kind: 'blueprint',
    bg: '#14457E', bgDeep: '#0E3463', bgLight: '#1D5596', fiber: 'rgba(255,255,255,.035)', fiberLight: 'rgba(255,255,255,.04)',
    vignette: 'rgba(3,15,40,.55)', grain: 0.4,
    ink: '#EAF3FF', inkSoft: '#A9C6EA', inkFaint: 'rgba(234,243,255,.32)',
    card: '#1A4F8E', cardEdge: '#EAF3FF', cardInk: '#EAF3FF', rule: 'rgba(234,243,255,.10)', margin: 'rgba(255,170,150,.35)',
    sticky: '#1F5A9C', kraft: '#1A4F8E', tape: 'rgba(0,0,0,0)',
    shadow: 'rgba(0,0,0,0)', shadowBlur: 0, shadowY: 0, shadowX: 0, tornEdge: 0,
    accent: '#FFB38A', cool: '#7FF0E0', gold: '#FFE27A', lilac: '#D2C0FF', sky: '#BFE0FF',
    good: '#A6F0A6', bad: '#FF9A8A', hl: 'rgba(255,226,122,.20)', glow: 'rgba(200,230,255,.35)',
    node: ['#FFB38A', '#7FF0E0', '#FFE27A', '#D2C0FF', '#BFE0FF', '#FFC2DA', '#C4F09A', '#F0C79A'],
    nodeInk: ['#14457E', '#14457E', '#14457E', '#14457E', '#14457E', '#14457E', '#14457E', '#14457E'],
    burst: ['#FFB38A', '#FFE27A'],
    syntax: { kw: '#BFE0FF', type: '#FFB38A', num: '#C4F09A', str: '#FFC2DA', com: '#A9C6EA', fn: '#FFE27A', txt: '#EAF3FF' },
    codeDim: '#A9C6EA',
    stroke: { w: 2.6, rough: 1.1, passes: 2, chalk: false },
    boilFps: 12, boilAmp: 0.8, jitter: 0,
    mascot: false,
  },
};

// Type sizes at 1080p (quality bar: headline 72-96, body 40-48, captions 38-44, code 30-36, nothing under 26).
// legibility.py measures the tallest glyph standing on the baseline, so a hand-lettered word made only of short
// letters ("new", "src") measures about 0.66 of its font size, and a Caveat Brush word about 0.6: keep text on the
// open paper at `label` or more, and small sizes (`small`, `tag`) for tags and cards with dark ink only.
// `tagMin`/`markMin` are the smallest scale a weight tag or a node mark may shrink to with the graph.
const SIZE = { title: 118, headline: 84, chapter: 88, chapterCorner: 0.56, body: 44, label: 40, small: 34, caption: 42, code: 32, table: 46,
  tag: 34, tagMin: 0.94, mark: 44, markMin: 1, chip: 34, head: 32, rowLabel: 36 };

const S = (() => {
  let name = STYLE_NAME;
  try { const q = new URLSearchParams(location.search).get('style'); if (q && THEMES[q] && !/render/.test(location.search)) name = q; } catch (e) { /* no location */ }
  const th = THEMES[name], txtOf = {};
  for (const [k, v] of Object.entries(th.txt || {})) if (th[k]) txtOf[th[k]] = v; // bright colour -> its text shade
  return Object.assign({ name, font: FONT, size: SIZE, txtOf, codeDim: th.inkSoft }, th);
})();
