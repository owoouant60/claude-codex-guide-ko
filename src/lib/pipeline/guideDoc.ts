// 콘텐츠 파이프라인 공통: 가이드 파일(md/mdx) 한 개를 읽어 검사에 필요한 값만 정규화한다.
// Astro 빌드(Zod 스키마)와 별개로 Node 스크립트에서 바로 쓰기 위해 순수 함수로 둔다.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { parse as parseYaml } from 'yaml';
import { projectDate } from '../projectDate.ts';

export interface MediaEntry {
  src: string;
  kind: string;
  captured_at: string | null;
  captured_from: string | null;
  rights: string | null;
}

export interface GuideDoc {
  /** 저장소 기준 상대 경로(슬래시 구분) */
  file: string;
  /** 절대 경로 */
  absPath: string;
  /** frontmatter를 해석하지 못했을 때의 이유. 있으면 나머지 값은 비어 있다. */
  parseError: string | null;
  data: Record<string, unknown>;
  body: string;
  /** 본문이 시작하는 줄 번호(1부터) */
  bodyLine: number;
  id: string;
  slug: string;
  category: string;
  level: string;
  status: string;
  title: string;
  summary: string;
  sourceUrls: string[];
  sourceCheckedAt: string | null;
  contentUpdatedAt: string | null;
  testStatus: string;
  /** hands_on_by_tool (선택 필드). 없으면 빈 객체 */
  testByTool: Record<string, string>;
  evidence: string[];
  related: string[];
  /** prerequisites(선행 지식). 없으면 빈 배열 */
  prerequisites: string[];
  media: MediaEntry[];
}

// 맨 앞 BOM(메모장으로 저장한 파일)도 허용
const BOM = String.fromCharCode(0xfeff);
const FRONTMATTER = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/;

const str = (v: unknown): string => (v === null || v === undefined ? '' : String(v).trim());
const strList = (v: unknown): string[] => (Array.isArray(v) ? v.map(str).filter(Boolean) : []);

/** YAML 날짜(문자열 또는 Date)를 YYYY-MM-DD로. 비어 있으면 null, 해석할 수 없으면 원래 문자열. */
export function normalizeDate(v: unknown): string | null {
  if (v === null || v === undefined || v === '') return null;
  // 날짜만 적은 값은 UTC 자정이라 어느 시간대로 봐도 같은 날, 시각이 있는 값은 프로젝트 시간대 날짜로
  if (v instanceof Date) return Number.isNaN(v.getTime()) ? 'invalid' : projectDate(v);
  const s = String(v).trim();
  const m = s.match(/^(\d{4}-\d{2}-\d{2})/);
  return m ? m[1] : s;
}

function toMedia(v: unknown): MediaEntry[] {
  if (!Array.isArray(v)) return [];
  return v
    .filter((m): m is Record<string, unknown> => !!m && typeof m === 'object')
    .map((m) => ({
      src: str(m.src),
      kind: str(m.kind),
      captured_at: normalizeDate(m.captured_at),
      captured_from: str(m.captured_from) || null,
      rights: str(m.rights) || null,
    }));
}

export function parseGuideSource(file: string, absPath: string, source: string): GuideDoc {
  const empty: GuideDoc = {
    file,
    absPath,
    parseError: null,
    data: {},
    body: source,
    bodyLine: 1,
    id: '',
    slug: '',
    category: '',
    level: '',
    status: '',
    title: '',
    summary: '',
    sourceUrls: [],
    sourceCheckedAt: null,
    contentUpdatedAt: null,
    testStatus: '',
    testByTool: {},
    evidence: [],
    related: [],
    prerequisites: [],
    media: [],
  };
  const m = (source.startsWith(BOM) ? source.slice(1) : source).match(FRONTMATTER);
  if (!m) return { ...empty, parseError: 'frontmatter(--- 로 감싼 머리말)가 없습니다.' };
  let data: unknown;
  try {
    data = parseYaml(m[1]);
  } catch (e) {
    return { ...empty, parseError: `frontmatter YAML 해석 실패: ${(e as Error).message.split('\n')[0]}` };
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return { ...empty, parseError: 'frontmatter가 키-값 형식이 아닙니다.' };
  const d = data as Record<string, unknown>;
  const body = (source.startsWith(BOM) ? source.slice(1) : source).slice(m[0].length);
  return {
    ...empty,
    data: d,
    body,
    bodyLine: m[0].split('\n').length,
    id: str(d.id),
    slug: str(d.slug),
    category: str(d.category),
    level: str(d.level),
    status: str(d.editorial_status),
    title: str(d.project_title),
    summary: str(d.summary),
    sourceUrls: strList(d.source_urls),
    sourceCheckedAt: normalizeDate(d.source_checked_at),
    contentUpdatedAt: normalizeDate(d.content_updated_at),
    testStatus: str(d.hands_on_test_status),
    testByTool:
      d.hands_on_by_tool && typeof d.hands_on_by_tool === 'object' && !Array.isArray(d.hands_on_by_tool)
        ? Object.fromEntries(Object.entries(d.hands_on_by_tool as Record<string, unknown>).map(([k, v]) => [k, str(v)]))
        : {},
    evidence: strList(d.hands_on_test_evidence),
    related: strList(d.related_guides),
    prerequisites: strList(d.prerequisites),
    media: toMedia(d.media),
  };
}

/** 검토 이상 상태: 출처·확인일·증거 규칙을 '오류'로 적용한다. 그 밖(planned·draft)은 '경고'. */
export const REVIEW_OR_LATER = new Set(['in_review', 'approved', 'published']);
export const isReviewOrLater = (status: string) => REVIEW_OR_LATER.has(status);

/** 본문 위치(0부터 센 문자 위치)를 파일 줄 번호로 */
export function lineOf(doc: GuideDoc, index: number): number {
  return doc.bodyLine + doc.body.slice(0, index).split('\n').length - 1;
}
