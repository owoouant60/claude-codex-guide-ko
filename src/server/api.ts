// 서버 API(ADR-003). Worker에서만 실행된다. 정적 배포(대시보드 업로드)에는 이 코드가 없고, 화면은 /api/health 실패로 '서버 없음'을 알아챈다.
// 경로표 — 개인 API는 모두 세션 필요, 상태 변경은 사이트 주소(SITE_ORIGIN)에서 온 JSON만(assertSameOrigin):
//   GET  /api/health
//   POST /api/auth/register/options · register/verify · login/options · login/verify · logout · logout-all
//   GET  /api/me · GET /api/me/export · DELETE /api/me
//   GET  /api/sync[?rev=] · POST /api/sync/merge · PUT /api/sync/{favorites|progress|prompts}
//   GET  /api/admin/guides · GET /api/admin/guides/detail?id= · POST /api/admin/guides/decision · GET /api/admin/audit
//   GET  /api/admin/usage · GET /api/admin/usage/tables (관리자, admin.ts)
// 사이트 주소가 아닌 호스트(버전 URL·다른 도메인 등)로 온 요청은 health 말고 모두 거절한다(보안 검토 M-1).
import { auditLog, decide, guideDetail, listGuides, usage, usageTables } from './admin';
import { config, type ApiEnv, type Ctx } from './config';
import { deleteMe, exportMe, getSync, logoutAll, mergeLocal, putKind } from './data';
import { assertSameOrigin, HttpError, json } from './http';
import { CLEAR_SESSION, currentUser, endSession, publicUser } from './session';

export { json } from './http';
export type { ApiEnv } from './config';

async function health(request: Request, env: ApiEnv): Promise<Response> {
  let db = false;
  if (env.DB) {
    try {
      db = (await env.DB.prepare('SELECT 1 AS ok').first<{ ok: number }>())?.ok === 1;
    } catch {
      db = false;
    }
  }
  const { siteOrigin, turnstile, signingKey } = config(env);
  // login: 이 주소에서 로그인할 수 있는가(사이트 주소로 열렸고 DB가 되고 서명 키 설정이 맞음). turnstile: 가입에 봇 확인이 필요하면 공개 사이트 키.
  // signingKey: 챌린지 서명 키의 출처(secret·d1·invalid) — 값은 내보내지 않는다. 운영자가 Secret이 쓰이는지 확인하는 용도(재확인 2 R-4a)
  return json({
    ok: true,
    server: true,
    db,
    login: db && !!siteOrigin && new URL(request.url).origin === siteOrigin && signingKey !== 'invalid',
    turnstile: turnstile?.siteKey ?? null,
    signingKey,
  });
}

type Handler = (ctx: Ctx) => Promise<Response>;

/**
 * 패스키 처리(passkey.ts → @simplewebauthn/server, 인증서·ASN.1 라이브러리 포함 번들 약 600 KB)는 가입·로그인 4개 경로에서만 불러온다.
 * 이 모듈의 평가에 새 격리의 첫 요청 CPU가 수십 ms 들어(2026-11-26 첫 배포 측정, docs/status/dev.md (11)) health·me·동기화가 함께 치르지 않게.
 * 한 번 불러오면 같은 격리에서는 다시 평가하지 않는다.
 */
const passkey = () => import('./passkey');

/** 챌린지 서명 키가 필요한 경로(가입·로그인). 키 설정이 틀리면 조용히 대신하지 않고 503 */
const NEEDS_SIGNING_KEY = new Set(['POST /api/auth/register/options', 'POST /api/auth/register/verify', 'POST /api/auth/login/options', 'POST /api/auth/login/verify']);

const ROUTES: Record<string, Handler> = {
  'POST /api/auth/register/options': async (ctx) => (await passkey()).registerOptions(ctx),
  'POST /api/auth/register/verify': async (ctx) => (await passkey()).registerVerify(ctx),
  'POST /api/auth/login/options': async (ctx) => (await passkey()).loginOptions(ctx),
  'POST /api/auth/login/verify': async (ctx) => (await passkey()).loginVerify(ctx),
  'POST /api/auth/logout': async ({ db, request }) => {
    await endSession(db, request);
    return json({ ok: true }, 200, { 'set-cookie': CLEAR_SESSION });
  },
  'POST /api/auth/logout-all': logoutAll,
  'GET /api/me': async ({ db, request }) => {
    const u = await currentUser(db, request);
    return u ? json({ user: publicUser(u), rev: u.sync_rev }) : json({ error: 'login-required' }, 401);
  },
  'GET /api/me/export': exportMe,
  'DELETE /api/me': deleteMe,
  'GET /api/sync': getSync,
  'POST /api/sync/merge': mergeLocal,
  'PUT /api/sync/favorites': (ctx) => putKind(ctx, 'favorites'),
  'PUT /api/sync/progress': (ctx) => putKind(ctx, 'progress'),
  'PUT /api/sync/prompts': (ctx) => putKind(ctx, 'prompts'),
  'GET /api/admin/guides': listGuides,
  'GET /api/admin/guides/detail': guideDetail,
  'POST /api/admin/guides/decision': decide,
  'GET /api/admin/audit': auditLog,
  'GET /api/admin/usage': usage,
  'GET /api/admin/usage/tables': usageTables,
};

export async function handleApi(request: Request, env: ApiEnv): Promise<Response> {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, '');
  try {
    if (path === '/api/health' && request.method === 'GET') return await health(request, env);
    const routeKey = `${request.method} ${path}`;
    const route = ROUTES[routeKey];
    if (!route) return json({ error: 'not-found' }, 404);
    if (!env.DB) return json({ error: 'database-unavailable' }, 503);
    const cfg = config(env);
    if (!cfg.siteOrigin || !cfg.rpID) return json({ error: 'origin-not-configured' }, 503);
    if (url.origin !== cfg.siteOrigin) return json({ error: 'wrong-host' }, 400);
    if (cfg.signingKey === 'invalid' && NEEDS_SIGNING_KEY.has(routeKey)) {
      console.error('challenge-key-invalid: CHALLENGE_KEY(·_PREVIOUS)가 32자 미만이거나 이전 키만 있음 — docs/DEPLOY_CLOUDFLARE.md §B-7');
      return json({ error: 'challenge-key-invalid' }, 503);
    }
    assertSameOrigin(request, cfg.siteOrigin);
    return await route({ db: env.DB, request, cfg: { ...cfg, siteOrigin: cfg.siteOrigin, rpID: cfg.rpID } });
  } catch (e) {
    if (e instanceof HttpError) return json({ error: e.code }, e.status);
    // D1 일 한도 초과 등은 서버 오류로 알리고 화면은 로컬 모드로 물러난다(ADR-003 §5). 내부 내용은 응답에 넣지 않는다
    console.error('api-error', request.method, path, e);
    return json({ error: 'server-error' }, 500);
  }
}
