// D1 백업(ADR-003 §8 단계 6, docs/RUNBOOK.md §6): wrangler d1 export → 복원 확인(빈 로컬 D1에 넣어 봄) → 설명 파일(.json) → 보관 기간 지난 백업 삭제.
// 사용: npm run backup -- --remote [--dir <폴더>] [--keep-days 30] [--no-verify]
//       npm run backup -- --prune-only [--dir <폴더>] [--keep-days 30]  — 내보내지 않고 보관 기간 지난 백업만 지운다(D1에 닿지 않음).
//       백업을 쉬는 주에도 30일 약속을 지키려고 주 1회 점검에서 돌린다(관리자 보안 B 검토 B-L1, docs/RUNBOOK.md §6·§8).
//   --remote: 운영 D1(총괄·사용자 PC, wrangler login). 내보내는 동안 운영 D1의 다른 요청이 막힌다(공식 문서) → 사용이 적은 시각에.
//   기본은 로컬 D1(이 PC의 wrangler dev 상태 — 시험용). --cwd <폴더>: 그 폴더의 설정·로컬 상태(시험).
// 백업 파일에는 개인 데이터가 들어 있다. 기본 폴더는 저장소 밖(사용자 폴더\claude-codex-guide-backups). 다른 사람과 나누지 말 것.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { checkBackupDir, DEFAULT_BACKUP_DIR, DEFAULT_KEEP_DAYS, fileSize, pruneBackups, sha256File, stamp, verifyBackup } from './lib/backup.mjs';
import { d1Target, runWrangler } from './lib/d1.mjs';

const args = parseArgs(process.argv.slice(2));
const t = d1Target(args);
if (t.persistTo) {
  console.error('d1 export는 --persist-to를 받지 않습니다. 로컬 시험은 --cwd <설정이 있는 폴더>로');
  process.exit(2);
}
const dir = resolve(typeof args.dir === 'string' ? args.dir : process.env.CXG_BACKUP_DIR || DEFAULT_BACKUP_DIR);
const keepDays = Number(args['keep-days'] ?? DEFAULT_KEEP_DAYS);
if (!Number.isFinite(keepDays) || keepDays < 1) {
  console.error('--keep-days는 1 이상');
  process.exit(2);
}
const bad = checkBackupDir(dir);
if (bad) {
  console.error(bad);
  process.exit(1);
}
if (args['prune-only'] === true || args.prune === true) {
  const removed = pruneBackups(dir, keepDays);
  console.log(`보관 ${keepDays}일 지난 백업 ${removed.length}개 삭제(내보내기 없음)${removed.length ? `: ${removed.join(', ')}` : ''} — ${dir}`);
  process.exit(0);
}
mkdirSync(dir, { recursive: true });

const name = `d1-${t.target}-${stamp()}.sql`;
const file = join(dir, name);
console.log(`[1] 내보내기(${t.target} D1) → ${file}`);
runWrangler(t, ['d1', 'export', 'DB', '--output', file, '-y']);
const info = { target: t.target, created_at: new Date().toISOString(), file: name, bytes: fileSize(file), sha256: sha256File(file), verified: null, tables: null };

if (args['no-verify'] !== true) {
  console.log('[2] 복원 확인(빈 로컬 D1에 넣어 봄 — 운영 D1은 건드리지 않음)');
  const v = verifyBackup(file, t);
  info.verified = v.ok;
  info.tables = v.counts;
  for (const [k, n] of Object.entries(v.counts)) console.log(`    ${k}: ${n}`);
  if (!v.ok) {
    writeFileSync(`${file}.json`, JSON.stringify(info, null, 2));
    console.error(`복원 확인 실패: 없는 표 ${v.missing.join(', ')} — 이 백업으로는 복원할 수 없습니다`);
    process.exit(1);
  }
}
writeFileSync(`${file}.json`, JSON.stringify(info, null, 2));

const removed = pruneBackups(dir, keepDays);
console.log(`[3] 보관 ${keepDays}일 지난 백업 ${removed.length}개 삭제${removed.length ? `: ${removed.join(', ')}` : ''}`);
console.log(`백업 끝: ${name} (${(info.bytes / 1024).toFixed(1)} KB, sha256 ${info.sha256.slice(0, 12)}…) — 개인 데이터가 들어 있으니 나누지 마세요`);
