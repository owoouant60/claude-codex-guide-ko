// 서버 API(ADR-003). Worker에서만 실행된다. 정적 배포(대시보드 업로드)에는 이 코드가 없고, 화면은 /api/health 실패로 '서버 없음'을 알아챈다.
// _headers는 Worker가 만든 응답에 적용되지 않으므로(공식 문서) 보안 헤더는 json()에서 직접 붙인다.
import type { D1Database } from './d1';

export interface ApiEnv {
  DB?: D1Database;
}

const SECURITY_HEADERS: Record<string, string> = {
  'content-type': 'application/json; charset=utf-8',
  'cache-control': 'no-store',
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-robots-tag': 'noindex',
  'content-security-policy': "default-src 'none'; frame-ancestors 'none'",
};

export function json(data: unknown, status = 200, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), { status, headers: { ...SECURITY_HEADERS, ...extra } });
}

async function health(env: ApiEnv): Promise<Response> {
  let db = false;
  if (env.DB) {
    try {
      db = (await env.DB.prepare('SELECT 1 AS ok').first<{ ok: number }>())?.ok === 1;
    } catch {
      db = false;
    }
  }
  return json({ ok: true, server: true, db });
}

export async function handleApi(request: Request, env: ApiEnv): Promise<Response> {
  const path = new URL(request.url).pathname.replace(/\/+$/, '');
  try {
    if (path === '/api/health' && request.method === 'GET') return await health(env);
    return json({ error: 'not-found' }, 404);
  } catch (e) {
    console.error('api-error', path, e);
    return json({ error: 'server-error' }, 500);
  }
}
