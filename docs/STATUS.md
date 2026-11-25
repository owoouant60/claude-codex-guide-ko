# 개발 상태 기록

> 규칙: 실제로 실행한 명령과 결과만 적는다. 설계 완료 ≠ 구현 완료 ≠ 테스트 통과 ≠ 공개.

## 승인 기록
| 날짜 | 승인 대상 | 방법 | 범위 밖(별도 승인) |
|---|---|---|---|
| 2026-11-23 | STEP 01 전체 개발 계획 (`docs/PLAN_STEP01.md` §11): ADR-001·002 추천 1안, STEP 02~07 계획, 콘텐츠 6라운드, 비용 원칙, Node.js 26 LTS 설치. 기본값(비공개 저장소·관리자 1명·도메인 없음·한국어) 포함 | 사용자 채팅 응답 '승인' | 유료·외부 계정 연결·비밀정보·배포·`main` 병합·실데이터 삭제·보안 완화 |

## 현재 단계
- **STEP 01 조사·계획: 완료, 사용자 승인 받음 (2026-11-23).**
- **STEP 02: POC 완료(ADR-001 채택). 시제품 화면 전체 구현·자동 검사 통과(2026-11-25). 커밋 전.**
- 브랜치: `feature/step01-plan`(계획 문서) → `feature/step02-prototype`(POC·시제품)
- 구현: 사이트맵(PLAN §3)의 모든 화면. 로그인·동기화·관리자는 **로컬 데모**(서버 미연결)
- 콘텐츠: 실제 가이드 0개. 128개 모두 `planned` (승인·공개 0). E2E는 `tests/fixtures/guides`의 **가짜 문서 6개**로 검사

| 구분 | 상태 |
|---|---|
| 시제품 화면 | 구현됨 (STEP 02 범위). 서버 연동 기능은 데모 |
| 회원·관리자 실제 동작 | 아니오 (STEP 03) |
| 콘텐츠 검토 완료 | 아니오 (0/128) |
| 공개 가능 | 아니오 |

## 2026-11-25 — STEP 02 시제품 화면

### 한 일
| 화면 | 경로 | 실제 동작 | 데모·제한 |
|---|---|---|---|
| 홈 | `/` | 통합 검색창, 빠른 필터, 분야 카드 8개(공개 수·지원 상태 분포), 최근 검증 가이드, 업데이트, 로드맵 시작 | - |
| 활용 사례 | `/explore/`, `/explore/[분야]/` | 분야별 16개 주제를 난이도별로 표시. 공개 문서는 링크, 나머지는 '준비 중'(링크 없음) | - |
| 가이드 목록 | `/guides/` | Pagefind 검색 + 8종 필터(분야·난이도·도구·지원 상태·OS·실습 상태·비용·최종 확인 시점), 결과 강조, 빈 상태, 주소 동기화 | 인덱스를 못 불러오면 제목·요약에서만 찾고 그 사실을 표시 |
| 가이드 상세 | `/guides/[slug]/` | 지원·실습 배지, 즐겨찾기, 모바일 목차, 코드 복사, 출처·적용 버전·실습 증거·변경 이력, 관련 문서 | - |
| 전역 검색 | `Ctrl+K` | 대화상자, ↑/↓/Enter/Esc, 결과 수 `aria-live` | - |
| 로드맵 | `/roadmap/`, `/roadmap/[난이도]/` | 4단계, 선행 지식, 단계 완료 체크(로컬 저장), 진행률, 대체 경로, 관련 주제 | 로드맵 구성은 **초안** 라벨 |
| 도구 비교 | `/compare/` | 13개 항목 × 2도구. `docs/SOURCES.md`(2026-11-23)로 확인한 8칸만 근거·확인일과 함께 채움 | 18칸은 '검증 필요' |
| 프롬프트 라이브러리 | `/prompts/` | 8개, 도구 판 선택(CSS만으로 동작), 복사 + `aria-live` 알림 | **초안·실습 미실행** 라벨. 두 판 차이는 지침 파일 이름뿐 |
| 프롬프트 생성기 | `/prompts/builder/` | 입력 검증·오류 요약 포커스, 템플릿 생성, 편집, 복사, 로컬 저장 | '템플릿 기반 생성(LLM 아님)' 표시 |
| 코드 실습 | `/playground/` | HTML·CSS·JS, 샘플 5개, 실행(Ctrl+Enter), 콘솔·오류 표시, 초기화. `sandbox="allow-scripts"` + CSP(외부 연결 차단) + 반복문 시간 검사 + 4초 감시 | 중괄호 없는 반복문·재귀·eval은 보호 못 함(화면에 표시) |
| 질문 도우미 | `/ask/` | 공개 문서 발췌 + 링크 + 확인일. 근거 없으면 '모르겠습니다' | '검색 기반 답변 — LLM 아님' 표시 |
| 업데이트 | `/updates/` | 도구 변경 확인 기록(출처 링크), 사이트 변경, 공개 문서 변경 이력 | 수동 기록(자동 감지는 STEP 06) |
| 내 공간 | `/me/` | 즐겨찾기·학습 기록·내 프롬프트, JSON 내보내기, 이 브라우저 데이터 삭제(확인 단계) | **로컬 모드.** 로그인 버튼 비활성 |
| 관리자 | `/admin/` | 분야×상태 콘텐츠 현황(실제 숫자) | 검토 큐·감사 로그·변경 감지 큐는 **DEMO**(가짜 문서, 권한 검사 없음, 로컬 저장) |
| 기타 | `/about/labels/`, `/privacy/`, `404` | 라벨 설명, 저장 항목 안내, 404 | - |

