# 개발 상태 기록

> 규칙: 실제로 실행한 명령과 결과만 적는다. 설계 완료 ≠ 구현 완료 ≠ 테스트 통과 ≠ 공개.

## 승인 기록
| 날짜 | 승인 대상 | 방법 | 범위 밖(별도 승인) |
|---|---|---|---|
| 2026-11-23 | STEP 01 전체 개발 계획 (`docs/PLAN_STEP01.md` §11): ADR-001·002 추천 1안, STEP 02~07 계획, 콘텐츠 6라운드, 비용 원칙, Node.js 26 LTS 설치. 기본값(비공개 저장소·관리자 1명·도메인 없음·한국어) 포함 | 사용자 채팅 응답 '승인' | 유료·외부 계정 연결·비밀정보·배포·`main` 병합·실데이터 삭제·보안 완화 |

## 현재 단계
- **STEP 01 조사·계획: 완료, 사용자 승인 받음 (2026-11-23).**
- **STEP 02: POC 완료(ADR-001 채택) → 시제품 구현 진행 중.**
- 브랜치: `feature/step01-plan`(계획 문서) → `feature/step02-prototype`(POC·시제품)
- 구현: 콘텐츠 스키마·가이드 상세 페이지·검색 인덱스·빌드 후 검사까지. 나머지 화면은 미구현
- 콘텐츠: 실제 가이드 0개. 128개 모두 `planned` (승인·공개 0). POC 픽스처는 가짜 문서이며 커밋하지 않음

| 구분 | 상태 |
|---|---|
| 프로토타입 완료 | 아니오 |
| 콘텐츠 검토 완료 | 아니오 (0/128) |
| 공개 가능 | 아니오 |

## 2026-11-23 — STEP 02 POC

### 한 일
- Node.js 26.13.1 LTS를 winget으로 설치했다(승인 범위). npm 11.20.0.
- Astro 7 프로젝트 골격을 만들었다:
  - 콘텐츠 스키마 `src/content.config.ts`: CONTENT_STANDARD 필드와 상태별 필수 규칙 10개
  - 공개 범위 규칙 `src/lib/content.ts`: 프로덕션은 published만
  - 가이드 상세 `src/pages/guides/[slug].astro`
  - 디자인 토큰 `src/styles/global.css`
  - 테마·밀도 초기화 `src/layouts/BaseLayout.astro`
- 빌드 후 검사 `scripts/verify-build.mjs`와 검색 인덱싱 `scripts/build-search-index.mjs`를 만들었다.
- POC 도구 `scripts/poc/*`: 픽스처 생성, 검색 평가, 구분 기호 실험, 화면 캡처.
- 결과는 `docs/ADR-001-frontend-content-search.md` §7에 기록했다. 결론: **ADR-001 채택.**

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `winget install --id OpenJS.NodeJS.LTS --exact --source winget` | 설치 성공 (`node -v` v26.13.1) |
| `npm install` | 319개 패키지, 취약점 0건 |
| `npx playwright install chromium` | 성공 (테스트용 브라우저) |
| `GUIDES_DIR=./poc/fixtures/guides npm run build` | 통과. 121페이지, 검색 인덱스 120페이지, dist 파일 267개, 비공개 노출 0, 비밀 키 패턴 0 |
| 음성 테스트: 초안 페이지를 dist에 강제 삽입 후 `verify` | **실패로 잡아냄** (exit 1) — 검사가 동작함 |
| `GUIDES_DIR=./poc/bad npx astro build` | **의도대로 실패**, 스키마 규칙 10개 모두 보고 |
| `node scripts/poc/search-eval.mjs` | recall@5 35/35, top-1 34/35, 비공개 토큰 0건, 필터 8종 |
| `node scripts/poc/separator-test.mjs` | 가운뎃점 결합어 검색 실패 발견 → 인덱싱 전처리로 해결 |
| `npx astro check` | 0 errors, 0 warnings, 0 hints |
| `npm run build` (실제 콘텐츠 0개) | 통과 (glob 로더가 콘텐츠 폴더 없음 경고) |
| `node scripts/poc/screenshot.mjs` | 360·1280px × 라이트·다크, 가로 넘침 0px |

