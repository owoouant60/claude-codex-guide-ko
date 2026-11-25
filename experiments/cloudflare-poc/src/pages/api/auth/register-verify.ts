// 패스키 등록 2단계: 검증 → 사용자·자격 증명 저장 → 세션 발급
import { verifyRegistrationResponse } from '@simplewebauthn/server';
import type { APIRoute } from 'astro';
import { b64url, DB, json, rp, sameOrigin, sessionCookie, takeChallenge } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const chal = await takeChallenge(request);
  if (!chal?.user_id || !chal.user_name) return json({ error: 'challenge-expired' }, 400);
  const { rpID, origin } = rp(request);
  const t0 = Date.now();
  let v;
  try {
    v = await verifyRegistrationResponse({ response: await request.json(), expectedChallenge: chal.challenge, expectedOrigin: origin, expectedRPID: rpID });
  } catch (e) {
    return json({ error: 'verify-failed', detail: String((e as Error).message) }, 400);
  }
  if (!v.verified || !v.registrationInfo) return json({ error: 'not-verified' }, 400);
  const { credential } = v.registrationInfo;
  const db = DB();
  await db.batch([
    db.prepare('INSERT INTO users (id, name, role, created_at) VALUES (?, ?, ?, ?)').bind(chal.user_id, chal.user_name, 'user', Date.now()),
    db
      .prepare('INSERT INTO credentials (id, user_id, public_key, counter, transports) VALUES (?, ?, ?, ?, ?)')
      .bind(credential.id, chal.user_id, b64url(credential.publicKey), credential.counter, JSON.stringify(credential.transports ?? [])),
  ]);
  return json({ ok: true, user: { id: chal.user_id, name: chal.user_name }, verifyMs: Date.now() - t0 }, 200, { 'set-cookie': await sessionCookie(chal.user_id) });
};
