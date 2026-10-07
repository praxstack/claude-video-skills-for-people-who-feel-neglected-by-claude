import { chromium } from '/opt/node22/lib/node_modules/playwright/index.mjs';
const [page, out] = [process.argv[2] || 'page.html', process.argv[3] || 'calib.png'];
const b = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--no-sandbox'] });
const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
await p.goto('file://' + process.cwd() + '/' + page); await p.waitForTimeout(300);
await p.screenshot({ path: out }); await b.close();
