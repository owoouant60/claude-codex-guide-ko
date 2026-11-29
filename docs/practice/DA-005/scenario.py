"""DA-005 실습용 가짜 공정 자료 (MIT — docs/practice/LICENSE). 시드를 고정한 난수라 매번 같다.

충전 무게(g): 목표 500, 공정 표준편차 0.6.
- 1~30번: 관리 상태(기준 구간)
- 31~49번: 관리 상태
- 50~69번: 평균이 +0.9g(1.5σ) 옮겨 감(노즐 마모를 흉내)
- 70~80번: 다시 맞췄지만 조금씩 오름(추세)
규격 한계는 498~502g(고객 요구) — 관리 한계와 다르다.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

TARGET, SIGMA = 500.0, 0.6
SPEC = (498.0, 502.0)


def fill_weights(seed: int = 5) -> list[float]:
    rng = random.Random(seed)
    xs = [rng.gauss(TARGET, SIGMA) for _ in range(49)]
    xs += [rng.gauss(TARGET + 0.9, SIGMA) for _ in range(20)]
    xs += [TARGET + 0.12 * k + rng.gauss(0, 0.15) for k in range(11)]
    return [round(x, 2) for x in xs]


def subgroups(seed: int = 9, groups: int = 40, n: int = 5) -> list[list[float]]:
    """한 시간에 5개씩 잰 지름(mm). 31번째 묶음부터 평균이 0.02mm 커짐."""
    rng = random.Random(seed)
    out = []
    for g in range(groups):
        mu = 25.00 + (0.02 if g >= 30 else 0.0)
        out.append([round(rng.gauss(mu, 0.01), 4) for _ in range(n)])
    return out


def write_csv(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["번호", "무게"])
        for i, v in enumerate(fill_weights(), start=1):
            w.writerow([i, f"{v:.2f}"])
    return path


def write_groups_csv(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["시간", "지름"])
        for g, vals in enumerate(subgroups(), start=1):
            for v in vals:
                w.writerow([g, f"{v:.4f}"])
    return path
