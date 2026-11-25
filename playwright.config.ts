import { defineConfig, devices } from '@playwright/test';

const PORT = Number(process.env.E2E_PORT ?? 4398);

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    locale: 'ko-KR',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: 'node scripts/e2e-server.mjs',
    url: `http://127.0.0.1:${PORT}/`,
    // 역할별 작업 폴더(worktree)가 같은 포트로 동시에 돌 수 있다. 다른 폴더의 서버를 조용히 재사용하지 않도록
    // 항상 새로 띄운다(포트가 이미 쓰이면 실패로 알림). 병렬 실행은 E2E_PORT를 폴더마다 다르게 준다(검토 L-6).
    reuseExistingServer: false,
    timeout: 180_000,
    stdout: 'pipe',
  },
});
