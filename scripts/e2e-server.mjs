// E2E용 서버: 테스트 픽스처(tests/fixtures/guides)로 dist-e2e에 빌드한 뒤 정적 서버로 띄운다.
// 실제 콘텐츠 빌드(dist)는 건드리지 않는다. E2E_SKIP_BUILD=1 이면 빌드를 건너뛴다.
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { serveDist } from './lib/static-server.mjs';

const OUT_DIR = 'dist-e2e';
const port = Number(process.env.E2E_PORT ?? 4398);

if (!process.env.E2E_SKIP_BUILD) {
  const env = { ...process.env, OUT_DIR, GUIDES_DIR: './tests/fixtures/guides' };
  // 실제 빌드(npm run build)와 같은 순서: 콘텐츠 검사 → 사이트 빌드 → 검색 인덱스 → 빌드 후 검사
  for (const [cmd, args] of [
    ['node', ['scripts/check-content.mjs']],
    ['npx', ['astro', 'build']],
    ['node', ['scripts/build-search-index.mjs']],
    ['node', ['scripts/verify-build.mjs']],
  ]) {
    const r = spawnSync(cmd, args, { env, stdio: 'inherit', shell: process.platform === 'win32' });
    if (r.status !== 0) {
      console.error(`E2E 빌드 실패: ${cmd} ${args.join(' ')}`);
      process.exit(r.status ?? 1);
    }
  }
}

const server = await serveDist(resolve(OUT_DIR), port);
console.log(`E2E server: http://127.0.0.1:${server.address().port}/`);
