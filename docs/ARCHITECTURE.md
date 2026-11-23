# 기술 대안, 보안·예산 설계 지침 (결정 전 검토 대상)

이 문서는 **초기 추천**이다. 실제 코드 작성 전 최신 공식 지원·가격·Windows 개발 호환성을 확인하고 ADR로 비교/승인받는다.

## 후보 비교
| 후보 | 장점 | 제약 | 적합성 |
|---|---|---|---|
| Astro + TypeScript + React Islands + MDX | 문서 중심 정적 생성, 빠른 배포, React 상호작용 결합 | 동적 관리자·회원 기능 별도 백엔드 필요 | **1순위 추천** |
| Next.js + TypeScript (정적 내보내기) | React 생태계, 페이지/상호작용 확장 | 정적 내보내기 시 서버 기능 제한; 동적 기능 분리 필요 | 2순위 |
| Docusaurus + React | 기술 문서 도구·검색 구조 수월 | 고도화된 제품 홈·관리자 UX 맞춤 개발량 | 3순위 |
| 완전 서버 렌더링 프레임워크 | 서버 권한·데이터 연결 통합 쉬움 | 상시 비용/운영 관리가 증가할 수 있음 | 비용 검토 후 보류 |

## 우선 아키텍처 (승인 전 제안)
- 콘텐츠/메인 UI: Astro + TS + MDX Content Collections, 필요한 구간에만 React.
- 시각: Tailwind CSS + 디자인 토큰/접근성 준수 컴포넌트. 테마(시스템/라이트/다크)와 정보 밀도(3단계)는 localStorage/회원 설정으로 유지.
- 통합 검색: 배포 시 생성되는 Pagefind 기반 정적 인덱스. 실제 인덱싱 대상은 `approved && published` 공개 파일만. 데이터 양·한국어 검색 품질 및 커스텀 태그 필터 확인.
- 배포: Cloudflare Pages 등 무료 정적 호스팅 후보. `pages.dev` 기본 도메인은 무료일 수 있지만 별도 커스텀 도메인은 일반적으로 별도 비용.
- 인증/DB: Supabase Auth + PostgreSQL 무료 계층을 1차 비교, 가입/정지/쿼터 제한 명시. user_id 기반 RLS와 관리자 권한 서버 검증.
- 관리자 편집: 인증 후 Supabase에 **draft/review/approval metadata** 저장. 검증·승인한 변경을 **보안된 서버 사이드 작업**으로 GitHub PR로 전달하여 정적 빌드 후 공개. `service_role`, GitHub 토큰은 클라이언트에서 절대 사용 금지. API/인프라 권한 승인이 없으면 로컬 export 및 PR 준비로 대체.
- 추천/답변: 초기에는 정적 검색 + 인용 가능한 발췌/템플릿 + 프롬프트 템플릿 빌더. 나중에 실제 LLM을 지원한다면 서버/Workers Edge Function에서 사용자 인증, 요청 제한, 예산, 로깅 최소화, 출처 고정, 프롬프트 인젝션 보호.
- 웹 실습: HTML/CSS/JS는 신뢰할 수 없는 내용이므로 격리된 iframe과 엄격 CSP에서 미리보기. 사용자 코드가 상위 사이트 인증정보, 저장소, 쿠키 등에 접근하지 못하도록 설계. 브라우저 Python은 별도의 Web Worker/필요 시 Pyodide 등을 비교하되 자원 고갈·무한루프·제3자 접근 제한 점검.
- 분석: 최소 수집·쿠키 없는 집계 중심. 제3자 분석 SDK는 프라이버시와 요금/약관을 검증한 뒤 선택.
- 업데이트: GitHub Actions 주간 일정 + 공식 변경로그/문서의 허용 범위 내 fetch/checksum/diff → 검토 대기 큐 또는 issue/PR 초안. 로봇 금지·TOS 위반 크롤링 금지, 불명확하면 수동 검토.

## 데이터 모델 초안
- `profiles(user_id PK, display_name?, created_at, preferences_json)` — 본인만 수정.
- `bookmarks(user_id, document_id, created_at)` — 복합키, 본인 RLS.
- `user_prompts(id, user_id, title, body, created_at, updated_at)` — 본인 RLS.
- `learning_progress(user_id, document_id, stage, completed_at)` — 본인 RLS.
- `content_drafts(id, slug, body, metadata, state, author_id, reviewer_id?, created_at, updated_at)` — 관리자 전용.
- `approval_audit(id, draft_id, actor_id, from_state, to_state, timestamp, note)` — 관리자 전용·변경 불가 로그.
- `source_watch(id, source_url, last_checked, etag?, last_hash?, status)` 및 `source_changes(id, source_id, detected_at, summary, review_state)` — 관리자 전용.
- `analytics_aggregate(day, page_group, count)` — PII 비식별 집계, 개인 추적 최소화.
※ 정확한 SQL/RLS와 관리자 권한 위임은 실제 프로젝트에서 위협 모델·테스트 후 결정. RLS 누락 시 출시 차단.

## 무료 사용의 현실적인 조건
- 정적 콘텐츠/검색/읽기·프롬프트 템플릿·브라우저 JS 실습은 상대적으로 서버 비용 없이 구현 가능.
- Supabase Free에는 사용량·프로젝트 유휴 중지 가능성이 존재. 원활한 동기화와 관리자 시스템의 연중무휴 SLA는 **무료로 보장되지 않음**.
- GitHub Actions의 공개 저장소 표준 호스티드 러너는 무료 정책이 있으나 공개 저장소가 콘텐츠 독점·비밀관리 요구와 충돌할 수 있다. 비공개 저장소의 무료 분/저장량은 별도 확인.
- 실제 LLM API의 무제한 무료 제공은 전제하지 않는다. 사용자 API 키를 브라우저에 보관하는 방식은 기본안으로 사용하지 않는다.
- 외부 코드 샌드박스, 유료 영상 저장, 저작물/이미지 구매, 도메인 등록은 승인 전 사용하지 않는다.

## 기술 선정 결정 절차
1. 대상 운영체제(Windows PowerShell), SEO, 정적 콘텐츠 128개, 검색, 로그인, 관리자, 가격/한도, 접근성, 학습 난이도 평가.
2. Astro·Next.js·Docusaurus에 같은 기준으로 1~5점 매기고 근거 링크 제시.
3. 추천안의 동작하는 최소 POC(검색+인증+관리자 스테이트)를 확인.
4. 위험 목록/비용 시나리오/무료 한도를 보고하고, 사용자에게 **전체 개발 계획 1회 승인** 요청.
5. 승인 후 일관된 설계를 ADR에 고정. 필요 없는 리플랫폼 금지.

## 공식 확인 링크
- https://docs.astro.build/en/guides/content-collections/
- https://docs.astro.build/en/guides/integrations-guide/react/
- https://pagefind.app/docs/
- https://developers.cloudflare.com/pages/platform/limits/
- https://supabase.com/docs/guides/database/postgres/row-level-security
- https://supabase.com/docs/guides/platform/free-project-pausing
- https://docs.github.com/en/actions/concepts/billing-and-usage
