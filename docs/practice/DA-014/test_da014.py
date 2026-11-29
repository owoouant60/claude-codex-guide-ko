"""DA-014 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_da014

분석 쿼리의 결과를 SQL과 따로 Python으로 CSV에서 다시 계산해 맞춰 본다. DB는 임시 폴더에만 만든다.
"""
from __future__ import annotations

import contextlib
import csv
import io
import shutil
import sqlite3
import tempfile
import unittest
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import sqlitelab as sl

HERE = Path(__file__).resolve().parent
SHOP, BAD, QUERIES = HERE / "samples" / "shop", HERE / "samples" / "bad", HERE / "queries"


def run(*args: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sl.main(list(args))
    return code, out.getvalue() + err.getvalue()


def r1(x: Decimal) -> str:
    """SQLite round(x, 1)과 같은 꼴(반올림, 실수 글자)."""
    return str(float(x.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)))


def python_answers() -> dict[str, list[list[str]]]:
    """SQL을 쓰지 않고 CSV에서 바로 계산한 기대값."""
    with open(SHOP / "orders.csv", encoding="utf-8") as f:
        orders = list(csv.DictReader(f))
    with open(SHOP / "customers.csv", encoding="utf-8") as f:
        region = {c["id"]: (c["region"] or "(없음)") for c in csv.DictReader(f)}
    paid = [o for o in orders if o["status"] == "paid"]
    months = defaultdict(list)
    for o in paid:
        months[o["order_date"][:7]].append(int(o["amount"]))
    monthly = [[m, str(len(v)), str(sum(v)), r1(Decimal(sum(v)) / len(v))] for m, v in sorted(months.items())]
    running, acc = [], 0
    for o in sorted(paid, key=lambda o: (o["order_date"], int(o["id"]))):
        acc += int(o["amount"])
        running.append([o["id"], o["order_date"], o["amount"], str(acc)])
    total = sum(int(o["amount"]) for o in paid)
    rev = defaultdict(int)
    for o in paid:
        rev[region[o["customer_id"]]] += int(o["amount"])
    share = [[r, str(v), r1(Decimal(100) * v / total)] for r, v in sorted(rev.items(), key=lambda kv: (-kv[1], kv[0]))]
    march = defaultdict(int)
    for o in orders:
        if "2026-03-01" <= o["order_date"] < "2026-04-01":
            march[o["status"]] += 1
    cnt, ref = defaultdict(int), defaultdict(int)
    for o in orders:
        if o["status"] in ("paid", "refunded"):
            cnt[region[o["customer_id"]]] += 1
            ref[region[o["customer_id"]]] += o["status"] == "refunded"
    refund = [[r, str(cnt[r]), str(ref[r]), r1(Decimal(100) * ref[r] / cnt[r])] for r in sorted(cnt)]
    return {"01_monthly_revenue": monthly, "02_running_total": running, "03_region_share": share,
            "04_march_orders": [[s, str(n)] for s, n in sorted(march.items())], "05_refund_rate": refund}


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)
        self.db = self.t / "shop.db"

    def tearDown(self):
        self._t.cleanup()

    def loaded(self) -> Path:
        self.assertEqual(run("load", str(self.db), "--data", str(SHOP))[0], 0)
        return self.db

    def rows(self, sql: str):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()


