// E2E용 서버: 테스트 픽스처(tests/fixtures/guides)로 dist-e2e에 빌드한 뒤 정적 서버로 띄운다.
// 실제 콘텐츠 빌드(dist)는 건드리지 않는다. E2E_SKIP_BUILD=1 이면 빌드를 건너뛴다.
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { serveDist } from './lib/static-server.mjs';

const OUT_DIR = 'dist-e2e';
const port = Number(process.env.E2E_PORT ?? 4398);
// astro CLI를 node로 직접 실행한다(npx + shell:true에 인자 배열을 넘기면 Node DEP0190 경고, 검토 §2)
const ASTRO = resolve('node_modules', 'astro', 'bin', 'astro.mjs');

if (!process.env.E2E_SKIP_BUILD) {
  // 콘텐츠 캐시를 실제 빌드(node_modules/.astro)와 나눠, 픽스처 항목이 실제 빌드에 남지 않게 한다(콘텐츠 요청 §6-3)
  const env = { ...process.env, OUT_DIR, GUIDES_DIR: './tests/fixtures/guides', ASTRO_CACHE_DIR: './node_modules/.astro-e2e' };
  // 실제 빌드(npm run build)와 같은 순서: 콘텐츠 검사 → 사이트 빌드 → 검색 인덱스 → 빌드 후 검사.
  // E2E는 로컬 주소로만 띄우므로 사이트맵 localhost 주소를 허용한다(배포 빌드는 npm run build:deploy).
  for (const args of [['scripts/check-content.mjs'], [ASTRO, 'build'], ['scripts/build-search-index.mjs'], ['scripts/write-deploy-files.mjs'], ['scripts/verify-build.mjs', '--allow-local-site']]) {
    const r = spawnSync(process.execPath, args, { env, stdio: 'inherit' });
    if (r.status !== 0) {
      console.error(`E2E 빌드 실패: node ${args.join(' ')}`);
      process.exit(r.status ?? 1);
    }
  }
}

const server = await serveDist(resolve(OUT_DIR), port);
console.log(`E2E server: http://127.0.0.1:${server.address().port}/`);
