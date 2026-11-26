"""migrate.py 단위 테스트 (python -m unittest -v test_migrate)."""
from __future__ import annotations

import hashlib
import io
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import migrate as mg

HERE = Path(__file__).resolve().parent


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = mg.main(argv)
    return code, out.getvalue() + err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mig = self.dir / "migrations"
        shutil.copytree(HERE / "migrations", self.mig)
        self.db = self.dir / "app.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def up(self, *extra):
        return run(["up", "--db", str(self.db), "--dir", str(self.mig), "--create", *extra])

    def query(self, sql):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def add_extra(self, name):
        shutil.copy(HERE / "extra" / name, self.mig / name)


class Migrations(Base):
    def test_apply_all_and_rebuild_keeps_data(self):
        code, text = self.up()
        self.assertEqual(code, 0)
        self.assertEqual(self.query("pragma user_version"), [(4,)])
        self.assertEqual(self.query("select count(*) from customers"), [(3,)])
        self.assertEqual(self.query("select email from customers where id = 3"), [("unknown-3@example.invalid",)])
        cols = [r[1] for r in self.query("pragma table_info(orders)")]
        self.assertIn("amount_won", cols)
        self.assertEqual(self.query("pragma foreign_key_check"), [])  # 표를 다시 만든 뒤에도 외래 키가 맞다
        objs = self.query("select type, name from sqlite_schema where type in ('index','trigger','view') "
                          "and name not like 'sqlite_%' order by name")
        self.assertEqual(objs, [("trigger", "customers_email_lower"), ("index", "customers_name"), ("view", "v_customers")])
        con = sqlite3.connect(self.db)
        try:
            con.execute("insert into customers(name, email) values ('정가상', 'JUNG@EXAMPLE.COM')")
            con.commit()
            self.assertEqual(con.execute("select email from customers where name = '정가상'").fetchone(), ("jung@example.com",))
        finally:
            con.close()  # 다시 만든 트리거가 실제로 돈다
        self.assertEqual(self.up()[1].strip(), "적용할 것 없음 (DB 버전 4)")  # 다시 돌려도 아무 일 없음

    def test_dry_run_and_to(self):
        self.assertEqual(self.up("--to", "2")[0], 0)
        self.assertEqual(self.query("pragma user_version"), [(2,)])
        self.assertEqual(self.up("--to", "1")[0], 2)  # 되돌리기는 이 도구가 하지 않음(백업으로)

    def test_failed_migration_rolls_back_everything(self):
        self.up()
        self.add_extra("0005_add_audit_broken.sql")
        code, text = self.up()
        self.assertEqual(code, 1)
        self.assertIn("NOT NULL", text)
        self.assertEqual(self.query("pragma user_version"), [(4,)])
        self.assertEqual(self.query("select name from sqlite_master where name = 'audit_log'"), [])  # 만든 표도 사라짐
        self.assertEqual(self.query("select count(*) from schema_migrations"), [(4,)])

    def test_foreign_key_violation_rolls_back(self):
        self.up()
        self.add_extra("0005_orphan_order.sql")
        code, text = self.up()
        self.assertEqual(code, 1)
        self.assertIn("외래 키 위반 1건", text)
        self.assertEqual(self.query("select count(*) from orders where customer_id = 999"), [(0,)])

    def test_edited_applied_migration_is_refused(self):
        self.up()
        p = self.mig / "0002_add_phone.sql"
        p.write_bytes(p.read_bytes() + b"-- edited\n")
        code, text = run(["status", "--db", str(self.db), "--dir", str(self.mig)])
        self.assertEqual(code, 2)
        self.assertIn("0002_add_phone.sql의 내용이 바뀌었습니다", text)

    def test_backup_holds_previous_version(self):
        self.up("--to", "2")
        self.up()
        bak = self.dir / "app.sqlite.bak-v2"
        con = sqlite3.connect(bak)
        try:
            self.assertEqual(con.execute("pragma user_version").fetchone(), (2,))
            self.assertIn("amount", [r[1] for r in con.execute("pragma table_info(orders)")])
        finally:
            con.close()

    def test_bad_file_names_and_gaps(self):
        (self.mig / "0006_skip.sql").write_bytes(b"select 1;\n")
        self.assertEqual(self.up()[0], 2)  # 0005가 빠짐
        (self.mig / "0006_skip.sql").unlink()
        (self.mig / "0005 Bad Name.sql").write_bytes(b"select 1;\n")
        self.assertIn("형식이 아닙니다", self.up()[1])


