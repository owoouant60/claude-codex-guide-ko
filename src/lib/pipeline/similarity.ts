// 본문 유사도(간단한 방식): 문자 k-gram 집합의 자카드 유사도.
// 한국어는 띄어쓰기·조사 차이가 크므로 공백·문장부호를 모두 지운 문자열에서 잘라 비교한다.
// 모든 가이드가 같은 목차 제목(30초 요약, 단계별 실습 …)을 쓰므로 제목 줄은 비교에서 뺀다.

export const SIMILARITY_DEFAULTS = { k: 5, warn: 0.6, error: 0.8, minLength: 200 };

export function similarityText(body: string): string {
  return body
    .replace(/^\s*(import|export)\s.*$/gm, '') // MDX import/export 줄
    .replace(/^\s{0,3}#{1,6}\s.*$/gm, '') // 목차 제목 줄
    .replace(/<[^>]*>/g, ' ') // HTML·JSX 태그
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1') // 링크·이미지 → 글자만
    .normalize('NFC')
    .toLowerCase()
    .replace(/[\s\p{P}\p{S}]+/gu, '');
}

export function shingles(text: string, k = SIMILARITY_DEFAULTS.k): Set<string> {
  const out = new Set<string>();
  const chars = Array.from(text);
  for (let i = 0; i + k <= chars.length; i++) out.add(chars.slice(i, i + k).join(''));
  return out;
}

export function jaccard(a: Set<string>, b: Set<string>): number {
  if (a.size === 0 && b.size === 0) return 1;
  const [small, large] = a.size <= b.size ? [a, b] : [b, a];
  let inter = 0;
  for (const x of small) if (large.has(x)) inter += 1;
  return inter / (a.size + b.size - inter);
}

export interface SimilarPair {
  a: string;
  b: string;
  score: number;
}

/** 경고 기준 이상인 쌍을 높은 순으로. 정규화 후 minLength보다 짧은 본문은 판단하지 않는다(skipped). */
export function findSimilarPairs(
  items: { key: string; body: string }[],
  opts: Partial<typeof SIMILARITY_DEFAULTS> = {},
): { pairs: SimilarPair[]; skipped: string[] } {
  const o = { ...SIMILARITY_DEFAULTS, ...opts };
  const skipped: string[] = [];
  const sets: { key: string; set: Set<string> }[] = [];
  for (const it of items) {
    const t = similarityText(it.body);
    if (Array.from(t).length < o.minLength) skipped.push(it.key);
    else sets.push({ key: it.key, set: shingles(t, o.k) });
  }
  const pairs: SimilarPair[] = [];
  for (let i = 0; i < sets.length; i++) {
    for (let j = i + 1; j < sets.length; j++) {
      const x = sets[i].set;
      const y = sets[j].set;
      // 자카드 상한(min/max)이 기준보다 낮으면 계산할 필요가 없다
      if (Math.min(x.size, y.size) / Math.max(x.size, y.size) < o.warn) continue;
      const score = jaccard(x, y);
      if (score >= o.warn) pairs.push({ a: sets[i].key, b: sets[j].key, score });
    }
  }
  return { pairs: pairs.sort((p, q) => q.score - p.score), skipped };
}
