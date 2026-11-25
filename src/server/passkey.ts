// 패스키(WebAuthn) 가입·로그인(ADR-003 §4(a), POC 17/17). 이메일·비밀번호 없음, 이름 입력 없이 재로그인(발견 가능한 자격 증명).
// 보안 검토 반영: rpID·origin은 설정값(M-1), 사용자 확인(지문·PIN) 필수(L-5), 익명 요청은 DB에 쓰지 않음·가입 상한·쓰기 예산(H-1).
// 순서 원칙: 값싼 검사(서명 쿠키) → 암호 확인(CPU만) → DB 읽기(상한) → 한 번의 묶음 쓰기. 확인에 실패한 요청은 한 행도 쓰지 않는다.
import { generateAuthenticationOptions, generateRegistrationOptions, verifyAuthenticationResponse, verifyRegistrationResponse } from '@simplewebauthn/server';
import { cleanDisplayName } from '../lib/syncData';
import type { Config, Ctx } from './config';
import type { D1Database } from './d1';
import { b64url, BODY_LIMIT, fromB64url, HttpError, json, randomId, readJson } from './http';
import { addUsage, assertBudget, chargeUser, usageOf, utcDay } from './limits';
import { auditStmt, challengeCookie, CLEAR_CHALLENGE, consumeChallenge, newSession, readChallenge, runOnce } from './session';

const RP_NAME = 'Claude Code × Codex 활용 가이드';

async function assertSignupOpen(db: D1Database, cfg: Config): Promise<void> {
  if ((await usageOf(db, 'signup')) >= cfg.maxSignupsPerDay) throw new HttpError(429, 'signup-limit');
}

export async function registerOptions({ db, request, cfg }: Ctx): Promise<Response> {
  const body = await readJson<{ displayName?: unknown }>(request, BODY_LIMIT.auth);
  const displayName = cleanDisplayName(body.displayName);
  if (!displayName) throw new HttpError(400, 'display-name-required');
  await assertSignupOpen(db, cfg);
  const userId = randomId();
  const options = await generateRegistrationOptions({
    rpName: RP_NAME,
    rpID: cfg.rpID,
    userName: displayName,
    userID: new TextEncoder().encode(userId),
    attestationType: 'none',
    authenticatorSelection: { residentKey: 'required', userVerification: 'required' },
  });
  // DB에는 쓰지 않는다: 챌린지·새 ID·이름은 서명 쿠키(5분)에만
  return json(options, 200, { 'set-cookie': await challengeCookie(db, { c: options.challenge, p: 'register', u: userId, n: displayName }) });
}

