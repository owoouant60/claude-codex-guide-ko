// 재확인(R-1~R-4) 단위 시험: 원자 예약·환불, 챌린지 서명 키(Secret 우선·교체), Turnstile 서버 검증, 조건부 CSP.
// 실제 D1 동시성은 tests/e2e-worker/abuse.spec.ts(동시 20건 묶음)에서 확인한다.
import { describe, expect, it } from 'vitest';
import { buildHeaders, parseHeaders, SITE_CSP, siteCsp } from '../../scripts/lib/deploy-files.mjs';
import { config, type ApiEnv } from '@/server/config';
import type { D1Database } from '@/server/d1';
import { withBudget } from '@/server/limits';
import { challengeCookie, readChallenge } from '@/server/session';
import { verifyTurnstile } from '@/server/turnstile';

/** run()마다 정해 둔 changes를 돌려주는 가짜 D1. 실행한 SQL·묶음을 기록 */
function scriptedDb(changes: number[]) {
  const runs: string[] = [];
  const batches: string[][] = [];
  const db = {
    prepare: (sql: string) => ({
      sql,
      bind() {
        return this;
      },
      first: async () => (sql.includes('app_config') ? { value: 'db-key-'.padEnd(40, 'x') } : null),
      all: async () => ({ results: [], success: true }),
      run: async () => {
        runs.push(sql);
        return { results: [], success: true, meta: { changes: changes.shift() ?? 1 } };
      },
    }),
    batch: async (st: { sql: string }[]) => {
      batches.push(st.map((s) => s.sql));
      return st.map(() => ({ results: [], success: true }));
    },
  };
  return { db: db as unknown as D1Database, runs, batches };
}

const ENV: ApiEnv = { SITE_ORIGIN: 'http://localhost' };

