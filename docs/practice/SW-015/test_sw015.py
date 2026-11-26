"""SW-015 실습 시험 (python -m unittest -v test_sw015). git이 필요하다."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import history
import propcheck as pc

HERE = Path(__file__).resolve().parent
CHECK = str(HERE / "check_split.py")


def ns(code: str):
    env: dict = {}
    exec(code, env)
    return env["split_amount"]


CORRECT, BUGGY = ns(history.CORRECT), ns(history.BUGGY)


class Properties(unittest.TestCase):
    def test_correct_version_has_no_counterexample(self):
        self.assertIsNone(pc.run(CORRECT, 2000, seed=5, max_total=100000, max_n=50))

    def test_buggy_version_shrinks_to_smallest(self):
        found = pc.run(BUGGY, 1000, seed=1, max_total=100000, max_n=50)
        self.assertIsNotNone(found)
        self.assertEqual(found[1], (1, 2))  # round(0.5) == 0 이라 [0, 0]
        self.assertEqual(pc.shrink(BUGGY, 17611, 37), (1, 2))

    def test_round_half_to_even(self):
        self.assertEqual((round(0.5), round(1.5), round(2.5)), (0, 2, 2))  # 동점이면 짝수 쪽(Python round 문서)

    def test_violation_messages(self):
        self.assertIn("합 9999 != total 10000", pc.violation(BUGGY, 10000, 3))
        self.assertIsNone(pc.violation(CORRECT, 10000, 3))


class BisectScript(unittest.TestCase):
    def run_check(self, code: str | None) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            if code is not None:
                Path(tmp, "money.py").write_bytes(code.encode("utf-8"))
            return subprocess.run([sys.executable, "-B", CHECK], cwd=tmp, capture_output=True).returncode

    def test_exit_codes(self):
        self.assertEqual(self.run_check(history.CORRECT), 0)
        self.assertEqual(self.run_check(history.BUGGY), 1)
        self.assertEqual(self.run_check(history.CORRECT.replace("divmod(total, n)", "divmod(total, n")), 125)  # 시험할 수 없음
        self.assertEqual(self.run_check(None), 125)  # money.py가 없음
        self.assertEqual(self.run_check("config = load_settings()\n" + history.CORRECT), 125)  # 불러오기 중 NameError
        self.assertEqual(self.run_check("def split_amount(total, n):\n    return [total // 0] * n\n"), 1)  # 재현 중 예외 = 나쁨


class Bisect(unittest.TestCase):
    def test_bisect_run_finds_first_bad_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = history.build(Path(tmp))
            repo = info["repo"]
            history.git(repo, "bisect", "start", "HEAD", "v1.0")
            p = history.git(repo, "bisect", "run", sys.executable, "-B", CHECK, check=False)
            bad = history.git(repo, "rev-parse", "refs/bisect/bad").stdout.strip()
            history.git(repo, "bisect", "reset")
            expected = next(sha for sha, msg in info["commits"] if msg == "나누기 단순화")
            self.assertEqual(bad, expected, p.stdout[-500:])
            self.assertEqual(history.git(repo, "status", "--porcelain").stdout, "")  # 판정 스크립트가 작업 트리를 더럽히지 않음


if __name__ == "__main__":
    unittest.main()
