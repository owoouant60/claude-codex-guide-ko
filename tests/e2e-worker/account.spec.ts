// 계정 흐름(ADR-003 §4): 패스키 가입 → 로그인 전 기록 합치기 → 다른 기기 로그인·동기화 → 로그아웃 → 재로그인 → 내보내기 → 계정 삭제.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { api, copyPasskeys, d1, newDevice, panel, q, sid, signInUi, signUpUi } from './helpers';

type Sync = { favorites: string[]; progress: Record<string, boolean>; prompts: { id: string; title: string; text: string }[] };

test('서버가 있는 배포: 로그인 칸이 열리고 정적 자산·API 보안 헤더가 붙는다', async ({ page, request }) => {
  const health = await request.get('/api/health');
  expect(await health.json()).toEqual({ ok: true, server: true, db: true, login: true, turnstile: null, signingKey: 'secret' });
  expect(health.headers()['cache-control']).toBe('no-store');
  expect(health.headers()['content-security-policy']).toContain("default-src 'none'");
  const home = await request.get('/');
  expect(home.status()).toBe(200);
  expect(home.headers()['content-security-policy']).toContain("frame-ancestors 'none'");
  expect(home.headers()['x-robots-tag']).toBe('noindex');
  // 서버가 있는 빌드의 바닥글·로드맵 안내: '아직 서버에 연결되지 않음' 같은 옛 문구 없음(2026-11-26 운영 반영 뒤 문구 정리)
  await page.goto('/roadmap/beginner/');
  await expect(page.getByTestId('build-note')).toContainText('패스키로 로그인하면 즐겨찾기·학습 기록·내 프롬프트를 기기 간에 동기화');
  await expect(page.locator('footer')).not.toContainText('서버에 연결되지 않았습니다');
  await expect(page.locator('footer').getByRole('link', { name: '관리자', exact: true })).toBeVisible();
  await expect(page.getByText('내 공간에서 패스키로 로그인하면 계정과 동기화됩니다')).toBeVisible();
  // 없는 주소: 정적 배포와 같이 404 + 사이트 404 페이지(서버 경로가 생겨도 바뀌지 않아야 함)
  const missing = await request.get('/no-such-page/');
  expect(missing.status()).toBe(404);
  expect(await missing.text()).toContain('페이지를 찾을 수 없습니다');
  expect((await request.get('/_headers')).status()).toBe(404);
  await page.goto('/me/');
  await expect(panel(page)).toHaveAttribute('data-state', 'signed-out');
  await expect(page.getByRole('button', { name: '패스키로 로그인' })).toBeEnabled();
  await expect(page.getByRole('button', { name: '로그인 (준비 중)' })).toHaveCount(0);
});

