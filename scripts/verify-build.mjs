// 빌드 후 검사: 공개 경계(published만 노출)와 비밀정보 유출, 배포 주소를 확인한다. 하나라도 어기면 exit 1.
// 검사 대상: dist 페이지, 사이트맵, Pagefind 인덱스 조각, 바이너리를 뺀 모든 산출물의 비밀 키.
// 사용: node scripts/verify-build.mjs [--allow-local-site]
//   --allow-local-site  사이트맵 주소가 localhost여도 통과(로컬 확인·E2E 빌드 전용). 배포 빌드(npm run build:deploy)는 쓰지 않는다.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve, sep } from 'node:path';
import { parse as parseYaml } from 'yaml';
import { headersFor, parseHeaders } from './lib/deploy-files.mjs';
import { readFragments } from './lib/pagefind-fragments.mjs';
import { scanDir } from './lib/secret-scan.mjs';
import { isLocalHost } from './lib/site-url.mjs';

const root = process.cwd();
const dist = resolve(root, process.env.OUT_DIR || 'dist');
const guidesDir = resolve(root, process.env.GUIDES_DIR || 'src/content/guides');
const allowLocalSite = process.argv.includes('--allow-local-site');
// Worker 빌드(scripts/build-worker.mjs)는 서버 번들도 검사한다: 비밀 키, 비공개 문서 내용이 서버 코드에 섞였는지
const serverDir = process.env.SERVER_DIR ? resolve(root, process.env.SERVER_DIR) : null;
const errors = [];
const notices = [];
const fail = (m) => errors.push(m);
const show = (p) => relative(root, p);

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
      fail(`frontmatter 없음: ${show(f)}`);
      return null;
    }
    const fm = parseYaml(m[1]);
    return {
      file: show(f),
      id: fm.id,
      slug: fm.slug,
      status: fm.editorial_status,
      title: String(fm.project_title ?? ''),
      summary: String(fm.summary ?? ''),
      body: src.slice(m[0].length),
    };
  })
  .filter(Boolean);

const published = docs.filter((d) => d.status === 'published');
const hidden = docs.filter((d) => d.status !== 'published');

// 2) 사이트맵: 주소 목록과 경로 집합
const sitemapFiles = walk(dist).filter((f) => /sitemap.*\.xml$/.test(f));
const locs = sitemapFiles.flatMap((f) => [...readFileSync(f, 'utf8').matchAll(/<loc>\s*([^<\s]+)\s*<\/loc>/g)].map((m) => m[1]));
if (sitemapFiles.length === 0) fail('사이트맵 파일이 없습니다.');
const pathOf = (u) => {
  try {
    return new URL(u).pathname;
  } catch {
    return u;
  }
};
const sitemapPaths = new Set(locs.filter((u) => !/sitemap.*\.xml$/.test(u)).map(pathOf));

// 2-1) 배포 주소(검토 M-4): 사이트맵 주소는 https 배포 주소여야 한다. 로컬 확인 빌드만 예외.
{
  const bad = locs.filter((u) => {
    try {
      const x = new URL(u);
      return x.protocol !== 'https:' || isLocalHost(x.hostname);
    } catch {
      return true;
    }
  });
  if (bad.length) {
    if (allowLocalSite) notices.push(`로컬 확인용 빌드 — 사이트맵 주소가 ${bad[0]} 등 ${bad.length}개. 이 dist는 배포하지 않는다(배포: SITE_URL=https://… npm run build:deploy).`);
    else fail(`사이트맵 주소가 배포용(https, localhost 아님)이 아님: ${bad[0]} 등 ${bad.length}개 → SITE_URL 환경 변수에 https 배포 주소를 넣고 npm run build:deploy 로 빌드하세요.`);
  }
  const want = process.env.SITE_URL;
  if (!allowLocalSite && want) {
    let origin = '';
    try {
      origin = new URL(want).origin;
    } catch {
      fail(`SITE_URL이 올바른 주소가 아님: ${want}`);
    }
    const other = origin ? locs.filter((u) => !u.startsWith(origin + '/')) : [];
    if (other.length) fail(`사이트맵 주소가 SITE_URL(${origin})과 다름: ${other[0]} 등 ${other.length}개`);
  }
}

// 3) Pagefind 인덱스 조각
const { fragments, errors: fragErrors } = readFragments(dist);
for (const f of fragErrors) fail(`Pagefind 조각을 해석하지 못함: ${show(f)}`);
const indexedUrls = new Set(fragments.map((f) => f.url).filter(Boolean));
const pagefindBuilt = fragments.length > 0;
if (!pagefindBuilt && published.length > 0) fail('Pagefind 인덱스가 없습니다. node scripts/build-search-index.mjs 를 실행하세요.');

