"""EN-004 실습용 가상 센서 로그 만들기 (MIT — docs/practice/LICENSE). 모든 값은 만들어 낸 것이다.

    python sample_data.py <출력 폴더>

온도 센서(12비트 ADC)를 1초마다 10분 동안 읽은 로그 sensor.csv (머리글 time,raw)를 만든다.
보정(가상): raw 409 = 0°C, raw 3686 = 100°C. 진짜 온도는 25°C에서 천천히 오르고 작은 잡음이 있다.
일부러 넣은 문제: 빠진 구간 5초(200~204초), 같은 시각 중복 2개(300초), 시계가 1초 되돌아간 기록 1개(400초 뒤),
튀는 값 3개(120·450·520초, +8°C), ADC 포화 4개(560~563초, raw 4095).
같은 결과를 다시 만들 수 있도록 random.Random(시드)의 random()만 쓴다.
"""
from __future__ import annotations

import csv
import datetime as dt
import sys
from pathlib import Path
from random import Random

START = dt.datetime(2026, 11, 26, 9, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))
R0, R100 = 409, 3686


def counts(temp_c: float) -> int:
    return round(R0 + temp_c * (R100 - R0) / 100)


def make_rows(seed: int = 4) -> list[tuple[str, int]]:
    rng = Random(seed)
    rows: list[tuple[str, int]] = []
    for s in range(600):
        temp = 25 + 0.005 * s + (rng.random() - 0.5) * 0.4
        if 200 <= s <= 204:
            continue  # 빠진 구간
        raw = counts(temp + (8 if s in (120, 450, 520) else 0))
        if 560 <= s <= 563:
            raw = 4095  # 포화
        t = (START + dt.timedelta(seconds=s)).isoformat()
        rows.append((t, raw))
        if s == 300:
            rows += [(t, raw), (t, raw)]  # 같은 시각이 두 번 더 기록됨
        if s == 400:
            back = (START + dt.timedelta(seconds=s - 1)).isoformat()
            rows.append((back, raw))  # 시계를 맞추느라 1초 되돌아간 기록
    return rows


def make_all(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "sensor.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["time", "raw"])
        w.writerows(make_rows())
    return {"sensor": path}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    for name, p in make_all(Path(sys.argv[1])).items():
        print(f"{name}: {p}")
