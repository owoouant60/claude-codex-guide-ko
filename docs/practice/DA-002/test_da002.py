"""DA-002 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_da002"""
from __future__ import annotations

import contextlib
import io
import json
import statistics
import tempfile
import unittest
from pathlib import Path

import describe as ds

HERE = Path(__file__).resolve().parent


def col(values, name="x"):
    c = ds.Column(name)
    c.values = [float(v) for v in values]
    c.lines = list(range(2, 2 + len(values)))
    return c


class Parse(unittest.TestCase):
    def test_numbers(self):
        cases = {"1,234": 1234.0, "2,629,300": 2629300.0, " 7 ": 7.0, "-3.5": -3.5, "1e3": 1000.0, "1,234.5": 1234.5}
        for text, want in cases.items():
            self.assertEqual(ds.parse_number(text), want, text)
        for text in ("1,23", "12kg", "집계 중", "NaN", "inf", "1.2.3", "12,34,567", "1_000"):
            self.assertIsNone(ds.parse_number(text), text)  # 세 자리 쉼표가 아닌 것·단위·NaN·무한대는 숫자가 아님

    def test_columns_missing_and_mixed(self):
        header = ["지점", "방문자"]
        rows = [(2, ["강남", "10"]), (3, ["홍대", "-"]), (4, ["부산", "NA"]), (5, ["강남", "집계 중"]), (6, ["", "12"])]
        cols = ds.build_columns(header, rows)
        self.assertEqual((cols["방문자"].values, cols["방문자"].missing), ([10.0, 12.0], 2))  # -·NA는 빈칸
        self.assertEqual(cols["방문자"].bad, [(5, "집계 중")])  # 숫자 열에 섞인 글자는 줄 번호와 함께
        self.assertFalse(cols["지점"].numeric)
        self.assertEqual((cols["지점"].bad, cols["지점"].missing), ([], 1))  # 글자 열의 글자는 문제가 아님

    def test_code_columns_are_text(self):
        header = ["상품", "우편번호", "수량", "사번"]
        rows = [(2, ["사과", "01234", "3", "A-1"]), (3, ["배", "04524", "5", "1002"]), (4, ["2", "13579", "-", "1003"])]
        cols = ds.build_columns(header, rows, frozenset({"사번"}))
        self.assertEqual((cols["상품"].numeric, cols["상품"].bad), (False, []))  # 숫자가 1/3 — 절반 미만이면 글자 열
        self.assertIn("절반 미만", cols["상품"].why_text)
        self.assertFalse(cols["우편번호"].numeric)
        self.assertIn("앞에 0", cols["우편번호"].why_text)
        self.assertEqual(ds.describe_text(cols["우편번호"])["top"][0]["value"], "01234")  # 앞의 0이 그대로
        self.assertTrue(cols["수량"].numeric)
        self.assertEqual((cols["사번"].numeric, cols["사번"].why_text), (False, "--text로 글자 열로 정함"))  # 2/3이 숫자여도
        self.assertEqual((cols["상품"].converted, cols["우편번호"].converted, cols["사번"].converted), (True, True, False))  # --text는 예외
        self.assertIn("2번째 줄 '01234'", cols["우편번호"].why_text)
        half = ds.build_columns(["x"], [(2, ["1"]), (3, ["a"])])  # 딱 절반이면 숫자 열(섞인 글자는 알림)
        self.assertEqual((half["x"].numeric, half["x"].bad), (True, [(3, "a")]))


class Format(unittest.TestCase):
    def test_report_numbers(self):
        cases = {9999.6: "9,999.6", 1234.5: "1,234.5", 0.00001234: "0.0000123", 2554672.4137: "2,554,672.41", 980.0: "980",
                 -0.0004: "-0.0004", 0.0: "0", 1234.567: "1,234.57", None: "-",
                 0.015: "0.015", 0.0099: "0.0099", 0.0101: "0.0101", 0.00365: "0.00365", 0.5: "0.5", 0.1234: "0.123"}  # 1 미만은 유효 숫자 3자리
        for x, want in cases.items():  # 지수 표기(1e+04)나 잘린 값(1,234) 없이
            self.assertEqual(ds.fmt(x), want, x)


