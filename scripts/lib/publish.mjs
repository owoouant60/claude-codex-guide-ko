// 배포 게이트·publish:apply·목록 올리기 공용: 저장소 가이드 → 목록, D1 → 글별 마지막 결정.
import { loadGuides } from '../../src/lib/pipeline/load.ts';
import { checkGate, LAST_DECISIONS_SQL, lastByGuide, manifestRows } from '../../src/lib/pipeline/publish.ts';
import { d1Query } from './d1.mjs';

export const DEFAULT_GUIDES = './src/content/guides';

export function repoManifest(guidesDir = DEFAULT_GUIDES) {
  return manifestRows(loadGuides('.', guidesDir));
}

export function remoteDecisions(t) {
  return lastByGuide(d1Query(t, LAST_DECISIONS_SQL));
}

/** 게이트 결과를 사람이 읽게 출력하고, 막히면 false */
export function reportGate(rows, last) {
  const g = checkGate(rows, last);
  console.log(`공개 게이트: 가이드 ${rows.length}개 · 공개(승인 기록 일치) ${g.ok.length} · 승인됨·반영 대기 ${g.pending.length} · 막힘 ${g.blocked.length}`);
  for (const b of g.blocked) console.error(`  ✕ ${b.id} (${b.status}): ${b.gate.label}`);
  for (const id of g.pending) console.log(`  · ${id}: 승인됨 — npm run publish:apply 로 MDX를 공개 상태로 바꾼 뒤 커밋·배포`);
  for (const w of g.warnings) console.log(`  · 복사본 차이: ${w} (npm run publish:apply가 맞춤)`);
  return g;
}
