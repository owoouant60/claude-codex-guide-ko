// 용어 사전 표기 찾기(비전공자 지원 ③④): 가이드 본문의 첫 등장 자동 설명(glossaryPlugin)과 선행 지식 연결이 같은 규칙을 쓴다.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행할 수 있다 — 지울 수 있는 TS 문법만 쓰고 다른 모듈을 가져오지 않는다.
//
// 일치 규칙(docs/CONTENT_STANDARD.md 부록 A, 용어 사전 검토 docs/reviews/2026-11-29-glossary-01.md §5의 조건 4개):
//  1. 한글로 시작하는 표기는 어절 첫머리에서만(앞에 한글·영문·숫자가 없을 때 — '로그'가 '프로그램', '머지'가 '나머지' 속에서 안 잡힘).
//     한글로 끝나는 표기는 그 뒤 어절의 나머지가 조사(서술격 '이다' 꼴 일부 포함)나 '하다'꼴일 때만(복수 '들' 허용)
//     — '로그를'·'커밋했다'는 잡고 '로그인'·'포트폴리오'·'서브모듈'은 안 잡음.
//  2. 가장 긴 일치를 먼저: 같은 자리에서는 긴 표기가 먼저 잡히고('파워셸' > '셸', '원격 저장소' > '저장소'),
//     잡힌 긴 표기가 이미 쓴 용어여도 그 안의 짧은 표기를 따로 잡지 않는다(그 표기 끝에서 계속).
//  3. 대소문자를 구별한다(PATH·CLI·DB는 대문자 그대로만 — 'path'·'os.path'에 안 걸림). 겹침 검사용 normTerm(대소문자 무시)과 따로 둔다.
//     영문·숫자로 시작/끝나는 표기는 낱말 경계로만('env'가 'environment', 'agent'가 'User-Agent' 속에서 안 잡힘 — 하이픈도 낱말의 일부). 표기 안의 공백 개수는 무시.
//  4. 항목의 exclude(그 표기를 품은 다른 말 — '로그 할인'·'훅의 법칙'·'큰 글자 예외')는 통째로 건너뛴다.

export interface GlossaryTerm {
  id: string;
  term: string;
  aliases: string[];
  plain: string;
  /** 이 항목으로 잡지 않을, 표기를 품은 다른 말(예: '로그' 항목의 '로그 할인') */
  exclude?: string[];
}

export interface TermMatch {
  index: number;
  length: number;
  text: string;
  term: GlossaryTerm;
}

const LATIN = /[A-Za-z0-9_]/;
const HANGUL = /[가-힣]/;
const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** 조사(격·보조·접속, 서술격 '이다' 꼴 일부). '인'·'인데'처럼 다른 낱말이 되기 쉬운 꼴은 넣지 않는다('로그인') */
const JOSA = [
  '이', '가', '은', '는', '을', '를', '의', '에', '에서', '에게', '에게서', '께', '께서', '한테', '한테서',
  '로', '으로', '와', '과', '도', '만', '까지', '부터', '처럼', '보다', '마다', '조차', '마저', '라도', '이라도',
  '나', '이나', '든지', '이든지', '랑', '이랑', '하고', '며', '이며', '고', '이고', '라는', '이라는', '란', '이란',
  '라고', '이라고', '로서', '으로서', '로써', '으로써', '만큼', '뿐', '밖에', '대로', '같이',
  '이다', '다', '입니다', '이에요', '예요', '이었다', '였다', '이었습니다', '였습니다', '이지만', '지만',
  '이라서', '라서', '이면', '면', '이라면', '라면', '이므로', '므로', '이죠', '죠', '이야', '야', '이요', '요',
];
/** '하다'꼴(커밋하다·병합한·테스트해서 …) */
const HADA = [
  '하다', '한다', '합니다', '하고', '하는', '한', '할', '함', '해', '해서', '해야', '해도', '해요', '했다', '했고', '했던', '했을',
  '했습니다', '했는지', '했으면', '하면', '하면서', '하며', '하여', '하지', '하지만', '하기', '하게', '하도록', '하려면', '하려고',
  '하니', '하니까', '하던', '하는지', '할지', '할수록', '합시다', '하자', '하세요', '하십시오', '하므로',
];
/** 조사 뒤에 한 번 더 붙는 조사('에서는'·'로만'·'하기를') */
const JOSA2 = ['는', '은', '도', '만', '의', '을', '를', '이', '가', '에', '로', '으로', '요', '부터', '까지', '처럼', '보다', '와', '과'];
const alt = (xs: string[]) => [...new Set(xs)].sort((a, b) => b.length - a.length).join('|');
/** 한글로 끝나는 표기 뒤: 어절의 나머지가 (들)(조사·하다꼴(+조사))뿐이어야 한다 */
const HANGUL_TAIL = `(?=(?:들)?(?:(?:${alt([...HADA, ...JOSA])})(?:${alt(JOSA2)})?)?(?![가-힣]))`;

