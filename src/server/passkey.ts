// 패스키(WebAuthn) 가입·로그인(ADR-003 §4(a), POC 17/17). 이메일·비밀번호 없음, 이름 입력 없이 재로그인(발견 가능한 자격 증명).
// 보안 검토 반영: rpID·origin은 설정값(M-1), 사용자 확인(지문·PIN) 필수(L-5), 익명 요청은 DB에 쓰지 않음·가입 상한·쓰기 예산(H-1),
// 예산은 조건부 원자 예약(재확인 R-1·R-3), IP(해시)별 하루 가입 상한·선택 Turnstile(R-2), 서명 키는 Secret 우선(R-4).
// 순서 원칙: 값싼 검사(서명 쿠키) → 암호 확인(CPU만) → 상한 예약(원자적) → 한 번의 묶음 쓰기. 확인에 실패한 요청은 한 행도 쓰지 않는다.
import { generateAuthenticationOptions, generateRegistrationOptions, verifyAuthenticationResponse, verifyRegistrationResponse } from '@simplewebauthn/server';
import { passkeyName } from '../lib/passkeyName';
import { cleanDisplayName } from '../lib/syncData';
import type { Ctx } from './config';
import { b64url, BODY_LIMIT, fromB64url, HttpError, json, randomId, readJson } from './http';
import { usageOf, utcDay, withBudget } from './limits';
import { auditStmt, challengeCookie, CLEAR_CHALLENGE, consumeChallenge, ipKey, newSession, readChallenge, runOnce } from './session';
import { verifyTurnstile } from './turnstile';

const RP_NAME = 'Claude Code × Codex 활용 가이드';

/** 빠른 실패(읽기만): 오늘 전체·이 IP의 가입이 이미 상한이면 옵션을 주지 않는다. 최종 판단은 가입 확인의 원자 예약 */
async function signupLooksOpen({ db, request, cfg }: Ctx): Promise<void> {
  if ((await usageOf(db, 'signup')) >= cfg.maxSignupsPerDay) throw new HttpError(429, 'signup-limit');
  if ((await usageOf(db, await ipKey(db, cfg, request))) >= cfg.maxSignupsPerIpPerDay) throw new HttpError(429, 'signup-ip-limit');
}

export async function registerOptions(ctx: Ctx): Promise<Response> {
  const { db, request, cfg } = ctx;
  const body = await readJson<{ displayName?: unknown; turnstileToken?: unknown }>(request, BODY_LIMIT.auth);
  const displayName = cleanDisplayName(body.displayName);
  if (!displayName) throw new HttpError(400, 'display-name-required');
  await signupLooksOpen(ctx);
  // 선택: Turnstile이 켜져 있으면(사이트 키 + 비밀 키) 봇 확인 토큰을 서버에서 검증한 뒤에만 챌린지를 준다
  if (cfg.turnstile)
    await verifyTurnstile({ secret: cfg.turnstile.secret, token: body.turnstileToken, ip: request.headers.get('cf-connecting-ip'), expectedHost: cfg.rpID });
  const userId = randomId();
  // 기기의 패스키 목록에 보이는 이름: 표시 이름 + 계정 ID 앞 4자(같은 이름의 지운 계정·남은 패스키와 구별, src/lib/passkeyName.ts).
  // 사이트 안에서 쓰는 표시 이름(users.display_name)은 그대로다
  const label = passkeyName(displayName, userId);
  const options = await generateRegistrationOptions({
    rpName: RP_NAME,
    rpID: cfg.rpID,
    userName: label,
    userDisplayName: label,
    userID: new TextEncoder().encode(userId),
    attestationType: 'none',
    authenticatorSelection: { residentKey: 'required', userVerification: 'required' },
  });
  // DB에는 쓰지 않는다: 챌린지·새 ID·이름은 서명 쿠키(5분)에만
  return json(options, 200, { 'set-cookie': await challengeCookie(db, cfg, { c: options.challenge, p: 'register', u: userId, n: displayName }) });
}

