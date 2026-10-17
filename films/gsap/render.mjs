// Renders index.html frame by frame: seek the paused GSAP timeline, screenshot, pipe to ffmpeg.
// Usage: node render.mjs [out.mp4] [--fps 30] [--workers 4] [--stills 1,5,10]
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync, rmSync, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const out = args[0] && !args[0].startsWith('--') ? args[0] : path.join(here, 'video-silent.mp4');
const FPS = +opt('--fps', 30), WORKERS = +opt('--workers', 4), stills = opt('--stills', null);
// CHROMIUM picks the browser; otherwise this sandbox's copy when it exists, else Playwright's own (npx playwright-core install chromium)
const exe = process.env.CHROMIUM || (existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);
const url = pathToFileURL(path.join(here, 'index.html')).href;
// resolves when ffmpeg exits 0; a crash or a nonzero exit (a bad segment, a full disk) fails the render
const finished = (proc, what) => new Promise((ok, fail) => proc.on('error', fail).on('close', code =>
  code === 0 ? ok() : fail(new Error(`ffmpeg ${what} exited with ${code}`))));

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('page error:', e.message));
  await page.goto(url);
  await page.waitForFunction(() => window.READY === true, null, { timeout: 60000 });
  return page;
}
const browser = await chromium.launch({ executablePath: exe, args: ['--allow-file-access-from-files', '--disable-web-security'] });
const first = await openPage(browser);
const DURATION = await first.evaluate(() => window.DURATION);
writeFileSync(path.join(here, 'timeline.json'), JSON.stringify(await first.evaluate(() => window.SCENES), null, 1));

if (stills) {
  mkdirSync(path.join(here, 'stills'), { recursive: true });
  for (const t of stills.split(',').map(Number)) {
    await first.evaluate(t => { for (let x = 0; x < t; x += 0.5) window.seek(x); window.seek(t); }, t);
    await first.screenshot({ path: path.join(here, 'stills', `t${String(t).padStart(6, '0')}.png`) });
  }
  console.log('duration', DURATION.toFixed(2));
  await browser.close();
  process.exit(0);
}

const N = Math.ceil(DURATION * FPS);
const per = Math.ceil(N / WORKERS);
const tmp = path.join(here, '.segments'); rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp);
console.log(`duration ${DURATION.toFixed(2)}s, ${N} frames, ${WORKERS} workers`);
const t0 = Date.now();
await Promise.all([...Array(WORKERS).keys()].map(async w => {
  const page = w === 0 ? first : await openPage(browser);
  const a = w * per, b = Math.min(N, a + per);
  const seg = path.join(tmp, `seg${w}.mp4`);
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(FPS), seg], { stdio: ['pipe', 'inherit', 'inherit'] });
  // prime forward so every tween records its start values in order
  await page.evaluate(t => { for (let x = 0; x < t; x += 0.25) window.seek(x); }, a / FPS);
  for (let f = a; f < b; f++) {
    await page.evaluate(t => window.seek(t), f / FPS);
    const buf = await page.screenshot({ type: 'jpeg', quality: 93 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (w === 0 && (f - a) % 300 === 0) console.log(`  ${((f - a) / (b - a) * 100).toFixed(0)}%  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await finished(ff, `segment ${w}`);
}));
await browser.close();
writeFileSync(path.join(tmp, 'list.txt'), [...Array(WORKERS).keys()].map(w => `file 'seg${w}.mp4'`).join('\n'));
await finished(spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'list.txt'), '-c', 'copy', out], { stdio: 'inherit' }), 'concat');
rmSync(tmp, { recursive: true, force: true });  // only after a clean encode; a failure keeps .segments/ to look at
console.log(`wrote ${out} in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
