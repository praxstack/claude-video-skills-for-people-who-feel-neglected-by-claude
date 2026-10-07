// Style tokens: the one place for palette, type and sizes. Change the look here, not in the scenes.
// Recipe: "dark editorial" (references/quality-bar.md). Warm near-black with grain and a light pool,
// one warm accent for "the thing being looked at", mint for valid/answer, rose for illegal/wrong.

export const C = {
  bg: '#0B0B0D',        // page
  bgWarm: '#1A1511',    // centre of the light pool
  panel: '#15141A',     // cards, nodes, cells
  panelHi: '#1E1C22',   // raised panel / gradient top
  ink: '#F2EDE4',       // primary text
  muted: '#9A948A',     // secondary text (>= 4.5:1 on bg)
  dim: '#4A463F',       // tertiary lines, idle strokes
  line: '#2C2A27',      // hairlines, card borders
  edge: '#6B665E',      // idle graph edges
  acc: '#FF5B2E',       // signal orange: the thing being looked at
  accSoft: 'rgba(255,91,46,0.16)',
  mint: '#7BE3B5',      // valid / answer
  rose: '#FF4F6E',      // illegal / wrong
  gold: '#FFC94A',      // comic bursts, stars
  sky: '#7CC4FF',       // a cool second accent (sparingly: think timers, "old" values)
  shadow: 'rgba(0,0,0,0.55)',
};

// Fonts are loaded locally in project.ts (@fontsource) and awaited before the first frame.
// Display falls back to Inter where the system has no Inter Display (laptops).
export const F = {
  display: '"Inter Display", "Inter", sans-serif',
  text: '"Inter", sans-serif',
  mono: '"JetBrains Mono", monospace',
  comic: '"Bangers", "Inter Display", sans-serif',
};

// Sizes at 1080p (quality-bar.md): nothing under 26 px.
export const S = {
  hero: 132,       // title card headline
  h1: 96,          // chapter card title
  h2: 64,          // big statements ("k = 1", "700.")
  h3: 52,          // question text
  body: 40,        // labels on the subject
  caption: 40,     // caption band
  code: 30,        // code panel
  small: 28,       // tags, weights, indices
  tiny: 26,        // HUD, kickers (minimum)
};

// Layout: everything is designed in a 1920x1080 space centred on (0, 0).
export const W = 1920;
export const H = 1080;
export const SAFE = 96;                 // keep text this far from every edge
export const CAPTION_BAND = 180;        // bottom band reserved for captions
export const STAGE_BOTTOM = H / 2 - CAPTION_BAND - 16;  // lowest y the subject may use (= 344)
export const STAGE_TOP = -H / 2 + SAFE + 40;            // below the HUD (= -404)

// Motion defaults (seconds).
export const T = {
  enter: 0.5,
  exit: 0.3,
  stagger: 0.08,
  hold: 1.0,
};
