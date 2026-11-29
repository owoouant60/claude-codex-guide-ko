-- 월별 결제 매출(paid만): 주문 수, 합계, 주문당 평균(원, 소수 첫째 자리)
SELECT substr(order_date, 1, 7) AS month,
       count(*) AS orders,
       sum(amount) AS revenue,
       round(avg(amount), 1) AS avg_order
FROM orders
WHERE status = 'paid'
GROUP BY month
ORDER BY month;