describe('원자 예약(재확인 R-1·R-3)', () => {
  it('계정 예약은 한 문장 조건부 증가이고, 바뀐 행이 0이면 429', async () => {
    const { db, runs } = scriptedDb([0]);
    await expect(withBudget(db, config(ENV), (b) => b.user('u1', 12))).rejects.toMatchObject({ status: 429, code: 'user-write-budget' });
    expect(runs[0]).toMatch(/UPDATE users[\s\S]*quota_writes = \(CASE WHEN quota_day = \?1[\s\S]*WHERE id = \?3 AND \(CASE[\s\S]*\+ \?2 <= \?4/);
  });
  it('전체 예약도 조건부 upsert(상한을 넘으면 0행)', async () => {
    const { db, runs } = scriptedDb([0]);
    await expect(withBudget(db, config(ENV), (b) => b.usage('data_writes', 5))).rejects.toMatchObject({ status: 429, code: 'daily-write-budget' });
    expect(runs[0]).toMatch(/INSERT INTO usage_daily[\s\S]*WHERE \?3 <= \?4[\s\S]*ON CONFLICT\(day, kind\) DO UPDATE SET n = n \+ excluded\.n WHERE n \+ excluded\.n <= \?4/);
  });
  it('뒤 예약이 실패하면 앞 예약을 돌려준다', async () => {
    const { db, batches } = scriptedDb([1, 0]);
    await expect(
      withBudget(db, config(ENV), async (b) => {
        await b.user('u1', 7);
        await b.usage('data_writes', 7);
      }),
    ).rejects.toMatchObject({ code: 'daily-write-budget' });
    expect(batches).toHaveLength(1);
    expect(batches[0][0]).toMatch(/UPDATE users SET quota_writes = MAX\(0, quota_writes - \?1\)/);
  });
  it('쓰기(묶음)가 실패해도 예약을 돌려주고, 성공하면 돌려주지 않는다', async () => {
    const a = scriptedDb([1, 1]);
    await expect(
      withBudget(a.db, config(ENV), async (b) => {
        await b.user('u1', 3);
        await b.usage('auth_writes', 3);
        throw new Error('batch failed');
      }),
    ).rejects.toThrow('batch failed');
    expect(a.batches[0]).toHaveLength(2);
    const ok = scriptedDb([1, 1]);
    await withBudget(ok.db, config(ENV), async (b) => {
      await b.user('u1', 3);
      await b.usage('auth_writes', 3);
    });
    expect(ok.batches).toHaveLength(0);
  });
  it('IP별 가입 상한은 기본 5, 거절 코드 signup-ip-limit', async () => {
    expect(config(ENV).maxSignupsPerIpPerDay).toBe(5);
    const { db } = scriptedDb([0]);
    await expect(withBudget(db, config(ENV), (b) => b.signupFromIp('signup-ip:abc'))).rejects.toMatchObject({ status: 429, code: 'signup-ip-limit' });
  });
});

describe('챌린지 서명 키(재확인 R-4)', () => {
  const NEW = 'n'.repeat(40);
  const OLD = 'o'.repeat(40);
  const token = (setCookie: string) => setCookie.split(';')[0];
  const req = (c: string) => new Request('http://localhost/api/auth/login/verify', { headers: { cookie: c } });

  it('Workers Secret(CHALLENGE_KEY)이 있으면 D1 키를 읽지도 만들지도 않는다', async () => {
    const { db, runs } = scriptedDb([]);
    const cfg = config({ ...ENV, CHALLENGE_KEY: NEW });
    const c = await challengeCookie(db, cfg, { c: 'abc', p: 'login' });
    expect(runs.some((s) => s.includes('app_config'))).toBe(false);
    expect(await readChallenge(db, cfg, req(token(c)), 'login')).toMatchObject({ c: 'abc', p: 'login' });
  });
  it('교체: 새 키 + 이전 키를 두면 옛 키로 서명된 챌린지도 받고, 이전 키를 지우면 거절', async () => {
    const { db } = scriptedDb([]);
    const old = token(await challengeCookie(db, config({ ...ENV, CHALLENGE_KEY: OLD }), { c: 'x1', p: 'login' }));
    expect(await readChallenge(db, config({ ...ENV, CHALLENGE_KEY: NEW, CHALLENGE_KEY_PREVIOUS: OLD }), req(old), 'login')).toMatchObject({ c: 'x1' });
    expect(await readChallenge(db, config({ ...ENV, CHALLENGE_KEY: NEW }), req(old), 'login')).toBeNull();
  });
  it('32자보다 짧은 키는 쓰지 않고 D1 키로 대신한다', async () => {
    expect(config({ ...ENV, CHALLENGE_KEY: 'short' }).challengeKey).toBeNull();
  });
});

describe('Turnstile 서버 검증(선택, 재확인 R-2)', () => {
  const fake = (body: unknown, fail = false) => (async () => {
    if (fail) throw new Error('network');
    return new Response(JSON.stringify(body));
  }) as unknown as typeof fetch;
  const base = { secret: 'real-secret', token: 'tok', ip: '203.0.113.9', expectedHost: 'example.org' };

  it('사이트 키·비밀 키가 둘 다 있을 때만 켜진다', () => {
    expect(config({ ...ENV, TURNSTILE_SITE_KEY: 'site' }).turnstile).toBeNull();
    expect(config({ ...ENV, TURNSTILE_SITE_KEY: 'site', TURNSTILE_SECRET: 'sec' }).turnstile).toEqual({ siteKey: 'site', secret: 'sec' });
  });
  it('성공 + 호스트 일치면 통과', async () => {
    await expect(verifyTurnstile(base, fake({ success: true, hostname: 'example.org' }))).resolves.toBeUndefined();
  });
  it('토큰 없음·실패·다른 호스트는 403, 연결 실패는 503', async () => {
    await expect(verifyTurnstile({ ...base, token: undefined }, fake({ success: true }))).rejects.toMatchObject({ status: 403, code: 'turnstile-required' });
    await expect(verifyTurnstile(base, fake({ success: false, 'error-codes': ['timeout-or-duplicate'] }))).rejects.toMatchObject({ status: 403, code: 'turnstile-failed' });
    await expect(verifyTurnstile(base, fake({ success: true, hostname: 'evil.example' }))).rejects.toMatchObject({ status: 403 });
    await expect(verifyTurnstile(base, fake({}, true))).rejects.toMatchObject({ status: 503, code: 'turnstile-unavailable' });
  });
  it('공식 시험용 비밀 키는 호스트가 example.com이어도 통과(문서: 시험 키는 항상 example.com)', async () => {
    await expect(verifyTurnstile({ ...base, secret: '1x0000000000000000000000000000000AA' }, fake({ success: true, hostname: 'example.com' }))).resolves.toBeUndefined();
  });
  it('보내는 값: secret·response·remoteip·idempotency_key', async () => {
    let sent: FormData | null = null;
    const spy = (async (_u: string, init: RequestInit) => {
      sent = init.body as FormData;
      return new Response(JSON.stringify({ success: true, hostname: 'example.org' }));
    }) as unknown as typeof fetch;
    await verifyTurnstile(base, spy);
    const f = sent as unknown as FormData;
    expect([f.get('secret'), f.get('response'), f.get('remoteip')]).toEqual(['real-secret', 'tok', '203.0.113.9']);
    expect(String(f.get('idempotency_key'))).toMatch(/.{16,}/);
  });
});

describe('조건부 CSP(Turnstile)', () => {
  it('기본 CSP는 그대로, 사이트 키가 있는 Worker 빌드만 challenges.cloudflare.com 허용', () => {
    expect(SITE_CSP).not.toContain('challenges.cloudflare.com');
    expect(siteCsp({ turnstile: true })).toMatch(/script-src [^;]*https:\/\/challenges\.cloudflare\.com/);
    expect(siteCsp({ turnstile: true })).toMatch(/frame-src 'self' https:\/\/challenges\.cloudflare\.com/);
    const top = new Map(parseHeaders(buildHeaders({ indexing: false, turnstile: true }))[0].set.map(([k, v]) => [k.toLowerCase(), v]));
    expect(top.get('content-security-policy')).toContain('challenges.cloudflare.com');
    expect(parseHeaders(buildHeaders({ indexing: false }))[0].set.find(([k]) => k === 'Content-Security-Policy')?.[1]).toBe(SITE_CSP);
  });
});
