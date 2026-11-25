// 콘텐츠 현황 집계: docs/CONTENT_BACKLOG.md × 가이드 frontmatter → 분야별 planned/draft/in_review/approved/published 수.
// 관리자 화면(/admin/)과 같은 함수(src/lib/pipeline/inventory.ts)를 쓴다. 공개 수는 published만 센다.
// 사용: node scripts/content-status.mjs [--guides <폴더>] [--json] [--out <파일>] [--list]
//   --json/--out  숫자만 담은 JSON(제목·요약 없음)   --list  초안 이상 문서의 ID·상태·파일(터미널 전용)
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { computeInventory, INVENTORY_STATUSES } from '../src/lib/pipeline/inventory.ts';
import { loadBacklog, loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';
import { CATEGORIES, EDITORIAL_NAME } from '../src/lib/taxonomy.ts';

const args = parseArgs(process.argv.slice(2));
const root = process.cwd();
const guidesDir = typeof args.guides === 'string' ? args.guides : (process.env.GUIDES_DIR || 'src/content/guides');

const docs = loadGuides(root, guidesDir);
const backlog = loadBacklog(root);
const valid = docs.filter((d) => !d.parseError && d.id);
const inv = computeInventory(
  backlog,
  valid.map((d) => ({ id: d.id, status: d.status })),
  CATEGORIES.map((c) => c.key),
);
const report = { generated_at: new Date().toISOString(), guides_dir: guidesDir, files: docs.length, unreadable_files: docs.length - valid.length, ...inv };

if (typeof args.out === 'string') {
  mkdirSync(dirname(args.out), { recursive: true });
  writeFileSync(args.out, JSON.stringify(report, null, 2) + '\n', 'utf8');
}
if (args.json === true) {
  console.log(JSON.stringify(report, null, 2));
  process.exit(0);
}

const pad = (s, n) => String(s).padStart(n);
const head = ['분야'.padEnd(10), ...INVENTORY_STATUSES.map((s) => pad(EDITORIAL_NAME[s], 6)), pad('공개 수', 6)].join(' ');
console.log(`콘텐츠 현황 (${guidesDir}, 문서 파일 ${docs.length}개) — 공개 수는 published만`);
console.log(head);
for (const c of CATEGORIES) {
  const row = inv.byCategory[c.key];
  console.log([c.prefix.padEnd(10), ...INVENTORY_STATUSES.map((s) => pad(row[s], 6)), pad(inv.publicByCategory[c.key], 6)].join(' '));
}
console.log(['합계'.padEnd(10), ...INVENTORY_STATUSES.map((s) => pad(inv.totals[s], 6)), pad(inv.publicTotal, 6)].join(' '));
const p = inv.problems;
if (p.unknownIds || p.duplicateIds || p.invalidStatus || report.unreadable_files)
  console.warn(`집계 제외·주의: 백로그에 없는 ID ${p.unknownIds}, 중복 ID ${p.duplicateIds}, 알 수 없는 상태 ${p.invalidStatus}, 읽지 못한 파일 ${report.unreadable_files} → npm run check:content`);

if (args.list === true) {
  console.log('\n초안 이상 문서:');
  for (const d of [...valid].sort((a, b) => a.id.localeCompare(b.id))) if (d.status !== 'planned') console.log(`  ${d.id}  ${d.status.padEnd(9)}  ${d.file}`);
}
