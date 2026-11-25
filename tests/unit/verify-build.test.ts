// 빌드 후 검사(verify-build) 음성 테스트(검토 H-1·M-3·M-4).
// 임시 dist에 가짜 키·로컬 주소·noindex 페이지를 넣고 실제 스크립트가 exit 1로 잡는지 본다.
// 가짜 키는 실행 중에 조립한다(저장소에 키 모양 문자열을 남기지 않음).
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { gzipSync } from 'node:zlib';
import { afterEach, describe, expect, it } from 'vitest';
import { decodeJwtPayload, findSecrets } from '../../scripts/lib/secret-scan.mjs';
import { checkSiteUrl, isLocalHost } from '../../scripts/lib/site-url.mjs';
import { buildHeaders, buildRobots, headersFor, parseHeaders, SITE_CSP } from '../../scripts/lib/deploy-files.mjs';

const b64u = (o: object) => Buffer.from(JSON.stringify(o)).toString('base64url');
const jwt = (role: string) => `${b64u({ alg: 'HS256', typ: 'JWT' })}.${b64u({ iss: 'supabase', ref: 'fakeprojectref', role, iat: 1700000000, exp: 2000000000 })}.${'s1gNaTuRe'.repeat(3)}`;
const gh = (p: string) => `gh${p}_` + 'A1b2C3d4E5'.repeat(4);
const FAKE = {
  sbSecret: 'sb_' + 'secret_' + 'Zz9'.repeat(8),
  serviceRole: jwt('service_' + 'role'),
  anon: jwt('anon'),
  githubPat: 'github' + '_pat_' + 'A1b2'.repeat(10),
};

describe('비밀 키 찾기', () => {
  it('인코딩된 JWT를 풀어 service_role만 잡고 anon은 통과', () => {
    expect(decodeJwtPayload(FAKE.serviceRole.split('.')[1])?.role).toBe('service_role');
    expect(findSecrets(`const k="${FAKE.serviceRole}"`)).toContain('Supabase service_role JWT(인코딩된 키)');
    expect(findSecrets(`const k="${FAKE.anon}"`)).toEqual([]);
  });
  it('GitHub 토큰 접두어 ghp_·gho_·ghs_·ghu_·ghr_·github_pat_', () => {
    for (const p of ['p', 'o', 's', 'u', 'r']) expect(findSecrets(`t=${gh(p)}`), p).toHaveLength(1);
    expect(findSecrets(FAKE.githubPat)).toHaveLength(1);
    expect(findSecrets('ghx_' + 'A'.repeat(40))).toEqual([]);
  });
  it('Supabase secret, 개인 키', () => {
    expect(findSecrets(FAKE.sbSecret)).toEqual(['Supabase secret 키']);
    expect(findSecrets('-----BEGIN ' + 'PRIVATE KEY-----')).toEqual(['개인 키']);
  });
});

describe('배포 주소(SITE_URL) 규칙', () => {
  it('로컬 호스트 판정', () => {
    for (const h of ['localhost', 'LOCALHOST', 'app.localhost', '127.0.0.1', '127.1.2.3', '[::1]', '0.0.0.0']) expect(isLocalHost(h), h).toBe(true);
    expect(isLocalHost('guide.site.test')).toBe(false);
  });
  it('https 실제 주소만 통과', () => {
    expect(checkSiteUrl(undefined).ok).toBe(false);
    expect(checkSiteUrl('http://site.test').ok).toBe(false);
    expect(checkSiteUrl('https://localhost:4321').ok).toBe(false);
    expect(checkSiteUrl('https://site.test/docs').ok).toBe(false);
    expect(checkSiteUrl('not a url').ok).toBe(false);
    expect(checkSiteUrl('https://site.test')).toEqual({ ok: true, origin: 'https://site.test' });
  });
  it('check-site-url.mjs: 값이 없거나 잘못되면 exit 1', () => {
    const run = (v?: string) => spawnSync(process.execPath, ['scripts/check-site-url.mjs'], { encoding: 'utf8', env: { ...process.env, SITE_URL: v ?? '' } });
    expect(run().status).toBe(1);
    expect(run().stderr).toContain('가짜 도메인 금지');
    expect(run('http://localhost:4321').status).toBe(1);
    expect(run('https://site.test').status).toBe(0);
  });
});

