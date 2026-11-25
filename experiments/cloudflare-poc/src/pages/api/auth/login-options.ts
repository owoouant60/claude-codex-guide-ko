import { generateAuthenticationOptions } from '@simplewebauthn/server';
import type { APIRoute } from 'astro';
import { json, rp, sameOrigin, saveChallenge } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  // 사용자 이름을 묻지 않는 '발견 가능한 자격 증명(passkey)' 로그인
  const options = await generateAuthenticationOptions({ rpID: rp(request).rpID, userVerification: 'preferred' });
  return json(options, 200, { 'set-cookie': await saveChallenge(options.challenge, null, null) });
};
