// 핵심 사용자 여정(PLAN_STEP01 §2 J1~J11의 시제품 범위). 테스트 픽스처(가짜 문서 5개 공개 + 초안 1개)로 빌드한 사이트 대상.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

const live = (page: import('@playwright/test').Page) => page.locator('#live-region');

test.describe('J1 탐색: 홈 → 분야 → 가이드', () => {
  test('3번의 클릭 안에 가이드 상세에 도달하고 지원 상태를 본다', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1 })).toContainText('무엇을 만들 수 있나요');
    await expect(page.getByTestId('publish-status')).toContainText('5 / 128');
    await page.getByRole('link', { name: '소프트웨어 개발', exact: true }).first().click();
    await expect(page).toHaveURL(/\/explore\/software\/$/);
    // 공개 전 주제는 링크 없이 '준비 중'
    const planned = page.locator('li[data-status="planned"]', { hasText: '반응형 랜딩 페이지 구현' });
    await expect(planned).toContainText('준비 중');
    await expect(planned.getByRole('link')).toHaveCount(0);
    await page.getByRole('link', { name: '개인 포트폴리오 웹사이트 제작' }).click();
    await expect(page).toHaveURL(/\/guides\/test-portfolio\/$/);
    await expect(page.getByRole('list', { name: '도구별 지원 상태' })).toContainText('Claude Code:');
    await expect(page.getByRole('list', { name: '도구별 지원 상태' })).toContainText('(integration)');
  });

  test('비공개(초안) 문서는 페이지·분야 목록 어디에도 링크되지 않는다', async ({ page }) => {
    const res = await page.goto('/guides/test-draft-prompts/');
    expect(res?.status()).toBe(404);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('페이지를 찾을 수 없습니다');
    await page.goto('/explore/ai/');
    const item = page.locator('li', { hasText: 'AI-002' });
    await expect(item).toContainText('준비 중');
    await expect(item.getByRole('link')).toHaveCount(0);
  });

  test('사이트맵에 개인 영역·관리자·초안이 없다', async ({ request }) => {
    const xml = await (await request.get('/sitemap-0.xml')).text();
    expect(xml).toContain('/guides/test-portfolio/');
    for (const p of ['/me/', '/admin/', 'test-draft-prompts']) expect(xml).not.toContain(p);
  });

  test('승인 전 사이트 콘텐츠(프롬프트·로드맵·비교표·업데이트)는 noindex이고 사이트맵에 없다(검토 M-3)', async ({ page, request }) => {
    const xml = await (await request.get('/sitemap-0.xml')).text();
    for (const p of ['/prompts/', '/prompts/builder/', '/roadmap/', '/roadmap/beginner/', '/compare/', '/updates/']) {
      expect(xml, p).not.toContain(`${p}</loc>`);
      await page.goto(p);
      await expect(page.locator('meta[name="robots"]'), p).toHaveAttribute('content', 'noindex');
    }
    // 공개 화면은 그대로 사이트맵에 있다
    for (const p of ['/', '/guides/', '/explore/']) expect(xml).toContain(`${p}</loc>`);
  });
});

test.describe('J2 검색·필터', () => {
  test('검색어 → 결과 → 필터 → 빈 상태 → 초기화, 주소에 상태가 남는다', async ({ page }) => {
    await page.goto('/guides/');
    await expect(page.getByTestId('result-count')).toContainText('공개 문서 5개 중 5개');
    await page.getByLabel('가이드 검색').fill('드라이런');
    await expect(page.getByTestId('result-count')).toContainText('5개 중 1개');
    await expect(page.getByRole('link', { name: '폴더 파일 일괄 이름 변경과 드라이런' })).toBeVisible();
    await expect(page.locator('mark').first()).toBeVisible(); // 결과 강조
    await page.getByLabel('고급', { exact: true }).check();
    await expect(page.getByTestId('empty-state')).toBeVisible();
    await expect(page).toHaveURL(/level=advanced/);
    await page.getByTestId('empty-state').getByRole('button', { name: '필터 초기화' }).click();
    await expect(page.getByTestId('result-count')).toContainText('5개 중 1개');
  });

  test('관련 용어·영문 용어로 찾는다, 비공개 문서는 검색되지 않는다', async ({ page }) => {
    await page.goto('/guides/?q=' + encodeURIComponent('아두이노'));
    await expect(page.getByRole('link', { name: 'Arduino 시리얼 데이터 로깅' })).toBeVisible();
    await page.getByLabel('가이드 검색').fill('Git');
    await expect(page.getByRole('link', { name: 'Git 기본과 충돌 해결' })).toBeVisible();
    await page.getByLabel('가이드 검색').fill('비공개노출검사토큰');
    await expect(page.getByTestId('empty-state')).toBeVisible();
  });

  test('홈의 빠른 필터가 목록 필터로 이어진다', async ({ page }) => {
    await page.goto('/');
    await page.locator('a.chip', { hasText: '무료로 가능' }).click();
    await expect(page).toHaveURL(/paid=free/);
    await expect(page.getByLabel('무료로 가능')).toBeChecked();
    await expect(page.getByTestId('result-count')).toContainText('5개 중 4개');
  });

  test('키보드만으로: Ctrl+K → 입력 → Enter로 문서 열기', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
    await page.keyboard.press('Control+K');
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await page.keyboard.type('깃');
    await expect(dialog.getByRole('option').first()).toContainText('Git 기본과 충돌 해결');
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/guides\/test-git\/$/);
  });

  test('검색 대화상자: 결과 없음 안내와 Esc 닫기', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
    await page.getByRole('link', { name: /검색/ }).first().click();
    await page.keyboard.type('없는낱말zzqx');
    await expect(page.getByRole('dialog')).toContainText('일치하는 공개 문서가 없습니다');
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toBeHidden();
  });
});

