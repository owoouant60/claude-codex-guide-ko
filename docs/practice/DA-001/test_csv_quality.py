"""csv_quality.py 단위 테스트 (python -m unittest -v test_csv_quality)."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import csv_quality as cq
import make_samples

HERE = Path(__file__).resolve().parent


def rows_of(report: cq.Report, rule: str, contains: str = "") -> list[int]:
    out: list[int] = []
    for i in report.issues:
        if i.rule == rule and contains in i.message:
            out += i.rows
    return sorted(out)


class FlawedSample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        make_samples.main()
        schema = json.loads((HERE / "samples" / "orders_schema.json").read_text(encoding="utf-8"))
        cls.r = cq.analyze(HERE / "samples" / "orders_sample.csv", schema)

    def test_bom_and_records(self):
        self.assertEqual(self.r.encoding, "utf-8-sig")
        self.assertEqual(self.r.records, 16)

    def test_header_whitespace(self):
        self.assertTrue(any(i.rule == "header-whitespace" and "' customer'" in i.message for i in self.r.issues))

    def test_multiline_record_is_one_record(self):
        self.assertEqual(rows_of(self.r, "multiline"), [3])

    def test_duplicate_keys_and_rows(self):
        self.assertEqual(rows_of(self.r, "duplicate-key", "A-1003"), [4, 5])
        self.assertEqual(rows_of(self.r, "duplicate-key", "A-1005"), [6, 7])
        self.assertEqual(rows_of(self.r, "duplicate-row"), [7])

    def test_required(self):
        self.assertEqual(rows_of(self.r, "schema-required", "customer"), [8])
        self.assertEqual(rows_of(self.r, "schema-required", "status"), [14])

    def test_value_rules(self):
        self.assertEqual(rows_of(self.r, "schema-value", "order_date"), [9, 10])
        self.assertEqual(rows_of(self.r, "schema-value", "quantity"), [11])
        self.assertEqual(rows_of(self.r, "schema-value", "unit_price"), [12])
        self.assertEqual(rows_of(self.r, "schema-value", "region"), [13])
        self.assertEqual(rows_of(self.r, "schema-value", "order_id"), [18])

    def test_structure(self):
        self.assertEqual(rows_of(self.r, "field-count"), [15, 16])
        self.assertEqual(rows_of(self.r, "blank-row"), [17])
        self.assertEqual(rows_of(self.r, "value-whitespace", "region"), [11])

    def test_exit_code(self):
        self.assertEqual(cq.main([str(HERE / "samples" / "orders_sample.csv"),
                                  "--schema", str(HERE / "samples" / "orders_schema.json"),
                                  "--out", str(Path(tempfile.gettempdir()) / "da001-report.md")]), 1)


class CleanSample(unittest.TestCase):
    def test_clean_passes(self):
        make_samples.main()
        schema = json.loads((HERE / "samples" / "orders_schema.json").read_text(encoding="utf-8"))
        r = cq.analyze(HERE / "samples" / "orders_clean.csv", schema)
        self.assertEqual((r.count("ERROR"), r.count("WARN")), (0, 0), [str(i) for i in r.issues])
        self.assertEqual(r.records, 4)


class ExitCodes(unittest.TestCase):
    """0 정상 / 1 데이터 ERROR / 2 인수 오류 / 3 실행 오류 (검토 2026-11-25 DA-001 M-1)"""

    def quiet(self, argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return cq.main(argv)

    def test_missing_file_is_run_error(self):
        self.assertEqual(self.quiet([str(HERE / "samples" / "no_such_file.csv")]), 3)

    def test_bad_schema_json_is_run_error(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "schema.json"
            bad.write_text("{ not json", encoding="utf-8")
            self.assertEqual(self.quiet([str(HERE / "samples" / "orders_clean.csv"), "--schema", str(bad)]), 3)

    def test_internal_exception_is_run_error(self):
        with mock.patch.object(cq, "analyze", side_effect=RuntimeError("boom")):
            self.assertEqual(self.quiet([str(HERE / "samples" / "orders_clean.csv")]), 3)

    def test_bad_argument_is_2(self):
        with self.assertRaises(SystemExit) as cm, redirect_stderr(io.StringIO()):
            cq.main(["--no-such-option"])
        self.assertEqual(cm.exception.code, 2)


class EncodingAndDelimiter(unittest.TestCase):
    def test_cp949_is_warned(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "legacy.csv"
            p.write_bytes("이름,점수\r\n가나다,90\r\n".encode("cp949"))
            r = cq.analyze(p)
            self.assertEqual(r.encoding, "cp949")
            self.assertTrue(any(i.rule == "encoding" and i.level == "WARN" for i in r.issues))
            self.assertEqual(r.header, ["이름", "점수"])

    def test_semicolon_delimiter(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "semi.csv"
            p.write_text("a;b;c\n1;2;3\n4;5;6\n", encoding="utf-8")
            r = cq.analyze(p)
            self.assertEqual(r.delimiter, ";")
            self.assertEqual(r.records, 2)


if __name__ == "__main__":
    unittest.main()
