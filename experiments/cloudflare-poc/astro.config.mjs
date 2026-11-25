// ADR-003 POC: 정적 페이지는 사전 렌더, /api/*만 Worker에서 실행(on-demand). 운영 사이트와 분리된 실험 폴더.
import cloudflare from '@astrojs/cloudflare';
import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'server',
  adapter: cloudflare(),
});