test.describe('J3 테마·밀도', () => {
  test('선택값이 새로고침 뒤에도 유지된다', async ({ page }) => {
    await page.goto('/');
    await page.locator('#display-settings summary').click();
    await page.getByLabel('테마').selectOption('dark');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.getByLabel('정보 밀도').selectOption('compact');
    await expect(page.locator('html')).toHaveAttribute('data-density', 'compact');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.locator('html')).toHaveAttribute('data-density', 'compact');
  });

  test('시스템 설정을 따른다', async ({ browser }) => {
    const ctx = await browser.newContext({ colorScheme: 'dark' });
    const page = await ctx.newPage();
    await page.goto('/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.emulateMedia({ colorScheme: 'light' });
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await ctx.close();
  });
});

test.describe('J4 로드맵', () => {
  test('단계 완료가 저장되고 목록에 진행률이 보인다', async ({ page }) => {
    await page.goto('/roadmap/beginner/');
    await expect(page.getByTestId('roadmap-progress')).toContainText('0 / 6');
    await page.getByLabel('1. 도구 설치 상태 확인').check();
    await expect(page.getByTestId('roadmap-progress')).toContainText('1 / 6');
    await expect(live(page)).toContainText('1/6단계 완료');
    await page.reload();
    await expect(page.getByLabel('1. 도구 설치 상태 확인')).toBeChecked();
    await page.goto('/roadmap/');
    await expect(page.getByText('입문 1 / 6단계 완료')).toBeVisible();
  });
});

test.describe('J5 비교', () => {
  test('근거 있는 칸은 링크·확인일, 없는 칸은 검증 필요', async ({ page }) => {
    await page.goto('/compare/');
    const row = page.locator('tr[data-row="instructions-file"]');
    await expect(row.locator('td[data-tool="claude-code"] a')).toHaveAttribute('href', 'https://code.claude.com/docs/en/memory');
    await expect(row).toContainText('확인일 2026-11-23');
    const mcp = page.locator('tr[data-row="mcp"] td');
    await expect(mcp).toHaveCount(2);
    for (const td of await mcp.all()) await expect(td).toContainText('검증 필요');
  });
});

test.describe('J6 프롬프트 라이브러리', () => {
  test('도구 판을 바꾸고 복사하면 알림이 나온다', async ({ page, context, browserName }) => {
    // 클립보드 권한 이름은 Chromium만 안다(WebKit은 'Unknown permission') → 내용 확인은 Chromium에서만(품질 검토 L-2)
    if (browserName === 'chromium') await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/prompts/');
    await expect(page.locator('#P-001-claude-code')).toBeVisible();
    await expect(page.locator('#P-001-codex')).toBeHidden();
    await page.getByRole('radio', { name: 'Codex' }).check();
    await expect(page.locator('#P-001-codex')).toBeVisible();
    await expect(page.locator('#P-001-claude-code')).toBeHidden();
    await page.locator('[data-copy-target="P-001-codex"]').click();
    await expect(live(page)).toContainText('복사했습니다');
    if (browserName !== 'chromium') return;
    const text = await page.evaluate(() => navigator.clipboard.readText());
    expect(text).toContain('AGENTS.md');
    expect(text).not.toContain('CLAUDE.md');
  });
});

