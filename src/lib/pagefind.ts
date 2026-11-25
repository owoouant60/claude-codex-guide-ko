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

let api: Promise<PagefindApi> | null = null;

export function loadPagefind(): Promise<PagefindApi> {
  if (!api) {
    const url = '/pagefind/pagefind.js';
    api = (import(/* @vite-ignore */ url) as Promise<PagefindApi>)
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
