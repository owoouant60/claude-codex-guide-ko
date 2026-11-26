// 공개 게이트(ADR-003 §8 단계 3): 저장소에서 공개(published·approved) 상태인 글마다 그 내용 판의 유효한 승인 기록이 D1에 있는지 확인한다.
// 사용: node scripts/publish-gate.mjs [--remote | --local [--config <wrangler 설정>] [--persist-to <폴더>]] [--guides <폴더>]
//   --remote는 운영 D1을 읽는다(읽기만, wrangler login 필요 — 총괄·사용자 PC). 기본은 로컬 D1.
// npm run deploy가 빌드 전에 --remote로 부른다. 막히면 종료 코드 1.
import { parseArgs } from '../src/lib/pipeline/load.ts';
import { d1Target } from './lib/d1.mjs';
import { DEFAULT_GUIDES, remoteDecisions, repoManifest, reportGate } from './lib/publish.mjs';

const args = parseArgs(process.argv.slice(2));
const t = d1Target(args);
const rows = repoManifest(typeof args.guides === 'string' ? args.guides : DEFAULT_GUIDES);
const g = reportGate(rows, remoteDecisions(t));
if (g.blocked.length) {
  console.error(`공개 게이트 실패(${t.target} D1): 위 글은 승인 기록이 없거나 승인한 내용과 달라 공개 빌드를 만들 수 없습니다.`);
  console.error('  관리자 화면(/admin/)에서 승인하거나, npm run publish:apply로 승인 취소·반려된 글을 공개에서 내리세요.');
  process.exit(1);
}
console.log(`공개 게이트 통과(${t.target} D1)`);