export async function registerVerify({ db, request, cfg }: Ctx): Promise<Response> {
  const ch = await readChallenge(db, request, 'register');
  if (!ch?.u || !ch.n) throw new HttpError(400, 'challenge-expired');
  let v;
  try {
    v = await verifyRegistrationResponse({
      response: await readJson(request, BODY_LIMIT.auth),
      expectedChallenge: ch.c,
      expectedOrigin: cfg.siteOrigin,
      expectedRPID: cfg.rpID,
      requireUserVerification: true,
    });
  } catch (e) {
    if (e instanceof HttpError) throw e;
    throw new HttpError(400, 'verify-failed');
  }
  if (!v.verified || !v.registrationInfo) throw new HttpError(400, 'not-verified');
  // 상한: 오늘 가입 수 → 전체 인원(D1 용량 보호). 가입 확인까지 온 요청만 인원을 센다(읽기 비용을 익명 요청에 쓰지 않게)
  await assertSignupOpen(db, cfg);
  const total = (await db.prepare('SELECT COUNT(*) AS n FROM users').first<{ n: number }>())?.n ?? 0;
  if (total >= cfg.maxUsers) throw new HttpError(403, 'signup-closed');
  const rows = 8; // 사용 챌린지·사용자·패스키·세션·감사 + 사용량 3
  await assertBudget(db, cfg, { quota_day: '', quota_writes: 0 }, rows, 'auth_writes');
  const { credential } = v.registrationInfo;
  const now = Date.now();
  const session = await newSession(db, ch.u);
  await runOnce(db, [
    await consumeChallenge(db, ch),
    // 역할은 항상 'user'로 만든다. 관리자 지정은 DB에서만(wrangler d1 execute) — 요청 값으로 정하지 않는다
    db.prepare("INSERT INTO users (id, display_name, role, created_at, quota_day, quota_writes) VALUES (?, ?, 'user', ?, ?, ?)").bind(ch.u, ch.n, now, utcDay(), rows),
    db
      .prepare('INSERT INTO credentials (id, user_id, public_key, counter, transports, created_at, last_used_at) VALUES (?, ?, ?, ?, ?, ?, ?)')
      .bind(credential.id, ch.u, b64url(credential.publicKey), credential.counter, JSON.stringify(credential.transports ?? []), now, now),
    session.stmt,
    auditStmt(db, ch.u, 'register'),
    addUsage(db, 'signup', 1),
    addUsage(db, 'auth_writes', rows),
  ]);
  return json({ ok: true, user: { id: ch.u, displayName: ch.n, role: 'user' } }, 200, [
    ['set-cookie', session.setCookie],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}

export async function loginOptions({ db, cfg }: Ctx): Promise<Response> {
  const options = await generateAuthenticationOptions({ rpID: cfg.rpID, userVerification: 'required' });
  return json(options, 200, { 'set-cookie': await challengeCookie(db, { c: options.challenge, p: 'login' }) });
}

export async function loginVerify({ db, request, cfg }: Ctx): Promise<Response> {
  const ch = await readChallenge(db, request, 'login');
  if (!ch) throw new HttpError(400, 'challenge-expired');
  const body = await readJson<{ id?: unknown }>(request, BODY_LIMIT.auth);
  if (typeof body.id !== 'string' || body.id.length > 1024) throw new HttpError(400, 'bad-request');
  const cred = await db
    .prepare(
      'SELECT c.id, c.user_id, c.public_key, c.counter, c.transports, u.quota_day, u.quota_writes FROM credentials c JOIN users u ON u.id = c.user_id WHERE c.id = ?',
    )
    .bind(body.id)
    .first<{ id: string; user_id: string; public_key: string; counter: number; transports: string; quota_day: string; quota_writes: number }>();
  if (!cred) throw new HttpError(400, 'unknown-credential');
  let v;
  try {
    v = await verifyAuthenticationResponse({
      response: body as never,
      expectedChallenge: ch.c,
      expectedOrigin: cfg.siteOrigin,
      expectedRPID: cfg.rpID,
      requireUserVerification: true,
      credential: { id: cred.id, publicKey: fromB64url(cred.public_key), counter: cred.counter, transports: JSON.parse(cred.transports || '[]') },
    });
  } catch {
    throw new HttpError(400, 'verify-failed');
  }
  if (!v.verified) throw new HttpError(400, 'not-verified');
  const rows = 6; // 사용 챌린지·패스키 횟수·세션·감사·계정 사용량·전체 사용량
  const quota = { id: cred.user_id, quota_day: cred.quota_day, quota_writes: cred.quota_writes };
  await assertBudget(db, cfg, quota, rows, 'auth_writes');
  const session = await newSession(db, cred.user_id);
  await runOnce(db, [
    await consumeChallenge(db, ch),
    db.prepare('UPDATE credentials SET counter = ?, last_used_at = ? WHERE id = ?').bind(v.authenticationInfo.newCounter, Date.now(), cred.id),
    session.stmt,
    auditStmt(db, cred.user_id, 'login'),
    chargeUser(db, quota, rows, false),
    addUsage(db, 'auth_writes', rows),
  ]);
  return json({ ok: true }, 200, [
    ['set-cookie', session.setCookie],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}
