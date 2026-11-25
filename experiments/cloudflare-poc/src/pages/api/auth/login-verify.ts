import { verifyAuthenticationResponse } from '@simplewebauthn/server';
import type { APIRoute } from 'astro';
import { DB, fromB64url, json, rp, sameOrigin, sessionCookie, takeChallenge } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const chal = await takeChallenge(request);
  if (!chal) return json({ error: 'challenge-expired' }, 400);
  const body = (await request.json()) as { id: string };
  const cred = await DB().prepare('SELECT id, user_id, public_key, counter, transports FROM credentials WHERE id = ?').bind(body.id).first();
  if (!cred) return json({ error: 'unknown-credential' }, 400);
  const { rpID, origin } = rp(request);
  const t0 = Date.now();
  let v;
  try {
    v = await verifyAuthenticationResponse({
      response: body as never,
      expectedChallenge: chal.challenge,
      expectedOrigin: origin,
      expectedRPID: rpID,
      credential: { id: cred.id, publicKey: fromB64url(cred.public_key), counter: cred.counter, transports: JSON.parse(cred.transports ?? '[]') },
    });
  } catch (e) {
    return json({ error: 'verify-failed', detail: String((e as Error).message) }, 400);
  }
  if (!v.verified) return json({ error: 'not-verified' }, 400);
  await DB().prepare('UPDATE credentials SET counter = ? WHERE id = ?').bind(v.authenticationInfo.newCounter, cred.id).run();
  return json({ ok: true, verifyMs: Date.now() - t0 }, 200, { 'set-cookie': await sessionCookie(cred.user_id) });
};
