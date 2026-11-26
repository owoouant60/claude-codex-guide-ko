"""DA-010 실습 시험 (python -m unittest -v test_da010). scikit-learn 내장 데이터와 난수로 만든 가상 데이터만 쓴다."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import baseline as bl
import make_data

PERM = 30  # 시험에서는 순열 30회(가장 작은 p = 1/31)


def cli(args: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = bl.main(args)
    return code, buf.getvalue()


class Baseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        d = Path(cls.tmp.name)
        cls.imb = make_data.imbalanced_noise(d / "imbalanced_noise.csv")
        cls.leak = make_data.leak_noise(d / "leak_noise.csv")
        cls.sorted = make_data.breast_cancer_sorted(d / "breast_cancer_sorted.csv")
        cls.dir = d

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def data(self, csv: Path | None, target: str | None, positive: str):
        f, labels = bl.load(None if csv else "breast_cancer", csv, target)
        return bl.prepare(f, labels, positive, 5)

    def test_breast_cancer_beats_baselines(self):
        res = bl.evaluate(*self.data(None, None, "malignant"), permutations=PERM)
        s = res["summary"]
        self.assertTrue(res["passed"])
        self.assertAlmostEqual(s["기준: most_frequent"]["accuracy"][0], 357 / 569, delta=0.01)
        self.assertGreater(s[bl.MODEL]["balanced_accuracy"][0], 0.9)
        self.assertAlmostEqual(res["permutation"]["p"], 1 / (PERM + 1))  # (C + 1) / (n_permutations + 1), C = 0
        self.assertAlmostEqual(res["permutation"]["score"], s[bl.MODEL]["balanced_accuracy"][0])  # 표와 같은 겹

    def test_positive_class_is_mapped_to_1(self):
        X, y = self.data(None, None, "malignant")
        self.assertEqual(int(y.sum()), 212)  # 내장 데이터의 0(malignant)을 관심 클래스 1로
        res = bl.evaluate(X, y, permutations=PERM)
        self.assertAlmostEqual(res["summary"]["기준: most_frequent"]["average_precision"][0], 212 / 569, delta=0.01)

    def test_folds_are_stratified_on_sorted_data(self):
        res = bl.evaluate(*self.data(self.sorted, "diagnosis", "malignant"), permutations=PERM)
        lo, hi = res["fold_positive_rate"]
        self.assertGreater(lo, 0.35)  # 전체 37.3% — 같은 클래스가 이어진 파일이어도 겹마다 비슷해야 함
        self.assertLess(hi, 0.40)

    def test_imbalanced_accuracy_paradox(self):
        X, y = self.data(self.imb, "label", "yes")
        acc = bl.evaluate(X, y, metric="accuracy", permutations=PERM)
        self.assertGreaterEqual(acc["summary"][bl.MODEL]["accuracy"][0], 0.9)  # 정확도 95%여도
        self.assertEqual(acc["best_baseline"], "기준: most_frequent")  # 늘 'no'라고 답하는 기준도 95%
        self.assertLess(acc["diff"], 0.05)
        self.assertFalse(acc["passed"])
        bal = bl.evaluate(X, y, permutations=PERM)
        self.assertLess(bal["summary"][bl.MODEL]["balanced_accuracy"][0], 0.6)
        self.assertFalse(bal["passed"])

    def test_feature_selection_inside_folds(self):
        X, y = self.data(self.leak, "label", "b")
        res = bl.evaluate(X, y, select_k=25, permutations=PERM)
        self.assertLess(res["summary"][bl.MODEL]["balanced_accuracy"][0], 0.6)  # 정답 없는 데이터 → 우연 수준
        self.assertFalse(res["passed"])
        leaky_X = SelectKBest(f_classif, k=25).fit_transform(X, y)  # 비교: 전체 데이터로 먼저 고르면(누수)
        leaky = cross_val_score(Pipeline([("scale", StandardScaler()), ("model", LogisticRegression(max_iter=5000))]),
                                leaky_X, y, cv=RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=0),
                                scoring="balanced_accuracy")
        self.assertGreater(leaky.mean(), 0.7)

    def test_input_errors(self):
        base = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0] * 2, "label": ["a", "b"] * 6})
        cases = {
            "text": base.assign(city=["서울"] * 12),
            "missing": base.assign(x=[None] + [1.0] * 11),
            "three": base.assign(label=["a", "b", "c"] * 4),
            "infinite": base.assign(x=[float("inf")] + [1.0] * 11),
        }
        for name, df in cases.items():
            path = self.dir / f"{name}.csv"
            df.to_csv(path, index=False)
            code, out = cli(["--csv", str(path), "--target", "label", "--positive", "a"])
            self.assertEqual(code, 2, f"{name}: {out}")
        base.to_csv(self.dir / "ok.csv", index=False)
        for extra in (["--positive", "z"], ["--positive", "a", "--select-k", "5"], ["--positive", "a", "--folds", "7"],
                      ["--positive", "a", "--folds", "2", "--permutations", "10"]):  # 가장 작은 p = 1/11 ≥ 0.05
            code, out = cli(["--csv", str(self.dir / "ok.csv"), "--target", "label", *extra])
            self.assertEqual(code, 2, f"{extra}: {out}")

    def test_same_seed_same_scores(self):
        X, y = self.data(None, None, "malignant")
        a = bl.evaluate(X, y, permutations=5, seed=3)
        b = bl.evaluate(X, y, permutations=5, seed=3)
        c = bl.evaluate(X, y, permutations=5, seed=4)
        self.assertEqual(a["scores"], b["scores"])
        self.assertNotEqual(a["scores"]["기준: stratified"], c["scores"]["기준: stratified"])


if __name__ == "__main__":
    unittest.main()
