"""AU-016 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_au016"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import safebackup as sb
import scenario


def tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = scenario.build(self.base)
        self.clock = scenario.Clock()
        self.repo = sb.Repo(self.base / "저장소", self.clock)

    def backup(self, **kw):
        res = self.repo.backup(self.src, kw.pop("excludes", ["*.tmp"]), **kw)
        self.clock.advance(hours=1)
        return res

    def cli(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = sb.main([str(a) for a in args])
        return code, out.getvalue()


class Backup(Base):
    def test_first_backup_dedupe_empty_dir_exclude(self):
        res = self.backup()
        m, st = res["manifest"], res["stats"]
        self.assertEqual(sorted(f["path"] for f in m["files"]),
                         ["메모.txt", "보고서/2026-11 결산 사본.txt", "보고서/2026-11 결산.txt", "빈 파일.txt", "사진/a.bin", "설정/app.ini"])
        self.assertEqual((st["new"], st["same-content"], st["excluded"]), (5, 1, 1))
        self.assertEqual(m["dirs"], ["빈 폴더"])
        self.assertEqual(len(list(self.repo.objects.glob("*/*"))), 5)

    def test_incremental_and_old_snapshot_kept(self):
        self.backup()
        (self.src / "메모.txt").write_text("할 일: 바뀜\n", encoding="utf-8")
        (self.src / "새 파일.txt").write_text("새로 생김\n", encoding="utf-8")
        (self.src / "설정" / "app.ini").unlink()
        st = self.backup()["stats"]
        self.assertEqual((st["new"], st["unchanged"]), (2, 4))
        first, second = self.repo.ids()
        self.assertIn("설정/app.ini", [f["path"] for f in self.repo.load(first)["files"]])
        self.assertNotIn("설정/app.ini", [f["path"] for f in self.repo.load(second)["files"]])
        st = self.backup(rehash=True)["stats"]
        self.assertEqual((st["unchanged"], st["same-content"]), (0, 6))  # 모두 다시 읽지만 내용이 같아 새로 저장하지 않음

    def test_changed_during_backup(self):
        def once(p, attempt):
            if p.name == "메모.txt" and attempt == 1:
                with open(p, "a", encoding="utf-8") as f:
                    f.write("읽는 중에 덧붙임\n")

        m = self.backup(after_copy=once)["manifest"]
        memo = next(f for f in m["files"] if f["path"] == "메모.txt")
        self.assertEqual(memo["sha256"], hashlib.sha256((self.src / "메모.txt").read_bytes()).hexdigest())  # 다시 읽은 내용

        def always(p, attempt):
            if p.name == "메모.txt":
                with open(p, "a", encoding="utf-8") as f:
                    f.write("또\n")

        m = self.backup(after_copy=always, rehash=True)["manifest"]
        self.assertEqual(m["skipped"], [{"path": "메모.txt", "reason": "백업하는 동안 계속 바뀜"}])
        self.assertEqual(list(self.repo.tmp.glob("*")), [])  # 쓰다 만 임시 파일을 남기지 않음

    @unittest.skipUnless(sys.platform == "win32", "Windows의 바이트 범위 잠금(msvcrt.locking)으로만 재현")
    def test_locked_file_skipped_not_crash(self):
        import msvcrt
        with open(self.src / "사진" / "a.bin", "rb+") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                code, out = self.cli("backup", self.src, self.repo.root, "--exclude", "*.tmp")
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        self.assertEqual(code, 1)
        self.assertIn("사진/a.bin  읽지 못함(PermissionError)", out)
        self.assertEqual(len(self.repo.load(self.repo.ids()[-1])["files"]), 5)

    def test_repo_inside_source_and_lock(self):
        inner = sb.Repo(self.src / "백업", self.clock)
        m = inner.backup(self.src, ["*.tmp"])["manifest"]
        self.assertIn({"path": "백업", "reason": "저장소 자신(원본 안에 있음) — 건너뜀"}, m["skipped"])
        with self.assertRaises(sb.Refused):
            sb.Repo(self.src, self.clock).backup(self.src / "보고서")  # 원본이 저장소 안
        (self.repo.root).mkdir(parents=True, exist_ok=True)
        (self.repo.root / "lock").write_text("123", encoding="utf-8")
        with self.assertRaises(sb.Refused):
            self.backup()
        (self.repo.root / "lock").unlink()
        self.backup()
        self.assertFalse((self.repo.root / "lock").exists())

    def test_crash_before_manifest_leaves_no_snapshot(self):
        self.backup()
        real = os.replace

        def boom(a, b):
            if str(b).endswith(".json"):
                raise OSError("목록을 쓰기 직전에 멈춤(흉내)")
            return real(a, b)

        (self.src / "메모.txt").write_text("바뀜\n", encoding="utf-8")
        os.replace = boom
        try:
            with self.assertRaises(OSError):
                self.backup()
        finally:
            os.replace = real
        self.assertEqual(len(self.repo.ids()), 1)  # 반쯤 쓴 스냅숏은 없음
        v = self.repo.verify(self.repo.ids())
        self.assertEqual((v["problems"], v["orphans"]), ([], 1))
        self.assertEqual(len(v["leftovers"]), 1)


class VerifyRestore(Base):
    def corrupt(self, rel: str) -> Path:
        sha = next(f["sha256"] for f in self.repo.load(self.repo.ids()[-1])["files"] if f["path"] == rel)
        obj = self.repo.obj_path(sha)
        data = bytearray(obj.read_bytes())
        data[0] ^= 1
        obj.write_bytes(bytes(data))
        return obj

    def test_verify_detects_corruption_and_missing(self):
        self.backup()
        self.assertEqual(self.cli("verify", self.repo.root)[0], 0)
        self.corrupt("사진/a.bin")
        sha = next(f["sha256"] for f in self.repo.load(self.repo.ids()[-1])["files"] if f["path"] == "설정/app.ini")
        self.repo.obj_path(sha).unlink()
        res = self.repo.verify(self.repo.ids())
        self.assertEqual(sorted((p["path"], p["problem"]) for p in res["problems"]),
                         [("사진/a.bin", "손상(해시 다름)"), ("설정/app.ini", "보관본 없음")])
        self.assertEqual(self.cli("verify", self.repo.root, "--all")[0], 1)

    def test_restore_full_partial_and_refusals(self):
        self.backup()
        target = self.base / "복원"
        res = self.repo.restore(self.repo.ids()[-1], target)
        want = {k: v for k, v in tree(self.src).items() if not k.endswith(".tmp")}
        self.assertEqual((tree(target), res["problems"]), (want, []))
        self.assertTrue((target / "빈 폴더").is_dir())
        self.assertEqual((target / "메모.txt").stat().st_mtime_ns, (self.src / "메모.txt").stat().st_mtime_ns)
        part = self.base / "일부"
        self.repo.restore(self.repo.ids()[-1], part, ["보고서/*"])
        self.assertEqual(sorted(tree(part)), ["보고서/2026-11 결산 사본.txt", "보고서/2026-11 결산.txt"])
        with self.assertRaises(sb.Refused):
            self.repo.restore(self.repo.ids()[-1], target)  # 비어 있지 않은 대상
        self.corrupt("사진/a.bin")
        bad = self.base / "손상"
        res = self.repo.restore(self.repo.ids()[-1], bad)
        self.assertEqual(res["problems"], [{"path": "사진/a.bin", "problem": "손상(해시 다름) — 복원하지 않음"}])
        self.assertFalse((bad / "사진" / "a.bin").exists())
        self.assertEqual(list((bad / "사진").glob("*.restoring")), [])

    def test_unsafe_manifest_refused_before_writing(self):
        self.backup()
        sid = self.repo.ids()[-1]
        m = self.repo.load(sid)
        good = m["files"][0]
        for evil in ("../밖.txt", "C:/Windows/x.txt", "/etc/x", "a/../../b", "설정/CON.txt", "a:b.txt", "끝 점.", "a\\b.txt"):
            with self.subTest(evil=evil):
                scenario.craft_manifest(self.repo, sid, {**m, "files": [good, {**good, "path": evil}]})  # 확인 값까지 맞춘 목록
                target = self.base / "대상"
                with self.assertRaises(sb.Refused):
                    self.repo.restore(sid, target)
                self.assertFalse(target.exists())
        self.assertFalse((self.base / "밖.txt").exists())

    def test_manifest_integrity_and_case_clash(self):
        self.backup()
        sid = self.repo.ids()[-1]
        path = self.repo.snaps / f"{sid}.json"
        original = path.read_bytes()
        path.write_bytes(original.replace("메모.txt".encode("utf-8"), "메로.txt".encode("utf-8"), 1))  # 목록만 한 글자 바뀜
        with self.assertRaises(sb.Refused) as cm:
            self.repo.load(sid)
        self.assertIn("확인 값이 다름", str(cm.exception))
        self.assertEqual(self.cli("verify", self.repo.root)[0], 2)
        self.assertEqual(self.cli("restore-test", self.repo.root)[0], 2)
        path.write_bytes(original)
        (self.repo.snaps / f"{sid}.sha256").unlink()
        with self.assertRaises(sb.Refused) as cm:
            self.repo.load(sid)
        self.assertIn("확인 값 파일", str(cm.exception))
        m = json.loads(original.decode("utf-8"))
        memo = next(f for f in m["files"] if f["path"] == "메모.txt")
        scenario.craft_manifest(self.repo, sid, {**m, "files": m["files"] + [{**memo, "path": "메모.TXT"}]})
        target = self.base / "겹침"
        with self.assertRaises(sb.Refused) as cm:
            self.repo.restore(sid, target)
        self.assertIn("대소문자만 다른", str(cm.exception))
        self.assertFalse(target.exists())

    def test_restore_test_and_diff(self):
        self.backup()
        res = self.repo.restore_test(self.repo.ids()[-1], self.src)
        self.assertEqual((res["restored"], res["problems"], res["mismatch"], res["diff"]["new"]), (6, [], [], ["cache/run.tmp"]))
        (self.src / "메모.txt").write_text("바뀜\n", encoding="utf-8")
        (self.src / "빈 파일.txt").unlink()
        d = self.repo.restore_test(self.repo.ids()[-1], self.src)["diff"]
        self.assertEqual((d["changed"], d["gone"]), (["메모.txt"], ["빈 파일.txt"]))
        self.corrupt("메모.txt")
        code, out = self.cli("restore-test", self.repo.root)
        self.assertEqual(code, 1)
        self.assertIn("실패", out)


class Prune(Base):
    def test_retention_and_garbage(self):
        for day in range(20):  # 하루 두 번씩 20일
            (self.src / "메모.txt").write_text(f"{day}일째\n", encoding="utf-8")
            self.backup()
            self.clock.advance(hours=5)
            self.backup()
            self.clock.advance(hours=18)
        ids = self.repo.ids()
        self.assertEqual(len(ids), 40)
        plan = self.repo.prune(keep_last=2, keep_daily=7, keep_weekly=4)
        self.assertEqual((len(plan["keep"]), len(self.repo.ids())), (len(plan["keep"]), 40))  # --yes 없으면 아무것도 지우지 않음
        created = {s: sb.dt.datetime.fromisoformat(self.repo.load(s)["created"]) for s in ids}
        kept_days = {created[s].date() for s in plan["keep"]}
        kept_weeks = {created[s].isocalendar()[:2] for s in plan["keep"]}
        self.assertTrue(set(sorted({c.date() for c in created.values()})[-7:]) <= kept_days)  # 최근 7일은 하루에 하나씩
        self.assertTrue(set(sorted({c.isocalendar()[:2] for c in created.values()})[-4:]) <= kept_weeks)  # 최근 4주는 주에 하나씩
        self.assertTrue(set(ids[-2:]) <= set(plan["keep"]) and len(plan["keep"]) <= 2 + 7 + 4)
        res = self.repo.prune(keep_last=2, keep_daily=7, keep_weekly=4, yes=True)
        self.assertEqual(sorted(self.repo.ids()), res["keep"])
        self.assertEqual(self.repo.verify(self.repo.ids())["orphans"], 0)  # 쓰이지 않게 된 보관본도 지움
        self.assertEqual(self.repo.verify(self.repo.ids())["problems"], [])
        with self.assertRaises(sb.Refused):
            self.repo.prune(keep_last=0)
        (self.repo.snaps / f"{self.repo.ids()[0]}.json").write_text("{깨짐", encoding="utf-8")
        with self.assertRaises(sb.Refused):
            self.repo.prune(keep_last=1, yes=True)  # 읽지 못하는 목록이 있으면 정리하지 않음

    def test_prune_refused_while_backup_runs(self):
        self.backup()
        for rel in ("메모.txt", "설정/app.ini", "빈 파일.txt"):
            (self.src.joinpath(*rel.split("/"))).write_text(f"{rel} 바뀜\n", encoding="utf-8")
        other = sb.Repo(self.repo.root, self.clock)  # 같은 저장소를 다른 프로세스가 연 것처럼
        seen = {}

        def during(p, attempt):  # 두 번째 백업이 '설정/app.ini'를 막 저장한 뒤
            if p.name == "app.ini" and not seen:
                try:
                    other.prune(keep_last=1, yes=True)
                    seen["apply"] = "지움"
                except sb.Refused as e:
                    seen["apply"] = str(e)
                seen["plan"] = other.prune(keep_last=1)
                seen["verify_locked"] = other.verify(other.ids())["locked"]

        res = self.repo.backup(self.src, ["*.tmp"], after_copy=during)
        self.assertIn("진행 중", seen["apply"])  # 정리는 거절
        self.assertTrue(seen["plan"]["locked"] and not seen["plan"]["applied"])
        self.assertTrue(seen["verify_locked"])
        self.assertEqual(res["manifest"]["skipped"], [])
        v = self.repo.verify(self.repo.ids())
        self.assertEqual((v["problems"], v["locked"]), ([], False))  # 새 스냅숏의 보관본이 모두 있음
        self.clock.advance(hours=1)
        self.assertEqual(self.repo.prune(keep_last=1, yes=True)["applied"], True)  # 백업이 끝난 뒤에는 정리됨
        self.assertEqual(self.repo.verify(self.repo.ids())["problems"], [])
        self.assertFalse((self.repo.root / "lock").exists())


class Cli(Base):
    def test_exit_codes_and_dry_run(self):
        code, out = self.cli("backup", self.src, self.repo.root, "--exclude", "*.tmp", "--dry-run")
        self.assertEqual((code, self.repo.ids()), (0, []))
        self.assertIn("드라이런(쓰지 않음): 파일 6개 — 새로 저장 5", out)  # 실제 백업과 같은 수(같은 내용은 하나로)
        self.assertEqual(self.cli("backup", self.src, self.repo.root, "--exclude", "*.tmp")[0], 0)
        self.assertEqual(self.cli("backup", self.base / "없는 폴더", self.repo.root)[0], 2)
        self.assertEqual(self.cli("restore", self.repo.root, "없는ID", self.base / "x")[0], 2)
        code, out = self.cli("restore", self.repo.root, "latest", self.base / "r", "--dry-run")
        self.assertEqual(code, 0)
        self.assertFalse((self.base / "r").exists())
        blocker = self.base / "드라이브 없음"  # 저장소 자리에 파일이 있어 폴더를 만들 수 없음(빠진 드라이브 흉내)
        blocker.write_text("x", encoding="utf-8")
        code, out = self.cli("backup", self.src, blocker / "저장소")
        self.assertEqual(code, 2)  # 추적(1)이 아니라 '닿지 못함'(2)
        self.assertIn("닿지 못함", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
