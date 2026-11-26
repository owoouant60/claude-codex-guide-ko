// 보안 검토(docs/reviews/2026-11-26-auth-security.md) 재현 절차를 시험으로 고정: 이제 막히는지, 상한 안의 정상 사용은 되는지.
// 시험용 상한은 scripts/lib/e2e-worker.mjs(USER_WRITES_PER_DAY 300 · MAX_SIGNUPS_PER_DAY 100 · MAX_USERS 200).
import { createHmac } from 'node:crypto';
import { expect, test, type Browser } from '@playwright/test';
import { E2E_WORKER } from '../../scripts/lib/e2e-worker.mjs';
import {
  api,
  BASE,
  copyPasskeys,
  d1,
  newDevice,
  OTHER_HOST,
  panel,
  q,
  rawPost,
  registerInPage,
  runScheduled,
  SESSION_COOKIE,
  setUsage,
  sid,
  signUpUi,
  tableCounts,
  usageNow,
} from './helpers';

const LIM = { prompts: 50, promptText: 8_000, promptTotal: 60_000, favorites: 200 };
const P = (id: string, text: string) => ({ id, title: id, tool: 'codex', text, createdAt: '2026-11-26T00:00:00.000Z' });
const promptsOf = (n: number, text: (i: number) => string, prefix = 'p') => Array.from({ length: n }, (_, i) => P(`${prefix}-${i}`, text(i)));

async function user(browser: Browser, name: string) {
  const d = await newDevice(browser);
  await signUpUi(d.page, name);
  const token = await sid(d.ctx);
  const me = await api<{ user: { id: string } }>(token, 'GET', '/api/me');
  return { ...d, token, id: me.body.user.id };
}
const quota = (id: string) => d1<{ quota_writes: number }>(`SELECT quota_writes FROM users WHERE id = ${q(id)}`)[0].quota_writes;

