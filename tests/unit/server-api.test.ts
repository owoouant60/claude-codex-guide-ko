// 서버 API 처리기(src/server/api.ts) 단위 시험 — Cloudflare 없이 가짜 D1로.
import { describe, expect, it } from 'vitest';
import { handleApi } from '@/server/api';
import type { D1Database } from '@/server/d1';

const fakeDb = (ok: boolean): D1Database =>
  ({
    prepare: () => ({
      bind() {
        return this;
      },
      first: async () => {
        if (!ok) throw new Error('db down');
        return { ok: 1 };
      },
      all: async () => ({ results: [], success: true }),
      run: async () => ({ results: [], success: true }),
    }),
    batch: async () => [],
  }) as unknown as D1Database;

const get = (path: string, env = {}) => handleApi(new Request('http://localhost' + path), env);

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
