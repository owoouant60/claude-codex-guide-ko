// 접근성(axe, WCAG 2.2 AA 태그)과 반응형(가로 넘침) 자동 검사. 수동 검사를 대신하지 않는다.
import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const PAGES = [
  '/',
  '/explore/',
  '/explore/automation/',
  '/guides/',
  '/guides/test-git/',
  '/guides/test-portfolio/',
  '/guides/test-csv/',
  '/glossary/',
  '/roadmap/',
  '/roadmap/beginner/',
  '/compare/',
  '/prompts/',
  '/prompts/builder/',
  '/playground/',
  '/ask/',
  '/updates/',
  '/me/',
  '/admin/',
  '/about/labels/',
  '/privacy/',
];

for (const scheme of ['light', 'dark'] as const) {
  test.describe(`axe 접근성 (${scheme})`, () => {
    test.use({ colorScheme: scheme });
    for (const path of PAGES) {
      test(path, async ({ page }) => {
        await page.goto(path);
        await page.waitForLoadState('networkidle');
        const r = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
          // 실습 미리보기 iframe 안은 사용자 코드라 검사 대상에서 뺀다
          .exclude('iframe[title^="실습 미리보기"]')
          .analyze();
        const summary = r.violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length}곳 — ${v.nodes[0]?.target.join(' ')}`);
        expect(summary, summary.join('\n')).toEqual([]);
      });
    }
  });
}

for (const width of [360, 768, 1280]) {
  test.describe(`가로 넘침 없음 (${width}px)`, () => {
    test.use({ viewport: { width, height: 800 } });
    for (const path of PAGES) {
      test(path, async ({ page }) => {
        await page.goto(path);
        await page.waitForLoadState('networkidle');
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        expect(overflow).toBeLessThanOrEqual(0);
      });
    }
  });
}

test.describe('정보 밀도 3단계', () => {
  for (const density of ['comfortable', 'balanced', 'compact'] as const) {
    test(`${density}: 글자 크기와 간격이 바뀌고 넘침이 없다`, async ({ page }) => {
      await page.addInitScript((d) => localStorage.setItem('density', d), density);
      await page.goto('/guides/');
      await expect(page.locator('html')).toHaveAttribute('data-density', density);
      const fs = await page.evaluate(() => getComputedStyle(document.documentElement).fontSize);
      expect(fs).toBe({ comfortable: '17px', balanced: '16px', compact: '15px' }[density]);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow).toBeLessThanOrEqual(0);
    });
  }
});
