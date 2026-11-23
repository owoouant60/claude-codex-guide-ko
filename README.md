# Claude Code × Codex 활용 가이드 플랫폼 — 개발 지침 패키지

기준일: 2026-11-23 · 사용자 확정 요구사항 1~11단계 통합판 · 문서 버전 1.0

## 사용 방법 (Windows PowerShell)
1. 이 패키지의 `AGENTS.md`, `CLAUDE.md`, `docs/`, `prompts/`를 **신규 프로젝트 루트**에 복사한다.
2. Git 저장소를 생성하고, 이 문서들을 첫 커밋으로 보존한다. 본 문서 패키지는 앱 코드가 아니다.
3. Claude Code 또는 Codex를 프로젝트 루트에서 열고 `prompts/00_MASTER_KICKOFF.md`를 그대로 전달한다.
4. AI가 `docs/ARCHITECTURE.md`를 바탕으로 기술 대안을 비교하고 구현 계획을 제안하면, **초기 전체 계획을 한 번 승인**한다.
5. 승인 이후 AI는 승인 범위 안에서 프로토타입부터 자율 구현한다. 유료 리소스, 데이터 삭제, 비밀정보 변경, 프로덕션 배포, PR 병합은 별도 승인이다.
6. 이어서 `prompts/01`~`07`을 필요한 순서대로 전달한다. AI가 단계별 기록을 실제 저장소에 남기도록 한다.
7. 콘텐츠 작성에는 `prompts/CONTENT_AUTHOR.md`와 `docs/CONTENT_BACKLOG.md`를 적용한다. 목록의 128개 **제목**은 완료된 가이드가 아니다.

## 문서 지도
- `AGENTS.md`: Codex가 읽는 프로젝트 입구
- `CLAUDE.md`: Claude Code가 읽는 프로젝트 입구
- `docs/AGENT_CORE.md`: 공통 개발 규칙, 권한 및 보고
- `docs/PRODUCT_REQUIREMENTS.md`: 확정된 기능, UX, 운영 정책 및 수용 기준
- `docs/ARCHITECTURE.md`: 비교해야 할 기술 대안, 제안 아키텍처, 0원 운영 제약
- `docs/CONTENT_STANDARD.md`: 128개 가이드의 글 구조·메타데이터·출처·검증 기준
- `docs/CONTENT_BACKLOG.md`: 8개 분야 × 16개 = 128개 계획 주제
- `docs/EXECUTION_PLAN.md`: 전체 시제품 → 고도화 → 검증 및 공개 단계
- `docs/QUALITY_RELEASE.md`: 기능·보안·접근성·성능·출처 검증 게이트
- `prompts/00_MASTER_KICKOFF.md`: **처음 실행할 마스터 프롬프트**
- `prompts/01`~`07`: 단계별 실행 지시문
- `prompts/CONTENT_AUTHOR.md`: 상세 가이드 작성 프롬프트
- `prompts/CROSS_REVIEW.md`: 다른 AI가 코드·콘텐츠를 독립 검토할 때 사용

## 설계상 중요한 구분
- 전체 기능을 시제품에 보여주는 것과 실제 서비스 수준으로 안정적으로 운영하는 것은 다르다.
- 미구현 기능·모의 데이터·템플릿 기반 답변·실행 미검증 예제는 정확하게 라벨링한다.
- 128개 문서 목록 ≠ 128개 검증 완료 문서. 정식 공개는 필수 검증 게이트 통과 후.
- 월 운영비 0원은 **목표**이며 무료 한도, 인프라 일시 정지, API 비용을 항상 검토한다.
- 별도 GitHub 저장소, 계정, API 키, 호스팅 계정, 도메인, AI API 이용료는 이 문서에 포함되지 않는다.

## 관련 공식 자료 (기술 확인용)
- Claude Code 프로젝트 지침: https://support.claude.com/en/articles/14553240-give-claude-context-claude-md-and-better-prompts
- Codex 프로젝트 지침: https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex
- Astro 콘텐츠 컬렉션: https://docs.astro.build/en/guides/content-collections/
- Pagefind: https://pagefind.app/docs/
- Cloudflare Pages 제한: https://developers.cloudflare.com/pages/platform/limits/
- Supabase RLS: https://supabase.com/docs/guides/database/postgres/row-level-security
- Supabase 무료 프로젝트 중지: https://supabase.com/docs/guides/platform/free-project-pausing
- GitHub Actions 과금: https://docs.github.com/en/actions/concepts/billing-and-usage

기술 공식 문서의 현재 내용을 각 개발 단계 시작 시 다시 검증해야 한다.