test('가입·합치기·두 기기 동기화·로그아웃·재로그인·내보내기·계정 삭제', async ({ browser }) => {
  test.slow(); // 두 기기·패스키 가입/로그인 네 번이 든 가장 긴 흐름 — 제한 시간 3배(기본 60초 → 180초, 관리자 보안 검토 L-7)
  const a = await newDevice(browser);
  // 로그인 전에 이 브라우저에 쌓은 기록
  await a.page.goto('/me/');
  await a.page.evaluate(() => {
    localStorage.setItem('cxg:favorites', JSON.stringify(['AU-001']));
    localStorage.setItem('cxg:roadmap', JSON.stringify({ 'beginner-1': true, 'beginner-2': false }));
    localStorage.setItem('cxg:prompts', JSON.stringify([{ id: 'prompt-local1', title: '로컬 프롬프트', tool: 'codex', text: '로컬 본문', createdAt: '2026-11-20T00:00:00.000Z' }]));
  });

  await signUpUi(a.page, '시험 사용자');
  const tokenA = await sid(a.ctx);
  const me = await api<{ user: { id: string; role: string } }>(tokenA, 'GET', '/api/me');
  expect(me.body.user.role).toBe('user');
  const userId = me.body.user.id;
  // 합치기: 로그인 전 기록이 계정으로 올라감
  const s1 = await api<Sync>(tokenA, 'GET', '/api/sync');
  expect(s1.body.favorites).toEqual(['AU-001']);
  expect(s1.body.progress).toEqual({ 'beginner-1': true });
  expect(s1.body.prompts.map((p) => p.id)).toEqual(['prompt-local1']);

  // 이 기기에서 바꾸면 서버에 반영(가이드 화면의 즐겨찾기 버튼)
  await a.page.goto('/guides/test-csv/');
  const fav = a.page.getByRole('button', { name: /즐겨찾기/ });
  await expect(fav).toBeEnabled();
  await fav.click();
  await expect(fav).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(async () => (await api<Sync>(tokenA, 'GET', '/api/sync')).body.favorites.sort()).toEqual(['AU-001', 'DA-001']);

  // 다른 기기: 같은 패스키로 로그인 → 계정 기록을 받음, 거기서 지우면 첫 기기도 따라감
  const b = await newDevice(browser);
  await copyPasskeys(a, b);
  await signInUi(b.page);
  await expect(b.page.getByTestId('account-user')).toContainText('시험 사용자');
  await expect(b.page.getByTestId('prompt-list')).toContainText('로컬 프롬프트');
  await expect(b.page.getByTestId('fav-list')).toContainText('AU-001');
  await b.page.getByRole('button', { name: '로컬 프롬프트 삭제' }).click();
  await expect.poll(async () => (await api<Sync>(tokenA, 'GET', '/api/sync')).body.prompts.length).toBe(0);
  await a.page.goto('/me/');
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-in');
  await expect(a.page.getByText('저장한 프롬프트가 없습니다.')).toBeVisible();

  // 로그아웃: 그 세션은 서버에서 무효. 이 브라우저 기록은 남음
  await a.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-out');
  expect((await api(tokenA, 'GET', '/api/me')).status).toBe(401);
  await expect(a.page.getByTestId('fav-list')).toContainText('AU-001');

  // 재로그인(이름 입력 없이) → 내보내기. 패스키를 복사한 기기 B에서 한다
  // (A의 복사본은 서명 횟수가 B보다 뒤처져 서버가 복제 의심으로 거부한다 — SimpleWebAuthn 카운터 검사, 아래에서 확인)
  const tokenB = await sid(b.ctx);
  await b.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await expect(panel(b.page)).toHaveAttribute('data-state', 'signed-out');
  expect((await api(tokenB, 'GET', '/api/me')).status).toBe(401);
  await signInUi(b.page);
  const tokenB2 = await sid(b.ctx);
  expect(tokenB2).not.toBe(tokenB);
  const [dl] = await Promise.all([b.page.waitForEvent('download'), b.page.getByRole('button', { name: '계정 데이터 내보내기' }).click()]);
  const exported = JSON.parse(readFileSync((await dl.path())!, 'utf8'));
  expect(exported.scope).toBe('server-account');
  expect(exported.account).toMatchObject({ id: userId, displayName: '시험 사용자', role: 'user', passkeys: 1 });
  expect(exported.data.favorites.sort()).toEqual(['AU-001', 'DA-001']);
  expect(JSON.stringify(exported)).not.toMatch(/public_key|token|challenge/);

  // 서명 횟수가 뒤처진 복사본(A)으로는 로그인 거부(복제 의심) — 등록된 패스키라 '등록 안 됨'과 다른 안내
  await a.page.getByRole('button', { name: '패스키로 로그인' }).click();
  await expect(a.page.getByTestId('account-error')).toContainText('패스키를 확인하지 못했습니다');
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-out');

  // 계정 삭제(확인 후): 서버의 개인 데이터·패스키·세션 모두 삭제, 세션 무효, 이 브라우저 기록은 남음
  await b.page.getByRole('button', { name: '계정 삭제…' }).click();
  await b.page.getByRole('button', { name: '계정 영구 삭제' }).click();
  await expect(panel(b.page)).toHaveAttribute('data-state', 'signed-out');
  expect((await api(tokenB2, 'GET', '/api/sync')).status).toBe(401);
  // 여섯 표를 한 번에 센다 — 표마다 wrangler를 따로 띄우면(약 3~5초씩) 이 긴 흐름이 시간 제한을 넘었다(관리자 보안 검토 L-7, 총괄 측정 47초)
  const left = d1<Record<string, number>>(
    `SELECT ${['users WHERE id', 'credentials WHERE user_id', 'sessions WHERE user_id', 'favorites WHERE user_id', 'progress WHERE user_id', 'prompts WHERE user_id']
      .map((t, i) => `(SELECT COUNT(*) FROM ${t} = ${q(userId)}) AS t${i}`)
      .join(', ')}`,
  )[0];
  expect(left).toEqual({ t0: 0, t1: 0, t2: 0, t3: 0, t4: 0, t5: 0 });
  await expect(b.page.getByTestId('fav-list')).toContainText('AU-001');
  // 같은 패스키는 더 이상 이 사이트 계정이 아님. Signal API를 지원하는 브라우저(이 Chromium 포함)는 삭제 직후 정리 신호로
  // 이 기기의 그 계정 패스키를 내놓지 않는다(패스키 선택 없음 → 취소). 지원하지 않으면 서버가 '등록되지 않은 패스키'로 거절(2026-11-29)
  const signals = await b.page.evaluate(() => typeof (PublicKeyCredential as unknown as { signalAllAcceptedCredentials?: unknown }).signalAllAcceptedCredentials === 'function');
  await b.page.getByRole('button', { name: '패스키로 로그인' }).click();
  await expect(b.page.getByTestId('account-error')).toContainText(signals ? '패스키 요청이 취소되었거나 시간이 지났습니다' : '등록된 패스키가 아닙니다');
  await a.ctx.close();
  await b.ctx.close();
});

