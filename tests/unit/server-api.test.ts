// 서버 API 처리기(src/server/api.ts) 단위 시험 — Cloudflare 없이 가짜 D1로.
// 실제 D1·패스키·세션을 쓰는 권한 시험 8종·남용 방지는 tests/e2e-worker(wrangler dev)에서 한다. 여기서는 경로·호스트·출처·본문 검사 순서만 본다.
import { describe, expect, it } from 'vitest';
import { handleApi, type ApiEnv } from '@/server/api';
import type { D1Database } from '@/server/d1';
import { readJson } from '@/server/http';
import { runMaintenance } from '@/server/maintenance';

/** 'SELECT 1'에만 답하고 나머지 조회는 빈 결과(= 세션 없음). 실행한 SQL을 기록 */
const fakeDb = (ok: boolean, log: string[] = []): D1Database =>
  ({
    prepare: (sql: string) => {
      log.push(sql);
      return {
        bind() {
          return this;
        },
        first: async () => {
          if (!ok) throw new Error('db down');
          if (sql.includes('FROM app_config')) return { value: 'A'.repeat(43) }; // 챌린지 서명 키(이미 있음)
          return sql.startsWith('SELECT 1') ? { ok: 1 } : null;
        },
        all: async () => ({ results: [], success: true }),
        run: async () => ({ results: [], success: true }),
      };
    },
    batch: async (st: unknown[]) => st.map(() => ({ results: [], success: true, meta: { changes: 2 } })),
  }) as unknown as D1Database;

const ORIGIN = 'http://localhost';
const ENV = (extra: Partial<ApiEnv> = {}): ApiEnv => ({ DB: fakeDb(true), SITE_ORIGIN: ORIGIN, ...extra });
const get = (path: string, env: ApiEnv = {}, headers: Record<string, string> = {}, base = ORIGIN) => handleApi(new Request(base + path, { headers }), env);
const send = (method: string, path: string, headers: Record<string, string>, body = '{}', env = ENV()) => handleApi(new Request(ORIGIN + path, { method, headers, body }), env);
const JSON_SAME = { origin: ORIGIN, 'content-type': 'application/json' };

describe('/api/health', () => {
  it('서버가 있으면 server:true, DB·로그인 가능 여부를 알려 준다', async () => {
    const r = await get('/api/health', ENV());
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ ok: true, server: true, db: true, login: true, turnstile: null, signingKey: 'd1' });
    expect(r.headers.get('x-content-type-options')).toBe('nosniff');
    expect(r.headers.get('cache-control')).toBe('no-store');
    expect(r.headers.get('content-security-policy')).toContain("default-src 'none'");
  });
  it('DB 바인딩이 없거나 실패하면 db:false·login:false', async () => {
    expect(await (await get('/api/health')).json()).toMatchObject({ db: false, login: false });
    expect(await (await get('/api/health', ENV({ DB: fakeDb(false) }))).json()).toMatchObject({ db: false, login: false });
  });
  it('사이트 주소가 아닌 호스트(버전 URL 등)·주소 설정 없음이면 login:false (검토 M-1)', async () => {
    expect(await (await get('/api/health', ENV(), {}, 'http://127.0.0.1')).json()).toMatchObject({ db: true, login: false });
    expect(await (await get('/api/health', ENV({ SITE_ORIGIN: undefined }))).json()).toMatchObject({ db: true, login: false });
  });
  it('없는 API는 JSON 404', async () => {
    const r = await get('/api/nope');
    expect(r.status).toBe(404);
    expect(await r.json()).toEqual({ error: 'not-found' });
  });
});

