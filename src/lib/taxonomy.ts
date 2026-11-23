// 분야·난이도·상태 등 사이트 전체에서 공유하는 분류값. docs/CONTENT_STANDARD.md, docs/CONTENT_BACKLOG.md 기준.

export const CATEGORIES = [
  { key: 'software', prefix: 'SW', name: '소프트웨어 개발', en: 'Software Development' },
  { key: 'automation', prefix: 'AU', name: '업무 및 컴퓨터 자동화', en: 'Work & Computer Automation' },
  { key: 'data', prefix: 'DA', name: '데이터 분석 및 연구', en: 'Data Analysis & Research' },
  { key: 'ai', prefix: 'AI', name: 'AI 시스템 개발', en: 'AI Systems' },
  { key: 'engineering', prefix: 'EN', name: '공학 및 하드웨어', en: 'Engineering & Hardware' },
  { key: 'infra', prefix: 'IN', name: '개발 환경 및 인프라', en: 'Dev Environment & Infrastructure' },
  { key: 'advanced', prefix: 'AD', name: 'Claude Code·Codex 고급 활용', en: 'Advanced Claude Code & Codex' },
  { key: 'creative', prefix: 'CR', name: '콘텐츠 및 개인 생산성', en: 'Content & Personal Productivity' },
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

export const OS_KEYS = ['windows', 'macos', 'linux'] as const;

export const categoryByKey = (k: string) => CATEGORIES.find((c) => c.key === k);
export const categoryByPrefix = (p: string) => CATEGORIES.find((c) => c.prefix === p);
export const levelName = (k: string) => LEVELS.find((l) => l.key === k)?.name ?? k;
export const toolName = (k: string) => TOOLS.find((t) => t.key === k)?.name ?? k;
export const supportMeta = (k: string) => SUPPORT.find((s) => s.key === k);
export const testMeta = (k: string) => TEST_STATUS.find((s) => s.key === k);
