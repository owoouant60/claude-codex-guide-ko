-- 일부러 틀린 파일: 안에 COMMIT이 있다 -> 도구가 읽을 때 입력 오류로 거부해야 한다
create table t_half(x integer);
commit;
create table t_after(y integer);