test.describe('J7 프롬프트 생성기', () => {
  test('검증 오류 → 생성 → 편집 → 저장 → 내 공간에서 확인', async ({ page }) => {
    await page.goto('/prompts/builder/');
    await page.getByRole('button', { name: '프롬프트 만들기' }).click();
    const alert = page.getByRole('alert');
    await expect(alert).toContainText('입력을 확인해 주세요');
    await expect(alert).toBeFocused();
    await expect(page.getByLabel(/^목표/)).toHaveAttribute('aria-invalid', 'true');
    await page.getByLabel(/^목표/).fill('사진 파일을 촬영일 기준으로 이름 바꾸기');
    await page.getByLabel(/^제약/).fill('원본은 수정하지 않는다');
    await page.getByRole('button', { name: '프롬프트 만들기' }).click();
    const out = page.locator('#pb-out');
    await expect(out).toBeFocused();
    await expect(out).toHaveValue(/사진 파일을 촬영일 기준으로 이름 바꾸기/);
    await expect(out).toHaveValue(/CLAUDE\.md/);
    await expect(out).toHaveValue(/- 원본은 수정하지 않는다/);
    await expect(page.getByText('템플릿 기반 생성')).toBeVisible();
    await out.fill((await out.inputValue()) + '\n추가 메모');
    await page.getByLabel('저장 이름').fill('사진 이름 바꾸기');
    await page.getByRole('button', { name: '이 브라우저에 저장' }).click();
    await expect(page.getByRole('status').filter({ hasText: '저장했습니다' })).toBeVisible();
    await page.goto('/me/');
    const list = page.getByTestId('prompt-list');
    await expect(list).toContainText('사진 이름 바꾸기');
    await list.getByText('내용 보기').click();
    await expect(list).toContainText('추가 메모');
  });
});

