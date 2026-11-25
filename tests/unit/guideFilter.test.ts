import { describe, expect, it } from 'vitest';
import { activeFilterCount, applyFilters, EMPTY_FILTERS, filtersFromParams, filtersToParams, type GuideSummary } from '@/lib/guideFilter';

const g = (over: Partial<GuideSummary>): GuideSummary => ({
  id: 'SW-001',
  slug: 's',
  href: '/guides/s/',
  title: 't',
  summary: 's',
  category: 'software',
  level: 'beginner',
  tools: ['claude-code', 'codex'],
  support: { 'claude-code': 'integration', codex: 'integration' },
  os: ['windows'],
  paid: false,
  handsOn: 'not-run',
  checked: '2026-11-20',
  aliases: [],
  ...over,
});

const list = [
  g({ id: 'SW-001' }),
  g({ id: 'AU-001', category: 'automation', support: { 'claude-code': 'official', codex: 'integration' } }),
  g({ id: 'EN-011', category: 'engineering', level: 'advanced', paid: true, checked: '2026-01-01' }),
  g({ id: 'AD-009', category: 'advanced', tools: ['claude-code'], support: { 'claude-code': 'official' }, os: ['linux'], checked: null }),
];
const today = new Date('2026-11-25T00:00:00Z');
const ids = (xs: GuideSummary[]) => xs.map((x) => x.id);

describe('applyFilters', () => {
  it('필터가 없으면 전부', () => expect(applyFilters(list, EMPTY_FILTERS, today)).toHaveLength(4));

  it('분야·난이도', () => {
    expect(ids(applyFilters(list, { ...EMPTY_FILTERS, category: ['automation', 'engineering'] }, today))).toEqual(['AU-001', 'EN-011']);
    expect(ids(applyFilters(list, { ...EMPTY_FILTERS, level: ['advanced'] }, today))).toEqual(['EN-011']);
  });

  it('비용', () => {
    expect(ids(applyFilters(list, { ...EMPTY_FILTERS, paid: 'paid' }, today))).toEqual(['EN-011']);
    expect(applyFilters(list, { ...EMPTY_FILTERS, paid: 'free' }, today)).toHaveLength(3);
  });

  it('운영체제', () => expect(ids(applyFilters(list, { ...EMPTY_FILTERS, os: ['linux'] }, today))).toEqual(['AD-009']));

  it('지원 상태는 도구 필터가 있으면 그 도구 기준', () => {
    expect(ids(applyFilters(list, { ...EMPTY_FILTERS, support: ['official'] }, today))).toEqual(['AU-001', 'AD-009']);
    expect(applyFilters(list, { ...EMPTY_FILTERS, support: ['official'], tool: ['codex'] }, today)).toHaveLength(0);
  });

  it('최종 확인 시점: 확인일 없는 문서는 제외', () => {
    expect(ids(applyFilters(list, { ...EMPTY_FILTERS, checkedWithin: '30' }, today))).toEqual(['SW-001', 'AU-001']);
  });

  it('검색 순위를 따르고 검색 결과에 없는 문서는 뺀다', () => {
    expect(ids(applyFilters(list, EMPTY_FILTERS, today, ['EN-011', 'SW-001']))).toEqual(['EN-011', 'SW-001']);
  });
});

describe('URL 파라미터', () => {
  it('왕복 변환', () => {
    const f = { ...EMPTY_FILTERS, category: ['data'], level: ['beginner', 'expert'], paid: 'free' as const, checkedWithin: '90' as const };
    const p = filtersToParams(f, ' 드라이런 ');
    expect(p.get('q')).toBe('드라이런');
    expect(filtersFromParams(p)).toEqual(f);
    expect(activeFilterCount(f)).toBe(5);
  });

  it('허용되지 않은 값은 버린다', () => {
    const f = filtersFromParams(new URLSearchParams('category=data,<script>&paid=maybe&checkedWithin=7'), { category: ['data'] });
    expect(f.category).toEqual(['data']);
    expect(f.paid).toBe('any');
    expect(f.checkedWithin).toBe('any');
  });
});