### 미확인·리스크
- 검색 품질은 짧은 가짜 문서 기준이다. 실제 문서로 STEP 04에서 다시 측정한다.
- Cloudflare Workers와 Pages 중 최종 선택은 계정 연결 승인 전까지 보류한다.
- 린트(ESLint)·단위 테스트(Vitest)·E2E(Playwright 테스트 스위트)는 아직 구성하지 않았다.

## 2026-11-23 — STEP 01

### 한 일
- 구글 드라이브의 개발 지침 패키지(zip, 20개 파일)를 읽고 저장소에 복사했다. `.gitignore`·`.gitattributes`를 추가해 `main`에 첫 커밋을 만들었다(`df0af7c`).
- 개발 환경을 점검했다 (`docs/PLAN_STEP01.md` §1).
- 공식 문서·요금 페이지를 조사했다 (`docs/SOURCES.md`).
- 산출 문서:
  - `docs/ADR-001-frontend-content-search.md` — Astro·Next.js·Docusaurus 가중 점수 비교 (4.41 / 3.82 / 3.59)
  - `docs/ADR-002-hosting-auth-data-publishing.md` — Cloudflare·Supabase·GitHub 비공개 저장소, 콘텐츠 상태·공개 파이프라인
  - `docs/SECURITY_DATA_MODEL.md` — 스키마·RLS 초안(미실행), 권한 테스트 8종, 위협 모델, 개인정보
  - `docs/DESIGN_SYSTEM.md` — 색·타이포·밀도·모션 토큰, 반응형, 접근성 규칙
  - `docs/COST_FREE_TIER.md` — 무료 한도, 초과 시 동작, 최악 시나리오
  - `docs/PLAN_STEP01.md` — 사용자 여정 14개, IA·와이어프레임, 아키텍처, 단계별 산출물, 128개 라운드 계획, 수용 테스트, 위험, 계정 목록, 승인 요청

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `git init -b main`, `git commit` | 성공, `df0af7c` (22개 파일) |
| `git switch -c feature/step01-plan` | 성공 |
| `node`/`npm`/`pnpm` 등 도구 탐색 | Node.js 계열 **전부 없음**. winget 1.29, Python 3.14.7, gh 2.103.3(로그인됨), VS Code 있음. Docker 없음, WSL 미설치 |
| `winget show --id OpenJS.NodeJS.LTS --source winget --exact` | 26.13.1 (MIT) 확인 |
| 공식 페이지 조회 (34개 URL) | 모두 응답. Codex 문서 3개는 `learn.chatgpt.com`으로 308 리다이렉트 |

### 테스트
- 빌드·린트·타입·E2E: **실행 안 함 (`not-run`).** 앱 코드가 없고 Node.js가 설치되어 있지 않다.
- Mermaid 다이어그램 렌더링: **미검증.**

### 차단 사항
1. Node.js 미설치 → STEP 02 POC 불가. 해결책: 승인 시 `winget install --id OpenJS.NodeJS.LTS --exact --source winget`.
2. Claude Code CLI·Codex CLI가 PATH에 없음 → 가이드의 도구별 실습 검증 환경을 확인해야 한다(STEP 05 전).

### 미확인·리스크
- Pagefind 한국어 검색 품질, 한글·공백 저장소 경로 호환성, Cloudflare Workers와 Pages 중 최종 선택은 POC로 확인한다.
- Supabase Free 한도 초과 시 동작, GitHub 예산 $0 동작, Cloudflare Web Analytics 무료 여부는 미검증이다.
- `getCollection` draft 필터 예시는 요약 기반으로만 확인했다.

### 다음 작업 (승인 후)
1. Node.js 26 LTS 설치 → `node -v`, `npm -v` 확인
2. STEP 02 POC: Astro 7 + React + MDX + Pagefind를 한글 경로에서 빌드, 한국어 검색 테스트셋, 비공개 노출 0건 검사
3. ADR-001·002를 POC 결과로 확정 → 시제품 구현 시작

### 승인 필요
- **STEP 01 전체 계획 1회 승인** (`docs/PLAN_STEP01.md` §11)
