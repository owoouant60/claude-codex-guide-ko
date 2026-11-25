// 가이드 목록: 검색(Pagefind) + 동적 필터 + URL 동기화.
// 목록 메타데이터는 빌드 시 공개 문서만 넘겨받는다(props). 검색어가 있으면 Pagefind 순위를 따른다.
import { useEffect, useMemo, useRef, useState } from 'react';
import { typedBeforeHydration } from '@/lib/preHydration';
import {
  activeFilterCount,
  applyFilters,
  EMPTY_FILTERS,
  filtersFromParams,
  filtersToParams,
  type Filters,
  type GuideSummary,
} from '@/lib/guideFilter';
import { searchGuides } from '@/lib/pagefind';
import { CATEGORIES, LEVELS, OS_KEYS, OS_NAME, SUPPORT, TEST_STATUS, TOOLS, categoryByKey, levelName, supportMeta, testMeta, toolName } from '@/lib/taxonomy';
import Excerpt from './Excerpt';

type ListKey = 'category' | 'level' | 'tool' | 'support' | 'os' | 'handsOn';

const GROUPS: { key: ListKey; legend: string; options: { value: string; label: string }[] }[] = [
  { key: 'category', legend: '분야', options: CATEGORIES.map((c) => ({ value: c.key, label: c.name })) },
  { key: 'level', legend: '난이도', options: LEVELS.map((l) => ({ value: l.key, label: l.name })) },
  { key: 'tool', legend: '도구', options: TOOLS.map((t) => ({ value: t.key, label: t.name })) },
  { key: 'support', legend: '지원 상태', options: SUPPORT.map((s) => ({ value: s.key, label: `${s.icon} ${s.name}` })) },
  { key: 'os', legend: '운영체제', options: OS_KEYS.map((o) => ({ value: o, label: OS_NAME[o] })) },
  { key: 'handsOn', legend: '실습 상태', options: TEST_STATUS.map((s) => ({ value: s.key, label: `${s.icon} ${s.name}` })) },
];

const ALLOWED = Object.fromEntries(GROUPS.map((g) => [g.key, g.options.map((o) => o.value)])) as Record<ListKey, string[]>;

type SearchState = { kind: 'none' } | { kind: 'loading' } | { kind: 'ok'; order: string[]; excerpts: Record<string, string> } | { kind: 'fallback'; order: string[] };

function localMatch(list: GuideSummary[], q: string): string[] {
  const t = q.toLowerCase();
  return list.filter((g) => [g.title, g.summary, g.id, ...g.aliases].some((s) => s.toLowerCase().includes(t))).map((g) => g.id);
}

