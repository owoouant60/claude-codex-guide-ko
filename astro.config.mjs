// @ts-check
import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import react from '@astrojs/react';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';

// 배포 URL은 배포 승인 시 확정한다. 그 전에는 로컬 미리보기 주소를 쓴다.
const site = process.env.SITE_URL ?? 'http://localhost:4321';
// E2E 테스트는 픽스처로 별도 폴더에 빌드한다(실제 dist를 덮어쓰지 않음).
const outDir = process.env.OUT_DIR ?? './dist';

// 개인 영역·관리자 데모·404는 사이트맵에서 뺀다
const NOT_IN_SITEMAP = ['/me/', '/admin/', '/404'];

export default defineConfig({
  site,
  outDir,
  trailingSlash: 'ignore',
  integrations: [
    mdx(),
    react(),
    sitemap({ filter: (page) => !NOT_IN_SITEMAP.some((p) => new URL(page).pathname.startsWith(p)) }),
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
