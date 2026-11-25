// Worker E2E 공용 설정: 서버 스크립트(e2e-worker-server.mjs)와 시험(tests/e2e-worker)이 같은 산출물·로컬 D1을 가리키게 한다.
import { join, resolve } from 'node:path';

const out = 'dist-worker-e2e';
const state = join('.wrangler', 'e2e-state');
const WRANGLER = resolve('node_modules', 'wrangler', 'bin', 'wrangler.js');

export const E2E_WORKER = {
  out,
  state,
  port: Number(process.env.E2E_WORKER_PORT ?? 4399),
  /** wrangler 인자: 시험 빌드가 만든 설정 + 시험 전용 로컬 상태 폴더(실제 .wrangler/state와 분리) */
  wranglerArgs: (...args) => [WRANGLER, ...args, '--config', join(out, 'server', 'wrangler.json'), '--persist-to', state],
};
