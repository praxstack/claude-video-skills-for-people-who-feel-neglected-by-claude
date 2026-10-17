import {makeProject} from '@motion-canvas/core';
import '@fontsource/space-grotesk/500.css';
import '@fontsource/space-grotesk/700.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/600.css';
import './fonts/inter-symbols.css';
import './fonts/mono-symbols.css';

import main from './scenes/main?scene';
import audio from './narration.wav';

await Promise.all([
  document.fonts.load('500 40px "Space Grotesk"'),
  document.fonts.load('700 40px "Space Grotesk"'),
  document.fonts.load('400 40px "JetBrains Mono"'),
  document.fonts.load('700 40px "JetBrains Mono"'),
  document.fonts.load('400 40px Inter'),
  document.fonts.load('600 40px Inter'),
  document.fonts.load('400 40px "Mono Symbols"', '→'),
  document.fonts.load('700 40px "Mono Symbols"', '→'),
]);

export default makeProject({
  scenes: [main],
  audio,
});
