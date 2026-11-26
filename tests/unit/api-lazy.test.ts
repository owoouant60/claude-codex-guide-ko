// 첫 요청 CPU(2026-11-26 첫 서버 배포 조사, docs/status/dev.md (11)): 패스키 모듈(@simplewebauthn/server + 인증서·ASN.1, 번들 약 600 KB)은
// 가입·로그인 경로에서만 불러온다. health·me·동기화 같은 자주 오는 요청이 그 평가 비용을 치르지 않는지 고정한다.
import { describe, expect, it, vi } from 'vitest';
import type { D1Database } from '@/server/d1';

const loaded = vi.hoisted(() => ({ passkey: 0 }));
vi.mock('@/server/passkey', async (importOriginal) => {
  loaded.passkey++;
  return await importOriginal();
});

const { handleApi } = await import('@/server/api');

const db = {
  prepare: () => ({
    bind() {
      return this;
    },
    first: async () => ({ ok: 1 }),
  }),
} as unknown as D1Database;
const env = { DB: db, SITE_ORIGIN: 'http://localhost', CHALLENGE_KEY: 'k'.repeat(40) };
const get = (path: string) => handleApi(new Request(`http://localhost${path}`), env);
const post = (path: string, body: unknown) =>
  handleApi(new Request(`http://localhost${path}`, { method: 'POST', headers: { origin: 'http://localhost', 'content-type': 'application/json' }, body: JSON.stringify(body) }), env);

describe('패스키 모듈은 필요할 때만 불러온다', () => {
  it('api.ts를 불러오는 것만으로는 평가하지 않는다', () => {
    expect(loaded.passkey).toBe(0);
  });

  it('health·me(비로그인)·동기화(비로그인)·없는 경로는 불러오지 않는다', async () => {
    expect((await get('/api/health')).status).toBe(200);
    expect((await get('/api/me')).status).toBe(401);
    expect((await get('/api/sync')).status).toBe(401);
    expect((await post('/api/auth/logout', {})).status).toBe(200);
    expect((await get('/api/nope')).status).toBe(404);
    expect(loaded.passkey).toBe(0);
  });

  it('로그인 옵션 요청에서 처음 불러오고, 응답은 그대로(챌린지 + 서명 쿠키)', async () => {
    const r = await post('/api/auth/login/options', {});
    expect(r.status).toBe(200);
    expect(await r.json()).toMatchObject({ rpId: 'localhost', userVerification: 'required' });
    expect(r.headers.get('set-cookie')).toMatch(/^__Secure-chal=/);
    expect(loaded.passkey).toBe(1);
  });
});
