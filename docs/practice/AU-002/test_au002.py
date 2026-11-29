"""AU-002 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_au002

시험마다 새 임시 폴더에 가짜 파일을 만들고(setUp), 끝나면 지운다(addCleanup). 내 실제 파일은 건드리지 않는다.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dupfind as df

BIG = b"A" * (70 * 1024)  # 앞부분 64 KiB보다 큰 파일


def junction(link: Path, target: Path) -> bool:
    """정션(폴더를 다른 폴더로 잇는 Windows의 연결)을 만든다. 관리자 권한이 없어도 된다."""
    if os.name != "nt":
        return False
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    return r.returncode == 0 and link.exists()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name) / "자료"
        self.top.mkdir()

    def make(self, rel: str, data: bytes, mtime: int | None = None) -> Path:
        p = self.top / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        if mtime is not None:
            os.utime(p, ns=(mtime, mtime))
        return p

    def snapshot(self, root: Path | None = None) -> dict[str, str]:
        root = root or self.top.parent
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}

    def groups(self, rule="oldest", **kw):
        files, skipped = df.walk(str(self.top), kw.get("skip", []), set(kw.get("exclude", [])), kw.get("min_size", 1))
        return df.find_groups(files, rule), skipped

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = df.main(list(args))
        return code, out.getvalue(), err.getvalue()


class Find(Base):
    def test_groups_by_content(self):
        self.make("사진/a.jpg", BIG)
        self.make("사진 복사본/a (1).jpg", BIG)
        self.make("사진/뒤만 다름.jpg", BIG[:-1] + b"B")  # 크기·앞부분 64 KiB가 같아도 전체가 다르면 중복 아님
        self.make("문서/보고서.txt", b"report")
        self.make("문서/보고서 - 복사본.txt", b"report")
        self.make("문서/같은 크기 다른 내용.txt", b"REPORT")
        self.make("빈1.txt", b"")
        self.make("빈2.txt", b"")  # 빈 파일은 보지 않음
        gs, _ = self.groups()
        found = sorted(sorted(os.path.relpath(p, self.top) for p in [g.keep.path] + [e.path for e in g.extra]) for g in gs)
        self.assertEqual(found, [[os.path.join("문서", "보고서 - 복사본.txt"), os.path.join("문서", "보고서.txt")],
                                 [os.path.join("사진 복사본", "a (1).jpg"), os.path.join("사진", "a.jpg")]])
        self.assertEqual(gs[0].sha256, hashlib.sha256(BIG).hexdigest())  # 큰 파일 먼저, 전체 SHA-256
        self.assertEqual(len(self.groups(min_size=100)[0]), 1)  # 100바이트보다 작은 파일은 빼기

    def test_hard_link_is_same_file(self):
        a = self.make("a.txt", b"same bytes")
        os.link(a, self.top / "a-링크.txt")  # 같은 파일의 다른 이름
        self.assertEqual(self.groups()[0], [])  # 옮겨도 용량이 늘지 않으므로 중복이 아님
        self.make("진짜 사본.txt", b"same bytes")
        gs, _ = self.groups()
        self.assertEqual(len(gs), 1)
        self.assertEqual(len(gs[0].extra), 1)
        self.assertEqual(len(gs[0].same_file), 1)  # 하드 링크 이름은 옮기지 않고 따로 알림

    def test_keep_rules(self):
        self.make("옛날/a.txt", b"x" * 10, mtime=1_000_000_000_000_000_000)
        self.make("새것/아주 긴 이름의 사본.txt", b"x" * 10, mtime=1_700_000_000_000_000_000)
        self.make("b.txt", b"x" * 10, mtime=1_500_000_000_000_000_000)
        keep = {r: os.path.relpath(self.groups(r)[0][0].keep.path, self.top) for r in ("oldest", "newest", "shortest")}
        self.assertEqual(keep, {"oldest": os.path.join("옛날", "a.txt"), "newest": os.path.join("새것", "아주 긴 이름의 사본.txt"),
                                "shortest": "b.txt"})

    def test_skips_links_hold_and_excluded(self):
        self.make("a.txt", b"dup")
        self.make("링크.txt", b"dup")
        self.make("보관/dupfind-20261129-000000.csv", b"original,moved_to,sha256,size,status\n")
        self.make("보관/a.txt", b"dup")
        self.make(".git/a.txt", b"dup")
        real_islink = os.path.islink
        with mock.patch("os.path.islink", side_effect=lambda p: p.endswith("링크.txt") or real_islink(p)):
            gs, skipped = self.groups(exclude=[".git"])
        self.assertEqual(gs, [])  # 링크·보관 폴더·제외 폴더를 빼면 a.txt 하나뿐
        text = "\n".join(skipped)
        self.assertIn("링크 건너뜀", text)
        self.assertIn("보관 폴더로 보여 건너뜀", text)
        self.assertIn("폴더 건너뜀", text)

    def test_junction_is_not_followed(self):
        outside = self.top.parent / "바깥"  # 찾을 폴더 밖
        outside.mkdir()
        (outside / "원본.jpg").write_bytes(b"P" * 5000)
        os.utime(outside / "원본.jpg", ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
        self.make("사진.jpg", b"P" * 5000)
        if not junction(self.top / "연결", outside):
            self.skipTest("정션을 만들 수 없음(Windows의 mklink /J 필요)")
        files, skipped = df.walk(str(self.top), [], set(), 1)
        self.assertEqual([os.path.relpath(f.path, self.top) for f in files], ["사진.jpg"])  # 정션 너머는 세지 않음
        self.assertTrue(any(s.startswith(("정션 폴더 건너뜀", "재분석 지점 폴더 건너뜀")) for s in skipped), skipped)
        with mock.patch("os.path.isjunction", None, create=True):  # Python 3.12 미만처럼 isjunction이 없어도
            self.assertEqual(df.link_kind(str(self.top / "연결")), "재분석 지점")
        hold = self.top.parent / "보관"
        code, out, _ = self.cli("move", str(self.top), "--to", str(hold), "--keep", "newest", "--apply")
        self.assertEqual(code, 0)
        self.assertTrue((outside / "원본.jpg").is_file())  # 검토 M-1의 재현(바깥\원본.jpg가 옮겨짐)이 막힘
        self.assertFalse(hold.exists())


class Move(Base):
    def fill(self):
        self.make("사진/a.jpg", BIG, mtime=1_000_000_000_000_000_000)
        self.make("사진 복사본/a (1).jpg", BIG, mtime=1_600_000_000_000_000_000)
        self.make("문서/보고서.txt", b"report", mtime=1_000_000_000_000_000_000)
        self.make("문서/보고서 - 복사본.txt", b"report", mtime=1_600_000_000_000_000_000)

    def test_dry_run_changes_nothing(self):
        self.fill()
        hold = self.top.parent / "보관"
        before = self.snapshot()
        code, out, _ = self.cli("move", str(self.top), "--to", str(hold))
        self.assertEqual(code, 0)
        self.assertIn("옮길 것 2개(드라이런", out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(hold.exists())  # 드라이런은 보관 폴더도 만들지 않음

    def test_apply_and_manifest(self):
        self.fill()
        hold = self.top.parent / "보관"
        code, out, _ = self.cli("move", str(self.top), "--to", str(hold), "--apply")
        self.assertEqual(code, 0)
        self.assertTrue((hold / "사진 복사본" / "a (1).jpg").is_file())  # 원래 폴더 구조 그대로
        self.assertFalse((self.top / "사진 복사본" / "a (1).jpg").exists())
        self.assertTrue((self.top / "사진" / "a.jpg").is_file())  # 오래된 것을 남김
        manifest = next(hold.glob("dupfind-*.csv"))
        with open(manifest, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["status"] for r in rows], ["moved", "moved"])
        self.assertEqual(rows[0]["sha256"], hashlib.sha256(BIG).hexdigest())
        self.assertEqual(self.cli("scan", str(self.top))[1].splitlines()[-1], "중복 파일이 없습니다.")

    def test_changed_or_taken_destination_is_skipped(self):
        self.fill()
        hold = self.top.parent / "보관"
        gs, _ = self.groups()
        plan = df.plan_moves(str(self.top), str(hold), gs)
        (self.top / "사진 복사본" / "a (1).jpg").write_bytes(BIG[:-1] + b"Z")  # 찾은 뒤 내용이 바뀜
        taken = hold / "문서" / "보고서 - 복사본.txt"
        taken.parent.mkdir(parents=True)
        taken.write_bytes(b"other")  # 보관 폴더에 같은 이름이 이미 있음
        hold.mkdir(exist_ok=True)
        moved, skipped = df.apply_moves(plan, str(hold / "dupfind-test.csv"))
        self.assertEqual(moved, 0)
        self.assertEqual(sorted(s.rsplit(" - ", 1)[1] for s in skipped), ["보관 폴더에 같은 이름이 있음", "찾은 뒤 내용이 바뀜"])
        self.assertEqual(taken.read_bytes(), b"other")  # 덮어쓰지 않음


    def test_junction_appearing_after_plan(self):
        outside = self.top.parent / "바깥"
        outside.mkdir()
        self.make("a.jpg", b"Q" * 3000, mtime=1_000_000_000_000_000_000)
        self.make("하위/b.jpg", b"Q" * 3000, mtime=1_600_000_000_000_000_000)  # 사본(더 새것)
        (outside / "b.jpg").write_bytes(b"Q" * 3000)  # 같은 내용의 바깥 파일
        hold = self.top.parent / "보관"
        gs, _ = self.groups()
        plan = df.plan_moves(str(self.top), str(hold), gs)
        self.assertEqual([os.path.basename(e.path) for e, _, _ in plan], ["b.jpg"])
        os.rename(self.top / "하위", self.top.parent / "옛하위")  # 계획을 세운 뒤 폴더를 정션으로 바꿈(재확인 R-1 재현 1)
        if not junction(self.top / "하위", outside):
            self.skipTest("정션을 만들 수 없음(Windows의 mklink /J 필요)")
        hold.mkdir()
        moved, skipped = df.apply_moves(plan, str(hold / "dupfind-test.csv"), str(self.top), str(hold))
        self.assertEqual((moved, len(skipped)), (0, 1))
        self.assertIn("찾은 뒤 바뀜", skipped[0])
        self.assertTrue((outside / "b.jpg").is_file())  # 바깥 파일은 그대로

    def test_junction_inside_hold_folder(self):
        outside = self.top.parent / "바깥2"
        outside.mkdir()
        self.make("a.jpg", b"R" * 3000, mtime=1_000_000_000_000_000_000)
        self.make("하위/b.jpg", b"R" * 3000, mtime=1_600_000_000_000_000_000)
        hold = self.top.parent / "보관"
        hold.mkdir()
        if not junction(hold / "하위", outside):  # 보관 폴더 안에 미리 있는 정션(재확인 R-1 재현 2)
            self.skipTest("정션을 만들 수 없음(Windows의 mklink /J 필요)")
        code, out, _ = self.cli("move", str(self.top), "--to", str(hold), "--apply")
        self.assertEqual(code, 1)
        self.assertIn("옮길 곳에 정션·링크가 있음", out)
        self.assertEqual(list(outside.iterdir()), [])  # 사본이 정션 너머로 가지 않음
        self.assertTrue((self.top / "하위" / "b.jpg").is_file())

    def test_outside_file_is_not_moved(self):
        outside = self.top.parent / "바깥"
        outside.mkdir()
        (outside / "x.txt").write_bytes(b"dup")
        extra = df.Entry(str(outside / "x.txt"), 3, 0, (1, 1))
        group = df.Group("h", 3, df.Entry(str(self.top / "a.txt"), 3, 0, (1, 2)), [extra])
        notes: list[str] = []
        self.assertEqual(df.plan_moves(str(self.top), str(self.top.parent / "보관"), [group], notes), [])  # 두 번째 확인
        self.assertIn("찾을 폴더 밖의 파일이라 옮기지 않음", notes[0])


class Undo(Base):
    def test_undo_restores_and_conflicts(self):
        self.make("a.txt", b"dup", mtime=1_000_000_000_000_000_000)
        self.make("사본/a.txt", b"dup", mtime=1_600_000_000_000_000_000)
        self.make("b.txt", b"dup2", mtime=1_000_000_000_000_000_000)
        self.make("사본/b.txt", b"dup2", mtime=1_600_000_000_000_000_000)
        hold = self.top.parent / "보관"
        before = self.snapshot(self.top)
        self.assertEqual(self.cli("move", str(self.top), "--to", str(hold), "--apply")[0], 0)
        manifest = str(next(hold.glob("dupfind-*.csv")))
        code, out, _ = self.cli("undo", manifest)
        self.assertEqual(code, 0)
        self.assertIn("되돌릴 것(드라이런", out)
        self.assertFalse((self.top / "사본" / "a.txt").exists())  # 드라이런은 그대로
        (self.top / "사본").mkdir(exist_ok=True)
        (self.top / "사본" / "b.txt").write_bytes(b"new")  # 원래 자리에 새 파일이 생김
        code, out, _ = self.cli("undo", manifest, "--apply")
        self.assertEqual(code, 1)  # 하나는 건너뜀
        self.assertIn("원래 자리에 파일이 있음", out)
        self.assertEqual((self.top / "사본" / "b.txt").read_bytes(), b"new")  # 덮어쓰지 않음
        self.assertEqual((self.top / "사본" / "a.txt").read_bytes(), b"dup")
        (self.top / "사본" / "b.txt").unlink()
        (hold / "사본" / "b.txt").write_bytes(b"changed")
        code, out, _ = self.cli("undo", manifest, "--apply")
        self.assertIn("보관한 뒤 내용이 바뀜", out)
        (hold / "사본" / "b.txt").write_bytes(b"dup2")
        self.assertEqual(self.cli("undo", manifest, "--apply")[0], 1)  # a.txt는 이미 되돌려 '보관 폴더에 없음'
        self.assertEqual(self.snapshot(self.top), before)  # 모두 원래대로


class Cli(Base):
    def test_exit_codes_json_and_errors(self):
        self.make("a.txt", b"dup")
        self.make("b.txt", b"dup")
        code, out, _ = self.cli("scan", str(self.top), "--json")
        data = json.loads(out)
        self.assertEqual((code, len(data["groups"]), data["reclaimable"]), (0, 1, 3))
        self.assertEqual(self.cli("scan", str(self.top / "없는 폴더"))[0], 2)
        self.assertEqual(self.cli("move", str(self.top), "--to", str(self.top))[0], 2)  # 보관 폴더 = 찾을 폴더
        with mock.patch("dupfind.same_drive", return_value=False):
            code, _, err = self.cli("move", str(self.top), "--to", str(self.top.parent / "보관"), "--apply")
        self.assertEqual(code, 2)
        self.assertIn("다른 드라이브", err)
        bad = self.top.parent / "bad.csv"
        bad.write_text("path,where\nx,y\n", encoding="utf-8")
        self.assertEqual(self.cli("undo", str(bad))[0], 2)  # 옮긴 목록 형식이 아님
        self.assertEqual(self.cli("undo", str(self.top.parent / "없음.csv"))[0], 2)


if __name__ == "__main__":
    unittest.main()