test.describe('H-1 남용 방지', () => {
  test('재현 1: 익명 가입·로그인 옵션 200건 동시 → 모두 처리되지만 DB에는 한 행도 쓰지 않는다', async () => {
    await api(null, 'POST', '/api/auth/login/options', {}); // 서명 키가 없으면 처음 한 번 만든다(이후 0행)
    const before = tableCounts();
    const reqs = Array.from({ length: 200 }, (_, i) =>
      i % 2 ? api(null, 'POST', '/api/auth/login/options', {}) : api(null, 'POST', '/api/auth/register/options', { displayName: `봇 ${i}` }),
    );
    const statuses = (await Promise.all(reqs)).map((r) => r.status);
    expect(statuses.filter((s) => s === 200)).toHaveLength(200);
    expect(tableCounts()).toEqual(before);
    // 가입을 그만둔 사람의 이름이 DB 어디에도 남지 않는다(검토 M-3)
    expect(d1<{ n: number }>("SELECT COUNT(*) AS n FROM users WHERE display_name LIKE '봇 %'")[0].n).toBe(0);
  });

  test('재현 1(남은 경로): 하루 가입 상한·전체 인원 상한에 닿으면 가입 거절(429·403), 그 전에는 정상 가입', async ({ browser }) => {
    const d = await newDevice(browser);
    await d.page.goto('/me/');
    try {
      setUsage('signup', Number(E2E_WORKER.vars.MAX_SIGNUPS_PER_DAY));
      const r = await api(null, 'POST', '/api/auth/register/options', { displayName: '상한 시험' });
      expect(r.status).toBe(429);
      expect(r.body).toEqual({ error: 'signup-limit' });
      await d.page.getByLabel(/표시 이름/).fill('상한 시험');
      await d.page.getByRole('button', { name: '패스키로 가입' }).click();
      await expect(d.page.getByTestId('account-error')).toContainText('오늘 새 가입이 상한에 도달했습니다');
    } finally {
      setUsage('signup', null);
    }
    // 전체 인원 상한: 가짜 사용자로 채운 뒤 실제 패스키 가입 → 403, 사용자 행이 늘지 않음
    const now = d1<{ n: number }>('SELECT COUNT(*) AS n FROM users')[0].n;
    const fill = Number(E2E_WORKER.vars.MAX_USERS) - now;
    d1(
      `WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < ${fill}) INSERT INTO users (id, display_name, role, created_at) SELECT 'dummy-' || x, 'dummy', 'user', 0 FROM c`,
    );
    try {
      const r = await registerInPage(d.page, '인원 초과');
      expect(r).toEqual({ status: 403, body: { error: 'signup-closed' } });
      expect(d1<{ n: number }>('SELECT COUNT(*) AS n FROM users')[0].n).toBe(Number(E2E_WORKER.vars.MAX_USERS));
    } finally {
      d1("DELETE FROM users WHERE id LIKE 'dummy-%'");
    }
    expect((await registerInPage(d.page, '상한 아래')).status).toBe(200);
    await d.ctx.close();
  });

  test('재현 3: 계정 하나로 쓰기 반복 → 계정별 하루 예산(429), 같은 값을 다시 보내면 0행, 다른 계정은 영향 없음', async ({ browser }) => {
    const a = await user(browser, '쓰기 반복');
    const b = await user(browser, '옆 계정');
    // 검토의 재현 그대로(서로 다른 100개 목록 번갈아): 이제 개수 상한 413
    expect((await api(a.token, 'PUT', '/api/sync/prompts', { items: promptsOf(100, () => '가') })).body).toEqual({ error: 'too-many-prompts' });
    // 목록을 통째로 바꿔 쓰기(ID가 다른 50개) → 일괄 삭제 차단 409(검토 L-2)
    expect((await api(a.token, 'PUT', '/api/sync/prompts', { items: promptsOf(50, () => '가', 'x') })).status).toBe(200);
    expect((await api(a.token, 'PUT', '/api/sync/prompts', { items: promptsOf(50, () => '가', 'y') })).body).toEqual({ error: 'bulk-delete-blocked' });
    // 같은 ID의 본문만 바꿔 계속 쓰기 → 요청당 52행(50 + 기록 2). 예산 300행 안에서만 저장
    const statuses: number[] = [];
    for (let i = 0; i < 8; i++) statuses.push((await api(a.token, 'PUT', '/api/sync/prompts', { items: promptsOf(50, () => `판 ${i}`, 'x') })).status);
    const ok = statuses.filter((s) => s === 200).length;
    expect(ok).toBeGreaterThan(0);
    expect(statuses.slice(ok).every((s) => s === 429)).toBe(true);
    expect(quota(a.id)).toBeLessThanOrEqual(300);
    const r = await api(a.token, 'PUT', '/api/sync/prompts', { items: promptsOf(50, () => '한 번 더', 'x') });
    expect(r).toEqual({ status: 429, body: { error: 'user-write-budget' } });
    // 저장된 것은 마지막으로 성공한 판
    const saved = await api<{ prompts: { text: string }[] }>(a.token, 'GET', '/api/sync');
    expect(saved.body.prompts.every((p) => p.text === `판 ${ok - 1}`)).toBe(true);
    // 바뀐 것이 없는 PUT은 예산을 쓰지 않는다(0행)
    const q0 = quota(a.id);
    expect((await api(a.token, 'PUT', '/api/sync/prompts', { items: saved.body.prompts })).status).toBe(200);
    expect(quota(a.id)).toBe(q0);
    // 다른 계정은 그대로 저장된다
    expect((await api(b.token, 'PUT', '/api/sync/favorites', { items: ['AU-001'] })).status).toBe(200);
    await a.ctx.close();
    await b.ctx.close();
  });

  test('재현 3(전체): 사이트 전체 하루 동기화 쓰기 예산에 닿으면 429, 로그인은 따로 남는다', async ({ browser }) => {
    const u = await user(browser, '전체 예산');
    try {
      setUsage('data_writes', Number(E2E_WORKER.vars.DATA_WRITES_PER_DAY) - 10);
      expect((await api(u.token, 'PUT', '/api/sync/favorites', { items: ['AU-001', 'DA-001', 'SW-001', 'EN-011', 'IN-002', 'AI-002', 'AB-001', 'AB-002', 'AB-003', 'AB-004'] })).body).toEqual({
        error: 'daily-write-budget',
      });
      expect((await api(u.token, 'PUT', '/api/sync/favorites', { items: ['AU-001'] })).status).toBe(200); // 3행은 남은 예산 안
      // 화면: 예산이 다 찬 상태에서 즐겨찾기를 빼면 → 이 브라우저에는 반영, 서버는 그대로, 정직한 안내
      setUsage('data_writes', Number(E2E_WORKER.vars.DATA_WRITES_PER_DAY));
      await u.page.goto('/me/');
      await expect(u.page.getByTestId('fav-list')).toContainText('AU-001');
      await u.page.getByRole('button', { name: /AU-001.*즐겨찾기 해제|즐겨찾기 해제/ }).first().click();
      await expect(u.page.getByTestId('account-error')).toContainText('사이트 전체의 서버 저장 한도');
      await expect(u.page.getByTestId('fav-list')).toHaveCount(0);
      expect((await api<{ favorites: string[] }>(u.token, 'GET', '/api/sync')).body.favorites).toEqual(['AU-001']);
      // 로그인 처리 예산은 따로라 로그아웃·재로그인은 된다
      expect((await api(u.token, 'GET', '/api/me')).status).toBe(200);
    } finally {
      setUsage('data_writes', null);
    }
    await u.ctx.close();
  });

  test('재현 4: 계정당 저장 상한 — 2만 자 × 100개는 413, 최대치(합계 6만 자)는 저장되고 DB 크기는 계정당 200 KB 아래', async ({ browser }) => {
    const u = await user(browser, '용량');
    const put = (items: unknown) => api(u.token, 'PUT', '/api/sync/prompts', { items });
    // 검토 재현(한글 2만 자 × 100개 ≈ 6 MB): 길이 헤더만 보고 본문을 받기 전에 413(동기화 본문 상한 512 KB)
    const huge = Buffer.from(JSON.stringify({ items: promptsOf(100, () => '가'.repeat(20_000)) }));
    const early = await rawPost('/api/sync/prompts', { cookie: `${SESSION_COOKIE}=${u.token}`, 'content-length': String(huge.length) }, [huge.subarray(0, 64 * 1024)], 'PUT');
    expect(early).toEqual({ status: 413, body: JSON.stringify({ error: 'too-large' }) });
    expect(d1<{ n: number }>(`SELECT COUNT(*) AS n FROM prompts WHERE user_id = ${q(u.id)}`)[0].n).toBe(0);
    expect((await put([P('one', '가'.repeat(LIM.promptText + 1))])).body).toEqual({ error: 'prompt-too-long' });
    expect((await put(promptsOf(LIM.prompts + 1, () => '가'))).body).toEqual({ error: 'too-many-prompts' });
    const n = Math.floor(LIM.promptTotal / LIM.promptText);
    const full = [...promptsOf(n, () => '가'.repeat(LIM.promptText)), P('rest', '가'.repeat(LIM.promptTotal - n * LIM.promptText))];
    expect((await put([...full, P('over', '가')])).body).toEqual({ error: 'prompts-too-large' });
    expect((await put(full)).status).toBe(200);
    const bytes = d1<{ b: number }>(`SELECT SUM(LENGTH(CAST(text AS BLOB))) AS b FROM prompts WHERE user_id = ${q(u.id)}`)[0].b;
    expect(bytes).toBe(LIM.promptTotal * 3);
    expect(bytes).toBeLessThan(200 * 1024);
    expect((await api(u.token, 'PUT', '/api/sync/favorites', { items: Array.from({ length: LIM.favorites + 1 }, (_, i) => `AB-${String(i).padStart(3, '0')}`) })).body).toEqual({
      error: 'too-many-favorites',
    });
    await u.ctx.close();
  });

  test('화면: 로그인 전 기록이 계정 상한을 넘으면 합치지 않고 안내, 줄이면 "다시 동기화"로 합쳐진다', async ({ browser }) => {
    const d = await newDevice(browser);
    await d.page.goto('/me/');
    await d.page.evaluate((items) => localStorage.setItem('cxg:prompts', JSON.stringify(items)), promptsOf(LIM.prompts + 2, (i) => `로컬 ${i}`, 'local'));
    await signUpUi(d.page, '많은 로컬');
    await expect(d.page.getByTestId('account-error')).toContainText('50개까지');
    const token = await sid(d.ctx);
    expect((await api<{ prompts: unknown[] }>(token, 'GET', '/api/sync')).body.prompts).toHaveLength(0);
    await d.page.getByRole('button', { name: 'local-0 삭제', exact: true }).click();
    await d.page.getByRole('button', { name: 'local-1 삭제', exact: true }).click();
    await d.page.getByRole('button', { name: '다시 동기화' }).click();
    await expect(d.page.getByTestId('account-error')).toHaveCount(0);
    expect((await api<{ prompts: unknown[] }>(token, 'GET', '/api/sync')).body.prompts).toHaveLength(LIM.prompts);
    await d.ctx.close();
  });
});

