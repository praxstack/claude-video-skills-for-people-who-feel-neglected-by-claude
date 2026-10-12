// Render stills at given times: node tools/still.mjs 10 20.5 ...  -> stills/t_<time>.jpg
import { chromium } from 'playwright-core'; import fs from 'fs'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
// CHROME picks the browser; otherwise this sandbox's copy when it exists, else Playwright's own (npx playwright-core install chromium)
const exe = process.env.CHROME || (fs.existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);
const b = await chromium.launch({ executablePath: exe, args: process.env.GPU ? ['--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage({ viewport: { width: 1920, height: 1080 } });
pg.on('pageerror', e => console.log('pageerror', e.message)); pg.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('console', m.text()); });
await pg.goto(pathToFileURL(path.join(root, 'dist/index.html')).href);  // a file URL, as in render.mjs
await pg.waitForFunction(() => window.ready || window.initError, null, { timeout: 60000 });
const err = await pg.evaluate(() => window.initError); if (err) { console.log(err); process.exit(1); }
fs.mkdirSync(path.join(root, 'stills'), { recursive: true });
const TL = JSON.parse(fs.readFileSync(path.join(root, 'src/timeline.json')));
for (const a of process.argv.slice(2)) {
  let t = +a;
  if (a.startsWith('s')) { const [id, f] = a.split(':'); const s = TL.find(x => x.id === id); t = s.voiceAt + (+f) * s.audio; } const t0 = Date.now();
  await pg.evaluate(t => window.renderAt(t), t);
  const b64 = await pg.evaluate(() => window.grab(0.9));
  fs.writeFileSync(path.join(root, 'stills', `t_${a}.jpg`), Buffer.from(b64, 'base64'));
  console.log('t', a, Date.now() - t0, 'ms');
}
await b.close();
