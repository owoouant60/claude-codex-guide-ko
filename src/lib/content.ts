import { getCollection, type CollectionEntry } from 'astro:content';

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

export function guideHref(g: Guide): string {
  return `/guides/${g.data.slug}/`;
}