describe('verify-build.mjs 음성 테스트(임시 dist)', () => {
  let tmp = '';
  afterEach(() => tmp && rmSync(tmp, { recursive: true, force: true }));

  /** 최소 dist: 홈 1페이지 + 사이트맵. 추가 파일은 files로 */
  function makeDist(files: Record<string, string | Buffer> = {}, origin = 'https://site.test') {
    tmp = mkdtempSync(join(tmpdir(), 'verify-'));
    const dist = join(tmp, 'dist');
    const base: Record<string, string | Buffer> = {
      'index.html': '<!doctype html><html><head><title>홈</title></head><body>홈</body></html>',
      'sitemap-index.xml': `<?xml version="1.0"?><sitemapindex><sitemap><loc>${origin}/sitemap-0.xml</loc></sitemap></sitemapindex>`,
      'sitemap-0.xml': `<?xml version="1.0"?><urlset><url><loc>${origin}/</loc></url></urlset>`,
      _headers: buildHeaders({ indexing: false }),
      'robots.txt': buildRobots({ indexing: false }),
      ...files,
    };
    for (const [p, c] of Object.entries(base)) {
      mkdirSync(dirname(join(dist, p)), { recursive: true });
      writeFileSync(join(dist, p), c);
    }
    mkdirSync(join(tmp, 'guides'));
    return dist;
  }
  const verify = (dist: string, args: string[] = [], env: Record<string, string> = {}) =>
    spawnSync(process.execPath, ['scripts/verify-build.mjs', ...args], {
      encoding: 'utf8',
      env: { ...process.env, OUT_DIR: dist, GUIDES_DIR: join(dist, '..', 'guides'), SITE_URL: '', ...env },
    });

  it('깨끗한 최소 dist는 통과(대조군)', () => {
    const r = verify(makeDist());
    expect(r.stderr).toBe('');
    expect(r.status).toBe(0);
  });

  it.each([
    ['Supabase secret', '_astro/a.js', `const k="${FAKE.sbSecret}"`],
    ['인코딩된 service_role JWT', '_astro/Excerpt.abc.js', `const SUPABASE_SERVICE_ROLE_KEY="${FAKE.serviceRole}";`],
    ['GitHub App 설치 토큰 ghs_', '_astro/b.js', `x("${gh('s')}")`],
    ['GitHub OAuth 토큰 gho_', 'data.json', `{"t":"${gh('o')}"}`],
    ['github_pat_', 'robots.txt', FAKE.githubPat],
    ['확장자 없는 _headers 파일', '_headers', `/*\n  X-Token: ${gh('u')}`],
  ])('음성: %s → exit 1', (_name, file, content) => {
    const r = verify(makeDist({ [file]: content }));
    expect(r.status).toBe(1);
    expect(r.stderr).toContain(file.split('/').pop());
  });

  it('음성: gzip으로 압축된 파일 안의 키도 잡는다', () => {
    const r = verify(makeDist({ 'assets/chunk.gz': gzipSync(Buffer.from(`k="${gh('r')}"`)) }));
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('chunk.gz');
  });

  it('공개용 anon JWT만 있으면 통과', () => {
    expect(verify(makeDist({ '_astro/c.js': `const ANON="${FAKE.anon}"` })).status).toBe(0);
  });

  it('M-4: 사이트맵 주소가 localhost면 실패, --allow-local-site면 알림만', () => {
    const dist = makeDist({}, 'http://localhost:4321');
    const strict = verify(dist);
    expect(strict.status).toBe(1);
    expect(strict.stderr).toContain('npm run build:deploy');
    const local = verify(dist, ['--allow-local-site']);
    expect(local.status).toBe(0);
    expect(local.stderr).toContain('배포하지 않는다');
  });

  it('M-4: SITE_URL과 다른 주소의 사이트맵은 실패', () => {
    expect(verify(makeDist(), [], { SITE_URL: 'https://other.test' }).status).toBe(1);
    expect(verify(makeDist(), [], { SITE_URL: 'https://site.test' }).status).toBe(0);
  });

  it('M-3: noindex 페이지가 사이트맵에 있으면 실패', () => {
    const dist = makeDist({
      'prompts/index.html': '<html><head><meta name="robots" content="noindex"></head><body>초안</body></html>',
      'sitemap-0.xml': '<urlset><url><loc>https://site.test/</loc></url><url><loc>https://site.test/prompts/</loc></url></urlset>',
    });
    const r = verify(dist);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('noindex 페이지가 사이트맵에 있음: /prompts/');
  });
});

