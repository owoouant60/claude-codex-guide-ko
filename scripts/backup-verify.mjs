// 백업 파일 복원 확인: 빈 임시 로컬 D1에 넣어 보고 표별 행 수를 보여 준다(운영 D1은 건드리지 않음). docs/RUNBOOK.md §6.
// 사용: npm run backup:verify -- --file <파일.sql>
import { existsSync } from 'node:fs';
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { sha256File, verifyBackup } from './lib/backup.mjs';
import { d1Target } from './lib/d1.mjs';

const args = parseArgs(process.argv.slice(2));
const file = typeof args.file === 'string' ? args.file : undefined;
if (!file || !existsSync(file)) {
  console.error('사용: npm run backup:verify -- --file <파일.sql>');
  process.exit(2);
}
const t = d1Target({ ...args, remote: false });
console.log(`복원 확인: ${file} (sha256 ${sha256File(file).slice(0, 12)}…)`);
const v = verifyBackup(file, t);
for (const [k, n] of Object.entries(v.counts)) console.log(`  ${k}: ${n}`);
if (!v.ok) {
  console.error(`실패: 없는 표 ${v.missing.join(', ')}`);
  process.exit(1);
}
console.log('복원 확인 통과');
