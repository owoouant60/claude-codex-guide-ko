// 처음 한 번만: 관리자 워크플로 이전에 공개한 글의 승인을 D1 publications로 옮긴다(ADR-003 §8 단계 3 운영 반영, docs/RUNBOOK.md §2).
// 왜: 운영에는 아직 /admin/(승인 API)이 없고, 그것을 올리는 배포 빌드는 공개 게이트(공개 글마다 승인 기록)를 요구한다 — 서로를 기다린다.
//     이 글들의 승인은 이미 사용자 채팅으로 받았고 docs/STATUS.md 승인 기록에 있다. 그 결정을 그 날짜로 옮겨 적는다.
//
// 사용: npm run publish:bootstrap -- --remote --admin <계정 ID>            (목록만 보여 줌)
//       npm run publish:bootstrap -- --remote --admin <계정 ID> --yes      (넣고, 되읽어 대조, 게이트·publish:apply 확인)
//   기본은 로컬 D1(시험용) — 운영은 --remote(총괄·사용자 PC, wrangler login).
// 쓸 수 있는 조건(하나라도 아니면 거절):
//   - 마이그레이션 0003이 적용됨(publications·guide_manifest 표가 있음)
//   - publications가 비어 있음(두 번째부터 거절 — 그 뒤 승인은 /admin/에서만)
//   - --admin 계정이 users.role = 'admin'(docs/DEPLOY_CLOUDFLARE.md §B-4로 먼저 지정)
//   - 저장소의 공개(published) 글마다 공개 화면 승인 표시가 '관리자'·승인일(approved_at)로 적혀 있음 → 옮긴 뒤 publish:apply가 MDX를 바꾸지 않음
// 넣는 것: published 글마다 publications(approve, 지금 내용 판, 결정 시각 = 그 글 approved_at 날 12:00 한국 시간, 사유) + audit_log(guide-approve-bootstrap).
// in_review·approved·draft 글은 넣지 않는다(그 글은 /admin/에서 승인).
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { loadGuides, parseArgs } from '../src/lib/pipeline/load.ts';
import { applyDecision, checkGate, lastByGuide, sqlStr } from '../src/lib/pipeline/publish.ts';
import { ADMIN_LABEL } from '../src/lib/publishRules.ts';
import { d1File, d1Query, d1Target } from './lib/d1.mjs';
import { DEFAULT_GUIDES, repoManifest } from './lib/publish.mjs';

const BOOTSTRAP_REASON = '관리자 워크플로 이전 사용자 채팅 승인 이관 — docs/STATUS.md 승인 기록';

const args = parseArgs(process.argv.slice(2));
const t = d1Target(args);
const stop = (msg, code = 1) => {
  console.error(`이관 중단: ${msg}`);
  process.exit(code);
};
const adminId = typeof args.admin === 'string' ? args.admin : '';
if (!/^[A-Za-z0-9_-]{8,64}$/.test(adminId)) stop('--admin <계정 ID>가 필요합니다(내 공간 → 계정 데이터 내보내기의 account.id)', 2);
const guidesDir = typeof args.guides === 'string' ? args.guides : DEFAULT_GUIDES;
const reason = typeof args.reason === 'string' && args.reason.trim() ? args.reason.trim().slice(0, 500) : BOOTSTRAP_REASON;

// 1) 표(0003) → 2) 비어 있음 + 관리자
const tables = d1Query(t, "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN ('publications', 'guide_manifest')").map((r) => r.name);
if (tables.length !== 2) stop(`마이그레이션 0003이 적용되지 않았습니다(있는 표: ${tables.join(', ') || '없음'}) — npx wrangler d1 migrations apply DB ${t.target === 'remote' ? '--remote' : '--local'}`);
const [state] = d1Query(
  t,
  `SELECT (SELECT COUNT(*) FROM publications) AS pubs, (SELECT role FROM users WHERE id = ${sqlStr(adminId)}) AS role, (SELECT display_name FROM users WHERE id = ${sqlStr(adminId)}) AS name`,
);
if (state.pubs !== 0) stop(`publications에 이미 ${state.pubs}행이 있습니다 — 이관은 처음 한 번만(그 뒤 승인은 /admin/에서)`);
if (state.role !== 'admin') stop(state.role ? `계정 ${adminId}의 역할이 '${state.role}'입니다 — 먼저 관리자로 지정(docs/DEPLOY_CLOUDFLARE.md §B-4)` : `계정 ${adminId}가 없습니다`);

