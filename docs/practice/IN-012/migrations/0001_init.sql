-- 처음 스키마와 예시 데이터(가상). customers에는 인덱스·트리거·뷰가 딸려 있다(0004에서 다시 만들어야 함)
create table customers(
  id integer primary key,
  name text not null,
  email text
);
create index customers_name on customers(name);
create trigger customers_email_lower after insert on customers
begin
  update customers set email = lower(email) where id = new.id;
end;
create view v_customers as select id, name from customers;
create table orders(
  id integer primary key,
  customer_id integer not null references customers(id),
  amount integer not null
);
insert into customers(id, name, email) values (1, '김가상', 'kim@example.com'), (2, '이가상', 'lee@example.com'), (3, '박가상', null);
insert into orders(customer_id, amount) values (1, 12000), (1, 8000), (2, 30000);
