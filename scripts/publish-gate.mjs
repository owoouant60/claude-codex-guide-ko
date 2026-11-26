// 공개 게이트(ADR-003 §8 단계 3): 저장소에서 공개(published·approved) 상태인 글마다 그 내용 판의 유효한 승인 기록이 D1에 있는지 확인한다.
// 사용: node scripts/publish-gate.mjs [--remote | --local [--config <wrangler 설정>] [--persist-to <폴더>]] [--guides <폴더>] [--record]
//   --remote는 운영 D1을 읽는다(읽기만, wrangler login 필요 — 총괄·사용자 PC). 기본은 로컬 D1.
//   --record: 통과하면 게이트 통과 기록(.wrangler/publish-gate.json, 1시간 유효)을 남긴다 — 배포 빌드(build:worker:deploy·build:deploy)가 대조한다.
//     평소에는 npm run deploy가 남긴다. 따로 빌드하는 긴급 경로에서만 쓴다(docs/RUNBOOK.md §3).
// 막히면 종료 코드 1.
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { d1Target } from './lib/d1.mjs';
import { DEFAULT_GUIDES, remoteDecisions, repoManifest, reportGate, writeGateRecord } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
const t = d1Target(args);
if (args.record === true && t.target !== 'remote') {
  console.error('--record는 --remote와만(운영 D1의 승인 기록으로 통과했을 때만 배포 빌드를 허락)');
  process.exit(2);
}
const guidesDir = typeof args.guides === 'string' ? args.guides : DEFAULT_GUIDES;
const rows = repoManifest(guidesDir);
const g = reportGate(rows, remoteDecisions(t));
if (g.blocked.length) {
  console.error(`공개 게이트 실패(${t.target} D1): 위 글은 승인 기록이 없거나 승인한 내용과 달라 공개 빌드를 만들 수 없습니다.`);
  console.error('  관리자 화면(/admin/)에서 승인하거나, npm run publish:apply로 승인 취소·반려된 글을 공개에서 내리세요.');
  process.exit(1);
}
console.log(`공개 게이트 통과(${t.target} D1)`);
if (args.record === true) console.log(`게이트 통과 기록: ${writeGateRecord(rows, t.target, guidesDir)}`);
