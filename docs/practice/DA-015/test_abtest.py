"""abtest.py 단위 테스트 (python -m unittest -v test_abtest). scipy가 있으면 교차 확인 시험도 돈다."""
from __future__ import annotations

import io
import math
import random
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from statistics import NormalDist

import abtest as ab
import sample_data

try:
    from scipy import stats as sps
except ImportError:  # scipy는 선택 사항
    sps = None


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = ab.main(argv)
    return code, out.getvalue() + err.getvalue()


class Statistics(unittest.TestCase):
    def test_two_proportion_matches_hand_calculation(self):
        r = ab.two_proportion(200, 2000, 240, 2000)
        pooled = 440 / 4000
        z = (0.12 - 0.10) / math.sqrt(pooled * (1 - pooled) * (2 / 2000))
        self.assertAlmostEqual(r.z, z, places=12)
        self.assertAlmostEqual(r.p_value, 2 * (1 - NormalDist().cdf(z)), places=12)
        se = math.sqrt(0.10 * 0.90 / 2000 + 0.12 * 0.88 / 2000)
        self.assertAlmostEqual(r.ci_low, 0.02 - 1.959963984540054 * se, places=12)
        self.assertAlmostEqual(r.lift, 0.2, places=12)

    def test_tiny_p_value_is_not_rounded_to_zero(self):
        r = ab.two_proportion(1000, 20000, 2000, 20000)  # z 약 19
        self.assertGreater(r.p_value, 0.0)  # 1-cdf로 계산하면 0.0이 된다
        self.assertEqual(2 * (1 - NormalDist().cdf(abs(r.z))), 0.0)
        self.assertEqual(2 * (1 - NormalDist().cdf(8.3)), 0.0)  # z가 8.3만 돼도 이미 0.0
        self.assertGreater(ab.two_sided_p(8.3), 0.0)

    def test_degenerate_input_is_input_error(self):
        with self.assertRaises(ab.InputError):
            ab.two_proportion(0, 100, 0, 100)
        with self.assertRaises(ab.InputError):
            ab.two_proportion(5, 0, 1, 10)

    def test_srm_is_chi_square_with_one_df(self):
        chi2, p = ab.srm_test(20103, 19419)
        e = (20103 + 19419) / 2
        self.assertAlmostEqual(chi2, ((20103 - e) ** 2 + (19419 - e) ** 2) / e, places=9)
        z = (20103 - e) / math.sqrt((20103 + 19419) * 0.25)  # 자유도 1 카이제곱 = z^2
        self.assertAlmostEqual(p, 2 * (1 - NormalDist().cdf(abs(z))), places=12)

    def test_sample_size_regression(self):
        self.assertEqual(ab.sample_size(0.10, 0.01), 14751)
        self.assertEqual(ab.sample_size(0.10, 0.02), 3841)
        self.assertGreater(ab.sample_size(0.10, 0.01, power=0.9), 14751)
        with self.assertRaises(ab.InputError):
            ab.sample_size(0.95, 0.10)


class Simulation(unittest.TestCase):
    def test_peeking_inflates_false_positive_rate(self):
        fixed = ab.simulate("fixed", 0.10, 10000, 1, 2000, seed=1)["positive_rate"]
        peek = ab.simulate("peeking", 0.10, 10000, 10, 2000, seed=1)["positive_rate"]
        self.assertTrue(0.035 <= fixed <= 0.065, fixed)  # 명목 5% 근처
        self.assertGreater(peek, 0.12)  # 10번 보면 크게 부풀려진다

    def test_power_at_planned_size(self):
        n = ab.sample_size(0.10, 0.02)
        power = ab.simulate("fixed", 0.10, n, 1, 2000, seed=2, p_treat=0.12)["positive_rate"]
        self.assertTrue(0.76 <= power <= 0.84, power)

    def test_confidence_interval_coverage(self):
        rng, hits, runs = random.Random(3), 0, 2000
        for _ in range(runs):
            x1, x2 = rng.binomialvariate(2000, 0.10), rng.binomialvariate(2000, 0.13)
            r = ab.two_proportion(x1, 2000, x2, 2000)
            hits += r.ci_low <= 0.03 <= r.ci_high
        self.assertTrue(0.935 <= hits / runs <= 0.965, hits / runs)


@unittest.skipIf(sps is None, "scipy 없음(선택)")
class ScipyCrossCheck(unittest.TestCase):
    def test_z_test_equals_uncorrected_chi2_contingency(self):
        r = ab.two_proportion(2018, 20103, 2164, 19897)
        table = [[2018, 20103 - 2018], [2164, 19897 - 2164]]
        chi2, p, dof, _ = sps.chi2_contingency(table, correction=False)
        self.assertEqual(dof, 1)
        self.assertAlmostEqual(chi2, r.z ** 2, places=9)
        self.assertAlmostEqual(p, r.p_value, places=12)
        _, p_yates, _, _ = sps.chi2_contingency(table)  # 기본값 correction=True(Yates)
        self.assertGreater(p_yates, p)

    def test_srm_equals_scipy_chisquare(self):
        chi2, p = ab.srm_test(20103, 19419)
        res = sps.chisquare([20103, 19419], f_exp=[(20103 + 19419) / 2] * 2)
        self.assertAlmostEqual(res.statistic, chi2, places=9)
        self.assertAlmostEqual(res.pvalue, p, places=12)

    def test_normal_quantile_equals_scipy(self):
        self.assertAlmostEqual(NormalDist().inv_cdf(0.975), sps.norm.ppf(0.975), places=12)


