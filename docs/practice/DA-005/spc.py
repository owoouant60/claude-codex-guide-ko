"""spc - 공정 관리도(I-MR, X̄-R)와 이상 신호 규칙(WECO) (가이드 DA-005 실습 자료, MIT - docs/practice/LICENSE).

    python spc.py imr <자료.csv> --column 값 [--baseline 30] [--rules basic|weco|all] [--spec 하한,상한] [--svg 그림.svg]
    python spc.py xbar <자료.csv> --column 값 --subgroup 묶음 [--baseline-groups 25] [--rules ...] [--svg 그림.svg]

- 한계는 기준 구간(Phase I, 처음 N개 - 관리 상태라고 본 자료)에서만 계산하고, 그 뒤 자료(Phase II)를 그 한계로 감시한다.
- I-MR: 중심선 x̄, 한계 x̄ ± 3·MR̄/1.128(1.128은 n=2의 d2). MR 관리도 상한 = 3.267·MR̄(n=2의 D4).
- X̄-R: 한계 x̿ ± A2·R̄, R 관리도 D3·R̄ ~ D4·R̄. 상수는 n=2~5만 둔다(NIST e-Handbook 표).
- 규칙: basic = 1번만, weco = 1~4번, all = 1~6번.
  1 한 점이 ±3σ 밖 · 2 최근 3점 중 2점이 같은 쪽 2σ 밖 · 3 최근 5점 중 4점이 같은 쪽 1σ 밖 · 4 8점 연속 중심선 한쪽
  5 6점 연속 오르거나 내림 · 6 14점 연속 오르내림을 번갈아
- 변동 관리도(MR·R)가 한계를 벗어난 것도 신호로 센다. I·X-bar 관리도의 한계는 MR-bar·R-bar로 만들므로, 변동이 커지면 그 한계도 믿기 어렵다.
- 규격 한계(--spec)는 제품이 쓸 만한지를 보는 것이고, 관리 한계와 다르다 - 둘을 따로 보고한다.
  X-bar 관리도에서도 규격은 묶음 평균이 아니라 측정값 하나하나와 견준다(평균은 개별값보다 덜 퍼지므로).
- 기준 구간의 변동이 0(sigma 추정 0)이면 한계가 한 점으로 줄어 신호를 낼 수 없으므로 입력 오류로 멈춘다.
종료 코드: 0 신호 없음 · 1 신호 있음(I·X-bar 규칙 또는 MR·R 한계 밖) · 2 입력이 틀림(열 없음, 숫자 아님만 남음,
기준 구간 부족·변동 0, 묶음 크기 다름 등). 콘솔에는 cp949에 없는 윗줄 기호 대신 MR-bar·R-bar·X-bar로 쓴다.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

# NIST/SEMATECH e-Handbook 6.3.2.1의 표(n: A2, D3, D4)와 6.3.2.2의 d2(n=2) = 1.128
CONSTANTS = {2: (1.880, 0.0, 3.267), 3: (1.023, 0.0, 2.575), 4: (0.729, 0.0, 2.282), 5: (0.577, 0.0, 2.115)}
D2_N2 = 1.128
RULE_SETS = {"basic": (1,), "weco": (1, 2, 3, 4), "all": (1, 2, 3, 4, 5, 6)}
RULE_TEXT = {1: "±3σ 밖", 2: "3점 중 2점이 같은 쪽 2σ 밖", 3: "5점 중 4점이 같은 쪽 1σ 밖", 4: "8점 연속 한쪽",
             5: "6점 연속 오르거나 내림", 6: "14점 연속 번갈아 오르내림"}
MIN_BASELINE = 20     # 이보다 적으면 거절
ADVISED_BASELINE = 25  # 이보다 적으면 경고(Shewhart: 크기 4인 표본 25개 이상)
CONSOLE_KIND = {"I": "I", "X̄": "X-bar"}  # 콘솔(cp949)에 없는 결합 윗줄 대신


def require_spread(lim: "Limits", what: str) -> None:
    if not lim.sigma > 0:
        raise InputError(f"{what}의 변동이 0(sigma 추정 0) - 한계가 한 점으로 줄어 신호를 낼 수 없음. 측정 분해능·자료를 확인")


class InputError(Exception):
    """입력이 틀림(종료 코드 2)."""


@dataclass
class Limits:
    center: float
    sigma: float  # 점 하나(또는 묶음 평균)의 표준편차 추정

    @property
    def ucl(self) -> float:
        return self.center + 3 * self.sigma

    @property
    def lcl(self) -> float:
        return self.center - 3 * self.sigma


@dataclass
class Chart:
    kind: str
    values: list[float]
    labels: list[str]
    limits: Limits
    baseline: int
    signals: dict[int, list[int]] = field(default_factory=dict)  # 점 번호 → 규칙 번호들
    extra: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def moving_ranges(xs: list[float]) -> list[float]:
    return [abs(b - a) for a, b in zip(xs, xs[1:])]


def imr_limits(xs: list[float]) -> tuple[Limits, float]:
    """기준 구간 xs에서 (개별값 한계, MR̄). σ는 표준편차가 아니라 MR̄/1.128로 추정(공정이 바뀐 구간이 섞여도 덜 부풂)."""
    mr_bar = statistics.fmean(moving_ranges(xs))
    return Limits(statistics.fmean(xs), mr_bar / D2_N2), mr_bar


def xbar_limits(groups: list[list[float]]) -> tuple[Limits, dict]:
    n = len(groups[0])
    a2, d3, d4 = CONSTANTS[n]
    xbars = [statistics.fmean(g) for g in groups]
    ranges = [max(g) - min(g) for g in groups]
    xbb, r_bar = statistics.fmean(xbars), statistics.fmean(ranges)
    return Limits(xbb, a2 * r_bar / 3), {"n": n, "A2": a2, "D3": d3, "D4": d4, "R_bar": r_bar,
                                         "R_lcl": d3 * r_bar, "R_ucl": d4 * r_bar}


def zones(values: list[float], lim: Limits) -> list[float]:
    return [(v - lim.center) / lim.sigma if lim.sigma > 0 else 0.0 for v in values]


def check_rules(values: list[float], lim: Limits, rules=RULE_SETS["weco"], start: int = 0) -> dict[int, list[int]]:
    """각 점에서 그 점으로 끝나는 창이 규칙을 어기면 기록한다. start 이전 점은 검사하지 않는다(창에는 넣음)."""
    z = zones(values, lim)
    out: dict[int, list[int]] = {}
    for i in range(start, len(values)):
        hit = []
        if 1 in rules and abs(z[i]) > 3:
            hit.append(1)
        for rule, (k, m, thr) in {2: (3, 2, 2), 3: (5, 4, 1)}.items():
            if rule in rules and i >= k - 1:
                w = z[i - k + 1:i + 1]
                if (sum(x > thr for x in w) >= m and z[i] > thr) or (sum(x < -thr for x in w) >= m and z[i] < -thr):
                    hit.append(rule)
        if 4 in rules and i >= 7:
            w = z[i - 7:i + 1]
            if all(x > 0 for x in w) or all(x < 0 for x in w):
                hit.append(4)
        if 5 in rules and i >= 5:
            d = [values[j + 1] - values[j] for j in range(i - 5, i)]
            if all(x > 0 for x in d) or all(x < 0 for x in d):
                hit.append(5)
        if 6 in rules and i >= 13:
            d = [values[j + 1] - values[j] for j in range(i - 13, i)]
            if all(x != 0 for x in d) and all((d[j] > 0) != (d[j + 1] > 0) for j in range(len(d) - 1)):
                hit.append(6)
        if hit:
            out[i] = hit
    return out


def run_length(rng, rules, mu: float = 0.0, sigma: float = 1.0, cap: int = 100_000) -> int:
    """평균·σ를 아는 관리 상태 공정에서 첫 신호까지 몇 점인가(오경보까지의 거리)."""
    lim = Limits(mu, sigma)
    window: list[float] = []
    for n in range(1, cap + 1):
        window.append(rng.gauss(mu, sigma))
        if len(window) > 14:
            window.pop(0)
        if len(window) - 1 in check_rules(window, lim, rules, start=len(window) - 1):
            return n
    return cap


def read_csv(path: Path, column: str, subgroup: str | None = None) -> tuple[list[tuple[str, float, str | None]], list[str]]:
    """(번호, 값, 묶음) 목록과 문제 목록. 빈 칸·숫자가 아닌 칸은 건너뛰고 알린다."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None or column not in reader.fieldnames:
                raise InputError(f"열 '{column}'이(가) 없음 - 있는 열: {reader.fieldnames}")
            if subgroup and subgroup not in reader.fieldnames:
                raise InputError(f"묶음 열 '{subgroup}'이(가) 없음")
            rows, problems = [], []
            for lineno, row in enumerate(reader, start=2):
                raw = (row.get(column) or "").strip()
                try:
                    v = float(raw)
                    if not math.isfinite(v):
                        raise ValueError
                except ValueError:
                    problems.append(f"{lineno}행: '{raw}'은(는) 숫자가 아님 - 건너뜀")
                    continue
                rows.append((str(lineno), v, row.get(subgroup) if subgroup else None))
            return rows, problems
    except OSError as e:
        raise InputError(f"파일을 읽지 못함({type(e).__name__})") from None


