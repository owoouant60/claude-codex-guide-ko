"""DA-005 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_da005"""
from __future__ import annotations

import contextlib
import io
import random
import statistics
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import scenario
import spc

LIM = spc.Limits(0.0, 1.0)


def fire(values, rules=spc.RULE_SETS["all"]):
    return spc.check_rules(values, LIM, rules)


class Limits(unittest.TestCase):
    def test_imr_formula(self):
        xs = [10.0, 12.0, 11.0, 13.0, 12.0] * 5
        lim, mr_bar = spc.imr_limits(xs)
        self.assertAlmostEqual(mr_bar, statistics.fmean([2, 1, 2, 1, 2] * 4 + [2, 1, 2, 1]))  # 차이 24개
        self.assertAlmostEqual(lim.center, 11.6)
        self.assertAlmostEqual(lim.ucl, 11.6 + 3 * mr_bar / 1.128)  # x̄ ± 3·MR̄/1.128
        ch = spc.imr_chart(xs, 25)
        self.assertAlmostEqual(ch.extra["MR_ucl"], 3.267 * mr_bar)  # MR 관리도: n=2의 D4

    def test_xbar_constants(self):
        groups = [[1.0, 2.0, 3.0, 4.0, 5.0]] * 25
        lim, info = spc.xbar_limits(groups)
        self.assertEqual((info["A2"], info["D3"], info["D4"]), (0.577, 0.0, 2.115))  # n=5
        self.assertAlmostEqual(lim.ucl, 3.0 + 0.577 * 4.0)
        self.assertAlmostEqual(info["R_ucl"], 2.115 * 4.0)
        self.assertEqual(spc.CONSTANTS[2], (1.880, 0.0, 3.267))

    def test_sigma_from_mr_not_stdev(self):
        xs = [0.0, 0.2] * 15 + [5.0, 5.2] * 15  # 중간에 평균이 크게 옮겨 감
        lim, _ = spc.imr_limits(xs)
        self.assertLess(lim.sigma, statistics.stdev(xs) / 2)  # 이동 범위로 추정한 σ는 옮겨 간 것에 덜 부풂


class Rules(unittest.TestCase):
    def test_each_rule_and_near_misses(self):
        self.assertEqual(fire([0, 0, 3.5]), {2: [1]})
        self.assertEqual(fire([0, -3.01]), {1: [1]})
        self.assertEqual(fire([0, 2.5, 0.2, 2.5]), {3: [2]})  # 3점 중 2점이 같은 쪽 2σ 밖(마지막 점이 그중 하나)
        self.assertNotIn(3, fire([0, 2.5, 0.2, -2.5]))  # 서로 다른 쪽이면 아님
        self.assertEqual(fire([0, 1.5, 1.5, 0.5, 1.5, 1.5])[5], [3])
        self.assertEqual(fire([0.5] * 8), {7: [4]})
        self.assertNotIn(6, fire([0.5] * 7))  # 7점은 아님
        self.assertEqual(fire([-0.5, -0.4, -0.3, -0.2, -0.1, 0.1])[5], [5])  # 6점 연속 오름
        self.assertNotIn(4, fire([0.1, 0.2, 0.3, 0.4, 0.3, 0.5]))
        alt = [0.1 if k % 2 else -0.1 for k in range(14)]
        self.assertEqual(fire(alt)[13], [6])
        self.assertNotIn(13, fire(alt[:13] + [alt[12]]))

    def test_rule_sets(self):
        data = [0.5] * 8 + [3.5]
        self.assertEqual(set().union(*fire(data, spc.RULE_SETS["basic"]).values()), {1})
        self.assertEqual(set().union(*fire(data, spc.RULE_SETS["weco"]).values()), {1, 4})  # 마지막 5점 중 1σ 밖은 1점뿐 → 3번 아님
        self.assertIn(5, set().union(*fire([0.1 * k for k in range(6)], spc.RULE_SETS["all"]).values()))

    def test_false_alarm_run_length(self):
        rng = random.Random(2026)
        basic = statistics.fmean(spc.run_length(rng, spc.RULE_SETS["basic"]) for _ in range(600))
        weco = statistics.fmean(spc.run_length(rng, spc.RULE_SETS["weco"]) for _ in range(600))
        self.assertTrue(330 < basic < 420, basic)  # NIST: 약 371점마다 오경보
        self.assertTrue(80 < weco < 105, weco)    # NIST: WECO 규칙을 더하면 약 91.75점마다
        self.assertGreater(basic, 3 * weco)


