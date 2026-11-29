// 가이드 밖의 사이트 콘텐츠(프롬프트 라이브러리·생성기 템플릿, 학습 로드맵, 도구 비교표)의 편집 상태.
// docs/AGENT_CORE.md: 승인 전 자료는 공개 검색·사이트맵에 포함하지 않는다(검토 M-3).
// → 상태가 published가 아니면 페이지는 보여 주되(초안 라벨 표시) noindex를 달고, 사이트맵에서 빠진다(astro.config.mjs, verify-build).
import { COMPARE_STATUS } from './compare';
import { PROMPT_STATUS } from './prompts';
import { ROADMAP_STATUS } from './roadmap';
import { UPDATES_STATUS } from './updates';

export type SiteContentKey = 'prompts' | 'roadmap' | 'compare' | 'updates' | 'glossary';

export const SITE_CONTENT_STATUS: Record<SiteContentKey, string> = {
  prompts: PROMPT_STATUS.editorial,
  roadmap: ROADMAP_STATUS.status,
  compare: COMPARE_STATUS.editorial,
  updates: UPDATES_STATUS.editorial,
  // 용어 사전(2026-11-29): 항목은 콘텐츠 담당이 쓰고 검토 중 — 승인 절차를 정하기 전까지 draft(noindex·사이트맵 제외, 화면은 보임)
  glossary: 'draft',
};

/** 관리자 승인 후 공개(published)된 콘텐츠만 검색 엔진에 노출한다. */
export const isIndexable = (key: SiteContentKey): boolean => SITE_CONTENT_STATUS[key] === 'published';
