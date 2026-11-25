// 빌드 후 검사: 공개 경계(published만 노출)와 비밀정보 유출을 확인한다. 하나라도 어기면 exit 1.
// 검사 대상: dist 페이지, 사이트맵, Pagefind 인덱스 조각, 텍스트 산출물의 비밀 키 패턴.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { parse as parseYaml } from 'yaml';
import { readFragments } from './lib/pagefind-fragments.mjs';

const root = process.cwd();
const dist = join(root, process.env.OUT_DIR ?? 'dist');
const guidesDir = join(root, process.env.GUIDES_DIR ?? 'src/content/guides');
const errors = [];
const fail = (m) => errors.push(m);

function walk(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

if (!existsSync(dist)) {
  console.error('dist 폴더가 없습니다. 먼저 astro build 를 실행하세요.');
  process.exit(1);
}

// 1) 콘텐츠 상태 읽기
const docs = walk(guidesDir)
  .filter((f) => /\.mdx?$/.test(f))
  .map((f) => {
    const src = readFileSync(f, 'utf8');
    const m = src.match(/^---\r?\n([\s\S]*?)\r?\n---/);
    if (!m) {
      fail(`frontmatter 없음: ${relative(root, f)}`);
      return null;
    }
    const fm = parseYaml(m[1]);
    return {
      file: relative(root, f),
      id: fm.id,
      slug: fm.slug,
      status: fm.editorial_status,
      title: String(fm.project_title ?? ''),
      summary: String(fm.summary ?? ''),
    };
  })
  .filter(Boolean);

const published = docs.filter((d) => d.status === 'published');
const hidden = docs.filter((d) => d.status !== 'published');

// 2) 사이트맵
const sitemapText = walk(dist)
  .filter((f) => /sitemap.*\.xml$/.test(f))
  .map((f) => readFileSync(f, 'utf8'))
  .join('\n');
if (!sitemapText) fail('사이트맵 파일이 없습니다.');

// 3) Pagefind 인덱스 조각의 URL 목록
const { fragments, errors: fragErrors } = readFragments(dist);
for (const f of fragErrors) fail(`Pagefind 조각을 해석하지 못함: ${relative(root, f)}`);
const indexedUrls = new Set(fragments.map((f) => f.url).filter(Boolean));
const pagefindBuilt = fragments.length > 0;
if (!pagefindBuilt && published.length > 0) fail('Pagefind 인덱스가 없습니다. node scripts/build-search-index.mjs 를 실행하세요.');

// 4) 공개 경계 검사
for (const d of hidden) {
  const url = `/guides/${d.slug}/`;
  if (existsSync(join(dist, 'guides', d.slug))) fail(`비공개(${d.status}) 문서 페이지가 빌드됨: ${d.id} ${url}`);
  if (sitemapText.includes(url)) fail(`비공개(${d.status}) 문서가 사이트맵에 있음: ${d.id}`);
  if ([...indexedUrls].some((u) => u.includes(url))) fail(`비공개(${d.status}) 문서가 검색 인덱스에 있음: ${d.id}`);
}
for (const d of published) {
  const url = `/guides/${d.slug}/`;
  if (!existsSync(join(dist, 'guides', d.slug, 'index.html'))) fail(`공개 문서 페이지 누락: ${d.id} ${url}`);
  if (!sitemapText.includes(url)) fail(`공개 문서가 사이트맵에 없음: ${d.id}`);
  if (pagefindBuilt && ![...indexedUrls].some((u) => u.includes(url))) fail(`공개 문서가 검색 인덱스에 없음: ${d.id}`);
}
// 비공개 문서의 요약 문장이 어떤 산출물(목록 JSON·관리자 화면 등)에도 섞여 들어가지 않았는지.
// 제목은 계획 목록(CONTENT_BACKLOG.md)의 제목과 같으면 '준비 중' 표시로 공개되므로, 계획 제목과 다른 제목만 검사한다.
{
  const backlogTitles = new Set(
    readFileSync(join(root, 'docs', 'CONTENT_BACKLOG.md'), 'utf8')
      .split(/\r?\n/)
      .filter((l) => /^\|\s*[A-Z]{2}-\d{3}\s*\|/.test(l))
      .map((l) => l.split('|')[4]?.trim()),
  );
  const builtText = walk(dist)
    .filter((f) => /\.(html|js|mjs|json)$/.test(f) && !/[\\/]pagefind[\\/]/.test(f))
    .map((f) => [f, readFileSync(f, 'utf8')]);
  for (const d of hidden) {
    if (d.summary.length < 10) continue;
    const hit = builtText.find(([, t]) => t.includes(d.summary));
    if (hit) fail(`비공개(${d.status}) 문서 요약이 산출물에 있음: ${d.id} → ${relative(root, hit[0])}`);
  }
  for (const d of hidden) {
    if (d.title.length < 4 || backlogTitles.has(d.title)) continue;
    const hit = builtText.find(([, t]) => t.includes(d.title));
    if (hit) fail(`비공개(${d.status}) 문서 제목(계획 제목과 다름)이 산출물에 있음: ${d.id} → ${relative(root, hit[0])}`);
  }
}
// 개인 영역·관리자 데모는 사이트맵에 넣지 않는다
for (const p of ['/me/', '/admin/']) if (sitemapText.includes(p)) fail(`사이트맵에 비공개 화면이 있음: ${p}`);

// 페이지 수 = 공개 문서 수
const builtGuidePages = existsSync(join(dist, 'guides'))
  ? readdirSync(join(dist, 'guides')).filter((n) => existsSync(join(dist, 'guides', n, 'index.html'))).length
  : 0;
if (builtGuidePages !== published.length) fail(`가이드 페이지 수(${builtGuidePages}) ≠ 공개 문서 수(${published.length})`);

// 5) 비밀 키 패턴 (텍스트 산출물 전체)
const SECRET_PATTERNS = [
  [/sb_secret_[A-Za-z0-9_-]{10,}/, 'Supabase secret 키'],
  [/"role"\s*:\s*"service_role"/, 'service_role JWT 내용'],
  [/\bghp_[A-Za-z0-9]{30,}/, 'GitHub 토큰(ghp_)'],
  [/\bgithub_pat_[A-Za-z0-9_]{30,}/, 'GitHub fine-grained 토큰'],
  [/\bsk-(proj-)?[A-Za-z0-9_-]{32,}/, 'LLM API 키 형태'],
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----/, '개인 키'],
];
const textFiles = walk(dist).filter((f) => /\.(html|js|mjs|css|json|xml|txt|map)$/.test(f));
for (const f of textFiles) {
  const t = readFileSync(f, 'utf8');
  for (const [re, name] of SECRET_PATTERNS) if (re.test(t)) fail(`${name} 의심 패턴: ${relative(root, f)}`);
}

// 결과
const byStatus = docs.reduce((a, d) => ((a[d.status] = (a[d.status] ?? 0) + 1), a), {});
console.log(`콘텐츠: ${docs.length}개 ${JSON.stringify(byStatus)}`);
console.log(`빌드된 가이드 페이지: ${builtGuidePages}개, 검색 인덱스 페이지: ${indexedUrls.size}개, 검사한 텍스트 파일: ${textFiles.length}개`);
console.log(`dist 전체 파일 수: ${walk(dist).length}개 (Cloudflare 제한 20,000)`);
if (errors.length) {
  console.error(`\n검사 실패 ${errors.length}건:`);
  for (const e of errors) console.error(' - ' + e);
  process.exit(1);
}
console.log('검사 통과: 비공개 문서 노출 0건, 비밀 키 패턴 0건');
