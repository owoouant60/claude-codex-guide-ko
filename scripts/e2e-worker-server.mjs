// Worker E2E용 서버(ADR-003 단계 1 b): 픽스처로 Worker 빌드 → 로컬 D1 초기화·마이그레이션 → wrangler dev(로컬 workerd)로 띄운다.
// Cloudflare 계정·네트워크를 쓰지 않는다(--local). 실제 빌드(dist·dist-worker)와 로컬 상태(.wrangler/state)는 건드리지 않는다.
// E2E_SKIP_BUILD=1 이면 빌드를 건너뛴다. 포트: E2E_WORKER_PORT(기본 4399).
import { spawn, spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { assertLocalOnly, E2E_WORKER } from './lib/e2e-worker.mjs';

const { out, port, wranglerArgs } = E2E_WORKER;
const env = { ...process.env, WRANGLER_SEND_METRICS: 'false' };
const run = (args, label) => {
  const r = spawnSync(process.execPath, args, { env, stdio: 'inherit' });
  if (r.status !== 0) {
    console.error(`Worker E2E 준비 실패: ${label}`);
    process.exit(r.status ?? 1);
  }
};

if (!process.env.E2E_SKIP_BUILD) {
  // 콘텐츠 캐시를 실제 빌드와 나눠 픽스처 항목이 실제 빌드에 남지 않게 한다(e2e-server.mjs와 같은 이유)
  env.ASTRO_CACHE_DIR = './node_modules/.astro-e2e-worker';
  run(['scripts/build-worker.mjs', '--out', out, '--guides', './tests/fixtures/guides'], 'Worker 빌드');
}

// 원격 바인딩이 없는지 확인(database_id가 실제 운영 D1이므로 — 시험은 로컬 D1만 쓴다)
assertLocalOnly(JSON.parse(readFileSync(join(out, 'server', 'wrangler.json'), 'utf8')));

// 매번 빈 D1에서 시작(이전 실행의 계정이 남지 않게)
rmSync(resolve(E2E_WORKER.state), { recursive: true, force: true });
run(wranglerArgs('d1', 'migrations', 'apply', 'DB', '--local'), 'D1 마이그레이션');
// 관리자 화면용 가이드 목록(배포 때 npm run deploy가 하는 일과 같음): 시험 픽스처로 만들어 로컬 D1에 올린다
mkdirSync(resolve(E2E_WORKER.state), { recursive: true });
const manifest = join(E2E_WORKER.state, 'guide-manifest.sql');
run(['scripts/guide-manifest.mjs', '--guides', './tests/fixtures/guides', '--out', manifest], '가이드 목록 SQL');
run(wranglerArgs('d1', 'execute', 'DB', '--local', '--file', manifest, '--yes'), '가이드 목록 올리기');

// 시험용 설정: 사이트 주소는 localhost(패스키 rpID), 상한은 시험이 끝까지 닿을 수 있게 작게. --test-scheduled → /__scheduled로 정리 작업 실행
const vars = { SITE_ORIGIN: `http://localhost:${port}`, ...E2E_WORKER.vars };
const varArgs = Object.entries(vars).flatMap(([k, v]) => ['--var', `${k}:${v}`]);
const dev = spawn(process.execPath, wranglerArgs('dev', '--port', String(port), '--ip', '127.0.0.1', '--show-interactive-dev-session=false', '--test-scheduled', ...varArgs), {
  env,
  stdio: 'inherit',
});
const stop = () => dev.kill();
process.on('SIGINT', stop);
process.on('SIGTERM', stop);
process.on('exit', stop);
dev.on('exit', (code) => process.exit(code ?? 0));
