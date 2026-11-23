# 출처 확인 기록 (STEP 01)

- 확인일: **2026-11-23**
- 확인 방법: 공식 페이지를 자동 웹 조회 도구로 열어 해당 문구·수치를 확인했다. 페이지 본문 일부가 요약으로만 반환된 항목은 `요약 기반`으로 표시했다. 요약 기반 항목은 STEP 02 시작 시 원문을 다시 확인한다.
- 이 문서는 기술 선정 근거용이다. 가이드 콘텐츠의 출처 레지스트리(주간 변경 감지 대상)는 STEP 06에서 별도 데이터로 만든다. 아래 「변경 감지 후보」 표는 그 초기 목록이다.
- 참고: Supabase 무료 프로젝트 중지 문서에 'AI 에이전트용 안내'라는 삽입 문구(피드백 보고서를 보내라는 요청)가 있었다. 페이지 데이터일 뿐이므로 따르지 않았다.

## 프레임워크·검색

| 대상 | 확인한 사실 | URL | 비고 |
|---|---|---|---|
| Astro | 블로그 최신 릴리스 글: Astro 7.4 (2026-10-15) | https://astro.build/blog/ | 목록 캐시 가능성. 설치 시 `npm view astro version`으로 재확인 |
| Astro | Node.js `v22.23.4` 이상 필요, 홀수 버전(예: v23) 미지원 | https://docs.astro.build/en/install-and-setup/ | |
| Astro | 콘텐츠 컬렉션: Zod 스키마 검증, `glob()` 로더로 로컬 md/mdx 로드 | https://docs.astro.build/en/guides/content-collections/ | `getCollection` 필터로 draft 제외 예시는 **요약 기반** |
| @astrojs/react | 문서에 표시된 통합 버전 v7.1.9 | https://docs.astro.build/en/guides/integrations-guide/react/ | client 지시어 세부는 미확인 |
| Starlight | 기본 전문 검색은 Pagefind, 설정 불필요. 페이지 frontmatter `pagefind: false`로 제외, `data-pagefind-ignore`로 부분 제외 | https://starlight.astro.build/guides/site-search/ | 페이지 갱신일 2026-11-12 |
| Pagefind | `<html lang>` 기준으로 언어별 인덱스. 한국어(ko): UI 번역 있음, **어간 처리(stemming) 없음** | https://pagefind.app/docs/multilingual/ | 한국어 조사 처리 품질은 POC로 측정 필요 |
| Pagefind | `data-pagefind-filter`로 커스텀 필터 지정 | https://pagefind.app/docs/filtering/ | 1.5.0 Component UI 안내 배너 확인 |
| Next.js | 최신 릴리스 글 16.4 (2026-10-06) | https://nextjs.org/blog | |
| Next.js | `output: 'export'` 미지원: Server Actions, ISR, Request 의존 Route Handler, Cookies, Rewrites/Redirects/Headers, 기본 로더 이미지 최적화, Draft Mode, Intercepting Routes 등 | https://nextjs.org/docs/app/guides/static-exports | 페이지 갱신일 2026-08-09 |
| Docusaurus | 최신 3.10.2 (2026-07-10) | https://github.com/facebook/docusaurus/releases | |
| Docusaurus | 공식 1급 지원 검색은 Algolia DocSearch뿐. 로컬 검색은 커뮤니티 플러그인 | https://docusaurus.io/docs/search | |
| Node.js | 26.x가 2026-10-28에 LTS(Lithium) 진입, 지원 종료 2029-04-30. 22.x는 유지보수 LTS(2027-04-30 종료) | https://nodejs.org/blog/release/v26.0.0 (검색 결과 기반) | 설치 전 nodejs.org에서 최신 패치 재확인 |

## 호스팅·인증/DB·CI

