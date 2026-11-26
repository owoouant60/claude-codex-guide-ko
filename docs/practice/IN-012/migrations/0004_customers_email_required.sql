-- ALTER TABLE로 못 하는 변경(email을 NOT NULL·UNIQUE로): SQLite ALTER TABLE 문서 8절의 12단계 중 파일이 맡는 부분.
-- (1·2·10·11·12단계 = 외래 키 끄기·트랜잭션·foreign_key_check·커밋·외래 키 켜기는 도구가 한다)
-- 3단계(작성할 때 미리): select type, sql from sqlite_schema where tbl_name='customers'; 로 딸린 인덱스·트리거·뷰를 확인
--   -> index customers_name, trigger customers_email_lower, view v_customers
-- 9단계(앞부분): customers를 쓰는 뷰를 먼저 지운다(남겨 두면 이름 바꾸기에서 'error in view' 실패)
drop view v_customers;
-- 4·5단계: 새 형식의 표를 만들고 데이터를 옮긴다
create table new_customers(
  id integer primary key,
  name text not null,
  email text not null unique,
  phone text
);
insert into new_customers(id, name, email, phone)
  select id, name, coalesce(email, 'unknown-' || id || '@example.invalid'), phone from customers;
-- 6·7단계: 옛 표를 지우고(딸린 인덱스·트리거도 함께 사라짐) 새 표 이름을 바꾼다. 옛 표 이름부터 바꾸지 않는다(문서 경고)
drop table customers;
alter table new_customers rename to customers;
-- 8단계: 인덱스·트리거를 다시 만든다 / 9단계(뒷부분): 뷰를 다시 만든다
create index customers_name on customers(name);
create trigger customers_email_lower after insert on customers
begin
  update customers set email = lower(email) where id = new.id;
end;
create view v_customers as select id, name from customers;
