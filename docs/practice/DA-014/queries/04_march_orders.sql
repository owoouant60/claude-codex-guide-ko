-- expect-search: orders
-- 3월 주문의 상태별 수(인덱스를 쓸 수 있는 범위 조건)
SELECT status, count(*) AS orders
FROM orders
WHERE order_date >= '2026-03-01' AND order_date < '2026-04-01'
GROUP BY status
ORDER BY status;
