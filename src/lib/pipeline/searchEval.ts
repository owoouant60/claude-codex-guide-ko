// 검색 품질 평가(실제 콘텐츠용): 질문 세트 파일 검증과 채점. 브라우저 질의는 scripts/search-eval.mjs가 한다.
// 아직 공개·색인되지 않은 문서를 기대하는 질문은 '실패'가 아니라 '건너뜀'으로 센다 — 콘텐츠가 들어오는 대로 바로 돌릴 수 있게.

export const CASE_TYPES = ['plain', 'particle', 'compound', 'english', 'alias', 'separator', 'question', 'negative'] as const;
export type CaseType = (typeof CASE_TYPES)[number];

export interface EvalCase {
  q: string;
  expect: string[];
  type: CaseType;
  /** true면 기대 문서가 모두 상위 5개 안에 있어야 맞음 */
  expectAll?: boolean;
  note?: string;
}

export interface QuestionSet {
  version: 1;
  title?: string;
  cases: EvalCase[];
}

const ID = /^(SW|AU|DA|AI|EN|IN|AD|CR)-\d{3}$/;

export function validateQuestionSet(raw: unknown, backlogIds: Set<string>): { set: QuestionSet | null; errors: string[] } {
  const errors: string[] = [];
  if (!raw || typeof raw !== 'object') return { set: null, errors: ['질문 세트가 JSON 객체가 아닙니다.'] };
  const r = raw as Record<string, unknown>;
  if (r.version !== 1) errors.push('version은 1이어야 합니다.');
  if (!Array.isArray(r.cases) || r.cases.length === 0) return { set: null, errors: [...errors, 'cases 배열이 비어 있습니다.'] };
  const seen = new Set<string>();
  const cases: EvalCase[] = [];
  r.cases.forEach((c, i) => {
    const at = `cases[${i}]`;
    if (!c || typeof c !== 'object') return errors.push(`${at}: 객체가 아닙니다.`);
    const x = c as Record<string, unknown>;
    const q = typeof x.q === 'string' ? x.q.trim() : '';
    if (!q) errors.push(`${at}: q(질의)가 없습니다.`);
    const key = q.normalize('NFC').toLowerCase();
    if (q && seen.has(key)) errors.push(`${at}: 같은 질의가 이미 있습니다: "${q}"`);
    seen.add(key);
    const type = x.type as CaseType;
    if (!CASE_TYPES.includes(type)) errors.push(`${at}: type은 ${CASE_TYPES.join('|')} 중 하나여야 합니다: ${String(x.type)}`);
    const expect = Array.isArray(x.expect) ? x.expect.map(String) : null;
    if (!expect) errors.push(`${at}: expect는 ID 배열이어야 합니다.`);
    else {
      if (type === 'negative' && expect.length > 0) errors.push(`${at}: negative 질의는 expect가 비어 있어야 합니다.`);
      if (type !== 'negative' && expect.length === 0) errors.push(`${at}: 기대 문서 ID가 없습니다.`);
      for (const id of expect) {
        if (!ID.test(id)) errors.push(`${at}: 잘못된 ID 형식: ${id}`);
        else if (!backlogIds.has(id)) errors.push(`${at}: 백로그에 없는 ID: ${id}`);
      }
    }
    if (q && expect) cases.push({ q, expect, type, expectAll: x.expectAll === true, note: typeof x.note === 'string' ? x.note : undefined });
  });
  return { set: errors.length ? null : { version: 1, title: typeof r.title === 'string' ? r.title : undefined, cases }, errors };
}

export interface QueryResult {
  q: string;
  total: number;
  /** 상위 결과의 문서 ID(최대 5개, 순서대로) */
  top: string[];
}

export type RowStatus = 'hit' | 'miss' | 'skipped';

export interface ScoredRow extends EvalCase {
  status: RowStatus;
  /** 이번 평가에 쓴 기대 문서(공개·색인된 것만) */
  expectAvailable: string[];
  total: number;
  top: string[];
  top1: boolean;
  /** 기대 문서 중 가장 높은 순위(1부터). 없으면 null */
  rank: number | null;
  /** 결과에 비공개 문서가 섞임 */
  leak: string[];
}

