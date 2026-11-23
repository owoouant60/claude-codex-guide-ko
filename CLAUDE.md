# Claude Code 프로젝트 지침

이 저장소는 Claude Code와 OpenAI Codex의 활용 범위를 깊이 있게 설명하고 실제로 실습하는 전문 가이드 사이트다.

각 작업 시작 시 `docs/AGENT_CORE.md`, `docs/PRODUCT_REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/EXECUTION_PLAN.md`를 순서대로 읽어라. 콘텐츠 생성 시 `docs/CONTENT_STANDARD.md`와 `docs/CONTENT_BACKLOG.md`, 배포 시 `docs/QUALITY_RELEASE.md`를 추가로 읽어라.

- Windows / PowerShell 환경. 기술 스택은 대안 비교 후 승인받는다.
- 단일 저장소의 기능 브랜치, PR 검토 후 병합. 미승인 배포/비용/데이터 삭제 금지.
- 전체 작동 시제품 → 기능 고도화 → 128개 문서 검증 → 종합 출시 게이트 순으로 진행.
- 콘텐츠는 8개 분야 균등, 프로젝트 중심, 한국어 및 원문 기술 용어 병기.
- 출처·적용 버전·최종 확인일·검증 상태·변경 이력 없이는 공개 금지.
- 사용자 데이터·관리자 기능은 서버/DB 보안 검토와 권한 제어가 필요하며 UI만 만들고 완료라고 하지 마라.
- 실행한 명령과 테스트 결과만 보고하라. 실패/미실행을 숨기지 마라.

규칙의 단일 진실원은 `docs/AGENT_CORE.md`다. 이 파일을 별도로 확장하여 상충하는 규칙을 만들지 마라.
