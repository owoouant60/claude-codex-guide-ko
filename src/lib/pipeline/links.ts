// 출처 링크 점검(네트워크 사용, 기본 빌드와 분리). 리다이렉트를 직접 따라가며 단계별 응답 코드를 남긴다.
// 예: https://developers.openai.com/codex → 308 → https://learn.chatgpt.com/docs → 200
import type { GuideDoc } from './guideDoc.ts';
import { classifyTarget, evidenceTokens, extractRefs } from './evidence.ts';

export interface LinkRef {
  file: string;
  id: string;
  /** source_urls | body | evidence | extra */
  field: string;
}

export interface Hop {
  url: string;
  method: 'HEAD' | 'GET';
  status: number;
  location: string | null;
}

export type LinkOutcome = 'ok' | 'redirect' | 'broken' | 'error';

export interface LinkResult {
  url: string;
  outcome: LinkOutcome;
  status: number | null;
  finalUrl: string | null;
  redirected: boolean;
  /** 최종 주소의 호스트가 처음과 다른가 */
  hostChanged: boolean;
  hops: Hop[];
  error: string | null;
  checkedAt: string;
  elapsedMs: number;
  refs: LinkRef[];
}

export interface CheckUrlOptions {
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  maxRedirects?: number;
  userAgent?: string;
  now?: () => Date;
}

/** 저장소·사용자 정보를 넣지 않은 일반 이름 */
export const DEFAULT_USER_AGENT = 'guide-link-check/0.1 (+source verification; no tracking)';

/** HEAD를 거부하는 서버가 많아 이 응답이면 GET으로 다시 묻는다 */
const RETRY_WITH_GET = new Set([400, 403, 404, 405, 406, 429, 500, 501, 502, 503]);

async function request(url: string, method: 'HEAD' | 'GET', o: Required<Omit<CheckUrlOptions, 'now'>>) {
  const res = await o.fetchImpl(url, {
    method,
    redirect: 'manual',
    signal: AbortSignal.timeout(o.timeoutMs),
    headers: { 'user-agent': o.userAgent, accept: 'text/html,application/xhtml+xml,*/*;q=0.8' },
  });
  // 본문은 필요 없다(내려받지 않음)
  await res.body?.cancel().catch(() => {});
  return res;
}

export async function checkUrl(url: string, opts: CheckUrlOptions = {}): Promise<Omit<LinkResult, 'refs'>> {
  const o = {
    fetchImpl: opts.fetchImpl ?? fetch,
    timeoutMs: opts.timeoutMs ?? 15_000,
    maxRedirects: opts.maxRedirects ?? 10,
    userAgent: opts.userAgent ?? DEFAULT_USER_AGENT,
  };
  const now = opts.now ?? (() => new Date());
  const started = Date.now();
  const checkedAt = now().toISOString();
  const hops: Hop[] = [];
  const seen = new Set<string>();
  const done = (outcome: LinkOutcome, status: number | null, finalUrl: string | null, error: string | null) => ({
    url,
    outcome,
    status,
    finalUrl,
    redirected: hops.some((h) => h.status >= 300 && h.status < 400),
    hostChanged: !!finalUrl && safeHost(finalUrl) !== safeHost(url),
    hops,
    error,
    checkedAt,
    elapsedMs: Date.now() - started,
  });

  let current = url;
  for (let i = 0; i <= o.maxRedirects; i++) {
    if (seen.has(current)) return done('error', null, current, `리다이렉트가 반복됩니다: ${current}`);
    seen.add(current);
    let res: Response;
    let method: 'HEAD' | 'GET' = 'HEAD';
    try {
      res = await request(current, 'HEAD', o);
      if (RETRY_WITH_GET.has(res.status)) {
        method = 'GET';
        res = await request(current, 'GET', o);
      }
    } catch {
      // HEAD 자체가 실패(연결 끊김 등)하면 GET으로 한 번 더 묻는다
      try {
        method = 'GET';
        res = await request(current, 'GET', o);
      } catch (e) {
        const err = e as Error & { cause?: { code?: string } };
        const why = err.name === 'TimeoutError' ? `시간 초과(${o.timeoutMs}ms)` : [err.message, err.cause?.code].filter(Boolean).join(' / ');
        return done('error', null, current, why || String(e));
      }
    }
    const location = res.headers.get('location');
    hops.push({ url: current, method, status: res.status, location });
    if (res.status >= 300 && res.status < 400 && location) {
      current = new URL(location, current).toString();
      continue;
    }
    const outcome: LinkOutcome = res.status >= 200 && res.status < 300 ? (hops.length > 1 ? 'redirect' : 'ok') : 'broken';
    return done(outcome, res.status, current, null);
  }
  return done('error', null, current, `리다이렉트가 ${o.maxRedirects}번을 넘습니다.`);
}