def imr_chart(values: list[float], baseline: int, rules=RULE_SETS["weco"], labels=None) -> Chart:
    if baseline < MIN_BASELINE or baseline > len(values):
        raise InputError(f"기준 구간은 {MIN_BASELINE}개 이상이고 자료 수({len(values)}개) 이하여야 함")
    lim, mr_bar = imr_limits(values[:baseline])
    require_spread(lim, "기준 구간")
    ch = Chart("I", values, labels or [str(i + 1) for i in range(len(values))], lim, baseline)
    ch.signals = check_rules(values, lim, rules)
    mrs = moving_ranges(values)
    ch.extra = {"MR_bar": mr_bar, "MR_ucl": CONSTANTS[2][2] * mr_bar, "MR_values": mrs,
                "MR_signals": [i + 1 for i, m in enumerate(mrs) if m > CONSTANTS[2][2] * mr_bar]}
    ch.extra["var_signals"] = ch.extra["MR_signals"]  # 점 번호(0부터): 그 점과 앞 점의 이동 범위가 상한 밖
    if baseline < ADVISED_BASELINE:
        ch.warnings.append(f"기준 구간이 {ADVISED_BASELINE}개보다 적음 - 한계가 불안정할 수 있음")
    return ch


def xbar_chart(groups: list[list[float]], names: list[str], baseline: int, rules=RULE_SETS["weco"]) -> Chart:
    sizes = {len(g) for g in groups}
    if len(sizes) != 1:
        raise InputError(f"묶음 크기가 서로 다름({sorted(sizes)}) - 같은 크기의 묶음만 다룸")
    n = sizes.pop()
    if n not in CONSTANTS:
        raise InputError(f"묶음 크기 {n} - 이 도구는 상수표가 있는 2~5만 다룸")
    if baseline < MIN_BASELINE or baseline > len(groups):
        raise InputError(f"기준 묶음은 {MIN_BASELINE}개 이상이고 묶음 수({len(groups)}개) 이하여야 함")
    lim, info = xbar_limits(groups[:baseline])
    require_spread(lim, "기준 묶음")
    xbars = [statistics.fmean(g) for g in groups]
    ch = Chart("X̄", xbars, names, lim, baseline, extra=info)
    ch.signals = check_rules(xbars, lim, rules)
    ranges = [max(g) - min(g) for g in groups]
    ch.extra["R_values"] = ranges
    ch.extra["R_signals"] = [i + 1 for i, r in enumerate(ranges) if r > info["R_ucl"] or r < info["R_lcl"]]
    ch.extra["var_signals"] = [i - 1 for i in ch.extra["R_signals"]]  # 묶음 번호(0부터)
    ch.extra["individuals"] = [v for g in groups for v in g]  # 규격은 측정값 하나하나와 견줌
    if baseline < ADVISED_BASELINE:
        ch.warnings.append(f"기준 묶음이 {ADVISED_BASELINE}개보다 적음 - 한계가 불안정할 수 있음")
    return ch


