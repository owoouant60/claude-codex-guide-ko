// Worker 진입점(wrangler.jsonc main). 요청은 Astro 어댑터 처리기에 그대로 넘기고, 정기 정리(Cron)만 더한다.
// 어댑터가 공개한 처리기(@astrojs/cloudflare/handler)를 쓰는 방식 — 어댑터 기본 진입점(entrypoints/server)과 같은 fetch.
import { handle } from '@astrojs/cloudflare/handler';
import { runMaintenance, type MaintenanceEnv } from './maintenance';

export default {
  fetch: handle,
  async scheduled(_event: unknown, env: MaintenanceEnv, ctx: { waitUntil(p: Promise<unknown>): void }) {
    ctx.waitUntil(runMaintenance(env));
  },
};
