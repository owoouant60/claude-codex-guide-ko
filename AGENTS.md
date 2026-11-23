# Codex 프로젝트 지침

이 프로젝트는 입문~전문가를 위한 Claude Code·OpenAI Codex 전문 활용 가이드 플랫폼이다.

**작업 시작 시 반드시 읽을 파일(우선순위 순):**
1. `docs/AGENT_CORE.md` — 공통 규칙과 권한 경계
2. `docs/PRODUCT_REQUIREMENTS.md` — 확정 요구사항
3. `docs/ARCHITECTURE.md` — 기술 대안과 운영 비용 제약
4. `docs/EXECUTION_PLAN.md` — 현재 단계와 완료 기준
5. 콘텐츠 관련 작업 시 `docs/CONTENT_STANDARD.md`, `docs/CONTENT_BACKLOG.md`
6. 배포 또는 PR 검토 시 `docs/QUALITY_RELEASE.md`

우선순위: 현재 사용자의 명시적 새 지시 > 공통 규칙/요구사항 > 승인된 실행 계획 > 코드에 존재하는 관례. 불명확하거나 충돌하면 사실과 제안을 구분해 문서화한다.

개발은 Windows PowerShell을 기준으로 하며, 승인된 전체 계획 아래 자율적으로 시제품을 구현한다. 유료 서비스, 계정 연결, 비밀정보 접근, 데이터 파괴, 실서비스 공개 및 PR 병합에는 별도 명시적 승인이 필요하다.

**필수:** 검증하지 않은 내용을 완료했다고 주장하지 말고, 새 작업을 할 때 현재 상태·남은 문제·증거를 저장소에 남긴다. 코드와 문서에 비밀 키를 커밋하지 않는다.
