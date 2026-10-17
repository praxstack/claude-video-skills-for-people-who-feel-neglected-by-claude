import {chromium} from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const b = await chromium.launch({args: ['--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows']});
const p = await b.newPage({viewport: {width: 1600, height: 1000}});
p.on('console', m => { const t = m.text(); if (t.includes('[sync]') || m.type() === 'error') console.log('CONSOLE', m.type(), t.slice(0, 300)); });
p.on('pageerror', e => console.log('PAGEERR', e.message));
// the editor streams every rendered frame to the Vite server over its websocket, so a count of sends is the progress
let sent = 0;
p.on('websocket', ws => ws.on('framesent', () => sent++));
await p.goto('http://127.0.0.1:9000/', {waitUntil: 'load'});
await p.waitForTimeout(6000);
const t0 = Date.now();
await p.getByRole('button', {name: 'Render'}).first().click().catch(async () => { await p.click('text=RENDER'); });
console.log('render clicked');
const out = path.join(path.dirname(fileURLToPath(import.meta.url)), 'output');
const files = (dir) => !fs.existsSync(dir) || !fs.statSync(dir).isDirectory() ? [] : fs.readdirSync(dir, {withFileTypes: true}).flatMap(e => {
  const f = path.join(dir, e.name);
  return e.isDirectory() ? files(f) : [f];
});
const stat = (f) => { try { return fs.statSync(f); } catch { return {size: 0, mtimeMs: 0}; } };
const fail = async (why) => { console.error('render failed:', why); await b.close(); process.exit(1); };
let last = '', changed = Date.now();
while (true) {
  await p.waitForTimeout(10000);
  // a failed ffmpeg write throws inside the Vite server and stops it, while the editor keeps showing Abort
  if (!await fetch('http://127.0.0.1:9000/').then(() => true, () => false)) await fail('the Vite server stopped (its terminal shows why, often ffmpeg)');
  const txt = await p.evaluate(() => [...document.querySelectorAll('button')].map(b => b.textContent.trim()).filter(t => /render|abort/i.test(t)).join(','));
  const time = await p.evaluate(() => { const el = [...document.querySelectorAll('*')].find(e => /^\d\d:\d\d:\d\d:\d\d/.test(e.textContent.trim()) && e.children.length === 0); return el ? el.textContent : ''; });
  console.log(`${Math.round((Date.now() - t0) / 1000)}s ${txt} ${time} (${sent} messages sent)`);
  const state = `${txt} ${time} ${sent}`;
  if (state !== last) { last = state; changed = Date.now(); }
  if (Date.now() - changed > 180000) await fail('no progress for 3 minutes');
  if (/render/i.test(txt) && !/abort/i.test(txt) && Date.now() - t0 > 20000) break;
}
await b.close();
// the editor shows Render again after a failed export too, so success means a new MP4 under output/
const made = files(out).filter(f => f.endsWith('.mp4') && stat(f).mtimeMs > t0);
if (!made.length) { console.error('render failed: no new MP4 under output/ (see the CONSOLE lines above)'); process.exit(1); }
console.log('done in', Math.round((Date.now() - t0) / 1000), 's:', made.join(', '));