export interface EvalSummary {
  cases: number;
  evaluated: number;
  skipped: number;
  positives: number;
  recall_at_5: number | null;
  top1: number | null;
  mrr: number | null;
  negative_ok: boolean;
  leaks: number;
  by_type: Record<string, { n: number; hit: number; skipped: number }>;
}

/**
 * @param available 공개되어 검색 인덱스에 들어간 문서 ID
 * @param hidden 공개되지 않은 문서 ID(결과에 나오면 누출)
 */
export function scoreCases(cases: EvalCase[], results: QueryResult[], available: Set<string>, hidden: Set<string> = new Set()) {
  const byQ = new Map(results.map((r) => [r.q, r]));
  const rows: ScoredRow[] = cases.map((c) => {
    const r = byQ.get(c.q) ?? { q: c.q, total: 0, top: [] };
    const top = r.top.slice(0, 5);
    const leak = top.filter((id) => hidden.has(id));
    const expectAvailable = c.expect.filter((id) => available.has(id));
    const base = { ...c, expectAvailable, total: r.total, top, leak };
    if (c.type === 'negative') return { ...base, status: r.total === 0 ? 'hit' : 'miss', top1: false, rank: null } as ScoredRow;
    if (expectAvailable.length === 0) return { ...base, status: 'skipped', top1: false, rank: null } as ScoredRow;
    const hit = c.expectAll ? expectAvailable.every((id) => top.includes(id)) : expectAvailable.some((id) => top.includes(id));
    const ranks = expectAvailable.map((id) => top.indexOf(id)).filter((i) => i >= 0);
    return { ...base, status: hit ? 'hit' : 'miss', top1: expectAvailable.includes(top[0]), rank: ranks.length ? Math.min(...ranks) + 1 : null } as ScoredRow;
  });

  const positives = rows.filter((r) => r.type !== 'negative' && r.status !== 'skipped');
  const negatives = rows.filter((r) => r.type === 'negative');
  const ratio = (n: number) => (positives.length ? n / positives.length : null);
  const by_type: EvalSummary['by_type'] = {};
  for (const r of rows) {
    const t = (by_type[r.type] ??= { n: 0, hit: 0, skipped: 0 });
    t.n += 1;
    if (r.status === 'hit') t.hit += 1;
    if (r.status === 'skipped') t.skipped += 1;
  }
  const summary: EvalSummary = {
    cases: rows.length,
    evaluated: rows.filter((r) => r.status !== 'skipped').length,
    skipped: rows.filter((r) => r.status === 'skipped').length,
    positives: positives.length,
    recall_at_5: ratio(positives.filter((r) => r.status === 'hit').length),
    top1: ratio(positives.filter((r) => r.top1).length),
    mrr: ratio(positives.reduce((s, r) => s + (r.rank ? 1 / r.rank : 0), 0)),
    negative_ok: negatives.every((r) => r.status === 'hit'),
    leaks: rows.filter((r) => r.leak.length > 0).length,
    by_type,
  };
  return { rows, summary };
}

/** 기준 미달 사유 목록(비어 있으면 통과). 누출·부정 질의 실패는 기준과 상관없이 실패. */
export function gateFailures(s: EvalSummary, min: { recall?: number; top1?: number } = {}): string[] {
  const out: string[] = [];
  if (s.leaks > 0) out.push(`비공개 문서가 검색 결과에 나온 질의 ${s.leaks}개`);
  if (!s.negative_ok) out.push('결과가 없어야 하는 질의(negative)에 결과가 있음');
  if (min.recall !== undefined && s.recall_at_5 !== null && s.recall_at_5 < min.recall)
    out.push(`recall@5 ${(s.recall_at_5 * 100).toFixed(1)}% < 기준 ${(min.recall * 100).toFixed(0)}%`);
  if (min.top1 !== undefined && s.top1 !== null && s.top1 < min.top1) out.push(`top-1 ${(s.top1 * 100).toFixed(1)}% < 기준 ${(min.top1 * 100).toFixed(0)}%`);
  return out;
}
