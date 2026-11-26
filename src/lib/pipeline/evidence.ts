// 실습 증거·참조 파일 점검(오프라인). 가이드가 가리키는 이미지·실습 파일·증거 로그가 실제로 있는지,
// 이미지가 '스크린샷'과 '모식도' 중 무엇인지 표시했는지, 스크린샷에 캡처 기록이 있는지 본다.
// 경로 규칙: ./ ../ 또는 상대 경로 → 가이드 파일 기준, / 로 시작 → public/ 기준(배포 경로),
//            증거(hands_on_test_evidence) 안의 그 밖의 경로 → 저장소 루트 기준.
import { dirname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { isReviewOrLater, lineOf, type GuideDoc } from './guideDoc.ts';
import { IMAGE_KINDS, imageKindOf } from './imageKind.ts';
import type { Issue, IssueLevel } from './issues.ts';
import { projectDate } from '../projectDate.ts';

export interface EvidenceEnv {
  repoRoot: string;
  /** 기본: <repoRoot>/public */
  publicDir?: string;
  exists: (absPath: string) => boolean;
  /** 기준일 YYYY-MM-DD (캡처일 미래 판정). 기본값: now의 프로젝트 시간대(Asia/Seoul) 날짜 */
  today?: string;
  /** 기준 시각(시험용). 기본값: 지금 */
  now?: Date;
  /**
   * 주어진 절대 경로 중 Git이 무시(.gitignore)하는 것. 있으면 '내 폴더에만 있고 커밋되지 않는' 참조 파일을 잡는다.
   * (2026-11-25 통합 시험: 픽스처 .log가 *.log 규칙에 걸려 작성자 폴더에서만 검사가 통과했음)
   */
  isIgnored?: (absPaths: string[]) => Set<string>;
}

export interface BodyRef {
  kind: 'image' | 'link' | 'import';
  target: string;
  alt: string;
  index: number;
}

/** 코드 블록·인라인 코드 안의 예시 문법은 검사하지 않도록 같은 길이의 공백으로 가린다(줄 번호 유지). */
export function maskCode(body: string): string {
  const blank = (s: string) => s.replace(/[^\n]/g, ' ');
  return body
    .replace(/^( {0,3})(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:\n {0,3}\2[^\n]*|$(?![\s\S]))/gm, blank)
    .replace(/(`+)[^`\n][^\n]*?\1/g, blank);
}

const MD_TARGET = String.raw`\(\s*(?:<([^>\n]+)>|([^)\s]+))(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)`;
const MD_IMAGE = new RegExp(String.raw`!\[([^\]\n]*)\]` + MD_TARGET, 'g');
const MD_LINK = new RegExp(String.raw`(?<!!)\[([^\]\n]*)\]` + MD_TARGET, 'g');
const attr = (tag: string, name: string) => tag.match(new RegExp(String.raw`\b${name}\s*=\s*(?:"([^"]*)"|'([^']*)'|\{\s*["']([^"']*)["']\s*\})`, 'i'));
const attrVal = (m: RegExpMatchArray | null) => (m ? (m[1] ?? m[2] ?? m[3] ?? '') : null);

export function extractRefs(body: string): BodyRef[] {
  const text = maskCode(body);
  const refs: BodyRef[] = [];
  for (const m of text.matchAll(MD_IMAGE)) refs.push({ kind: 'image', alt: m[1], target: (m[2] ?? m[3]).trim(), index: m.index ?? 0 });
  for (const m of text.matchAll(MD_LINK)) refs.push({ kind: 'link', alt: m[1], target: (m[2] ?? m[3]).trim(), index: m.index ?? 0 });
  for (const m of text.matchAll(/<img\b[^>]*>/gi)) {
    const src = attrVal(attr(m[0], 'src'));
    if (src) refs.push({ kind: 'image', alt: attrVal(attr(m[0], 'alt')) ?? '', target: src, index: m.index ?? 0 });
  }
  for (const m of text.matchAll(/<a\b[^>]*>/gi)) {
    const href = attrVal(attr(m[0], 'href'));
    if (href) refs.push({ kind: 'link', alt: '', target: href, index: m.index ?? 0 });
  }
  for (const m of text.matchAll(/^\s*import\s+[^'"\n]*?from\s+['"](\.{1,2}\/[^'"]+)['"]/gm))
    refs.push({ kind: 'import', alt: '', target: m[1], index: m.index ?? 0 });
  return refs.sort((a, b) => a.index - b.index);
}

export type TargetType = 'skip' | 'external' | 'guide' | 'site' | 'public-file' | 'relative';

export function classifyTarget(t: string): TargetType {
  if (!t || t.startsWith('#') || /^(mailto|tel|data):/i.test(t)) return 'skip';
  if (/^[a-z][a-z0-9+.-]*:/i.test(t) || t.startsWith('//')) return 'external';
  if (/^\/guides\/[^/?#]+/.test(t)) return 'guide';
  if (t.startsWith('/')) return /\.[a-z0-9]{1,8}(?:[?#]|$)/i.test(t) ? 'public-file' : 'site';
  return 'relative';
}

export const cleanPath = (t: string) => {
  const p = t.replace(/[?#].*$/, '');
  try {
    return decodeURIComponent(p);
  } catch {
    return p;
  }
};

/** 본문·media 경로 → 절대 경로(public 경로는 publicDir 기준, 나머지는 가이드 파일 옆). 콘텐츠 검사와 내용 판 해시(publish.ts)가 같은 규칙을 쓴다 */
export const resolveRefPath = (t: string, type: TargetType, guideDir: string, publicDir: string) =>
  type === 'public-file' ? join(publicDir, cleanPath(t)) : resolve(guideDir, cleanPath(t));

/** 실습 증거 문장의 경로 → 절대 경로('/'는 public, '.'은 가이드 옆, 나머지는 저장소 기준) */
export const resolveEvidencePath = (p: string, guideDir: string, publicDir: string, repoRoot: string) =>
  p.startsWith('/') ? join(publicDir, cleanPath(p)) : p.startsWith('.') ? resolve(guideDir, cleanPath(p)) : resolve(repoRoot, cleanPath(p));

/** 증거 문장에서 경로처럼 보이는 부분(슬래시가 하나 이상 있고 확장자로 끝남)과 URL을 뽑는다. */
export function evidenceTokens(entry: string): { urls: string[]; paths: string[] } {
  const urls = [...entry.matchAll(/https?:\/\/[^\s)'"<>]+/g)].map((m) => m[0].replace(/[.,;:]+$/, ''));
  const rest = entry.replace(/https?:\/\/[^\s)'"<>]+/g, ' ').replace(/\\/g, '/');
  const paths = [...rest.matchAll(/(?:\.{1,2}\/|\/)?(?:[\p{L}\p{N}_.-]+\/)+[\p{L}\p{N}_.-]+\.[A-Za-z0-9]{1,8}\b/gu)]
    .map((m) => m[0])
    // 'github.com/o/r/a.md'처럼 스킴 없는 주소는 로컬 경로가 아니다(확인 가능한 증거로도 세지 않음 → https://를 붙여 적게 한다)
    .filter((p) => !/^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}\//i.test(p));
  return { urls, paths };
}

export function checkEvidence(docs: GuideDoc[], env: EvidenceEnv): Issue[] {
  const repoRoot = resolve(env.repoRoot);
  const publicDir = resolve(env.publicDir ?? join(repoRoot, 'public'));
  const today = env.today ?? projectDate(env.now ?? new Date());
  const issues: Issue[] = [];
  const bySlug = new Map(docs.filter((d) => d.slug).map((d) => [d.slug, d]));
  const inside = (p: string) => {
    const r = relative(repoRoot, p);
    return r !== '' && !r.startsWith('..') && !isAbsolute(r);
  };
  const rel = (p: string) => relative(repoRoot, p).split(sep).join('/');
  /** 있는 것을 확인한 참조 파일(나중에 Git 무시 여부를 한 번에 확인) */
  const found: { abs: string; what: string; doc: GuideDoc; line?: number }[] = [];

  for (const d of docs) {
    if (d.parseError) continue;
    const add = (level: IssueLevel, rule: string, message: string, index?: number, hint?: string) =>
      issues.push({ level, rule, message, hint, file: d.file, id: d.id || undefined, line: index === undefined ? undefined : lineOf(d, index) });
    const review = isReviewOrLater(d.status);
    const lv: IssueLevel = review ? 'error' : 'warning';
    const guideDir = dirname(d.absPath);

    /** 본문·media 경로 → 절대 경로 (가이드 기준 또는 public 기준) */
    const resolveBodyPath = (t: string, type: TargetType) => resolveRefPath(t, type, guideDir, publicDir);

    const checkFile = (abs: string, what: string, index?: number) => {
      if (!inside(abs)) {
        add('error', 'ref-outside-repo', `${what}이(가) 저장소 밖을 가리킵니다: ${rel(abs)}`, index);
        return false;
      }
      if (!env.exists(abs)) {
        add('error', 'ref-missing-file', `${what} 파일이 없습니다: ${rel(abs)}`, index, '파일을 추가하거나 경로를 고치세요. 실제로 확보하지 못한 자료는 링크하지 않습니다.');
        return false;
      }
      found.push({ abs, what, doc: d, line: index === undefined ? undefined : lineOf(d, index) });
      return true;
    };

    // media(캡처 기록) 색인: 해석한 절대 경로 기준
    const mediaByPath = new Map<string, (typeof d.media)[number]>();
    for (const m of d.media) {
      if (!m.src) {
        add('error', 'media-invalid', 'media 항목에 src가 없습니다.');
        continue;
      }
      if (!(m.kind in IMAGE_KINDS)) add('error', 'media-invalid', `media.kind는 screenshot 또는 diagram이어야 합니다: ${m.src} (${m.kind || '없음'})`);
      const type = classifyTarget(m.src);
      if (type === 'external') continue;
      const abs = resolveBodyPath(m.src, type);
      checkFile(abs, `media(${m.src})`);
      mediaByPath.set(abs, m);
    }

    const usedMedia = new Set<string>();
    for (const r of extractRefs(d.body)) {
      const type = classifyTarget(r.target);
      if (type === 'skip' || type === 'site') continue;

      if (type === 'guide') {
        const slug = r.target.split('/')[2];
        const target = bySlug.get(slug);
        if (!target) add('error', 'guide-link-missing', `가이드 링크 대상이 없습니다: ${r.target}`, r.index, '대상 문서의 slug를 확인하세요.');
        else if (d.status === 'published' && target.status !== 'published')
          add('error', 'guide-link-unpublished', `공개 문서가 비공개(${target.status}) 문서로 링크합니다: ${r.target} → 배포 후 404`, r.index, '대상 문서가 공개될 때까지 링크를 빼거나 문장으로만 언급하세요.');
        continue;
      }

      let abs: string | null = null;
      if (type !== 'external') {
        abs = resolveBodyPath(r.target, type);
        const what = r.kind === 'image' ? '이미지' : r.kind === 'import' ? 'import 대상' : '링크 대상';
        checkFile(abs, what, r.index);
        if (type === 'public-file' && d.status !== 'published')
          add('warning', 'public-asset-before-publish', `public/ 파일은 문서 공개 여부와 상관없이 배포 산출물에 복사됩니다: ${r.target}`, r.index, '공개 전 자료는 가이드 옆(상대 경로)에 두세요.');
      }

      if (r.kind !== 'image') continue;
      const kind = imageKindOf(r.alt);
      const media = abs ? mediaByPath.get(abs) : undefined;
      if (abs && media) usedMedia.add(abs);
      if (!kind) {
        add(lv, 'image-kind-missing', `이미지 종류 표시가 없습니다(대체 텍스트: "${r.alt}").`, r.index, `대체 텍스트를 "${IMAGE_KINDS.screenshot.prefix}" 또는 "${IMAGE_KINDS.diagram.prefix}"로 시작하세요.`);
        continue;
      }
      if (media && media.kind && media.kind !== kind)
        add('error', 'media-kind-mismatch', `본문 표시(${kind})와 media 기록(${media.kind})이 다릅니다: ${r.target}`, r.index);
      if (kind === 'screenshot') {
        if (!media || !media.captured_at || !media.captured_from)
          add(lv, 'screenshot-needs-capture-record', `스크린샷의 캡처 기록(media.captured_at·captured_from)이 없습니다: ${r.target}`, r.index, 'frontmatter media에 { src, kind: screenshot, captured_at, captured_from, rights }를 적으세요.');
        else if (!media.rights) add('warning', 'screenshot-rights-missing', `스크린샷 사용 권한 메모(media.rights)가 없습니다: ${r.target}`, r.index);
        if (media?.captured_at && media.captured_at > today)
          add('error', 'date-in-future', `스크린샷 캡처일이 미래입니다: ${media.captured_at}`, r.index);
      }
    }
    for (const [abs, m] of mediaByPath) if (!usedMedia.has(abs)) add('warning', 'media-unused', `media에 적었지만 본문에서 쓰지 않는 이미지입니다: ${m.src}`);

    // 실습 증거
    let verifiable = 0;
    for (const e of d.evidence) {
      const { urls, paths } = evidenceTokens(e);
      verifiable += urls.filter((u) => u.startsWith('https://')).length;
      for (const p of paths) {
        const abs = resolveEvidencePath(p, guideDir, publicDir, repoRoot);
        if (checkFile(abs, `실습 증거(${p})`)) verifiable += 1;
      }
    }
    // 공통 실습 또는 도구별 실습(hands_on_by_tool) 중 하나라도 통과·실패면 확인 가능한 증거가 있어야 한다
    const decided = [d.testStatus, ...Object.values(d.testByTool)].find((s) => s === 'passed' || s === 'failed');
    if (decided && verifiable === 0)
      add(lv, 'evidence-not-verifiable', `실습 상태가 ${decided}인데 확인할 수 있는 증거(있는 파일 경로 또는 https URL)가 없습니다.`, undefined, '실행 로그·테스트 결과 파일을 저장소에 두고 hands_on_test_evidence에 경로를 적으세요.');
  }

  // 있지만 Git이 무시하는 참조 파일: 이 폴더에서만 통과하고, 커밋되지 않아 다른 checkout에서는 '파일 없음'이 된다
  if (env.isIgnored && found.length) {
    const ignored = env.isIgnored([...new Set(found.map((f) => f.abs))]);
    for (const f of found)
      if (ignored.has(f.abs))
        issues.push({
          level: 'error',
          rule: 'ref-git-ignored',
          message: `${f.what} 파일이 .gitignore에 걸려 커밋되지 않습니다: ${rel(f.abs)}`,
          hint: '.gitignore에 예외(!경로)를 넣거나 무시되지 않는 위치·확장자로 옮긴 뒤 커밋하세요.',
          file: f.doc.file,
          id: f.doc.id || undefined,
          line: f.line,
        });
  }
  return issues;
}
