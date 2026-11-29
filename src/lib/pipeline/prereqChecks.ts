// 선행 지식과 본문 '전제'의 맞춤 검사(콘텐츠 개발 요청 10, 2026-11-29) — `npm run check:content`가 돌린다. 경고만(빌드를 막지 않음).
// frontmatter `prerequisites`의 항목마다 그 항목에 든 '가이드 ID'와 '용어 사전 표기'(괄호 앞 핵심어에서 찾음)를 뽑아,
// 30초 요약의 `- **전제:**` 줄에 그중 하나라도 나오는지만 본다(약한 규칙). 둘 다 없는 항목('웹 브라우저' 등)은 보지 않는다.
// 풀어 쓴 문장('Git 기본' ↔ 'Git으로 커밋해 본 적')은 핵심어 'Git'이 있으면 통과 — 문자열 전체를 비교하지 않는다.
// 화면의 '이 글이 어렵다면' 상자와 '선행 지식' 칸은 prerequisites를 그대로 보여 주므로 여기서 세지 않는다(세면 늘 통과).
// 기준: docs/CONTENT_STANDARD.md '쉬운 말 쓰기' 3·4.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { buildMatcher, guideIdsIn, type GlossaryTerm, type Matcher } from '../glossaryMatch.ts';
import { lineOf, type GuideDoc } from './guideDoc.ts';
import type { Issue } from './issues.ts';