/** 표기 하나의 정규식 조각(어절·낱말 경계 규칙 포함). exclude는 뒤를 보지 않는다(그 말에 무엇이 붙어도 건너뜀) */
export function formPattern(form: string, { exclude = false } = {}): string {
  const f = form.normalize('NFC').trim();
  const body = f
    .split(/\s+/)
    .map(escapeRe)
    .join('\\s+');
  const first = f[0] ?? '';
  const last = f[f.length - 1] ?? '';
  // 영문 낱말 경계에는 하이픈도 낱말의 일부로 본다('User-Agent'의 agent, 'merge-tree'의 merge, 'JSON-RPC'의 JSON을 따로 잡지 않음)
  const before = LATIN.test(first) ? '(?<![A-Za-z0-9_-])' : HANGUL.test(first) ? '(?<![가-힣A-Za-z0-9_])' : '';
  const after = exclude ? '' : LATIN.test(last) ? '(?![A-Za-z0-9_-])' : HANGUL.test(last) ? HANGUL_TAIL : '';
  return `${before}${body}${after}`;
}

export interface Matcher {
  /** text(NFC로 맞춰 봄)의 from 위치부터 skip(id)가 아닌 첫 표기. 없으면 null. index는 NFC로 맞춘 글자 기준(앞 글자도 경계 판정에 씀) */
  find(text: string, skip?: (id: string) => boolean, from?: number): TermMatch | null;
}

export function buildMatcher(terms: GlossaryTerm[]): Matcher {
  // t가 null인 형태 = 뺄 낱말(exclude). 같은 자리에서는 더 긴 형태가 먼저 잡혀 통째로 건너뛴다
  const forms = terms
    .flatMap((t) => [
      ...[t.term, ...t.aliases].map((s) => ({ s: s.normalize('NFC').trim(), t: t as GlossaryTerm | null })),
      ...(t.exclude ?? []).map((s) => ({ s: s.normalize('NFC').trim(), t: null })),
    ])
    .filter((f) => f.s.length > 0)
    .sort((a, b) => b.s.length - a.s.length);
  if (!forms.some((f) => f.t)) return { find: () => null };
  // 대소문자 구별(i 없음, 조건 3)
  const re = new RegExp(forms.map((f) => `(${formPattern(f.s, { exclude: !f.t })})`).join('|'), 'gu');
  return {
    find(text, skip = () => false, from = 0) {
      const src = text.normalize('NFC');
      re.lastIndex = from;
      for (let m = re.exec(src); m; m = re.exec(src)) {
        if (m[0].length === 0) {
          re.lastIndex++;
          continue;
        }
        const g = m.findIndex((v, i) => i > 0 && v !== undefined);
        const t = forms[g - 1].t;
        // 뺄 낱말이거나 이미 쓴 용어: 그 표기 끝에서 계속(안의 짧은 표기를 따로 잡지 않음, 조건 2)
        if (t && !skip(t.id)) return { index: m.index, length: m[0].length, text: m[0], term: t };
      }
      return null;
    },
  };
}

export interface PrereqLink {
  text: string;
  /** 연결할 곳(없으면 글자 그대로) */
  href: string | null;
  /** 용어 사전과 맞으면 쉬운 설명 */
  plain: string | null;
  kind: 'glossary' | 'guide' | null;
}

const norm = (s: string) => s.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();

const GUIDE_ID = /(?<![A-Za-z0-9])(?:SW|AU|DA|AI|EN|IN|AD|CR)-\d{3}(?![0-9])/g;

/** 글에 적힌 가이드 ID(SW-001 꼴) — 선행 지식 연결과 '전제' 맞춤 검사가 쓴다 */
export const guideIdsIn = (text: string): string[] => text.match(GUIDE_ID) ?? [];

/**
 * 선행 지식 한 줄을 용어 사전 또는 가이드로 잇는다(원문 문자열은 그대로 보여 주고 링크만 붙임).
 * 표기 규칙은 docs/CONTENT_STANDARD.md '쉬운 말 쓰기' 3 — 용어는 사전 이름 그대로, 가이드는 '제목(ID, …)'.
 * 1) 괄호 등에 적힌 가이드 ID가 공개된 가이드면 그 가이드 2) 가이드 제목과 같거나 그 제목을 품으면 그 가이드
 * 3) 용어 사전 표기가 들어 있으면 그 항목(가장 긴 표기) 4) 없으면 글자 그대로.
 */
export function linkPrerequisite(text: string, matcher: Matcher, guides: { id: string; slug: string; title: string }[]): PrereqLink {
  const n = norm(text);
  const ids = guideIdsIn(text);
  const g = guides.find((x) => ids.includes(x.id)) ?? guides.find((x) => x.title && (norm(x.title) === n || n.includes(norm(x.title))));
  if (g) return { text, href: `/guides/${g.slug}/`, plain: null, kind: 'guide' };
  const m = matcher.find(text);
  if (m) return { text, href: `/glossary/#${m.term.id}`, plain: m.term.plain, kind: 'glossary' };
  return { text, href: null, plain: null, kind: null };
}
