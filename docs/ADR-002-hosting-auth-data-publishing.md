# ADR-002 호스팅·인증/DB·저장소·공개 파이프라인

> **일부 대체됨 (2026-11-26):** §2 인증·데이터베이스(Supabase)와 §4의 Supabase 저장 부분은 **`docs/ADR-003-cloudflare-full-stack.md`(Cloudflare Workers + D1 + 패스키)로 대체**되었다. 단계 1 로컬 구현·권한 시험 8종 통과(`docs/SECURITY_DATA_MODEL.md` §4). §1 정적 호스팅(Workers 정적 자산, 대시보드 업로드)은 그대로 유효하며, 서버 기능이 있는 두 번째 배포 경로는 `docs/DEPLOY_CLOUDFLARE.md` §B. 아래 Supabase 관련 내용은 결정 기록으로만 남긴다.

- 상태: **승인 (2026-11-23).** 호스팅 세부는 2026-11-25 확정·정정: 실제 공개는 **Cloudflare Workers 정적 자산**(사용자가 대시보드에서 `dist` 업로드), 저장소 승인 후 Git 연동으로 이전(§1-0). Pages 직접 업로드는 대안.
- 작성일: 2026-11-23
- 근거: `docs/SOURCES.md` (확인일 2026-11-23), 비용 분석은 `docs/COST_FREE_TIER.md`
- 관련: `docs/ADR-001-frontend-content-search.md`, `docs/SECURITY_DATA_MODEL.md`

## 1. 정적 호스팅

### 1-00. 정정 (2026-11-25, 첫 배포 후): 실제 방식 = **Workers 정적 자산** + 대시보드 업로드
사용자가 대시보드에서 `dist`를 올린 결과 Pages가 아니라 **Workers 정적 자산** Worker(`claude-codex-guide-ko`)가 만들어졌다. 주소 `https://claude-codex-guide-ko.owoouant60.workers.dev/`. 총괄이 실제 응답으로 확인한 사실과 공식 문서(확인일 2026-11-25)를 대조해 아래로 정한다. 아래 §1-0(Pages 직접 업로드)은 **대안**으로 남긴다. 단계별 안내는 `docs/DEPLOY_CLOUDFLARE.md`.

| 항목 | 사실·결정 | 근거 |
|---|---|---|
| 방식 | Workers 정적 자산, Worker 코드 없음(정적 파일만), 로컬 빌드 → 대시보드 업로드 | 실제 배포(`docs/STATUS.md` 2026-11-25 (4)) |
| 대시보드로 폴더를 올려 Worker 만들기 | **문서에 없음**(문서상 대시보드 시작은 템플릿·Git 연결, 직접 업로드는 API·wrangler용). 실제로는 성공 | https://developers.cloudflare.com/workers/get-started/dashboard/ (2026-11-13), https://developers.cloudflare.com/workers/static-assets/direct-upload/ (2026-11-12) |
| **같은 Worker에 새 버전 올리기(대시보드)** | **미확인** — 문서에는 Git 연동·wrangler·API만 있다. 첫 재업로드 때 사용자가 화면에서 확인해 기록. 없으면 wrangler(승인) 또는 Git 연동(승인) | 같은 두 문서 |
| 주소 형식 | `<Worker 이름>.<계정 하위 도메인>.workers.dev`. 하위 도메인은 Workers & Pages의 'Your subdomain' 옆 Change로 변경. 이름 63자 이하·영숫자·하이픈. 운영에는 route·사용자 도메인 권장. 이름 변경 시 옛 주소 처리 미확인 | https://developers.cloudflare.com/workers/configuration/routing/workers-dev/ (2026-11-06) |
| `SITE_URL` 순서 | Worker 이름 + 계정 하위 도메인으로 주소를 먼저 정하고 빌드 → 업로드 → 실제 주소와 대조. 첫 배포는 Pages 주소로 빌드해 canonical·사이트맵이 틀렸음 → workers.dev 주소로 재빌드(`3345171`) | 실제 배포 |
| 되돌리기 | Workers & Pages → Worker → Deployments → 버전의 ⋯ → Rollback. 최근 100개 버전, 선택 버전 100% 새 배포 | https://developers.cloudflare.com/workers/configuration/versions-and-deployments/rollbacks/ (2026-11-19) |
| 한도(무료) | 정적 자산 요청 **무료·무제한**(Worker 일 10만 회 한도는 Worker 코드 실행에만 해당). 버전당 파일 20,000개, 파일당 25 MiB. 대시보드 업로드 자체의 한도는 문서에 없음(첫 배포 65개 성공) | https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/ (2026-11-12), https://developers.cloudflare.com/workers/platform/limits/ (2026-11-19) |
| 404 | 설정 파일 없이 404 + 사이트 `404.html` 동작(실제 확인). 문서의 `not_found_handling: "404-page"` 동작과 같지만 **설정이 없을 때 기본값은 문서에 없다** → 업로드 방식이 바뀌면 재확인, wrangler 설정을 쓰면 `"404-page"` 명시 | https://developers.cloudflare.com/workers/static-assets/routing/static-site-generation/ (2026-08-25), https://developers.cloudflare.com/workers/static-assets/routing/ (2026-04-23) |
| `_headers` | 적용됨(실제 확인). 파일 자체는 공개 자산으로 제공되지 않음(문서, 실제 `/_headers` 404). Worker 코드 응답에는 적용 안 됨(우리는 코드 없음) | https://developers.cloudflare.com/workers/static-assets/headers/ (2026-11-12) |
| 미리보기·버전 주소 색인 | Workers는 자동 noindex 문서 없음. 우리 `_headers`가 모든 경로에 noindex(공개 전) | 같은 문서 |
| 남은 개발 과제 | 사용자 도메인 + 색인 허용 시 workers.dev 중복 방지(지금 호스트 규칙은 `*.pages.dev`만) | - |