export default function GuideExplorer({ guides, plannedTotal }: { guides: GuideSummary[]; plannedTotal: number }) {
  const [q, setQ] = useState('');
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [search, setSearch] = useState<SearchState>({ kind: 'none' });
  const [showFilters, setShowFilters] = useState(false);
  const [ready, setReady] = useState(false);
  const seq = useRef(0);

  // URL → 상태 (최초 1회)
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    // 수화 전에 검색창에 친 글자가 있으면 그것을 우선한다(검토 M-2)
    setQ(typedBeforeHydration('guide-q', '') ?? p.get('q') ?? '');
    setFilters(filtersFromParams(p, ALLOWED));
    setReady(true);
  }, []);

  // 상태 → URL
  useEffect(() => {
    if (!ready) return;
    const p = filtersToParams(filters, q).toString();
    const url = window.location.pathname + (p ? `?${p}` : '');
    window.history.replaceState(null, '', url);
  }, [filters, q, ready]);

  // 검색
  useEffect(() => {
    if (!ready) return;
    const term = q.trim();
    // 공개 문서가 0개면 색인을 부르지 않는다(빈 색인에서 '불러오지 못함' 경고가 뜨던 문제, 품질 검토 M-1)
    if (!term || guides.length === 0) {
      setSearch({ kind: 'none' });
      return;
    }
    const my = ++seq.current;
    setSearch({ kind: 'loading' });
    const t = window.setTimeout(async () => {
      try {
        const hits = await searchGuides(term, 200);
        if (my !== seq.current) return;
        setSearch({ kind: 'ok', order: hits.map((h) => h.id), excerpts: Object.fromEntries(hits.map((h) => [h.id, h.excerpt])) });
      } catch {
        if (my !== seq.current) return;
        setSearch({ kind: 'fallback', order: localMatch(guides, term) });
      }
    }, 200);
    return () => window.clearTimeout(t);
  }, [q, ready, guides]);

  const results = useMemo(() => {
    // 검색 중에는 직전 목록 대신 필터 결과 전체를 보여 주고 aria-busy로 표시한다
    const order = search.kind === 'ok' || search.kind === 'fallback' ? search.order : null;
    return applyFilters(guides, filters, new Date(), order);
  }, [guides, filters, search]);

  const toggle = (key: ListKey, value: string) =>
    setFilters((f) => ({ ...f, [key]: f[key].includes(value) ? f[key].filter((v) => v !== value) : [...f[key], value] }));

  const nActive = activeFilterCount(filters);
  const loading = search.kind === 'loading';

  return (
    <div className="lg:grid lg:grid-cols-[16rem_minmax(0,1fr)] lg:gap-8">
      <div className="mb-4 lg:hidden">
        {/* 필터 컨트롤은 수화(주소의 필터 읽기) 전에는 비활성 — 그 전의 클릭·체크는 상태에 반영되지 않는다 */}
        <button type="button" className="btn" aria-expanded={showFilters} aria-controls="guide-filters" onClick={() => setShowFilters((s) => !s)} disabled={!ready}>
          필터 {nActive > 0 ? `(${nActive})` : ''} {showFilters ? '접기' : '펼치기'}
        </button>
      </div>
      <form
        id="guide-filters"
        aria-label="가이드 필터"
        className={`${showFilters ? 'block' : 'hidden'} lg:block space-y-5 mb-6 lg:mb-0`}
        onSubmit={(e) => e.preventDefault()}
      >
        {GROUPS.map((g) => (
          <fieldset key={g.key}>
            <legend className="font-semibold text-sm mb-1">{g.legend}</legend>
            <ul className="space-y-0.5">
              {g.options.map((o) => {
                const id = `f-${g.key}-${o.value}`;
                return (
                  <li key={o.value} className="flex items-center gap-2">
                    <input id={id} type="checkbox" className="size-4" checked={filters[g.key].includes(o.value)} onChange={() => toggle(g.key, o.value)} disabled={!ready} />
                    <label htmlFor={id} className="text-sm py-0.5">
                      {o.label}
                    </label>
                  </li>
                );
              })}
            </ul>
          </fieldset>
        ))}
        <fieldset>
          <legend className="font-semibold text-sm mb-1">비용</legend>
          {(
            [
              ['any', '전체'],
              ['free', '무료로 가능'],
              ['paid', '유료 필요'],
            ] as const
          ).map(([v, label]) => (
            <div key={v} className="flex items-center gap-2">
              <input id={`f-paid-${v}`} type="radio" name="paid" className="size-4" checked={filters.paid === v} onChange={() => setFilters((f) => ({ ...f, paid: v }))} disabled={!ready} />
              <label htmlFor={`f-paid-${v}`} className="text-sm py-0.5">
                {label}
              </label>
            </div>
          ))}
        </fieldset>
        <div>
          <label htmlFor="f-checked" className="font-semibold text-sm block mb-1">
            최종 확인 시점
          </label>
          <select
            id="f-checked"
            className="field w-full"
            value={filters.checkedWithin}
            onChange={(e) => setFilters((f) => ({ ...f, checkedWithin: e.target.value as Filters['checkedWithin'] }))}
            disabled={!ready}
          >
            <option value="any">전체</option>
            <option value="30">최근 30일 안에 확인</option>
            <option value="90">최근 90일 안에 확인</option>
            <option value="180">최근 180일 안에 확인</option>
          </select>
        </div>
        <button type="button" className="btn w-full" disabled={!ready || nActive === 0} onClick={() => setFilters(EMPTY_FILTERS)}>
          필터 초기화
        </button>
      </form>

      <div className="min-w-0">
        <form role="search" className="flex gap-2" onSubmit={(e) => e.preventDefault()}>
          <label htmlFor="guide-q" className="sr-only">
            가이드 검색
          </label>
          <input
            id="guide-q"
            type="search"
            className="field flex-1"
            placeholder="제목·본문·관련 용어 검색 (예: 드라이런, Playwright)"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </form>

        <p className="mt-3 text-sm text-muted" aria-live="polite" data-testid="result-count">
          {loading
            ? '검색 중…'
            : guides.length === 0
              ? '공개된 가이드가 아직 없습니다.'
              : `공개 문서 ${guides.length}개 중 ${results.length}개${q.trim() ? ` · '${q.trim()}' 검색` : ''}${nActive ? ` · 필터 ${nActive}개 적용` : ''}`}
        </p>
        {search.kind === 'fallback' && (
          <p className="notice notice-warning mt-3 text-sm" role="status">
            검색 인덱스를 불러오지 못해 <strong>제목·요약·관련 용어</strong>에서만 찾았습니다.{import.meta.env.DEV ? ' (개발 서버에는 본문 검색 인덱스가 없습니다.)' : ' 잠시 뒤 다시 시도하면 본문까지 찾습니다.'}
          </p>
        )}

        {guides.length === 0 ? (
          <div className="card mt-6">
            <h2 className="font-semibold">아직 공개된 가이드가 없습니다</h2>
            <p className="mt-2 text-sm text-muted">
              8개 분야 {plannedTotal}개 주제를 순서대로 작성하고 있습니다. 출처 확인·실습 검증·관리자 승인을 거친 문서만 이 목록과 검색에 나타납니다.
            </p>
            <p className="mt-3 text-sm">
              <a href="/explore/">분야별 준비 중인 주제 보기</a> · <a href="/about/labels/">상태 라벨 설명</a>
            </p>
          </div>
        ) : results.length === 0 && !loading ? (
          <div className="card mt-6" data-testid="empty-state">
            <h2 className="font-semibold">조건에 맞는 문서가 없습니다</h2>
            <p className="mt-2 text-sm text-muted">검색어를 줄이거나 영문 용어로 바꿔 보세요. 필터를 줄이면 더 많은 문서가 보입니다.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {nActive > 0 && (
                <button type="button" className="btn" onClick={() => setFilters(EMPTY_FILTERS)}>
                  필터 초기화
                </button>
              )}
              {q && (
                <button type="button" className="btn" onClick={() => setQ('')}>
                  검색어 지우기
                </button>
              )}
            </div>
          </div>
        ) : (
          <ul className="card-grid cols-2 mt-4" aria-busy={loading} data-testid="result-list">
            {results.map((g) => (
              <li key={g.id} className="card">
                <p className="text-xs text-muted">
                  {g.id} · {categoryByKey(g.category)?.name} · {levelName(g.level)}
                </p>
                <h2 className="font-semibold mt-1">
                  <a href={g.href}>{g.title}</a>
                </h2>
                <p className="text-sm text-muted mt-1 clamp">
                  {search.kind === 'ok' && search.excerpts[g.id] ? <Excerpt html={search.excerpts[g.id]} /> : g.summary}
                </p>
                <p className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs">
                  {g.tools.map((t) => {
                    const s = supportMeta(g.support[t] ?? 'unsupported');
                    return (
                      <span key={t}>
                        {toolName(t)}: <span aria-hidden="true">{s?.icon}</span> {s?.name}
                      </span>
                    );
                  })}
                  <span>
                    <span aria-hidden="true">{testMeta(g.handsOn)?.icon}</span> {g.handsOnText ?? testMeta(g.handsOn)?.name}
                  </span>
                  <span>확인일 {g.checked ?? '미확인'}</span>
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
