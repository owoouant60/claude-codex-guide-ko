// 가이드 콘텐츠 스키마. 필드 정의의 기준은 docs/CONTENT_STANDARD.md 이다.
// 상태별 필수 조건을 여기서 강제해, 조건을 어긴 문서는 빌드 자체가 실패하게 한다.
import { dirname, isAbsolute, join, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import {
  CATEGORIES,
  CATEGORY_KEYS,
  EDITORIAL,
  LEVEL_KEYS,
  OS_KEYS,
  SUPPORT_KEYS,
  TEST_STATUS_KEYS,
  TOOL_KEYS,
} from './lib/taxonomy';
import { glossarySchema } from './lib/glossary';
import { IMAGE_KIND_KEYS } from './lib/pipeline/imageKind';

// POC·테스트용 픽스처를 별도 폴더에서 읽을 수 있게 한다(실제 콘텐츠와 섞지 않음).
// Windows 절대 경로(C:\…)를 그대로 넘기면 glob 로더가 URL로 해석하다 실패하므로('The URL must be of scheme file',
// 콘텐츠 담당 요청 §6-3) 절대 경로는 file:// URL로 바꿔 넘긴다.
const GUIDES_DIR_RAW = process.env.GUIDES_DIR || './src/content/guides';
const asLoaderBase = (raw: string) => (isAbsolute(raw) ? pathToFileURL(raw.endsWith(sep) ? raw : raw + sep).href : raw);
const GUIDES_DIR = asLoaderBase(GUIDES_DIR_RAW);
// 용어 사전(2026-11-29): GLOSSARY_DIR, 없으면 가이드 폴더 옆의 glossary(시험 픽스처 tests/fixtures/guides → tests/fixtures/glossary)
const GLOSSARY_DIR = asLoaderBase(process.env.GLOSSARY_DIR || (process.env.GUIDES_DIR ? join(dirname(GUIDES_DIR_RAW), 'glossary') : './src/content/glossary'));

const nullableDate = z.preprocess(
  (v) => (v === null || v === undefined || v === '' ? null : v instanceof Date ? v : new Date(String(v))),
  z.date().nullable(),
);

const PLACEHOLDER_HOST = /(^|\.)example\.(com|org|net|invalid)$|\.invalid$|^localhost$/i;

const changelogEntry = z.object({
  date: z.preprocess((v) => (v instanceof Date ? v : new Date(String(v))), z.date()),
  summary: z.string().min(1),
});

export const guideSchema = z
  .object({
    id: z.string().regex(/^(SW|AU|DA|AI|EN|IN|AD|CR)-\d{3}$/),
    slug: z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/),
    category: z.enum(CATEGORY_KEYS),
    level: z.enum(LEVEL_KEYS),
    project_title: z.string().min(2),
    summary: z.string().min(10),
    tools: z.array(z.enum(TOOL_KEYS)).min(1),
    tool_support: z.partialRecord(z.enum(TOOL_KEYS), z.enum(SUPPORT_KEYS)),
    supported_os: z.array(z.enum(OS_KEYS)).min(1),
    prerequisites: z.array(z.string()).default([]),
    duration_estimate: z.string().nullable().default(null),
    paid_requirements: z.boolean(),
    external_dependencies: z.array(z.string()).default([]),
    applicability: z.string().min(1),
    // https만 허용(javascript: 등 위험 스킴 차단)
    source_urls: z.array(z.url({ protocol: /^https$/ })).default([]),
    source_checked_at: nullableDate.default(null),
    content_updated_at: nullableDate.default(null),
    hands_on_test_status: z.enum(TEST_STATUS_KEYS),
    hands_on_test_evidence: z.array(z.string()).default([]),
    editorial_status: z.enum(EDITORIAL),
    approved_by: z.string().nullable().default(null),
    approved_at: nullableDate.default(null),
    changelog: z.array(changelogEntry).default([]),
    license_notes: z.array(z.string()).default([]),
    related_guides: z.array(z.string()).default([]),
    // 확장 필드(ADR-001 §5-2): 화면에 '관련 용어'로 보이고 검색에도 쓰이는 동의어·영문 표기
    search_aliases: z.array(z.string()).default([]),
    // 확장 필드(STEP 04, 2026-11-25 추가): 본문 이미지의 종류와 캡처 기록. 스크린샷은 캡처 시점·대상·사용 권한을 남긴다
    // (CONTENT_STANDARD '실제 스크린샷은 캡처 경로·제작 시점·권한을 확인'). 필수 여부는 scripts/check-content.mjs가 상태별로 검사한다.
    media: z
      .array(
        z.object({
          src: z.string().min(1),
          kind: z.enum(IMAGE_KIND_KEYS),
          captured_at: nullableDate.default(null),
          captured_from: z.string().nullable().default(null),
          rights: z.string().nullable().default(null),
        }),
      )
      .default([]),
    // 확장 필드(2026-11-25 추가, 선택): 도구별 실습 상태. hands_on_test_status는 '공통 실습' 결과이고,
    // Claude Code·Codex 절차를 각각 실행한 결과는 여기에 적는다. 없으면 화면은 '공통 실습' 기준임을 밝힌다(src/lib/handsOn.ts).
    hands_on_by_tool: z
      .object({
        common: z.enum(TEST_STATUS_KEYS).optional(),
        'claude-code': z.enum(TEST_STATUS_KEYS).optional(),
        codex: z.enum(TEST_STATUS_KEYS).optional(),
      })
      .strict()
      .optional(),
  })
  .superRefine((d, ctx) => {
    const issue = (path: string, message: string) => ctx.addIssue({ code: 'custom', path: [path], message });

    const cat = CATEGORIES.find((c) => c.key === d.category);
    if (cat && !d.id.startsWith(cat.prefix + '-')) issue('id', `분야(${d.category})와 ID 접두어(${d.id})가 맞지 않습니다.`);

    for (const t of d.tools) if (!d.tool_support[t]) issue('tool_support', `${t}의 지원 상태가 없습니다.`);

    for (const u of d.source_urls) {
      try {
        if (PLACEHOLDER_HOST.test(new URL(u).hostname)) issue('source_urls', `예시·로컬 URL은 출처로 쓸 수 없습니다: ${u}`);
      } catch {
        issue('source_urls', `잘못된 URL: ${u}`);
      }
    }

    if ((d.hands_on_test_status === 'passed' || d.hands_on_test_status === 'failed') && d.hands_on_test_evidence.length === 0) {
      issue('hands_on_test_evidence', `실습 상태가 ${d.hands_on_test_status}이면 증거가 1개 이상 필요합니다.`);
    }
    if (d.hands_on_by_tool) {
      for (const [k, v] of Object.entries(d.hands_on_by_tool)) {
        if (k !== 'common' && !d.tools.includes(k as (typeof d.tools)[number])) issue('hands_on_by_tool', `tools에 없는 도구의 실습 상태입니다: ${k}`);
        if ((v === 'passed' || v === 'failed') && d.hands_on_test_evidence.length === 0)
          issue('hands_on_test_evidence', `hands_on_by_tool.${k}가 ${v}이면 증거가 1개 이상 필요합니다.`);
      }
    }

    if (d.editorial_status === 'approved' || d.editorial_status === 'published') {
      if (d.source_urls.length === 0) issue('source_urls', '승인·공개 문서는 출처가 1개 이상 필요합니다.');
      if (!d.source_checked_at) issue('source_checked_at', '승인·공개 문서는 출처 확인일이 필요합니다.');
      if (!d.content_updated_at) issue('content_updated_at', '승인·공개 문서는 내용 갱신일이 필요합니다.');
      if (!d.approved_by) issue('approved_by', '승인·공개 문서는 승인자가 필요합니다.');
      if (!d.approved_at) issue('approved_at', '승인·공개 문서는 승인일이 필요합니다.');
    }
    if (d.editorial_status === 'published' && d.changelog.length === 0) {
      issue('changelog', '공개 문서는 변경 이력이 1개 이상 필요합니다.');
    }
  });

export type GuideData = z.infer<typeof guideSchema>;

const guides = defineCollection({
  loader: glob({ base: GUIDES_DIR, pattern: '**/*.{md,mdx}' }),
  schema: guideSchema,
});

// 용어 사전(비전공자 지원): src/content/glossary/<id>.md, 형식은 src/lib/glossary.ts·docs/CONTENT_STANDARD.md 부록 A
const glossary = defineCollection({
  loader: glob({ base: GLOSSARY_DIR, pattern: '**/*.md' }),
  schema: glossarySchema,
});

export const collections = { guides, glossary };