### 1-0. 대안(최초 확정안, 2026-11-25): Cloudflare Pages **직접 업로드**
사용자 결정: "공개는 Cloudflare 대시보드(https://dash.cloudflare.com/)로 진행". 현재 조건(GitHub 원격 저장소 없음, wrangler 배포는 승인 사항)에서 대시보드만으로 지금 가능한 방식은 **Pages 직접 업로드(빌드 결과 끌어다 놓기)** 하나다. 그래서 다음과 같이 정한다. 근거는 2026-11-25 공식 문서 확인(아래 표, 각 페이지의 수정일 표기 포함).

| 항목 | 결정 | 근거(확인일 2026-11-25) |
|---|---|---|
| 지금 공개 방식 | **B안: Pages 직접 업로드** — 로컬에서 `npm run build:deploy`로 만든 `dist`를 대시보드에 끌어다 놓음 | Pages Direct Upload: 대시보드 'Create application → Get started → Drag and drop your files', 폴더 또는 zip 업로드. https://developers.cloudflare.com/pages/get-started/direct-upload/ |
| 직접 업로드 한도 | 끌어다 놓기는 **파일 1,000개**, 파일당 25 MiB(wrangler는 20,000개) | 같은 페이지 |
| 주의 | 직접 업로드로 만든 Pages 프로젝트는 **나중에 Git 연동으로 바꿀 수 없다** → 저장소가 생기면 새 프로젝트를 만들고 도메인을 옮긴다 | 같은 페이지 |
| 나중(저장소 승인 후) | **A안: Git 연동**. 새 프로젝트는 Workers 정적 자산 + Workers Builds를 우선 검토(현재 Astro 문서가 Workers 배포를 안내), Pages Git 연동도 가능 | https://developers.cloudflare.com/workers/framework-guides/web-apps/astro/ (2026-11-05), https://developers.cloudflare.com/pages/framework-guides/deploy-an-astro-site/ (2026-04-21). Pages '사용 중단' 표기는 확인되지 않음 |
| 비공개 저장소 연동 | **미확인** — 읽은 문서에 비공개 저장소 지원 여부가 없었다. 저장소 연결 때 확인 | - |
| Workers 대시보드 끌어다 놓기 | **미확인** — 읽은 문서에 없음 | - |
| 빌드 환경 Node | 직접 업로드는 로컬(Node 26.13.1)에서 빌드하므로 영향 없음. Git 연동 시: Pages v3 이미지 기본 Node 22.23.4, Workers Builds 기본 24.22.1(22·24 사전 설치). `NODE_VERSION` 변수 또는 `.node-version`/`.nvmrc`로 고정. **Node 26은 목록에 없음** → 그때 Node 24로 로컬 시험 후 `NODE_VERSION=24.22.1` 지정(미검증) | https://developers.cloudflare.com/pages/configuration/build-image/ (2026-10-26), https://developers.cloudflare.com/workers/ci-cd/builds/build-image/ (2026-10-29) |
| 무료 한도 | Pages: 파일 20,000개, 파일당 25 MiB, 빌드 월 500회·동시 1개·20분. Workers Builds: 월 3,000분·동시 1개. 정적 자산 요청은 무료 | https://developers.cloudflare.com/pages/platform/limits/ (2026-11-19), https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/ (2026-10-28), 이전 가이드 "requests for static assets on Workers are free" |
| 404 | Pages는 `dist/404.html`을 사용(Astro가 만듦). Workers로 옮기면 `assets.not_found_handling = "404-page"` | 이전 가이드, https://developers.cloudflare.com/workers/static-assets/routing/static-site-generation/ (2026-08-25) |
| 보안 헤더 | `dist/_headers`(빌드가 생성). 규칙 100개·한 줄 2,000자 한도, Pages·Workers 정적 자산 모두 지원 | https://developers.cloudflare.com/pages/configuration/headers/ , https://developers.cloudflare.com/workers/static-assets/headers/ (2026-11-12) |
| 미리보기 색인 | Pages 미리보기 배포는 기본으로 `X-Robots-Tag: noindex`. 우리 빌드는 정식 공개 전 **본 배포에도** 모든 페이지 `noindex`를 붙인다(`SITE_INDEXING=on`일 때만 해제) | https://developers.cloudflare.com/pages/configuration/preview-deployments/ (2026-11-19) |

