# HTTP 캐시 퀴즈 (예시, MIT)

IN-015(성능·캐시 최적화)를 읽은 뒤 풀어 보는 예시 문제입니다.

## [q-no-cache] Cache-Control: no-cache 의 뜻은?
- [ ] 응답을 저장하지 않는다
- [x] 저장할 수 있지만, 쓰기 전에 원 서버에 확인해야 한다
- [ ] 5분 동안 확인 없이 쓴다
해설: 저장을 막는 것은 no-store입니다. no-cache는 확인 전에는 쓰지 말라는 뜻입니다(RFC 9111 5.2.2.4).
태그: http, cache

## [q-304] 바뀌지 않았다는 뜻의 HTTP 상태 코드는? (숫자만)
정답: 304 | 304 Not Modified
해설: 304 응답에는 본문이 없습니다.
태그: http

## [q-validators] 조건부 요청에 쓰는 요청 헤더를 모두 고르세요.
- [x] If-None-Match
- [ ] Cache-Control
- [x] If-Modified-Since
- [ ] Vary
해설: ETag는 If-None-Match로, Last-Modified는 If-Modified-Since로 보냅니다.
태그: http, cache

## [q-immutable] 이름에 내용 해시가 든 파일에 붙이기 좋은 지시어는?
- [ ] no-store
- [x] immutable
해설: 내용이 바뀌면 이름이 바뀌므로, 신선한 동안 바뀌지 않는다고 알려도 됩니다(RFC 8246).
태그: cache

## [q-vary] gzip 응답에 함께 보내야 하는 응답 헤더는? (헤더 이름만)
정답: Vary | Vary: Accept-Encoding
해설: Accept-Encoding에 따라 응답이 달라지므로 Vary에 적습니다.
태그: http, gzip
