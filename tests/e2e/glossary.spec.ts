// 비전공자 지원(2026-11-29): 용어 사전 화면, 가이드 본문 첫 등장 자동 설명(팝오버·키보드·JS 없음), 선행 지식 연결과 '이 글이 어렵다면' 상자.
// 픽스처: tests/fixtures/glossary(CSV·결측치·PowerShell·터미널), tests/fixtures/guides/DA-001.mdx(/guides/test-csv/).
import { expect, test } from '@playwright/test';

test.describe('용어 사전 화면', () => {
  test('가나다·첫 글자 묶음, 항목마다 고정 앵커, 관련 가이드는 공개 글만, 분야별 색인', async ({ page }) => {
    await page.goto('/glossary/');
    await expect(page.getByRole('heading', { level: 1, name: '용어 사전' })).toBeVisible();
    const list = page.getByTestId('glossary-list');
    const ids = await list.locator('article[id]').evaluateAll((els) => els.map((e) => e.id));
    expect([...ids].sort()).toEqual(['csv', 'missing-value', 'powershell', 'terminal']);
    // 화면 순서 = 대표 표기의 한국어 정렬(localeCompare 'ko': 한글이 먼저, 그다음 영문), 첫 글자 묶음은 한글 첫 자음·영문 대문자
    await expect(list.locator('article h3')).toHaveText(['결측치', '터미널', 'CSV', 'PowerShell']);
    await expect(list.locator('h2')).toHaveText(['ㄱ', 'ㅌ', 'C', 'P']);
    await expect(page.locator('nav[aria-label="첫 글자로 이동"] a')).toHaveText(['ㄱ', 'ㅌ', 'C', 'P']);

    const csv = page.locator('article#csv');
    await expect(csv).toContainText('표를 글자로 적은 파일 형식입니다.');
    await expect(csv).toContainText('다른 표기: 쉼표로 구분한 값');
    await expect(csv).toContainText('자동 시험용 픽스처 항목입니다.'); // 본문(더 읽을 설명)
    await expect(csv.getByRole('link', { name: 'CSV 데이터 품질 점검' })).toHaveAttribute('href', '/guides/test-csv/');

    const ps = page.locator('article#powershell');
    await expect(ps.getByRole('link', { name: 'Git 기본과 충돌 해결' })).toHaveAttribute('href', '/guides/test-git/');
    await expect(ps.locator('a[href="/guides/test-draft-prompts/"]')).toHaveCount(0); // AI-002는 초안 — 링크하지 않음
    await expect(page.locator('article#terminal').getByRole('link', { name: 'learn.microsoft.com' })).toBeVisible();

    const byCat = page.getByTestId('glossary-by-category');
    await byCat.locator('summary').click();
    await expect(byCat.locator('div', { hasText: '데이터' }).getByRole('link', { name: 'CSV' })).toHaveAttribute('href', '#csv');
    // 용어 사전 자기 본문에는 자동 설명을 붙이지 않는다(가이드 폴더만)
    await expect(page.locator('.gl-term')).toHaveCount(0);
  });

  test('주소의 #앵커로 바로 그 항목에 간다', async ({ page }) => {
    await page.goto('/glossary/#terminal');
    await expect(page.locator('article#terminal')).toBeInViewport();
  });
});