class Load(Base):
    def test_load_shop(self):
        code, out = run("load", str(self.db), "--data", str(SHOP))
        self.assertEqual((code, "넣음: customers 6줄 · orders 24줄" in out), (0, True), out)
        self.assertEqual(self.rows("SELECT DISTINCT typeof(amount) FROM orders"), [("integer",)])  # 글자 '12000'도 STRICT가 정수로
        self.assertEqual(self.rows("SELECT region FROM customers WHERE id = 5"), [(None,)])  # 빈 칸은 NULL
        self.assertEqual(self.rows("SELECT name FROM sqlite_schema WHERE type = 'index' ORDER BY name"),
                         [("idx_orders_customer",), ("idx_orders_date",)])

    def test_bad_rows_roll_back_everything(self):
        code, out = run("load", str(self.db), "--data", str(BAD))
        self.assertEqual(code, 2, out)
        self.assertFalse(self.db.exists())  # 되돌리고 빈 DB 파일도 남기지 않음
        want = {26: "FOREIGN KEY constraint failed", 27: "order_date_iso", 28: "cannot store TEXT value in INTEGER column orders.amount",
                29: "qty_positive", 30: "status_known", 31: "UNIQUE constraint failed: orders.id", 32: "order_date_iso"}
        for line, reason in want.items():
            self.assertRegex(out, rf"orders\.csv {line}번째 줄: [^\n]*{reason}")
        self.assertIn("문제 있는 줄 7개", out)

    def test_rejects_file_keeps_good_rows(self):
        rej = self.t / "rejects.csv"
        code, out = run("load", str(self.db), "--data", str(BAD), "--rejects", str(rej))
        self.assertEqual((code, "거절 7줄" in out), (1, True), out)
        with open(rej, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([int(r["line"]) for r in rows], [26, 27, 28, 29, 30, 31, 32])
        self.assertEqual(self.rows("SELECT count(*), max(id) FROM orders"), [(24, 24)])
        self.assertEqual(self.rows("SELECT amount FROM orders WHERE id = 3"), [(8000,)])  # 겹친 id의 뒤 줄은 들어가지 않음

    def test_input_errors(self):
        self.loaded()
        before = self.db.read_bytes()
        code, out = run("load", str(self.db), "--data", str(SHOP))
        self.assertEqual((code, "DB가 이미 있음" in out, self.db.read_bytes() == before), (2, True, True))  # 덮어쓰지 않음
        d = self.t / "d"
        shutil.copytree(SHOP, d)
        (d / "orders.csv").write_text("id,customer,order_date,amount,qty,status\n", encoding="utf-8")
        code, out = run("load", str(self.t / "x.db"), "--data", str(d))
        self.assertEqual((code, "열 이름이" in out, (self.t / "x.db").exists()), (2, True, False))
        (d / "orders.csv").write_text("id,customer_id,order_date,amount,qty,status\n1,1,2026-01-05,12000\n", encoding="utf-8")
        self.assertIn("칸 수가 4개", run("load", str(self.t / "x.db"), "--data", str(d))[1])


class Report(Base):
    def test_results_match_python(self):
        self.loaded()
        con = sl.connect_ro(self.db)
        try:
            for name, want in python_answers().items():
                cols, got = sl.run_query(con, QUERIES / f"{name}.sql")
                self.assertEqual(got, want, name)
        finally:
            con.close()

    def test_snapshots_and_read_only(self):
        self.loaded()
        exp = self.t / "expected"
        self.assertEqual(run("report", str(self.db), "--queries", str(QUERIES), "--expected", str(exp), "--update")[0], 0)
        code, out = run("report", str(self.db), "--queries", str(QUERIES), "--expected", str(exp))
        self.assertEqual((code, out.count("기대값과 같음")), (0, 5), out)
        f = exp / "01_monthly_revenue.csv"
        f.write_text(f.read_text(encoding="utf-8").replace("21333.3", "21333.4"), encoding="utf-8", newline="")
        code, out = run("report", str(self.db), "--queries", str(QUERIES), "--expected", str(exp))
        self.assertEqual((code, "기대값과 다름(3번째 줄: 기대 2026-02,6,128000,21333.4 · 실제 2026-02,6,128000,21333.3)" in out), (1, True), out)
        self.assertIn("21333.4", f.read_text(encoding="utf-8"))  # --update 없이는 기대값을 고치지 않음
        (exp / "05_refund_rate.csv").unlink()
        self.assertIn("기대값 파일 없음", run("report", str(self.db), "--queries", str(QUERIES), "--expected", str(exp))[1])
        q = self.t / "q"
        q.mkdir()
        (q / "x.sql").write_text("DELETE FROM orders", encoding="utf-8")
        code, out = run("report", str(self.db), "--queries", str(q))
        self.assertEqual((code, "readonly" in out), (2, True), out)  # 분석 쿼리는 자료를 바꾸지 못함
        self.assertEqual(self.rows("SELECT count(*) FROM orders"), [(24,)])
        (q / "x.sql").write_text("SELECT 1; SELECT 2", encoding="utf-8")
        self.assertEqual(run("report", str(self.db), "--queries", str(q))[0], 2)  # 한 파일에 한 문장


class Plan(Base):
    def test_expect_search(self):
        self.loaded()
        code, out = run("plan", str(self.db), "--queries", str(QUERIES))
        self.assertEqual((code, "SEARCH orders USING INDEX idx_orders_date" in out), (0, True), out)
        q = self.t / "q"
        q.mkdir()
        (q / "m.sql").write_text("-- expect-search: orders\nSELECT count(*) FROM orders WHERE substr(order_date, 1, 7) = '2026-03'\n",
                                 encoding="utf-8")
        code, out = run("plan", str(self.db), "--queries", str(q))
        self.assertEqual((code, "위반: orders" in out), (1, True), out)


class Demo(unittest.TestCase):
    def test_all_pitfalls_shown(self):
        code, out = run("demo")
        self.assertEqual(code, 0, out)
        self.assertIn("결과: 함정 8개 중 8개", out)
        for text in ("avg = 10000.0", "1/3 = 0", "누적 [30000, 30000, 35000]", "PRAGMA foreign_keys = 0", "['10', '100', '9']"):
            self.assertIn(text, out)


class Cli(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run("--help")[0], 0)
        self.assertEqual(run("load")[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("DB가 없음", run("report", str(Path(tmp) / "없음.db"), "--queries", str(QUERIES))[1])
            self.assertIn("쿼리 폴더가 없음", run("plan", str(Path(tmp) / "a.db"), "--queries", str(Path(tmp) / "없음"))[1])
            self.assertIn("--expected 폴더가 필요", run("report", str(Path(tmp) / "a.db"), "--queries", str(QUERIES), "--update")[1])


if __name__ == "__main__":
    unittest.main()
