// Worker 진입점(wrangler.jsonc main). /api/*는 바로 api.ts로, 나머지(정적 자산에 없는 주소 — 404 등)는 Astro 어댑터 처리기로 넘기고,
// 정기 정리(Cron)를 더한다. 어댑터가 공개한 처리기(@astrojs/cloudflare/handler)는 어댑터 기본 진입점(entrypoints/server)과 같은 fetch.
//
// /api/*를 Astro에 거치지 않는 이유(2026-11-26 첫 서버 배포 CPU 조사, docs/status/dev.md (11)): Astro 경로는 첫 요청 때 경로 모듈을
// 동적으로 불러와 평가하고(패스키 라이브러리 포함) 경로 일치·미들웨어를 처음 실행해, 새 격리의 첫 API 요청 CPU가 무료 한도(10 ms)를 넘었다.
// api.ts는 가볍게 두고(패스키 모듈은 가입·로그인 경로에서만 불러옴) 여기서 정적으로 가져온다 — 최상위 평가는 시작 단계(별도 한도 1초)에 끝난다.
// 정적 페이지는 Worker를 거치지 않는다(Workers 정적 자산이 먼저 응답).
import { handle } from '@astrojs/cloudflare/handler';
import { handleApi, type ApiEnv } from './api';
import { runMaintenance, type MaintenanceEnv } from './maintenance';

/** Astro 주입 경로 '/api/[...path]'와 같은 범위(이름 있는 내보내기는 두지 않는다 — Worker 진입점의 내보내기는 처리기·클래스만) */
const isApiPath = (pathname: string) => pathname === '/api' || pathname.startsWith('/api/');

export default {
  fetch(request: Request, env: Parameters<typeof handle>[1], ctx: Parameters<typeof handle>[2]) {
    if (isApiPath(new URL(request.url).pathname)) return handleApi(request, env as unknown as ApiEnv);
    return handle(request, env, ctx);
  },
  async scheduled(_event: unknown, env: MaintenanceEnv, ctx: { waitUntil(p: Promise<unknown>): void }) {
    ctx.waitUntil(runMaintenance(env));
  },
};
