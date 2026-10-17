// snap.mjs: render chosen seconds to PNG for checking. node snap.mjs out_dir t1 t2 ...
import { chromium } from 'playwright';
import fs from 'fs'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const [out, ...times] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const exe = process.env.CHROMIUM || (fs.existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);  // as in render.mjs
const browser = await chromium.launch({ executablePath: exe, args: ['--allow-file-access-from-files'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on('console', (m) => console.log('console:', m.text())); page.on('pageerror', (e) => console.log('ERR', e.message));
await page.goto(pathToFileURL(path.join(here, 'index.html')).href + '?render');  // a file URL, as in render.mjs
await page.evaluate(() => window.READY);
for (const t of times) {
  const data = await page.evaluate((t) => { renderFrame(+t); return document.getElementById('c').toDataURL('image/jpeg', 0.9); }, t);
  fs.writeFileSync(path.join(out, `t${String(t).padStart(6, '0')}.jpg`), Buffer.from(data.split(',')[1], 'base64'));
}
console.log('total', await page.evaluate(() => window.TOTAL));
await browser.close();
