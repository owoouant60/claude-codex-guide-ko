// POC: 빌드 결과를 360px·1280px, 라이트·다크로 캡처해 poc/shots 에 저장한다.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from '@playwright/test';
import { serveDist } from '../lib/static-server.mjs';

const path = process.argv[2] ?? '/guides/poc-au-004/';
const out = join(process.cwd(), 'poc', 'shots');
mkdirSync(out, { recursive: true });
const server = await serveDist(join(process.cwd(), 'dist'));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch();
for (const [w, h] of [[360, 780], [1280, 800]]) {
  for (const scheme of ['light', 'dark']) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme });
    const page = await ctx.newPage();
    await page.goto(base + path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    const file = join(out, `${w}-${scheme}.png`);
    await page.screenshot({ path: file });
    console.log(`${file}  가로 넘침: ${overflow}px  data-theme=${await page.evaluate(() => document.documentElement.dataset.theme)}`);
    await ctx.close();
  }
}
await browser.close();
server.close();
