// Claude Code vs Codex 비교표. 원칙(PRD·PLAN J5): 근거를 확인한 칸만 채우고, 나머지는 '검증 필요'.
// 모든 '확인함' 칸은 docs/SOURCES.md(확인일 2026-11-23)에 기록된 공식 페이지에 근거한다.
// 새 칸을 채울 때는 공식 문서를 직접 열어 확인한 뒤 source·checked를 함께 적는다.

export type CellStatus = 'official' | 'unverified';

export interface CompareCell {
  status: CellStatus;
  text: string;
  source?: { title: string; url: string };
  checked?: string;
}

export interface CompareRow {
  id: string;
  group: string;
  feature: string;
  note?: string;
  cells: { 'claude-code': CompareCell; codex: CompareCell };
}

const U = (text = '공식 문서에서 아직 확인하지 않았습니다.'): CompareCell => ({ status: 'unverified', text });

const CC_MEMORY = { title: 'Claude Code 문서: 메모리(CLAUDE.md)', url: 'https://code.claude.com/docs/en/memory' };
const CX_AGENTS = { title: 'Codex 문서: AGENTS.md', url: 'https://learn.chatgpt.com/docs/agent-configuration/agents-md' };

export const COMPARE_CHECKED = '2026-11-23';
// 비교표 전체의 편집 상태. 근거를 확인한 칸이 있어도 관리자 검토 전이므로 draft(검토 M-3: 승인 전에는 검색 엔진·사이트맵 제외).
export const COMPARE_STATUS = { editorial: 'draft' } as const;

export const COMPARE_ROWS: CompareRow[] = [
  {
    id: 'instructions-file',
    group: '프로젝트 지침',
    feature: '프로젝트 지침 파일',
    cells: {
      'claude-code': {
        status: 'official',
        text: 'CLAUDE.md의 위치·로딩 방식과 `.claude/rules/` 폴더를 설명합니다. 같은 문서에 AGENTS.md 지원도 적혀 있습니다.',
        source: CC_MEMORY,
        checked: COMPARE_CHECKED,
      },
      codex: {
        status: 'official',
        text: 'AGENTS.md와 AGENTS.override.md를 어떤 순서로 찾고 합치는지 설명합니다.',
        source: CX_AGENTS,
        checked: COMPARE_CHECKED,
      },
    },
  },
  {
    id: 'instructions-size',
    group: '프로젝트 지침',
    feature: '지침 파일 크기 제한',
    cells: {
      'claude-code': U(),
      codex: { status: 'official', text: '기본 제한은 32 KiB입니다.', source: CX_AGENTS, checked: COMPARE_CHECKED },
    },
  },
  {
    id: 'auto-memory',
    group: '프로젝트 지침',
    feature: '자동 메모리',
    cells: {
      'claude-code': { status: 'official', text: '메모리 문서에서 자동 메모리를 설명합니다.', source: CC_MEMORY, checked: COMPARE_CHECKED },
      codex: U(),
    },
  },
  {
    id: 'changelog',
    group: '버전·변경',
    feature: '공식 변경 이력',
    note: '확인일 기준 최상단 항목. 매주 변경 감지(STEP 06) 전까지는 수동으로 갱신합니다.',
    cells: {
      'claude-code': {
        status: 'official',
        text: '변경 이력 페이지가 있습니다. 확인 시 최상단은 2.1.330 (2026-11-20)이었습니다.',
        source: { title: 'Claude Code changelog', url: 'https://code.claude.com/docs/en/changelog' },
        checked: COMPARE_CHECKED,
      },
      codex: {
        status: 'official',
        text: '변경 이력 페이지가 있습니다. 확인 시 최상단은 Codex CLI 0.171.0 (2026-11-20)이었습니다.',
        source: { title: 'ChatGPT·Codex changelog', url: 'https://learn.chatgpt.com/docs/changelog' },
        checked: COMPARE_CHECKED,
      },
    },
  },
  {
    id: 'releases',
    group: '버전·변경',
    feature: 'GitHub 릴리스 공개',
    cells: {
      'claude-code': U(),
      codex: {
        status: 'official',
        text: 'openai/codex 저장소에 릴리스가 공개되어 있습니다(Latest 0.171.0). 라이선스는 아직 확인하지 않았습니다.',
        source: { title: 'openai/codex releases', url: 'https://github.com/openai/codex/releases' },
        checked: COMPARE_CHECKED,
      },
    },
  },
  {
    id: 'llms-txt',
    group: '문서',
    feature: '기계 판독용 문서 목차 (llms.txt)',
    cells: {
      'claude-code': {
        status: 'official',
        text: 'llms.txt가 text/plain으로 제공됩니다.',
        source: { title: 'Claude Code llms.txt', url: 'https://code.claude.com/docs/llms.txt' },
        checked: COMPARE_CHECKED,
      },
      codex: U(),
    },
  },
  { id: 'mcp', group: '연동·확장', feature: 'MCP 서버 연동', cells: { 'claude-code': U(), codex: U() } },
  { id: 'hooks', group: '연동·확장', feature: '훅(Hooks)', cells: { 'claude-code': U(), codex: U() } },
  { id: 'subagents', group: '연동·확장', feature: '하위 에이전트(Subagents)', cells: { 'claude-code': U(), codex: U() } },
  { id: 'sandbox', group: '안전', feature: '권한·샌드박스·승인 정책', cells: { 'claude-code': U(), codex: U() } },
  { id: 'windows', group: '환경', feature: 'Windows 지원 방식', cells: { 'claude-code': U(), codex: U() } },
  { id: 'ide', group: '환경', feature: 'IDE 연동', cells: { 'claude-code': U(), codex: U() } },
  { id: 'pricing', group: '비용', feature: '요금제·이용 조건', note: '요금은 자주 바뀌므로 반드시 공식 요금 페이지에서 확인하세요.', cells: { 'claude-code': U(), codex: U() } },
];
