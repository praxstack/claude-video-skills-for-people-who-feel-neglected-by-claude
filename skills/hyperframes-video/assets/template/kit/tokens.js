/* kit/tokens.js: the ONE place for the film's look: palette, chapter lights, fonts, sizes, layout bands.
   Change the style here (from the brief's Style section); kit.css reads every colour as a CSS variable (--accent,
   --good, ...) and the JS kit reads KIT.tok, so nothing else needs editing to restyle a film. */
window.KIT = window.KIT || {};
KIT.tok = {
  color: {
    bg: '#0B0B0D',      // near-black base
    bg2: '#17151F',     // gradient partner (a hint of blue-violet)
    panel: '#16151B',   // cards, code, tables
    panel2: '#201E27',
    line: '#2E2B36',    // hairlines, idle edges
    line2: '#46424F',
    ink: '#F2EDE4',     // text
    mute: '#B8B2A7',    // secondary text: 8.2:1 on panels, so it stays above 4.5:1 inside a stepped-back (0.8) group
    dim: '#9C968B',     // the dimmest text colour (never stepped back further): 5.9:1 on panels, 6.7:1 on the background
    accent: '#FF5B2E',  // signal orange: the thing being looked at
    accentText: '#FF7F55', // the same orange for TEXT on the chapter light (accent is 4.25:1 on the outro green): 5.27:1 measured
    good: '#7BE3B5',    // mint: valid / the answer
    bad: '#FF4F6E',     // rose: illegal / wrong
    cool: '#6FA8FF',    // cool rim light, secondary highlight
    gold: '#FFC857',    // comic bursts, emphasis in captions
    violet: '#A98BFF',
  },
  // Key light per chapter index (0 intro, 1 problem, 2 brute, 3 intuition, 4 approaches, 5 code): warm to neon,
  // the way the reference film's light moves through a day. Extra chapters reuse the list cyclically.
  light: ['#FF6A2E', '#FF8A3D', '#FF3F7F', '#3F8CFF', '#8C6BFF', '#2FD39A'],
  rim: ['#3F8CFF', '#5A7DFF', '#7B5CFF', '#24C6C8', '#FF5BA8', '#FF8A3D'],
  font: {
    display: '"Inter Display", "InterLocal", "Inter", "DejaVu Sans", sans-serif',
    body: '"InterLocal", "Inter", "DejaVu Sans", sans-serif',
    mono: '"JBM", "DejaVu Sans Mono", monospace',
    comic: '"Bangers", "Inter Display", "InterLocal", sans-serif',
  },
  // px at 1080p. Nothing under 26 (quality-bar.md): labels and chips are 30, code 30 to 36.
  // world: the smallest on-screen size of text that lives in the world layer (weight chips, node tags, values).
  // Those labels counter-scale when the camera zooms out (camera.js writes --inv = 1/zoom on #world), so a wide
  // shot shrinks the graph but never its numbers.
  size: { title: 116, headline: 84, body: 44, caption: 40, code: 30, label: 30, chip: 30, world: 32, node: 30 },
  // Stepped-back state for context that is not the focus (ladder rungs, code lines): visibly dimmer, still 4.5:1.
  // Focus is shown with colour, a border or a highlight bar, never by fading text toward invisible.
  dimOpacity: 0.8,
  safe: 96,          // keep text this far from every edge
  captionBottom: 84, // caption baseline band (bottom 180 px is reserved for captions)
  mono: 0.6,         // JetBrains Mono advance width in em (layout math for code, decoder, chips)
};
(function () {
  const r = document.documentElement.style;
  for (const [k, v] of Object.entries(KIT.tok.color)) r.setProperty('--' + k, v);
  for (const [k, v] of Object.entries(KIT.tok.font)) r.setProperty('--f-' + k, v);
  for (const [k, v] of Object.entries(KIT.tok.size)) r.setProperty('--s-' + k, v + 'px');
})();