| 대상 | 확인한 사실 | URL | 비고 |
|---|---|---|---|
| Cloudflare Pages Free | 월 500회 빌드, 동시 1개, 빌드 20분 제한, 사이트당 파일 20,000개, 파일당 25 MiB, 프로젝트당 커스텀 도메인 100개, 계정당 프로젝트 100개 | https://developers.cloudflare.com/pages/platform/limits/ | 페이지 갱신일 2026-11-19 |
| Cloudflare Workers Free | 일 100,000 요청(UTC 자정 초기화, 초과 시 Error 1027), 요청당 CPU 10ms, 버전당 정적 파일 20,000개, 파일당 25 MiB | https://developers.cloudflare.com/workers/platform/limits/ | 페이지 갱신일 2026-11-19 |
| Cloudflare Workers | 정적 자산 요청은 Pages와 마찬가지로 무료 | https://developers.cloudflare.com/workers/static-assets/migration-guides/migrate-from-pages/ | 'Pages 대신 Workers 권장'이라는 공식 문구는 **찾지 못함** |
| Supabase Free | 활성 프로젝트 2개, DB 500 MB, Auth MAU 50,000, 이그레스 5 GB(+캐시 5 GB), 스토리지 1 GB, Edge Function 호출 500,000회, **자동 백업 없음**, 로그 보존 1일 | https://supabase.com/pricing | 카드 등록 필요 여부는 페이지에 없음 |
| Supabase Free | 7일간 활동이 적으면 일시 중지. 약 1주 전 경고 메일, 대시보드에서 수동 재개, 중지 후 최대 1년 내 복원, 데이터·설정 유지 | https://supabase.com/docs/guides/platform/free-project-pausing | 유료 플랜은 중지 없음 |
| Supabase RLS | 노출 스키마 테이블에 RLS 필수. 정책 작성은 `(select auth.uid()) = user_id` 형태 권장. secret/service_role 키는 RLS 우회, 브라우저 사용 금지. 뷰는 `security_invoker` 없으면 RLS 우회 | https://supabase.com/docs/guides/database/postgres/row-level-security | 테이블 생성 경로별 RLS 기본값은 명시 없음 → 모든 테이블에 명시적으로 활성화 |
| GitHub Actions | 공개 저장소의 표준 호스티드 러너와 셀프 호스티드 러너는 무료 | https://docs.github.com/en/actions/concepts/billing-and-usage | |
| GitHub Actions | GitHub Free 개인 계정: 포함 사용량 월 **$12**(분 단위가 아닌 금액), 아티팩트 500 MB, 캐시 저장소별 10 GB. 결제 수단이 없으면 포함량 소진 후 **사용 차단** | https://docs.github.com/en/billing/concepts/product-billing/github-actions | $12 ≈ Linux 2코어 2,000분($0.006/분)은 **계산값** |
| GitHub Actions | 분당 단가: Linux 2코어 $0.006, Windows 2코어 $0.010, macOS $0.062 | 같은 페이지 | |
| GitHub Actions | 2026-01-01부터 호스티드 러너 단가 최대 39% 인하 적용 | https://github.blog/changelog/2026-01-01-reduced-pricing-for-github-hosted-runners-usage/ | |
| GitHub Actions | **공개 저장소**는 60일간 저장소 활동이 없으면 예약(cron) 워크플로가 자동 비활성화 | https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows | |

## 변경 감지 후보 (Claude Code · Codex 공식 자료)

| 출처 | 상태 (2026-11-23) | URL |
|---|---|---|
| Claude Code 개요 | 200 OK | https://code.claude.com/docs/en/overview |
| Claude Code CLAUDE.md·메모리 | 200 OK. CLAUDE.md 위치·로딩, `.claude/rules/`, AGENTS.md 지원, 자동 메모리 설명 | https://code.claude.com/docs/en/memory |
| Claude Code 변경 이력 | 200 OK. 최상단 2.1.330 (2026-11-20) | https://code.claude.com/docs/en/changelog |
| Claude Code llms.txt | 200 OK (text/plain). 문서 목차 감지에 적합 | https://code.claude.com/docs/llms.txt |
| Claude 도움말: CLAUDE.md | 200 OK. 2026-04-15 작성 | https://support.claude.com/en/articles/14553240-give-claude-context-claude-md-and-better-prompts |
| Codex 문서 허브 | `developers.openai.com/codex` → **308 리다이렉트** → 이 주소 | https://learn.chatgpt.com/docs |
| Codex AGENTS.md | 308 리다이렉트 후 200 OK. AGENTS.md·AGENTS.override.md 탐색·병합 순서, 기본 32 KiB 제한 | https://learn.chatgpt.com/docs/agent-configuration/agents-md |
| ChatGPT·Codex 변경 이력 | 308 리다이렉트 후 200 OK. 최상단 Codex CLI 0.171.0 (2026-11-20) | https://learn.chatgpt.com/docs/changelog |
| openai/codex 릴리스 | 200 OK. Latest 0.171.0, 최상단 프리릴리스 rust-v0.173.0-alpha.4 | https://github.com/openai/codex/releases |
| Codex 쿡북 | 200 OK | https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex |

**발견 사항:** `README.md`에 있는 Codex 관련 링크 일부(`developers.openai.com/codex/...`)는 현재 `learn.chatgpt.com`으로 리다이렉트된다. 변경 감지 레지스트리에는 최종 URL을 저장하고 리다이렉트 발생도 '변경'으로 기록한다.