// 4) 공개 경계: 가이드
for (const d of hidden) {
  const url = `/guides/${d.slug}/`;
  if (existsSync(join(dist, 'guides', d.slug))) fail(`비공개(${d.status}) 문서 페이지가 빌드됨: ${d.id} ${url}`);
  if (sitemapPaths.has(url)) fail(`비공개(${d.status}) 문서가 사이트맵에 있음: ${d.id}`);
  if ([...indexedUrls].some((u) => u.includes(url))) fail(`비공개(${d.status}) 문서가 검색 인덱스에 있음: ${d.id}`);
}
for (const d of published) {
  const url = `/guides/${d.slug}/`;
  if (!existsSync(join(dist, 'guides', d.slug, 'index.html'))) fail(`공개 문서 페이지 누락: ${d.id} ${url}`);
  if (!sitemapPaths.has(url)) fail(`공개 문서가 사이트맵에 없음: ${d.id}`);
  if (pagefindBuilt && ![...indexedUrls].some((u) => u.includes(url))) fail(`공개 문서가 검색 인덱스에 없음: ${d.id}`);
}

// 4-1) 비공개 문서 내용이 어떤 산출물(페이지·목록 JSON·관리자 화면·검색 조각)에도 섞이지 않았는지(검토 L-3)
//  - 요약 문장
//  - 제목: 계획 목록(CONTENT_BACKLOG.md)의 제목과 같으면 '준비 중' 표시로 공개되므로, 계획 제목과 다른 제목만
//  - 본문: 공개 문서에는 없는 고유한 평문 줄(최대 3줄)
{
  const backlogTitles = new Set(
    readFileSync(join(root, 'docs', 'CONTENT_BACKLOG.md'), 'utf8')
      .split(/\r?\n/)
      .filter((l) => /^\|\s*[A-Z]{2}-\d{3}\s*\|/.test(l))
      .map((l) => l.split('|')[4]?.trim()),
  );
  const builtText = [
    ...walk(dist)
      .filter((f) => /\.(html|js|mjs|json)$/.test(f) && !/[\\/]pagefind[\\/]/.test(f))
      .map((f) => [show(f), readFileSync(f, 'utf8')]),
    ...fragments.map((f) => [`${show(f.file)} (검색 조각)`, f.content]),
    ...(serverDir ? walk(serverDir).filter((f) => /\.(m?js|json)$/.test(f)).map((f) => [`${show(f)} (서버 번들)`, readFileSync(f, 'utf8')]) : []),
  ];
  const findIn = (s) => builtText.find(([, t]) => t.includes(s))?.[0];
  const publishedBodies = published.map((d) => d.body).join('\n');
  const plainLines = (body) => {
    let fence = false;
    const out = [];
    for (const raw of body.split(/\r?\n/)) {
      const l = raw.trim();
      if (/^(```|~~~)/.test(l)) fence = !fence;
      if (fence || l.length < 25 || /^(#|>|-|\*|\||!|<|import\s|export\s|\d+\.)/.test(l) || /[*_`[\]<>|{}]/.test(l)) continue;
      if (!publishedBodies.includes(l)) out.push(l);
    }
    return out.slice(0, 3);
  };
  for (const d of hidden) {
    let hit;
    if (d.summary.length >= 10 && (hit = findIn(d.summary))) fail(`비공개(${d.status}) 문서 요약이 산출물에 있음: ${d.id} → ${hit}`);
    if (d.title.length >= 4 && !backlogTitles.has(d.title) && (hit = findIn(d.title)))
      fail(`비공개(${d.status}) 문서 제목(계획 제목과 다름)이 산출물에 있음: ${d.id} → ${hit}`);
    for (const line of plainLines(d.body)) if ((hit = findIn(line))) fail(`비공개(${d.status}) 문서 본문 문장이 산출물에 있음: ${d.id} "${line.slice(0, 30)}…" → ${hit}`);
  }
}

