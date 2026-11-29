"""EN-009 예제 결과 파일 만들기 (MIT — docs/practice/LICENSE).

- 막대 해석 결과: bar_fe로 요소 10·20·40개(간격 비 2)를 풀어 절점·요소 CSV를 씀(실제 계산 결과).
- 단위가 다른 내보내기: 같은 해석을 in·psi로 씀.
- 날카로운 모서리 가짜 결과: 격자를 줄일수록 최대 응력이 계속 커지는 '가짜' 숫자(실제 해석 아님, 발산 판정을 보이려는 것).
- 진동 가짜 결과: 격자를 줄일 때 값이 오르내리는 '가짜' 숫자.
"""
from __future__ import annotations

import csv
from pathlib import Path

import bar_fe

BAR = bar_fe.Bar()
MESHES = (10, 20, 40)


def bar_set(folder: Path, meshes=MESHES) -> dict[int, tuple[Path, Path]]:
    return {n: bar_fe.write(BAR, n, folder, f"bar-n{n}") for n in meshes}


def imperial(folder: Path, n: int = 40) -> tuple[Path, Path]:
    return bar_fe.write(BAR, n, folder, f"bar-n{n}-imperial", length="in", stress="psi")


def fake_peak(folder: Path, name: str, values_mpa: list[float]) -> list[Path]:
    """한 요소에 최대 응력만 다른 가짜 결과 파일들(격자 3개, 굵은 것부터)."""
    out = []
    for k, peak in enumerate(values_mpa):
        path = folder / f"{name}-{k + 1}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["elem", "x (mm)", "stress (MPa)"])
            w.writerow([1, 0, f"{peak * 0.4:.6g}"])
            w.writerow([2, 10, f"{peak:.6g}"])
            w.writerow([3, 20, f"{peak * 0.5:.6g}"])
        out.append(path)
    return out


NOTCH = [210.0, 265.0, 334.0]       # 굵은 격자 -> 촘촘한 격자, 차이가 줄지 않고 커짐(가짜)
WOBBLE = [98.0, 103.0, 100.0]       # 오르내림(가짜)
