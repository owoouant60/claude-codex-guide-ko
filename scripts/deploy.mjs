// npm run deploy — 서버 포함 배포 한 명령(ADR-003 §8 단계 3, docs/DEPLOY_CLOUDFLARE.md §B-2·docs/RUNBOOK.md §1).
// 운영 D1·Cloudflare에 닿는 명령이 들어 있다 → 실행은 총괄·사용자 PC(wrangler login)에서만. 개발 담당은 로컬 시험만 한다.
//
// 순서(어느 단계든 실패하면 그 자리에서 멈춘다):
//  1) 환경 확인: GUIDES_DIR·OUT_DIR이 있으면 멈춤(게이트와 빌드가 다른 글을 보게 되므로, 관리자 보안 검토 M-2),
//     SITE_URL 필요, 저장소 전체에 커밋하지 않은 변경이 없어야 함(가이드·public·실습 자료 — 승인·공개는 커밋된 내용 기준, M-1)
//  2) 운영 D1에 적용 안 된 마이그레이션이 없는지(있으면 멈춤 — 스키마 변경은 따로 승인: npx wrangler d1 migrations apply DB --remote)
//  3) 관리자 화면용 가이드 목록 올리기(목록만 통째로 바꿈, 승인 기록은 그대로) → 되읽어 보낸 값과 같은지 확인(L-1)
//  4) 공개 게이트: 공개 상태 글마다 그 내용 판의 승인 기록과 같은 승인 표시 — 아니면 멈춤. 통과하면 게이트 통과 기록을 남김
//  5) build:worker:deploy(빌드 앞뒤로 게이트 통과 기록과 대조) → 빌드 직후 저장소를 다시 계산해 4)와 같은지·변경 없는지 확인
//  6) wrangler deploy. 끝나거나 실패하면 게이트 통과 기록을 지운다(따로 만든 배포 빌드가 그 기록을 쓰지 못하게)
// 사용: npm run deploy [-- --sync-only]   (--sync-only: 1~3만 — 새 글을 관리자 화면에 올려 검토·승인받을 때)
//       npm run deploy -- --check-only   (1~2와 4만, 쓰기 없음)
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { MANIFEST_READBACK_SQL, manifestMismatch, manifestSql } from '../src/lib/pipeline/publish.ts';
import { d1File, d1Query, runWrangler } from './lib/d1.mjs';
import { remoteDecisions, removeGateRecord, repoManifest, reportGate, writeGateRecord } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
const REMOTE = { target: 'remote' };
const step = (n, s) => console.log(`\n[${n}] ${s}`);
const stop = (msg) => {
  console.error(`\n배포 중단: ${msg}`);
  process.exit(1);
};
const childEnv = () => {
  const e = { ...process.env };
  delete e.GUIDES_DIR;
  delete e.OUT_DIR;
  return e;
};
/** 게이트 통과 기록을 남긴 뒤의 실패: 기록을 먼저 지운다(process.exit는 finally를 건너뛰므로) */
const abort = (msg) => {
  removeGateRecord();
  stop(msg);
};
const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { stdio: 'inherit', env: childEnv() });
  if (r.status !== 0) abort(`${a.slice(0, 2).join(' ')} 실패(종료 코드 ${r.status})`);
};
const dirtyFiles = () => {
  const r = spawnSync('git', ['status', '--porcelain'], { encoding: 'utf8' });
  if (r.status !== 0) stop('git 상태를 읽지 못했습니다');
  return r.stdout.trim();
};
/** 게이트가 본 판과 빌드 뒤 다시 계산한 판을 비교하는 열쇠(상태·내용 판·승인 표시) */
const snapshot = (rows) => JSON.stringify(rows.map((r) => [r.guide_id, r.editorial_status, r.content_hash, r.approved_by, r.approved_at]));

step(1, '환경·저장소 확인');
for (const k of ['GUIDES_DIR', 'OUT_DIR']) if (process.env[k]) stop(`환경 변수 ${k}가 있습니다(${process.env[k]}) — 게이트와 빌드가 다른 글을 보게 됩니다. Remove-Item Env:${k} 뒤 다시`);
if (!process.env.SITE_URL) stop("SITE_URL이 없습니다 — $env:SITE_URL = 'https://claude-codex-guide-ko.owoouant60.workers.dev'");
const dirty = dirtyFiles();
if (dirty) stop(`커밋하지 않은 변경이 있습니다(승인·공개는 커밋된 내용 기준 — 가이드·public·실습 자료 포함):\n${dirty}`);

step(2, '운영 D1 마이그레이션 확인');
const pending = runWrangler(REMOTE, ['d1', 'migrations', 'list', 'DB']);
if (!/No migrations to apply/i.test(pending)) stop(`적용 안 된 마이그레이션이 있습니다 — 확인 후 npx wrangler d1 migrations apply DB --remote\n${pending.trim()}`);

const rows = repoManifest();
if (!args['check-only']) {
  step(3, `관리자 화면용 가이드 목록 올리기(${rows.length}개) → 되읽어 확인`);
  const dir = mkdtempSync(join(tmpdir(), 'guide-manifest-'));
  try {
    const file = join(dir, 'manifest.sql');
    writeFileSync(file, manifestSql(rows), 'utf8');
    d1File(REMOTE, file);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
  const diff = manifestMismatch(rows, d1Query(REMOTE, MANIFEST_READBACK_SQL));
  if (diff.length) stop(`올린 목록이 보낸 값과 다릅니다(관리자가 보는 원문이 실제와 다를 수 있음):\n${diff.join('\n')}`);
  if (args['sync-only']) {
    console.log('\n목록만 올렸습니다(배포 안 함). 관리자 화면(/admin/)에서 검토·승인한 뒤 npm run publish:apply -- --remote → 커밋 → npm run deploy');
    process.exit(0);
  }
}

step(4, '공개 게이트(운영 D1 승인 기록 ↔ 저장소 MDX)');
if (reportGate(rows, remoteDecisions(REMOTE)).blocked.length) stop('공개 게이트 실패 — 관리자 화면에서 승인하거나 npm run publish:apply -- --remote 로 맞춘 뒤 다시');
if (args['check-only']) {
  console.log('\n확인만 했습니다(배포 안 함).');
  process.exit(0);
}

writeGateRecord(rows, 'remote');
try {
  step(5, 'Worker 빌드(배포용 검사 + 게이트 통과 기록 대조)');
  run(process.execPath, ['scripts/build-worker.mjs', '--deploy']);
  const again = repoManifest();
  if (snapshot(again) !== snapshot(rows)) abort('빌드하는 동안 가이드 내용 판이 바뀌었습니다 — 게이트가 본 판과 다르므로 배포하지 않습니다');
  const dirtyAfter = dirtyFiles();
  if (dirtyAfter) abort(`빌드하는 동안 저장소에 변경이 생겼습니다:\n${dirtyAfter}`);

  step(6, 'wrangler deploy');
  run(process.execPath, [resolve('node_modules', 'wrangler', 'bin', 'wrangler.js'), 'deploy']);
  console.log('\n배포 끝 — docs/DEPLOY_CLOUDFLARE.md §B-3 확인 표대로 확인');
} finally {
  removeGateRecord();
}
