// Worker E2E(ADR-003 단계 1 b): wrangler dev(로컬 workerd + 로컬 D1)에서 패스키 로그인·동기화·권한 시험 8종.
// 실행: npm run e2e:worker. Cloudflare 계정·네트워크 없음. 가상 인증기(CDP WebAuthn)를 쓰므로 Chromium만.
// 패스키 rpID는 IP 주소를 받지 않으므로 주소는 localhost로 연다(서버는 127.0.0.1에서 듣는다).
import { defineConfig, devices } from '@playwright/test';

const PORT = Number(process.env.E2E_WORKER_PORT ?? 4399);

export default defineConfig({
  testDir: 'tests/e2e-worker',
  // 하나의 로컬 D1과 wrangler d1 execute(관리자 지정 등)를 함께 쓰므로 차례로 실행한다
  workers: 1,
  // 패스키 가입(가상 인증기)·wrangler d1 execute를 여러 번 하는 시험이 많아 기본 30초로는 이 PC에서 가끔 넘는다(관리자 보안 검토 L-7)
  timeout: 60_000,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    locale: 'ko-KR',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'worker-chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: 'node scripts/e2e-worker-server.mjs',
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 300_000,
    stdout: 'pipe',
  },
});
