// tokens.js: the style in one place. Change colours and sizes here; style.css reads the same values as CSS variables
// (main.js copies them onto :root), and the kit draws with them.
export const W = 1920, H = 1080;
export const SAFE = 96;          // keep text this far from every edge
export const CAPTION_H = 180;    // bottom band reserved for captions
export const P = 1200;           // camera focal distance in px (bigger = flatter parallax)

export const C = {
  ink: '#F2EDE4',       // main text
  inkDim: '#A9A2C4',    // secondary text
  muted: '#6C658E',     // idle lines, grid
  panel: 'rgba(16,11,36,0.86)',
  panelEdge: 'rgba(255,255,255,0.13)',
  node: '#2A2152',      // idle node face
  nodeSide: '#151033',
  edge: '#8D86B5',      // idle edge
  accent: '#FF5B2E',    // signal orange: the thing being looked at
  good: '#7BE3B5',      // mint: valid, answer
  bad: '#FF4F6E',       // rose: illegal, wrong
  gold: '#FFD23F',      // comic yellow: labels, bursts
  cool: '#5CE1FF',      // cyan: secondary highlight, rim light
  violet: '#9B7BFF',
  skyTop: '#07061A',
  skyBottom: '#1C1140',
};

// sky moods for the Sky object (top, bottom, glow); key them per chapter for a warm-to-neon arc through the film
export const MOOD = {
  dusk: { top: '#0B0820', bottom: '#3A1740', glow: '#FF7A3D' },
  night: { top: '#06061A', bottom: '#191243', glow: '#7B5CFF' },
  neon: { top: '#070A1F', bottom: '#122A4A', glow: '#2EC5FF' },
  ember: { top: '#0E0614', bottom: '#3B0F24', glow: '#FF4F6E' },
  dawn: { top: '#0B0A22', bottom: '#2E2350', glow: '#FFD23F' },
};

export const FONT = {
  ui: '"Inter Var", "Inter", "DejaVu Sans", sans-serif',
  mono: '"JB Mono", "DejaVu Sans Mono", monospace',
  comic: '"Bangers", "Inter Var", Impact, sans-serif',
};

// sizes at 1080p (quality-bar.md): nothing under 26 px
export const SIZE = { headline: 104, title: 72, body: 44, caption: 40, code: 30, label: 30, small: 26 };
