-- 지역별 환불률(%) = 환불 수 / (결제 + 환불 수), 취소는 뺌
SELECT coalesce(c.region, '(없음)') AS region,
       count(*) AS orders,
       sum(o.status = 'refunded') AS refunded,
       round(100.0 * sum(o.status = 'refunded') / count(*), 1) AS refund_pct
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.status IN ('paid', 'refunded')
GROUP BY 1
ORDER BY 1;
