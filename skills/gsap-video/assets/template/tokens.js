// tokens.js: the ONE place for palette, type, sizes and chapter lighting. Change the look here, not in the kit.
// Every colour is also published as a CSS variable (--bg, --ink, --accent, ...) for styles.css.
// Default recipe: "Dark editorial" from references/quality-bar.md (near-black, warm accent, mint/rose for
// right/wrong, Inter Display headlines, JetBrains Mono for code and numbers, comic bursts in Bangers).
window.TOKENS = {
  color: {
    bg: '#0B0B0D',        // background base
    bg2: '#15151B',       // raised surfaces (nodes, cells)
    panel: '#111116',     // cards and panels
    line: 'rgba(242,237,228,0.16)',
    ink: '#F2EDE4',       // text
    dim: 'rgba(242,237,228,0.62)',
    faint: 'rgba(242,237,228,0.30)',
    accent: '#FF5B2E',    // the thing being looked at
    mint: '#7BE3B5',      // valid / answer
    rose: '#FF4F6E',      // illegal / wrong
    amber: '#FFC24B',     // numbers, comic bursts
    cyan: '#5CC8FF',      // secondary, cool rim light
    violet: '#A88BFF',
    black: '#0B0B0D',
  },
  font: {
    display: "'Inter', system-ui, sans-serif",     // Inter 4 variable: opsz 32 = Inter Display at headline sizes
    ui: "'Inter', system-ui, sans-serif",
    mono: "'JetBrains Mono', 'Inter', monospace",  // ligatures are switched off in styles.css (.mono)
    comic: "'Bangers', 'Inter', sans-serif",
  },
  size: { headline: 112, title: 72, body: 44, caption: 40, code: 30, label: 30, small: 28 },   // 1080p px; nothing on screen under 26 (aim for 28+: world text shrinks with the camera)
  safe: 96,           // keep text this far from every edge
  captionBand: 180,   // bottom band reserved for captions; the subject stays above it
  // Light per chapter (index = chapter number): a warm key light top-left and a rim light bottom-right.
  // Changing hue per chapter gives the film the day-to-night variety of the reference films.
  moods: [
    { key: '#FF8A3D', rim: '#FF4F6E', glow: 0.46 },   // 0 intro: sunrise
    { key: '#FF7A3D', rim: '#3FA9FF', glow: 0.40 },   // 1 problem: warm + cool
    { key: '#FF4F6E', rim: '#7A5CFF', glow: 0.42 },   // 2 brute force: hot
    { key: '#8F6BFF', rim: '#33D1FF', glow: 0.42 },   // 3 intuition: neon dusk
    { key: '#FFB547', rim: '#2EC4A6', glow: 0.40 },   // 4 approaches: gold
    { key: '#3FD9A0', rim: '#3F7BFF', glow: 0.40 },   // 5 code + dry run: terminal
    { key: '#FF8A3D', rim: '#A88BFF', glow: 0.42 },   // 6+ (extra chapters wrap around)
  ],
};
(function publish() {
  const s = document.documentElement.style;
  for (const [k, v] of Object.entries(window.TOKENS.color)) s.setProperty(`--${k}`, v);
  for (const [k, v] of Object.entries(window.TOKENS.font)) s.setProperty(`--font-${k}`, v);
})();
