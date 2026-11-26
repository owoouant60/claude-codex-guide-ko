-- ALTER TABLE로 못 하는 변경(email을 NOT NULL·UNIQUE로): 새 표 만들기 -> 복사 -> 옛 표 삭제 -> 새 표 이름 바꾸기
-- (SQLite ALTER TABLE 문서 8절 순서. 옛 표 이름부터 바꾸면 트리거·뷰·외래 키 참조가 깨질 수 있다고 문서가 경고)
create table new_customers(
  id integer primary key,
  name text not null,
  email text not null unique,
  phone text
);
insert into new_customers(id, name, email, phone)
  select id, name, coalesce(email, 'unknown-' || id || '@example.invalid'), phone from customers;
drop table customers;
alter table new_customers rename to customers;
