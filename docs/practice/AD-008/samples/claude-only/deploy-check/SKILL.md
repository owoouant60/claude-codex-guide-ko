---
name: deploy-check
description: 배포 전에 작업 트리와 시험 상태를 확인할 때 쓴다. 배포 자체는 하지 않는다.
disable-model-invocation: true
context: fork
allowed-tools: Bash(git status *) Bash(git branch *)
---
## 현재 상태
- 브랜치: !`git branch --show-current`
- 바뀐 파일: !`git status --short`

$ARGUMENTS 환경에 배포해도 되는지 위 결과로 판단해 보고한다. 배포 명령은 실행하지 않는다.
