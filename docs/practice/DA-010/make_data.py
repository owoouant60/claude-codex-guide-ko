"""DA-010 실습용 CSV 만들기 (MIT — docs/practice/LICENSE). 모든 값은 난수(시드 고정)로 만든 가상 데이터다.

    python make_data.py <폴더>   # imbalanced_noise.csv · leak_noise.csv · breast_cancer_sorted.csv

- imbalanced_noise.csv: 1,000행, 특성 20개(정규 난수), 관심 클래스 'yes' 50개(5%) — 특성과 대상이 무관(정답이 없는 문제)
- leak_noise.csv: 200행, 특성 2,000개(정규 난수), 대상 'a'·'b' 무작위 — scikit-learn '흔한 함정'의 특성 선택 누수 예와 같은 구조(특성 수만 줄임)
- breast_cancer_sorted.csv: scikit-learn 내장 유방암 진단 데이터(569행)를 대상 값으로 정렬(같은 클래스가 이어짐)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.datasets import load_breast_cancer


def imbalanced_noise(path: Path, n: int = 1000, positives: int = 50, features: int = 20, seed: int = 0) -> Path:
    rng = np.random.RandomState(seed)
    df = pd.DataFrame(rng.standard_normal((n, features)).round(4), columns=[f"x{i}" for i in range(features)])
    y = np.array(["no"] * n, dtype=object)
    y[rng.choice(n, positives, replace=False)] = "yes"
    df["label"] = y
    df.to_csv(path, index=False)
    return path


def leak_noise(path: Path, n: int = 200, features: int = 2000, seed: int = 42) -> Path:
    rng = np.random.RandomState(seed)
    df = pd.DataFrame(rng.standard_normal((n, features)).round(4), columns=[f"x{i}" for i in range(features)])
    df["label"] = np.where(rng.choice(2, n) == 1, "b", "a")
    df.to_csv(path, index=False)
    return path


def breast_cancer_sorted(path: Path) -> Path:
    d = load_breast_cancer(as_frame=True)
    df = d.data.copy()
    df["diagnosis"] = np.asarray(d.target_names)[d.target]
    df.sort_values("diagnosis", kind="stable").to_csv(path, index=False)
    return path


def main() -> int:
    if len(sys.argv) != 2:
        print("사용법: python make_data.py <폴더>", file=sys.stderr)
        return 2
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for p in (imbalanced_noise(out / "imbalanced_noise.csv"), leak_noise(out / "leak_noise.csv"),
              breast_cancer_sorted(out / "breast_cancer_sorted.csv")):
        print(f"만듦: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
