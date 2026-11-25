// 서버 API(ADR-003). Worker에서만 실행된다. 정적 배포(대시보드 업로드)에는 이 코드가 없고, 화면은 /api/health 실패로 '서버 없음'을 알아챈다.
// 경로표 — 개인 API는 모두 세션 필요, 상태 변경은 같은 출처 + JSON만(assertSameOrigin):
//   GET  /api/health
//   POST /api/auth/register/options · /api/auth/register/verify · /api/auth/login/options · /api/auth/login/verify · /api/auth/logout
//   GET  /api/me · GET /api/me/export · DELETE /api/me
//   GET  /api/sync · POST /api/sync/merge · PUT /api/sync/{favorites|progress|prompts}
//   GET  /api/admin/audit (관리자)
import type { D1Database } from './d1';
import { deleteMe, exportMe, getSync, mergeLocal, putKind } from './data';
import { assertSameOrigin, HttpError, json } from './http';
import { loginOptions, loginVerify, registerOptions, registerVerify } from './passkey';
import { CLEAR_SESSION, currentUser, endSession, requireAdmin, requireUser } from './session';

export { json } from './http';

export interface ApiEnv {
  DB?: D1Database;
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

type Handler = (db: D1Database, request: Request) => Promise<Response>;

const ROUTES: Record<string, Handler> = {
  'POST /api/auth/register/options': registerOptions,
  'POST /api/auth/register/verify': registerVerify,
  'POST /api/auth/login/options': loginOptions,
  'POST /api/auth/login/verify': loginVerify,
  'POST /api/auth/logout': async (db, req) => {
    await endSession(db, req);
    return json({ ok: true }, 200, { 'set-cookie': CLEAR_SESSION });
  },
  'GET /api/me': async (db, req) => {
    const u = await currentUser(db, req);
    return u ? json({ user: { id: u.id, displayName: u.display_name, role: u.role } }) : json({ error: 'login-required' }, 401);
  },
  'GET /api/me/export': async (db, req) => exportMe(db, await requireUser(db, req)),
  'DELETE /api/me': async (db, req) => deleteMe(db, await requireUser(db, req)),
  'GET /api/sync': async (db, req) => getSync(db, await requireUser(db, req)),
  'POST /api/sync/merge': async (db, req) => mergeLocal(db, await requireUser(db, req), req),
  'PUT /api/sync/favorites': async (db, req) => putKind(db, await requireUser(db, req), req, 'favorites'),
  'PUT /api/sync/progress': async (db, req) => putKind(db, await requireUser(db, req), req, 'progress'),
  'PUT /api/sync/prompts': async (db, req) => putKind(db, await requireUser(db, req), req, 'prompts'),
  'GET /api/admin/audit': async (db, req) => {
    await requireAdmin(db, req);
    const r = await db.prepare('SELECT id, actor_id, action, target, at FROM audit_log ORDER BY id DESC LIMIT 100').all();
    return json({ audit: r.results });
  },
};

export async function handleApi(request: Request, env: ApiEnv): Promise<Response> {
  const path = new URL(request.url).pathname.replace(/\/+$/, '');
  try {
    if (path === '/api/health' && request.method === 'GET') return await health(env);
    const route = ROUTES[`${request.method} ${path}`];
    if (!route) return json({ error: 'not-found' }, 404);
    if (!env.DB) return json({ error: 'database-unavailable' }, 503);
    assertSameOrigin(request);
    return await route(env.DB, request);
  } catch (e) {
    if (e instanceof HttpError) return json({ error: e.code }, e.status);
    // D1 일 한도 초과 등은 서버 오류로 알리고 화면은 로컬 모드로 물러난다(ADR-003 §5). 내부 내용은 응답에 넣지 않는다
    console.error('api-error', request.method, path, e);
    return json({ error: 'server-error' }, 500);
  }
}
