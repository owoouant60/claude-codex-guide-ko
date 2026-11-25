# CSV 품질 보고서: orders_sample.csv

- 인코딩: utf-8-sig · 구분자: ',' · 열 8개 · 데이터 행 16개
- 결과: ERROR 10 · WARN 4 · INFO 2

| 수준 | 규칙 | 내용 | 행(레코드 번호) |
|---|---|---|---|
| ERROR | field-count | 필드 개수가 헤더와 다른 행 2개 (헤더 8개, 이 행 9개 등) | 15, 16 |
| ERROR | duplicate-key | 키 order_id='A-1003'가 2번 나옵니다. | 4, 5 |
| ERROR | duplicate-key | 키 order_id='A-1005'가 2번 나옵니다. | 6, 7 |
| ERROR | schema-required | customer: 값 없음: '' - 1건 | 8 |
| ERROR | schema-value | order_date: 날짜 형식(%Y-%m-%d) 아님 또는 없는 날짜: '2026-13-01' - 2건 | 9, 10 |
| ERROR | schema-value | quantity: 최솟값 1 미만: '-2' - 1건 | 11 |
| ERROR | schema-value | unit_price: 숫자가 아님: '12,000' (천 단위 쉼표?) - 1건 | 12 |
| ERROR | schema-value | region: 허용값 아님: 'Gwangju' (허용: Seoul, Busan, Daegu, Incheon) - 1건 | 13 |
| ERROR | schema-required | status: 값 없음: 'NA' - 1건 | 14 |
| ERROR | schema-value | order_id: 형식(정규식 ^A-\d{4}$) 불일치: '1016' - 1건 | 18 |
| WARN | header-whitespace | 열 이름 앞뒤 공백: ' customer' -> 'customer'로 비교합니다. |  |
| WARN | blank-row | 빈 행 1개 | 17 |
| WARN | duplicate-row | 앞 행과 완전히 같은 행 1개 | 7 |
| WARN | value-whitespace | region: 값 앞뒤 공백 1건 | 11 |
| INFO | bom | UTF-8 BOM이 있습니다(Excel 'CSV UTF-8' 저장 파일에서 흔함). utf-8-sig로 읽었습니다. |  |
| INFO | multiline | 따옴표 안 줄바꿈이 있는 행 1개 (newline=''로 읽어야 한 레코드로 해석됨) | 3 |

## 열별 결측(빈 값·NA·null·-)

| 열 | 결측 |
|---|---|
| order_id | 0 |
| order_date | 0 |
| customer | 1 |
| region | 0 |
| quantity | 0 |
| unit_price | 0 |
| status | 1 |
| memo | 13 |
