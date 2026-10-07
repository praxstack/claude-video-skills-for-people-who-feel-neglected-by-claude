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
    vignette: 'rgba(90,55,20,.40)', grain: 0.45,
    // ink and cards
    ink: '#24284A', inkSoft: '#5D5F7C', inkFaint: 'rgba(36,40,74,.32)',
    card: '#FCF8EE', cardEdge: '#FFFFFF', cardInk: '#24284A', rule: '#C3D3EC', margin: '#EBA8A4',
    sticky: '#F7D774', kraft: '#D6B98A', tape: 'rgba(240,205,120,.80)',
    shadow: 'rgba(70,45,20,.34)', shadowBlur: 16, shadowY: 9, shadowX: 4, tornEdge: 5,
    // meaning colours
    accent: '#E2603F', cool: '#1F9A86', gold: '#F0B23A', lilac: '#8A6BD0', sky: '#4F86D9',
    good: '#2F9A58', bad: '#D63D35', hl: 'rgba(255,208,70,.55)', glow: 'rgba(255,196,80,.55)',
    node: ['#E2725B', '#2FA58F', '#F2B544', '#8E6FD1', '#4F86D9', '#E58FB0', '#7DBA5A', '#C9824A'],
    nodeInk: ['#FFF8EC', '#FFF8EC', '#24284A', '#FFF8EC', '#FFF8EC', '#24284A', '#24284A', '#FFF8EC'],
    burst: ['#E2503A', '#FFD34D'],
    syntax: { kw: '#2456B3', type: '#C2503A', num: '#1E8A6A', str: '#8E4FB0', com: '#7C7E98', fn: '#B5651D', txt: '#24284A' },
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
    syntax: { kw: '#9CC8FF', type: '#FF9C7A', num: '#B9E58C', str: '#FFB3D1', com: '#8E9A93', fn: '#FFE08A', txt: '#F3F1E7' },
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
    syntax: { kw: '#BFE0FF', type: '#FFB38A', num: '#C4F09A', str: '#FFC2DA', com: '#8FB0D8', fn: '#FFE27A', txt: '#EAF3FF' },
    stroke: { w: 2.6, rough: 1.1, passes: 2, chalk: false },
    boilFps: 12, boilAmp: 0.8, jitter: 0,
    mascot: false,
  },
};

// Type sizes at 1080p (quality bar: headline 72-96, body 40-48, captions 38-44, code 30-36, nothing under 26).
const SIZE = { title: 118, headline: 84, chapter: 88, body: 44, label: 36, small: 30, caption: 42, code: 30, table: 46 };

const S = (() => {
  let name = STYLE_NAME;
  try { const q = new URLSearchParams(location.search).get('style'); if (q && THEMES[q] && !/render/.test(location.search)) name = q; } catch (e) { /* no location */ }
  return Object.assign({ name, font: FONT, size: SIZE }, THEMES[name]);
})();