describe('개인 API 기본 검사', () => {
  it('DB가 없으면 503(화면은 로컬 모드로 물러남)', async () => {
    expect((await get('/api/me', { SITE_ORIGIN: ORIGIN })).status).toBe(503);
  });
  it('사이트 주소 설정이 없으면 503, 다른 호스트로 온 요청은 400 wrong-host (검토 M-1)', async () => {
    expect(await (await get('/api/me', ENV({ SITE_ORIGIN: undefined }))).json()).toEqual({ error: 'origin-not-configured' });
    const r = await handleApi(
      new Request('http://127.0.0.1/api/auth/register/options', { method: 'POST', headers: { origin: 'http://127.0.0.1', 'content-type': 'application/json' }, body: '{"displayName":"x"}' }),
      ENV(),
    );
    expect(r.status).toBe(400);
    expect(await r.json()).toEqual({ error: 'wrong-host' });
  });
  it('세션이 없으면 401 — 내 정보·동기화·내보내기·관리자·모든 기기 로그아웃', async () => {
    for (const p of ['/api/me', '/api/sync', '/api/me/export', '/api/admin/audit']) {
      const r = await get(p, ENV());
      expect(r.status, p).toBe(401);
      expect(await r.json()).toEqual({ error: 'login-required' });
    }
    expect((await send('PUT', '/api/sync/favorites', JSON_SAME, '{"items":[]}')).status).toBe(401);
    expect((await send('DELETE', '/api/me', JSON_SAME)).status).toBe(401);
    expect((await send('POST', '/api/auth/logout-all', JSON_SAME)).status).toBe(401);
  });
  it('위조 세션 쿠키도 401', async () => {
    expect((await get('/api/me', ENV(), { cookie: '__Host-sid=forged-token' })).status).toBe(401);
    expect((await get('/api/me', ENV(), { cookie: '__Host-sid=' + 'x'.repeat(500) })).status).toBe(401);
  });
  it('상태 변경 요청: 다른 출처·출처 없음은 403, JSON이 아니면 415 (세션 확인보다 먼저)', async () => {
    expect((await send('POST', '/api/auth/login/options', { 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('POST', '/api/auth/login/options', { origin: 'https://evil.example', 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('DELETE', '/api/me', { origin: 'https://evil.example', 'content-type': 'application/json' })).status).toBe(403);
    expect((await send('POST', '/api/sync/merge', { origin: ORIGIN, 'content-type': 'text/plain' })).status).toBe(415);
    expect((await send('POST', '/api/sync/merge', { origin: ORIGIN, 'content-type': 'application/x-www-form-urlencoded' }, 'a=1')).status).toBe(415);
  });
  it('가입: 이름이 없으면 400, 깨진 JSON은 400, 로그인 전 경로의 큰 본문은 413(16 KB)', async () => {
    expect(await (await send('POST', '/api/auth/register/options', JSON_SAME, '{"displayName":"   "}')).json()).toEqual({ error: 'display-name-required' });
    expect((await send('POST', '/api/auth/register/options', JSON_SAME, '{bad')).status).toBe(400);
    expect((await send('POST', '/api/auth/register/options', JSON_SAME, JSON.stringify({ displayName: 'x'.repeat(17_000) }))).status).toBe(413);
  });
  it('익명 가입·로그인 옵션 요청은 DB에 한 행도 쓰지 않는다(검토 H-1)', async () => {
    const log: string[] = [];
    const env = ENV({ DB: fakeDb(true, log) });
    for (let i = 0; i < 5; i++) {
      expect((await send('POST', '/api/auth/login/options', JSON_SAME, '{}', env)).status).toBe(200);
      expect((await send('POST', '/api/auth/register/options', JSON_SAME, '{"displayName":"봇"}', env)).status).toBe(200);
    }
    expect(log.filter((s) => /^\s*(INSERT|UPDATE|DELETE)/i.test(s))).toEqual([]);
  });
  it('허용되지 않은 메서드는 404', async () => {
    expect((await send('POST', '/api/me', JSON_SAME)).status).toBe(404);
    expect((await get('/api/auth/logout', ENV())).status).toBe(404);
  });
});

describe('readJson(본문 상한, 검토 L-4)', () => {
  it('길이 헤더 없이 흘려보내도 상한을 넘는 순간 413', async () => {
    let pulled = 0;
    const body = new ReadableStream<Uint8Array>({
      pull(c) {
        pulled++;
        if (pulled > 100) return c.close();
        c.enqueue(new Uint8Array(4096).fill(65));
      },
    });
    const req = new Request('http://localhost/x', { method: 'POST', body, duplex: 'half' } as RequestInit & { duplex: 'half' });
    await expect(readJson(req, 16 * 1024)).rejects.toMatchObject({ status: 413 });
    expect(pulled).toBeLessThan(10); // 다 읽기 전에 멈춤
  });
});

describe('정기 정리(Cron)', () => {
  it('만료 세션·사용한 챌린지·일별 사용량·보관 기간 지난 감사 기록을 지운다', async () => {
    const log: string[] = [];
    const out = await runMaintenance({ DB: fakeDb(true, log) });
    expect(out).toEqual({ sessions: 2, usedChallenges: 2, usage: 2, audit: 2 });
    expect(log.join('\n')).toMatch(/DELETE FROM sessions[\s\S]*DELETE FROM used_challenges[\s\S]*DELETE FROM usage_daily[\s\S]*DELETE FROM audit_log/);
  });
});
