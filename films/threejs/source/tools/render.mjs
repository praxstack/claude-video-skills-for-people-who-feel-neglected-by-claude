// Renders the film frame by frame in headless Chromium (SwiftShader WebGL), in parallel chunks.
// node tools/render.mjs [--fps 30] [--workers 3] [--from 0] [--to <end>] [--out build/video.mp4]
import { chromium } from 'playwright-core'; import fs from 'fs'; import path from 'path'; import { spawn, execFileSync } from 'child_process'; import { fileURLToPath, pathToFileURL } from 'url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const FPS = +arg('fps', 30), WORKERS = +arg('workers', 3);
const TL = JSON.parse(fs.readFileSync(path.join(root, 'src/timeline.json')));
const END = +arg('to', TL.at(-1).start + TL.at(-1).dur), FROM = +arg('from', 0);
const OUT = path.resolve(arg('out', path.join(root, 'build/video.mp4')));
const N0 = Math.round(FROM * FPS), N1 = Math.round(END * FPS), per = Math.ceil((N1 - N0) / WORKERS);
fs.mkdirSync(path.join(root, 'build'), { recursive: true });
// CHROME picks the browser; otherwise this sandbox's copy when it exists, else Playwright's own (npx playwright-core install chromium)
const exe = process.env.CHROME || (fs.existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);
// resolves when ffmpeg exits 0; a crash or a nonzero exit (a bad segment, a full disk) fails the render
const finished = (proc, what) => new Promise((ok, fail) => proc.on('error', fail).on('close', code =>
  code === 0 ? ok() : fail(new Error(`ffmpeg ${what} exited with ${code}`))));
let done = 0; const t0 = Date.now();
async function worker(w) {
  const a = N0 + w * per, b = Math.min(N1, a + per); if (a >= b) return null;
  const seg = path.join(root, 'build', `seg_${w}.mp4`);
  const ff = spawn('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(FPS), seg], { stdio: ['pipe', 'inherit', 'inherit'] });
  const br = await chromium.launch({ executablePath: exe, args: process.env.GPU ? ['--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await br.newPage({ viewport: { width: 1920, height: 1080 } });
  pg.on('pageerror', e => console.log('pageerror', e.message));
  // a file URL, not 'file://' + path: a # or ? in the checkout path would cut the address there
  await pg.goto(pathToFileURL(path.join(root, 'dist/index.html')).href);
  await pg.waitForFunction(() => window.ready || window.initError, null, { timeout: 120000 });
  for (let f = a; f < b; f++) {
    const b64 = await pg.evaluate(async t => { window.renderAt(t); return await window.grab(0.95); }, f / FPS);
    if (!ff.stdin.write(Buffer.from(b64, 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    if (++done % 150 === 0) { const el = (Date.now() - t0) / 1000; console.log(`${done}/${N1 - N0} frames  ${(done / el).toFixed(2)} fps  eta ${((N1 - N0 - done) / (done / el) / 60).toFixed(1)} min`); }
  }
  await br.close(); ff.stdin.end(); await finished(ff, `segment ${w}`);
  return seg;
}
const segs = (await Promise.all(Array.from({ length: WORKERS }, (_, w) => worker(w)))).filter(Boolean);
// ffconcat quoting: a ' inside the path is written as '\''
const concatLine = (p) => `file '${p.replace(/'/g, "'\\''")}'`;
const list = path.join(root, 'build', 'segs.txt'); fs.writeFileSync(list, segs.map(concatLine).join('\n'));
execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', OUT]);
segs.forEach(s => fs.unlinkSync(s));  // only after a clean encode; a failure keeps the segments to look at
console.log('wrote', OUT, ((Date.now() - t0) / 60000).toFixed(1), 'min');
