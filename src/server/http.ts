// HTTP 공용: JSON 응답(보안 헤더 포함), 같은 출처 확인, 쿠키, 본문 읽기(크기 제한).
// _headers는 Worker가 만든 응답에 적용되지 않으므로(공식 문서) 보안 헤더는 여기서 직접 붙인다.

const SECURITY_HEADERS: Record<string, string> = {
  'content-type': 'application/json; charset=utf-8',
  'cache-control': 'no-store',
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-robots-tag': 'noindex',
  'content-security-policy': "default-src 'none'; frame-ancestors 'none'",
};

export function json(data: unknown, status = 200, extra: Record<string, string> | [string, string][] = {}): Response {
  const headers = new Headers(SECURITY_HEADERS);
  for (const [k, v] of Array.isArray(extra) ? extra : Object.entries(extra)) headers.append(k, v);
  return new Response(JSON.stringify(data), { status, headers });
}

export class HttpError extends Error {
  readonly status: number;
  readonly code: string;
  constructor(status: number, code: string) {
    super(code);
    this.status = status;
    this.code = code;
  }
}

const STATE_CHANGING = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

/**
 * 상태를 바꾸는 요청은 같은 출처에서 온 JSON만 받는다(CSRF 방어: SameSite=Lax 쿠키 + Origin 확인 + JSON 본문 → 다른 사이트의 폼으로는 보낼 수 없음)
 */
export function assertSameOrigin(request: Request): void {
  if (!STATE_CHANGING.has(request.method)) return;
  if (request.headers.get('origin') !== new URL(request.url).origin) throw new HttpError(403, 'bad-origin');
  if (!(request.headers.get('content-type') ?? '').toLowerCase().startsWith('application/json')) throw new HttpError(415, 'json-only');
}

/** 본문 상한(글자 수). 가장 큰 요청 = 내 프롬프트 100개 × 20,000자(LIMITS) + 여유 */
const MAX_BODY = 2_500_000;

export async function readJson<T = unknown>(request: Request): Promise<T> {
  // 글자당 최대 4바이트(UTF-8). 길이 헤더가 이미 넘으면 읽지 않고 거절
  if (Number(request.headers.get('content-length') ?? 0) > MAX_BODY * 4) throw new HttpError(413, 'too-large');
  const text = await request.text();
  if (text.length > MAX_BODY) throw new HttpError(413, 'too-large');
  if (!text) return {} as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new HttpError(400, 'bad-json');
  }
}

export function cookie(request: Request, name: string): string | undefined {
  for (const part of (request.headers.get('cookie') ?? '').split(/;\s*/)) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i) === name) return part.slice(i + 1);
  }
  return undefined;
}

const enc = new TextEncoder();
export const b64url = (buf: ArrayBuffer | Uint8Array) =>
  btoa(String.fromCharCode(...new Uint8Array(buf)))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '');
export const fromB64url = (s: string) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), (c) => c.charCodeAt(0));
export const sha256 = async (s: string) => b64url(await crypto.subtle.digest('SHA-256', enc.encode(s)));
export const randomId = (bytes = 16) => b64url(crypto.getRandomValues(new Uint8Array(bytes)));