test.describe('J8 질문 도우미', () => {
  test('수화 전에 입력해도 질문하기가 동작한다(검토 M-2)', async ({ page }) => {
    // 섬 스크립트를 일부러 늦춰 '수화 전 입력' 상황을 결정적으로 만든다
    await page.route('**/_astro/AskAssistant*.js', async (route) => {
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    await page.goto('/ask/', { waitUntil: 'domcontentloaded' });
    const island = page.locator('astro-island[component-url*="AskAssistant"]');
    await expect(island).toHaveAttribute('ssr', '');
    await page.getByLabel('질문').fill('드라이런은 어떻게 하나요?');
    await expect(island).not.toHaveAttribute('ssr', '', { timeout: 10_000 });
    await expect(page.getByLabel('질문')).toHaveValue('드라이런은 어떻게 하나요?');
    const btn = page.getByRole('button', { name: '질문하기' });
    await expect(btn).toBeEnabled();
    await btn.click();
    await expect(page.getByTestId('ask-answer').getByRole('link', { name: '폴더 파일 일괄 이름 변경과 드라이런' })).toBeVisible();
  });

  test('주소의 ?q= 질문에 바로 답한다(수화 전 제출 대비)', async ({ page }) => {
    await page.goto('/ask/?q=' + encodeURIComponent('드라이런'));
    await expect(page.getByLabel('질문')).toHaveValue('드라이런');
    await expect(page.getByTestId('ask-answer').getByRole('link', { name: '폴더 파일 일괄 이름 변경과 드라이런' })).toBeVisible();
  });

  test('근거 문서와 함께 답하고, 모르면 모른다고 한다', async ({ page }) => {
    await page.goto('/ask/');
    await page.getByLabel('질문').fill('드라이런은 어떻게 하나요?');
    await page.getByRole('button', { name: '질문하기' }).click();
    const ans = page.getByTestId('ask-answer');
    await expect(ans).toContainText('검색 기반 답변 — LLM 아님');
    await expect(ans.getByRole('link', { name: '폴더 파일 일괄 이름 변경과 드라이런' })).toBeVisible();
    await page.getByLabel('질문').fill('양자역학 블랙홀 증발 공식');
    await page.getByRole('button', { name: '질문하기' }).click();
    await expect(ans).toContainText('모르겠습니다');
  });
});

test.describe('J9 코드 실습', () => {
  test('샘플 실행 → 미리보기 조작 → 코드 수정 실행', async ({ page }) => {
    await page.goto('/playground/');
    const consoleBox = page.getByTestId('pg-console');
    await expect(consoleBox).toContainText('준비 완료');
    await expect(page.getByTestId('pg-status')).toHaveAttribute('data-state', 'done');
    const frame = page.frameLocator('iframe[title^="실습 미리보기"]');
    await frame.getByRole('button', { name: '눌러 보기' }).click();
    await expect(consoleBox).toContainText('버튼을 눌렀습니다: 1');
    await page.getByLabel('JavaScript').fill('console.log("합계", 1 + 2);');
    await page.getByLabel('JavaScript').press('Control+Enter');
    await expect(consoleBox).toContainText('합계 3');
  });

  test('오류는 콘솔에 오류로 표시된다', async ({ page }) => {
    await page.goto('/playground/');
    await page.getByLabel('샘플').selectOption('error');
    await expect(page.getByTestId('pg-console').locator('[data-level="error"]')).toContainText('TypeError');
  });

  test('무한 루프는 중단되고 페이지는 계속 반응한다', async ({ page }) => {
    await page.goto('/playground/');
    await page.getByLabel('샘플').selectOption('loop');
    await expect(page.getByTestId('pg-console')).toContainText('무한 루프 보호', { timeout: 8000 });
    await expect(page.getByTestId('pg-console')).not.toContainText('여기는 실행되지 않습니다');
    await page.getByRole('button', { name: '콘솔 지우기' }).click();
    await expect(page.getByTestId('pg-console')).toContainText('출력 없음');
  });

  test('실습 코드는 부모 페이지·저장소·네트워크에 접근하지 못한다', async ({ page }) => {
    await page.goto('/playground/');
    await page.evaluate(() => localStorage.setItem('cxg:favorites', JSON.stringify(['SECRET-ID'])));
    await page.getByLabel('샘플').selectOption('isolation');
    const c = page.getByTestId('pg-console');
    await expect(c).toContainText('부모 페이지 접근 차단됨');
    await expect(c).toContainText('저장소 접근 차단됨');
    await expect(c).toContainText('WebRTC 생성자 없음');
    await expect(c).toContainText('fetch 네트워크 요청 차단됨', { timeout: 8000 });
    await expect(c).not.toContainText('예상과 다름');
    await expect(c).not.toContainText('SECRET-ID');
  });

  test('실습 영역이 페이지를 이동하면 감지해 미리보기를 초기화하고 그 사실을 알린다(검토 M-1)', async ({ page }) => {
    await page.goto('/playground/');
    await expect(page.getByTestId('pg-status')).toHaveAttribute('data-state', 'done');
    // 같은 로컬 서버의 없는 주소로 이동(외부 네트워크 사용 안 함)
    await page.getByLabel('JavaScript').fill("console.log('이동 전'); location.href = '/playground-navigation-test/';");
    await page.getByLabel('JavaScript').press('Control+Enter');
    await expect(page.getByTestId('pg-status')).toHaveAttribute('data-state', 'navigated', { timeout: 8000 });
    await expect(page.getByTestId('pg-status')).toContainText('페이지 이동 감지');
    await expect(page.getByTestId('pg-console')).toContainText('다른 주소로 이동해 미리보기를 초기화');
    await expect(page.locator('iframe[title^="실습 미리보기"]')).toHaveCount(0);
    // 안내 문구가 실제 한계를 밝힌다
    await page.getByText('격리 방식과 한계').click();
    await expect(page.getByText('실습 영역 자체의 페이지 이동')).toBeVisible();
  });
});

test.describe('J10·J11 내 공간(로컬 모드)', () => {
  test('즐겨찾기 → 내 공간 → JSON 내보내기 → 삭제', async ({ page }) => {
    await page.goto('/guides/test-rename/');
    const fav = page.getByRole('button', { name: /즐겨찾기/ });
    await expect(fav).toHaveAttribute('aria-pressed', 'false');
    await fav.click();
    await expect(fav).toHaveAttribute('aria-pressed', 'true');
    await page.goto('/me/');
    await expect(page.getByTestId('fav-list')).toContainText('폴더 파일 일괄 이름 변경과 드라이런');
    await expect(page.getByRole('button', { name: '로그인 (준비 중)' })).toBeDisabled();
    const [dl] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'JSON으로 내보내기' }).click()]);
    const json = JSON.parse(readFileSync((await dl.path())!, 'utf8'));
    expect(json.scope).toBe('this-browser-only');
    expect(json.data['cxg:favorites']).toContain('AU-001');
    await page.getByRole('button', { name: /내 데이터 삭제/ }).click();
    await page.getByRole('group', { name: '삭제 확인' }).getByRole('button', { name: '삭제' }).click();
    await expect(page.getByText('즐겨찾기한 가이드가 없습니다')).toBeVisible();
    expect(await page.evaluate(() => localStorage.getItem('cxg:favorites'))).toBeNull();
  });
});