test.describe('가이드 본문 첫 등장 자동 설명', () => {
  test('용어마다 처음 한 번, 제목·코드에는 붙이지 않는다', async ({ page }) => {
    await page.goto('/guides/test-csv/');
    const body = page.locator('.prose-guide');
    await expect(body.locator('a.gl-term')).toHaveCount(2);
    await expect(body.locator('a.gl-term[data-gl="csv"]')).toHaveCount(1);
    await expect(body.locator('a.gl-term[data-gl="missing-value"]')).toHaveText('결측');
    await expect(body.locator('a.gl-term[data-gl="powershell"]')).toHaveCount(0); // 인라인 코드 안에만 있음
    await expect(body.locator(':is(h1,h2,h3,h4,h5,h6,pre,code) .gl')).toHaveCount(0);
    await expect(body.locator('code', { hasText: 'PowerShell' })).toHaveCount(1);
  });

  test('누르면 쉬운 설명, Esc로 닫고 초점은 낱말로, 바깥을 누르면 닫힘 — 화면 읽기용 속성', async ({ page }) => {
    await page.goto('/guides/test-csv/');
    const term = page.locator('.prose-guide a.gl-term[data-gl="csv"]');
    const pop = page.locator('#gl-pop-csv');
    await expect(term).toHaveAttribute('role', 'button');
    await expect(term).toHaveAttribute('aria-expanded', 'false');
    await expect(term).toHaveAttribute('aria-controls', 'gl-pop-csv');
    await expect(term).toHaveAttribute('aria-describedby', 'gl-desc-csv');
    await expect(page.locator('#gl-desc-csv')).toHaveText('표를 글자로 적은 파일 형식입니다. 한 줄이 한 행이고, 칸은 쉼표로 나눕니다. 엑셀로도 열 수 있습니다.');
    await expect(pop).toBeHidden();

    await term.click();
    await expect(pop).toBeVisible();
    await expect(term).toHaveAttribute('aria-expanded', 'true');
    await expect(page).toHaveURL(/\/guides\/test-csv\/$/); // 링크로 이동하지 않음
    await expect(pop.getByRole('link', { name: '용어 사전에서 더 보기' })).toHaveAttribute('href', '/glossary/#csv');

    await page.keyboard.press('Escape');
    await expect(pop).toBeHidden();
    await expect(term).toBeFocused();
    await expect(term).toHaveAttribute('aria-expanded', 'false');

    // 키보드: Enter·Space로 열고 닫기
    await page.keyboard.press('Enter');
    await expect(pop).toBeVisible();
    await page.keyboard.press('Space');
    await expect(pop).toBeHidden();
    await page.keyboard.press('Space');
    await expect(pop).toBeVisible();

    // 다른 낱말을 열면 앞의 것은 닫힘, 바깥을 누르면 닫힘
    await page.locator('.prose-guide a.gl-term[data-gl="missing-value"]').click();
    await expect(page.locator('#gl-pop-missing-value')).toBeVisible();
    await expect(pop).toBeHidden();
    await page.locator('h1').click();
    await expect(page.locator('#gl-pop-missing-value')).toBeHidden();
  });

  test('모바일: 탭으로 연다', async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, hasTouch: true, isMobile: true });
    const page = await ctx.newPage();
    await page.goto('/guides/test-csv/');
    const term = page.locator('.prose-guide a.gl-term[data-gl="csv"]');
    await term.tap();
    const pop = page.locator('#gl-pop-csv');
    await expect(pop).toBeVisible();
    // 설명 상자가 화면 밖으로 넘치지 않는다 — 줄 가운데 낱말(결측)은 상자를 왼쪽으로 당겨 화면 안에 둔다
    const inside = async (id: string) => {
      const box = (await page.locator(`#gl-pop-${id}`).boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(375);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
    };
    await inside('csv');
    // 열린 상자는 아래 줄 글자를 덮는다 — 바깥을 눌러 닫은 뒤 다음 낱말을 누른다
    await page.locator('h1').tap();
    await expect(pop).toBeHidden();
    const mid = page.locator('.prose-guide a.gl-term[data-gl="missing-value"]');
    expect((await mid.boundingBox())!.x).toBeGreaterThan(40); // 줄 가운데에 있어야 이 확인이 의미가 있다
    await mid.tap();
    await expect(page.locator('#gl-pop-missing-value')).toBeVisible();
    await inside('missing-value');
    await ctx.close();
  });

  test('JS가 없으면 용어 사전 항목으로 가는 링크', async ({ browser }) => {
    const ctx = await browser.newContext({ javaScriptEnabled: false });
    const page = await ctx.newPage();
    await page.goto('/guides/test-csv/');
    const term = page.locator('.prose-guide a.gl-term[data-gl="csv"]');
    await expect(term).toHaveAttribute('href', '/glossary/#csv');
    await expect(term).not.toHaveAttribute('role', 'button');
    await expect(page.locator('#gl-pop-csv')).toBeHidden();
    await term.click();
    await expect(page).toHaveURL(/\/glossary\/#csv$/);
    await expect(page.locator('article#csv')).toBeInViewport();
    await ctx.close();
  });
});

test.describe("선행 지식 연결과 '이 글이 어렵다면' 상자", () => {
  test('용어 사전·가이드 제목과 맞는 것만 링크, 나머지는 글자 그대로', async ({ page }) => {
    await page.goto('/guides/test-csv/');
    const box = page.getByTestId('if-hard');
    await expect(box.locator('summary')).toHaveText('이 글이 어렵다면 먼저 읽어 보세요');
    await box.locator('summary').click();
    const items = box.locator('li');
    await expect(items).toHaveCount(4);
    await expect(items.nth(0).getByRole('link', { name: 'CSV 파일 열기' })).toHaveAttribute('href', '/glossary/#csv');
    await expect(items.nth(0)).toContainText('표를 글자로 적은 파일 형식입니다.'); // 쉬운 설명 같이
    await expect(items.nth(1).getByRole('link', { name: '터미널 기본' })).toHaveAttribute('href', '/glossary/#terminal');
    await expect(items.nth(2).getByRole('link', { name: 'Git 기본과 충돌 해결' })).toHaveAttribute('href', '/guides/test-git/');
    await expect(items.nth(3)).toHaveText('아무 데도 없는 선행 지식');
    await expect(items.nth(3).locator('a')).toHaveCount(0);
    await expect(box.getByRole('link', { name: '용어 사전' })).toHaveAttribute('href', '/glossary/');

    const dd = page.getByTestId('prereq-list');
    await expect(dd.locator('a')).toHaveCount(3);
    await expect(dd).toContainText('아무 데도 없는 선행 지식');
  });

  test('바닥글에 용어 사전 링크', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('footer').getByRole('link', { name: '용어 사전' })).toHaveAttribute('href', '/glossary/');
  });
});