def svg(ch: Chart, title: str, spec: tuple[float, float] | None = None, width: int = 900, height: int = 360) -> str:
    """점·중심선·관리 한계(실선)·1σ/2σ 띠(점선)·규격 한계(긴 점선)·신호(빨간 테두리)를 그린 SVG."""
    pad_l, pad_r, pad_t, pad_b = 64, 20, 40, 40
    lo = min(min(ch.values), ch.limits.lcl, *(spec or ()))
    hi = max(max(ch.values), ch.limits.ucl, *(spec or ()))
    span = (hi - lo) or 1.0
    lo, hi = lo - span * 0.05, hi + span * 0.05
    n = len(ch.values)

    def X(i):
        return pad_l + (width - pad_l - pad_r) * (i / max(n - 1, 1))

    def Y(v):
        return pad_t + (height - pad_t - pad_b) * (1 - (v - lo) / (hi - lo))

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
             f"<title>{escape(title)}</title>",
             f"<desc>{escape(f'중심선 {ch.limits.center:.3f}, 관리 한계 {ch.limits.lcl:.3f}~{ch.limits.ucl:.3f}, 신호 {len(ch.signals)}점')}</desc>",
             f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
             f'<text x="{pad_l}" y="24" font-size="15" fill="#111111">{escape(title)}</text>']
    bx = X(ch.baseline - 0.5) if ch.baseline < n else None
    if bx:
        parts.append(f'<line x1="{bx:.1f}" y1="{pad_t}" x2="{bx:.1f}" y2="{height - pad_b}" stroke="#666666" stroke-dasharray="2 4"/>')
        parts.append(f'<text x="{bx + 4:.1f}" y="{pad_t + 12}" font-size="11" fill="#444444">기준 구간 끝</text>')
    for k, dash in ((1, "3 5"), (2, "3 5")):
        for sgn in (1, -1):
            v = ch.limits.center + sgn * k * ch.limits.sigma
            parts.append(f'<line x1="{pad_l}" y1="{Y(v):.1f}" x2="{width - pad_r}" y2="{Y(v):.1f}" stroke="#b0b0b0" stroke-dasharray="{dash}"/>')
    for v, name, color in ((ch.limits.ucl, "UCL", "#1f4e9e"), (ch.limits.center, "CL", "#2b7a2b"), (ch.limits.lcl, "LCL", "#1f4e9e")):
        parts.append(f'<line x1="{pad_l}" y1="{Y(v):.1f}" x2="{width - pad_r}" y2="{Y(v):.1f}" stroke="{color}" stroke-width="1.5"/>')
        parts.append(f'<text x="4" y="{Y(v) + 4:.1f}" font-size="11" fill="{color}">{name} {v:.2f}</text>')
    if spec:
        for v, name in ((spec[0], "규격 하한"), (spec[1], "규격 상한")):
            parts.append(f'<line x1="{pad_l}" y1="{Y(v):.1f}" x2="{width - pad_r}" y2="{Y(v):.1f}" stroke="#8a5a00" stroke-dasharray="10 4"/>')
            parts.append(f'<text x="{width - pad_r - 70}" y="{Y(v) - 4:.1f}" font-size="11" fill="#8a5a00">{name}</text>')
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(ch.values))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="#555555" stroke-width="1"/>')
    for i, v in enumerate(ch.values):
        if i in ch.signals:
            rules = ",".join(map(str, ch.signals[i]))
            parts.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4.5" fill="#ffffff" stroke="#c00000" stroke-width="2">'
                         f"<title>{escape(ch.labels[i])}: {v:.3f} - 규칙 {rules}</title></circle>")
        else:
            parts.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="2.5" fill="#333333"/>')
    parts.append("</svg>")
    return "\n".join(parts)


