// style.js: every colour, font and size the film uses, in one place. Change the look here, not in scenes.
// Recipe: "toy diorama 3D" (references/quality-bar.md): rounded toy blocks on a desk at dusk, warm key light,
// cool rim light, soft shadows, glow (bloom) only on the active elements, comic bursts in screen space.

export const C = {
  // world
  sky: ['#120c30', '#33226a', '#7a3a78', '#ff8a5c', '#1a1036'], // zenith, upper, near horizon, warm band, below
  fog: '#24194d',
  desk: '#b97c50',       // warm wooden desk
  deskEdge: '#7d4a2e',
  board: '#2d3366',      // the game board the subject sits on
  boardRim: '#f1dcc0',
  grid: '#3b4384',
  island: '#efd6a8',     // sand disc under each node
  tree: '#4cb87e',
  key: '#ffd9ae',        // warm key light
  rim: '#7fb2ff',        // cool rim light
  skyFill: '#8f86ff', groundFill: '#ff9f7a',
  // subject
  node: ['#2fd6b5', '#ffc94d', '#ff6f9f', '#8c8cff', '#5ad1ff', '#ff9a4d', '#b8e05a', '#e58cff'],
  edge: '#fff1dc',       // idle edge (no glow)
  token: '#ff8a3d',      // the mascot
  // meaning (shared by 3D glows and the overlay)
  hot: '#ff5b2e',        // the thing being looked at right now
  good: '#7be3b5',       // valid / the answer
  bad: '#ff4f6e',        // illegal / wrong
  cool: '#7fd8ff',       // ghosts, exploration, "old" values
  gold: '#ffd23f',       // tags, highlights
  dim: '#5d5a86',
  // overlay
  // text on panels: ink about 15:1; soft (secondary) and faint (punctuation, line numbers, empty cells) stay at
  // least 6:1 on a panel even over the brightest toy behind it (quality bar: 4.5:1 minimum)
  ink: '#fff7ea',
  inkSoft: 'rgba(255,247,234,0.80)',
  inkFaint: 'rgba(255,247,234,0.64)',
  comment: '#b8aed6',    // code comments: dimmer than code, still about 7:1 on the code panel
  panel: 'rgba(18,12,40,0.86)',
  panelLine: 'rgba(255,255,255,0.14)',
  outline: '#1a1030',
};

// glow strength per meaning: values above ~1 bloom (final quality); 1 or less never bloom
export const GLOW = { idle: 0.85, hot: 2.6, good: 2.3, bad: 2.3, cool: 1.9, gold: 2.4, dim: 0.45 };

export const FONT = {
  ui: '"Inter Film", Inter, "DejaVu Sans", sans-serif',         // captions, body, labels
  mono: '"JetBrains Mono NL", "DejaVu Sans Mono", monospace',    // code and numbers (no ligatures: != stays !=)
  comic: '"Bangers", "Inter Film", sans-serif',                  // titles, bursts, chapter tags
};

// sizes in px on the 1920x1080 stage (the overlay is scaled to the real viewport); film.css holds the values
// each panel uses. Quality bar: body 40-48, captions 38-44, code 30-36, nothing under 26; in this kit the
// smallest text (weight tags, table headers, file name, tree notes) is 30-32 px.
export const SIZE = {
  W: 1920, H: 1080, safe: 96,
  title: 132, chapter: 120, headline: 64, body: 44, caption: 40, code: 30, label: 34, small: 30,
  captionBand: 180,
};