test.describe('관리자 데모', () => {
  test('DEMO 표시, 전환 규칙, 감사 로그', async ({ page }) => {
    await page.goto('/admin/');
    await expect(page.getByRole('note', { name: '데모 안내' })).toContainText('관리자 기능은 아직 서버에 연결되지 않았습니다');
    // 실제 콘텐츠 현황(픽스처: 공개 5, 초안 1, 나머지 계획)
    const table = page.getByTestId('status-table');
    await expect(table.locator('tr', { hasText: '합계' })).toContainText('122');
    const b = page.locator('[data-item="DEMO-02"]');
    await b.getByRole('button', { name: '승인' }).click();
    await expect(b.getByRole('alert')).toContainText('출처 확인이 끝나지 않았습니다');
    await expect(page.getByTestId('status-DEMO-02')).toHaveText('검토 중');
    await b.getByRole('button', { name: '반려' }).click();
    await expect(b.getByRole('alert')).toContainText('사유가 필요합니다');
    await b.getByLabel(/사유/).fill('출처 부족');
    await b.getByRole('button', { name: '반려' }).click();
    await expect(page.getByTestId('status-DEMO-02')).toHaveText('초안');
    const a = page.locator('[data-item="DEMO-01"]');
    await a.getByRole('button', { name: '승인' }).click();
    await expect(page.getByTestId('status-DEMO-01')).toHaveText('승인됨');
    const log = page.getByTestId('audit-log');
    await expect(log.locator('tbody tr')).toHaveCount(2);
    await expect(log).toContainText('출처 부족');
  });
});

test.describe('공통 접근성 흐름', () => {
  test('첫 Tab은 본문 건너뛰기 링크', async ({ page, browserName }) => {
    // Safari(WebKit) 기본 설정은 Tab이 링크를 건너뛴다(엔진·플랫폼 동작, 사이트 결함 아님 — 품질 검토 L-3)
    test.skip(browserName === 'webkit', 'WebKit 기본 Tab 동작은 링크를 건너뜀');
    await page.goto('/');
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: '본문으로 건너뛰기' })).toBeFocused();
  });

  test('모바일: 메뉴 버튼으로 탐색을 열고 Esc로 닫는다', async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 780 } });
    const page = await ctx.newPage();
    await page.goto('/');
    const nav = page.getByRole('navigation', { name: '주요 메뉴' });
    await expect(nav).toBeHidden();
    const btn = page.getByRole('button', { name: '메뉴' });
    await btn.click();
    await expect(nav).toBeVisible();
    await expect(btn).toHaveAttribute('aria-expanded', 'true');
    await page.keyboard.press('Escape');
    await expect(nav).toBeHidden();
    await ctx.close();
  });

  test('코드 블록 복사 버튼', async ({ page, context, browserName }) => {
    if (browserName === 'chromium') await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/guides/test-git/');
    await page.getByRole('button', { name: '코드 복사' }).first().click();
    await expect(live(page)).toContainText('복사했습니다');
    if (browserName === 'chromium') expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('Get-ChildItem');
  });
});

test.describe('STEP 04 콘텐츠 파이프라인 화면', () => {
  test('스크린샷과 모식도는 서로 다른 라벨로 보인다', async ({ page }) => {
    await page.goto('/guides/test-portfolio/');
    const shot = page.getByRole('img', { name: /^스크린샷:/ });
    const diagram = page.getByRole('img', { name: /^모식도:/ });
    await expect(shot).toBeVisible();
    await expect(diagram).toBeVisible();
    const label = (img: import('@playwright/test').Locator) =>
      img.evaluate((el) => getComputedStyle(el.parentElement as Element, '::after').content);
    expect(await label(shot)).toBe('"스크린샷 — 실제 화면 캡처"');
    expect(await label(diagram)).toBe('"모식도 — 설명용 그림, 실제 화면 아님"');
    // 모식도는 점선 테두리로도 구분
    expect(await diagram.evaluate((el) => getComputedStyle(el).borderTopStyle)).toBe('dashed');
  });

  test('관리자 현황: 공개 수는 published만 센다', async ({ page }) => {
    await page.goto('/admin/');
    const total = page.getByTestId('status-table').locator('tr', { hasText: '합계' });
    // 픽스처: 공개 5, 초안 1(공개 수에 넣지 않음), 계획 122
    const cells = await total.locator('td').allTextContents();
    expect(cells).toEqual(['122', '1', '0', '0', '5', '0', '5']);
    await expect(page.getByTestId('status-problems')).toHaveCount(0);
  });
});

