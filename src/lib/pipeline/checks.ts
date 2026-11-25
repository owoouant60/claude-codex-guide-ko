// 빌드 차단 검사(문서 간 규칙). 하나라도 'error'가 있으면 scripts/check-content.mjs가 exit 1로 빌드를 멈춘다.
// 문서 한 개의 필드 형식은 Astro Zod 스키마(src/content.config.ts)가 따로 검사한다. 여기서는 그 스키마가 보지 못하는
// 문서 사이의 중복·백로그 일치·검토 상태별 필수값·날짜 조작을 본다.
import { isReviewOrLater, type GuideDoc } from './guideDoc.ts';
import type { Issue, IssueLevel } from './issues.ts';
import { findSimilarPairs, SIMILARITY_DEFAULTS } from './similarity.ts';
import { projectDate } from '../projectDate.ts';

export interface BacklogRef {
  id: string;
  category: string;
  title: string;
}

export interface CheckOptions {
  /** 기준일 YYYY-MM-DD (미래 날짜 판정). 기본값: now의 프로젝트 시간대(Asia/Seoul) 날짜 */
  today?: string;
  /** 기준 시각(시험용). 기본값: 지금 */
  now?: Date;
  /** 출처 확인일이 이 일수보다 오래되면 경고 */
  staleDays?: number;
  similarity?: Partial<typeof SIMILARITY_DEFAULTS>;
}

/** 중복 판정용: 유니코드 정규화, 소문자, 공백·문장부호 제거 */
export const normalizeKey = (s: string) =>
  s
    .normalize('NFC')
    .toLowerCase()
    .replace(/[\s\p{P}\p{S}]+/gu, '');

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const daysBetween = (a: string, b: string) => (Date.parse(b) - Date.parse(a)) / 86_400_000;

