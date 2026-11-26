// 배포 빌드가 게이트를 거쳤는지 대조한다(관리자 보안 검토 M-2·L-6). build-worker --deploy(빌드 앞뒤)와 build:deploy가 부른다.
// 게이트 통과 기록(npm run deploy가 남김, 1시간 유효)의 공개 글 ID·내용 판이 '지금 빌드할 글 폴더(GUIDES_DIR 포함)'의 공개 글과 같아야 한다.
// 다르면(게이트를 안 거침·다른 폴더·게이트 뒤 바뀜) 종료 1 — 공개 빌드를 만들지 않는다.
import { resolve } from 'node:path';
import { gateRecordProblems } from '../src/lib/pipeline/publish.ts';
import { DEFAULT_GUIDES, readGateRecord, repoManifest } from './lib/publish.mjs';

const guidesDir = process.env.GUIDES_DIR || DEFAULT_GUIDES;
const problems = gateRecordProblems(readGateRecord(), repoManifest(guidesDir), resolve(guidesDir));
if (problems.length) {
  console.error(['공개 게이트 대조 실패 — 배포 빌드 중단:', ...problems.map((p) => `- ${p}`)].join('\n'));
  console.error('배포는 npm run deploy로만(docs/RUNBOOK.md §1). 긴급히 따로 빌드해야 하면 먼저 npm run publish:gate -- --remote --record');
  process.exit(1);
}
console.log('공개 게이트 대조 통과: 빌드할 공개 글이 게이트를 통과한 내용 판과 같음');