test.describe('검토 결함 회귀(STEP 02 검토 L-2·L-9)', () => {
  test('손상·구버전 저장값이 있어도 내 공간·관리자 화면이 그려진다', async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto('/privacy/');
    await page.evaluate(() => {
      localStorage.setItem('cxg:prompts', JSON.stringify([{ id: 'x', title: 't', tool: 'codex', text: 'hello' }, null, { text: 5 }]));
      localStorage.setItem('cxg:admin-demo', JSON.stringify({ items: [{ id: 'D', title: 't', status: 'bogus' }], log: [] }));
    });
    await page.goto('/me/');
    await expect(page.getByTestId('prompt-list')).toContainText('날짜 모름');
    await expect(page.getByRole('button', { name: /내 데이터 삭제/ })).toBeVisible();
    await page.goto('/admin/');
    await expect(page.locator('[data-item="DEMO-01"]')).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("'표시 설정'은 Esc로 닫히고 포커스가 열기 버튼으로 돌아온다", async ({ page }) => {
    await page.goto('/');
    const summary = page.locator('#display-settings > summary');
    await summary.click();
    await expect(page.locator('#display-settings')).toHaveAttribute('open', '');
    await page.keyboard.press('Escape');
    await expect(page.locator('#display-settings')).not.toHaveAttribute('open', '');
    await expect(summary).toBeFocused();
    // 바깥을 누르면 닫힌다
    await summary.click();
    await page.locator('main').click({ position: { x: 5, y: 5 } });
    await expect(page.locator('#display-settings')).not.toHaveAttribute('open', '');
  });
});

test.describe('수화 전 조작(검토 M-2와 같은 원인의 간헐 실패 재현)', () => {
  const delayIsland = (page: import('@playwright/test').Page, name: string) =>
    page.route(`**/_astro/${name}*.js`, async (route) => {
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });

  test('실습: 수화 전에 고른 샘플을 수화 후 실행한다', async ({ page }) => {
    await delayIsland(page, 'Playground');
    await page.goto('/playground/', { waitUntil: 'domcontentloaded' });
    await page.getByLabel('샘플').selectOption('isolation');
    await expect(page.getByTestId('pg-console')).toContainText('부모 페이지 접근 차단됨', { timeout: 10_000 });
    await expect(page.getByLabel('샘플')).toHaveValue('isolation');
  });

  test('프롬프트 생성기: 수화 전에는 만들기 버튼이 비활성이고, 수화 후 검증이 동작한다', async ({ page }) => {
    await delayIsland(page, 'PromptBuilder');
    await page.goto('/prompts/builder/', { waitUntil: 'domcontentloaded' });
    const btn = page.getByRole('button', { name: '프롬프트 만들기' });
    await expect(btn).toBeDisabled();
    await page.getByLabel(/^목표/).fill('수화 전에 쓴 목표');
    await expect(btn).toBeEnabled({ timeout: 10_000 });
    await btn.click();
    await expect(page.locator('#pb-out')).toHaveValue(/수화 전에 쓴 목표/);
  });
});

test.describe('실습 상태: 공통 실습과 도구별 결과(콘텐츠 요청 §6-1)', () => {
  test('도구별 결과가 있으면 배지를 나눠 보인다', async ({ page }) => {
    await page.goto('/guides/test-git/');
    await expect(page.getByTestId('hands-on-common')).toContainText('공통 실습');
    await expect(page.getByTestId('hands-on-common')).toContainText('실습 통과');
    await expect(page.getByTestId('hands-on-claude-code')).toContainText('Claude Code 절차');
    await expect(page.getByTestId('hands-on-claude-code')).toContainText('실습 미실행');
    await expect(page.getByTestId('hands-on-codex')).toContainText('Codex 절차');
    await expect(page.getByTestId('hands-on-codex')).toContainText('실습 차단');
    await expect(page.getByTestId('hands-on-note')).toHaveCount(0);
  });

  test('도구별 결과가 없으면 공통 실습 기준임을 밝힌다', async ({ page }) => {
    await page.goto('/guides/test-portfolio/');
    await expect(page.getByTestId('hands-on-common')).toContainText('공통 실습');
    await expect(page.getByTestId('hands-on-claude-code')).toHaveCount(0);
    await expect(page.getByTestId('hands-on-note')).toContainText('각각 실행한 결과는 아직 따로 기록되지 않았습니다');
  });

  test('목록 카드도 같은 기준으로 표시한다', async ({ page }) => {
    await page.goto('/guides/');
    const list = page.getByTestId('result-list');
    await expect(list).toContainText('실습: 공통 통과 · Claude Code 미실행 · Codex 차단');
    await expect(list).toContainText('공통 실습 미실행');
  });
});

test.describe('배포 보안 헤더(_headers) 아래에서 동작(검토 L-4·L-5)', () => {
  test('응답 헤더와 robots.txt — 공개 전 빌드는 noindex, 사이트맵 안내 없음', async ({ request }) => {
    const h = (await request.get('/')).headers();
    expect(h['content-security-policy']).toContain("frame-ancestors 'none'");
    expect(h['x-content-type-options']).toBe('nosniff');
    expect(h['referrer-policy']).toBe('strict-origin-when-cross-origin');
    expect(h['x-robots-tag']).toBe('noindex');
    const robots = await (await request.get('/robots.txt')).text();
    expect(robots).toContain('User-agent: *');
    expect(robots).not.toContain('Sitemap:');
  });

  test('검색·실습·질문 도우미가 CSP 아래에서 위반 없이 동작한다', async ({ page }) => {
    const violations: string[] = [];
    page.on('console', (m) => {
      if (/Content Security Policy|CSPV/i.test(m.text())) violations.push(m.text());
    });
    await page.addInitScript(() => document.addEventListener('securitypolicyviolation', (e) => console.error(`CSPV ${e.violatedDirective} ${e.blockedURI}`)));
    await page.goto('/guides/?q=' + encodeURIComponent('드라이런'));
    await expect(page.getByTestId('result-list')).toContainText('폴더 파일 일괄 이름 변경과 드라이런');
    await page.goto('/playground/');
    await expect(page.getByTestId('pg-status')).toHaveAttribute('data-state', 'done');
    await expect(page.getByTestId('pg-console')).toContainText('준비 완료');
    await page.goto('/ask/?q=' + encodeURIComponent('드라이런'));
    await expect(page.getByTestId('ask-answer').getByRole('link', { name: '폴더 파일 일괄 이름 변경과 드라이런' })).toBeVisible();
    await page.goto('/guides/test-portfolio/');
    await expect(page.getByRole('img', { name: /^스크린샷:/ })).toBeVisible();
    expect(violations).toEqual([]);
  });
});

test.describe('수화 전 클릭(즐겨찾기 간헐 실패 원인) — 준비될 때까지 비활성', () => {
  const delayIsland = (page: import('@playwright/test').Page, name: string) =>
    page.route(`**/_astro/${name}*.js`, async (route) => {
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });

  test('즐겨찾기: 수화 전에는 비활성, 수화 후 누르면 눌림 상태가 된다', async ({ page }) => {
    await delayIsland(page, 'FavoriteButton');
    await page.goto('/guides/test-rename/', { waitUntil: 'domcontentloaded' });
    const fav = page.getByRole('button', { name: /즐겨찾기/ });
    await expect(fav).toBeDisabled();
    await fav.click(); // Playwright는 활성화될 때까지 기다렸다가 누른다(사용자 클릭도 사라지지 않고 막힘)
    await expect(fav).toHaveAttribute('aria-pressed', 'true');
    expect(await page.evaluate(() => localStorage.getItem('cxg:favorites'))).toContain('AU-001');
  });

  test('로드맵 체크: 수화 전에는 비활성, 수화 후 체크가 저장된다', async ({ page }) => {
    await delayIsland(page, 'RoadmapChecklist');
    await page.goto('/roadmap/beginner/', { waitUntil: 'domcontentloaded' });
    const first = page.getByRole('checkbox').first();
    await expect(first).toBeDisabled();
    await first.check();
    await expect(first).toBeChecked();
    expect(await page.evaluate(() => localStorage.getItem('cxg:roadmap'))).toContain('true');
  });
});

test.describe('품질 검토 2026-11-26 회귀(M-1·M-2·M-3·L-6)', () => {
  test('M-1: 색인이 비어 있으면(공개 문서 0개) 검색·질문 도우미가 오류 대신 빈 상태를 안내한다', async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    // 공개 문서 0개 빌드의 색인 목록과 같은 응답
    await page.route('**/pagefind/pagefind-entry.json', (r) => r.fulfill({ contentType: 'application/json', body: '{"version":"1.6.0","languages":{}}' }));
    await page.goto('/');
    await page.waitForLoadState('networkidle');
    await page.keyboard.press('Control+K');
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.keyboard.type('드라이런');
    await expect(page.getByRole('dialog')).toContainText('아직 공개된 문서가 없습니다');
    await expect(page.getByRole('dialog')).not.toContainText('개발 서버');
    await page.goto('/ask/?q=' + encodeURIComponent('드라이런'));
    await expect(page.getByTestId('ask-empty')).toContainText('아직 공개된 문서가 없습니다');
    await expect(page.getByTestId('ask-answer')).not.toContainText('개발 서버');
    expect(errors).toEqual([]);
  });

  test('M-2·L-1: 실습 오류는 원래 메시지와 JavaScript 칸 기준 줄 번호로, 무한 루프 보호 안내는 엔진과 상관없이 보인다', async ({ page, browserName }) => {
    await page.goto('/playground/');
    await page.getByLabel('샘플').selectOption('error');
    const err = page.getByTestId('pg-console').locator('[data-level="error"]');
    await expect(err).toContainText('TypeError');
    await expect(err).not.toContainText('Script error');
    if (browserName === 'chromium') await expect(err).toContainText('JavaScript 칸');
    await page.getByLabel('샘플').selectOption('loop');
    await expect(page.getByTestId('pg-console')).toContainText('무한 루프 보호', { timeout: 8000 });
    // 같은 안내가 두 번 나오지 않는다
    await expect(page.getByTestId('pg-console').getByText(/무한 루프 보호/)).toHaveCount(1);
  });

  test('M-3: 모바일(360px) 첫 화면에서 메뉴 접힘으로 인한 레이아웃 이동이 없다', async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 360, height: 780 } });
    const page = await ctx.newPage();
    for (const path of ['/', '/guides/', '/playground/']) {
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      await expect(page.getByRole('button', { name: '메뉴' })).toBeVisible();
      await expect(page.getByRole('navigation', { name: '주요 메뉴' })).toBeHidden();
      const cls = await page.evaluate(
        () =>
          new Promise<number>((resolve) => {
            let sum = 0;
            new PerformanceObserver((list) => {
              for (const e of list.getEntries() as unknown as { value: number; hadRecentInput: boolean }[]) if (!e.hadRecentInput) sum += e.value;
            }).observe({ type: 'layout-shift', buffered: true });
            setTimeout(() => resolve(sum), 300);
          }),
      );
      expect(cls, path).toBeLessThan(0.1);
    }
    await ctx.close();
  });

  test('L-6: HTTPS 강제 헤더(HSTS)', async ({ request }) => {
    expect((await request.get('/')).headers()['strict-transport-security']).toBe('max-age=31536000');
  });
});

