// HTTP 공용: JSON 응답(보안 헤더 포함), 같은 출처 확인, 쿠키, 본문 읽기(크기 제한), 서명(HMAC).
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
 * 상태를 바꾸는 요청은 사이트 주소(설정값)에서 온 JSON만 받는다
 * (CSRF 방어: SameSite=Lax 쿠키 + Origin 확인 + JSON 본문 → 다른 사이트의 폼으로는 보낼 수 없음)
 */
export function assertSameOrigin(request: Request, siteOrigin: string): void {
  if (!STATE_CHANGING.has(request.method)) return;
  if (request.headers.get('origin') !== siteOrigin) throw new HttpError(403, 'bad-origin');
  if (!(request.headers.get('content-type') ?? '').toLowerCase().startsWith('application/json')) throw new HttpError(415, 'json-only');
}

/** 본문 상한(바이트). 로그인 전 경로는 작게(패스키 응답은 수 KB), 동기화는 계정 상한(LIMITS)에 맞춰 */
export const BODY_LIMIT = { auth: 16 * 1024, sync: 512 * 1024 } as const;

/**
 * 본문을 읽으며 누적 크기가 상한을 넘는 즉시 멈춘다(길이 헤더가 없는 청크 전송도, 검토 L-4).
 */
export async function readJson<T = unknown>(request: Request, maxBytes: number = BODY_LIMIT.auth): Promise<T> {
  if (Number(request.headers.get('content-length') ?? 0) > maxBytes) throw new HttpError(413, 'too-large');
  let text = '';
  if (request.body) {
    const reader = request.body.getReader();
    const chunks: Uint8Array[] = [];
    let size = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > maxBytes) {
        await reader.cancel().catch(() => undefined);
        throw new HttpError(413, 'too-large');
      }
      chunks.push(value);
    }
    const all = new Uint8Array(size);
    let at = 0;
    for (const c of chunks) {
      all.set(c, at);
      at += c.byteLength;
    }
    text = new TextDecoder().decode(all);
  }
  if (!text) return {} as T;
  let v: unknown;
  try {
    v = JSON.parse(text);
  } catch {
    throw new HttpError(400, 'bad-json');
  }
  // 모든 경로는 JSON 객체를 받는다 — null·배열·숫자·문자열은 400(관리자 보안 검토 L-4: null 본문이 500이 되던 문제)
  if (!v || typeof v !== 'object' || Array.isArray(v)) throw new HttpError(400, 'bad-json');
  return v as T;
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

/** 키 문자열의 UTF-8 바이트를 HMAC 키로(Workers Secret은 어떤 형식의 문자열이든 받게) */
const hmacKey = (secret: string, usage: KeyUsage) => crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, [usage]);

/** HMAC-SHA256 값(base64url) — IP 해시 등 되돌릴 수 없는 가명용 */
export async function hmac(secret: string, text: string): Promise<string> {
  return b64url(await crypto.subtle.sign('HMAC', await hmacKey(secret, 'sign'), enc.encode(text)));
}

/** 값에 서명을 붙인다: base64url(JSON).base64url(HMAC) */
export async function signValue(secret: string, value: unknown): Promise<string> {
  const body = b64url(enc.encode(JSON.stringify(value)));
  const sig = await crypto.subtle.sign('HMAC', await hmacKey(secret, 'sign'), enc.encode(body));
  return `${body}.${b64url(sig)}`;
}

/** 서명이 맞으면 값, 아니면 null(상수 시간 비교는 WebCrypto verify가 한다) */
export async function verifyValue<T>(secret: string, token: string | undefined): Promise<T | null> {
  if (!token || token.length > 2048) return null;
  const [body, sig] = token.split('.');
  if (!body || !sig) return null;
  try {
    const ok = await crypto.subtle.verify('HMAC', await hmacKey(secret, 'verify'), fromB64url(sig), enc.encode(body));
    return ok ? (JSON.parse(new TextDecoder().decode(fromB64url(body))) as T) : null;
  } catch {
    return null;
  }
}