공개 범위(무엇이 공개되는지)와 단계별 안내는 `docs/DEPLOY_CLOUDFLARE.md`. 이 결정은 실제 배포가 아니다 — 배포·계정 로그인은 사용자가 직접 한다.

### 1-1. 최초 제안 (2026-11-23)
**결정(제안): Cloudflare 무료 플랜. 1안 Workers 정적 자산(Static Assets), 2안 Cloudflare Pages.**

- 확인 사실: 두 방식 모두 파일 20,000개·파일당 25 MiB 제한이 같다. 정적 자산 요청은 무료다. Workers 무료 플랜의 동적 요청은 일 100,000회이고, 초과하면 과금이 아니라 Error 1027로 실패한다. Pages 무료 빌드는 월 500회다.
- 1안의 이유: 정적 사이트와 추후 소규모 API(LLM 프록시, 통계 집계)를 같은 프로젝트에서 운영할 수 있다. Cloudflare 이전 가이드도 Workers 쪽 기능이 더 넓다고 설명한다.
- 'Pages 대신 Workers를 쓰라'는 공식 권고 문구는 확인하지 못했다. 그래서 **PR별 미리보기 URL 제공 방식과 빌드 경로를 POC에서 비교한 뒤 확정**한다.
- 기본 도메인(`*.workers.dev` 또는 `*.pages.dev`)을 쓴다. 커스텀 도메인 등록은 비용이 들므로 별도 승인 대상이다.
- 미리보기 배포도 공개 URL이다. 미리보기 빌드도 `published` 문서만 포함하며, 초안 미리보기는 관리자 화면 안에서만 한다(§4).

## 2. 인증·데이터베이스 — **ADR-003으로 대체됨(2026-11-26)**
**결정(제안, 대체됨): Supabase Free (Auth + Postgres + RLS).** 현재 결정: Cloudflare D1 + 패스키(ADR-003). 아래 'D1 미검증' 판단은 ADR-003 §2·§7(공식 한도 확인·로컬 POC 17/17)에서 다시 따졌다.

- 확인 사실: 활성 프로젝트 2개, DB 500 MB, MAU 50,000, 이그레스 5 GB, Edge Function 500,000회. 자동 백업이 없다. 7일간 활동이 적으면 일시 중지되며, 수동으로 재개하고 1년 안에 복원할 수 있다.
- 설계 원칙 — **정적 우선(static-first):** 읽기·검색·실습·프롬프트 생성은 Supabase 없이 동작한다. Supabase가 중지되거나 한도를 넘어도 로그인·동기화·관리자만 '일시 사용 불가' 상태로 바뀌고, 공개 콘텐츠는 영향을 받지 않는다.
- 백업 대체: 자동 백업이 없으므로 STEP 03에서 사용자 데이터 내보내기와 주기적 스키마·데이터 덤프를 설계한다. 연결 문자열은 비밀정보이므로 별도 승인을 받는다.
- 비교만 하고 채택하지 않은 대안:
  - Cloudflare D1 + 자체 인증 라이브러리: DB 차원의 RLS가 없어 인가를 앱 코드로 전부 구현해야 한다. 무료 한도는 **미검증**이다.
  - Firebase: 무료 한도와 한국어 정책은 **미검증**이다. 요구사항이 Postgres RLS를 명시하고 있어 후순위다.

## 3. Git 저장소와 CI
**결정(제안): GitHub 비공개(private) 저장소 1개, CI는 Linux 러너.**

