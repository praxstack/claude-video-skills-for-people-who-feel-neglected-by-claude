import {chromium} from '/opt/node-tools/node_modules/playwright/index.mjs';
const b = await chromium.launch({args: ['--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows']});
const p = await b.newPage({viewport: {width: 1600, height: 1000}});
p.on('console', m => { const t = m.text(); if (t.includes('[sync]') || m.type() === 'error') console.log('CONSOLE', m.type(), t.slice(0, 300)); });
p.on('pageerror', e => console.log('PAGEERR', e.message));
await p.goto('http://127.0.0.1:9000/', {waitUntil: 'load'});
await p.waitForTimeout(6000);
const t0 = Date.now();
await p.getByRole('button', {name: 'Render'}).first().click().catch(async () => { await p.click('text=RENDER'); });
console.log('render clicked');
let last = '';
while (true) {
  await p.waitForTimeout(10000);
  const txt = await p.evaluate(() => [...document.querySelectorAll('button')].map(b => b.textContent.trim()).filter(t => /render|abort/i.test(t)).join(','));
  const time = await p.evaluate(() => { const el = [...document.querySelectorAll('*')].find(e => /^\d\d:\d\d:\d\d:\d\d/.test(e.textContent.trim()) && e.children.length === 0); return el ? el.textContent : ''; });
  const s = `${Math.round((Date.now() - t0) / 1000)}s ${txt} ${time}`;
  if (s !== last) console.log(s);
  last = s;
  if (/render/i.test(txt) && !/abort/i.test(txt) && Date.now() - t0 > 20000) break;
}
console.log('done in', Math.round((Date.now() - t0) / 1000), 's');
await b.close();
