// npm run deploy — 서버 포함 배포 한 명령(ADR-003 §8 단계 3, docs/DEPLOY_CLOUDFLARE.md §B-2·docs/RUNBOOK.md).
// 운영 D1·Cloudflare에 닿는 명령이 들어 있다 → 실행은 총괄·사용자 PC(wrangler login)에서만. 개발 담당은 로컬 시험만 한다.
//
// 순서:
//  1) SITE_URL(배포 주소) 확인, 가이드 폴더에 커밋하지 않은 변경이 없는지 확인(배포·승인 대상이 저장소 기록과 같게)
//  2) 운영 D1에 적용 안 된 마이그레이션이 없는지 확인(있으면 멈춤 — 스키마 변경은 따로 승인: npx wrangler d1 migrations apply DB --remote)
//  3) 관리자 화면용 가이드 목록 올리기(목록만 통째로 바꿈, 승인 기록은 그대로) — 게이트가 막혀도 관리자가 승인할 수 있게 먼저 올린다
//  4) 공개 게이트: 공개 상태 글마다 그 내용 판의 승인 기록(publications)이 있는지 — 없으면 멈춤
//  5) build:worker:deploy(기존 빌드 검사 그대로) → 6) wrangler deploy
// 사용: npm run deploy [-- --sync-only]   (--sync-only: 1~3만 — 새 글을 관리자 화면에 올려 검토·승인받을 때)
//       npm run deploy -- --check-only   (1~2와 4만, 쓰기 없음)
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { manifestSql } from '../src/lib/pipeline/publish.ts';
import { d1File, runWrangler } from './lib/d1.mjs';
import { DEFAULT_GUIDES, remoteDecisions, repoManifest, reportGate } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
const REMOTE = { target: 'remote' };
const step = (n, s) => console.log(`\n[${n}] ${s}`);
const stop = (msg) => {
  console.error(`\n배포 중단: ${msg}`);
  process.exit(1);
};
const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { stdio: 'inherit', env: process.env });
  if (r.status !== 0) stop(`${a.slice(0, 2).join(' ')} 실패(종료 코드 ${r.status})`);
};

step(1, '배포 주소·가이드 폴더 확인');
if (!process.env.SITE_URL) stop("SITE_URL이 없습니다 — $env:SITE_URL = 'https://claude-codex-guide-ko.owoouant60.workers.dev'");
const dirty = spawnSync('git', ['status', '--porcelain', '--', DEFAULT_GUIDES], { encoding: 'utf8' });
if (dirty.status !== 0) stop('git 상태를 읽지 못했습니다');
if (dirty.stdout.trim()) stop(`가이드 폴더에 커밋하지 않은 변경이 있습니다(승인·공개는 커밋된 내용 기준):\n${dirty.stdout}`);

step(2, '운영 D1 마이그레이션 확인');
const pending = runWrangler(REMOTE, ['d1', 'migrations', 'list', 'DB']);
if (!/No migrations to apply/i.test(pending)) stop(`적용 안 된 마이그레이션이 있습니다 — 확인 후 npx wrangler d1 migrations apply DB --remote\n${pending.trim()}`);

const rows = repoManifest();
if (!args['check-only']) {
  step(3, `관리자 화면용 가이드 목록 올리기(${rows.length}개)`);
  const dir = mkdtempSync(join(tmpdir(), 'guide-manifest-'));
  try {
    const file = join(dir, 'manifest.sql');
    writeFileSync(file, manifestSql(rows), 'utf8');
    d1File(REMOTE, file);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
  if (args['sync-only']) {
    console.log('\n목록만 올렸습니다(배포 안 함). 관리자 화면(/admin/)에서 검토·승인한 뒤 npm run publish:apply -- --remote → 커밋 → npm run deploy');
    process.exit(0);
  }
}

step(4, '공개 게이트(운영 D1 승인 기록 ↔ 저장소 MDX)');
if (reportGate(rows, remoteDecisions(REMOTE)).blocked.length) stop('공개 게이트 실패 — 관리자 화면에서 승인하거나 npm run publish:apply -- --remote 로 내린 뒤 다시');
if (args['check-only']) {
  console.log('\n확인만 했습니다(배포 안 함).');
  process.exit(0);
}

step(5, 'Worker 빌드(배포용 검사 포함)');
run(process.execPath, ['scripts/build-worker.mjs', '--deploy']);

step(6, 'wrangler deploy');
run(process.execPath, [resolve('node_modules', 'wrangler', 'bin', 'wrangler.js'), 'deploy']);
console.log('\n배포 끝 — docs/DEPLOY_CLOUDFLARE.md §B-3 확인 표대로 확인');
