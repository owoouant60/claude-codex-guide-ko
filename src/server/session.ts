// 세션·챌린지·감사 로그(ADR-003 §4(a)(c), 보안 검토 L-1·L-3·M-3).
// - 세션: 32바이트 난수 토큰을 쿠키(__Host-sid)로 주고 DB에는 SHA-256 해시만 저장. HttpOnly·Secure·SameSite=Lax·Path=/, 30일.
// - 챌린지: DB에 저장하지 않고 서명한 쿠키로 주고받는다(익명 요청은 한 행도 쓰지 않음, 가입을 그만둬도 이름이 남지 않음).
//   한 번만 쓰기: 확인에 성공할 때 챌린지 해시를 used_challenges 기본 키로 같은 묶음(트랜잭션)에 넣는다 → 다시 보내면 키 충돌로 전체 취소.
// - 역할: 항상 DB의 users.role에서 읽는다(브라우저가 보낸 역할 값은 어디서도 읽지 않음).
import type { D1Database, D1PreparedStatement } from './d1';
import { cookie, HttpError, randomId, sha256, signValue, verifyValue } from './http';

export interface User {
  id: string;
  display_name: string;
  role: 'user' | 'admin';
  quota_day: string;
  quota_writes: number;
  sync_rev: number;
}

export const SESSION_DAYS = 30;
export const SESSION_COOKIE = '__Host-sid';
/** Path=/api/auth로 좁히려고 __Host- 대신 __Secure- */
const CHALLENGE_COOKIE = '__Secure-chal';
const CHALLENGE_MS = 5 * 60e3;

/** 새 세션: DB 문장(묶음에 넣음)과 Set-Cookie 값 */
export async function newSession(db: D1Database, userId: string): Promise<{ stmt: D1PreparedStatement; setCookie: string }> {
  const token = randomId(32);
  const now = Date.now();
  return {
    stmt: db.prepare('INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)').bind(await sha256(token), userId, now, now + SESSION_DAYS * 864e5),
    setCookie: `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${SESSION_DAYS * 86400}`,
  };
}

export const CLEAR_SESSION = `${SESSION_COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`;

export async function endSession(db: D1Database, request: Request): Promise<void> {
  const sid = cookie(request, SESSION_COOKIE);
  if (sid && sid.length <= 100) await db.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(sid)).run();
}

export async function currentUser(db: D1Database, request: Request): Promise<User | null> {
  const sid = cookie(request, SESSION_COOKIE);
  if (!sid || sid.length > 100) return null;
  return db
    .prepare(
      'SELECT u.id, u.display_name, u.role, u.quota_day, u.quota_writes, u.sync_rev FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?',
    )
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

export const publicUser = (u: Pick<User, 'id' | 'display_name' | 'role'>) => ({ id: u.id, displayName: u.display_name, role: u.role });

// ── 챌린지(서명 쿠키) ──
export interface Challenge {
  /** WebAuthn 챌린지 */
  c: string;
  p: 'register' | 'login';
  /** 가입: 새 사용자 ID·표시 이름 */
  u?: string;
  n?: string;
  /** 만료 시각(ms) */
  e: number;
}

let secretCache: string | null = null;
/** 챌린지 서명 키: app_config에 한 번 만들어 두고 Worker 인스턴스 안에서 재사용(비밀 값을 배포 설정에 넣지 않아도 되게) */
async function challengeSecret(db: D1Database): Promise<string> {
  if (secretCache) return secretCache;
  const read = () => db.prepare("SELECT value FROM app_config WHERE key = 'challenge_key'").first<{ value: string }>();
  let row = await read();
  if (!row) {
    await db.prepare("INSERT OR IGNORE INTO app_config (key, value) VALUES ('challenge_key', ?)").bind(randomId(32)).run();
    row = await read();
  }
  if (!row) throw new Error('challenge key missing');
  secretCache = row.value;
  return secretCache;
}

export async function challengeCookie(db: D1Database, ch: Omit<Challenge, 'e'>): Promise<string> {
  const token = await signValue(await challengeSecret(db), { ...ch, e: Date.now() + CHALLENGE_MS });
  return `${CHALLENGE_COOKIE}=${token}; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=${CHALLENGE_MS / 1000}`;
}

export const CLEAR_CHALLENGE = `${CHALLENGE_COOKIE}=; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=0`;

/** 서명·목적·만료가 맞는 챌린지(아직 '사용' 처리 전). 아니면 null */
export async function readChallenge(db: D1Database, request: Request, purpose: Challenge['p']): Promise<Challenge | null> {
  const ch = await verifyValue<Challenge>(await challengeSecret(db), cookie(request, CHALLENGE_COOKIE));
  return ch && ch.p === purpose && typeof ch.c === 'string' && ch.e > Date.now() ? ch : null;
}

/** 확인 성공 묶음의 첫 문장: 같은 챌린지를 두 번 쓰면 기본 키 충돌 → 묶음 전체 취소 */
export async function consumeChallenge(db: D1Database, ch: Challenge): Promise<D1PreparedStatement> {
  return db.prepare('INSERT INTO used_challenges (challenge_hash, used_at) VALUES (?, ?)').bind(await sha256(ch.c), Date.now());
}

/** 묶음 실행. 챌린지 재사용(키 충돌)이면 400 challenge-used */
export async function runOnce(db: D1Database, statements: D1PreparedStatement[]): Promise<void> {
  try {
    await db.batch(statements);
  } catch (e) {
    if (/UNIQUE constraint failed: used_challenges/i.test(String((e as Error)?.message ?? e))) throw new HttpError(400, 'challenge-used');
    throw e;
  }
}

/** 감사 로그 문장(추가만). 묶음에 함께 넣는다 */
export const auditStmt = (db: D1Database, actorId: string | null, action: string): D1PreparedStatement =>
  db.prepare('INSERT INTO audit_log (actor_id, action, target, detail, at) VALUES (?, ?, NULL, NULL, ?)').bind(actorId, action, Date.now());
