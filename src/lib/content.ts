import { getCollection, type CollectionEntry } from 'astro:content';
import type { GuideSummary } from './guideFilter';

export type Guide = CollectionEntry<'guides'>;

/**
 * 공개 범위 규칙 (ADR-002 §4)
 * - 프로덕션 빌드: editorial_status === 'published' 만 포함한다.
 * - 개발 서버(astro dev): 모든 상태를 보여 주되, 페이지에 상태 배너를 강제로 표시한다.
 */
export const isProductionBuild = import.meta.env.PROD;

export function isPubliclyVisible(g: Guide): boolean {
  return g.data.editorial_status === 'published';
}

export async function getVisibleGuides(): Promise<Guide[]> {
  const all = await getCollection('guides');
  const visible = isProductionBuild ? all.filter(isPubliclyVisible) : all;
  return visible.sort((a, b) => a.data.id.localeCompare(b.data.id));
}

/**
 * 분야별·상태별 문서 수(숫자만). 관리자 현황판에서 쓴다. 제목 등 비공개 문서 내용은 내보내지 않는다.
 * 문서 파일이 없는 계획 주제는 planned로 센다.
 */
export async function countByCategoryStatus(backlog: { id: string; category: string }[]): Promise<Record<string, Record<string, number>>> {
  const all = await getCollection('guides');
  const statusById = new Map(all.map((g) => [g.data.id, g.data.editorial_status as string]));
  const out: Record<string, Record<string, number>> = {};
  const ids = new Set([...backlog.map((b) => b.id), ...statusById.keys()]);
  for (const id of ids) {
    const cat = backlog.find((b) => b.id === id)?.category ?? all.find((g) => g.data.id === id)?.data.category ?? 'unknown';
    const st = statusById.get(id) ?? 'planned';
    out[cat] ??= {};
    out[cat][st] = (out[cat][st] ?? 0) + 1;
  }
  return out;
}

export function guideHref(g: Guide): string {
  return `/guides/${g.data.slug}/`;
}

export const isoDate = (v: Date | null | undefined) => (v ? v.toISOString().slice(0, 10) : null);

/** 브라우저 섬(island)에 넘기는 공개 메타데이터. 본문은 넣지 않는다. */
export function toSummary(g: Guide): GuideSummary {
  const d = g.data;
  return {
    id: d.id,
    slug: d.slug,
    href: guideHref(g),
    title: d.project_title,
    summary: d.summary,
    category: d.category,
    level: d.level,
    tools: [...d.tools],
    support: { ...d.tool_support } as Record<string, string>,
    os: [...d.supported_os],
    paid: d.paid_requirements,
    handsOn: d.hands_on_test_status,
    checked: isoDate(d.source_checked_at),
    aliases: [...d.search_aliases],
  };
}
