-- 지역별 결제 매출과 비율(%) - 지역이 비어 있는 고객은 '(없음)'
SELECT coalesce(c.region, '(없음)') AS region,
       sum(o.amount) AS revenue,
       round(100.0 * sum(o.amount) / (SELECT sum(amount) FROM orders WHERE status = 'paid'), 1) AS share_pct
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'paid'
GROUP BY 1
ORDER BY revenue DESC, region;
