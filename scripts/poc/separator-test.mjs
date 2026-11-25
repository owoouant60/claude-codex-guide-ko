// POC: 가운뎃점(·) 등 구분 기호로 붙은 단어를 Pagefind가 따로 찾는지 확인한다.
import { mkdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import * as pagefind from 'pagefind';
import { chromium } from '@playwright/test';
import { serveDist } from '../lib/static-server.mjs';

const VARIANTS = {
  'u00b7': '이력서·포트폴리오 관리와 CSV·Excel 병합',
  'u00b7-zwsp': '이력서·​포트폴리오 관리와 CSV·​Excel 병합',
  'u30fb': '이력서・포트폴리오 관리와 CSV・Excel 병합',
  'spaced': '이력서 · 포트폴리오 관리와 CSV · Excel 병합',
  'slash': '이력서/포트폴리오 관리와 CSV/Excel 병합',
  'comma': '이력서, 포트폴리오 관리와 CSV, Excel 병합',
};

const dir = join(process.cwd(), 'poc', 'sep-site');
rmSync(dir, { recursive: true, force: true });
mkdirSync(dir, { recursive: true });
const { index } = await pagefind.createIndex({ forceLanguage: 'ko' });
for (const [key, text] of Object.entries(VARIANTS)) {
  await index.addHTMLFile({
    url: `/${key}/`,
    content: `<html lang="ko"><body><main data-pagefind-body><h1>${key}</h1><p>${text}</p></main></body></html>`,
  });
}
await index.addHTMLFile({ url: '/', content: '<html lang="ko"><body><h1>root</h1></body></html>' });
await index.writeFiles({ outputPath: join(dir, 'pagefind') });
await pagefind.close();

const server = await serveDist(dir);
const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto(`http://127.0.0.1:${server.address().port}/pagefind/pagefind.js`);
const res = await page.evaluate(async () => {
  const pf = await import('/pagefind/pagefind.js');
  await pf.init();
  const out = {};
  for (const q of ['포트폴리오', 'Excel', '이력서', 'CSV']) {
    const r = await pf.search(q);
    out[q] = (await Promise.all(r.results.map((x) => x.data()))).map((d) => d.url).sort();
  }
  return out;
});
await browser.close();
server.close();
for (const [q, urls] of Object.entries(res)) console.log(`"${q}" → ${urls.join(' ') || '(없음)'}`);