export function checkContent(docs: GuideDoc[], backlog: BacklogRef[], opts: CheckOptions = {}): Issue[] {
  // UTC가 아니라 프로젝트 시간대 기준(한국 00~09시에 오늘 날짜가 '미래'로 막히던 문제, 콘텐츠 요청 7)
  const today = opts.today ?? projectDate(opts.now ?? new Date());
  const staleDays = opts.staleDays ?? 90;
  const issues: Issue[] = [];
  const add = (level: IssueLevel, rule: string, d: GuideDoc | null, message: string, hint?: string) =>
    issues.push({ level, rule, message, hint, file: d?.file, id: d?.id || undefined });
  const byReview = (d: GuideDoc): IssueLevel => (isReviewOrLater(d.status) ? 'error' : 'warning');

  const backlogById = new Map(backlog.map((b) => [b.id, b]));
  const ok = docs.filter((d) => {
    if (d.parseError) {
      add('error', 'frontmatter-invalid', d, d.parseError, '가이드가 아닌 파일이면 src/content/guides/ 밖으로 옮기거나 .md/.mdx가 아닌 확장자로 두세요.');
      return false;
    }
    return true;
  });

  // 1) 필수 식별자
  for (const d of ok) {
    if (!d.id) add('error', 'id-missing', d, 'id가 없습니다.');
    if (!d.slug) add('error', 'slug-missing', d, 'slug가 없습니다.');
  }

  // 2) 중복: id, slug, 제목, 요약
  const dupes = (rule: string, label: string, key: (d: GuideDoc) => string, hint: string) => {
    const groups = new Map<string, GuideDoc[]>();
    for (const d of ok) {
      const k = key(d);
      if (k) groups.set(k, [...(groups.get(k) ?? []), d]);
    }
    for (const g of groups.values()) {
      if (g.length < 2) continue;
      for (const d of g)
        add('error', rule, d, `${label}이(가) 다른 문서와 같습니다: ${g.filter((x) => x !== d).map((x) => x.file).join(', ')}`, hint);
    }
  };
  dupes('id-duplicate', 'id', (d) => d.id, '백로그의 서로 다른 ID를 쓰세요. 같은 주제를 두 파일로 나누지 않습니다.');
  dupes('slug-duplicate', 'slug', (d) => d.slug, 'slug는 주소(/guides/<slug>/)가 되므로 문서마다 달라야 합니다.');
  dupes('title-duplicate', '제목(project_title)', (d) => normalizeKey(d.title), '같은 제목을 반복해 문서 수를 채우지 않습니다(CONTENT_STANDARD 공개 최소 기준).');
  dupes('summary-duplicate', '요약(summary)', (d) => normalizeKey(d.summary), '요약은 문서마다 고유한 결과물·대상 독자를 설명해야 합니다.');

  // 3) 백로그 일치
  for (const d of ok) {
    if (!d.id) continue;
    const b = backlogById.get(d.id);
    if (!b) {
      add('error', 'id-not-in-backlog', d, `id ${d.id}가 docs/CONTENT_BACKLOG.md에 없습니다.`, '백로그의 128개 ID 중 하나를 쓰세요. 새 주제는 백로그를 먼저 고칩니다(총괄 승인).');
      continue;
    }
    if (d.category && d.category !== b.category)
      add('error', 'category-mismatch', d, `분야가 백로그와 다릅니다: 문서 ${d.category}, 백로그 ${b.category}`);
    if (d.title && normalizeKey(d.title) !== normalizeKey(b.title))
      add('warning', 'title-differs-from-backlog', d, `제목이 백로그와 다릅니다: "${d.title}" ↔ 백로그 "${b.title}"`, '의도한 변경이면 무시해도 됩니다. ID·제목 보존 원칙(PLAN §6)을 확인하세요.');
  }
  for (const d of ok)
    for (const r of d.related)
      if (!backlogById.has(r)) add('error', 'related-unknown-id', d, `related_guides의 ${r}가 백로그에 없습니다.`);

  // 4) 검토 이상 상태의 출처·확인일
  for (const d of ok) {
    const lv = byReview(d);
    const state = isReviewOrLater(d.status) ? `${d.status} 상태` : `${d.status || '상태 없음'}(검토 요청 전이라 경고)`;
    if (d.sourceUrls.length === 0)
      add(lv, 'review-needs-sources', d, `${state}인데 source_urls가 비어 있습니다.`, '실제로 열어 확인한 공식 문서 URL을 1개 이상 넣으세요.');
    if (!d.sourceCheckedAt)
      add(lv, 'review-needs-checked-date', d, `${state}인데 source_checked_at(출처 확인일)이 없습니다.`, '출처를 실제로 확인한 날짜만 적습니다. 확인 전 날짜를 미리 쓰지 않습니다.');
  }

  // 5) 날짜: 형식, 미래 날짜(조작 방지), 오래된 확인일
  for (const d of ok) {
    for (const [field, v] of [
      ['source_checked_at', d.sourceCheckedAt],
      ['content_updated_at', d.contentUpdatedAt],
    ] as const) {
      if (!v) continue;
      if (!DATE.test(v) || Number.isNaN(Date.parse(v))) add('error', 'date-invalid', d, `${field} 날짜 형식이 잘못되었습니다: ${v}`, 'YYYY-MM-DD');
      else if (v > today) add('error', 'date-in-future', d, `${field}이(가) 기준일(${today})보다 미래입니다: ${v}`, '실제로 확인·수정한 날짜만 적습니다.');
    }
    if (d.sourceCheckedAt && DATE.test(d.sourceCheckedAt) && isReviewOrLater(d.status) && daysBetween(d.sourceCheckedAt, today) > staleDays)
      add('warning', 'source-check-stale', d, `출처 확인일(${d.sourceCheckedAt})이 ${staleDays}일보다 오래되었습니다.`, 'npm run check:links 후 출처를 다시 확인하세요.');
  }

  // 6) 본문 유사도
  const { pairs } = findSimilarPairs(
    ok.map((d) => ({ key: d.file, body: d.body })),
    opts.similarity,
  );
  const errorAt = opts.similarity?.error ?? SIMILARITY_DEFAULTS.error;
  const byFile = new Map(ok.map((d) => [d.file, d]));
  for (const p of pairs) {
    const level: IssueLevel = p.score >= errorAt ? 'error' : 'warning';
    const pct = Math.round(p.score * 100);
    for (const [x, y] of [
      [p.a, p.b],
      [p.b, p.a],
    ])
      add(
        level,
        level === 'error' ? 'body-near-duplicate' : 'body-similar',
        byFile.get(x) ?? null,
        `본문이 ${y}와 ${pct}% 비슷합니다(문자 5-gram 자카드, 오류 기준 ${Math.round(errorAt * 100)}%).`,
        '같은 글을 조금 바꿔 문서 수를 늘리지 않습니다. 결과물·시나리오·실습이 달라야 합니다.',
      );
  }

  return issues;
}
