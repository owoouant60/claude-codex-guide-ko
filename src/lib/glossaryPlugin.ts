// 가이드 본문의 용어 첫 등장 자동 설명(비전공자 지원 ③, 2026-11-29) — 빌드 때 HTML 트리(hast)에만 붙인다.
// Astro 7 기본 마크다운 처리기 Sätteri의 hast 플러그인(astro.config.mjs의 markdown.processor). .mdx도 같은 처리기를 물려받는다.
// 가이드 MDX 원문은 바꾸지 않으므로 승인 내용 판(해시, src/lib/pipeline/publish.ts)은 그대로다(tests/unit/glossary-build.test.ts).
// 주의: astro.config.mjs가 이 파일을 가져온다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
//
// 글 하나에서 용어마다 처음 나오는 곳 1회: 점선 밑줄 링크(/glossary/#id — JS가 없으면 그대로 용어 사전으로 이동) + 숨긴 쉬운 설명.
// 화면 읽기 프로그램은 링크의 aria-describedby로 설명을 읽는다. JS(src/scripts/site.ts)가 있으면 링크를 버튼처럼 바꿔 탭·Enter·Space로
// 설명 상자를 열고 Esc로 닫는다. 건너뛰는 곳: 제목, 코드, 링크, 표 머리, 버튼, MDX 컴포넌트 안, 이미 붙인 설명.
import { fileURLToPath } from 'node:url';
import type { Element, ElementContent, Text } from 'hast';
import type { HastPluginEntry, HastVisitorContext, PluginFactoryContext } from 'satteri';
import { buildMatcher, type GlossaryTerm, type Matcher } from './glossaryMatch.ts';

const SKIP_TAGS = new Set(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'a', 'code', 'pre', 'kbd', 'samp', 'th', 'thead', 'button', 'script', 'style', 'svg', 'math', 'figcaption', 'select', 'textarea', 'label']);
const SKIP_CLASSES = ['gl', 'not-glossary'];

const text = (value: string): Text => ({ type: 'text', value });
const el = (tagName: string, properties: Element['properties'], children: ElementContent[]): Element => ({ type: 'element', tagName, properties, children });

/** 표시할 설명 묶음: <span class="gl"><a class="gl-term" …>본문 표기</a><span class="gl-pop" hidden>…</span></span> */
export function glossaryMark(matched: string, t: GlossaryTerm): Element {
  return el('span', { className: ['gl'] }, [
    el('a', { href: `/glossary/#${t.id}`, className: ['gl-term'], dataGl: t.id, ariaDescribedBy: [`gl-desc-${t.id}`] }, [text(matched)]),
    el('span', { id: `gl-pop-${t.id}`, className: ['gl-pop'], hidden: true, dataPagefindIgnore: '' }, [
      el('strong', {}, [text(t.term)]),
      text(' '),
      el('span', { id: `gl-desc-${t.id}` }, [text(t.plain)]),
      text(' '),
      el('a', { href: `/glossary/#${t.id}` }, [text('용어 사전에서 더 보기')]),
    ]),
  ]);
}

/** 글자 조각 하나를 [글자, 설명 묶음, 글자 …]로 나눈다(아직 안 쓴 용어만, 쓴 용어는 used에 더함). 붙일 게 없으면 null */
export function splitText(value: string, matcher: Matcher, used: Set<string>): ElementContent[] | null {
  const parts: ElementContent[] = [];
  const src = value.normalize('NFC'); // 찾기와 같은 글자 기준(위치가 어긋나지 않게)
  const skip = (id: string) => used.has(id);
  let pos = 0;
  // 전체 글자에서 위치만 옮겨 가며 찾는다(앞 글자가 경계 판정에 그대로 쓰이게)
  for (let m = matcher.find(src, skip, pos); m; m = matcher.find(src, skip, pos)) {
    used.add(m.term.id);
    if (m.index > pos) parts.push(text(src.slice(pos, m.index)));
    parts.push(glossaryMark(m.text, m.term));
    pos = m.index + m.length;
  }
  if (!parts.length) return null;
  if (pos < src.length) parts.push(text(src.slice(pos)));
  return parts;
}

type AnyNode = { type: string; tagName?: string; properties?: Record<string, unknown> };

/** 조상 중에 건너뛸 곳(제목·코드·링크·표 머리·MDX 컴포넌트 …)이 있는가 */
function inSkippedPlace(node: AnyNode, ctx: HastVisitorContext): boolean {
  for (let p = ctx.parent(node as never) as AnyNode | undefined; p; p = ctx.parent(p as never) as AnyNode | undefined) {
    if (p.type === 'root') return false;
    if (p.type !== 'element') return true; // MDX 컴포넌트(mdxJsx*) 안은 컴포넌트가 글자를 어떻게 쓸지 모르므로 건드리지 않음
    if (SKIP_TAGS.has(p.tagName ?? '')) return true;
    const cls = p.properties?.className;
    const list = Array.isArray(cls) ? cls : typeof cls === 'string' ? cls.split(/\s+/) : [];
    if (list.some((c) => SKIP_CLASSES.includes(String(c)))) return true;
  }
  return false;
}

export interface GlossaryPluginOptions {
  terms: GlossaryTerm[];
  /** 가이드 폴더의 절대 경로 — 이 안의 파일에만 적용(용어 사전 본문·다른 마크다운은 그대로) */
  guidesDir: string;
}

const normPath = (p: string) => p.replace(/\\/g, '/').toLowerCase();

/** Sätteri hastPlugins 항목: 문서마다 한 번 불려 그 문서 전용 '이미 쓴 용어' 목록을 갖는다 */
export function glossaryPlugin(options: GlossaryPluginOptions): HastPluginEntry {
  const matcher = buildMatcher(options.terms);
  const base = normPath(options.guidesDir).replace(/\/?$/, '/');
  return (fctx: PluginFactoryContext) => {
    if (!options.terms.length || !fctx.fileURL || fctx.fileURL.protocol !== 'file:') return null;
    if (!normPath(fileURLToPath(fctx.fileURL)).startsWith(base)) return null;
    const used = new Set<string>();
    return {
      name: 'glossary-first-use',
      text(node, ctx) {
        if (used.size === options.terms.length || inSkippedPlace(node as AnyNode, ctx)) return;
        const parts = splitText(node.value, matcher, used);
        if (parts) ctx.replaceNode(node, parts);
      },
    };
  };
}