class Stats(unittest.TestCase):
    def test_against_statistics_module(self):
        data = [2, 4, 4, 4, 5, 5, 7, 9]
        r = ds.describe_numeric(col(data), "inclusive")
        self.assertEqual((r["mean"], r["median"]), (5.0, 4.5))  # 짝수 개면 가운데 두 값의 평균
        self.assertAlmostEqual(r["stdev"], statistics.stdev(data))  # 표본 표준편차(n-1)
        self.assertNotAlmostEqual(r["stdev"], 2.0)  # 모집단 표준편차(pstdev)는 2.0
        self.assertEqual((r["min"], r["max"]), (2.0, 9.0))
        self.assertIsNone(ds.describe_numeric(col([7]), "inclusive")["stdev"])  # 값 하나면 표준편차 없음

    def test_quantile_methods(self):
        doc = [105, 129, 87, 86, 111, 111, 89, 81, 108, 92, 110, 100, 75, 105, 103, 109, 76, 119, 99, 91, 103, 129, 106, 101,
               84, 111, 74, 87, 86, 103, 103, 106, 86, 111, 75, 87, 102, 121, 111, 88, 89, 101, 106, 95, 103, 107, 101, 81, 109, 104]
        self.assertEqual([round(q, 1) for q in statistics.quantiles(doc, n=10)],
                         [81.0, 86.2, 89.0, 99.4, 102.5, 103.6, 106.0, 109.8, 111.0])  # Python 문서의 예
        data = list(range(1, 11))
        inc = ds.describe_numeric(col(data), "inclusive")
        exc = ds.describe_numeric(col(data), "exclusive")
        self.assertEqual((inc["q1"], inc["q3"]), (3.25, 7.75))
        self.assertEqual((exc["q1"], exc["q3"]), (2.75, 8.25))  # 같은 자료라도 방법에 따라 사분위수가 다름

    def test_outlier_fences(self):
        data = [10, 11, 12, 13, 14, 15, 16, 17, 18, 30, 60]
        r = ds.describe_numeric(col(data), "inclusive")
        q1, _, q3 = statistics.quantiles([float(x) for x in data], n=4, method="inclusive")
        iqr = q3 - q1
        self.assertEqual(r["fences"]["inner"], [q1 - 1.5 * iqr, q3 + 1.5 * iqr])  # NIST의 안쪽 울타리
        self.assertEqual(r["fences"]["outer"], [q1 - 3 * iqr, q3 + 3 * iqr])
        self.assertEqual([(o["value"], o["kind"]) for o in r["outliers"]], [(30.0, "약한"), (60.0, "극단")])
        on_fence = ds.describe_numeric(col([0, 1, 2, 5, 11]), "inclusive")  # Q1 1, Q3 5, 안쪽 울타리 위쪽 = 5 + 1.5×4 = 11
        self.assertEqual(on_fence["fences"]["inner"][1], 11.0)
        self.assertEqual(on_fence["outliers"], [])  # 울타리 '밖'만 이상값(울타리 위의 11은 아님)
        self.assertEqual(len(ds.describe_numeric(col([0, 1, 2, 5, 11.5]), "inclusive")["outliers"]), 1)


class TextAndGroups(unittest.TestCase):
    def test_text_counts_and_groups(self):
        header = ["지점", "방문자"]
        rows = [(2, ["홍대", "5"]), (3, ["강남", "10"]), (4, ["강남", "20"]), (5, ["", "7"]), (6, ["강남", "-"])]
        cols = ds.build_columns(header, rows)
        t = ds.describe_text(cols["지점"])  # 먼저 나온 홍대보다 많은 강남이 앞에
        self.assertEqual((t["n"], t["missing"], t["distinct"]), (4, 1, 2))
        self.assertEqual([(x["value"], x["count"], round(x["share"], 2)) for x in t["top"]], [("강남", 3, 0.75), ("홍대", 1, 0.25)])
        g = {x["group"]: x["stats"]["방문자"] for x in ds.group_by(cols, header, rows, "지점", ["방문자"])}
        self.assertEqual(g["강남"], {"n": 2, "mean": 15.0, "median": 15.0})  # 빈칸은 빼고
        self.assertEqual(g["(빈칸)"]["n"], 1)


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ds.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_sample_report_json_and_errors(self):
        sample = str(HERE / "samples" / "sales.csv")
        code, out, _ = self.run_main(sample, "--by", "지점")
        self.assertEqual(code, 1)  # 방문자에 '집계 중'이 섞여 있음
        self.assertIn("24번째 줄 '집계 중'", out)
        self.assertIn("방문자 15번째 줄 980(극단", out)
        code, out, _ = self.run_main(sample, "--columns", "매출(원)", "--json")
        data = json.loads(out)
        self.assertEqual((code, data["columns"]["매출(원)"]["missing"], data["columns"]["매출(원)"]["n"]), (0, 1, 29))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "ragged.csv").write_text("a,b\n1,2\n3\n", encoding="utf-8")
            (t / "dup.csv").write_text("a,a\n1,2\n", encoding="utf-8")
            (t / "cp949.csv").write_bytes("지점,값\n강남,1\n".encode("cp949"))
            (t / "empty.csv").write_text("\n\n", encoding="utf-8")
            code, _, err = self.run_main(str(t / "ragged.csv"))
            self.assertEqual(code, 2)
            self.assertIn("3번째 줄의 칸 수가 1개", err)
            for name, needle in (("dup.csv", "같은 열 이름"), ("cp949.csv", "UTF-8로 읽지 못함"), ("empty.csv", "내용이 없음"), ("none.csv", "읽지 못함")):
                code, _, err = self.run_main(str(t / name))
                self.assertEqual(code, 2, name)
                self.assertIn(needle, err)
            md = t / "보고서.md"
            self.assertEqual(self.run_main(sample, "--by", "없는열")[0], 2)
            self.assertEqual(self.run_main(sample, "--text", "없는열")[0], 2)
            mixed = t / "mixed.csv"  # 재확인 R-1: 결측 표시가 절반을 넘는 숫자 열, 앞 0 값 하나가 든 수량 열
            mixed.write_text("측정,수량\n1,10\n2,11\n3,12\n4,05\n" + "".join(f"NaN,{13 + i}\n" for i in range(6)), encoding="utf-8")
            code, out, _ = self.run_main(str(mixed))
            self.assertEqual(code, 1)  # 조용히 글자 열로 바뀌지 않고 주의·종료 코드 1
            self.assertIn("주의: 측정 - 숫자 4개가 있지만 숫자가 절반 미만(4/10)", out)
            self.assertIn("주의: 수량 - 숫자 10개가 있지만 앞에 0이 붙은 값이 있어(우편번호·코드 등) 글자 열로 봄: 5번째 줄 '05'", out)
            self.assertEqual(self.run_main(str(mixed), "--text", "측정,수량")[0], 0)  # 직접 정하면 주의 없음
            self.run_main(sample, "--md", str(md))
            self.assertTrue(md.read_text(encoding="utf-8").startswith("# 기초 기술통계"))


if __name__ == "__main__":
    unittest.main()
