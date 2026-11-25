// Turnstile 서버 검증(선택, 재확인 R-2). 사용자가 대시보드에서 위젯을 만들고 사이트 키(vars)·비밀 키(Secret)를 넣었을 때만 켜진다.
// 공식 문서(2026-11-16 갱신): POST https://challenges.cloudflare.com/turnstile/v0/siteverify, 폼 또는 JSON, 토큰 5분·한 번만, 2048자 이하.
// 'hostname'은 위젯이 뜬 호스트 — 사이트 주소(rpID)와 비교한다. 공식 시험용 비밀 키는 항상 hostname 'example.com'을 돌려주므로 그때만 건너뛴다.
import { HttpError, randomId } from './http';

export const SITEVERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify';
/** 공식 시험용 비밀 키(1x 통과·2x 실패·3x 이미 쓴 토큰) */
const TEST_SECRET = /^[123]x0{31}AA$/;

export interface SiteverifyResult {
  success?: boolean;
  hostname?: string;
  'error-codes'?: string[];
}

/** 통과하면 아무것도 돌려주지 않고, 아니면 HttpError(403 turnstile-failed / 503 turnstile-unavailable) */
export async function verifyTurnstile(
  opts: { secret: string; token: unknown; ip: string | null; expectedHost: string },
  fetchImpl: typeof fetch = fetch,
): Promise<void> {
  if (typeof opts.token !== 'string' || !opts.token || opts.token.length > 2048) throw new HttpError(403, 'turnstile-required');
  const form = new FormData();
  form.append('secret', opts.secret);
  form.append('response', opts.token);
  if (opts.ip) form.append('remoteip', opts.ip);
  form.append('idempotency_key', crypto.randomUUID?.() ?? randomId());
  let res: SiteverifyResult;
  try {
    const r = await fetchImpl(SITEVERIFY_URL, { method: 'POST', body: form });
    res = (await r.json()) as SiteverifyResult;
  } catch {
    throw new HttpError(503, 'turnstile-unavailable');
  }
  if (res.success !== true) throw new HttpError(403, 'turnstile-failed');
  if (!TEST_SECRET.test(opts.secret) && res.hostname !== opts.expectedHost) throw new HttpError(403, 'turnstile-failed');
}
