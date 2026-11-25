// 분야·난이도·상태 등 사이트 전체에서 공유하는 분류값. docs/CONTENT_STANDARD.md, docs/CONTENT_BACKLOG.md 기준.

// desc: 분야 소개 문장. 도구 기능을 주장하지 않고 '이 분야에서 다루는 결과물'만 설명한다.
export const CATEGORIES = [
  { key: 'software', prefix: 'SW', name: '소프트웨어 개발', en: 'Software Development', desc: '웹·앱·게임을 설계하고 테스트를 갖춘 코드로 완성하는 프로젝트' },
  { key: 'automation', prefix: 'AU', name: '업무 및 컴퓨터 자동화', en: 'Work & Computer Automation', desc: '파일·문서·반복 작업을 드라이런과 검증을 거쳐 안전하게 자동화' },
  { key: 'data', prefix: 'DA', name: '데이터 분석 및 연구', en: 'Data Analysis & Research', desc: 'CSV 점검부터 통계·예측·재현 가능한 연구 기록까지' },
  { key: 'ai', prefix: 'AI', name: 'AI 시스템 개발', en: 'AI Systems', desc: '검색형 Q&A·RAG·에이전트를 만들고 품질·비용·안전을 평가' },
  { key: 'engineering', prefix: 'EN', name: '공학 및 하드웨어', en: 'Engineering & Hardware', desc: '공학 계산·CAD·센서 데이터를 모의 환경 중심으로 다루는 실습' },
  { key: 'infra', prefix: 'IN', name: '개발 환경 및 인프라', en: 'Dev Environment & Infrastructure', desc: 'Git·CI·컨테이너·배포·권한 테스트 등 개발 기반 구성' },
  { key: 'advanced', prefix: 'AD', name: 'Claude Code·Codex 고급 활용', en: 'Advanced Claude Code & Codex', desc: '프로젝트 지침·권한·자동화 연동 등 두 도구를 깊게 쓰는 방법' },
  { key: 'creative', prefix: 'CR', name: '콘텐츠 및 개인 생산성', en: 'Content & Personal Productivity', desc: '문서·발표·학습 자료·개인 도구를 만드는 생산성 프로젝트' },
] as const;

export type CategoryKey = (typeof CATEGORIES)[number]['key'];
export const CATEGORY_KEYS = CATEGORIES.map((c) => c.key) as [CategoryKey, ...CategoryKey[]];

export const LEVELS = [
  { key: 'beginner', name: '입문' },
  { key: 'intermediate', name: '중급' },
  { key: 'advanced', name: '고급' },
  { key: 'expert', name: '전문가' },
] as const;
export type LevelKey = (typeof LEVELS)[number]['key'];
export const LEVEL_KEYS = LEVELS.map((l) => l.key) as [LevelKey, ...LevelKey[]];

export const TOOLS = [
  { key: 'claude-code', name: 'Claude Code' },
  { key: 'codex', name: 'Codex' },
] as const;
export type ToolKey = (typeof TOOLS)[number]['key'];
export const TOOL_KEYS = TOOLS.map((t) => t.key) as [ToolKey, ...ToolKey[]];

export const SUPPORT = [
  { key: 'official', name: '공식 지원', icon: '✓' },
  { key: 'integration', name: '외부 연동', icon: '⇄' },
  { key: 'experimental', name: '실험적', icon: '⚗' },
  { key: 'unsupported', name: '미지원·근거 없음', icon: '✕' },
] as const;
export type SupportKey = (typeof SUPPORT)[number]['key'];
export const SUPPORT_KEYS = SUPPORT.map((s) => s.key) as [SupportKey, ...SupportKey[]];

export const TEST_STATUS = [
  { key: 'not-run', name: '실습 미실행', icon: '○' },
  { key: 'passed', name: '실습 통과', icon: '✓' },
  { key: 'failed', name: '실습 실패', icon: '✕' },
  { key: 'blocked', name: '실습 차단', icon: '⊘' },
] as const;
export type TestStatusKey = (typeof TEST_STATUS)[number]['key'];
export const TEST_STATUS_KEYS = TEST_STATUS.map((s) => s.key) as [TestStatusKey, ...TestStatusKey[]];

export const EDITORIAL = ['planned', 'draft', 'in_review', 'approved', 'published', 'archived'] as const;
export type EditorialStatus = (typeof EDITORIAL)[number];
export const EDITORIAL_NAME: Record<EditorialStatus, string> = {
  planned: '계획',
  draft: '초안',
  in_review: '검토 중',
  approved: '승인됨',
  published: '공개',
  archived: '보관',
};

export const OS_KEYS = ['windows', 'macos', 'linux'] as const;
export const OS_NAME: Record<(typeof OS_KEYS)[number], string> = { windows: 'Windows', macos: 'macOS', linux: 'Linux' };

// 비교표 칸 전용: 근거를 확인하지 못한 칸
export const UNVERIFIED = { key: 'unverified', name: '검증 필요', icon: '?' } as const;

export const categoryByKey = (k: string) => CATEGORIES.find((c) => c.key === k);
export const categoryByPrefix = (p: string) => CATEGORIES.find((c) => c.prefix === p);
export const levelName = (k: string) => LEVELS.find((l) => l.key === k)?.name ?? k;
export const toolName = (k: string) => TOOLS.find((t) => t.key === k)?.name ?? k;
export const supportMeta = (k: string) => SUPPORT.find((s) => s.key === k);
export const testMeta = (k: string) => TEST_STATUS.find((s) => s.key === k);
