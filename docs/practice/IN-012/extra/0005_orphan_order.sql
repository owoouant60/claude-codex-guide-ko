-- 일부러 틀린 마이그레이션: 없는 고객(999)의 주문 -> 문법 오류는 없지만 외래 키 점검에서 되돌려져야 한다
insert into orders(customer_id, amount_won) values (999, 5000);
