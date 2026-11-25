"""unitcalc.py 단위 테스트 (python -m unittest -v test_unitcalc).

기대값은 NIST SP 811 Appendix B.8 표의 값과 정의식에서 손으로 계산한 값이다.
"""
from __future__ import annotations

import io
import math
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import unitcalc as uc

REL = 1e-12  # 정확한 계수끼리의 비교
TABLE = 1e-9  # 반올림된 표 값을 그대로 쓰는 경우


class ExactFactors(unittest.TestCase):
    def test_inch_mm(self):
        self.assertTrue(math.isclose(uc.convert(1, "in", "mm"), 25.4, rel_tol=REL))

    def test_foot_m(self):
        self.assertTrue(math.isclose(uc.convert(1, "ft", "m"), 0.3048, rel_tol=REL))

    def test_square_foot(self):
        self.assertTrue(math.isclose(uc.convert(1, "ft2", "m2"), 0.09290304, rel_tol=REL))

    def test_bar_kpa(self):
        self.assertTrue(math.isclose(uc.convert(1, "bar", "kPa"), 100.0, rel_tol=REL))

    def test_kgf_n(self):
        self.assertTrue(math.isclose(uc.convert(1, "kgf", "N"), 9.80665, rel_tol=REL))


class RoundedTableFactors(unittest.TestCase):
    def test_psi_kpa(self):
        self.assertTrue(math.isclose(uc.convert(100, "psi", "kPa"), 689.4757, rel_tol=TABLE))

    def test_lbf_n(self):
        self.assertTrue(math.isclose(uc.convert(1, "lbf", "N"), 4.448222, rel_tol=TABLE))

    def test_lbf_per_in2_matches_psi(self):
        # psi = lbf/in² 이므로 두 반올림 표 값이 서로 7자리 안에서 맞아야 한다
        derived = uc.UNITS["lbf"].to_si / uc.UNITS["in2"].to_si
        self.assertTrue(math.isclose(derived, uc.UNITS["psi"].to_si, rel_tol=1e-6))


class Temperature(unittest.TestCase):
    def test_points(self):
        for f, c in [(32, 0), (212, 100), (-40, -40), (98.6, 37)]:
            self.assertTrue(math.isclose(uc.convert(f, "degF", "degC"), c, abs_tol=1e-9), (f, c))
        self.assertTrue(math.isclose(uc.convert(0, "degC", "K"), 273.15, rel_tol=REL))
        self.assertTrue(math.isclose(uc.convert(0, "degF", "K"), 459.67 / 1.8, rel_tol=REL))

    def test_negative_kelvin_rejected(self):
        with self.assertRaises(uc.UnitError):
            uc.convert(-1, "K", "degC")


class RoundTripAndErrors(unittest.TestCase):
    def test_round_trip_all_units(self):
        by_q: dict[str, list[str]] = {}
        for u in uc.UNITS.values():
            by_q.setdefault(u.quantity, []).append(u.symbol)
        for syms in by_q.values():
            for a in syms:
                for b in syms:
                    back = uc.convert(uc.convert(123.456, a, b), b, a)
                    self.assertTrue(math.isclose(back, 123.456, rel_tol=1e-12), (a, b))

    def test_dimension_mismatch(self):
        with self.assertRaises(uc.UnitError) as cm:
            uc.convert(1, "psi", "mm")
        self.assertIn("차원이 다릅니다", str(cm.exception))

    def test_unknown_unit_suggestion(self):
        with self.assertRaises(uc.UnitError) as cm:
            uc.convert(1, "mpa", "Pa")
        self.assertIn("MPa", str(cm.exception))


class AxialStress(unittest.TestCase):
    def test_both_unit_paths_agree(self):
        # 1000 lbf, 지름 0.5 in: (1) SI로 바꿔 계산 (2) psi로 계산 후 MPa로
        r = uc.axial_stress(1000, "lbf", 0.5, "in", "MPa")
        psi = 1000 / (math.pi * 0.5 ** 2 / 4)          # 5092.958... psi
        via_psi = uc.convert(psi, "psi", "MPa")
        self.assertTrue(math.isclose(r["stress"], via_psi, rel_tol=1e-6))
        self.assertTrue(math.isclose(r["stress"], 35.1146, rel_tol=1e-5))
        self.assertEqual(r["inexact_factors"], ["lbf"])

    def test_si_example(self):
        # 10 kN, 지름 20 mm -> A = 314.159 mm², σ = 31.831 MPa
        r = uc.axial_stress(10, "kN", 20, "mm", "MPa")
        self.assertTrue(math.isclose(r["area_mm2"], 100 * math.pi, rel_tol=REL))
        self.assertTrue(math.isclose(r["stress"], 10000 / (100 * math.pi), rel_tol=REL))

    def test_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = uc.main(["stress", "--force", "10", "kN", "--diameter", "20", "mm", "--to", "MPa", "--yield", "250", "MPa"])
        self.assertEqual(code, 0)
        self.assertIn("31.831 MPa", buf.getvalue())
        self.assertIn("안전율(항복 강도/응력) = 7.85", buf.getvalue())

    def test_cli_error_exit_code(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(uc.main(["convert", "1", "psi", "kg"]), 2)

    def test_non_numeric_input_is_2(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(uc.main(["stress", "--force", "abc", "lbf", "--diameter", "0.5", "in"]), 2)

    def test_internal_exception_is_3(self):
        # 도구 내부 결함은 입력 오류(2)와 다른 종료 코드 3 (검토 2026-11-25 EN-001 M-1)
        with mock.patch.object(uc, "axial_stress", side_effect=RuntimeError("boom")), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(uc.main(["stress", "--force", "1", "kN", "--diameter", "1", "mm"]), 3)


if __name__ == "__main__":
    unittest.main()
