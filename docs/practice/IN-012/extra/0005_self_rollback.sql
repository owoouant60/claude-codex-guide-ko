-- SQLite가 스스로 트랜잭션을 되돌리는 경우(INSERT OR ROLLBACK 충돌) -> 실패·되돌림(종료 코드 1)으로 보고해야 한다
create table t_unique(a integer unique);
insert into t_unique values (1);
insert or rollback into t_unique values (1);
