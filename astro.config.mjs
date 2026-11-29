// @ts-check
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { defineConfig } from 'astro/config';
import cloudflare from '@astrojs/cloudflare';
import mdx from '@astrojs/mdx';
import react from '@astrojs/react';
import { satteri } from '@astrojs/markdown-satteri';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';
import { glossaryDirOf, guidesDirOf } from './src/lib/contentDirs.ts';
import { glossaryTerms, loadGlossaryFiles } from './src/lib/pipeline/glossaryLoad.ts';
import { glossaryPlugin } from './src/lib/glossaryPlugin.ts';

// 빌드 대상(ADR-003 §8 단계 1)
// - static(기본): 지금과 같은 정적 사이트. npm run build / build:deploy → dist (대시보드에 올리는 산출물, 서버 기능 없음)
// - worker: BUILD_TARGET=worker. 정적 페이지는 그대로 사전 렌더(정적 자산), /api/*만 Worker에서 실행 → dist-worker/{client,server}
//   (scripts/build-worker.mjs가 부른다. 배포는 사용자 승인 후 wrangler deploy)
const TARGET = process.env.BUILD_TARGET === 'worker' ? 'worker' : 'static';

// 배포 주소(검토 M-4): 도메인이 정해지기 전에는 가짜 도메인을 넣지 않는다.
// SITE_URL이 없으면 로컬 확인용 주소를 쓰고, 그 빌드는 verify-build가 '배포 금지'로 표시한다.
// 배포는 SITE_URL=https://<도메인> 을 넣고 npm run build:deploy (https가 아니거나 localhost면 빌드 전에 멈춤).
const site = process.env.SITE_URL || 'http://localhost:4321';
// E2E 테스트는 픽스처로 별도 폴더에 빌드한다(실제 dist를 덮어쓰지 않음).
const outDir = process.env.OUT_DIR || (TARGET === 'worker' ? './dist-worker' : './dist');
// 정적 페이지(HTML)가 놓이는 곳: Worker 빌드는 outDir/client
const staticDir = TARGET === 'worker' ? join(outDir, 'client') : outDir;

// 개인 영역·관리자 데모·404는 사이트맵에서 뺀다
const NOT_IN_SITEMAP = ['/me/', '/admin/', '/404'];

// 검색 엔진 비노출(noindex) 페이지는 사이트맵에서도 뺀다(검토 M-3).
// 승인 전 사이트 콘텐츠(프롬프트·로드맵·비교표)는 페이지가 상태 값에 따라 noindex를 달고, 사이트맵은 빌드된 HTML을 보고 따른다.
// sitemap 필터는 빌드가 끝난 뒤(astro:build:done) 호출되므로 HTML 파일이 이미 있다. verify-build가 같은 규칙을 다시 검사한다.
const NOINDEX_META = /<meta\s+name=["']robots["']\s+content=["'][^"']*noindex/i;
/** @param {string} page 사이트맵 후보 페이지의 전체 주소 */
function isNoindex(page) {
  const file = join(resolve(staticDir), new URL(page).pathname, 'index.html');
  return existsSync(file) && NOINDEX_META.test(readFileSync(file, 'utf8'));
}

/**
 * 서버 API(/api/*)를 Worker 빌드에서만 넣는다. 정적 빌드에는 서버 경로가 없어야 하므로(어댑터 없이 prerender=false 경로가 있으면 빌드 실패)
 * src/pages 밖(src/server)에 두고 주입한다.
 * @returns {import('astro').AstroIntegration}
 */
function serverApi() {
  return {
    name: 'guide-server-api',
    hooks: {
      'astro:config:setup': ({ injectRoute }) => {
        injectRoute({ pattern: '/api/[...path]', entrypoint: './src/server/route.ts', prerender: false });
      },
    },
  };
}

export default defineConfig({
  site,
  outDir,
  // 콘텐츠 데이터 저장소(data-store.json) 위치. 기본 node_modules/.astro를 모든 빌드가 함께 쓰면, 다른 GUIDES_DIR로 만든
  // 이전 항목이 남아 '같은 slug 중복' 경고가 날 수 있다(콘텐츠 담당 요청 §6-3). 렌더 검사·E2E 빌드는 별도 폴더를 준다.
  cacheDir: process.env.ASTRO_CACHE_DIR || undefined,
  trailingSlash: 'ignore',
  ...(TARGET === 'worker' && {
    // 사전 렌더는 Node에서(페이지가 빌드 때 node:fs로 백로그를 읽음). 이미지는 빌드 때 최적화(IMAGES 바인딩 불필요).
    adapter: cloudflare({ prerenderEnvironment: 'node', imageService: 'compile' }),
    // Astro 세션은 쓰지 않는다 → 어댑터가 SESSION KV 바인딩을 자동으로 넣지 않게(배포 때 KV 자동 생성 방지)
    session: false,
  }),
  integrations: [
    mdx(),
    react(),
    sitemap({
      filter: (page) => !NOT_IN_SITEMAP.some((p) => new URL(page).pathname.startsWith(p)) && !isNoindex(page),
    }),
    ...(TARGET === 'worker' ? [serverApi()] : []),
  ],
  vite: {
    plugins: [tailwindcss()],
    // 서버 기능(/api/*)이 든 빌드인가 — 화면 문구(바닥글·로드맵 저장 안내)를 빌드 대상에 맞춘다(정적 배포에는 서버가 없음)
    define: { 'import.meta.env.HAS_SERVER': JSON.stringify(TARGET === 'worker') },
  },
  markdown: {
    // 가이드 본문의 용어 첫 등장 자동 설명(비전공자 지원 ③): 빌드 때 HTML에만 붙인다 — 가이드 원문·승인 내용 판은 그대로.
    // Astro 7 기본 처리기(Sätteri)에 hast 플러그인으로 더한다(.mdx도 이 처리기를 물려받음). 새 패키지 없음.
    processor: satteri({
      hastPlugins: [glossaryPlugin({ terms: glossaryTerms(loadGlossaryFiles('.', glossaryDirOf())), guidesDir: resolve(guidesDirOf()) })],
    }),
    shikiConfig: {
      themes: { light: 'github-light', dark: 'github-dark' },
    },
  },
});
