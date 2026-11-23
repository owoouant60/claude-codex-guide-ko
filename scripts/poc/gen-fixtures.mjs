// POC 전용: docs/CONTENT_BACKLOG.md의 128개 제목으로 '검증용 가짜 문서'를 만든다.
// 출력 위치 poc/fixtures/guides 는 .gitignore 대상이며 실제 콘텐츠가 아니다.
// 사용: node scripts/poc/gen-fixtures.mjs  →  GUIDES_DIR=./poc/fixtures/guides 로 빌드
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const out = join(root, 'poc', 'fixtures', 'guides');

const CAT = {
  '소프트웨어 개발': 'software',
  '업무 및 컴퓨터 자동화': 'automation',
  '데이터 분석 및 연구': 'data',
  'AI 시스템 개발': 'ai',
  '공학 및 하드웨어': 'engineering',
  '개발 환경 및 인프라': 'infra',
  'Claude Code·Codex 고급 활용': 'advanced',
  '콘텐츠 및 개인 생산성': 'creative',
};
const LEVEL = { 입문: 'beginner', 중급: 'intermediate', 고급: 'advanced', 전문가: 'expert' };

// 동의어 보강(화면에 '관련 용어'로 표시됨)
const ALIASES = {
  'AU-004': ['엑셀', 'Excel', '스프레드시트'],
  'AU-008': ['플레이라이트', 'Playwright', 'E2E 테스트'],
  'EN-011': ['아두이노', 'Arduino'],
  'EN-012': ['라즈베리파이', 'Raspberry Pi'],
  'IN-002': ['깃', 'Git', '머지 충돌'],
  'IN-007': ['도커', 'Docker', '컨테이너'],
  'IN-008': ['도커', 'Docker Compose', '컴포즈'],
  'AD-009': ['훅', 'Hooks', '후크'],
  'AD-010': ['서브에이전트', 'Subagents', '하위 에이전트'],
  'AD-013': ['워크트리', 'worktree'],
};

// 조사 처리 검증을 위한 문장
const EXTRA = {
  'AU-001': '여러 파일들을 한꺼번에 바꾸기 전에 드라이런으로 결과를 미리 확인합니다. 폴더의 이름 규칙을 먼저 정합니다.',
  'DA-007': '회귀모델을 학습시키고 잔차와 오차를 진단합니다. 회귀분석은 변수 사이의 관계를 설명합니다.',
  'DA-008': '시계열을 분해하고 계절성을 확인한 뒤 예측을 평가합니다.',
  'AI-005': '문장을 임베딩으로 바꾸고 코사인 유사도로 가까운 문서를 찾습니다.',
  'EN-014': '로봇의 경로를 격자 지도 위에서 시뮬레이션합니다.',
  'CR-013': '회의록을 안건·결정·할 일로 구조화하고 요약을 만듭니다.',
};

const NON_PUBLISHED = ['draft', 'in_review', 'approved', 'archived', 'draft', 'in_review', 'approved', 'draft'];

const md = readFileSync(join(root, 'docs', 'CONTENT_BACKLOG.md'), 'utf8');
const rows = md
  .split('\n')
  .filter((l) => /^\|\s*[A-Z]{2}-\d{3}\s*\|/.test(l))
  .map((l) => l.split('|').slice(1, -1).map((c) => c.trim()));

rmSync(out, { recursive: true, force: true });
let catIndex = -1;
let lastCat = '';
const states = {};
for (const [id, catName, levelName, title] of rows) {
  const category = CAT[catName];
  const level = LEVEL[levelName];
  if (!category || !level) throw new Error(`분류 매핑 실패: ${id} ${catName} ${levelName}`);
  if (catName !== lastCat) {
    catIndex += 1;
    lastCat = catName;
  }
  const n = Number(id.slice(3));
  // 분야마다 16번째 문서 하나를 비공개 상태로 둔다(노출 검사용)
  const status = n === 16 ? NON_PUBLISHED[catIndex] : 'published';
  states[status] = (states[status] ?? 0) + 1;
  const published = status === 'published' || status === 'approved';
  const aliases = ALIASES[id] ?? [];
  const secret = status === 'published' ? '' : `\n\n비공개노출검사토큰 ${id} — 이 문장이 검색되면 실패입니다.`;
  const fm = [
    '---',
    `id: ${id}`,
    `slug: poc-${id.toLowerCase()}`,
    `category: ${category}`,
    `level: ${level}`,
    `project_title: '${title}'`,
    `summary: '[POC 가짜 문서] ${title} 실습 흐름을 검증하기 위한 자동 생성 문서입니다.'`,
    `tools: ['claude-code', 'codex']`,
    'tool_support:',
    `  claude-code: ${n % 4 === 0 ? 'official' : 'integration'}`,
    `  codex: ${n % 5 === 0 ? 'experimental' : 'integration'}`,
    `supported_os: ['windows']`,
    `prerequisites: []`,
    `duration_estimate: null`,
    `paid_requirements: ${n % 7 === 0}`,
    `external_dependencies: []`,
    `applicability: 'POC 픽스처 — 실제 버전 아님'`,
    `source_urls: ['https://code.claude.com/docs/en/overview']`,
    `source_checked_at: ${published ? '2026-11-23' : 'null'}`,
    `content_updated_at: ${published ? '2026-11-23' : 'null'}`,
    `hands_on_test_status: 'not-run'`,
    `hands_on_test_evidence: []`,
    `editorial_status: '${status}'`,
    `approved_by: ${published ? "'POC-FIXTURE'" : 'null'}`,
    `approved_at: ${published ? '2026-11-23' : 'null'}`,
    status === 'published' ? `changelog:\n  - date: 2026-11-23\n    summary: 'POC 픽스처 생성'` : 'changelog: []',
    `search_aliases: [${aliases.map((a) => `'${a}'`).join(', ')}]`,
    '---',
  ].join('\n');
  const body = `
> 이 문서는 STEP 02 POC의 검색·빌드 검증용 가짜 문서입니다. 실제 가이드가 아닙니다.

## 30초 요약
${title}를 Claude Code와 Codex로 진행하는 흐름을 요약합니다. ${catName} 분야의 ${levelName} 과정입니다.

## 구현 단계
${EXTRA[id] ?? `${title} 작업을 작은 단계로 나누어 진행합니다.`}

\`\`\`powershell
Get-ChildItem -Path . -File | Select-Object -First 5
\`\`\`
${secret}
`;
  const dir = join(out, category);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, `${id}.mdx`), fm + '\n' + body, 'utf8');
}
console.log(`픽스처 ${rows.length}개 생성: ${out}`);
console.log('상태 분포:', states);
