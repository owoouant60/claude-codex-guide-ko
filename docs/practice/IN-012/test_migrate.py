"""migrate.py 단위 테스트 (python -m unittest -v test_migrate)."""
from __future__ import annotations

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


class Migrations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mig = self.dir / "migrations"
        shutil.copytree(HERE / "migrations", self.mig)
        self.db = self.dir / "app.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def up(self, *extra):
        return run(["up", "--db", str(self.db), "--dir", str(self.mig), *extra])

    def query(self, sql):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def add_extra(self, name):
        shutil.copy(HERE / "extra" / name, self.mig / name)

    def test_apply_all_and_rebuild_keeps_data(self):
        code, text = self.up()
        self.assertEqual(code, 0)
        self.assertEqual(self.query("pragma user_version"), [(4,)])
        self.assertEqual(self.query("select count(*) from customers"), [(3,)])
        self.assertEqual(self.query("select email from customers where id = 3"), [("unknown-3@example.invalid",)])
        cols = [r[1] for r in self.query("pragma table_info(orders)")]
        self.assertIn("amount_won", cols)
        self.assertEqual(self.query("pragma foreign_key_check"), [])  # 표를 다시 만든 뒤에도 외래 키가 맞다
        self.assertEqual(self.up()[1].strip(), "적용할 것 없음 (DB 버전 4)")  # 다시 돌려도 아무 일 없음

    def test_dry_run_and_to(self):
        self.assertIn("드라이런", self.up("--dry-run")[1])
        self.assertFalse(self.db.exists() and self.query("pragma user_version") != [(0,)])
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
