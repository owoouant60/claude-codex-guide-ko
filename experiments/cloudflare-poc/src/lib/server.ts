// ADR-003 POC 서버 공용: D1 접근, 세션(해시 저장), 응답 헤더, 출처 확인, 관리자 확인.
// _headers는 Worker가 만든 응답에 적용되지 않으므로(공식 문서) API 응답 헤더는 여기서 직접 붙인다.
import { env } from 'cloudflare:workers';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const DB = () => (env as any).DB as any;

const enc = new TextEncoder();
export const b64url = (buf: ArrayBuffer | Uint8Array) =>
  btoa(String.fromCharCode(...new Uint8Array(buf)))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '');
export const fromB64url = (s: string) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
export const sha256 = async (s: string) => b64url(await crypto.subtle.digest('SHA-256', enc.encode(s)));
export const randomId = (n = 16) => b64url(crypto.getRandomValues(new Uint8Array(n)));

export function json(data: unknown, status = 200, extra: Record<string, string> = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff', ...extra },
  });
}

/** 상태를 바꾸는 요청은 같은 출처에서 온 JSON만 받는다(CSRF 방어: SameSite=Lax + Origin 확인 + JSON 본문) */
export function sameOrigin(request: Request): Response | null {
  const origin = request.headers.get('origin');
  if (origin !== new URL(request.url).origin) return json({ error: 'bad-origin' }, 403);
  if (!(request.headers.get('content-type') ?? '').includes('application/json')) return json({ error: 'json-only' }, 415);
  return null;
}

const cookie = (request: Request, name: string) =>
  (request.headers.get('cookie') ?? '')
    .split(/;\s*/)
    .find((c) => c.startsWith(name + '='))
    ?.slice(name.length + 1);

const SESSION_DAYS = 30;
export async function sessionCookie(userId: string) {
  const token = randomId(32);
  await DB().prepare('INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)').bind(await sha256(token), userId, Date.now() + SESSION_DAYS * 864e5).run();
  return `sid=${token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${SESSION_DAYS * 86400}`;
}
export const clearSession = 'sid=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0';

export interface User {
  id: string;
  name: string;
  role: 'user' | 'admin';
}

/** 세션 쿠키 → 사용자. 역할은 항상 DB에서 읽는다(브라우저가 보낸 역할 값을 믿지 않음) */
export async function currentUser(request: Request): Promise<User | null> {
  const sid = cookie(request, 'sid');
  if (!sid) return null;
  return (
    (await DB()
      .prepare('SELECT u.id, u.name, u.role FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?')
      .bind(await sha256(sid), Date.now())
      .first()) ?? null
  );
}

export async function requireUser(request: Request): Promise<User | Response> {
  return (await currentUser(request)) ?? json({ error: 'login-required' }, 401);
}

export async function requireAdmin(request: Request): Promise<User | Response> {
  const u = await currentUser(request);
  if (!u) return json({ error: 'login-required' }, 401);
  if (u.role !== 'admin') return json({ error: 'forbidden' }, 403);
  return u;
}

export async function saveChallenge(challenge: string, userId: string | null, userName: string | null) {
  const id = randomId();
  await DB().prepare('INSERT INTO challenges (id, challenge, user_id, user_name, expires_at) VALUES (?, ?, ?, ?, ?)').bind(id, challenge, userId, userName, Date.now() + 5 * 60e3).run();
  return `chal=${id}; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=300`;
}

/** 챌린지는 한 번만 쓴다(읽으면 지움) */
export async function takeChallenge(request: Request) {
  const id = cookie(request, 'chal');
  if (!id) return null;
  const row = await DB().prepare('SELECT challenge, user_id, user_name, expires_at FROM challenges WHERE id = ?').bind(id).first();
  await DB().prepare('DELETE FROM challenges WHERE id = ?').bind(id).run();
  return row && row.expires_at > Date.now() ? (row as { challenge: string; user_id: string | null; user_name: string | null }) : null;
}

export const rp = (request: Request) => {
  const u = new URL(request.url);
  return { rpID: u.hostname, origin: u.origin };
};
