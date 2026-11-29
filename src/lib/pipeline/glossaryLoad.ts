// 용어 사전 파일 읽기(Node 전용): astro.config.mjs(본문 자동 설명 플러그인)와 check:content가 쓴다. 화면은 콘텐츠 컬렉션을 쓴다.
// 주의: Node가 이 파일을 타입 제거 방식으로 직접 실행한다 — 지울 수 있는 TS 문법만 쓰고, 상대 import에는 .ts를 붙인다.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { basename, join, relative, resolve, sep } from 'node:path';
import { parse as parseYaml } from 'yaml';
import type { GlossaryTerm } from '../glossaryMatch.ts';

export interface GlossaryFile {
  /** 저장소 기준 상대 경로(슬래시) */
  file: string;
  /** 파일 이름(확장자 뺌) — id와 같아야 함 */
  name: string;
  data: Record<string, unknown> | null;
  parseError: string | null;
}

const FRONTMATTER = /^\uFEFF?---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/;

export function loadGlossaryFiles(repoRoot: string, dir: string): GlossaryFile[] {
  const abs = resolve(repoRoot, dir);
  if (!existsSync(abs)) return [];
  return readdirSync(abs)
    .filter((f) => f.endsWith('.md'))
    .sort()
    .map((f) => {
      const p = join(abs, f);
      const file = relative(resolve(repoRoot), p).split(sep).join('/');
      const name = basename(f, '.md');
      const m = readFileSync(p, 'utf8').match(FRONTMATTER);
      if (!m) return { file, name, data: null, parseError: 'frontmatter(--- 로 감싼 머리말)가 없습니다.' };
      try {
        const d = parseYaml(m[1]);
        if (!d || typeof d !== 'object' || Array.isArray(d)) return { file, name, data: null, parseError: 'frontmatter가 키-값 형식이 아닙니다.' };
        return { file, name, data: d as Record<string, unknown>, parseError: null };
      } catch (e) {
        return { file, name, data: null, parseError: `frontmatter YAML 해석 실패: ${(e as Error).message.split('\n')[0]}` };
      }
    });
}

/** 자동 설명에 쓸 표기 목록(형식이 틀린 항목은 뺀다 — 그런 항목은 check:content·스키마가 빌드를 막는다) */
export function glossaryTerms(files: GlossaryFile[]): GlossaryTerm[] {
  return files.flatMap((f) => {
    const d = f.data;
    if (!d || typeof d.id !== 'string' || typeof d.term !== 'string' || typeof d.plain !== 'string') return [];
    const strings = (v: unknown) => (Array.isArray(v) ? v.filter((a): a is string => typeof a === 'string') : []);
    return [{ id: d.id, term: d.term, aliases: strings(d.aliases), plain: d.plain.trim(), exclude: strings(d.exclude) }];
  });
}
