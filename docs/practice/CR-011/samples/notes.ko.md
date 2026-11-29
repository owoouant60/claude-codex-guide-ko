# 샌드박스 메모

Codex는 샌드박스(sandbox)에서 명령을 실행합니다. 기본 권한 모드(permission mode)에서 Claude Code는 파일을 고치기 전에 묻습니다.

- 배우는 동안 승인 정책을 `on-request`로 둡니다.
- 작업 폴더를 작게 유지합니다.
- 설정 파일을 고치기 전에 [설정 문서](https://code.claude.com/docs/en/settings)를 읽습니다.

`codex --sandbox read-only`를 실행하면 읽기 전용 모드로 시작합니다.