class Phases(unittest.TestCase):
    def test_baseline_only_limits_catch_shift(self):
        xs = scenario.fill_weights()
        good = spc.imr_chart(xs, 30)
        absorbed = spc.imr_chart(xs, len(xs))  # 옮겨 간 구간까지 넣어 한계를 계산(잘못)
        first_shift = min(i for i in good.signals if i >= 49)
        self.assertLessEqual(first_shift, 55)  # 50번째 점부터 옮겨 감 → 몇 점 안에 잡음
        self.assertFalse(any(i < 30 for i in good.signals))  # 기준 구간에는 신호 없음
        self.assertLess(len(absorbed.signals), len(good.signals))
        self.assertGreater(absorbed.limits.ucl, good.limits.ucl)

    def test_spec_vs_control(self):
        xs = scenario.fill_weights()
        ch = spc.imr_chart(xs, 30)
        lo, hi = scenario.SPEC
        self.assertTrue(all(lo <= v <= hi for v in xs))  # 모두 규격 안
        self.assertGreater(len(ch.signals), 0)  # 그래도 관리 상태가 아님


class Io(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def cli(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = spc.main([str(a) for a in args])
        return code, out.getvalue()

    def test_csv_problems_and_exit_codes(self):
        path = self.base / "a.csv"
        rows = ["번호,무게"] + [f"{i},{500 + (i % 3) * 0.1:.2f}" for i in range(1, 31)] + ["31,", "32,abc", "33,nan", "34,500.1"]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        code, text = self.cli("imr", path, "--column", "무게", "--baseline", 25)
        self.assertIn("32행: ''은(는) 숫자가 아님", text)
        self.assertIn("33행: 'abc'", text)
        self.assertIn("34행: 'nan'", text)
        self.assertIn("점 31개", text)
        self.assertEqual(self.cli("imr", path, "--column", "없는열")[0], 2)
        self.assertEqual(self.cli("imr", path, "--column", "무게", "--baseline", 10)[0], 2)
        self.assertIn("25개보다 적음", self.cli("imr", path, "--column", "무게", "--baseline", 20)[1])
        self.assertEqual(self.cli("imr", path, "--column", "무게", "--spec", "502,498")[0], 2)
        flat = self.base / "flat.csv"
        flat.write_text("v\n" + "\n".join(str(500 + 0.1 * (k % 2)) for k in range(40)) + "\n", encoding="utf-8")
        self.assertEqual(self.cli("imr", flat, "--column", "v", "--rules", "weco")[0], 0)
        self.assertEqual(self.cli("imr", scenario.write_csv(self.base / "fill.csv"), "--column", "무게", "--baseline", 30)[0], 1)

    def test_subgroups(self):
        path = scenario.write_groups_csv(self.base / "dia.csv")
        code, text = self.cli("xbar", path, "--column", "지름", "--subgroup", "시간", "--baseline-groups", 25)
        self.assertEqual(code, 1)
        self.assertIn("R 관리도(n=5)", text)
        self.assertFalse(any(f"묶음 {g}(" in text for g in range(1, 26)))  # 기준 묶음에는 신호 없음
        bad = self.base / "bad.csv"
        bad.write_text("시간,지름\n" + "\n".join(f"{g},{25 + 0.001 * k}" for g in range(1, 26) for k in range(5 if g != 3 else 4)) + "\n",
                       encoding="utf-8")
        self.assertEqual(self.cli("xbar", bad, "--column", "지름", "--subgroup", "시간")[0], 2)
        six = self.base / "six.csv"
        six.write_text("시간,지름\n" + "\n".join(f"{g},{25 + 0.001 * k}" for g in range(1, 26) for k in range(6)) + "\n",
                       encoding="utf-8")
        self.assertIn("2~5만", self.cli("xbar", six, "--column", "지름", "--subgroup", "시간")[1])

    def test_variation_only_signals(self):
        # 평균은 그대로, 퍼짐만 커짐(2진수로 정확한 값만 써서 평균이 정확히 500·25)
        imr = self.base / "imr.csv"
        xs = [500 + (0.375 if k % 2 else -0.375) for k in range(30)] + [500 + (1.5 if k % 2 else -1.5) for k in range(10)]
        imr.write_text("v\n" + "\n".join(str(v) for v in xs) + "\n", encoding="utf-8")
        code, text = self.cli("imr", imr, "--column", "v", "--baseline", 30, "--rules", "basic")
        self.assertEqual(code, 1)  # I 관리도 신호는 0이지만 MR이 벗어남
        self.assertIn("결과: 신호 I 0점 · MR 9개 - 원인을 조사할 것", text)  # 기준 끝(500.375) -> 498.5는 1.875로 상한 안
        self.assertIn("  변동  32번째 점(33행)(감시)", text)
        grp = self.base / "grp.csv"
        rows = [f"{g},{v}" for g in range(1, 31) for v in (25.0, 25.0625, 25.0, 24.9375, 25.0)]
        rows += [f"{g},{v}" for g in range(31, 41) for v in (24.75, 25.25, 25.0, 25.0, 25.0)]
        grp.write_text("시간,지름\n" + "\n".join(rows) + "\n", encoding="utf-8")
        code, text = self.cli("xbar", grp, "--column", "지름", "--subgroup", "시간", "--baseline-groups", 30, "--rules", "basic")
        self.assertEqual(code, 1)
        self.assertIn("결과: 신호 X-bar 0점 · R 10개 - 원인을 조사할 것", text)
        self.assertIn("R 관리도가 벗어남", text)

    def test_zero_spread_refused(self):
        flat = self.base / "same.csv"
        flat.write_text("v\n" + "\n".join(["500.0"] * 30 + ["510.0"] * 5) + "\n", encoding="utf-8")
        code, text = self.cli("imr", flat, "--column", "v", "--baseline", 30)
        self.assertEqual(code, 2)  # 한계가 한 점으로 줄어 신호를 낼 수 없음 -> 입력 오류
        self.assertIn("변동이 0", text)
        with self.assertRaises(spc.InputError):
            spc.xbar_chart([[25.0] * 5] * 25, [str(g) for g in range(25)], 25)

    def test_spec_uses_individual_values_in_xbar(self):
        grp = self.base / "spec.csv"
        grp.write_text("시간,지름\n" + "\n".join(f"{g},{v}" for g in range(1, 26) for v in (24, 26, 25, 25, 25)) + "\n", encoding="utf-8")
        code, text = self.cli("xbar", grp, "--column", "지름", "--subgroup", "시간", "--spec", "24.5,25.5")
        self.assertIn("벗어난 측정값 50개 / 125개", text)  # 묶음 평균(모두 25.0)으로 세면 0개

    def test_svg(self):
        xs = scenario.fill_weights()
        ch = spc.imr_chart(xs, 30)
        doc = ET.fromstring(spc.svg(ch, "충전 무게 <시험> & 확인", scenario.SPEC))
        ns = "{http://www.w3.org/2000/svg}"
        circles = doc.findall(f"{ns}circle")
        self.assertEqual(len(circles), len(xs))
        self.assertEqual(sum(1 for c in circles if c.get("stroke") == "#c00000"), len(ch.signals))
        self.assertEqual(doc.find(f"{ns}title").text, "충전 무게 <시험> & 확인")  # 글자는 이스케이프되어 그대로


if __name__ == "__main__":
    unittest.main()
