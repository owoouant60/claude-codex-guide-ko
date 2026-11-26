// 배포 게이트·publish:apply·목록 올리기 공용: 저장소 가이드 → 목록, D1 → 글별 마지막 결정, 게이트 통과 기록.
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { loadGuides } from '../../src/lib/pipeline/load.ts';
import { checkGate, defaultHashEnv, LAST_DECISIONS_SQL, lastByGuide, manifestRows, publicHashes } from '../../src/lib/pipeline/publish.ts';
import { d1Query } from './d1.mjs';

export const DEFAULT_GUIDES = './src/content/guides';

/** 저장소 가이드 → 관리자 화면 목록(내용 판 해시 포함). 해시는 저장소 루트·public 기준 */
export function repoManifest(guidesDir = DEFAULT_GUIDES) {
  return manifestRows(loadGuides('.', guidesDir), undefined, defaultHashEnv('.'));
}

export function remoteDecisions(t) {
  return lastByGuide(d1Query(t, LAST_DECISIONS_SQL));
}

/** 게이트 결과를 사람이 읽게 출력 */
export function reportGate(rows, last) {
  const g = checkGate(rows, last);
  console.log(`공개 게이트: 가이드 ${rows.length}개 · 공개(승인 기록 일치) ${g.ok.length} · 승인됨·반영 대기 ${g.pending.length} · 막힘 ${g.blocked.length}`);
  for (const b of g.blocked) console.error(`  ✕ ${b.id} (${b.status}): ${b.gate.label}`);
  for (const id of g.pending) console.log(`  · ${id}: 승인됨 — npm run publish:apply 로 MDX를 공개 상태로 바꾼 뒤 커밋·배포`);
  // git이 추적하지 않는 파일(실습 캐시 등)은 내용 판에서 뺀다 — 막지 않고 알리기만(관리자 보안 재확인 R-1)
  for (const r of rows) if (r.untracked?.length) console.log(`  · 경고 ${r.guide_id}: git이 추적하지 않는 파일은 내용 판에서 뺌 — ${r.untracked.slice(0, 5).join(', ')}${r.untracked.length > 5 ? ` 외 ${r.untracked.length - 5}개` : ''}`);
  return g;
}

/** 게이트 통과 기록 파일(배포 빌드가 대조). 시험은 CXG_GATE_RECORD로 다른 곳을 쓴다 */
export const gateRecordPath = () => resolve(process.env.CXG_GATE_RECORD || '.wrangler/publish-gate.json');

export function writeGateRecord(rows, target, guidesDir = DEFAULT_GUIDES) {
  const p = gateRecordPath();
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, JSON.stringify({ at: Date.now(), target, guidesDir: resolve(guidesDir), guides: publicHashes(rows) }, null, 2));
  return p;
}

export function readGateRecord() {
  const p = gateRecordPath();
  if (!existsSync(p)) return null;
  try {
    return JSON.parse(readFileSync(p, 'utf8'));
  } catch {
    return null;
  }
}

export const removeGateRecord = () => rmSync(gateRecordPath(), { force: true });
