-- 일부러 틀린 마이그레이션: 표를 하나 만든 뒤 NOT NULL을 어긴다 -> 전체가 되돌려져야 한다
create table audit_log(id integer primary key, message text not null);
insert into audit_log(message) values ('ok');
insert into customers(name, email) values ('최가상', null);
