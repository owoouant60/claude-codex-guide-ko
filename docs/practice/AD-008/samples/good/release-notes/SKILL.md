---
name: release-notes
description: git 기록으로 릴리스 노트 초안을 만든다. 사용자가 "릴리스 노트", "변경 사항 정리"를 요청할 때 쓴다. 태그 만들기나 배포에는 쓰지 않는다.
license: MIT
compatibility: Python 3.11 이상과 git이 필요
metadata:
  version: "1.0"
---

# 릴리스 노트 초안

## 절차
1. `python scripts/collect_commits.py 이전태그`로 이전 태그 이후의 커밋 목록을 모은다.
2. [references/style.md](references/style.md)의 분류(추가·바뀜·고침)에 맞춰 묶는다.
3. 사용자에게 보이는 변화만 남기고, 내부 정리는 한 줄로 줄인다.
4. 초안만 만들어 보여 준다. 태그를 만들거나 배포하지 않는다.
