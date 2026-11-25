// Worker 빌드(ADR-003 §8 단계 1): 정적 빌드와 같은 검사 순서로, 서버(/api/*)가 포함된 산출물을 만든다.
//   콘텐츠 검사 → astro build(BUILD_TARGET=worker) → 검색 색인 → 배포 파일 → 빌드 후 검사(정적 자산 + 서버 번들)
// 산출물: <out>/client(정적 자산) + <out>/server(Worker). 기본 out = dist-worker.
// 사용: node scripts/build-worker.mjs [--out dist-worker] [--guides <폴더>] [--deploy]
//   --deploy  배포용: SITE_URL 필수(https 실제 주소), 사이트맵 주소 엄격 검사. 배포 자체(wrangler deploy)는 하지 않는다.
// 정적 배포(대시보드 업로드)는 지금처럼 npm run build / build:deploy → dist 를 쓴다(이 스크립트와 무관).
import { spawnSync } from 'node:child_process';
import { existsSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from '../src/lib/pipeline/load.ts';

const args = parseArgs(process.argv.slice(2));
const out = typeof args.out === 'string' ? args.out : 'dist-worker';
const deploy = args.deploy === true;
const ASTRO = resolve('node_modules', 'astro', 'bin', 'astro.mjs');
const base = { ...process.env, ...(typeof args.guides === 'string' ? { GUIDES_DIR: args.guides } : {}) };
const steps = [
  ...(deploy ? [{ args: ['scripts/check-site-url.mjs'], env: {} }] : []),
  { args: ['scripts/check-content.mjs'], env: {} },
  { args: [ASTRO, 'build'], env: { BUILD_TARGET: 'worker', OUT_DIR: out } },
  { args: ['scripts/build-search-index.mjs'], env: { OUT_DIR: join(out, 'client') } },
  { args: ['scripts/write-deploy-files.mjs'], env: { OUT_DIR: join(out, 'client') } },
  {
    args: ['scripts/verify-build.mjs', ...(deploy ? [] : ['--allow-local-site'])],
    env: { OUT_DIR: join(out, 'client'), SERVER_DIR: join(out, 'server') },
  },
];
for (const s of steps) {
  const r = spawnSync(process.execPath, s.args, { env: { ...base, ...s.env }, stdio: 'inherit' });
  if (r.status !== 0) {
    console.error(`Worker 빌드 실패: node ${s.args.join(' ')}`);
    process.exit(r.status ?? 1);
  }
}
// wrangler는 마지막 빌드를 가리키는 .wrangler/deploy/config.json을 따른다. 기본 산출물이 아닌 빌드(시험용 픽스처 등)가
// 남긴 가리킴은 지워서, 나중의 wrangler 명령이 시험 빌드를 실제 배포로 착각하지 않게 한다.
const redirect = join('.wrangler', 'deploy', 'config.json');
if (out !== 'dist-worker' && existsSync(redirect)) rmSync(redirect);
console.log(`Worker 빌드 완료: ${out}/client(정적 자산) + ${out}/server(Worker)${deploy ? '' : ' — 로컬 확인용(배포 금지)'}`);