공통: 테마 3상태(시스템·라이트·다크, 실시간 반영), 정보 밀도 3단계(글자·간격·카드 열 수), 모바일 메뉴(Esc 닫기), 건너뛰기 링크, 링크 기본 밑줄, 공통 컴포넌트 CSS(`@layer components`).

보안·공개 경계 보강:
- `scripts/verify-build.mjs`: 비공개 문서의 **요약 문장**이 산출물 어디에도 없는지, 사이트맵에 `/me/`·`/admin/`이 없는지 추가 검사
- 관리자 현황은 숫자만 내보냄(비공개 문서 제목·내용 없음). 검색 발췌는 `<mark>` 외 태그를 버리고 텍스트로만 렌더링
- 실습 iframe 메시지는 해당 iframe·실행 번호에서 온 것만 받음

개발 도구: ESLint 10.15.0 + typescript-eslint 8.74.0 + eslint-plugin-astro 3.2.1 + **eslint-plugin-jsx-a11y-x 0.2.0**(jsx-a11y 6.10.2가 ESLint 10 미지원이라 MIT 포크 사용) + eslint-plugin-react-hooks 7.1.1. 포크의 minimatch 취약 버전(GHSA-g3hv-75wg-m249, 개발 도구 전용)은 `overrides`로 11.0.9 고정.

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npm install --save-dev eslint … eslint-plugin-jsx-a11y` | **실패**: jsx-a11y 6.10.2 peer가 ESLint ≤9 |
| 같은 명령, `eslint-plugin-jsx-a11y-x`로 교체 | 성공. `npm audit` 중간 3건 → `overrides` 후 **0건** |
| `npx eslint .` | 통과 (0 errors, 0 warnings). 규칙 예외 3곳은 사유 주석(스크롤 영역 tabindex 2, combobox 옵션 클릭 1) |
| `npx astro check` | 0 errors, 0 warnings, 2 hints (`document.execCommand` 대체 복사 경로·deprecated 표시) |
| `npx vitest run` | **4파일 38개 통과.** 첫 실행에서 실패 1건 — 세미콜론 없는 `do {} while()` 다음 줄을 '보호 못 한 반복문'으로 잘못 셈 → `loopGuard.ts` 수정 후 통과 |
| `npx playwright test` (픽스처 빌드 `dist-e2e`) | 1차 92/112, 2차 111/112, 3차 111/112 → 수정 후 **112/112 통과를 연속 3회** |
| `npm run build` (실제 콘텐츠 0개) | 통과. 27페이지, 검색 인덱스 0페이지, dist 61파일, 비공개 노출 0, 비밀 키 0 |
| `node scripts/capture-evidence.mjs dist-e2e step02 fixture` / `… dist step02 real` | 22장 캡처, 모든 화면 가로 넘침 0px → `docs/evidence/step02/` |

E2E 112개 구성: 사용자 여정 24개(J1~J11 시제품 범위 + 관리자 데모 + 건너뛰기 링크·모바일 메뉴·코드 복사), axe 접근성 34개(17페이지 × 라이트·다크, WCAG 2.0/2.1/2.2 A·AA 태그), 가로 넘침 51개(17페이지 × 360·768·1280px), 정보 밀도 3개.

E2E가 찾아 고친 문제:
- 링크가 색으로만 구분됨(axe `link-in-text-block`, 8개 페이지) → 링크 기본 밑줄
- 실습 콘솔의 `role="log"`가 목록 의미를 덮어씀(axe `listitem`) → 바깥 `div`로 이동
- 관리자 DEMO 배지 명도 대비 부족(라이트) → 배경 변경
- 검색 입력창에서 Esc가 글자 지우기로 쓰여 대화상자가 안 닫힘 → 직접 닫기
- 즐겨찾기 버튼이 `client:idle`이라 바로 누르면 무반응(간헐 실패) → `client:load`
- 컴포넌트 CSS가 레이어 밖에 있어 `lg:hidden`을 이김(데스크톱에 메뉴 버튼 노출, 브라우저 확인으로 발견) → `@layer components`

### 차단·미연결 기능 (완료 게이트 '차단된 연동 기능 목록')
| 기능 | 현재 | 필요한 것 |
|---|---|---|
| 로그인·기기 간 동기화 | 로컬 저장만 | STEP 03: Supabase 프로젝트(계정 연결 승인), Auth, RLS, 권한 테스트 8종 |
| 관리자 권한·감사 로그 | 브라우저 데모 | STEP 03: 서버 측 역할 확인, 감사 로그 DB 저장 |
| 승인 → 릴리스 PR | 없음 | STEP 03: 서버 함수 + GitHub 토큰(서버 보관), 원격 저장소 |
| 주간 변경 감지 | 수동 기록 | STEP 06 |
| LLM 질문 답변·프롬프트 생성 | 검색·템플릿 기반 | STEP 06, 비용 승인 |
| 배포 | 없음 | 배포 승인, Cloudflare 계정 |

### 미확인·리스크
- **실제 콘텐츠 0개.** 검색·필터·질문 도우미는 가짜 픽스처로만 검증했다. 실제 문서로 검색 품질을 다시 측정해야 한다(STEP 04).
- 비교표·프롬프트·로드맵도 콘텐츠다. 관리자 검토를 거치지 않았으며 각각 '초안'·'검증 필요'로 표시했다. 공개 전 검토 대상이다.
- 질문 도우미의 질문 → 검색어 변환은 단순 규칙이다. 긴 문장 질문은 낱말별 검색으로 보완하지만 품질은 측정하지 않았다.
- 실습 격리: 동기 무한 루프가 반복문 보호를 우회하면(재귀·eval) 같은 프로세스의 부모 페이지까지 멈출 수 있다. 별도 오리진 분리는 미검증이다.
- 접근성: 자동 검사(axe)만 통과했다. 화면 낭독기 수동 점검, 200% 확대, Lighthouse 측정은 안 했다.
- 브라우저: Chromium만 검사했다. Firefox·Safari(WebKit)는 미실행이다.
- 디자인: Pretendard 글꼴 자체 호스팅은 하지 않았다(시스템 글꼴 대체). 360px 비교표는 가로 스크롤로 본다(키보드 접근 가능).
- 프롬프트 라이브러리의 도구 판 전환은 CSS `:has()`에 의존한다. 미지원 브라우저에서는 두 판이 모두 보인다.

### 다음 작업
1. 이 작업을 `feature/step02-prototype`에 커밋한다.
2. STEP 03 준비: Supabase·GitHub 원격 저장소 연결 승인 요청(계정·키는 사용자가 직접 설정).
3. 또는 STEP 04~05 1라운드: 분야별 대표 가이드 8개 작성·검증(실제 콘텐츠로 검색 품질 재측정).

### 승인 필요
- 원격 저장소 생성·푸시, Supabase 프로젝트 연결(STEP 03 시작 전)
- `main` 병합, 배포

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
