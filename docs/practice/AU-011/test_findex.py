"""findex.py 단위 테스트 (python -m unittest -v test_findex)."""
from __future__ import annotations

import io
import os
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import findex as fx
import sample_corpus

EXTS = {e for e in fx.DEFAULT_EXT}
WINDOWS = os.name == "nt"


def make_junction(link: Path, target: Path) -> bool:
    """디렉터리 연결(junction) 만들기. Windows에서 관리자 권한 없이 된다. 실패하면 False."""
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    return r.returncode == 0 and os.path.isjunction(link)


class FindexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "표본"
        sample_corpus.make_small(self.root)
        self.db = Path(self.tmp.name) / "idx.sqlite"
        self.con = fx.connect(self.db)
        self.first, self.first_skipped = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def paths(self, query):
        rows, mode = fx.search(self.con, query)
        return sorted(p for p, _ in rows), mode

    def test_first_index_counts_and_pruning(self):
        self.assertEqual(self.first["added"], 5)
        self.assertEqual(self.first["skipped_binary"], 1)  # data/blob.txt
        self.assertEqual(self.first["skipped_big"], 1)  # data/huge.log
        indexed = {r[0] for r in self.con.execute("select path from files")}
        self.assertFalse(any(p.startswith(("node_modules/", ".git/")) for p in indexed))
        self.assertNotIn("data/photo.png", indexed)

    def test_reindex_reads_only_changed(self):
        again, _ = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual((again["added"], again["updated"], again["unchanged"]), (0, 0, 5))
        p = self.root / "docs/sub/plan.md"
        p.write_text("프로젝트 일정과 예산 계획 (수정본)\n", encoding="utf-8")
        os.utime(p, ns=(p.stat().st_atime_ns, p.stat().st_mtime_ns + 10**9))
        (self.root / "docs/special.txt").unlink()
        third, _ = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual((third["updated"], third["removed"], third["unchanged"]), (1, 1, 3))
        self.assertEqual(self.paths("수정본")[0], ["docs/sub/plan.md"])

    def test_three_char_korean_uses_index(self):
        rows, mode = fx.search(self.con, "예산안")
        self.assertIn("MATCH", mode)
        self.assertEqual([p for p, _ in rows], ["docs/회의록-2026-11.md"])
        self.assertIn("[예산안]", rows[0][1])

    def test_two_char_korean_falls_back_to_like(self):
        found, mode = self.paths("예산")
        self.assertIn("LIKE", mode)
        self.assertEqual(found, ["docs/legacy-cp949.txt", "docs/sub/plan.md", "docs/회의록-2026-11.md"])

    def test_case_insensitive_english_and_and(self):
        self.assertEqual(self.paths("budget")[0], ["docs/budget-notes.txt"])
        self.assertEqual(self.paths("예산 계획")[0], ["docs/sub/plan.md"])
        self.assertEqual(self.paths('"검토했다" 예산안')[0], ["docs/회의록-2026-11.md"])

    def test_query_syntax_is_not_injected(self):
        for q in ["NOT", "a OR b", "100%", '"quotes"', "(a", "body:x", "'; drop table files; --"]:
            rows, _ = fx.search(self.con, q)  # 예외 없이 끝나야 한다
            self.assertIsInstance(rows, list)
        self.assertEqual(self.paths("100%")[0], ["docs/special.txt"])
        self.assertEqual(self.con.execute("select count(*) from files").fetchone()[0], 5)

    def test_exit_codes(self):
        quiet = lambda argv: self._quiet(argv)
        self.assertEqual(quiet(["--db", str(self.db), "search", "예산"]), 0)
        self.assertEqual(quiet(["--db", str(self.db), "search", "   "]), 2)  # 빈 검색어
        other = Path(self.tmp.name) / "다른폴더"
        other.mkdir()
        self.assertEqual(quiet(["--db", str(self.db), "index", str(other)]), 2)  # 다른 폴더를 같은 DB에
        self.assertEqual(quiet(["--db", str(self.db), "index", str(self.root / "없음")]), 2)
        bad = Path(self.tmp.name) / "not-a-db.sqlite"
        bad.write_bytes(b"this is not sqlite" * 100)
        self.assertEqual(quiet(["--db", str(bad), "stats"]), 3)  # 손상된 DB -> 실행 오류

    def _quiet(self, argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return fx.main(argv)

    def _run(self, argv):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = fx.main(argv)
        return code, out.getvalue()

    def test_skipped_items_have_reasons(self):
        reasons = dict(self.first_skipped)
        self.assertIn("바이너리", reasons["data/blob.txt"])
        self.assertIn("한도", reasons["data/huge.log"])

    @unittest.skipUnless(WINDOWS, "디렉터리 연결(junction)은 Windows 전용")
    def test_junctions_are_not_followed(self):
        outside = Path(self.tmp.name) / "밖"
        outside.mkdir()
        (outside / "secret.txt").write_text("외부비밀토큰 색인 폴더 밖의 파일\n", encoding="utf-8")
        out_link, loop_link = self.root / "docs" / "바로가기", self.root / "loop"
        if not (make_junction(out_link, outside) and make_junction(loop_link, self.root)):
            self.skipTest("mklink /J 실패")
        self.addCleanup(lambda: [os.rmdir(j) for j in (out_link, loop_link) if os.path.isjunction(j)])
        counts, skipped = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual(counts["skipped_link"], 2)
        self.assertEqual({r for r, _ in skipped if "링크" in _}, {"docs/바로가기", "loop"})
        self.assertEqual(self.paths("외부비밀토큰")[0], [])  # 밖의 파일이 DB에 없다
        paths = [r[0] for r in self.con.execute("select path from files")]
        self.assertEqual(len(paths), 5)  # 자기 자신을 가리키는 연결로 같은 파일이 되풀이되지 않는다
        self.assertFalse(any("바로가기" in p or p.startswith("loop/") for p in paths))

    @unittest.skipUnless(WINDOWS, "msvcrt 잠금은 Windows 전용")
    def test_locked_file_is_skipped_and_reported(self):
        import msvcrt
        locked = self.root / "docs" / "잠김.txt"
        locked.write_text("잠긴파일내용 첫판\n", encoding="utf-8")
        with open(locked, "rb") as fh:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)  # 다른 핸들의 읽기는 PermissionError(13)
            try:
                code, text = self._run(["--db", str(self.db), "index", str(self.root), "--max-kb", "8"])
            finally:
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        self.assertEqual(code, 0)  # 파일 하나 때문에 전체 색인이 실패하지 않는다
        self.assertIn("그대로 5", text)
        self.assertIn("건너뜀 3개:", text)  # 바이너리 1 + 크기 1 + 읽기 오류 1
        self.assertIn("읽기 오류 1", text)
        self.assertIn("건너뜀: docs/잠김.txt  |  읽지 못함(PermissionError", text)
        self.assertEqual(self.paths("잠긴파일내용")[0], [])
        # 잠금이 풀리면 다음 실행에서 들어온다
        counts, _ = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual((counts["added"], counts["skipped_error"]), (1, 0))
        # 이미 색인된 파일이 바뀐 뒤 잠겨 있으면 예전 색인을 지우지 않고 남긴다
        locked.write_text("잠긴파일내용 둘째판\n", encoding="utf-8")
        os.utime(locked, ns=(locked.stat().st_atime_ns, locked.stat().st_mtime_ns + 10**9))
        with open(locked, "rb") as fh:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                counts, _ = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
            finally:
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        self.assertEqual((counts["skipped_error"], counts["removed"]), (1, 0))
        self.assertEqual(self.paths("첫판")[0], ["docs/잠김.txt"])

    @unittest.skipUnless(WINDOWS, "숨김 속성은 Windows 전용")
    def test_hidden_attribute_folder_is_skipped(self):
        hidden = self.root / "숨김폴더"
        hidden.mkdir()
        (hidden / "note.txt").write_text("숨김속성내용\n", encoding="utf-8")
        subprocess.run(["attrib", "+h", str(hidden)], check=True, capture_output=True)
        counts, _ = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual(counts["added"], 0)
        self.assertEqual(self.paths("숨김속성내용")[0], [])

    def test_interrupted_index_keeps_committed_part(self):
        db = Path(self.tmp.name) / "끊김.sqlite"
        calls = []

        def stop_on_second(msg):
            calls.append(msg)
            if len(calls) == 2:
                raise KeyboardInterrupt  # 두 번째 저장 직후 Ctrl+C로 끊긴 상황 흉내

        con = fx.connect(db)
        with self.assertRaises(KeyboardInterrupt):
            fx.index_folder(con, self.root, EXTS, 8 * 1024, commit_every=2, progress=stop_on_second)
        con.close()  # 마지막 저장 이후 반영분은 버려진다
        con = fx.connect(db)
        try:
            kept = con.execute("select count(*) from files").fetchone()[0]
            self.assertEqual(kept, 4)  # 저장된 4개는 남아 있다
            counts, _ = fx.index_folder(con, self.root, EXTS, 8 * 1024, commit_every=2)
            self.assertEqual((counts["unchanged"], counts["added"]), (4, 1))  # 다음 실행은 남은 1개만 읽는다
        finally:
            con.close()
        self.assertEqual([c.split(" · ")[1] for c in calls], ["2개 반영(저장됨)", "4개 반영(저장됨)"])


class PythonVersion(unittest.TestCase):
    def test_old_python_is_refused_with_reason(self):
        self.assertIsNone(fx.python_problem((3, 12, 0)))
        msg = fx.python_problem((3, 11, 9))
        self.assertIn("3.12 이상", msg)
        self.assertIn("isjunction", msg)
        err = io.StringIO()
        with mock.patch.object(fx, "MIN_PYTHON", (99, 0)), redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = fx.main(["--db", "unused.sqlite", "stats"])  # 지금 Python을 '낮은 버전'으로 흉내
        self.assertEqual(code, 2)
        self.assertIn("입력 오류: Python 99.0 이상이 필요합니다", err.getvalue())
        self.assertFalse(Path("unused.sqlite").exists())  # DB를 만들기 전에 멈춘다


class SqliteBuild(unittest.TestCase):
    def test_fts5_trigram_available(self):
        con = sqlite3.connect(":memory:")
        con.execute("create virtual table t using fts5(x, tokenize='trigram')")
        con.close()


if __name__ == "__main__":
    unittest.main()
