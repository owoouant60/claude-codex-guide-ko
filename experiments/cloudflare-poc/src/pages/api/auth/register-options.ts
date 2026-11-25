// 패스키 등록 1단계: 옵션 발급. 이메일 없이 기기 인증만으로 계정 생성(ADR-003 로그인 방식)
import { generateRegistrationOptions } from '@simplewebauthn/server';
import type { APIRoute } from 'astro';
import { json, randomId, rp, sameOrigin, saveChallenge } from '../../../lib/server';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const bad = sameOrigin(request);
  if (bad) return bad;
  const { name } = (await request.json().catch(() => ({}))) as { name?: string };
  const userName = String(name ?? '').trim().slice(0, 40);
  if (!userName) return json({ error: 'name-required' }, 400);
  const userId = randomId();
  const { rpID } = rp(request);
  const options = await generateRegistrationOptions({
    rpName: 'Claude Code x Codex guide (POC)',
    rpID,
    userName,
    userID: new TextEncoder().encode(userId),
    attestationType: 'none',
    authenticatorSelection: { residentKey: 'required', userVerification: 'preferred' },
  });
  return json(options, 200, { 'set-cookie': await saveChallenge(options.challenge, userId, userName) });
};