export async function registerVerify(ctx: Ctx): Promise<Response> {
  const { db, request, cfg } = ctx;
  const ch = await readChallenge(db, cfg, request, 'register');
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
  // 전체 인원(D1 용량 보호). 가입 확인까지 온 요청만 센다(읽기 비용을 익명 요청에 쓰지 않게).
  // 동시 가입 몇 건만큼 넘을 수 있지만, 아래 하루 가입 예약이 원자적이라 넘침은 그날 상한(기본 30명) 이내
  const total = (await db.prepare('SELECT COUNT(*) AS n FROM users').first<{ n: number }>())?.n ?? 0;
  if (total >= cfg.maxUsers) throw new HttpError(403, 'signup-closed');
  const { credential } = v.registrationInfo;
  const userId = ch.u;
  const name = ch.n;
  const now = Date.now();
  const rows = 8; // 사용 챌린지·사용자·패스키·세션·감사 + 예약 3(IP 가입·전체 가입·로그인 쓰기)
  const session = await newSession(db, userId);
  await withBudget(db, cfg, async (b) => {
    await b.signupFromIp(await ipKey(db, cfg, request));
    await b.usage('signup', 1);
    await b.usage('auth_writes', rows);
    await runOnce(db, [
      await consumeChallenge(db, ch),
      // 역할은 항상 'user'로 만든다. 관리자 지정은 DB에서만(wrangler d1 execute) — 요청 값으로 정하지 않는다
      db.prepare("INSERT INTO users (id, display_name, role, created_at, quota_day, quota_writes) VALUES (?, ?, 'user', ?, ?, ?)").bind(userId, name, now, utcDay(), rows),
      db
        .prepare('INSERT INTO credentials (id, user_id, public_key, counter, transports, created_at, last_used_at) VALUES (?, ?, ?, ?, ?, ?, ?)')
        .bind(credential.id, userId, b64url(credential.publicKey), credential.counter, JSON.stringify(credential.transports ?? []), now, now),
      session.stmt,
      auditStmt(db, userId, 'register'),
    ]);
  });
  return json({ ok: true, user: { id: userId, displayName: name, role: 'user' } }, 200, [
    ['set-cookie', session.setCookie],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}

export async function loginOptions({ db, cfg }: Ctx): Promise<Response> {
  const options = await generateAuthenticationOptions({ rpID: cfg.rpID, userVerification: 'required' });
  return json(options, 200, { 'set-cookie': await challengeCookie(db, cfg, { c: options.challenge, p: 'login' }) });
}

export async function loginVerify({ db, request, cfg }: Ctx): Promise<Response> {
  const ch = await readChallenge(db, cfg, request, 'login');
  if (!ch) throw new HttpError(400, 'challenge-expired');
  const body = await readJson<{ id?: unknown }>(request, BODY_LIMIT.auth);
  if (typeof body.id !== 'string' || body.id.length > 1024) throw new HttpError(400, 'bad-request');
  const cred = await db
    .prepare('SELECT id, user_id, public_key, counter, transports FROM credentials WHERE id = ?')
    .bind(body.id)
    .first<{ id: string; user_id: string; public_key: string; counter: number; transports: string }>();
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
  const rows = 6; // 사용 챌린지·패스키 횟수·세션·감사 + 예약 2(계정·전체 로그인 쓰기)
  const session = await newSession(db, cred.user_id);
  await withBudget(db, cfg, async (b) => {
    await b.user(cred.user_id, rows);
    await b.usage('auth_writes', rows);
    await runOnce(db, [
      await consumeChallenge(db, ch),
      db.prepare('UPDATE credentials SET counter = ?, last_used_at = ? WHERE id = ?').bind(v.authenticationInfo.newCounter, Date.now(), cred.id),
      session.stmt,
      auditStmt(db, cred.user_id, 'login'),
    ]);
  });
  // 브라우저가 Signal API로 기기의 패스키 목록을 이 계정의 실제 패스키에 맞추도록, 로그인한 본인에게만 자기 계정의 패스키 ID와 이름을 준다
  // (로그인 성공 뒤라 다른 계정에 대해서는 아무것도 알려 주지 않는다)
  const [mine, me] = await db.batch([
    db.prepare('SELECT id FROM credentials WHERE user_id = ? ORDER BY created_at').bind(cred.user_id),
    db.prepare('SELECT display_name FROM users WHERE id = ?').bind(cred.user_id),
  ]);
  const displayName = (me.results[0] as { display_name?: string } | undefined)?.display_name ?? '';
  return json({ ok: true, passkeys: { userId: cred.user_id, name: passkeyName(displayName, cred.user_id), ids: (mine.results as { id: string }[]).map((r) => r.id) } }, 200, [
    ['set-cookie', session.setCookie],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}
