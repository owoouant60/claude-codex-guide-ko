// 용어 사전 항목 형식(비전공자 지원, 사용자 결정 2026-11-29 '그렇게 진행'). 정의의 기준은 docs/CONTENT_STANDARD.md 부록 A.
// 콘텐츠 컬렉션 src/content/glossary/<id>.md 의 frontmatter. 본문은 선택(더 읽을 설명).
// content.config.ts가 이 스키마로 컬렉션을 만들고, 단위 시험·검사 스크립트가 같은 규칙을 쓴다(Astro 가상 모듈을 가져오지 않음).
import { z } from 'astro/zod';
import { CATEGORY_KEYS } from './taxonomy';

/** 항목 길이 상한 — 화면 팝오버·목록에 맞춘 값(쉬운 설명은 1~3문장) */
export const GLOSSARY_LIMITS = {
  term: 40,
  alias: 60,
  aliases: 10,
  plainMin: 10,
  plain: 250,
  example: 150,
} as const;

/** 분야: 가이드 8개 분야 또는 공통(여러 분야에 두루 쓰는 말) */
export const GLOSSARY_CATEGORIES = ['common', ...CATEGORY_KEYS] as const;

const nonEmpty = (max: number) => z.string().trim().min(1).max(max);

export const glossarySchema = z
  .object({
    /** 파일 이름과 같은 영문 소문자·하이픈 — 화면의 고정 앵커(/glossary/#id) */
    id: z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, '영문 소문자·숫자·하이픈만(예: environment-variable)'),
    /** 대표 표기(화면 제목, 가나다 정렬 기준) — 예: '환경 변수' */
    term: nonEmpty(GLOSSARY_LIMITS.term),
    /** 본문에서 같은 뜻으로 찾을 다른 표기(원어·약어) — 예: ['environment variable', 'env'] */
    aliases: z.array(nonEmpty(GLOSSARY_LIMITS.alias)).max(GLOSSARY_LIMITS.aliases).default([]),
    /** 비전공자용 쉬운 설명 1~3문장(필수) — 가이드 본문의 첫 등장 팝오버에 그대로 보인다 */
    plain: z.string().trim().min(GLOSSARY_LIMITS.plainMin).max(GLOSSARY_LIMITS.plain),
    /** 한 줄 예(선택) */
    example: z.string().trim().max(GLOSSARY_LIMITS.example).nullable().default(null),
    /** 용어 사전 화면의 분야 묶음(선택, 기본 공통) */
    category: z.enum(GLOSSARY_CATEGORIES).default('common'),
    /** 함께 읽을 가이드 ID(선택) — 실제 있는 ID인지는 check:content가 확인 */
    related_guides: z.array(z.string().regex(/^(SW|AU|DA|AI|EN|IN|AD|CR)-\d{3}$/)).default([]),
    /** 정확한 정의가 필요한 기술 용어만(선택) — https만 */
    sources: z.array(z.url({ protocol: /^https$/ })).default([]),
    /** 마지막으로 고친 날 */
    updated_at: z.preprocess((v) => (v instanceof Date ? v : new Date(String(v))), z.date()),
  })
  .superRefine((d, ctx) => {
    // 한 항목 안에서 대표 표기·다른 표기가 겹치면 안 된다(대소문자·공백 무시). 항목 사이 겹침은 check:content가 본다
    const seen = new Set([normTerm(d.term)]);
    for (const a of d.aliases) {
      const k = normTerm(a);
      if (seen.has(k)) ctx.addIssue({ code: 'custom', path: ['aliases'], message: `같은 표기가 두 번 있습니다: ${a}` });
      seen.add(k);
    }
  });

export type GlossaryData = z.infer<typeof glossarySchema>;

/** 표기 비교 키: 대소문자·연속 공백 무시 */
export const normTerm = (s: string) => s.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();
