// 권한 시험 8종(docs/SECURITY_DATA_MODEL.md §4, D1·API 기준). 실제 Worker·D1(로컬)·패스키로, 브라우저 밖에서 요청을 직접 만들어 시험한다.
// 규칙: 모든 개인 쿼리는 세션의 user_id로만 범위를 정한다 · 역할은 DB에서만 · 상태 변경은 같은 출처 + JSON만.
import { expect, test, type Browser } from '@playwright/test';
import { api, BASE, d1, newDevice, q, sid, signUpUi } from './helpers';

type Sync = { favorites: string[]; progress: Record<string, boolean>; prompts: { id: string; title: string; text: string }[] };

/** UI로 가입한 사용자: 세션 토큰과 ID */
async function user(browser: Browser, name: string) {
  const d = await newDevice(browser);
  await signUpUi(d.page, name);
  const token = await sid(d.ctx);
  const me = await api<{ user: { id: string; role: string } }>(token, 'GET', '/api/me');
  return { ...d, token, id: me.body.user.id, role: me.body.user.role };
}

const PROMPT = (id: string, text: string) => ({ id, title: text, tool: 'codex', text, createdAt: '2026-11-21T00:00:00.000Z' });

test.describe('권한 시험 8종', () => {
  test('1. 로그인하지 않으면 개인·관리자 API는 401', async () => {
    for (const [m, p, body] of [
      ['GET', '/api/me'],
      ['GET', '/api/sync'],
      ['GET', '/api/me/export'],
      ['GET', '/api/admin/audit'],
      ['POST', '/api/sync/merge', { favorites: ['AU-001'] }],
      ['PUT', '/api/sync/favorites', { items: ['AU-001'] }],
      ['PUT', '/api/sync/prompts', { items: [] }],
      ['DELETE', '/api/me', {}],
    ] as [string, string, unknown?][]) {
      const r = await api(null, m, p, body);
      expect(r.status, `${m} ${p}`).toBe(401);
      expect(r.body).toEqual({ error: 'login-required' });
    }
  });

  test('2·3. 다른 계정의 데이터는 읽을 수도, 고치거나 지울 수도 없다', async ({ browser }) => {
    const a = await user(browser, '사용자 A');
    const b = await user(browser, '사용자 B');
    expect((await api(a.token, 'PUT', '/api/sync/favorites', { items: ['AU-001', 'DA-001'] })).status).toBe(200);
    expect((await api(a.token, 'PUT', '/api/sync/prompts', { items: [PROMPT('prompt-shared', 'A의 비밀 프롬프트')] })).status).toBe(200);

    // 읽기: B에게는 B의 것만. 주소·본문에 A의 ID를 넣어도 무시(세션의 user_id만 씀)
    for (const path of ['/api/sync', `/api/sync?user_id=${a.id}`, `/api/sync?userId=${a.id}`]) {
      const s = await api<Sync>(b.token, 'GET', path);
      expect(s.status).toBe(200);
      expect(s.body).toEqual({ favorites: [], progress: {}, prompts: [] });
    }
    const ex = await api(b.token, 'GET', `/api/me/export?id=${a.id}`);
    expect(JSON.stringify(ex.body)).not.toContain('A의 비밀 프롬프트');
    expect(JSON.stringify(ex.body)).not.toContain(a.id);
    expect((await api(b.token, 'GET', `/api/users/${a.id}`)).status).toBe(404);

    // 고치기: 같은 프롬프트 ID로 덮어쓰기·빈 목록으로 지우기·user_id 끼워 넣기 → A는 그대로
    expect((await api(b.token, 'PUT', '/api/sync/prompts', { userId: a.id, user_id: a.id, items: [PROMPT('prompt-shared', 'B가 덮어씀')] })).status).toBe(200);
    expect((await api(b.token, 'PUT', '/api/sync/favorites', { user_id: a.id, items: [] })).status).toBe(200);
    expect((await api(b.token, 'POST', '/api/sync/merge', { user_id: a.id, favorites: ['SW-001'] })).status).toBe(200);
    const sa = await api<Sync>(a.token, 'GET', '/api/sync');
    expect(sa.body.favorites.sort()).toEqual(['AU-001', 'DA-001']);
    expect(sa.body.prompts.map((p) => p.text)).toEqual(['A의 비밀 프롬프트']);
    expect((await api<Sync>(b.token, 'GET', '/api/sync')).body.prompts.map((p) => p.text)).toEqual(['B가 덮어씀']);

    // 지우기: B가 A의 ID를 넣어 계정 삭제 → B만 지워짐
    expect((await api(b.token, 'DELETE', '/api/me', { id: a.id, user_id: a.id })).status).toBe(200);
    expect((await api(a.token, 'GET', '/api/me')).status).toBe(200);
    expect((await api<Sync>(a.token, 'GET', '/api/sync')).body.favorites).toHaveLength(2);
    expect(d1<{ n: number }>(`SELECT COUNT(*) AS n FROM users WHERE id = ${q(b.id)}`)[0].n).toBe(0);
    await a.ctx.close();
    await b.ctx.close();
  });

  test('4. 일반 사용자는 관리자 API에서 403', async ({ browser }) => {
    const u = await user(browser, '일반 사용자');
    const r = await api(u.token, 'GET', '/api/admin/audit');
    expect(r.status).toBe(403);
    expect(r.body).toEqual({ error: 'forbidden' });
    await u.ctx.close();
  });

  test('5. 브라우저가 보낸 역할 값은 무시된다(가입 요청·쿠키·헤더·저장소)', async ({ browser }) => {
    const d = await newDevice(browser);
    await d.page.goto('/me/');
    // 가입 요청 본문에 role: 'admin'을 넣어 직접 가입(브라우저 기본 WebAuthn API)
    const status = await d.page.evaluate(async () => {
      const post = (p: string, body: unknown) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const o = await (await post('/api/auth/register/options', { displayName: '역할 조작', role: 'admin', isAdmin: true })).json();
      const PKC = PublicKeyCredential as unknown as { parseCreationOptionsFromJSON(o: unknown): PublicKeyCredentialCreationOptions };
      const cred = (await navigator.credentials.create({ publicKey: PKC.parseCreationOptionsFromJSON(o) })) as PublicKeyCredential & { toJSON(): Record<string, unknown> };
      const v = await post('/api/auth/register/verify', { ...cred.toJSON(), role: 'admin' });
      localStorage.setItem('role', 'admin');
      return v.status;
    });
    expect(status).toBe(200);
    const token = await sid(d.ctx);
    const me = await api<{ user: { role: string } }>(token, 'GET', '/api/me');
    expect(me.body.user.role).toBe('user');
    const tampered: Record<string, string>[] = [{ cookie: `sid=${token}; role=admin; isAdmin=true` }, { 'x-role': 'admin', 'x-user-role': 'admin' }, { authorization: 'Bearer admin' }];
    for (const extra of tampered) {
      expect((await api(token, 'GET', '/api/admin/audit', undefined, extra)).status).toBe(403);
    }
    // 브라우저 안에서 같은 시도
    expect(await d.page.evaluate(async () => (await fetch('/api/admin/audit', { headers: { 'x-role': 'admin' } })).status)).toBe(403);
    await d.ctx.close();
  });

  test('6. 다른 출처·출처 없음·JSON 아닌 상태 변경 요청은 세션이 있어도 거부되고 아무것도 바뀌지 않는다', async ({ browser }) => {
    const u = await user(browser, '출처 시험');
    expect((await api(u.token, 'PUT', '/api/sync/favorites', { items: ['AU-001'] })).status).toBe(200);
    const cases: [Record<string, string>, number, string][] = [
      [{ origin: 'https://evil.example' }, 403, 'bad-origin'],
      [{ origin: 'http://127.0.0.1:4399' }, 403, 'bad-origin'], // 같은 서버라도 출처가 다르면 거부
      [{ origin: '' }, 403, 'bad-origin'],
      [{ 'content-type': 'text/plain' }, 415, 'json-only'],
      [{ 'content-type': 'application/x-www-form-urlencoded' }, 415, 'json-only'],
    ];
    for (const [h, status, code] of cases) {
      for (const [m, p, body] of [
        ['PUT', '/api/sync/favorites', { items: [] }],
        ['POST', '/api/sync/merge', { favorites: ['SW-001'] }],
        ['DELETE', '/api/me', {}],
        ['POST', '/api/auth/logout', {}],
      ] as [string, string, unknown][]) {
        const r = await api(u.token, m, p, body, h);
        expect(r.status, `${m} ${p} ${JSON.stringify(h)}`).toBe(status);
        expect(r.body).toEqual({ error: code });
      }
    }
    expect((await api<Sync>(u.token, 'GET', '/api/sync')).body.favorites).toEqual(['AU-001']);
    expect((await api(u.token, 'GET', '/api/me')).status).toBe(200);
    // 다른 사이트에서 보낸 요청에는 세션 쿠키가 붙지 않는다(SameSite=Lax) — 다른 출처 페이지에서 시도
    const evil = await u.ctx.newPage();
    await evil.goto(BASE.replace('localhost', '127.0.0.1') + '/');
    const sent = await evil.evaluate(async (target) => {
      try {
        await fetch(target + '/api/sync/favorites', { method: 'PUT', mode: 'no-cors', credentials: 'include', headers: { 'content-type': 'text/plain' }, body: '{"items":[]}' });
        return 'sent';
      } catch {
        return 'blocked';
      }
    }, BASE);
    expect(['sent', 'blocked']).toContain(sent);
    expect((await api<Sync>(u.token, 'GET', '/api/sync')).body.favorites).toEqual(['AU-001']);
    await u.ctx.close();
  });

  test('7. 위조·만료 세션은 401', async ({ browser }) => {
    for (const forged of ['forged', 'A'.repeat(43), 'x'.repeat(500), "' OR 1=1 --"]) {
      expect((await api(forged, 'GET', '/api/me')).status, forged).toBe(401);
    }
    const u = await user(browser, '만료 시험');
    expect((await api(u.token, 'GET', '/api/me')).status).toBe(200);
    // DB에는 토큰 원문이 없고 해시만 있다
    const rows = d1<{ token_hash: string }>(`SELECT token_hash FROM sessions WHERE user_id = ${q(u.id)}`);
    expect(rows.length).toBe(1);
    expect(rows[0].token_hash).not.toBe(u.token);
    expect((await api(rows[0].token_hash, 'GET', '/api/me')).status).toBe(401);
    d1(`UPDATE sessions SET expires_at = 0 WHERE user_id = ${q(u.id)}`);
    expect((await api(u.token, 'GET', '/api/me')).status).toBe(401);
    expect((await api(u.token, 'GET', '/api/sync')).status).toBe(401);
    await u.ctx.close();
  });

  test('8. 로그아웃·삭제 후 세션 재사용 불가 + 관리자는 DB에서만 지정(감사 로그)', async ({ browser }) => {
    const u = await user(browser, '관리자 후보');
    expect((await api(u.token, 'GET', '/api/admin/audit')).status).toBe(403);
    // 운영자가 DB에서만 관리자 지정(wrangler d1 execute) → 그때부터 200
    d1(`UPDATE users SET role = 'admin' WHERE id = ${q(u.id)}`);
    const audit = await api<{ audit: { actor_id: string; action: string }[] }>(u.token, 'GET', '/api/admin/audit');
    expect(audit.status).toBe(200);
    expect(audit.body.audit.filter((x) => x.actor_id === u.id).map((x) => x.action)).toContain('register');
    expect(JSON.stringify(audit.body)).not.toMatch(/token|public_key|challenge/);
    // 감사 로그는 관리자도 고치거나 지울 수 없다(그런 API가 없음)
    for (const m of ['PUT', 'PATCH', 'DELETE', 'POST']) expect((await api(u.token, m, '/api/admin/audit', {})).status, m).toBe(404);

    // 로그아웃 → 같은 토큰 재사용 불가(관리자 API 포함)
    expect((await api(u.token, 'POST', '/api/auth/logout', {})).status).toBe(200);
    for (const p of ['/api/me', '/api/sync', '/api/admin/audit']) expect((await api(u.token, 'GET', p)).status, p).toBe(401);

    // 다시 로그인한 뒤 계정 삭제 → 그 토큰도 재사용 불가, 감사 로그에 삭제 기록
    const again = await newDevice(browser);
    const creds = await u.cdp.send('WebAuthn.getCredentials', { authenticatorId: u.authenticatorId });
    for (const credential of creds.credentials) await again.cdp.send('WebAuthn.addCredential', { authenticatorId: again.authenticatorId, credential });
    await again.page.goto('/me/');
    await again.page.getByRole('button', { name: '패스키로 로그인' }).click();
    await expect(again.page.getByTestId('account-panel')).toHaveAttribute('data-state', 'signed-in');
    const t2 = await sid(again.ctx);
    expect((await api(t2, 'DELETE', '/api/me', {})).status).toBe(200);
    for (const p of ['/api/me', '/api/sync', '/api/me/export', '/api/admin/audit']) expect((await api(t2, 'GET', p)).status, p).toBe(401);
    const log = d1<{ action: string }>(`SELECT action FROM audit_log WHERE actor_id = ${q(u.id)} ORDER BY id`).map((r) => r.action);
    expect(log).toEqual(['register', 'login', 'delete-account']);
    await u.ctx.close();
    await again.ctx.close();
  });
});