// 4-2) 검색 엔진 비노출(noindex) 페이지는 사이트맵에 넣지 않는다(검토 M-3).
//  승인 전 사이트 콘텐츠(프롬프트·로드맵·비교표)와 개인 영역·관리자 데모는 페이지가 noindex를 단다.
const NOINDEX_META = /<meta\s+name=["']robots["']\s+content=["'][^"']*noindex/i;
let noindexPages = 0;
for (const f of walk(dist).filter((x) => x.endsWith('.html') && !x.includes(`${sep}pagefind${sep}`))) {
  if (!NOINDEX_META.test(readFileSync(f, 'utf8'))) continue;
  noindexPages += 1;
  const rel = relative(dist, f).split(sep).join('/');
  const path = '/' + rel.replace(/(^|\/)index\.html$/, '$1').replace(/\.html$/, '');
  if (sitemapPaths.has(path)) fail(`noindex 페이지가 사이트맵에 있음: ${path}`);
}
for (const p of ['/me/', '/admin/']) if (sitemapPaths.has(p)) fail(`사이트맵에 비공개 화면이 있음: ${p}`);

// 페이지 수 = 공개 문서 수
const builtGuidePages = existsSync(join(dist, 'guides'))
  ? readdirSync(join(dist, 'guides')).filter((n) => existsSync(join(dist, 'guides', n, 'index.html'))).length
  : 0;
if (builtGuidePages !== published.length) fail(`가이드 페이지 수(${builtGuidePages}) ≠ 공개 문서 수(${published.length})`);

// 5) 비밀 키(검토 H-1): 바이너리를 뺀 모든 파일(확장자 없는 파일·압축 조각 포함), 인코딩된 service_role JWT 판정
const secrets = scanDir(dist);
if (serverDir && existsSync(serverDir)) {
  const s2 = scanDir(serverDir);
  secrets.scanned += s2.scanned;
  secrets.skipped += s2.skipped;
  secrets.findings.push(...s2.findings);
}
for (const s of secrets.findings) fail(`${s.names.join(', ')} 의심: ${show(s.file)}`);

// 6) 배포 파일(_headers·robots.txt, scripts/write-deploy-files.mjs): Cloudflare 한도(규칙 100개·한 줄 2,000자),
//    필수 보안 헤더, 색인 정책 일치(공개 전이면 모든 페이지 noindex, 색인 허용이면 사이트맵이 SITE_URL)
let indexPolicy = '확인 못 함';
{
  const hp = join(dist, '_headers');
  const rp = join(dist, 'robots.txt');
  if (!existsSync(hp) || !existsSync(rp)) fail('_headers 또는 robots.txt가 없습니다 → node scripts/write-deploy-files.mjs');
  else {
    const text = readFileSync(hp, 'utf8');
    const rules = parseHeaders(text);
    if (rules.length > 100) fail(`_headers 규칙이 ${rules.length}개 — Cloudflare 한도 100개 초과`);
    text.split(/\r?\n/).forEach((l, i) => l.length > 2000 && fail(`_headers ${i + 1}번째 줄이 2,000자 초과`));
    const top = headersFor(rules, '/');
    for (const h of ['content-security-policy', 'x-content-type-options', 'referrer-policy', 'permissions-policy'])
      if (!top.has(h)) fail(`_headers에 ${h}가 없습니다(검토 L-5)`);
    if (!String(top.get('content-security-policy') ?? '').includes("frame-ancestors 'none'")) fail("CSP에 frame-ancestors 'none'이 없습니다");
    const noindexAll = String(top.get('x-robots-tag') ?? '').includes('noindex');
    const sitemapLine = readFileSync(rp, 'utf8').match(/^Sitemap:\s*(\S+)/m)?.[1];
    if (sitemapLine && noindexAll) fail('robots.txt는 색인 허용(Sitemap)인데 _headers는 모든 페이지 noindex — 정책 불일치');
    if (!sitemapLine && !noindexAll) fail('공개 전 빌드인데 _headers에 X-Robots-Tag: noindex가 없습니다');
    if (sitemapLine) {
      if (allowLocalSite) fail('로컬 확인용 빌드는 색인 허용(SITE_INDEXING=on)으로 만들 수 없습니다');
      const want = process.env.SITE_URL ? new URL(process.env.SITE_URL).origin : '';
      if (!want || !sitemapLine.startsWith(want + '/')) fail(`robots.txt 사이트맵 주소가 SITE_URL과 다름: ${sitemapLine}`);
    }
    indexPolicy = sitemapLine ? `색인 허용(${sitemapLine})` : '공개 전(모든 페이지 noindex)';
  }
}

// 결과
const byStatus = docs.reduce((a, d) => ((a[d.status] = (a[d.status] ?? 0) + 1), a), {});
console.log(`콘텐츠: ${docs.length}개 ${JSON.stringify(byStatus)}`);
console.log(
  `빌드된 가이드 페이지: ${builtGuidePages}개, 검색 인덱스 페이지: ${indexedUrls.size}개, 사이트맵 주소: ${sitemapPaths.size}개, noindex 페이지: ${noindexPages}개`,
);
console.log(`비밀 키 검사: ${secrets.scanned}개 파일(바이너리 ${secrets.skipped}개 제외, _headers 포함)`);
console.log(`색인 정책: ${indexPolicy}`);
console.log(`dist 전체 파일 수: ${walk(dist).length}개 (Cloudflare 제한 20,000)`);
for (const n of notices) console.warn(`알림: ${n}`);
if (errors.length) {
  console.error(`\n검사 실패 ${errors.length}건:`);
  for (const e of errors) console.error(' - ' + e);
  process.exit(1);
}
console.log('검사 통과: 비공개 문서 노출 0건, 비밀 키 0건, noindex 페이지 사이트맵 제외');
