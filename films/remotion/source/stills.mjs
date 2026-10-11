import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';
const frames = process.argv.slice(2).map(Number);
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts')});
const browserExecutable = '/opt/pw-browsers/chromium_headless_shell-1194/chrome-linux/headless_shell';
const comp = await selectComposition({serveUrl, id: 'LC787', browserExecutable});
console.log('total frames', comp.durationInFrames, (comp.durationInFrames/30).toFixed(1)+'s');
fs.mkdirSync('stills', {recursive: true});
for (const f of frames) {
  await renderStill({composition: comp, serveUrl, frame: f, output: `stills/f${String(f).padStart(5,'0')}.png`, browserExecutable, scale: 0.5});
  console.log('rendered', f);
}