// 3) 저장소의 공개 글과 그 승인 표시
const rows = repoManifest(guidesDir);
const published = rows.filter((r) => r.editorial_status === 'published');
const skipped = rows.filter((r) => r.editorial_status === 'in_review' || r.editorial_status === 'approved');
if (!published.length) stop('저장소에 공개(published) 글이 없습니다');
const bad = published.filter((r) => r.approved_by !== ADMIN_LABEL || !/^\d{4}-\d{2}-\d{2}$/.test(r.approved_at ?? ''));
if (bad.length)
  stop(
    `공개 화면 승인 표시가 '${ADMIN_LABEL}'·승인일이 아닌 글이 있습니다 — MDX를 먼저 맞추고 커밋하세요:\n${bad.map((r) => `  ${r.guide_id}: approved_by=${r.approved_by ?? '없음'}, approved_at=${r.approved_at ?? '없음'}`).join('\n')}`,
  );
const noonKst = (day) => Date.parse(`${day}T12:00:00+09:00`);
const plan = published.map((r) => ({ guide_id: r.guide_id, content_hash: r.content_hash, at: noonKst(r.approved_at) }));

console.log(`이관 대상(${t.target} D1, 관리자 ${state.name} ${adminId}): 공개 글 ${plan.length}개 — 사유 '${reason}'`);
for (const p of plan) console.log(`  ${p.guide_id}  내용 판 ${p.content_hash.slice(0, 12)}  승인일 ${published.find((r) => r.guide_id === p.guide_id).approved_at}`);
if (skipped.length) console.log(`넣지 않음(검토 중·승인됨 — /admin/에서 승인): ${skipped.map((r) => `${r.guide_id}(${r.editorial_status})`).join(', ')}`);
for (const r of published) if (r.untracked?.length) console.log(`  · 경고 ${r.guide_id}: git이 추적하지 않는 파일은 내용 판에서 뺌 — ${r.untracked.slice(0, 5).join(', ')}`);
if (args.yes !== true) {
  console.log('\n확인만 했습니다. 위 목록이 맞으면 --yes를 붙여 다시 실행하세요.');
  process.exit(0);
}

// 4) 넣기(한 파일) → 5) 되읽어 대조
const now = Date.now();
const sql = plan
  .flatMap((p) => [
    `INSERT INTO publications (guide_id, action, content_hash, actor_id, actor_name, reason, at) VALUES (${sqlStr(p.guide_id)}, 'approve', ${sqlStr(p.content_hash)}, ${sqlStr(adminId)}, ${sqlStr(state.name)}, ${sqlStr(reason)}, ${p.at});`,
    `INSERT INTO audit_log (actor_id, action, target, detail, at) VALUES (${sqlStr(adminId)}, 'guide-approve-bootstrap', ${sqlStr(p.guide_id)}, ${sqlStr(reason)}, ${now});`,
  ])
  .join('\n');
const dir = mkdtempSync(join(tmpdir(), 'publish-bootstrap-'));
try {
  const file = join(dir, 'bootstrap.sql');
  writeFileSync(file, `${sql}\n`, 'utf8');
  d1File(t, file);
} finally {
  rmSync(dir, { recursive: true, force: true });
}
const got = d1Query(t, 'SELECT guide_id, action, content_hash, actor_id, at FROM publications ORDER BY id');
const same =
  got.length === plan.length &&
  plan.every((p, i) => got[i].guide_id === p.guide_id && got[i].action === 'approve' && got[i].content_hash === p.content_hash && got[i].actor_id === adminId && Number(got[i].at) === p.at);
if (!same) stop(`되읽은 승인 기록이 넣은 값과 다릅니다(넣은 ${plan.length}행, 읽은 ${got.length}행) — 개발 담당에게 알리고 배포하지 마세요`);
console.log(`넣음: publications ${got.length}행 + audit_log ${plan.length}행(guide-approve-bootstrap), 되읽어 일치`);

// 6) 게이트와 publish:apply 확인(저장소 파일은 바꾸지 않음)
const last = lastByGuide(got);
const g = checkGate(rows, last);
if (g.blocked.length) stop(`이관 뒤에도 게이트가 막는 글: ${g.blocked.map((b) => `${b.id}(${b.gate.label})`).join(', ')}`);
const docs = new Map(loadGuides('.', guidesDir).map((d) => [d.id, d]));
const changes = rows
  .map((r) => applyDecision(readFileSync(docs.get(r.guide_id).absPath, 'utf8'), r, last.get(r.guide_id) ?? null).change)
  .filter(Boolean);
if (changes.length) stop(`이관 뒤 publish:apply가 바꿀 글이 있습니다: ${changes.map((c) => `${c.id}(${c.from}→${c.to})`).join(', ')}`);
console.log(`공개 게이트 통과(공개 ${g.ok.length}개), publish:apply가 바꿀 글 없음 — 다음: npm run deploy`);
