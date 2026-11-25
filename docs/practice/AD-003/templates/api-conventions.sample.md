# API 규칙 (상세)

- URL은 복수형 명사: `/tasks`, `/tasks/{id}`
- 날짜·시간은 ISO 8601 UTC 문자열로 주고받는다.
- 페이지 나누기는 `?cursor=...&limit=50`(최대 100)을 쓴다.
