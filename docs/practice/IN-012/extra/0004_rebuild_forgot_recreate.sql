-- 일부러 틀린 0004: 8·9단계(다시 만들기)를 빠뜨림 -> 도구가 '사라짐'으로 거부하고 되돌려야 한다
drop view v_customers;
create table new_customers(id integer primary key, name text not null, email text not null unique, phone text);
insert into new_customers(id, name, email, phone)
  select id, name, coalesce(email, 'unknown-' || id || '@example.invalid'), phone from customers;
drop table customers;
alter table new_customers rename to customers;