- 이유: 초안, 검토 메모, 출처 검증 기록이 공개되지 않아야 한다. 공개 저장소면 Actions가 무료지만 초안이 노출되고, 60일간 활동이 없으면 cron이 자동 비활성화된다.
- 비용: GitHub Free 개인 계정의 포함 사용량은 월 $12이다(Linux 2코어 약 2,000분, 계산값). 결제 수단을 등록하지 않으면 포함량을 다 쓴 뒤 **사용이 차단되고 과금되지 않는다.** Windows 러너는 Linux보다 약 1.67배 비싸므로, Windows 호환성은 로컬 개발 환경에서 검증한다.
- 브랜치: `main`(보호), `feature/<기능>`, `content/<배치>`, `docs/<주제>`. PR 템플릿은 `docs/EXECUTION_PLAN.md`의 PR 설명 항목을 따른다.
- 원격 저장소 생성과 push는 **별도 승인** 후에 한다. 그 전에는 로컬 브랜치와 PR 설명을 준비한다.

## 4. 콘텐츠 상태와 공개 파이프라인
**원본(single source of truth): Git의 MDX 파일.** 검토·승인 기록과 감사 로그는 Supabase에 둔다. *(대체됨: 저장 위치는 D1(ADR-003). 관리자 검토·승인 표는 아직 만들지 않았다 — `docs/SECURITY_DATA_MODEL.md` §3.)*

| 상태 | 저장 위치 | 빌드 포함 | 전환 주체 |
|---|---|---|---|
| planned | `CONTENT_BACKLOG.md` | 아니오 | - |
| draft | `content/<배치>` 브랜치의 MDX | 아니오 | 작성자(AI 또는 사람) |
| in_review | 같은 MDX + Supabase `content_drafts` 동기화 | 아니오 | 작성자 → 관리자 검토 요청 |
| approved | MDX frontmatter `approved_by/at` 기록 + 감사 로그 | 아니오 (공개 대기) | 관리자 |
| published | `main`에 병합된 릴리스 PR에서 `published`로 전환, 배포 후 검증 통과 | **예** | 소유자 병합 + 배포 후 검사 |
| archived | MDX 유지 | 정책에 따름(기본: 검색 제외, URL은 안내 페이지) | 관리자 |

- **approved와 published의 경계:** 관리자 승인은 `approved`까지다. 소유자가 릴리스 PR을 `main`에 병합하고 배포 후 검사(페이지·검색 인덱스·사이트맵 일치)를 통과해야 `published`다. 검사에 실패하면 이전 배포로 롤백한다.

```mermaid
flowchart LR
  A[AI/사람 작성<br/>content 브랜치 MDX] -->|PR 열기| B[CI: 스키마·링크·중복·비공개 노출 검사]
  B -->|동기화 Action<br/>서버 비밀키| C[(Supabase<br/>content_drafts)]
  C --> D[관리자 대시보드<br/>출처·버전·실습 상태 검토]
  D -->|승인| E[서버 함수<br/>GitHub 토큰 보관]
  E -->|frontmatter 갱신 커밋| F[릴리스 PR]
  F -->|소유자 병합 승인| G[main]
  G --> H[빌드: published만 + Pagefind]
  H --> I[Cloudflare 배포]
  I --> J[배포 후 검사 → published 확정]
  D -.->|감사 로그| C
```

- 서버 측 비밀: GitHub 토큰은 **이 저장소 하나로 제한한 fine-grained 토큰 또는 GitHub App**(contents·pull_requests 쓰기)을 쓴다. Supabase Edge Function 또는 Worker 비밀 변수에만 보관한다. 브라우저·Git·클라이언트 번들에는 절대 넣지 않는다.
- 토큰을 연결하기 전 대체 경로: 관리자 화면이 MDX 파일과 PR 설명을 내보내고, 소유자가 직접 커밋·PR을 만든다.

## 5. 분석·AI·실습 (요약, 상세는 PLAN)
- 분석: 쿠키 없는 집계만 한다. 후보는 Cloudflare Web Analytics(무료 여부 **미검증**)와 자체 Worker 집계(`analytics_aggregate`)이며 STEP 03에서 확정한다.
- LLM: 초기에는 연결하지 않는다. 검색 기반 도우미와 템플릿 생성기에 'LLM 아님' 표시를 단다. 연결하려면 비용·키 승인이 필요하다(STEP 06).
- 코드 실습: `sandbox="allow-scripts"`(`allow-same-origin` 없음) iframe에 `srcdoc`과 CSP를 적용한다. 별도 오리진 사용 여부는 POC에서 결정한다.

## 6. 재검토 조건
Supabase·Cloudflare·GitHub 무료 정책이 바뀔 때, 월 사용량이 무료 한도의 70%에 이를 때, 보안 테스트에서 RLS 우회가 발견될 때.
