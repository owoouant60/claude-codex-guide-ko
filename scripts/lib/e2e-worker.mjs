// Worker E2E 공용 설정: 서버 스크립트(e2e-worker-server.mjs)와 시험(tests/e2e-worker)이 같은 산출물·로컬 D1을 가리키게 한다.
import { join, resolve } from 'node:path';

const out = 'dist-worker-e2e';
const state = join('.wrangler', 'e2e-state');
const WRANGLER = resolve('node_modules', 'wrangler', 'bin', 'wrangler.js');

export const E2E_WORKER = {
  out,
  state,
  port: Number(process.env.E2E_WORKER_PORT ?? 4399),
  /** 시험용 상한(운영 기본값은 src/server/config.ts). 시험이 상한에 실제로 닿는지 확인할 수 있게 작게 */
  vars: {
    MAX_USERS: '200',
    MAX_SIGNUPS_PER_DAY: '100',
    MAX_SIGNUPS_PER_IP_PER_DAY: '3',
    USER_WRITES_PER_DAY: '300',
    DATA_WRITES_PER_DAY: '40000',
    AUTH_WRITES_PER_DAY: '20000',
    // 시험용 챌린지 서명 키(Workers Secret 경로 시험, 재확인 R-4). 운영 키는 wrangler secret put CHALLENGE_KEY(사용자 작업)
    CHALLENGE_KEY: 'e2e-only-challenge-key-not-a-secret-0123456789',
  },
  /** wrangler 인자: 시험 빌드가 만든 설정 + 시험 전용 로컬 상태 폴더(실제 .wrangler/state와 분리) */
  wranglerArgs: (...args) => [WRANGLER, ...args, '--config', join(out, 'server', 'wrangler.json'), '--persist-to', state],
};
