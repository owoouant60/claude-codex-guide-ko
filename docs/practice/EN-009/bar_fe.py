"""bar_fe - 1차원 막대 유한요소 해석기(선형 요소) - EN-009 실습용 결과 파일을 만든다 (MIT — docs/practice/LICENSE).

문제: 길이 L의 막대, x=0 고정, 단면적 A(x) = A0 (1 - t x / L)(t=0이면 일정), 끝(x=L)에 축 하중 P, 길이마다 고른 축 하중 q.
유도(이 가이드의 계산, 평형과 훅의 법칙): 내력 N(x) = P + q (L - x), 응력 sigma = N / A, 변형률 du/dx = N / (E A).
  t > 0:  u(x) = L / (t E A0) * [C ln(1 / a) + (q L / t)(1 - a)],  a = 1 - t x / L,  C = P + q L (t - 1) / t
  t = 0:  u(x) = (P x + q (L x - x^2 / 2)) / (E A0)
요소: 길이 h = L / n, 강성 E A(요소 가운데) / h, 고른 하중은 양 끝 절점에 q h / 2씩. 3중 대각 연립방정식을 토마스 방법으로 푼다.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Bar:
    L: float = 1.0          # m
    E: float = 200e9        # Pa
    A0: float = 1e-4        # m^2 (100 mm^2)
    t: float = 0.5          # 끝 단면적 = A0 (1 - t)
    P: float = 10_000.0     # N
    q: float = 2_000.0      # N/m

    def area(self, x: float) -> float:
        return self.A0 * (1 - self.t * x / self.L)

    def force(self, x: float) -> float:
        return self.P + self.q * (self.L - x)

    def stress(self, x: float) -> float:
        return self.force(x) / self.area(x)

    def u(self, x: float) -> float:
        if self.t == 0:
            return (self.P * x + self.q * (self.L * x - x * x / 2)) / (self.E * self.A0)
        a = 1 - self.t * x / self.L
        c = self.P + self.q * self.L * (self.t - 1) / self.t
        return self.L / (self.t * self.E * self.A0) * (c * math.log(1 / a) + self.q * self.L / self.t * (1 - a))


def thomas(sub: list[float], diag: list[float], sup: list[float], rhs: list[float]) -> list[float]:
    n = len(diag)
    c, d = [0.0] * n, [0.0] * n
    c[0], d[0] = sup[0] / diag[0], rhs[0] / diag[0]
    for i in range(1, n):
        m = diag[i] - sub[i] * c[i - 1]
        c[i] = sup[i] / m if i < n - 1 else 0.0
        d[i] = (rhs[i] - sub[i] * d[i - 1]) / m
    x = [0.0] * n
    x[-1] = d[-1]
    for i in range(n - 2, -1, -1):
        x[i] = d[i] - c[i] * x[i + 1]
    return x


def solve(bar: Bar, n: int) -> tuple[list[float], list[float], list[float], list[float]]:
    """절점 x·u와 요소 가운데 x·응력."""
    if n < 1:
        raise ValueError("요소 수는 1 이상")
    h = bar.L / n
    xs = [i * h for i in range(n + 1)]
    k = [bar.E * bar.area((xs[e] + xs[e + 1]) / 2) / h for e in range(n)]
    diag, off, f = [0.0] * (n + 1), [0.0] * (n + 1), [0.0] * (n + 1)
    for e in range(n):
        diag[e] += k[e]
        diag[e + 1] += k[e]
        off[e] -= k[e]  # 절점 e와 e+1 사이
        f[e] += bar.q * h / 2
        f[e + 1] += bar.q * h / 2
    f[n] += bar.P
    # 절점 0은 고정(u=0) -> 절점 1..n만 풂
    sub = [0.0] + [off[i - 1] for i in range(2, n + 1)]
    sup = [off[i] for i in range(1, n)] + [0.0]
    u = [0.0] + thomas(sub, diag[1:], sup, f[1:])
    mids = [(xs[e] + xs[e + 1]) / 2 for e in range(n)]
    stress = [bar.E * (u[e + 1] - u[e]) / h for e in range(n)]
    return xs, u, mids, stress


LEN = {"mm": 1e-3, "m": 1.0, "in": 0.0254}
STR = {"MPa": 1e6, "Pa": 1.0, "psi": 6894.757}


def write(bar: Bar, n: int, folder: Path, name: str, length: str = "mm", stress: str = "MPa") -> tuple[Path, Path]:
    """해석 결과를 상용 FEA 내보내기처럼 절점·요소 CSV 두 개로 씀(머리글에 단위)."""
    xs, u, mids, s = solve(bar, n)
    folder.mkdir(parents=True, exist_ok=True)
    nodes, elems = folder / f"{name}-nodes.csv", folder / f"{name}-elements.csv"
    with nodes.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["node", f"x ({length})", f"u ({length})"])
        for i, (x, v) in enumerate(zip(xs, u), 1):
            w.writerow([i, f"{x / LEN[length]:.12g}", f"{v / LEN[length]:.12g}"])
    with elems.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["elem", f"x ({length})", f"stress ({stress})"])
        for i, (x, v) in enumerate(zip(mids, s), 1):
            w.writerow([i, f"{x / LEN[length]:.12g}", f"{v / STR[stress]:.12g}"])
    return nodes, elems
