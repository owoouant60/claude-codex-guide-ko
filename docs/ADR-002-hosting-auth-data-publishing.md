# ADR-002 호스팅·인증/DB·저장소·공개 파이프라인

- 상태: **승인 (2026-11-23).** 단, 호스팅 세부(Workers 정적 자산 vs Pages)는 Cloudflare 계정 연결 승인 후 POC로 확정한다.
- 작성일: 2026-11-23
- 근거: `docs/SOURCES.md` (확인일 2026-11-23), 비용 분석은 `docs/COST_FREE_TIER.md`
- 관련: `docs/ADR-001-frontend-content-search.md`, `docs/SECURITY_DATA_MODEL.md`

## 1. 정적 호스팅
**결정(제안): Cloudflare 무료 플랜. 1안 Workers 정적 자산(Static Assets), 2안 Cloudflare Pages.**

- 확인 사실: 두 방식 모두 파일 20,000개·파일당 25 MiB 제한이 같다. 정적 자산 요청은 무료다. Workers 무료 플랜의 동적 요청은 일 100,000회이고, 초과하면 과금이 아니라 Error 1027로 실패한다. Pages 무료 빌드는 월 500회다.
- 1안의 이유: 정적 사이트와 추후 소규모 API(LLM 프록시, 통계 집계)를 같은 프로젝트에서 운영할 수 있다. Cloudflare 이전 가이드도 Workers 쪽 기능이 더 넓다고 설명한다.
- 'Pages 대신 Workers를 쓰라'는 공식 권고 문구는 확인하지 못했다. 그래서 **PR별 미리보기 URL 제공 방식과 빌드 경로를 POC에서 비교한 뒤 확정**한다.
- 기본 도메인(`*.workers.dev` 또는 `*.pages.dev`)을 쓴다. 커스텀 도메인 등록은 비용이 들므로 별도 승인 대상이다.
- 미리보기 배포도 공개 URL이다. 미리보기 빌드도 `published` 문서만 포함하며, 초안 미리보기는 관리자 화면 안에서만 한다(§4).

## 2. 인증·데이터베이스
**결정(제안): Supabase Free (Auth + Postgres + RLS).**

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
**원본(single source of truth): Git의 MDX 파일.** 검토·승인 기록과 감사 로그는 Supabase에 둔다.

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
