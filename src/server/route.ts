// /api/* 하나의 진입점(Worker 빌드에서만 astro.config.mjs가 주입). 실제 처리는 api.ts — 바인딩·설정값을 인자로 받아 시험하기 쉽게.
// 배포된 Worker에서는 worker.ts가 /api/*를 Astro보다 먼저 api.ts로 보내므로 이 경로는 쓰이지 않는다(첫 요청 CPU 절감, docs/status/dev.md (11)).
// 남겨 두는 이유: Astro가 /api/*를 자기 경로로 알아 404 페이지 등으로 처리하지 않게 하고, worker.ts를 거치지 않는 실행(astro dev 등)에서도 같은 API.
import type { APIRoute } from 'astro';
import { env } from 'cloudflare:workers';
import { handleApi, type ApiEnv } from './api';

export const prerender = false;

export const ALL: APIRoute = ({ request }) => handleApi(request, env as ApiEnv);
