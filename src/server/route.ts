// /api/* 하나의 진입점(Worker 빌드에서만 astro.config.mjs가 주입). 실제 처리는 api.ts — 바인딩·설정값을 인자로 받아 시험하기 쉽게.
import type { APIRoute } from 'astro';
import { env } from 'cloudflare:workers';
import { handleApi, type ApiEnv } from './api';

export const prerender = false;

export const ALL: APIRoute = ({ request }) => handleApi(request, env as ApiEnv);
