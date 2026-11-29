// 구별되는 패스키 이름(2026-11-29 사용자 요청): '<표시 이름> (#계정 ID 앞 4자)', 전체 64바이트 안(잘려도 구별 표시가 남게).
import { describe, expect, it } from 'vitest';
import { passkeyName, passkeyUserHandle, PASSKEY_NAME_MAX_BYTES } from '@/lib/passkeyName';
import { handleApi } from '@/server/api';
import type { D1Database } from '@/server/d1';

const bytes = (s: string) => new TextEncoder().encode(s).length;

describe('passkeyName', () => {
  it('표시 이름 + 계정 ID 앞 4자', () => {
    expect(passkeyName('관리자-노트북', 'Ab3xQ9zK1mN0pL2r')).toBe('관리자-노트북 (#Ab3x)');
    expect(passkeyName('  ', 'Zz9-abcd')).toBe('계정 (#Zz9-)');
  });
  it('긴 이름은 표시 이름 쪽만 줄여 64바이트 안 — 구별 표시는 남는다', () => {
    const long = '아주긴한글표시이름'.repeat(5); // 45자(UTF-8 135바이트)
    const n = passkeyName(long, 'Ab3xQ9zK');
    expect(bytes(n)).toBeLessThanOrEqual(PASSKEY_NAME_MAX_BYTES);
    expect(n.endsWith('… (#Ab3x)')).toBe(true);
    expect(passkeyName('a'.repeat(56), 'Ab3x')).toBe(`${'a'.repeat(56)} (#Ab3x)`); // 정확히 64바이트
    expect(bytes(passkeyName('a'.repeat(57), 'Ab3x'))).toBeLessThanOrEqual(64);
  });
  it('Signal API userId = 가입 때 user.id(계정 ID의 UTF-8)의 base64url', () => {
    expect(passkeyUserHandle('Ab3x-_9z')).toBe(Buffer.from('Ab3x-_9z', 'utf8').toString('base64url'));
  });
});

describe('가입 옵션(서버)', () => {
  it('user.name·user.displayName은 구별되는 이름, user.id는 계정 ID — 표시 이름 자체는 그대로 쓴다', async () => {
    const db = { prepare: () => ({ bind() { return this; }, first: async () => null }) } as unknown as D1Database;
    const env = { DB: db, SITE_ORIGIN: 'http://localhost', CHALLENGE_KEY: 'k'.repeat(40) };
    const r = await handleApi(
      new Request('http://localhost/api/auth/register/options', {
        method: 'POST',
        headers: { origin: 'http://localhost', 'content-type': 'application/json' },
        body: JSON.stringify({ displayName: '관리자-노트북' }),
      }),
      env,
    );
    expect(r.status).toBe(200);
    const o = (await r.json()) as { user: { id: string; name: string; displayName: string } };
    const userId = Buffer.from(o.user.id, 'base64url').toString('utf8');
    expect(o.user.name).toBe(`관리자-노트북 (#${userId.slice(0, 4)})`);
    expect(o.user.displayName).toBe(o.user.name);
    expect(passkeyUserHandle(userId)).toBe(o.user.id);
  });
});
