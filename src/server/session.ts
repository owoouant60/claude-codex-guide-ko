// 세션·챌린지·감사 로그(ADR-003 §4(a)(c), 보안 검토 L-1·L-3·M-3).
// - 세션: 32바이트 난수 토큰을 쿠키(__Host-sid)로 주고 DB에는 SHA-256 해시만 저장. HttpOnly·Secure·SameSite=Lax·Path=/, 30일.
// - 챌린지: DB에 저장하지 않고 서명한 쿠키로 주고받는다(익명 요청은 한 행도 쓰지 않음, 가입을 그만둬도 이름이 남지 않음).
//   한 번만 쓰기: 확인에 성공할 때 챌린지 해시를 used_challenges 기본 키로 같은 묶음(트랜잭션)에 넣는다 → 다시 보내면 키 충돌로 전체 취소.
// - 역할: 항상 DB의 users.role에서 읽는다(브라우저가 보낸 역할 값은 어디서도 읽지 않음).
import type { D1Database, D1PreparedStatement } from './d1';
import type { Config } from './config';
import { cookie, hmac, HttpError, randomId, sha256, signValue, verifyValue } from './http';
import { ipBucket } from './ip';
import { utcDay } from './limits';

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

let dbSecretCache: string | null = null;
/**
 * 챌린지 서명 키(재확인 R-4): Workers Secret(CHALLENGE_KEY)을 우선 쓰고, 없을 때만 D1 app_config에 한 번 만든 키를 쓴다.
 * 교체: 새 키를 CHALLENGE_KEY, 옛 키를 CHALLENGE_KEY_PREVIOUS로 두면 5분(챌린지 수명) 동안 옛 키 서명도 받는다.
 */
async function signingKeys(db: D1Database, cfg: Config): Promise<{ current: string; accept: string[] }> {
  // 짧은 Secret을 조용히 D1 키로 대신하지 않는다(재확인 2 R-4a). api.ts가 먼저 막지만 한 번 더
  if (cfg.signingKey === 'invalid') throw new HttpError(503, 'challenge-key-invalid');
  if (cfg.challengeKey) return { current: cfg.challengeKey, accept: [cfg.challengeKey, ...(cfg.challengeKeyPrevious ? [cfg.challengeKeyPrevious] : [])] };
  if (!dbSecretCache) {
    const read = () => db.prepare("SELECT value FROM app_config WHERE key = 'challenge_key'").first<{ value: string }>();
    let row = await read();
    if (!row) {
      await db.prepare("INSERT OR IGNORE INTO app_config (key, value) VALUES ('challenge_key', ?)").bind(randomId(32)).run();
      row = await read();
    }
    if (!row) throw new Error('challenge key missing');
    dbSecretCache = row.value;
  }
  return { current: dbSecretCache, accept: [dbSecretCache] };
}

export async function challengeCookie(db: D1Database, cfg: Config, ch: Omit<Challenge, 'e'>): Promise<string> {
  const token = await signValue((await signingKeys(db, cfg)).current, { ...ch, e: Date.now() + CHALLENGE_MS });
  return `${CHALLENGE_COOKIE}=${token}; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=${CHALLENGE_MS / 1000}`;
}

export const CLEAR_CHALLENGE = `${CHALLENGE_COOKIE}=; Path=/api/auth; HttpOnly; Secure; SameSite=Strict; Max-Age=0`;

/** 서명·목적·만료가 맞는 챌린지(아직 '사용' 처리 전). 아니면 null. 교체 중이면 옛 키 서명도 받는다 */
export async function readChallenge(db: D1Database, cfg: Config, request: Request, purpose: Challenge['p']): Promise<Challenge | null> {
  const token = cookie(request, CHALLENGE_COOKIE);
  for (const k of (await signingKeys(db, cfg)).accept) {
    const ch = await verifyValue<Challenge>(k, token);
    if (ch) return ch.p === purpose && typeof ch.c === 'string' && ch.e > Date.now() ? ch : null;
  }
  return null;
}

/**
 * IP의 하루 가명(재확인 R-2): HMAC(서명 키, 날짜|IP 묶음) 앞 22자. 원문 IP는 어디에도 저장하지 않고, 날짜가 바뀌면 같은 IP도 다른 값이 된다.
 * IP는 Cloudflare가 붙이는 CF-Connecting-IP. IPv6는 앞 64비트(/64)로 묶는다(재확인 2 R-2a, ip.ts). 없으면 'unknown' 한 묶음(더 엄격해짐).
 * 서명 키로 만들므로 하루 중간에 키를 바꾸면 그날의 IP별 가입 수가 새로 시작된다(재확인 2 R-4b, docs/DEPLOY_CLOUDFLARE.md §B-7).
 */
export async function ipKey(db: D1Database, cfg: Config, request: Request): Promise<string> {
  const bucket = ipBucket(request.headers.get('cf-connecting-ip')?.slice(0, 64));
  return `signup-ip:${(await hmac((await signingKeys(db, cfg)).current, `ip|${utcDay()}|${bucket}`)).slice(0, 22)}`;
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

/** 감사 기록 문장(추가만). 묶음에 함께 넣는다 */
export const auditStmt = (db: D1Database, actorId: string | null, action: string, target: string | null = null): D1PreparedStatement =>
  db.prepare('INSERT INTO audit_log (actor_id, action, target, detail, at) VALUES (?, ?, ?, NULL, ?)').bind(actorId, action, target, Date.now());