const FENCE = /^[ \t]*(?:```|~~~)/;
/** `- **전제:**`, `- **전제**:`, `* **전제:**` */
const PREMISE = /^([ \t]*)[-*+][ \t]+\*\*전제[ \t]*:?[ \t]*\*\*[ \t]*:?/;
const LIST_ITEM = /^([ \t]*)(?:[-*+]|\d+[.)])[ \t]/;
/** 승인 뒤 상태: 내용 판(해시)이 승인 기록과 묶여 있어 본문을 고치면 다시 승인받아야 한다 */
const APPROVED = new Set(['approved', 'published']);

export interface Premise {
  /** '전제' 항목의 글(이어지는 줄·하위 항목 포함, 앞의 '- **전제:**'는 뺌) */
  text: string;
  /** 본문에서 그 줄이 시작하는 위치(0부터) */
  index: number;
}

/** 본문에서 첫 '전제' 목록 항목(코드 블록 안은 건너뜀). 없으면 null */
export function findPremise(body: string): Premise | null {
  const lines = body.split('\n');
  let inFence = false;
  let pos = 0;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].replace(/\r$/, '');
    const m = !inFence && line.match(PREMISE);
    if (FENCE.test(line)) inFence = !inFence;
    else if (m) {
      const indent = m[1].length;
      const parts = [line.slice(m[0].length)];
      for (let j = i + 1; j < lines.length; j++) {
        const l = lines[j].replace(/\r$/, '');
        const item = l.match(LIST_ITEM);
        if (!l.trim() || /^[ \t]*#{1,6}[ \t]/.test(l) || FENCE.test(l) || (item && item[1].length <= indent)) break;
        parts.push(l.trim());
      }
      return { text: parts.join(' ').trim(), index: pos };
    }
    pos += lines[i].length + 1;
  }
  return null;
}

const norm = (s: string) => s.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();
const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

interface Anchor {
  label: string;
  present: (premise: string) => boolean;
}

export interface PrereqCheckOptions {
  /** 용어 사전 표기(glossaryTerms). 비어 있으면 가이드 ID만 본다 */
  terms: GlossaryTerm[];
}

export function checkPrerequisites(docs: GuideDoc[], opts: PrereqCheckOptions): Issue[] {
  const issues: Issue[] = [];
  const matcher = buildMatcher(opts.terms);
  const single = new Map<string, Matcher>();
  const termMatcher = (t: GlossaryTerm) => single.get(t.id) ?? single.set(t.id, buildMatcher([t])).get(t.id)!;
  const guides = docs.filter((d) => !d.parseError && d.id).map((d) => ({ id: d.id, slug: d.slug, title: d.title }));

  const guideAnchor = (id: string): Anchor => {
    const g = guides.find((x) => x.id === id);
    const idRe = new RegExp(`(?<![A-Za-z0-9])${escapeRe(id)}(?![0-9])`);
    return {
      label: id,
      // ID 그대로, 그 가이드 제목, 또는 그 가이드로 가는 링크
      present: (p) => idRe.test(p) || (!!g?.title && norm(p).includes(norm(g.title))) || (!!g?.slug && p.includes(`/guides/${g.slug}/`)),
    };
  };

  /** 항목 하나에서 '전제'에 나와야 할 표기 후보(하나라도 나오면 통과) */
  const anchorsOf = (item: string, self: string): Anchor[] => {
    const ids = new Set(guideIdsIn(item));
    // ID 없이 가이드 제목을 그대로 쓴 항목(선행 지식 연결과 같은 규칙)
    for (const g of guides) if (g.id !== self && g.title && norm(item).includes(norm(g.title))) ids.add(g.id);
    const anchors = [...ids].filter((id) => id !== self).map(guideAnchor);
    // 용어 사전 표기는 괄호 앞 핵심어에서만('Python(함수·dict·예외)' → Python). 가장 긴 일치 규칙 그대로
    const core = item.split(/[(（]/)[0];
    const seen = new Set<string>();
    for (let m = matcher.find(core); m; m = matcher.find(core, undefined, m.index + m.length)) {
      if (seen.has(m.term.id)) continue;
      seen.add(m.term.id);
      const t = m.term;
      // '전제'에서는 그 항목 하나만으로 찾는다('HTTP 상태 코드'라고 썼어도 'HTTP'는 나온 것으로 봄)
      anchors.push({ label: t.term, present: (p) => termMatcher(t).find(p) !== null });
    }
    return anchors;
  };

  for (const d of docs) {
    if (d.parseError || d.prerequisites.length === 0) continue;
    const premise = findPremise(d.body);
    if (!premise) {
      issues.push({
        level: 'warning',
        rule: 'premise-missing',
        message: `선행 지식(prerequisites)이 ${d.prerequisites.length}개 있는데 30초 요약에 '- **전제:**' 줄이 없습니다.`,
        file: d.file,
        id: d.id || undefined,
        hint: "30초 요약에 '- **전제:**' 줄을 두고 선행 지식을 적으세요(docs/CONTENT_STANDARD.md '개별 본문 목차' 1). 경고이며 빌드는 막지 않습니다.",
      });
      continue;
    }
    // 글마다 경고 한 건(빠진 항목을 모아서) — 빌드 출력이 길어지지 않게
    const missing = d.prerequisites.flatMap((item) => {
      const anchors = anchorsOf(item, d.id);
      return anchors.length === 0 || anchors.some((a) => a.present(premise.text)) ? [] : [`'${item}'(${anchors.map((a) => a.label).join('·')})`];
    });
    if (missing.length === 0) continue;
    const approved = APPROVED.has(d.status);
    issues.push({
      level: 'warning',
      rule: 'prereq-not-in-premise',
      message: `선행 지식 ${missing.length}개가 30초 요약 '전제'에 나오지 않습니다: ${missing.join(', ')}. 괄호 안은 찾아본 표기입니다.`,
      file: d.file,
      line: lineOf(d, premise.index),
      id: d.id || undefined,
      hint: approved
        ? "승인된 글이라 지금 고치면 내용 판이 바뀌어 다시 승인받아야 합니다 — 다음에 이 글을 고칠 때 '전제'에 함께 넣으세요. 경고이며 빌드는 막지 않습니다."
        : "'전제'에 그 표기를 넣거나(가이드는 제목과 ID), 선행 지식 표기를 용어 사전·가이드 제목에 맞추세요(CONTENT_STANDARD '쉬운 말 쓰기' 3). 경고이며 빌드는 막지 않습니다.",
    });
  }
  return issues;
}