test.describe('실습 상태 범위 표시가 모든 요약 카드에서 같다', () => {
  // 픽스처 IN-002(test-git): common passed · claude-code not-run · codex blocked
  const SCOPED = '실습: 공통 통과 · Claude Code 미실행 · Codex 차단';
  test('질문 도우미 답변 카드', async ({ page }) => {
    await page.goto('/ask/?q=' + encodeURIComponent('깃 충돌'));
    const ans = page.getByTestId('ask-answer');
    await expect(ans.getByRole('link', { name: 'Git 기본과 충돌 해결' })).toBeVisible();
    await expect(ans).toContainText(SCOPED);
    await expect(ans).not.toContainText(/· 실습 통과/);
  });
  test('분야별 활용 사례 카드·가이드 목록·관련 문서 카드', async ({ page }) => {
    await page.goto('/explore/infra/');
    await expect(page.locator('main')).toContainText(SCOPED);
    await page.goto('/guides/');
    await expect(page.getByTestId('result-list')).toContainText(SCOPED);
    // 도구별 기록이 없는 글은 '공통 실습' 범위로
    await expect(page.getByTestId('result-list')).toContainText('공통 실습 미실행');
    // 관련 문서 카드: IN-002(test-git)의 관련 문서 SW-001은 도구별 기록이 없어 '공통 실습' 범위로
    await page.goto('/guides/test-git/');
    const related = page.locator('section[aria-labelledby="related"]');
    await expect(related).toContainText('개인 포트폴리오 웹사이트 제작');
    await expect(related).toContainText('공통 실습 미실행');
  });
});
