// Pagefind 브라우저 API 로더. 인덱스(/pagefind/pagefind.js)는 빌드 후 단계에서 만들어지므로
// 개발 서버(astro dev)나 인덱스가 없는 배포에서는 불러오기가 실패한다 → 호출부가 오류 상태를 보여 준다.

export interface PagefindResultData {
  url: string;
  excerpt: string;
  meta: Record<string, string>;
}
interface PagefindResult {
  id: string;
  score: number;
  data: () => Promise<PagefindResultData>;
}
interface PagefindApi {
  init: () => Promise<void>;
  search: (q: string) => Promise<{ results: PagefindResult[] } | null>;
  debouncedSearch?: (q: string) => Promise<{ results: PagefindResult[] } | null>;
}

export interface SearchHit {
  id: string;
  url: string;
  title: string;
  excerpt: string;
  score: number;
}

/**
 * 검색을 할 수 없는 이유(품질 검토 M-1).
 * - empty: 공개 문서가 0개라 색인이 비어 있음(정상 상태) → '아직 공개된 문서가 없습니다'
 * - unavailable: 색인을 불러오지 못함(진짜 장애, 또는 개발 서버)
 */
export type SearchFailure = 'empty' | 'unavailable';

export class SearchUnavailableError extends Error {
  readonly kind: SearchFailure;
  constructor(kind: SearchFailure, message: string) {
    super(message);
    this.kind = kind;
  }
}

export const failureOf = (e: unknown): SearchFailure => (e instanceof SearchUnavailableError ? e.kind : /No language indexes found/i.test(String((e as Error)?.message ?? e)) ? 'empty' : 'unavailable');

export const EMPTY_INDEX_MESSAGE = '아직 공개된 문서가 없습니다. 출처 확인과 관리자 승인을 마친 문서부터 검색됩니다.';
/** 개발 서버 안내는 개발 서버에서만(배포본에 '개발 서버' 문구가 나오지 않게) */
export const unavailableMessage = () =>
  `검색 인덱스를 불러오지 못했습니다. 잠시 뒤 다시 시도하세요.${import.meta.env.DEV ? ' (개발 서버 astro dev에는 검색 인덱스가 없습니다. 빌드한 사이트에서 확인하세요.)' : ''}`;

let api: Promise<PagefindApi> | null = null;

export function loadPagefind(): Promise<PagefindApi> {
  if (!api) {
    const url = '/pagefind/pagefind.js';
    api = (async () => {
      // 공개 문서가 0개면 언어 색인이 없다. Pagefind는 이때 init에서 오류를 던지므로(콘솔 오류) 먼저 확인해 부르지 않는다.
      const entry = (await fetch('/pagefind/pagefind-entry.json')
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null)) as { languages?: Record<string, unknown> } | null;
      if (entry && entry.languages && Object.keys(entry.languages).length === 0) throw new SearchUnavailableError('empty', 'Pagefind 색인이 비어 있음(공개 문서 0개)');
      return (await import(/* @vite-ignore */ url)) as PagefindApi;
    })()
      .then(async (pf) => {
        await pf.init();
        return pf;
      })
      .catch((e) => {
        api = null; // 다음 시도에서 다시 불러온다
        throw e;
      });
  }
  return api;
}

/** 검색어로 공개 문서를 찾는다. 결과의 id는 가이드 페이지 data-pagefind-meta의 id(예: SW-001). */
export async function searchGuides(q: string, limit = 50): Promise<SearchHit[]> {
  const pf = await loadPagefind();
  const res = await pf.search(q);
  if (!res) return [];
  const top = res.results.slice(0, limit);
  const data = await Promise.all(top.map((r) => r.data()));
  return data.map((d, i) => ({ id: d.meta.id ?? d.url, url: d.url, title: d.meta.title ?? d.url, excerpt: d.excerpt, score: top[i].score }));
}
