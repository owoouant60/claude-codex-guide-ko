// 세션·챌린지·감사 로그(ADR-003 §4(a)(c)).
// - 세션: 32바이트 난수 토큰을 쿠키로 주고 DB에는 SHA-256 해시만 저장. HttpOnly·Secure·SameSite=Lax, 30일.
// - 역할: 항상 DB의 users.role에서 읽는다(브라우저가 보낸 역할 값은 어디서도 읽지 않음).
import type { D1Database } from './d1';
import { cookie, HttpError, randomId, sha256 } from './http';

export interface User {
  id: string;
  display_name: string;
  role: 'user' | 'admin';
}

export const SESSION_DAYS = 30;
const SESSION_COOKIE = 'sid';
const CHALLENGE_COOKIE = 'chal';

export async function createSession(db: D1Database, userId: string): Promise<string> {
  const token = randomId(32);
  const now = Date.now();
  await db.prepare('INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)').bind(await sha256(token), userId, now, now + SESSION_DAYS * 864e5).run();
  return `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${SESSION_DAYS * 86400}`;
}

export const CLEAR_SESSION = `${SESSION_COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`;

export async function endSession(db: D1Database, request: Request): Promise<void> {
  const sid = cookie(request, SESSION_COOKIE);
  if (sid) await db.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(sid)).run();
}

export async function currentUser(db: D1Database, request: Request): Promise<User | null> {
  const sid = cookie(request, SESSION_COOKIE);
  if (!sid || sid.length > 100) return null;
  return db
    .prepare('SELECT u.id, u.display_name, u.role FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?')
    .bind(await sha256(sid), Date.now())
    .first<User>();
}

export async function requireUser(db: D1Database, request: Request): Promise<User> {
  const u = await currentUser(db, request);
  if (!u) throw new HttpError(401, 'login-required');
  return u;
}

export async function requireAdmin(db: D1Database, request: Request): Promise<User> {
  const u = await requireUser(db, request);
  if (u.role !== 'admin') throw new HttpError(403, 'forbidden');
  return u;
}

export async function saveChallenge(db: D1Database, challenge: string, purpose: 'register' | 'login', userId: string | null, displayName: string | null): Promise<string> {
  const id = randomId();
  const now = Date.now();
  // 오래된 챌린지 정리(쓰기 한도를 아끼려고 만들 때 함께)
  await db.batch([
    db.prepare('DELETE FROM auth_challenges WHERE expires_at < ?').bind(now),
    db.prepare('INSERT INTO auth_challenges (id, challenge, purpose, user_id, display_name, expires_at) VALUES (?, ?, ?, ?, ?, ?)').bind(id, challenge, purpose, userId, displayName, now + 5 * 60e3),
  ]);
  return `${CHALLENGE_COOKIE}=${id}; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=300`;
}

export const CLEAR_CHALLENGE = `${CHALLENGE_COOKIE}=; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=0`;

/** 챌린지는 한 번만 쓴다(읽으면 지움). 목적이 다르거나 만료되면 null */
export async function takeChallenge(db: D1Database, request: Request, purpose: 'register' | 'login') {
  const id = cookie(request, CHALLENGE_COOKIE);
  if (!id) return null;
  const row = await db
    .prepare('SELECT challenge, purpose, user_id, display_name, expires_at FROM auth_challenges WHERE id = ?')
    .bind(id)
    .first<{ challenge: string; purpose: string; user_id: string | null; display_name: string | null; expires_at: number }>();
  await db.prepare('DELETE FROM auth_challenges WHERE id = ?').bind(id).run();
  return row && row.purpose === purpose && row.expires_at > Date.now() ? row : null;
}

/** 감사 로그(추가만). 실패해도 본 요청을 막지 않는다 */
export async function audit(db: D1Database, actorId: string | null, action: string, target: string | null = null, detail: string | null = null) {
  try {
    await db.prepare('INSERT INTO audit_log (actor_id, action, target, detail, at) VALUES (?, ?, ?, ?, ?)').bind(actorId, action, target, detail, Date.now()).run();
  } catch (e) {
    console.error('audit-failed', action, e);
  }
}
