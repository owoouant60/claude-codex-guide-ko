// 패스키(WebAuthn) 가입·로그인(ADR-003 §4(a), POC 17/17). 이메일·비밀번호 없음, 이름 입력 없이 재로그인(발견 가능한 자격 증명).
import { generateAuthenticationOptions, generateRegistrationOptions, verifyAuthenticationResponse, verifyRegistrationResponse } from '@simplewebauthn/server';
import { cleanDisplayName } from '../lib/syncData';
import type { D1Database } from './d1';
import { b64url, fromB64url, HttpError, json, randomId, readJson } from './http';
import { audit, CLEAR_CHALLENGE, createSession, saveChallenge, takeChallenge } from './session';

const RP_NAME = 'Claude Code × Codex 활용 가이드';
const rp = (request: Request) => {
  const u = new URL(request.url);
  return { rpID: u.hostname, origin: u.origin };
};

export async function registerOptions(db: D1Database, request: Request): Promise<Response> {
  const body = await readJson<{ displayName?: unknown }>(request);
  const displayName = cleanDisplayName(body.displayName);
  if (!displayName) throw new HttpError(400, 'display-name-required');
  const userId = randomId();
  const options = await generateRegistrationOptions({
    rpName: RP_NAME,
    rpID: rp(request).rpID,
    userName: displayName,
    userID: new TextEncoder().encode(userId),
    attestationType: 'none',
    authenticatorSelection: { residentKey: 'required', userVerification: 'preferred' },
  });
  return json(options, 200, { 'set-cookie': await saveChallenge(db, options.challenge, 'register', userId, displayName) });
}

export async function registerVerify(db: D1Database, request: Request): Promise<Response> {
  const chal = await takeChallenge(db, request, 'register');
  if (!chal?.user_id || !chal.display_name) throw new HttpError(400, 'challenge-expired');
  const { rpID, origin } = rp(request);
  let v;
  try {
    v = await verifyRegistrationResponse({ response: await readJson(request), expectedChallenge: chal.challenge, expectedOrigin: origin, expectedRPID: rpID });
  } catch {
    throw new HttpError(400, 'verify-failed');
  }
  if (!v.verified || !v.registrationInfo) throw new HttpError(400, 'not-verified');
  const { credential } = v.registrationInfo;
  const now = Date.now();
  await db.batch([
    // 역할은 항상 'user'로 만든다. 관리자 지정은 DB에서만(wrangler d1 execute) — 요청 값으로 정하지 않는다
    db.prepare("INSERT INTO users (id, display_name, role, created_at) VALUES (?, ?, 'user', ?)").bind(chal.user_id, chal.display_name, now),
    db
      .prepare('INSERT INTO credentials (id, user_id, public_key, counter, transports, created_at, last_used_at) VALUES (?, ?, ?, ?, ?, ?, ?)')
      .bind(credential.id, chal.user_id, b64url(credential.publicKey), credential.counter, JSON.stringify(credential.transports ?? []), now, now),
  ]);
  await audit(db, chal.user_id, 'register');
  return json({ ok: true, user: { id: chal.user_id, displayName: chal.display_name, role: 'user' } }, 200, [
    ['set-cookie', await createSession(db, chal.user_id)],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}

export async function loginOptions(db: D1Database, request: Request): Promise<Response> {
  const options = await generateAuthenticationOptions({ rpID: rp(request).rpID, userVerification: 'preferred' });
  return json(options, 200, { 'set-cookie': await saveChallenge(db, options.challenge, 'login', null, null) });
}

export async function loginVerify(db: D1Database, request: Request): Promise<Response> {
  const chal = await takeChallenge(db, request, 'login');
  if (!chal) throw new HttpError(400, 'challenge-expired');
  const body = await readJson<{ id?: unknown }>(request);
  if (typeof body.id !== 'string') throw new HttpError(400, 'bad-request');
  const cred = await db
    .prepare('SELECT id, user_id, public_key, counter, transports FROM credentials WHERE id = ?')
    .bind(body.id)
    .first<{ id: string; user_id: string; public_key: string; counter: number; transports: string }>();
  if (!cred) throw new HttpError(400, 'unknown-credential');
  const { rpID, origin } = rp(request);
  let v;
  try {
    v = await verifyAuthenticationResponse({
      response: body as never,
      expectedChallenge: chal.challenge,
      expectedOrigin: origin,
      expectedRPID: rpID,
      credential: { id: cred.id, publicKey: fromB64url(cred.public_key), counter: cred.counter, transports: JSON.parse(cred.transports || '[]') },
    });
  } catch {
    throw new HttpError(400, 'verify-failed');
  }
  if (!v.verified) throw new HttpError(400, 'not-verified');
  await db.prepare('UPDATE credentials SET counter = ?, last_used_at = ? WHERE id = ?').bind(v.authenticationInfo.newCounter, Date.now(), cred.id).run();
  await audit(db, cred.user_id, 'login');
  return json({ ok: true }, 200, [
    ['set-cookie', await createSession(db, cred.user_id)],
    ['set-cookie', CLEAR_CHALLENGE],
  ]);
}