function safeHost(u: string): string {
  try {
    return new URL(u).host;
  } catch {
    return '';
  }
}

/** 가이드에서 외부 링크를 모은다: source_urls, 본문 링크·이미지, 실습 증거 URL. 같은 URL은 한 번만 점검하고 참조 위치를 모은다. */
export function collectLinks(docs: GuideDoc[], opts: { includeBody?: boolean } = {}): Map<string, LinkRef[]> {
  const out = new Map<string, LinkRef[]>();
  const push = (url: string, ref: LinkRef) => {
    const key = url.trim();
    if (!/^https?:\/\//i.test(key)) return;
    out.set(key, [...(out.get(key) ?? []), ref]);
  };
  for (const d of docs) {
    if (d.parseError) continue;
    for (const u of d.sourceUrls) push(u, { file: d.file, id: d.id, field: 'source_urls' });
    for (const e of d.evidence) for (const u of evidenceTokens(e).urls) push(u, { file: d.file, id: d.id, field: 'evidence' });
    if (opts.includeBody !== false)
      for (const r of extractRefs(d.body)) if (classifyTarget(r.target) === 'external') push(r.target, { file: d.file, id: d.id, field: 'body' });
  }
  return out;
}

/** 동시에 limit개씩 점검 */
export async function checkLinks(
  links: Map<string, LinkRef[]>,
  opts: CheckUrlOptions & { concurrency?: number; onResult?: (r: LinkResult) => void } = {},
): Promise<LinkResult[]> {
  const entries = [...links.entries()];
  const results: LinkResult[] = new Array(entries.length);
  let next = 0;
  const worker = async () => {
    while (next < entries.length) {
      const i = next++;
      const [url, refs] = entries[i];
      const r = { ...(await checkUrl(url, opts)), refs };
      results[i] = r;
      opts.onResult?.(r);
    }
  };
  await Promise.all(Array.from({ length: Math.max(1, Math.min(opts.concurrency ?? 4, entries.length)) }, worker));
  return results;
}

export interface LinkReport {
  generated_at: string;
  user_agent: string;
  totals: Record<LinkOutcome, number> & { all: number };
  results: LinkResult[];
}

export function buildReport(results: LinkResult[], generatedAt: string, userAgent = DEFAULT_USER_AGENT): LinkReport {
  const totals = { all: results.length, ok: 0, redirect: 0, broken: 0, error: 0 };
  for (const r of results) totals[r.outcome] += 1;
  const order: Record<LinkOutcome, number> = { broken: 0, error: 1, redirect: 2, ok: 3 };
  return { generated_at: generatedAt, user_agent: userAgent, totals, results: [...results].sort((a, b) => order[a.outcome] - order[b.outcome] || a.url.localeCompare(b.url)) };
}

const OUTCOME_NAME: Record<LinkOutcome, string> = { ok: '정상', redirect: '리다이렉트(갱신 권장)', broken: '깨짐', error: '오류' };
const esc = (s: string) => s.replace(/\|/g, '\\|');

export function reportToMarkdown(rep: LinkReport): string {
  const t = rep.totals;
  const lines = [
    '# 출처 링크 점검 보고서',
    '',
    `- 점검 시각: ${rep.generated_at}`,
    `- 요청 식별자(User-Agent): \`${rep.user_agent}\``,
    `- 전체 ${t.all}개 · 정상 ${t.ok} · 리다이렉트 ${t.redirect} · 깨짐 ${t.broken} · 오류 ${t.error}`,
    '',
    '| 결과 | 처음 URL | 단계별 응답 | 최종 URL | 확인 시각 | 참조 |',
    '|---|---|---|---|---|---|',
  ];
  for (const r of rep.results) {
    const chain = r.hops.length ? r.hops.map((h) => `${h.method} ${h.status}`).join(' → ') : '-';
    const refs = r.refs.map((x) => `${x.id || x.file} (${x.field})`).join(', ');
    lines.push(
      `| ${OUTCOME_NAME[r.outcome]}${r.error ? `: ${esc(r.error)}` : ''} | ${esc(r.url)} | ${chain} | ${r.finalUrl && r.finalUrl !== r.url ? esc(r.finalUrl) : '같음'} | ${r.checkedAt} | ${esc(refs)} |`,
    );
  }
  lines.push('', '리다이렉트는 실패가 아니지만 출처 URL을 최종 주소로 바꾸고 내용을 다시 확인해야 한다(`docs/SOURCES.md` 발견 사항).');
  return lines.join('\n') + '\n';
}
