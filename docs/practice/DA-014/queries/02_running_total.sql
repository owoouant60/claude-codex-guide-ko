-- 결제 매출의 누적 합계(같은 날 주문도 한 줄씩 - ROWS 틀)
SELECT id, order_date, amount,
       sum(amount) OVER (ORDER BY order_date, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running
FROM orders
WHERE status = 'paid'
ORDER BY order_date, id;
