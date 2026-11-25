파이프라인 검사(scripts/check-content.mjs 등) 단위·음성 테스트용 가짜 가이드 모음. 실제 가이드가 아니다.
- good/          검사를 통과해야 하는 정상 문서 3개(공개·검토 중·초안)
- bad-*/         일부러 규칙을 어긴 문서. 각 폴더는 검사가 '실패'로 잡아야 한다(tests/unit/pipeline-cli.test.ts).
