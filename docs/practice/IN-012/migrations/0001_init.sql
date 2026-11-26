-- 처음 스키마와 예시 데이터(가상)
create table customers(
  id integer primary key,
  name text not null,
  email text
);
create table orders(
  id integer primary key,
  customer_id integer not null references customers(id),
  amount integer not null
);
insert into customers(id, name, email) values (1, '김가상', 'kim@example.com'), (2, '이가상', 'lee@example.com'), (3, '박가상', null);
insert into orders(customer_id, amount) values (1, 12000), (1, 8000), (2, 30000);
