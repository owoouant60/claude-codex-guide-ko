// 빌드 산출물에 배포용 _headers(보안 헤더·색인 정책)와 robots.txt를 쓴다. npm run build / build:deploy / E2E 빌드가 부른다.
// 색인 허용 조건: SITE_URL이 https 실제 주소(scripts/lib/site-url.mjs 규칙) + SITE_INDEXING=on. 아니면 '공개 전'(noindex).
import { writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { buildHeaders, buildRobots } from './lib/deploy-files.mjs';
import { checkSiteUrl } from './lib/site-url.mjs';

const dist = resolve(process.env.OUT_DIR || 'dist');
const site = checkSiteUrl(process.env.SITE_URL);
const wantIndexing = process.env.SITE_INDEXING === 'on';
if (wantIndexing && !site.ok) {
  console.error(`SITE_INDEXING=on 이지만 SITE_URL이 배포 주소가 아닙니다: ${site.reason}`);
  process.exit(1);
}
const indexing = wantIndexing && site.ok;
const siteUrl = site.ok ? site.origin : null;

// Turnstile: Worker 빌드가 생성 설정의 사이트 키를 넘겨줄 때만(scripts/build-worker.mjs). 정적 빌드에는 없음
const turnstile = !!process.env.TURNSTILE_SITE_KEY;
writeFileSync(join(dist, '_headers'), buildHeaders({ indexing, siteHost: siteUrl ? new URL(siteUrl).host : null, turnstile }), 'utf8');
writeFileSync(join(dist, 'robots.txt'), buildRobots({ indexing, siteUrl }), 'utf8');
console.log(`배포 파일: _headers·robots.txt 생성 — ${indexing ? `색인 허용(${siteUrl})` : '공개 전(모든 페이지 noindex)'}${turnstile ? ', CSP에 Turnstile 허용' : ''}`);
