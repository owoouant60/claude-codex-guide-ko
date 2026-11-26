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

    def test_cleanup_report_lists_what_remove_would_lose(self):
        sc.add_cleanup_cases(self.p, Path(self.tmp.name))
        code, text = run(["--repo", str(self.main), "--cleanup"])
        self.assertEqual(code, 1)
        self.assertIn("git이 무시하는 파일 2개(.env, local.db)", text)
        self.assertIn("[detached] -> 브랜치에 없는 커밋 1개", text)
        self.assertIn("잠김 - 잠근 까닭", text)
        self.assertRegex(text, r"wt-b \[task-b\] -> 지워도 잃을 것 없음")

    def test_remove_deletes_ignored_files_without_force(self):
        sc.add_cleanup_cases(self.p, Path(self.tmp.name))
        self.assertEqual(sc.git(self.p["wt-c"], "status", "--short").stdout, "")  # 그냥 status에는 안 보인다
        self.assertEqual(sc.git(self.main, "worktree", "remove", str(self.p["wt-c"]), check=False).returncode, 0)
        self.assertFalse((self.p["wt-c"] / ".env").exists())  # .env·local.db도 함께 사라짐

    def test_detached_commit_is_only_found_by_fsck_after_remove(self):
        sc.add_cleanup_cases(self.p, Path(self.tmp.name))
        wd = self.p["wt-d"]
        sha = sc.git(wd, "rev-parse", "HEAD").stdout.strip()
        self.assertIn(sha[:7], sc.git(wd, "reflog", "--format=%h").stdout)  # 지우기 전에는 그 worktree의 reflog에 있다
        sc.git(self.main, "worktree", "remove", str(wd))
        self.assertNotIn(sha[:7], sc.git(self.main, "reflog", "--all", "--format=%h").stdout)
        self.assertIn(f"dangling commit {sha}", sc.git(self.main, "fsck", "--lost-found").stdout)
        sc.git(self.main, "branch", "rescue", sha)  # 되살리기
        self.assertEqual(sc.git(self.main, "rev-parse", "rescue").stdout.strip(), sha)

    def test_locked_worktree_needs_unlock(self):
        sc.add_cleanup_cases(self.p, Path(self.tmp.name))
        r = sc.git(self.main, "worktree", "remove", "--force", str(self.p["wt-a"]), check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("locked", r.stderr)
        sc.git(self.main, "worktree", "unlock", str(self.p["wt-a"]))
        self.assertEqual(sc.git(self.main, "worktree", "remove", "--force", str(self.p["wt-a"]), check=False).returncode, 0)

    def test_input_errors(self):
        self.assertEqual(run(["--repo", str(self.main), "task-z"])[0], 2)
        self.assertEqual(run(["--repo", str(self.main), "task-a", "task-a"])[0], 2)
        self.assertEqual(run(["--repo", str(Path(self.tmp.name) / "없음"), "task-a"])[0], 2)
        self.assertEqual(run(["--repo", str(self.main)])[0], 2)  # 브랜치도 --cleanup도 없음


if __name__ == "__main__":
    unittest.main()
