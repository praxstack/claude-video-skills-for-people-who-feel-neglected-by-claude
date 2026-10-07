// Style tokens: the one place for palette, type and layout constants. Change the look here, not in scenes.
// Recipe: "dark editorial" (references/quality-bar.md) with a comic accent: near-black stage with grain and
// warm/cool light, one signal accent for the thing being looked at, mint = valid/answer, rose = illegal/wrong.

export const C = {
  bg: '#0B0B0D', // stage
  bgLift: '#15171D', // centre of the stage gradient
  ink: '#F2EDE4', // main text
  muted: '#A8A297', // secondary text (contrast >= 4.5:1 on bg)
  faint: '#6B665E', // tertiary, line numbers
  line: 'rgba(242,237,228,0.10)',
  line2: 'rgba(242,237,228,0.20)',
  panel: 'rgba(24,25,31,0.94)',
  panelTop: 'rgba(36,37,45,0.96)',

  accent: '#FF5B2E', // signal orange: the thing being looked at
  amber: '#FFB547', // numbers, prices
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
export const SIZE = {
  title: 128,
  headline: 84,
  body: 44,
  caption: 40,
  code: 30,
  label: 26,
  min: 26,
};

// Layout: 96 px side margins, top HUD row, caption band = bottom 180 px. Keep subjects inside STAGE.
export const SAFE = {x: 96, top: 72, captionTop: 900};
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
