// Style tokens: the one place for palette, type and layout constants. Change the look here, not in scenes.
// Recipe: "dark editorial" (references/quality-bar.md) with a comic accent: near-black stage with grain and
// warm/cool light, one signal accent for the thing being looked at, mint = valid/answer, rose = illegal/wrong.

export const C = {
  bg: '#0B0B0D', // stage
  bgLift: '#15171D', // centre of the stage gradient
  ink: '#F2EDE4', // main text
  muted: '#A8A297', // secondary text (7:1 on bg, about 6.5:1 on panels)
  faint: '#9A958B', // tertiary: line numbers, used entries (still >= 5:1 on panels; dimmer than muted, never invisible)
  line: 'rgba(242,237,228,0.10)',
  line2: 'rgba(242,237,228,0.20)',
  panel: 'rgba(24,25,31,0.94)',
  panelTop: 'rgba(36,37,45,0.96)',

  accent: '#FF5B2E', // signal orange: the thing being looked at
  accentText: '#FF8F6B', // the accent for small text on an accent-tinted fill (6:1 there; plain accent is 4.5:1)
  amber: '#FFB547', // numbers, prices (luminance 0.55)
  amberHi: '#FFD27A', // highlight outline and tint behind active text (luminance 0.69): the decoder's active entry
  mint: '#7BE3B5', // valid, answer
  rose: '#FF4F6E', // illegal, wrong, rejected
  cyan: '#5CC8FF', // cool accent: start, "old" values
  violet: '#B79BFF', // code keywords
  burst: '#FFD23F', // comic callout fill
};

export const FONT = {
  sans: '"Inter", "DejaVu Sans", sans-serif',
  serif: '"Instrument Serif", "DejaVu Serif", serif',
  mono: '"JetBrains Mono", "DejaVu Sans Mono", monospace',
  comic: '"Bangers", "Inter", sans-serif',
};

// Sizes at 1080p (quality bar: headline 72-96, body 40-48, captions 38-44, code 30-36, nothing under 26).
// `small` is the smallest size the kit draws (labels, chips, table headers, weight tags): 30 px on screen leaves
// room for a camera pull-back and the 4% tolerance of legibility.py above the 26 px floor. Lowercase-only words
// read smaller than their font size (x-height), so short labels are set in caps (Label) or at 32 px and up.
export const SIZE = {
  title: 128,
  headline: 84,
  body: 44,
  caption: 40,
  code: 30,
  label: 30,
  small: 30,
  min: 26,
};

// Layout: no text closer than 96 px to any edge. Top HUD row (chapter tag, progress): box from y 88, its text from
// y 100; caption band = the bottom 180 px, caption text bottom-anchored just above y 984 (96 px above the bottom edge).
// Keep subjects inside STAGE.
export const SAFE = {x: 96, top: 96, captionTop: 900, bottom: 984};
export const STAGE = {x0: 96, y0: 150, x1: 1824, y1: 880};

// Ligatures off for every glyph on screen ("!=" must never become a single glyph).
export const NO_LIGA = '"calt" 0, "liga" 0, "dlig" 0';

// Monospace metrics (JetBrains Mono advance = 0.6 em). Used to place tokens without measuring the DOM.
export const MONO_ADVANCE = 0.6;

export const SHADOW = {
  card: '0 30px 80px -24px rgba(0,0,0,0.85), 0 10px 24px -12px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.07)',
  lift: '0 18px 40px -16px rgba(0,0,0,0.8)',
};

export const glow = (color: string, r = 28, a = '66') => `0 0 ${r}px ${color}${a}`;