class ReadOnlyAndGuards(Base):
    def digest(self):
        return hashlib.sha256(self.db.read_bytes()).hexdigest()

    def test_status_and_dry_run_do_not_touch_db(self):
        con = sqlite3.connect(self.db)  # 이 도구로 관리한 적 없는 기존 DB
        con.execute("create table notes(x)")
        con.commit()
        con.close()
        before = self.digest()
        code, text = run(["status", "--db", str(self.db), "--dir", str(self.mig)])
        self.assertEqual(code, 0)
        self.assertIn("적용 기록 없음", text)
        self.assertIn("드라이런", run(["up", "--db", str(self.db), "--dir", str(self.mig), "--dry-run"])[1])
        self.assertEqual(self.digest(), before)  # 파일 바이트가 그대로
        self.assertEqual(self.query("select name from sqlite_schema where name = 'schema_migrations'"), [])
        ro = mg.connect(self.db, write=False)  # 읽기 전용 연결은 쓰기를 SQLite가 막는다(이중 안전장치)
        try:
            with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
                ro.execute("create table x(y)")
        finally:
            ro.close()

    def test_missing_db_path_is_error_unless_create(self):
        for argv in (["status"], ["up", "--dry-run"], ["up"]):
            code, text = run([*argv, "--db", str(self.db), "--dir", str(self.mig)])
            self.assertEqual(code, 2, argv)
            self.assertIn("DB 파일이 없습니다", text)
        self.assertFalse(self.db.exists())  # 오타 경로에 빈 DB를 만들지 않는다
        self.assertEqual(self.up()[0], 0)

    def test_rebuild_that_forgets_to_recreate_is_refused(self):
        self.up("--to", "3")
        shutil.copy(HERE / "extra" / "0004_rebuild_forgot_recreate.sql", self.mig / "0004_customers_email_required.sql")
        code, text = self.up()
        self.assertEqual(code, 1)
        self.assertIn("사라짐: index customers_name, trigger customers_email_lower", text)
        self.assertEqual(self.query("pragma user_version"), [(3,)])
        self.assertEqual(len(self.query("select name from sqlite_schema where name = 'customers_name'")), 1)  # 되돌려져 남음

    def test_transaction_statements_in_file_are_rejected(self):
        self.up()
        self.add_extra("0005_has_commit.sql")
        code, text = self.up()
        self.assertEqual(code, 2)
        self.assertIn("트랜잭션 문(COMMIT)", text)
        self.assertEqual(self.query("select name from sqlite_schema where name like 't_%'"), [])
        self.assertEqual(mg.statements("create trigger x after insert on t begin select 1; end; select 2;"),
                         ["create trigger x after insert on t begin select 1; end;", "select 2;"])  # 트리거 본문은 나누지 않음

    def test_sqlite_self_rollback_is_reported_as_failure(self):
        self.up()
        self.add_extra("0005_self_rollback.sql")
        code, text = self.up()
        self.assertEqual(code, 1)  # 실행 오류(3)가 아니라 실패·되돌림(1)
        self.assertIn("실패 -> 되돌림", text)
        self.assertEqual(self.query("select name from sqlite_schema where name = 't_unique'"), [])

    def test_restore_from_backup_and_refuse_with_leftover_journal(self):
        self.up("--to", "2")
        self.up()
        bak = self.dir / "app.sqlite.bak-v2"
        wal = self.dir / "app.sqlite-wal"
        wal.write_bytes(b"leftover")
        code, text = run(["restore", "--db", str(self.db), "--from", str(bak)])
        self.assertEqual(code, 2)
        self.assertIn("app.sqlite-wal", text)
        wal.unlink()
        code, text = run(["restore", "--db", str(self.db), "--from", str(bak)])
        self.assertEqual(code, 0)
        self.assertEqual(self.query("pragma user_version"), [(2,)])


class LegacyPitfall(unittest.TestCase):
    def test_executescript_commits_first_in_legacy_mode(self):
        """기본(LEGACY) 트랜잭션 제어에서 BEGIN 뒤 executescript를 부르면 먼저 COMMIT 되어, 실패해도 앞부분이 남는다."""
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "legacy.sqlite"
            con = sqlite3.connect(db)  # autocommit 기본값 = LEGACY_TRANSACTION_CONTROL
            try:
                con.execute("create table t(x integer not null)")
                con.commit()
                con.execute("begin")
                with self.assertRaises(sqlite3.IntegrityError):
                    con.executescript("insert into t values (1); insert into t values (null);")
                con.rollback()
                self.assertEqual(con.execute("select count(*) from t").fetchone(), (1,))  # 되돌린다고 했는데 1행이 남음
            finally:
                con.close()


if __name__ == "__main__":
    unittest.main()
