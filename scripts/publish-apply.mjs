// D1의 승인 결정을 저장소 MDX의 공개 필드에 반영한다(ADR-003 §8 단계 3).
//   승인(그 내용 판과 일치) → editorial_status: 'published', approved_by: '관리자', approved_at: 승인일(한국 날짜)
//   승인 취소·반려(공개 중인 글) → editorial_status: 'in_review', approved_by·approved_at: null
// 내용 해시에 들지 않는 세 필드만 바꾸므로 반영 뒤에도 같은 내용 판이다. 바뀐 파일은 커밋한 뒤 npm run deploy.
// 사용: node scripts/publish-apply.mjs [--remote | --local …] [--guides <폴더>] [--dry-run]
import { readFileSync, writeFileSync } from 'node:fs';
import { loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';
import { applyDecision, manifestRows } from '../src/lib/pipeline/publish.ts';
import { d1Target } from './lib/d1.mjs';
import { DEFAULT_GUIDES, remoteDecisions } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
const t = d1Target(args);
const docs = loadGuides('.', typeof args.guides === 'string' ? args.guides : DEFAULT_GUIDES);
const rows = new Map(manifestRows(docs).map((r) => [r.guide_id, r]));
const last = remoteDecisions(t);
let n = 0;
for (const d of docs) {
  const row = rows.get(d.id);
  if (!row) continue;
  const raw = readFileSync(d.absPath, 'utf8');
  const { raw: next, change } = applyDecision(raw, row, last.get(d.id) ?? null);
  if (!change) continue;
  n += 1;
  console.log(`${args['dry-run'] ? '(바꿀 예정) ' : ''}${change.id}: ${change.from} → ${change.to} — ${change.why} (${d.file})`);
  if (!args['dry-run']) writeFileSync(d.absPath, next, 'utf8');
}
console.log(n ? `${n}개 글${args['dry-run'] ? '을 바꿀 예정' : '을 바꿈 — git diff로 확인하고 커밋한 뒤 npm run deploy'}` : '바꿀 글 없음');
