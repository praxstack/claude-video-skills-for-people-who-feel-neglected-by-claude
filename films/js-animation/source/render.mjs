// render.mjs: draw every frame in headless Chromium, pipe to ffmpeg.
// node render.mjs [fps=30] [workers=4] [from=0] [to=end]  -> build/video.mp4 (silent) + build/sfx.json
import { chromium } from 'playwright';
import { spawn } from 'child_process'; import fs from 'fs'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), build = path.join(here, 'build');
const [fps = 30, workers = 4, from = 0, to] = process.argv.slice(2).map(Number);
fs.mkdirSync(build, { recursive: true });
// CHROMIUM picks the browser; otherwise this sandbox's copy when it exists, else Playwright's own (npx playwright install chromium)
const exe = process.env.CHROMIUM || (fs.existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);
// resolves when ffmpeg exits 0; a crash or a nonzero exit (a bad segment, a full disk) fails the render
const finished = (proc, what) => new Promise((ok, fail) => proc.on('error', fail).on('close', (code) =>
  code === 0 ? ok() : fail(new Error(`ffmpeg ${what} exited with ${code}`))));
async function open() {
  const browser = await chromium.launch({ executablePath: exe, args: ['--allow-file-access-from-files'] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', (e) => console.error('page error:', e.message));
  // a file URL, not 'file://' + path: a # or ? in the checkout path would cut the address there
  await page.goto(pathToFileURL(path.join(here, 'index.html')).href + '?render');
  await page.evaluate(() => window.READY);
  return { browser, page };
}
const probe = await open();
const total = to || (await probe.page.evaluate(() => window.TOTAL));
fs.writeFileSync(path.join(build, 'sfx.json'), JSON.stringify(await probe.page.evaluate(() => window.SFX)));
await probe.browser.close();
const N = Math.round((total - from) * fps), per = Math.ceil(N / workers), t0 = Date.now();
let done = 0;
async function work(w) {
  const a = w * per, b = Math.min(N, a + per); if (a >= b) return null;
  const out = path.join(build, `seg${w}.mp4`);
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const { browser, page } = await open();
  for (let f = a; f < b; f++) {
    const data = await page.evaluate((t) => { renderFrame(t); return document.getElementById('c').toDataURL('image/jpeg', 0.94); }, from + f / fps);
    const buf = Buffer.from(data.slice(data.indexOf(',') + 1), 'base64');
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    if (++done % 300 === 0) console.log(`${done}/${N} frames  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end(); await browser.close(); await finished(ff, `segment ${w}`);
  return out;
}
const segs = (await Promise.all([...Array(workers).keys()].map(work))).filter(Boolean);
// ffconcat quoting: a ' inside the path is written as '\''
const concatLine = (p) => `file '${p.replace(/'/g, "'\\''")}'`;
fs.writeFileSync(path.join(build, 'segs.txt'), segs.map(concatLine).join('\n'));
await finished(spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', path.join(build, 'segs.txt'), '-c', 'copy', path.join(build, 'video.mp4')], { stdio: 'inherit' }), 'concat');
segs.forEach((s) => fs.unlinkSync(s));  // only after a clean encode; a failure keeps the segments to look at
console.log(`done: ${N} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
