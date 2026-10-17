import {makeProject} from '@revideo/core';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/500.css';
import '@fontsource/jetbrains-mono/600.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource/space-grotesk/500.css';
import '@fontsource/space-grotesk/700.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';
import './fonts/inter-display.css';
import './fonts/inter-symbols.css';
import './fonts/mono-symbols.css';
import main from './scenes/main?scene';

// Make sure every face is loaded before the first frame is measured or drawn.
await Promise.all([
  ...['400', '500', '600', '700'].map(w => document.fonts.load(`${w} 40px "JetBrains Mono"`, '0∞→✕✓·')),
  ...['500', '700'].map(w => document.fonts.load(`${w} 40px "Space Grotesk"`)),
  ...['500', '600', '700'].map(w => document.fonts.load(`${w} 40px "Inter"`)),
  document.fonts.load('700 40px "Inter Display"'),
  document.fonts.load('400 40px "LC787 symbols"', '✓✕'),
]);

export default makeProject({
  scenes: [main],
  settings: {shared: {size: {x: 1920, y: 1080}, background: '#0B0B0D'}, rendering: {fps: 30}},
});
