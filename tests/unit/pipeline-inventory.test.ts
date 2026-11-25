import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { parseBacklog } from '@/lib/backlog';
import { computeInventory, INVENTORY_STATUSES } from '@/lib/pipeline/inventory';
import { CATEGORIES } from '@/lib/taxonomy';

const backlog = parseBacklog(readFileSync('docs/CONTENT_BACKLOG.md', 'utf8'));
const cats = CATEGORIES.map((c) => c.key);
const sum = (row: Record<string, number>) => Object.values(row).reduce((a, b) => a + b, 0);

describe('콘텐츠 현황 집계', () => {
  it('문서가 없으면 128개 모두 planned, 공개 0', () => {
    const inv = computeInventory(backlog, [], cats);
    expect(inv.totals.planned).toBe(128);
    expect(inv.publicTotal).toBe(0);
    for (const c of cats) expect(sum(inv.byCategory[c])).toBe(16);
  });

  it('공개 수는 published만 센다 (approved·in_review·draft·archived 제외)', () => {
    const inv = computeInventory(
      backlog,
      [
        { id: 'SW-001', status: 'published' },
        { id: 'SW-002', status: 'approved' },
        { id: 'SW-003', status: 'in_review' },
        { id: 'SW-004', status: 'draft' },
        { id: 'SW-005', status: 'archived' },
        { id: 'AU-001', status: 'published' },
      ],
      cats,
    );
    expect(inv.publicByCategory.software).toBe(1);
    expect(inv.publicByCategory.automation).toBe(1);
    expect(inv.publicTotal).toBe(2);
    expect(inv.byCategory.software).toEqual({ planned: 11, draft: 1, in_review: 1, approved: 1, published: 1, archived: 1 });
    expect(sum(inv.totals)).toBe(128);
  });

  it('같은 ID 문서가 여러 개면 가장 덜 진행된 상태로 세고 문제로 표시', () => {
    const inv = computeInventory(
      backlog,
      [
        { id: 'DA-001', status: 'published' },
        { id: 'DA-001', status: 'draft' },
      ],
      cats,
    );
    expect(inv.byCategory.data.draft).toBe(1);
    expect(inv.publicTotal).toBe(0);
    expect(inv.problems.duplicateIds).toBe(1);
  });

  it('백로그에 없는 ID는 분야 표에 넣지 않고, 알 수 없는 상태는 planned로 센다', () => {
    const inv = computeInventory(
      backlog,
      [
        { id: 'SW-999', status: 'published' },
        { id: 'EN-001', status: 'publish' },
      ],
      cats,
    );
    expect(inv.problems.unknownIds).toBe(1);
    expect(inv.problems.invalidStatus).toBe(1);
    expect(inv.publicTotal).toBe(0);
    expect(inv.byCategory.engineering.planned).toBe(16);
    expect(sum(inv.totals)).toBe(128);
  });

  it('결과에는 숫자만 있다(제목·요약 문자열 없음)', () => {
    const inv = computeInventory(backlog, [{ id: 'SW-001', status: 'draft' }], cats);
    const text = JSON.stringify(inv);
    expect(text).not.toContain(backlog[0].title);
    expect(Object.keys(inv.totals)).toEqual([...INVENTORY_STATUSES]);
  });
});