test.describe('M-1 사이트 주소 고정', () => {
  test('사이트 주소가 아닌 호스트로 온 가입·로그인·개인 요청은 거절, 그 주소의 화면은 로그인 불가로 표시', async ({ browser }) => {
    const other = (method: string, path: string, body?: unknown) =>
      fetch(OTHER_HOST + path, { method, headers: { origin: OTHER_HOST, 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
    for (const [m, p, b] of [
      ['POST', '/api/auth/register/options', { displayName: '다른 호스트' }],
      ['POST', '/api/auth/login/options', {}],
      ['GET', '/api/me'],
    ] as [string, string, unknown?][]) {
      const r = await other(m, p, b);
      expect(r.status, p).toBe(400);
      expect(await r.json()).toEqual({ error: 'wrong-host' });
    }
    expect(await (await fetch(OTHER_HOST + '/api/health')).json()).toMatchObject({ server: true, db: true, login: false });
    const d = await newDevice(browser);
    await d.page.goto(OTHER_HOST + '/me/');
    await expect(panel(d.page)).toHaveAttribute('data-state', 'no-login');
    await expect(d.page.getByRole('button', { name: '로그인 (준비 중)' })).toBeDisabled();
    // 사이트 주소의 패스키 옵션은 rpID가 설정값
    const o = await api<{ rp: { id: string } }>(null, 'POST', '/api/auth/register/options', { displayName: 'rp' });
    expect(o.body.rp.id).toBe('localhost');
    await d.ctx.close();
  });
});

test.describe('낮음 L-1~L-5', () => {
  test('L-1: 같은 로그인 응답을 동시에·다시 보내면 한 번만 성공', async ({ browser }) => {
    const u = await user(browser, '재전송');
    await api(u.token, 'POST', '/api/auth/logout', {});
    const statuses = await u.page.evaluate(async () => {
      const post = (p: string, body: unknown) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const o = await (await post('/api/auth/login/options', {})).json();
      const PKC = PublicKeyCredential as unknown as { parseRequestOptionsFromJSON(o: unknown): PublicKeyCredentialRequestOptions };
      const cred = (await navigator.credentials.get({ publicKey: PKC.parseRequestOptionsFromJSON(o) })) as PublicKeyCredential & { toJSON(): unknown };
      const body = cred.toJSON();
      const both = await Promise.all([post('/api/auth/login/verify', body), post('/api/auth/login/verify', body)]);
      const again = await post('/api/auth/login/verify', body);
      return [...both.map((r) => r.status).sort(), again.status];
    });
    expect(statuses).toEqual([200, 400, 400]);
    await u.ctx.close();
  });

  test('L-2: items가 없거나 형식이 틀린 PUT은 400이고 저장된 값은 그대로', async ({ browser }) => {
    const u = await user(browser, '형식');
    expect((await api(u.token, 'PUT', '/api/sync/favorites', { items: ['AU-001', 'DA-001'] })).status).toBe(200);
    for (const [kind, body] of [
      ['favorites', {}],
      ['favorites', { items: 'AU-001' }],
      ['progress', { items: [] }],
      ['prompts', { items: null }],
    ] as [string, unknown][]) {
      const r = await api(u.token, 'PUT', `/api/sync/${kind}`, body);
      expect(r, `${kind} ${JSON.stringify(body)}`).toEqual({ status: 400, body: { error: 'bad-items' } });
    }
    expect((await api<{ favorites: string[] }>(u.token, 'GET', '/api/sync')).body.favorites.sort()).toEqual(['AU-001', 'DA-001']);
    await u.ctx.close();
  });

  test('L-3: __Host- 세션 쿠키, 모든 기기에서 로그아웃, 정기 정리가 만료 세션·오래된 기록을 지움', async ({ browser }) => {
    test.setTimeout(90_000); // wrangler d1 execute를 여러 번 띄운다(관리자 보안 검토 L-7)
    const a = await user(browser, '여러 기기');
    const b = await newDevice(browser);
    await copyPasskeys(a, b);
    await b.page.goto('/me/');
    await b.page.getByRole('button', { name: '패스키로 로그인' }).click();
    await expect(panel(b.page)).toHaveAttribute('data-state', 'signed-in');
    const tokenB = await sid(b.ctx);
    await b.page.getByRole('button', { name: '모든 기기에서 로그아웃' }).click();
    await expect(panel(b.page)).toHaveAttribute('data-state', 'signed-out');
    for (const t of [a.token, tokenB]) expect((await api(t, 'GET', '/api/me')).status).toBe(401);
    // 정기 정리: 만료 세션·10분 지난 사용 챌린지·7일 지난 사용량·보관 기간(1년) 지난 감사 기록 삭제, 최근 것은 남김
    d1(`INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES ('old-session', ${q(a.id)}, 0, 1)`);
    d1("INSERT INTO used_challenges (challenge_hash, used_at) VALUES ('old-challenge', 0)");
    d1("INSERT INTO usage_daily (day, kind, n) VALUES ('2000-01-01', 'signup', 1)");
    d1(`INSERT INTO audit_log (actor_id, action, at) VALUES (${q(a.id)}, 'old-event', 0)`);
    expect(await runScheduled()).toBe(200);
    await expect
      .poll(() =>
        d1<{ n: number }>(
          "SELECT (SELECT COUNT(*) FROM sessions WHERE token_hash = 'old-session') + (SELECT COUNT(*) FROM used_challenges WHERE challenge_hash = 'old-challenge') + (SELECT COUNT(*) FROM usage_daily WHERE day = '2000-01-01') + (SELECT COUNT(*) FROM audit_log WHERE action = 'old-event') AS n",
        )[0].n,
      )
      .toBe(0);
    expect(d1<{ n: number }>(`SELECT COUNT(*) AS n FROM audit_log WHERE actor_id = ${q(a.id)} AND action = 'register'`)[0].n).toBe(1);
    await a.ctx.close();
    await b.ctx.close();
  });

  test('L-4: 길이 헤더 없는 큰 본문(청크 전송)도 상한(로그인 전 16 KB)에서 끝까지 받지 않고 413', async () => {
    // 64 KB를 4 KB 조각으로 보내되 끝을 알리지 않는다: 서버가 다 읽으려 하면 응답이 오지 않는다
    const r = await rawPost('/api/auth/register/options', { 'transfer-encoding': 'chunked' }, Array.from({ length: 16 }, () => Buffer.alloc(4096, 'x')));
    expect(r).toEqual({ status: 413, body: JSON.stringify({ error: 'too-large' }) });
  });

  test('L-5: 가입·로그인 모두 사용자 확인(지문·PIN) 필수', async () => {
    const reg = await api<{ authenticatorSelection: { userVerification: string } }>(null, 'POST', '/api/auth/register/options', { displayName: 'uv' });
    expect(reg.body.authenticatorSelection.userVerification).toBe('required');
    const login = await api<{ userVerification: string }>(null, 'POST', '/api/auth/login/options', {});
    expect(login.body.userVerification).toBe('required');
  });
});

test.describe('재확인 R-1~R-4', () => {
  const guides = (k: number) => Array.from({ length: 10 }, (_, i) => `AB-${String((k * 10 + i) % 1000).padStart(3, '0')}`);

  test('R-1: 계정 하나가 서로 다른 목록을 동시 20건씩 4묶음 → 계정이 쓴 행이 예산 이하, 전체·계정 카운터가 같은 수를 센다', async ({ browser }) => {
    const u = await user(browser, '동시 요청');
    const q0 = quota(u.id);
    const before = usageNow('data_writes');
    const statuses: number[] = [];
    for (let round = 0; round < 4; round++) {
      const rs = await Promise.all(Array.from({ length: 20 }, (_, i) => api(u.token, 'PUT', '/api/sync/favorites', { items: guides(round * 20 + i) })));
      statuses.push(...rs.map((r) => r.status));
    }
    const written = usageNow('data_writes') - before;
    const q1 = quota(u.id);
    // 검토 재현에서는 예산 300에 1,040행(계정 카운터 278) — 이제 예약 합계가 예산을 넘을 수 없다
    expect(q1).toBeLessThanOrEqual(Number(E2E_WORKER.vars.USER_WRITES_PER_DAY));
    expect(written).toBe(q1 - q0);
    expect(statuses.filter((s) => s === 200).length).toBeGreaterThan(0);
    expect(statuses.filter((s) => s === 429).length).toBeGreaterThan(0);
    expect(statuses.every((s) => s === 200 || s === 429)).toBe(true);
    await u.ctx.close();
  });

  test('R-1(로그인): 계정 예산이 남지 않으면 로그인도 예약에서 거절(429), 세션이 생기지 않음', async ({ browser }) => {
    const u = await user(browser, '로그인 예산');
    await api(u.token, 'POST', '/api/auth/logout', {});
    d1(`UPDATE users SET quota_writes = ${Number(E2E_WORKER.vars.USER_WRITES_PER_DAY) - 5} WHERE id = ${q(u.id)}`);
    const sessions = () => d1<{ n: number }>(`SELECT COUNT(*) AS n FROM sessions WHERE user_id = ${q(u.id)}`)[0].n;
    const s0 = sessions();
    await u.page.goto('/me/');
    await u.page.getByRole('button', { name: '패스키로 로그인' }).click();
    await expect(u.page.getByTestId('account-error')).toContainText('로그인·저장 횟수가 상한');
    expect(sessions()).toBe(s0);
    expect(quota(u.id)).toBe(Number(E2E_WORKER.vars.USER_WRITES_PER_DAY) - 5);
    await u.ctx.close();
  });

  test('R-3: 전체 하루 예산을 30행 남기고 동시 20건(각 12행 이상) → 2건 이하만 성공, 전체 사용량이 상한을 넘지 않음', async ({ browser }) => {
    const u = await user(browser, '전체 동시');
    const cap = Number(E2E_WORKER.vars.DATA_WRITES_PER_DAY);
    try {
      setUsage('data_writes', cap - 30);
      const rs = await Promise.all(Array.from({ length: 20 }, (_, i) => api(u.token, 'PUT', '/api/sync/favorites', { items: guides(500 + i) })));
      const ok = rs.filter((r) => r.status === 200).length;
      expect(ok).toBeLessThanOrEqual(2);
      expect(ok).toBeGreaterThan(0);
      expect(usageNow('data_writes')).toBeLessThanOrEqual(cap);
      // 거절은 모두 예산 429. 먼저 성공한 요청이 있으면 뒤 요청은 지우기+넣기(22행)가 되어 계정 예산(300)에 먼저 걸리기도 한다
      const refused = new Set(rs.filter((r) => r.status !== 200).map((r) => `${r.status} ${(r.body as { error: string }).error}`));
      expect(refused.has('429 daily-write-budget')).toBe(true);
      expect([...refused].every((c) => c === '429 daily-write-budget' || c === '429 user-write-budget')).toBe(true);
    } finally {
      setUsage('data_writes', null);
    }
    await u.ctx.close();
  });

  test('R-2: 같은 IP는 하루 가입 3명(시험값)까지, 다른 IP는 영향 없음, DB에는 원문 IP가 없고 하루 가명만', async ({ browser }) => {
    const ip = '203.0.113.200';
    const d = await newDevice(browser, ip);
    await d.page.goto('/me/');
    for (let i = 0; i < Number(E2E_WORKER.vars.MAX_SIGNUPS_PER_IP_PER_DAY); i++) expect((await registerInPage(d.page, `같은 IP ${i}`)).status).toBe(200);
    expect(await registerInPage(d.page, '같은 IP 초과')).toEqual({ status: 429, body: { error: 'signup-ip-limit' } });
    // 화면 안내
    await d.page.goto('/me/');
    await d.page.getByRole('button', { name: '로그아웃', exact: true }).click();
    await d.page.getByLabel(/표시 이름/).fill('화면에서 초과');
    await d.page.getByRole('button', { name: '패스키로 가입' }).click();
    await expect(d.page.getByTestId('account-error')).toContainText('이 네트워크에서 오늘 가입이 많아');
    // 다른 IP는 그대로 가입
    const other = await newDevice(browser, '203.0.113.201');
    await other.page.goto('/me/');
    expect((await registerInPage(other.page, '다른 IP')).status).toBe(200);
    const rows = d1<{ kind: string; n: number }>("SELECT kind, n FROM usage_daily WHERE kind LIKE 'signup-ip:%'");
    expect(rows.some((r) => r.n === Number(E2E_WORKER.vars.MAX_SIGNUPS_PER_IP_PER_DAY))).toBe(true);
    expect(rows.every((r) => /^signup-ip:[A-Za-z0-9_-]{22}$/.test(r.kind))).toBe(true);
    expect(JSON.stringify(d1('SELECT * FROM usage_daily'))).not.toContain('203.0.113');
    await d.ctx.close();
    await other.ctx.close();
  });

  test('R-2a: IPv6는 /64로 묶어 센다 — 같은 /64 안에서 주소를 바꿔도 상한, 다른 /64는 영향 없음', async ({ browser }) => {
    const cap = Number(E2E_WORKER.vars.MAX_SIGNUPS_PER_IP_PER_DAY);
    const devices = [];
    for (let i = 1; i <= cap; i++) {
      const d = await newDevice(browser, `2001:db8:aaaa:1::${i.toString(16)}`);
      devices.push(d);
      await d.page.goto('/me/');
      expect((await registerInPage(d.page, `IPv6 ${i}`)).status, `2001:db8:aaaa:1::${i}`).toBe(200);
    }
    const same = await newDevice(browser, '2001:db8:aaaa:1:ffff:ffff:ffff:fffe');
    await same.page.goto('/me/');
    expect(await registerInPage(same.page, '같은 /64')).toEqual({ status: 429, body: { error: 'signup-ip-limit' } });
    const other = await newDevice(browser, '2001:db8:aaaa:2::1');
    await other.page.goto('/me/');
    expect((await registerInPage(other.page, '다른 /64')).status).toBe(200);
    expect(JSON.stringify(d1('SELECT * FROM usage_daily'))).not.toContain('2001:db8');
    for (const d of [...devices, same, other]) await d.ctx.close();
  });

  test('R-4a: /api/health가 서명 키 출처를 알린다(값은 없음)', async ({ request }) => {
    const h = await (await request.get('/api/health')).json();
    expect(h.signingKey).toBe('secret');
    expect(JSON.stringify(h)).not.toContain(E2E_WORKER.vars.CHALLENGE_KEY);
  });

  test('R-4: Workers Secret(CHALLENGE_KEY)이 있으면 그 키로 서명하고 D1에 키를 만들지 않는다', async () => {
    const r = await fetch(BASE + '/api/auth/login/options', { method: 'POST', headers: { origin: BASE, 'content-type': 'application/json' }, body: '{}' });
    expect(r.status).toBe(200);
    const cookie = r.headers.getSetCookie().find((c) => c.startsWith('__Secure-chal='));
    expect(cookie).toBeTruthy();
    const [body, sig] = cookie!.split(';')[0].slice('__Secure-chal='.length).split('.');
    expect(createHmac('sha256', E2E_WORKER.vars.CHALLENGE_KEY).update(body).digest('base64url')).toBe(sig);
    expect(d1<{ n: number }>("SELECT COUNT(*) AS n FROM app_config WHERE key = 'challenge_key'")[0].n).toBe(0);
  });
});
