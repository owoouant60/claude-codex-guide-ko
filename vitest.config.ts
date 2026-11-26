import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // 첫 패스키 모듈 불러오기·하위 프로세스 시험이 부하가 있으면 5초를 넘는다(관리자 보안 검토 L-7)
  test: { include: ['tests/unit/**/*.test.ts'], environment: 'node', testTimeout: 15_000 },
});
