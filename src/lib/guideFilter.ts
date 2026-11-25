// 가이드 목록 필터(순수 함수). 화면(GuideExplorer)과 단위 테스트가 함께 쓴다.
// 필터 항목은 PRD '동적 필터': 도구, 카테고리, 난이도, OS, 지원 상태, 비용, 실습 여부, 최종 확인 시점.
import { projectDate } from './projectDate';

export interface GuideSummary {
  id: string;
  slug: string;
  href: string;
  title: string;
  summary: string;
  category: string;
  level: string;
  tools: string[];
  support: Record<string, string>;
  os: string[];
  paid: boolean;
  handsOn: string;
  /** 실습 상태 한 줄(공통 실습 기준인지, 도구별 결과인지 밝힌 문구). src/lib/handsOn.ts */
  handsOnText?: string;
  /** 출처 확인일 YYYY-MM-DD, 없으면 null */
  checked: string | null;
  aliases: string[];
}

export interface Filters {
  category: string[];
  level: string[];
  tool: string[];
  support: string[];
  os: string[];
  handsOn: string[];
  paid: 'any' | 'free' | 'paid';
  /** 최근 N일 안에 출처를 확인한 문서만. 'any'는 제한 없음 */
  checkedWithin: 'any' | '30' | '90' | '180';
}

export const EMPTY_FILTERS: Filters = {
  category: [],
  level: [],
  tool: [],
  support: [],
  os: [],
  handsOn: [],
  paid: 'any',
  checkedWithin: 'any',
};

const LIST_KEYS = ['category', 'level', 'tool', 'support', 'os', 'handsOn'] as const;
type ListKey = (typeof LIST_KEYS)[number];

const DAY = 24 * 60 * 60 * 1000;

export function daysBetween(fromIso: string, today: Date): number {
  const from = Date.parse(fromIso + 'T00:00:00Z');
  // '오늘'은 프로젝트 시간대(Asia/Seoul) 날짜로 센다 — UTC로 세면 한국 00~09시에 하루가 어긋난다
  const t = Date.parse(projectDate(today) + 'T00:00:00Z');
  return Math.floor((t - from) / DAY);
}

export function matches(g: GuideSummary, f: Filters, today: Date): boolean {
  if (f.category.length && !f.category.includes(g.category)) return false;
  if (f.level.length && !f.level.includes(g.level)) return false;
  if (f.tool.length && !g.tools.some((t) => f.tool.includes(t))) return false;
  if (f.os.length && !g.os.some((o) => f.os.includes(o))) return false;
  if (f.handsOn.length && !f.handsOn.includes(g.handsOn)) return false;
  if (f.paid === 'free' && g.paid) return false;
  if (f.paid === 'paid' && !g.paid) return false;
  if (f.support.length) {
    // 도구 필터가 있으면 그 도구의 지원 상태만 본다
    const tools = f.tool.length ? g.tools.filter((t) => f.tool.includes(t)) : g.tools;
    if (!tools.some((t) => f.support.includes(g.support[t] ?? 'unsupported'))) return false;
  }
  if (f.checkedWithin !== 'any') {
    if (!g.checked) return false;
    if (daysBetween(g.checked, today) > Number(f.checkedWithin)) return false;
  }
  return true;
}

/**
 * @param order 검색어가 있을 때 Pagefind가 돌려준 문서 id 순서. null이면 검색어 없음(전체, id 순).
 */
export function applyFilters(list: GuideSummary[], f: Filters, today: Date, order: string[] | null = null): GuideSummary[] {
  const filtered = list.filter((g) => matches(g, f, today));
  if (!order) return filtered;
  const rank = new Map(order.map((id, i) => [id, i]));
  return filtered.filter((g) => rank.has(g.id)).sort((a, b) => rank.get(a.id)! - rank.get(b.id)!);
}

export function activeFilterCount(f: Filters): number {
  return LIST_KEYS.reduce((n, k) => n + f[k].length, 0) + (f.paid !== 'any' ? 1 : 0) + (f.checkedWithin !== 'any' ? 1 : 0);
}

/** URL 쿼리 ↔ 필터. 목록형 값은 쉼표로 잇는다. 알 수 없는 값은 버린다. */
export function filtersFromParams(p: URLSearchParams, allowed: Partial<Record<ListKey, readonly string[]>> = {}): Filters {
  const f: Filters = { ...EMPTY_FILTERS, category: [], level: [], tool: [], support: [], os: [], handsOn: [] };
  for (const k of LIST_KEYS) {
    const raw = p.get(k);
    if (!raw) continue;
    const vals = raw.split(',').map((v) => v.trim()).filter(Boolean);
    const ok = allowed[k];
    f[k] = [...new Set(ok ? vals.filter((v) => ok.includes(v)) : vals)];
  }
  const paid = p.get('paid');
  if (paid === 'free' || paid === 'paid') f.paid = paid;
  const cw = p.get('checkedWithin');
  if (cw === '30' || cw === '90' || cw === '180') f.checkedWithin = cw;
  return f;
}

export function filtersToParams(f: Filters, q = ''): URLSearchParams {
  const p = new URLSearchParams();
  if (q.trim()) p.set('q', q.trim());
  for (const k of LIST_KEYS) if (f[k].length) p.set(k, f[k].join(','));
  if (f.paid !== 'any') p.set('paid', f.paid);
  if (f.checkedWithin !== 'any') p.set('checkedWithin', f.checkedWithin);
  return p;
}
