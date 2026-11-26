"""DA-015 실습용 가상 실험 데이터 만들기 (MIT — docs/practice/LICENSE). 모든 값은 만들어 낸 것이다.

    python sample_data.py <출력 폴더>

같은 결과를 다시 만들 수 있도록 random.Random(시드)의 random()만 쓴다. Python random 문서의 'Notes on Reproducibility'는
같은 시드를 주면 random()이 같은 순서를 낸다는 것을 버전이 바뀌어도 보장한다(다른 함수는 바뀔 수 있음).

만드는 파일 (머리글 user_id,variant,converted):
  normal.csv  사용자 40,000명, 50:50 무작위 배정, 전환율 A 10% · B 11%, 사용자 1%는 같은 행이 한 번 더 기록됨
  srm.csv     normal과 같되, B에서 전환하지 않은 사용자의 3%가 기록 결함으로 빠짐(표본 비율 불일치 + 겉보기 효과 부풀림)
  small.csv   사용자 600명, 전환율 A 10% · B 12% (진짜 차이는 있지만 표본이 작음)
  leak.csv    사용자 4,000명 중 40명이 두 그룹 모두에 기록됨(배정 누수)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from random import Random


def _write(path: Path, rows: list[tuple[str, str, int]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["user_id", "variant", "converted"])
        w.writerows(rows)


def experiment(seed: int, users: int, p_a: float, p_b: float, dup_rate: float = 0.0,
               drop_b_nonconverters: float = 0.0) -> list[tuple[str, str, int]]:
    rng = Random(seed)
    rows: list[tuple[str, str, int]] = []
    for i in range(1, users + 1):
        variant = "A" if rng.random() < 0.5 else "B"
        converted = int(rng.random() < (p_a if variant == "A" else p_b))
        dropped = variant == "B" and not converted and rng.random() < drop_b_nonconverters
        dup = rng.random() < dup_rate
        if dropped:
            continue
        uid = f"u{i:06d}"
        rows.append((uid, variant, converted))
        if dup:  # 같은 사용자의 두 번째 기록(예: 새로 고침). 전환 여부는 사용자 단위로 합쳐야 한다
            rows.append((uid, variant, 0))
    return rows


def make_all(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "normal": experiment(20261126, 40000, 0.10, 0.11, dup_rate=0.01),
        "srm": experiment(20261126, 40000, 0.10, 0.11, dup_rate=0.01, drop_b_nonconverters=0.03),
        "small": experiment(7, 600, 0.10, 0.12),
    }
    leak = experiment(11, 4000, 0.10, 0.10)
    rng = Random(12)
    a_users = [r for r in leak if r[1] == "A"]
    for uid, _, conv in a_users[:40]:  # A 사용자 40명이 B에도 기록됨(배정을 다시 받은 결함)
        leak.append((uid, "B", int(rng.random() < 0.10)))
    files["leak"] = leak
    paths = {}
    for name, rows in files.items():
        paths[name] = out / f"{name}.csv"
        _write(paths[name], rows)
    return paths


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    for name, path in make_all(Path(sys.argv[1])).items():
        print(f"{name}: {path}")
