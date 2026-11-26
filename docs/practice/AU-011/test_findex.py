"""findex.py 단위 테스트 (python -m unittest -v test_findex)."""
from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import findex as fx
import sample_corpus

EXTS = {e for e in fx.DEFAULT_EXT}


class FindexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "표본"
        sample_corpus.make_small(self.root)
        self.db = Path(self.tmp.name) / "idx.sqlite"
        self.con = fx.connect(self.db)
        self.first = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)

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
        again = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
        self.assertEqual((again["added"], again["updated"], again["unchanged"]), (0, 0, 5))
        p = self.root / "docs/sub/plan.md"
        p.write_text("프로젝트 일정과 예산 계획 (수정본)\n", encoding="utf-8")
        os.utime(p, ns=(p.stat().st_atime_ns, p.stat().st_mtime_ns + 10**9))
        (self.root / "docs/special.txt").unlink()
        third = fx.index_folder(self.con, self.root, EXTS, 8 * 1024)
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


class SqliteBuild(unittest.TestCase):
    def test_fts5_trigram_available(self):
        con = sqlite3.connect(":memory:")
        con.execute("create virtual table t using fts5(x, tokenize='trigram')")
        con.close()


if __name__ == "__main__":
    unittest.main()
