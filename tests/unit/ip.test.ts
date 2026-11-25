// IP별 가입 상한의 묶음(재확인 2 R-2a): IPv4는 그대로, IPv6는 /64, IPv4 대응 IPv6는 IPv4. 서명 키 출처 표시(R-4a).
import { describe, expect, it } from 'vitest';
import { handleApi } from '@/server/api';
import { config } from '@/server/config';
import type { D1Database } from '@/server/d1';
import { ipBucket } from '@/server/ip';
import { ipKey } from '@/server/session';

describe('ipBucket', () => {
  it('IPv4는 주소 그대로', () => {
    expect(ipBucket('203.0.113.9')).toBe('203.0.113.9');
    expect(ipBucket(' 198.51.100.1 ')).toBe('198.51.100.1');
  });
  it('IPv6는 앞 64비트로 묶는다(생략·대소문자·앞자리 0·영역 표시와 무관)', () => {
    const b = '2001:db8:1:2::/64';
    for (const ip of ['2001:db8:1:2::1', '2001:DB8:1:2:ffff:ffff:ffff:ffff', '2001:0db8:0001:0002:0:0:0:abcd', '2001:db8:1:2::abcd%eth0', '2001:db8:1:2:aaaa::'])
      expect(ipBucket(ip), ip).toBe(b);
    expect(ipBucket('2001:db8:1:3::1')).toBe('2001:db8:1:3::/64');
    expect(ipBucket('::1')).toBe('0:0:0:0::/64');
    expect(ipBucket('fe80::1')).toBe('fe80:0:0:0::/64');
  });
  it('IPv4 대응 IPv6(::ffff:a.b.c.d)는 IPv4로', () => {
    expect(ipBucket('::ffff:203.0.113.9')).toBe('203.0.113.9');
    expect(ipBucket('::ffff:cb00:7109')).toBe('203.0.113.9');
  });
  it('형식이 틀리거나 없으면 한 묶음', () => {
    for (const ip of ['1:2:3:4:5:6:7:8:9', '2001::db8::1', 'zz::1', '300.1.1.1', 'not-an-ip', '1:2:3']) expect(ipBucket(ip), ip).toBe('invalid');
    expect(ipBucket(null)).toBe('unknown');
    expect(ipBucket('')).toBe('unknown');
  });
});

describe('ipKey(하루 가명)', () => {
  const db = {} as D1Database; // Secret 키가 있으면 DB를 쓰지 않는다
  const cfg = config({ SITE_ORIGIN: 'http://localhost', CHALLENGE_KEY: 'k'.repeat(40) });
  const key = (ip: string) => ipKey(db, cfg, new Request('http://localhost/', { headers: { 'cf-connecting-ip': ip } }));
  it('같은 /64 안의 IPv6 주소는 같은 가명, 다른 /64·다른 IPv4는 다른 가명', async () => {
    expect(await key('2001:db8:1:2::1')).toBe(await key('2001:db8:1:2:dead:beef::9'));
    expect(await key('2001:db8:1:2::1')).not.toBe(await key('2001:db8:1:3::1'));
    expect(await key('203.0.113.9')).not.toBe(await key('203.0.113.10'));
    expect(await key('203.0.113.9')).toMatch(/^signup-ip:[A-Za-z0-9_-]{22}$/);
  });
});

describe('서명 키 출처(재확인 2 R-4a)', () => {
  const base = { SITE_ORIGIN: 'http://localhost' };
  it('secret · d1 · invalid', () => {
    expect(config({ ...base, CHALLENGE_KEY: 'k'.repeat(32) }).signingKey).toBe('secret');
    expect(config(base).signingKey).toBe('d1');
    expect(config({ ...base, CHALLENGE_KEY: 'short' }).signingKey).toBe('invalid');
    expect(config({ ...base, CHALLENGE_KEY: 'k'.repeat(40), CHALLENGE_KEY_PREVIOUS: 'short' }).signingKey).toBe('invalid');
    expect(config({ ...base, CHALLENGE_KEY_PREVIOUS: 'p'.repeat(40) }).signingKey).toBe('invalid');
  });
  it('짧은 Secret이면 /api/health가 알리고(값은 없음) 가입·로그인은 503', async () => {
    const db = { prepare: () => ({ bind() { return this; }, first: async () => ({ ok: 1 }) }) } as unknown as D1Database;
    const env = { ...base, DB: db, CHALLENGE_KEY: 'too-short-secret' };
    const h = await (await handleApi(new Request('http://localhost/api/health'), env)).json();
    expect(h).toMatchObject({ signingKey: 'invalid', login: false });
    expect(JSON.stringify(h)).not.toContain('too-short-secret');
    const r = await handleApi(
      new Request('http://localhost/api/auth/login/options', { method: 'POST', headers: { origin: 'http://localhost', 'content-type': 'application/json' }, body: '{}' }),
      env,
    );
    expect(r.status).toBe(503);
    expect(await r.json()).toEqual({ error: 'challenge-key-invalid' });
  });
});
