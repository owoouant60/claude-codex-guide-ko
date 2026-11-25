// 콘텐츠 현황 집계: 백로그(128개 계획) × 가이드 frontmatter 상태 → 분야별·상태별 숫자.
// 관리자 화면(/admin/)과 `npm run content:status`가 같은 함수를 쓴다(숫자가 서로 달라지지 않게).
// 공개 산출물에는 이 숫자만 내보낸다. 제목·요약·본문은 이 결과에 들어가지 않는다.

export const INVENTORY_STATUSES = ['planned', 'draft', 'in_review', 'approved', 'published', 'archived'] as const;
export type InventoryStatus = (typeof INVENTORY_STATUSES)[number];

export interface InventoryBacklogItem {
  id: string;
  category: string;
}
export interface InventoryDoc {
  id: string;
  status: string;
}

export interface Inventory {
  /** 분야 → 상태 → 수. 모든 분야·상태가 0으로 채워져 있다. 분야마다 합은 그 분야 백로그 수와 같다. */
  byCategory: Record<string, Record<InventoryStatus, number>>;
  totals: Record<InventoryStatus, number>;
  /** 공개 수 = published만. approved(배포 대기)·in_review·draft는 세지 않는다. */
  publicByCategory: Record<string, number>;
  publicTotal: number;
  backlogTotal: number;
  /** 집계에서 뺀 문제(숫자만): 백로그에 없는 ID, 같은 ID 문서 여러 개, 알 수 없는 상태 값 */
  problems: { unknownIds: number; duplicateIds: number; invalidStatus: number };
}

const RANK: Record<string, number> = { planned: 0, draft: 1, in_review: 2, approved: 3, published: 4, archived: -1 };
const isStatus = (s: string): s is InventoryStatus => (INVENTORY_STATUSES as readonly string[]).includes(s);
const zeroRow = () => Object.fromEntries(INVENTORY_STATUSES.map((s) => [s, 0])) as Record<InventoryStatus, number>;

/**
 * 규칙
 * - 백로그 주제마다 정확히 한 번 센다. 문서 파일이 없으면 planned.
 * - 같은 ID 문서가 여러 개면(빌드 차단 대상) 가장 덜 진행된 상태로 센다 — 공개 수를 부풀리지 않기 위해.
 * - 알 수 없는 상태 값은 planned로 세고 problems.invalidStatus에 더한다.
 * - 백로그에 없는 ID의 문서는 분야 표에 넣지 않고 problems.unknownIds에만 센다.
 */
export function computeInventory(backlog: InventoryBacklogItem[], docs: InventoryDoc[], categories: readonly string[]): Inventory {
  const byId = new Map<string, string[]>();
  for (const d of docs) byId.set(d.id, [...(byId.get(d.id) ?? []), d.status]);

  const backlogIds = new Set(backlog.map((b) => b.id));
  const problems = { unknownIds: 0, duplicateIds: 0, invalidStatus: 0 };
  for (const [id, statuses] of byId) {
    if (!backlogIds.has(id)) problems.unknownIds += 1;
    if (statuses.length > 1) problems.duplicateIds += 1;
  }

  const byCategory: Inventory['byCategory'] = {};
  for (const c of categories) byCategory[c] = zeroRow();
  const totals = zeroRow();

  for (const b of backlog) {
    const statuses = byId.get(b.id) ?? ['planned'];
    let st: InventoryStatus = 'planned';
    const valid = statuses.filter(isStatus);
    if (valid.length < statuses.length) problems.invalidStatus += statuses.length - valid.length;
    if (valid.length === statuses.length && valid.length > 0) {
      // 가장 덜 진행된 상태(보관은 공개가 아니므로 published보다 낮게 본다)
      st = valid.reduce((a, s) => (RANK[s] < RANK[a] ? s : a));
    }
    byCategory[b.category] ??= zeroRow();
    byCategory[b.category][st] += 1;
    totals[st] += 1;
  }

  const publicByCategory = Object.fromEntries(Object.entries(byCategory).map(([c, row]) => [c, row.published]));
  return {
    byCategory,
    totals,
    publicByCategory,
    publicTotal: totals.published,
    backlogTotal: backlog.length,
    problems,
  };
}
