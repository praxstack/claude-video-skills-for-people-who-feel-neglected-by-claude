// Usage: node render.mjs out.mp4            (full video)
//        RANGE=10,30 node render.mjs part.mp4 (seconds 10..30)
import {renderVideo} from '@revideo/renderer';
const range = process.env.RANGE ? process.env.RANGE.split(',').map(Number) : undefined;
const file = await renderVideo({projectFile: './src/project.ts', settings: {
  outFile: process.argv[2] ?? 'out.mp4', outDir: './out', logProgress: true, workers: Number(process.env.W ?? 1),
  projectSettings: {exporter: {name: '@revideo/core/ffmpeg', options: {format: 'mp4'}}, ...(range ? {range} : {})},
  puppeteer: {executablePath: '/opt/pw-browsers/chromium', args: ['--no-sandbox']},
}});
console.log('done', file);
