// Pagefind 인덱스 생성 (CLI `pagefind --site dist` 대체).
// 이유: Pagefind는 가운뎃점(·, ・, ‧) 뒤를 단어 경계로 보지 않아 'CSV·Excel'에서 'Excel'을 찾지 못한다.
// (POC 측정: scripts/poc/separator-test.mjs) 화면 표시는 그대로 두고, 인덱싱할 때만 기호 뒤에 공백을 넣는다.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import * as pagefind from 'pagefind';

const dist = join(process.cwd(), process.env.OUT_DIR ?? 'dist');
const SEPARATORS = /([·・‧])(?=\S)/g;

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

const { index, errors } = await pagefind.createIndex({});
if (!index) {
  console.error('Pagefind 인덱스 생성 실패:', errors);
  process.exit(1);
}

let pages = 0;
for (const file of walk(dist).filter((f) => f.endsWith('.html') && !f.includes(`${sep}pagefind${sep}`))) {
  const html = readFileSync(file, 'utf8');
  if (!html.includes('data-pagefind-body')) continue; // 본문 표시가 있는 페이지만 인덱싱
  const { errors: e } = await index.addHTMLFile({
    sourcePath: relative(dist, file).split(sep).join('/'),
    content: html.replace(SEPARATORS, '$1 '),
  });
  if (e.length) {
    console.error(`인덱싱 실패: ${file}`, e);
    process.exit(1);
  }
  pages += 1;
}
const { errors: writeErrors } = await index.writeFiles({ outputPath: join(dist, 'pagefind') });
await pagefind.close();
if (writeErrors.length) {
  console.error('Pagefind 파일 쓰기 실패:', writeErrors);
  process.exit(1);
}
console.log(`Pagefind 인덱스 생성: ${pages}개 페이지`);
