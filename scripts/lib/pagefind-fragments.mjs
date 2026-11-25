// Pagefind 인덱스 조각(dist/pagefind/fragment/*)을 읽는다. 빌드 후 검사·검색 평가가 함께 쓴다.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';

function walk(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

/** @returns {{ fragments: { file: string, url: string, meta: Record<string, string>, content: string }[], errors: string[] }} */
export function readFragments(dist) {
  const fragments = [];
  const errors = [];
  for (const file of walk(join(dist, 'pagefind', 'fragment'))) {
    let text;
    try {
      text = gunzipSync(readFileSync(file)).toString('utf8');
    } catch {
      text = readFileSync(file).toString('utf8');
    }
    try {
      const frag = JSON.parse(text.slice(text.indexOf('{')));
      fragments.push({ file, url: frag.url ?? '', meta: frag.meta ?? {}, content: String(frag.content ?? '') });
    } catch {
      errors.push(file);
    }
  }
  return { fragments, errors };
}