test('이 브라우저 데이터 삭제는 서버 기록을 지우지 않고 이 브라우저에서 로그아웃한다', async ({ browser }) => {
  const a = await newDevice(browser);
  await a.page.goto('/me/');
  await a.page.evaluate(() => localStorage.setItem('cxg:favorites', JSON.stringify(['SW-001'])));
  await signUpUi(a.page, '공용 PC 사용자');
  const token = await sid(a.ctx);
  await a.page.getByRole('button', { name: '이 브라우저의 내 데이터 삭제…' }).click();
  await a.page.getByRole('group', { name: '삭제 확인' }).getByRole('button', { name: '삭제' }).click();
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-out');
  expect((await api(token, 'GET', '/api/me')).status).toBe(401);
  await signInUi(a.page);
  const t2 = await sid(a.ctx);
  expect((await api<Sync>(t2, 'GET', '/api/sync')).body.favorites).toEqual(['SW-001']);
  await expect(a.page.getByTestId('fav-list')).toContainText('SW-001');
  await a.ctx.close();
});

test('로그아웃 뒤 안내가 보이고 이 브라우저 기록이 남는다 · 체크하면 지운다(좁은 화면)', async ({ browser }) => {
  // 사용자 결정 2026-11-26 '남기고 안내 표시': 기본(지우지 않음)은 그대로, 로그아웃 뒤 그 사실을 계정 칸에 보이게
  const a = await newDevice(browser);
  await a.page.setViewportSize({ width: 375, height: 812 });
  await a.page.goto('/me/');
  await a.page.evaluate(() => localStorage.setItem('cxg:favorites', JSON.stringify(['AU-001'])));
  await signUpUi(a.page, '로그아웃 안내');
  await expect(a.page.getByText(/로그아웃해도 즐겨찾기·학습 기록·내 프롬프트는 이 브라우저에 남습니다/)).toBeVisible();
  await expect(a.page.getByRole('button', { name: '로그아웃', exact: true })).toHaveAccessibleDescription(/이 브라우저에 남습니다/);

  await a.page.getByRole('button', { name: '로그아웃', exact: true }).click();
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-out');
  const notice = a.page.getByTestId('account-notice');
  await expect(notice).toBeVisible();
  await expect(notice).toHaveText(/^로그아웃했습니다\. 즐겨찾기·학습 기록·내 프롬프트는 이 브라우저에 남아 있습니다\(계정의 기록은 그대로\)/);
  await expect(a.page.getByTestId('fav-list')).toContainText('AU-001');
  expect(await a.page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);

  // 다시 로그인하면 안내는 사라진다. 체크하고 모든 기기에서 로그아웃 → 이 브라우저 기록도 지움
  await signInUi(a.page);
  await expect(a.page.getByTestId('account-notice')).toHaveCount(0);
  await a.page.getByLabel('이 브라우저의 기록도 지우기(공용 PC)').check();
  await a.page.getByRole('button', { name: '모든 기기에서 로그아웃' }).click();
  await expect(panel(a.page)).toHaveAttribute('data-state', 'signed-out');
  await expect(notice).toHaveText('모든 기기에서 로그아웃했습니다. 이 브라우저의 기록도 지웠습니다(계정의 기록은 그대로).');
  await expect(a.page.getByTestId('fav-list')).toHaveCount(0);
  expect(await a.page.evaluate(() => localStorage.getItem('cxg:favorites'))).toBeNull();
  expect(await a.page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  await a.ctx.close();
});
