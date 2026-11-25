// 서버 API 처리기(src/server/api.ts) 단위 시험 — Cloudflare 없이 가짜 D1로.
// 실제 D1·패스키·세션을 쓰는 권한 시험 8종은 tests/e2e-worker(wrangler dev)에서 한다. 여기서는 경로·출처·본문 검사 순서만 본다.
import { describe, expect, it } from 'vitest';
import { handleApi } from '@/server/api';
import type { D1Database } from '@/server/d1';

/** 'SELECT 1'에만 답하고 나머지 조회는 빈 결과(= 세션 없음) */
const fakeDb = (ok: boolean): D1Database =>
  ({
    prepare: (sql: string) => ({
      bind() {
        return this;
      },
      first: async () => {
        if (!ok) throw new Error('db down');
        return sql.startsWith('SELECT 1') ? { ok: 1 } : null;
      },
      all: async () => ({ results: [], success: true }),
      run: async () => ({ results: [], success: true }),
    }),
    batch: async () => [],
  }) as unknown as D1Database;

const ORIGIN = 'http://localhost';
const get = (path: string, env = {}, headers: Record<string, string> = {}) => handleApi(new Request(ORIGIN + path, { headers }), env);
const send = (method: string, path: string, headers: Record<string, string>, body = '{}') => handleApi(new Request(ORIGIN + path, { method, headers, body }), { DB: fakeDb(true) });
const JSON_SAME = { origin: ORIGIN, 'content-type': 'application/json' };

describe('/api/health', () => {
  it('서버가 있으면 server:true, DB 상태를 알려 준다', async () => {
    const r = await get('/api/health', { DB: fakeDb(true) });
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ ok: true, server: true, db: true });
    expect(r.headers.get('x-content-type-options')).toBe('nosniff');
    expect(r.headers.get('cache-control')).toBe('no-store');
    expect(r.headers.get('content-security-policy')).toContain("default-src 'none'");
  });
  it('DB 바인딩이 없거나 실패하면 db:false', async () => {
    expect(await (await get('/api/health')).json()).toMatchObject({ db: false });
    expect(await (await get('/api/health', { DB: fakeDb(false) })).json()).toMatchObject({ db: false });
  });
  it('없는 API는 JSON 404', async () => {
    const r = await get('/api/nope');
    expect(r.status).toBe(404);
    expect(await r.json()).toEqual({ error: 'not-found' });
  });
});

describe('개인 API 기본 검사', () => {
  it('DB가 없으면 503(화면은 로컬 모드로 물러남)', async () => {
    expect((await get('/api/me')).status).toBe(503);
  });
  it('세션이 없으면 401 — 내 정보·동기화·내보내기·관리자', async () => {
    for (const p of ['/api/me', '/api/sync', '/api/me/export', '/api/admin/audit']) {
      const r = await get(p, { DB: fakeDb(true) });
      expect(r.status, p).toBe(401);
      expect(await r.json()).toEqual({ error: 'login-required' });
    }
    expect((await send('PUT', '/api/sync/favorites', JSON_SAME, '{"items":[]}')).status).toBe(401);
    expect((await send('DELETE', '/api/me', JSON_SAME)).status).toBe(401);
  });
  it('위조 세션 쿠키도 401', async () => {
    expect((await get('/api/me', { DB: fakeDb(true) }, { cookie: 'sid=forged-token' })).status).toBe(401);
    expect((await get('/api/me', { DB: fakeDb(true) }, { cookie: 'sid=' + 'x'.repeat(500) })).status).toBe(401);
  });
  it('상태 변경 요청: 다른 출처·출처 없음은 403, JSON이 아니면 415 (세션 확인보다 먼저)', async () => {
    expect((await send('POST', '/api/auth/login/options', { 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('POST', '/api/auth/login/options', { origin: 'https://evil.example', 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('DELETE', '/api/me', { origin: 'https://evil.example', 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('POST', '/api/sync/merge', { origin: ORIGIN, 'content-type': 'text/plain' })).status).toBe(415);
    expect((await send('POST', '/api/sync/merge', { origin: ORIGIN, 'content-type': 'application/x-www-form-urlencoded' }, 'a=1')).status).toBe(415);
  });
  it('가입: 이름이 없으면 400, 깨진 JSON은 400, 너무 큰 본문은 413', async () => {
    expect(await (await send('POST', '/api/auth/register/options', JSON_SAME, '{"displayName":"   "}')).json()).toEqual({ error: 'display-name-required' });
    expect((await send('POST', '/api/auth/register/options', JSON_SAME, '{bad')).status).toBe(400);
    expect((await send('POST', '/api/auth/register/options', JSON_SAME, JSON.stringify({ displayName: 'x'.repeat(2_600_000) }))).status).toBe(413);
  });
  it('허용되지 않은 메서드는 404', async () => {
    expect((await send('POST', '/api/me', JSON_SAME)).status).toBe(404);
    expect((await get('/api/auth/logout', { DB: fakeDb(true) })).status).toBe(404);
  });
});
