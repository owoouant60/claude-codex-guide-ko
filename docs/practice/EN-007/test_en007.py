"""EN-007 실습 시험 (python -m unittest -v test_en007). 코드로 만든 가상 메시만 쓴다."""
from __future__ import annotations

import contextlib
import io
import math
import tempfile
import unittest
from pathlib import Path

import make_meshes
import stlcheck as sc


def check(path: Path, weld=None) -> tuple[str, dict]:
    kind, faces = sc.read_stl(path.read_bytes())
    return kind, sc.analyze(faces, weld)


def cli(args: list[str]) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return sc.main(args)


class Meshes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.d = Path(cls.tmp.name)
        cls.m = make_meshes.make_all(cls.d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cube_ascii_and_binary(self):
        for name, kind in (("cube_ascii.stl", "ascii"), ("cube_binary.stl", "binary")):
            k, r = check(self.m[name])
            self.assertEqual(k, kind)
            self.assertEqual((r["problems"], r["vertices"], r["edges"], r["closed"]), ([], 8, 18, True))
            self.assertAlmostEqual(r["volume"], 8000.0, places=3)
            self.assertEqual(cli([str(self.m[name])]), 0)

    def test_binary_header_starting_with_solid(self):
        self.assertTrue(self.m["binary_solid_header.stl"].read_bytes().startswith(b"solid"))
        k, r = check(self.m["binary_solid_header.stl"])
        self.assertEqual((k, r["problems"]), ("binary", []))  # 크기로 판별 → 바이너리로 읽음

    def test_open_edges(self):
        _, hole = check(self.m["hole.stl"])
        self.assertEqual((hole["boundary_edges"], hole["closed"]), (3, False))
        _, tj = check(self.m["tjunction.stl"])
        self.assertEqual(tj["boundary_edges"], 3)  # 겉보기엔 닫혔지만 꼭짓점-꼭짓점 규칙 위반
        self.assertAlmostEqual(tj["volume"], 8000.0, places=3)
        self.assertEqual(cli([str(self.m["hole.stl"])]), 1)

    def test_orientation_and_normals(self):
        _, ff = check(self.m["flipped_face.stl"])
        self.assertEqual((ff["flipped_edges"], ff["normal_mismatch"]), (3, 1))
        _, bn = check(self.m["bad_normals.stl"])
        self.assertEqual((bn["flipped_edges"], bn["normal_mismatch"]), (0, 12))
        _, io_ = check(self.m["inside_out.stl"])
        self.assertEqual((io_["flipped_edges"], io_["normal_mismatch"]), (0, 0))
        self.assertAlmostEqual(io_["volume"], -8000.0, places=3)
        self.assertTrue(any("안팎" in p for p in io_["problems"]))

    def test_nonmanifold(self):
        _, r = check(self.m["nonmanifold.stl"])
        self.assertEqual(r["nonmanifold_edges"], 1)

    def test_degenerate_duplicate_nonfinite(self):
        _, dg = check(self.m["degenerate.stl"])
        self.assertEqual((dg["degenerate"], dg["boundary_edges"], dg["nonmanifold_edges"]), (1, 0, 0))  # 위상에서 뺌
        _, du = check(self.m["duplicate.stl"])
        self.assertEqual((du["duplicates"], du["boundary_edges"]), (1, 0))
        _, na = check(self.m["nan.stl"])
        self.assertEqual(na["nonfinite"], 1)

    def test_weld(self):
        _, ok = check(self.m["near_weld.stl"])
        self.assertEqual((ok["problems"], ok["vertices"]), ([], 8))  # 자동 허용 오차(대각선 × 1e-6 ≈ 3.5e-5)
        _, exact = check(self.m["near_weld.stl"], weld=0)
        self.assertEqual((exact["vertices"], exact["boundary_edges"]), (9, 4))
        w = sc.Welder(1.0)
        self.assertEqual(w.id((0.99, 0.0, 0.0)), w.id((1.01, 0.0, 0.0)))  # 칸 경계(1.0) 양쪽이어도 묶음
        self.assertNotEqual(w.id((0.0, 5.0, 0.0)), w.id((0.0, 6.5, 0.0)))

    def test_fix(self):
        for name in ("flipped_face.stl", "inside_out.stl", "bad_normals.stl", "degenerate.stl", "duplicate.stl"):
            out = self.d / f"fixed_{name}"
            sc.write_binary(out, sc.fix(sc.read_stl(self.m[name].read_bytes())[1]))
            k, r = check(out)
            self.assertEqual((k, r["problems"]), ("binary", []), name)
            self.assertAlmostEqual(r["volume"], 8000.0, places=2)
            self.assertFalse(out.read_bytes().startswith(b"solid"))  # 고친 파일 헤더는 'solid'로 시작하지 않게
        out = self.d / "fixed_hole.stl"
        sc.write_binary(out, sc.fix(sc.read_stl(self.m["hole.stl"].read_bytes())[1]))
        self.assertEqual(check(out)[1]["boundary_edges"], 3)  # 구멍은 메우지 않음

    def test_info_flags(self):
        _, at = check(self.m["attr.stl"])
        self.assertEqual(at["problems"], [])
        self.assertTrue(any("속성 바이트" in i for i in at["info"]))
        _, oc = check(self.m["origin_cube.stl"])
        self.assertTrue(any("양수 팔분공간" in i for i in oc["info"]))

    def test_format_errors(self):
        (self.d / "empty.stl").write_bytes(b"")
        (self.d / "junk.stl").write_bytes(b"\x00\x01" * 100)
        for name in ("broken_ascii.stl", "truncated.stl"):
            self.assertEqual(cli([str(self.m[name])]), 2, name)
        for name in ("empty.stl", "junk.stl"):
            self.assertEqual(cli([str(self.d / name)]), 2, name)

    def test_sphere_volume(self):
        _, r = check(self.m["sphere.stl"])
        self.assertEqual((r["problems"], r["faces"]), ([], 19800))
        self.assertLess(abs(r["volume"] / (4 / 3 * math.pi * 1000) - 1), 0.002)  # 다면체라 조금 작음

    def test_empty_meshes_fail(self):
        for name in ("empty_binary.stl", "empty_ascii.stl"):
            _, r = check(self.m[name])
            self.assertTrue(any("빈 메시" in p for p in r["problems"]), name)  # 삼각형 0개는 통과가 아님
            self.assertEqual(cli([str(self.m[name])]), 1, name)

    def test_shells_and_cavities(self):
        _, ok = check(self.m["hollow_cube.stl"])
        self.assertEqual(ok["problems"], [])  # 속 빈 공간의 면이 안쪽을 향하는 것은 바름
        self.assertAlmostEqual(ok["volume"], 7000.0, places=2)
        for name, vol in (("hollow_cube.stl", 7000.0), ("hollow_wrong.stl", 7000.0), ("two_shells_one_inverted.stl", 8125.0)):
            if name != "hollow_cube.stl":
                self.assertEqual(check(self.m[name])[1]["inverted_shells"], 1, name)
            out = self.d / f"fixed_{name}"
            sc.write_binary(out, sc.fix(sc.read_stl(self.m[name].read_bytes())[1]))
            _, r = check(out)
            self.assertEqual(r["problems"], [], name)
            self.assertAlmostEqual(r["volume"], vol, places=2, msg=name)  # 속 빈 공간을 메우지 않음

    def test_corner_touch_and_near_collinear(self):
        self.assertEqual(check(self.m["corner_touch.stl"])[1]["nonmanifold_vertices"], 1)
        self.assertEqual(check(self.m["nonmanifold.stl"])[1]["nonmanifold_vertices"], 0)  # 모서리 공유는 모서리 문제로
        _, nc = check(self.m["near_collinear.stl"])
        self.assertEqual((nc["degenerate"], nc["boundary_edges"], nc["nonmanifold_edges"]), (1, 0, 0))

    def test_cli_guards(self):
        src = self.d / "guard.stl"
        src.write_bytes(self.m["inside_out.stl"].read_bytes())
        before = src.read_bytes()
        self.assertEqual(cli([str(src), "--fix", str(src)]), 2)  # 원본 덮어쓰기 거부
        self.assertEqual(cli([str(src), "--fix", str(src), "--force"]), 2)  # --force여도 원본은 거부
        self.assertEqual(src.read_bytes(), before)
        other = self.d / "other.stl"
        other.write_bytes(b"x")
        self.assertEqual(cli([str(src), "--fix", str(other)]), 2)  # 이미 있는 파일은 --force 없이 거부
        self.assertEqual(cli([str(src), "--fix", str(other), "--force"]), 1)  # 원본 메시에 문제가 있어 1
        self.assertEqual(check(other)[1]["problems"], [])
        for w in ("nan", "inf", "-1", "1e-310"):
            self.assertEqual(cli([str(self.m["cube_binary.stl"]), "--weld", w]), 2, w)
        self.assertEqual(cli([str(self.m["cube_binary.stl"]), "--fix", str(self.d / "no_dir" / "x.stl")]), 2)  # 쓰기 실패
        self.assertEqual(cli([str(self.m["two_solids.stl"])]), 2)  # 첫 endsolid 뒤 내용을 조용히 버리지 않음


if __name__ == "__main__":
    unittest.main()
