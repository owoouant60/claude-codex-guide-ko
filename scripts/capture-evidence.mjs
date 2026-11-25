// 화면 증거 캡처: 빌드 결과를 여러 폭·테마로 찍어 docs/evidence/<이름>/ 에 저장하고, 각 화면의 가로 넘침을 기록한다.
// 사용: node scripts/capture-evidence.mjs <빌드 폴더> <증거 폴더 이름> [접두어]
// 주의: 테스트 픽스처 빌드(dist-e2e)의 문서는 가짜 문서다. 파일 이름에 'fixture'를 붙여 구분한다.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { chromium } from '@playwright/test';
import { serveDist } from './lib/static-server.mjs';
import { projectDate } from '../src/lib/projectDate.ts';

const [dirArg = 'dist-e2e', name = 'step02', prefix = 'fixture'] = process.argv.slice(2);
const out = join(process.cwd(), 'docs', 'evidence', name);
mkdirSync(out, { recursive: true });

const SHOTS =
  prefix === 'fixture'
    ? [
        ['home', '/', 1280, 'light'],
        ['home', '/', 1280, 'dark'],
        ['home', '/', 768, 'light'],
        ['home', '/', 360, 'light'],
        ['guides-search', '/guides/?q=%EB%93%9C%EB%9D%BC%EC%9D%B4%EB%9F%B0', 1280, 'light'],
        ['guides', '/guides/', 360, 'dark'],
        ['guide-detail', '/guides/test-git/', 1280, 'dark'],
        ['guide-detail', '/guides/test-git/', 360, 'light'],
        ['explore', '/explore/software/', 768, 'dark'],
        ['roadmap', '/roadmap/beginner/', 768, 'light'],
        ['compare', '/compare/', 1280, 'light'],
        ['compare', '/compare/', 360, 'dark'],
        ['prompts', '/prompts/', 1280, 'dark'],
        ['builder', '/prompts/builder/', 1280, 'light'],
        ['playground', '/playground/', 1280, 'light'],
        ['playground', '/playground/', 360, 'dark'],
        ['ask', '/ask/', 768, 'light'],
        ['me', '/me/', 768, 'dark'],
        ['admin', '/admin/', 1280, 'light'],
      ]
    : [
        ['home', '/', 1280, 'light'],
        ['guides', '/guides/', 1280, 'light'],
        ['explore', '/explore/software/', 360, 'light'],
      ];

const server = await serveDist(resolve(dirArg), 0);
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch();
const log = [];
for (const [label, path, w, scheme] of SHOTS) {
  const ctx = await browser.newContext({ viewport: { width: w, height: w < 768 ? 780 : 900 }, colorScheme: scheme, locale: 'ko-KR' });
  const page = await ctx.newPage();
  await page.goto(base + path);
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(400);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  const file = `${prefix}-${label}-${w}-${scheme}.jpg`;
  await page.screenshot({ path: join(out, file), type: 'jpeg', quality: 70 });
  log.push(`| ${file} | ${path} | ${w}px | ${scheme} | ${overflow}px |`);
  await ctx.close();
}
await browser.close();
server.close();
const md = ['| 파일 | 경로 | 폭 | 테마 | 가로 넘침 |', '|---|---|---|---|---|', ...log].join('\n');
writeFileSync(join(out, `${prefix}-index.md`), `# 화면 증거 (${prefix}, ${projectDate()})\n\n${md}\n`, 'utf8');
console.log(md);