class CsvAndExitCodes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.files = sample_data.make_all(self.dir / "data")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text, encoding="utf-8"):
        p = self.dir / name
        p.write_bytes(text.encode(encoding))
        return p

    def test_sample_data_is_reproducible(self):
        again = sample_data.make_all(self.dir / "again")
        for name, path in self.files.items():
            self.assertEqual(path.read_bytes(), again[name].read_bytes(), name)

    def test_duplicate_rows_are_merged_per_user(self):
        p = self.write("d.csv", "user_id,variant,converted\nu1,A,0\nu1,A,1\nu2,B,0\nu2,B,0\n")
        d = ab.load_csv(p, "A", "B")
        self.assertEqual((d.rows, d.duplicate_rows, d.users["A"]["u1"], d.users["B"]["u2"]), (4, 2, 1, 0))

    def test_bad_inputs_are_input_errors(self):
        cases = {
            "head.csv": "user,variant,converted\nu1,A,0\n",
            "conv.csv": "user_id,variant,converted\nu1,A,yes\n",
            "var.csv": "user_id,variant,converted\nu1,A,0\nu2,C,1\n",
            "empty.csv": "user_id,variant,converted\n,A,0\n",
        }
        for name, text in cases.items():
            with self.assertRaises(ab.InputError, msg=name):
                ab.load_csv(self.write(name, text), "A", "B")
        cp949 = self.write("cp949.csv", "user_id,variant,converted\n사용자1,A,0\n", encoding="cp949")
        with self.assertRaisesRegex(ab.InputError, "UTF-8"):
            ab.load_csv(cp949, "A", "B")

    def test_exit_codes(self):
        self.assertEqual(run(["analyze", str(self.files["normal"])])[0], 0)
        code, text = run(["analyze", str(self.files["srm"])])
        self.assertEqual(code, 4)
        self.assertIn("실패(p < 0.001)", text)
        self.assertIn("해석하지 마세요", text)
        code, text = run(["analyze", str(self.files["leak"])])
        self.assertEqual(code, 4)
        self.assertIn("40명 -> 실패", text)
        self.assertEqual(run(["analyze", str(self.dir / "없음.csv")])[0], 2)
        self.assertEqual(run(["analyze", str(self.files["normal"]), "--treatment", "A"])[0], 2)
        self.assertEqual(run(["size", "--base", "0.1", "--mde", "0"])[0], 2)
        self.assertEqual(run(["simulate", "--mode", "peeking", "--n", "5", "--looks", "10"])[0], 2)

    def test_expected_ratio_for_unequal_design(self):
        p = self.write("ninety.csv", "user_id,variant,converted\n" + "".join(
            f"a{i},A,{int(i % 10 == 0)}\n" for i in range(900)) + "".join(f"b{i},B,{int(i % 8 == 0)}\n" for i in range(100)))
        code, text = run(["analyze", str(p)])  # 90:10 설계를 50:50으로 점검하면
        self.assertEqual(code, 4)
        self.assertIn("기대 50:50", text)
        code, text = run(["analyze", str(p), "--expected-ratio", "0.9"])
        self.assertEqual(code, 0)
        self.assertIn("기대 90:10", text)
        self.assertIn("카이제곱 0.00", text)

    def test_test_and_interval_disagreement_is_flagged(self):
        # 검토에서 찾은 경계 사례: 25:75 설계, A 80/1,000 · B 300/3,000 -> 검정은 유의하지 않은데 구간은 0을 포함하지 않음
        p = self.write("split.csv", "user_id,variant,converted\n" + "".join(
            f"a{i},A,{int(i < 80)}\n" for i in range(1000)) + "".join(f"b{i},B,{int(i < 300)}\n" for i in range(3000)))
        code, text = run(["analyze", str(p), "--expected-ratio", "0.25"])
        self.assertEqual(code, 0)
        self.assertIn("-> 유의하지 않음", text)
        self.assertIn("신뢰구간은 0을 포함하지 않습니다", text)
        self.assertIn("경계에서 엇갈립니다", text)
        self.assertNotIn("모두 데이터와 맞습니다", text)  # 서로 어긋나는 해석 문장을 내지 않는다
        self.assertNotIn("경계에서", run(["analyze", str(self.files["normal"])])[1])

    def test_simulation_reports_monte_carlo_error(self):
        code, text = run(["simulate", "--mode", "fixed", "--runs", "2000"])
        self.assertEqual(code, 0)
        rate = float(re.search(r"유의 판정 ([\d.]+)%", text).group(1)) / 100
        self.assertIn(f"±{ab.mc_error(rate, 2000) * 100:.1f}%p", text)
        self.assertAlmostEqual(ab.mc_error(0.05, 2000), 1.96 * math.sqrt(0.05 * 0.95 / 2000), places=3)

    def test_small_counts_warn_about_normal_approximation(self):
        p = self.write("tiny.csv", "user_id,variant,converted\n" + "".join(
            f"a{i},A,{int(i < 3)}\nb{i},B,{int(i < 8)}\n" for i in range(40)))
        code, text = run(["analyze", str(p)])
        self.assertEqual(code, 0)
        self.assertIn("Fisher 정확 검정", text)


if __name__ == "__main__":
    unittest.main()
