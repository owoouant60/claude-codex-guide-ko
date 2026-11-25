// @ts-check
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import react from '@astrojs/react';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';

// 배포 주소(검토 M-4): 도메인이 정해지기 전에는 가짜 도메인을 넣지 않는다.
// SITE_URL이 없으면 로컬 확인용 주소를 쓰고, 그 빌드는 verify-build가 '배포 금지'로 표시한다.
// 배포는 SITE_URL=https://<도메인> 을 넣고 npm run build:deploy (https가 아니거나 localhost면 빌드 전에 멈춤).
const site = process.env.SITE_URL || 'http://localhost:4321';
// E2E 테스트는 픽스처로 별도 폴더에 빌드한다(실제 dist를 덮어쓰지 않음).
const outDir = process.env.OUT_DIR || './dist';

// 개인 영역·관리자 데모·404는 사이트맵에서 뺀다
const NOT_IN_SITEMAP = ['/me/', '/admin/', '/404'];

// 검색 엔진 비노출(noindex) 페이지는 사이트맵에서도 뺀다(검토 M-3).
// 승인 전 사이트 콘텐츠(프롬프트·로드맵·비교표)는 페이지가 상태 값에 따라 noindex를 달고, 사이트맵은 빌드된 HTML을 보고 따른다.
// sitemap 필터는 빌드가 끝난 뒤(astro:build:done) 호출되므로 HTML 파일이 이미 있다. verify-build가 같은 규칙을 다시 검사한다.
const NOINDEX_META = /<meta\s+name=["']robots["']\s+content=["'][^"']*noindex/i;
/** @param {string} page 사이트맵 후보 페이지의 전체 주소 */
function isNoindex(page) {
  const file = join(resolve(outDir), new URL(page).pathname, 'index.html');
  return existsSync(file) && NOINDEX_META.test(readFileSync(file, 'utf8'));
}

export default defineConfig({
  site,
  outDir,
  // 콘텐츠 데이터 저장소(data-store.json) 위치. 기본 node_modules/.astro를 모든 빌드가 함께 쓰면, 다른 GUIDES_DIR로 만든
  // 이전 항목이 남아 '같은 slug 중복' 경고가 날 수 있다(콘텐츠 담당 요청 §6-3). 렌더 검사·E2E 빌드는 별도 폴더를 준다.
  cacheDir: process.env.ASTRO_CACHE_DIR || undefined,
  trailingSlash: 'ignore',
  integrations: [
    mdx(),
    react(),
    sitemap({
      filter: (page) => !NOT_IN_SITEMAP.some((p) => new URL(page).pathname.startsWith(p)) && !isNoindex(page),
    }),
  ],
  vite: {
    plugins: [tailwindcss()],
  },
  markdown: {
    shikiConfig: {
      themes: { light: 'github-light', dark: 'github-dark' },
    },
  },
});
