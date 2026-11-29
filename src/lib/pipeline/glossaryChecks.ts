// 용어 사전 검사(비전공자 지원 ⑤, 2026-11-29) — `npm run check:content`가 가이드 검사와 함께 돌린다. 오류는 빌드를 멈춘다.
// 항목 하나의 형식(필수·길이·형식)은 스키마(src/lib/glossary.ts)와 같은 규칙으로, 항목 사이 규칙(표기 중복, 관련 가이드 실재)은 여기서만 본다.
// 기준: docs/CONTENT_STANDARD.md 부록 A.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { glossarySchema, normTerm } from '../glossary.ts';
import type { GlossaryFile } from './glossaryLoad.ts';
import type { Issue } from './issues.ts';

const HINT = 'docs/CONTENT_STANDARD.md 부록 A(용어 사전 항목 형식)를 보세요.';
const FIELD: Record<string, string> = {
  id: 'id',
  term: '대표 표기(term)',
  aliases: '다른 표기(aliases)',
  exclude: '뺄 낱말(exclude)',
  plain: '쉬운 설명(plain)',
  example: '예(example)',
  category: '분야(category)',
  related_guides: '관련 가이드(related_guides)',
  sources: '출처(sources)',
  updated_at: '고친 날(updated_at)',
};

type ZodIssueLike = { code: string; path: PropertyKey[]; message: string; minimum?: unknown; maximum?: unknown; origin?: string };

const valueAt = (data: unknown, path: PropertyKey[]): unknown =>
  path.reduce<unknown>((v, k) => (v && typeof v === 'object' ? (v as Record<PropertyKey, unknown>)[k] : undefined), data);

/** 스키마 오류를 사람이 읽는 말로 */
function describeIssue(i: ZodIssueLike, data: unknown): string {
  const field = FIELD[String(i.path[0])] ?? String(i.path[0] ?? '항목');
  const where = i.path.length > 1 ? `${field} ${i.path.slice(1).map((k) => (typeof k === 'number' ? `${k + 1}번째` : String(k))).join(' ')}` : field;
  const v = valueAt(data, i.path);
  if (v === undefined && i.code === 'invalid_type') return `${where}: 꼭 있어야 합니다.`;
  if (i.origin === 'string' && typeof v === 'string') {
    const len = v.trim().length;
    if (i.code === 'too_big') return `${where}: ${String(i.maximum)}자까지입니다(지금 ${len}자).`;
    if (i.code === 'too_small') return len === 0 ? `${where}: 비어 있습니다.` : `${where}: ${String(i.minimum)}자 이상이어야 합니다(지금 ${len}자).`;
  }
  if (i.origin === 'array' && i.code === 'too_big') return `${where}: ${String(i.maximum)}개까지입니다.`;
  return `${where}: ${i.message}`;
}

export interface GlossaryCheckOptions {
  /** 가이드 폴더에 실제로 있는 가이드 ID */
  guideIds: Set<string>;
}

export function checkGlossary(files: GlossaryFile[], opts: GlossaryCheckOptions): Issue[] {
  const issues: Issue[] = [];
  const ids = new Map<string, string>();
  const surfaces = new Map<string, { file: string; id: string; form: string }>();
  const excludes: { file: string; id: string; form: string }[] = [];
  for (const f of files) {
    const err = (rule: string, message: string, hint = HINT) => issues.push({ level: 'error', rule, message, file: f.file, id: f.name, hint });
    if (!f.data) {
      err('glossary-frontmatter', f.parseError ?? 'frontmatter를 읽지 못했습니다.');
      continue;
    }
    const r = glossarySchema.safeParse(f.data);
    if (!r.success) {
      for (const i of r.error.issues) err('glossary-schema', describeIssue(i as ZodIssueLike, f.data));
      continue;
    }
    const d = r.data;
    if (d.id !== f.name) err('glossary-id-filename', `id(${d.id})가 파일 이름(${f.name}.md)과 다릅니다.`, `파일 이름을 ${d.id}.md로 바꾸거나 id를 ${f.name}로 맞추세요. id는 화면 앵커(/glossary/#id)라 한번 정하면 바꾸지 않습니다.`);
    const dupId = ids.get(d.id);
    if (dupId) err('glossary-duplicate-id', `id ${d.id}가 ${dupId}에도 있습니다.`);
    else ids.set(d.id, f.file);
    // 항목 사이 표기 중복(대표 표기·다른 표기 모두, 대소문자·공백 무시): 본문 자동 설명이 어느 항목인지 정할 수 없게 된다
    for (const form of [d.term, ...d.aliases]) {
      const k = normTerm(form);
      const prev = surfaces.get(k);
      if (prev && prev.id !== d.id) err('glossary-duplicate-term', `표기 '${form}'가 다른 항목 ${prev.id}(${prev.file})의 '${prev.form}'와 겹칩니다.`, '같은 뜻이면 한 항목으로 합치고, 뜻이 다르면 표기를 구별되게 바꾸세요.');
      else if (!prev) surfaces.set(k, { file: f.file, id: d.id, form });
    }
    for (const form of d.exclude) excludes.push({ file: f.file, id: d.id, form });
    for (const g of d.related_guides) {
      if (!opts.guideIds.has(g)) err('glossary-related-missing', `관련 가이드 ${g}가 가이드 폴더에 없습니다.`, '실제 있는 가이드 ID만 적으세요(아직 쓰지 않은 가이드는 쓴 뒤에 더함).');
    }
  }
  // 뺄 낱말(exclude)이 다른 항목의 표기면 그 항목이 본문에서 영영 잡히지 않는다
  for (const x of excludes) {
    const other = surfaces.get(normTerm(x.form));
    if (other && other.id !== x.id)
      issues.push({ level: 'error', rule: 'glossary-exclude-conflict', message: `뺄 낱말 '${x.form}'가 다른 항목 ${other.id}(${other.file})의 표기입니다.`, file: x.file, id: x.id, hint: `exclude에서 '${x.form}'를 지우세요 — 더 긴 표기가 먼저 잡히므로 ${other.id} 항목이 있으면 따로 뺄 필요가 없습니다.` });
  }
  return issues;
}