describe('배포 파일(_headers·robots.txt, 검토 L-4·L-5)', () => {
  it('공개 전: 모든 페이지 noindex + 보안 헤더, robots에 사이트맵 없음', () => {
    const rules = parseHeaders(buildHeaders({ indexing: false }));
    const top = headersFor(rules, '/guides/x/');
    expect(top.get('x-robots-tag')).toBe('noindex');
    expect(top.get('content-security-policy')).toBe(SITE_CSP);
    expect(top.get('x-content-type-options')).toBe('nosniff');
    expect(headersFor(rules, '/_astro/a.js').get('cache-control')).toContain('immutable');
    expect(buildRobots({ indexing: false })).not.toContain('Sitemap:');
  });
  it('CSP: 실습 iframe(인라인)·Pagefind(wasm)는 허용, 다른 사이트의 프레임 삽입은 차단', () => {
    expect(SITE_CSP).toContain("'unsafe-inline'");
    expect(SITE_CSP).toContain("'wasm-unsafe-eval'");
    expect(SITE_CSP).toContain("frame-ancestors 'none'");
    expect(SITE_CSP).not.toContain('upgrade-insecure-requests');
  });
  it('색인 허용: noindex 없음, 사이트맵 주소, 사용자 도메인이면 *.pages.dev는 noindex', () => {
    const custom = buildHeaders({ indexing: true, siteHost: 'guide.site.test' });
    expect(headersFor(parseHeaders(custom), '/').has('x-robots-tag')).toBe(false);
    expect(custom).toContain('https://:project.pages.dev/*');
    expect(buildHeaders({ indexing: true, siteHost: 'my.pages.dev' })).not.toContain(':project.pages.dev');
    expect(buildRobots({ indexing: true, siteUrl: 'https://guide.site.test' })).toContain('Sitemap: https://guide.site.test/sitemap-index.xml');
  });
  it('! 로 헤더 떼기와 같은 헤더 합치기', () => {
    const rules = parseHeaders('/*\n  A: 1\n  B: x\n/p/*\n  ! B\n  A: 2\n');
    expect(Object.fromEntries(headersFor(rules, '/p/q'))).toEqual({ a: '1, 2' });
  });
});

describe('verify-build: 배포 파일 검사', () => {
  let tmp = '';
  afterEach(() => tmp && rmSync(tmp, { recursive: true, force: true }));
  function dist(files: Record<string, string>) {
    tmp = mkdtempSync(join(tmpdir(), 'verify-deploy-'));
    const d = join(tmp, 'dist');
    const base: Record<string, string> = {
      'index.html': '<html><body>홈</body></html>',
      'sitemap-index.xml': '<sitemapindex><sitemap><loc>https://site.test/sitemap-0.xml</loc></sitemap></sitemapindex>',
      'sitemap-0.xml': '<urlset><url><loc>https://site.test/</loc></url></urlset>',
      ...files,
    };
    for (const [p, c] of Object.entries(base)) {
      mkdirSync(dirname(join(d, p)), { recursive: true });
      writeFileSync(join(d, p), c);
    }
    mkdirSync(join(tmp, 'guides'));
    return d;
  }
  const verify = (d: string, env: Record<string, string> = {}) =>
    spawnSync(process.execPath, ['scripts/verify-build.mjs'], { encoding: 'utf8', env: { ...process.env, OUT_DIR: d, GUIDES_DIR: join(d, '..', 'guides'), SITE_URL: '', ...env } });

  it('음성: _headers·robots.txt가 없으면 실패', () => {
    const r = verify(dist({}));
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('_headers 또는 robots.txt가 없습니다');
  });
  it('음성: 보안 헤더가 빠지면 실패', () => {
    const r = verify(dist({ _headers: '/*\n  X-Robots-Tag: noindex\n', 'robots.txt': buildRobots({ indexing: false }) }));
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('content-security-policy');
  });
  it('음성: 공개 전인데 noindex가 없으면 실패', () => {
    const r = verify(dist({ _headers: buildHeaders({ indexing: true, siteHost: 'site.test' }), 'robots.txt': buildRobots({ indexing: false }) }));
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('X-Robots-Tag: noindex가 없습니다');
  });
  it('색인 허용 빌드: SITE_URL과 사이트맵이 맞으면 통과, 다르면 실패', () => {
    const files = { _headers: buildHeaders({ indexing: true, siteHost: 'site.test' }), 'robots.txt': buildRobots({ indexing: true, siteUrl: 'https://site.test' }) };
    expect(verify(dist(files), { SITE_URL: 'https://site.test' }).status).toBe(0);
    rmSync(tmp, { recursive: true, force: true });
    expect(verify(dist(files), { SITE_URL: 'https://other.test' }).status).toBe(1);
  });
});
