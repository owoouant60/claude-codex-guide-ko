import { getCollection, type CollectionEntry } from 'astro:content';
import type { GuideSummary } from './guideFilter';
import { computeInventory, type Inventory, type InventoryBacklogItem } from './pipeline/inventory';
import { CATEGORIES } from './taxonomy';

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
 * 분야별·상태별 문서 수(숫자만). 관리자 현황판과 `npm run content:status`가 같은 집계 함수를 쓴다
 * (src/lib/pipeline/inventory.ts). 제목 등 비공개 문서 내용은 내보내지 않는다. 공개 수는 published만 센다.
 */
export async function getInventory(backlog: InventoryBacklogItem[]): Promise<Inventory> {
  const all = await getCollection('guides');
  return computeInventory(
    backlog,
    all.map((g) => ({ id: g.data.id, status: g.data.editorial_status })),
    CATEGORIES.map((c) => c.key),
  );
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
