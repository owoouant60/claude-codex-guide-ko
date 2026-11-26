"""wtplan.py와 git worktree 동작 시험 (python -m unittest -v test_wtplan). git이 필요하다."""
from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import scenario as sc
import wtplan as wp


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = wp.main(argv)
    return code, out.getvalue() + err.getvalue()


class Worktrees(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = sc.build(Path(self.tmp.name))
        self.main = self.p["main"]

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        return (sc.git(self.main, "rev-parse", "HEAD").stdout, sc.git(self.main, "status", "--porcelain").stdout,
                sc.git(self.main, "for-each-ref").stdout)

    def test_predicts_pair_conflict_without_touching_anything(self):
        before = self.state()
        code, text = run(["--repo", str(self.main), "task-a", "task-b", "task-c"])
        self.assertEqual(code, 1)
        self.assertIn("task-a + task-b: 함께 고친 파일 app.py -> 충돌 app.py", text)
        self.assertIn("task-a + task-c: 함께 고친 파일 없음 -> 겹치는 파일 없음", text)
        self.assertEqual(self.state(), before)  # HEAD·작업 트리·참조 그대로

    def test_no_conflict_for_disjoint_branches(self):
        code, text = run(["--repo", str(self.main), "task-a", "task-c"])
        self.assertEqual(code, 0)
        self.assertIn("결과: 충돌 예상 없음", text)

    def test_after_merging_one_the_other_conflicts_with_base(self):
        sc.git(self.main, "merge", "--no-edit", "task-a")
        code, text = run(["--repo", str(self.main), "task-b"])
        self.assertEqual(code, 1)
        self.assertIn("task-b: 바꾼 파일 1개", text)
        self.assertIn("-> 충돌 app.py", text)

    def test_same_branch_cannot_be_checked_out_twice(self):
        p = sc.git(self.main, "worktree", "add", str(Path(self.tmp.name) / "wt-a2"), "task-a", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already used by worktree", p.stderr)

    def test_stash_is_shared_between_worktrees(self):
        sc.write(self.p["wt-c"] / "README.md", "임시 변경\n")
        sc.git(self.p["wt-c"], "stash", "push", "-m", "wt-c-temp")
        self.assertIn("wt-c-temp", sc.git(self.main, "stash", "list").stdout)  # 다른 worktree에서도 보인다

    def test_remove_refuses_unclean_worktree_and_prune_cleans_missing(self):
        sc.write(self.p["wt-c"] / "new.txt", "추적 안 되는 파일\n")
        p = sc.git(self.main, "worktree", "remove", str(self.p["wt-c"]), check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertTrue(self.p["wt-c"].exists())
        shutil.rmtree(self.p["wt-b"])  # 폴더만 지우면 기록이 남는다
        self.assertIn("prunable", sc.git(self.main, "worktree", "list", "--porcelain").stdout)
        sc.git(self.main, "worktree", "prune")
        self.assertNotIn("wt-b", sc.git(self.main, "worktree", "list").stdout)

    def test_input_errors(self):
        self.assertEqual(run(["--repo", str(self.main), "task-z"])[0], 2)
        self.assertEqual(run(["--repo", str(self.main), "task-a", "task-a"])[0], 2)
        self.assertEqual(run(["--repo", str(Path(self.tmp.name) / "없음"), "task-a"])[0], 2)


if __name__ == "__main__":
    unittest.main()