def report(ch: Chart, spec: tuple[float, float] | None, problems: list[str]) -> str:
    lim, e = ch.limits, ch.extra
    kind = CONSOLE_KIND[ch.kind]
    var_name = "MR" if ch.kind == "I" else "R"
    lines = [f"{kind} 관리도: 점 {len(ch.values)}개(기준 구간 {ch.baseline}개) · 중심선 {lim.center:.3f} · "
             f"관리 한계 {lim.lcl:.3f} ~ {lim.ucl:.3f} (σ 추정 {lim.sigma:.4f})"]
    if ch.kind == "I":
        lines.append(f"MR 관리도: MR-bar {e['MR_bar']:.4f} · 상한 {e['MR_ucl']:.4f} · 상한을 넘은 이동 범위 {len(e['MR_signals'])}개")
    else:
        lines.append(f"R 관리도(n={e['n']}): R-bar {e['R_bar']:.4f} · 한계 {e['R_lcl']:.4f} ~ {e['R_ucl']:.4f} · 벗어난 묶음 {len(e['R_signals'])}개")
    for w in ch.warnings + problems:
        lines.append(f"  주의  {w}")
    for i in sorted(ch.signals):
        phase = "기준" if i < ch.baseline else "감시"
        lines.append(f"  신호  {ch.labels[i]}({phase})  값 {ch.values[i]:.3f}  규칙 "
                     + ", ".join(f"{r}({RULE_TEXT[r]})" for r in ch.signals[i]))
    for i in e["var_signals"]:
        phase = "기준" if i < ch.baseline else "감시"
        if ch.kind == "I":
            lines.append(f"  변동  {ch.labels[i]}({phase})  앞 점과의 이동 범위 {e['MR_values'][i - 1]:.3f} > 상한 {e['MR_ucl']:.3f}")
        else:
            lines.append(f"  변동  {ch.labels[i]}({phase})  범위 R {e['R_values'][i]:.4f} - 한계 {e['R_lcl']:.4f} ~ {e['R_ucl']:.4f} 밖")
    if e["var_signals"]:
        lines.append(f"  주의  {var_name} 관리도가 벗어남 - {kind} 관리도의 한계는 {var_name}-bar로 만들므로 함께 믿기 어려움(변동부터 볼 것)")
    if spec:
        if ch.kind == "I":
            out_spec = [v for v in ch.values if not spec[0] <= v <= spec[1]]
            lines.append(f"규격 한계 {spec[0]} ~ {spec[1]}: 벗어난 점 {len(out_spec)}개 (관리 한계 신호 {len(ch.signals)}점과 따로 봄)")
        else:
            ind = e["individuals"]
            out_spec = [v for v in ind if not spec[0] <= v <= spec[1]]
            lines.append(f"규격 한계 {spec[0]} ~ {spec[1]}: 벗어난 측정값 {len(out_spec)}개 / {len(ind)}개 "
                         f"(묶음 평균이 아니라 측정값 하나하나로 셈, 관리 한계 신호와 따로 봄)")
    total = len(ch.signals) + len(e["var_signals"])
    lines.append(f"결과: 신호 {kind} {len(ch.signals)}점 · {var_name} {len(e['var_signals'])}개"
                 + (" - 원인을 조사할 것(관리 상태가 아닐 수 있음)" if total else " - 관리 상태로 보임"))
    return "\n".join(lines)


