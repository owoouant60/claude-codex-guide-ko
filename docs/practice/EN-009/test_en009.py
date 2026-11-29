"""EN-009 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_en009"""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import bar_fe
import feapost
import scenario


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def write(self, name: str, text: str) -> Path:
        p = self.base / name
        p.write_text(text, encoding="utf-8")
        return p

    def cli(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = feapost.main([str(a) for a in args])
        return code, out.getvalue()


class Gci(Base):
    def test_nasa_example(self):
        res = feapost.converge(0.97050, 0.96854, 0.96178, 2.0)  # NASA 쪽 예: 격자 1이 가장 촘촘
        self.assertAlmostEqual(res["p"], 1.786170, places=6)
        self.assertAlmostEqual(res["fext"], 0.97130, places=5)
        self.assertAlmostEqual(res["gci12"] * 100, 0.103083, places=6)
        self.assertAlmostEqual(res["gci23"] * 100, 0.356249, places=6)
        self.assertAlmostEqual(res["asym"], 1.002, places=3)  # 쪽은 반올림한 값으로 1.002019
        self.assertTrue(res["ok"])

    def test_two_meshes_use_fs3(self):
        res = feapost.two_mesh(0.97050, 0.96854, 2.0, 2.0)
        self.assertAlmostEqual(res["gci12"], 3.0 * abs((0.97050 - 0.96854) / 0.97050) / (2 ** 2 - 1))
        self.assertFalse(res["ok"])

    def test_status_classes(self):
        self.assertTrue(feapost.converge(5.0, 5.0, 5.0, 2)["ok"])
        self.assertIn("진동", feapost.converge(*reversed(scenario.WOBBLE), 2)["status"])
        div = feapost.converge(*reversed(scenario.NOTCH), 2)
        self.assertIn("발산", div["status"])
        self.assertLess(div["p"], 0)
        off = feapost.converge(1.0, 1.5, 3.0, 2)  # p = log2(3), 점근 비 = f1/f2 = 0.667
        self.assertAlmostEqual(off["asym"], 1.0 / 1.5)
        self.assertFalse(off["ok"])
        self.assertIn("점근 범위 밖", off["status"])
        tie = feapost.converge(1.0, 1.01, 1.05, 2)  # p = 2, 점근 비 = f1/f2 ~ 0.99 -> 점근 비만으로는 통과
        self.assertTrue(tie["ok"])
        self.assertAlmostEqual(tie["asym"], 1.0 / 1.01)
        wrong = feapost.converge(1.0, 1.01, 1.05, 2, expected=1.0)  # 1차 방법인데 2차로 수렴 -> 의심
        self.assertFalse(wrong["ok"])
        self.assertIn("이론 차수와 다름", wrong["status"])
        self.assertTrue(feapost.converge(0.97050, 0.96854, 0.96178, 2, expected=2.0)["ok"])  # NASA 예: 이론 2, 관찰 1.786
        with self.assertRaises(feapost.InputError):
            feapost.converge(0.0, 1.0, 2.0, 2)


class Solver(Base):
    def test_constant_area_nodes_exact(self):
        bar = bar_fe.Bar(t=0.0)
        xs, u, _, _ = bar_fe.solve(bar, 7)
        for x, v in zip(xs[1:], u[1:]):
            self.assertAlmostEqual(v / bar.u(x), 1.0, places=12)  # 단면이 일정하면 절점 값이 정확

    def test_orders_and_gci_band(self):
        bar = scenario.BAR
        tips = [bar_fe.solve(bar, n)[1][-1] for n in (40, 20, 10)]
        peaks = [max(bar_fe.solve(bar, n)[3]) for n in (40, 20, 10)]
        tip, peak = feapost.converge(*tips, 2), feapost.converge(*peaks, 2)
        self.assertTrue(1.9 < tip["p"] < 2.1, tip["p"])   # 변위: 요소 가운데 단면 -> 2차
        self.assertTrue(0.9 < peak["p"] < 1.1, peak["p"])  # 최대 요소 응력: 가운데 값 -> 1차
        exact_tip, exact_peak = bar.u(bar.L), bar.stress(bar.L)
        self.assertLess(abs(tip["fext"] / exact_tip - 1), 1e-6)
        self.assertLessEqual(abs(exact_tip - tips[0]) / tips[0], tip["gci12"])  # GCI 띠 안에 참값
        self.assertLessEqual(abs(exact_peak - peaks[0]) / peaks[0], peak["gci12"])
        self.assertTrue(tip["ok"] and peak["ok"])


class Study(Base):
    def files(self):
        s = scenario.bar_set(self.base)
        return [s[n][1] for n in (10, 20, 40)], [s[n][0] for n in (10, 20, 40)]

    def test_order_ratio_checks(self):
        elems, _ = self.files()
        rows, res, kind = feapost.study(elems, "stress", [4, 2, 1])
        rows2, res2, _ = feapost.study(list(reversed(elems)), "stress", [1, 2, 4])  # 순서가 달라도 같은 결과
        self.assertEqual([r[2].path for r in rows], [elems[2], elems[1], elems[0]])
        self.assertAlmostEqual(res["p"], res2["p"])
        with self.assertRaises(feapost.InputError):
            feapost.study(elems, "stress", [4, 2, 1.5])  # 간격 비가 다름
        with self.assertRaises(feapost.InputError):
            feapost.study(elems, "stress", [1.1, 1.05, 1.0])  # r < 1.1
        with self.assertRaises(feapost.InputError):
            feapost.study(elems[:2], "stress", [2, 1])  # 격자 2개인데 차수 없음
        rows, res, _ = feapost.study(elems[1:], "stress", [2, 1], order=1.0)
        self.assertIn("Fs=3.0", res["status"])
        for bad in (0.0, -1.0):
            with self.assertRaises(feapost.InputError, msg=bad):
                feapost.study(elems[1:], "stress", [2, 1], order=bad)  # 가정한 차수는 0보다 커야 함
        self.assertEqual(self.cli("study", *elems[1:], "--value", "stress", "--h", "2,1", "--order", 0)[0], 2)

    def test_units(self):
        elems, nodes = self.files()
        imp_nodes, imp_elems = scenario.imperial(self.base)
        si = feapost.qoi(feapost.read_result(elems[2], "stress"))
        imp = feapost.qoi(feapost.read_result(imp_elems, "stress"))
        self.assertAlmostEqual(imp[0] / si[0], 1.0, places=9)
        self.assertAlmostEqual(imp[1] / si[1], 1.0, places=9)
        self.assertEqual(feapost.UNITS["psi"][1], 6894.757)
        self.assertEqual(feapost.UNITS["in"][1], 0.0254)
        with self.assertRaises(feapost.InputError):
            feapost.study([elems[0], nodes[1], elems[2]], "u", [4, 2, 1])  # 응력 파일에 u 열 없음
        mixed = self.write("mixed.csv", "elem,x (mm),u (MPa)\n1,0,1\n")
        with self.assertRaises(feapost.InputError):
            feapost.study([nodes[0], mixed, nodes[2]], "u", [4, 2, 1], spec="max")  # 길이와 응력이 섞임
        bare = self.write("bare.csv", "elem,x (mm),stress\n1,0,100\n2,10,120\n")
        with self.assertRaises(feapost.InputError) as cm:
            feapost.read_result(bare, "stress")
        self.assertIn("단위가 없음", str(cm.exception))
        self.assertEqual(feapost.qoi(feapost.read_result(bare, "stress", assume_unit="MPa"))[0], 120e6)
        weird = self.write("weird.csv", "elem,x (mm),stress (N/mm2)\n1,0,1\n")
        with self.assertRaises(feapost.InputError):
            feapost.read_result(weird, "stress")

    def test_position_unit_required(self):
        # 흔한 내보내기처럼 위치 열 머리글이 'x'뿐이고 값은 mm 위치(0~1000)
        bare = self.write("bare-x.csv", "elem,x,stress (MPa)\n" + "".join(f"{k},{x},{200 - 0.08 * x:g}\n"
                                                                          for k, x in enumerate((0, 250, 500, 750, 1000), 1)))
        with self.assertRaises(feapost.InputError) as cm:
            feapost.read_result(bare, "stress")
        self.assertIn("위치 열 'x'에 단위가 없음", str(cm.exception))  # m로 짐작하지 않음
        res = feapost.read_result(bare, "stress", x_unit="mm")
        self.assertAlmostEqual(feapost.qoi(res, "at:500mm")[0], 160e6)  # 짐작했다면 120.04 MPa(0.5 m 자리)
        code, text = self.cli("qoi", bare, "--value", "stress", "--qoi", "at:500mm")
        self.assertEqual(code, 2)
        code, text = self.cli("qoi", bare, "--value", "stress", "--qoi", "at:500mm", "--x-unit", "mm")
        self.assertEqual(code, 0)
        self.assertIn("= 160 MPa", text)

    def test_bad_rows(self):
        cases = {
            "nan.csv": ("elem,x (mm),stress (MPa)\n1,0,10\n2,10,nan\n", "3행: NaN"),
            "text.csv": ("elem,x (mm),stress (MPa)\n1,0,abc\n", "2행: 숫자가 아님"),
            "extra.csv": ("elem,x (mm),stress (MPa)\n1,0,10,99\n", "2행: 칸이 머리글보다 많음"),
            "short.csv": ("elem,x (mm),stress (MPa)\n1,0\n", "2행: 칸이 모자람"),
            "empty.csv": ("elem,x (mm),stress (MPa)\n", "값이 없음"),
            "nocol.csv": ("elem,pos (mm),s (MPa)\n1,0,10\n", "'x' 열이 없음"),
        }
        for name, (text, msg) in cases.items():
            with self.assertRaises(feapost.InputError, msg=name) as cm:
                feapost.read_result(self.write(name, text), "stress")
            self.assertIn(msg, str(cm.exception), name)
        dup = self.write("dup.csv", "node,x (mm),u (mm)\n1,0,0\n1,10,0.1\n")
        with self.assertRaises(feapost.InputError) as cm:
            feapost.read_result(dup, "u", ident="node")
        self.assertIn("3행: 번호 1이(가) 두 번", str(cm.exception))
        bom = self.base / "bom.csv"
        bom.write_bytes("﻿elem,x (mm),stress (MPa)\r\n1,0,10\r\n".encode("utf-8"))
        self.assertEqual(feapost.read_result(bom, "stress").v, [10e6])  # 엑셀 BOM·CRLF도 읽음
        twice = self.write("twice.csv", "elem,x (mm),stress (MPa),stress (Pa)\n1,0,10,10000000\n")
        with self.assertRaises(feapost.InputError) as cm:
            feapost.read_result(twice, "stress")  # 이름이 같은 열 - 어느 쪽인지 모름
        self.assertIn("이름이 같은 열", str(cm.exception))
        ko = self.base / "cp949.csv"
        ko.write_bytes("요소,x (mm),stress (MPa)\n1,0,10\n".encode("cp949"))
        with self.assertRaises(feapost.InputError) as cm:
            feapost.read_result(ko, "stress")  # 한국어 엑셀의 'CSV'(cp949)
        self.assertIn("CSV UTF-8", str(cm.exception))

    def test_qoi_at(self):
        _, nodes = self.files()
        res = feapost.read_result(nodes[0], "u")
        v, where = feapost.qoi(res, "at:950mm")  # 900·1000mm 절점 사이
        i = res.x.index(0.9)
        self.assertAlmostEqual(v, (res.v[i] + res.v[i + 1]) / 2)
        with self.assertRaises(feapost.InputError):
            feapost.qoi(res, "at:2m")
        with self.assertRaises(feapost.InputError):
            feapost.qoi(res, "at:950")  # 단위 없음


class Cli(Base):
    def test_exit_codes_and_margin(self):
        s = scenario.bar_set(self.base)
        elems = [str(s[n][1]) for n in (10, 20, 40)]
        code, text = self.cli("study", *elems, "--value", "stress", "--h", "4,2,1", "--expected-order", 1, "--allowable", "250MPa",
                              "--reference", "200MPa")
        self.assertEqual(code, 0)
        self.assertIn("이론 차수 1에 가까움", text)
        self.assertEqual(self.cli("study", *elems, "--value", "stress", "--h", "4,2,1", "--expected-order", 2)[0], 1)
        self.assertIn("여유 1.233배", text)
        notch = scenario.fake_peak(self.base, "notch", scenario.NOTCH)
        code, text = self.cli("study", *notch, "--value", "stress", "--h", "4,2,1", "--allowable", "250MPa")
        self.assertEqual(code, 1)
        self.assertIn("발산", text)
        self.assertIn("여유: 계산하지 않음", text)
        wob = scenario.fake_peak(self.base, "wobble", scenario.WOBBLE)
        self.assertEqual(self.cli("study", *wob, "--value", "stress", "--h", "4,2,1")[0], 1)
        self.assertEqual(self.cli("study", *elems, "--value", "stress", "--h", "4,2")[0], 2)
        self.assertEqual(self.cli("study", *elems, "--value", "stress", "--h", "4,2,1", "--allowable", "250mm")[0], 2)
        code, text = self.cli("study", *elems, "--value", "stress", "--h", "4,2,1", "--allowable", "250MPa")
        self.assertEqual(code, 0)  # 점근 비로는 수렴이지만
        self.assertIn("이론 차수(--expected-order)와 견주지 않은 수렴", text)  # 여유는 내지 않음
        dup = self.write("dup-nodes.csv", "node,x (mm),u (mm)\n1,0,0\n1,10,0.1\n")
        code, text = self.cli("qoi", dup, "--value", "u", "--ident", "node")
        self.assertEqual(code, 2)
        self.assertIn("번호 1이(가) 두 번", text)
        self.assertEqual(self.cli("qoi", dup, "--value", "u")[0], 0)  # --ident 없으면 검사하지 않음
        code, text = self.cli("gci", "0.97050", "0.96854", "0.96178", "--r", "2")
        self.assertEqual(code, 0)
        self.assertIn("p = 1.786170", text)
        self.assertEqual(self.cli("gci", "1", "2", "3", "--r", "1.05")[0], 2)


if __name__ == "__main__":
    unittest.main()