def has_signal(ch: Chart) -> bool:
    return bool(ch.signals or ch.extra["var_signals"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="공정 관리도(I-MR, X̄-R)와 이상 신호 규칙")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("imr", "xbar"):
        p = sub.add_parser(name)
        p.add_argument("csv")
        p.add_argument("--column", required=True)
        p.add_argument("--rules", choices=sorted(RULE_SETS), default="weco")
        p.add_argument("--spec", help="규격 하한,상한(예: 498,502)")
        p.add_argument("--svg")
        if name == "imr":
            p.add_argument("--baseline", type=int, default=ADVISED_BASELINE)
        else:
            p.add_argument("--subgroup", required=True)
            p.add_argument("--baseline-groups", type=int, default=ADVISED_BASELINE)
    a = ap.parse_args(argv)
    try:
        spec = None
        if a.spec:
            try:
                lo, hi = (float(x) for x in a.spec.split(","))
            except ValueError:
                raise InputError("--spec은 '하한,상한' 꼴") from None
            if lo >= hi:
                raise InputError("규격 하한은 상한보다 작아야 함")
            spec = (lo, hi)
        rows, problems = read_csv(Path(a.csv), a.column, a.subgroup if a.cmd == "xbar" else None)
        if not rows:
            raise InputError("숫자 값이 하나도 없음")
        if a.cmd == "imr":
            ch = imr_chart([v for _, v, _ in rows], a.baseline, RULE_SETS[a.rules], [f"{k}번째 점({ln}행)" for k, (ln, _, _) in enumerate(rows, start=1)])
        else:
            order, groups = [], {}
            for _, v, g in rows:
                if g not in groups:
                    order.append(g)
                    groups[g] = []
                groups[g].append(v)
            ch = xbar_chart([groups[g] for g in order], [f"묶음 {g}" for g in order], a.baseline_groups, RULE_SETS[a.rules])
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    print(report(ch, spec, problems))
    if a.svg:
        Path(a.svg).write_text(svg(ch, f"{ch.kind} 관리도 - {Path(a.csv).name} · {a.column}", spec), encoding="utf-8", newline="\n")
        print(f"그림: {a.svg}")
    return 1 if has_signal(ch) else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
