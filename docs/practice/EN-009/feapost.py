"""feapost - FEA 결과 후처리: 결과 CSV 검증·단위 통일·관심 값 추출·격자 수렴(GCI) 판정 (가이드 EN-009 실습 자료, MIT — docs/practice/LICENSE).

격자 수렴 방법은 NASA Glenn NPARC Alliance의 'Examining Spatial (Grid) Convergence'를 따른다(2026-11-29 확인):
- 격자 1이 가장 촘촘하다. 세 격자의 간격 비 r이 같아야 하고, r >= 1.1이어야 한다.
- 관찰 차수 p = ln((f3 - f2) / (f2 - f1)) / ln(r)
- Richardson 외삽 f(h=0) ~ f1 + (f1 - f2) / (r^p - 1)
- GCI12 = Fs |(f1 - f2) / f1| / (r^p - 1), 안전 계수 Fs는 격자 3개 이상 1.25, 격자 2개 3.0
- 점근 범위 확인: GCI23 = r^p GCI12 이므로 GCI23 / (r^p GCI12)가 1에 가까워야 한다.
  (이 가이드의 계산: p를 같은 세 값에서 구하면 이 비는 f1/f2와 같다 - 그래서 이론 차수와도 견준다, --expected-order)
단위 환산은 NIST SP 811 부록 B.8을 따른다(in = 0.0254 m, ft = 0.3048 m는 정확값, psi = 6 894.757 Pa, ksi = 6 894 757 Pa).
결과 값이 NaN·무한대이거나 칸 수가 맞지 않으면 건너뛰지 않고 멈춘다(실패한 요소를 숨기지 않음).

    python feapost.py qoi 결과.csv --value stress [--x x] [--qoi max|min|absmax|at:1000mm] [--assume-unit MPa] [--x-unit mm] [--ident node]
    (값·위치 열의 머리글에 '이름 (단위)'가 없으면 멈춘다 - 짐작하지 않음. --assume-unit은 값, --x-unit은 위치 열의 단위)
    python feapost.py study a.csv b.csv c.csv --value stress --h 4,2,1 [--qoi max] [--expected-order 1] [--reference 200MPa] [--allowable 250MPa]
    python feapost.py study a.csv b.csv --value u --h 2,1 --order 2      # 격자 2개: 차수를 가정, Fs = 3.0
    python feapost.py gci 0.97050 0.96854 0.96178 --r 2                 # 값만으로(격자 1이 먼저)
종료 코드: 0 수렴(점근 범위 안) · 1 수렴을 확인하지 못함(진동·발산·점근 범위 밖·격자 2개) · 2 입력 오류
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

UNITS = {  # 단위 -> (종류, SI로 바꾸는 곱)
    "m": ("length", 1.0), "cm": ("length", 1e-2), "mm": ("length", 1e-3), "in": ("length", 0.0254), "ft": ("length", 0.3048),
    "Pa": ("stress", 1.0), "kPa": ("stress", 1e3), "MPa": ("stress", 1e6), "GPa": ("stress", 1e9),
    "psi": ("stress", 6894.757), "ksi": ("stress", 6894757.0),
    "-": ("none", 1.0), "1": ("none", 1.0),
}
SHOW = {"length": "mm", "stress": "MPa", "none": "-"}  # 보고에 쓰는 단위
FS_THREE, FS_TWO = 1.25, 3.0
MIN_RATIO = 1.1
RATIO_TOL = 0.01  # 두 간격 비가 1% 넘게 다르면 '같은 r'이 아님
EXTRA = "__extra__"


class InputError(Exception):
    pass


@dataclass
class Result:
    path: Path
    x: list[float]  # m
    v: list[float]  # SI
    kind: str
    unit: str  # 파일에 적힌 단위


def split_header(h: str) -> tuple[str, str | None]:
    m = re.fullmatch(r"\s*(.*?)\s*\(\s*([^()]*?)\s*\)\s*", h or "")
    return (m.group(1), m.group(2)) if m else ((h or "").strip(), None)


def unit_info(unit: str) -> tuple[str, float]:
    if unit not in UNITS:
        raise InputError(f"모르는 단위 '{unit}' - 쓸 수 있는 단위: {', '.join(UNITS)}")
    return UNITS[unit]


def show(value: float, kind: str) -> str:
    unit = SHOW[kind]
    return f"{value / UNITS[unit][1]:.6g} {unit}"


def parse_quantity(text: str, kind: str | None = None) -> tuple[float, str]:
    """'200MPa' · '1000 mm' -> (SI 값, 종류)"""
    m = re.fullmatch(r"\s*([-+0-9.eE]+)\s*([A-Za-z-]+)\s*", text)
    if not m:
        raise InputError(f"'{text}'은(는) '숫자+단위' 꼴이 아님(예: 200MPa)")
    k, f = unit_info(m.group(2))
    if kind and k != kind:
        raise InputError(f"'{text}'의 단위 종류({k})가 값의 종류({kind})와 다름")
    return float(m.group(1)) * f, k


def require_x_unit(path: Path, xc: str) -> str:
    raise InputError(f"{path.name}: 위치 열 '{xc}'에 단위가 없음 - 머리글에 'x (mm)'처럼 적거나 --x-unit으로 정할 것(m로 짐작하지 않음)")


def read_result(path: Path, value: str, x: str = "x", ident: str | None = None, assume_unit: str | None = None,
                x_unit: str | None = None) -> Result:
    path = Path(path)
    try:
        f = path.open(newline="", encoding="utf-8-sig")  # csv 문서: 파일은 newline=''로 열 것
    except OSError as e:
        raise InputError(f"{path.name}: 열 수 없음({type(e).__name__})") from None
    try:
        with f:
            return _read(path, f, value, x, ident, assume_unit, x_unit)
    except UnicodeDecodeError:
        raise InputError(f"{path.name}: UTF-8로 읽지 못함 - 엑셀이면 'CSV UTF-8'로 다시 저장할 것") from None


def _read(path: Path, f, value: str, x: str, ident: str | None, assume_unit: str | None, x_unit: str | None) -> Result:
    reader = csv.DictReader(f, restkey=EXTRA, restval=None)
    heads = reader.fieldnames or []
    names = [split_header(h)[0].lower() for h in heads]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise InputError(f"{path.name}: 이름이 같은 열이 둘 이상({', '.join(dup)}) - 어느 열을 쓸지 모름")
    cols = {split_header(h)[0].lower(): h for h in heads}

    def col(name: str) -> str:
        if name.lower() not in cols:
            raise InputError(f"{path.name}: '{name}' 열이 없음 - 있는 열: {', '.join(heads) or '(없음)'}")
        return cols[name.lower()]

    xc, vc = col(x), col(value)
    ic = col(ident) if ident else None
    xu, vu = split_header(xc)[1], split_header(vc)[1]
    if vu is None:
        if not assume_unit:
            raise InputError(f"{path.name}: '{vc}' 열에 단위가 없음 - 머리글에 '이름 (단위)'로 적거나 --assume-unit으로 정할 것")
        vu = assume_unit
    if xu is None:
        xu = x_unit or require_x_unit(path, xc)
    xk, xf = unit_info(xu)
    if xk != "length":
        raise InputError(f"{path.name}: 위치 열 '{xc}'의 단위가 길이가 아님")
    vk, vf = unit_info(vu)
    xs, vs, seen = [], [], set()
    for row in reader:
        line = reader.line_num
        if EXTRA in row:
            raise InputError(f"{path.name} {line}행: 칸이 머리글보다 많음")
        if any(v is None for v in row.values()):
            raise InputError(f"{path.name} {line}행: 칸이 모자람")
        try:
            xv, vv = float(row[xc]), float(row[vc])
        except ValueError:
            raise InputError(f"{path.name} {line}행: 숫자가 아님 ({row[xc]!r}, {row[vc]!r})") from None
        if not (math.isfinite(xv) and math.isfinite(vv)):
            raise InputError(f"{path.name} {line}행: NaN·무한대 값 - 해석이 실패한 곳일 수 있음, 건너뛰지 않음")
        if ic:
            num = row[ic].strip()
            if num in seen:
                raise InputError(f"{path.name} {line}행: 번호 {num}이(가) 두 번 나옴")
            seen.add(num)
        xs.append(xv * xf)
        vs.append(vv * vf)
    if not vs:
        raise InputError(f"{path.name}: 값이 없음")
    return Result(path, xs, vs, vk, vu)


def qoi(res: Result, spec: str = "max") -> tuple[float, float]:
    """관심 값과 그 위치(m)."""
    if spec in ("max", "min", "absmax"):
        key = {"max": lambda i: res.v[i], "min": lambda i: -res.v[i], "absmax": lambda i: abs(res.v[i])}[spec]
        i = max(range(len(res.v)), key=key)
        return res.v[i], res.x[i]
    if spec.startswith("at:"):
        where, _ = parse_quantity(spec[3:], "length")
        pts = sorted(zip(res.x, res.v))
        if not pts[0][0] <= where <= pts[-1][0]:
            raise InputError(f"{res.path.name}: 위치 {spec[3:]}이(가) 결과 범위 밖")
        for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
            if x0 <= where <= x1:
                t = 0.0 if x1 == x0 else (where - x0) / (x1 - x0)
                return v0 + t * (v1 - v0), where  # 두 점 사이를 직선으로
        return pts[-1][1], where
    raise InputError(f"모르는 관심 값 '{spec}' - max·min·absmax·at:<위치><단위>")


def converge(f1: float, f2: float, f3: float, r: float, fs: float = FS_THREE, asym_tol: float = 0.1,
             expected: float | None = None, order_tol: float = 0.3) -> dict:
    """격자 1(가장 촘촘)·2·3의 값과 일정한 간격 비 r로 수렴을 판정.
    주의(이 가이드의 계산): p를 같은 세 값에서 구하면 r^p = (f3 - f2)/(f2 - f1)이라 점근 비 = f1/f2가 된다.
    즉 점근 비는 '두 촘촘한 격자의 값이 가까운가'만 말해 준다. 그래서 이론 차수(expected)와도 견준다."""
    out = {"p": None, "fext": None, "gci12": None, "gci23": None, "asym": None}
    if f1 == 0:
        raise InputError("가장 촘촘한 격자의 값이 0 - 상대 오차를 셀 수 없음")
    e21, e32 = f2 - f1, f3 - f2
    if e21 == 0 and e32 == 0:
        return {**out, "status": "변화 없음", "ok": True, "gci12": 0.0, "fext": f1}
    if e21 == 0 or e32 == 0:
        return {**out, "status": "판정 불가(두 격자의 값이 같음)", "ok": False}
    ratio = e32 / e21
    if ratio < 0:
        return {**out, "status": "진동(격자를 줄일 때 값이 오르내림)", "ok": False}
    p = math.log(ratio) / math.log(r)
    if p <= 0:
        return {**out, "p": p, "status": "발산(격자를 줄일수록 값이 더 크게 바뀜 - 특이점 의심)", "ok": False}
    rp = r ** p
    fext = f1 + (f1 - f2) / (rp - 1)
    gci12 = fs * abs((f1 - f2) / f1) / (rp - 1)
    gci23 = fs * abs((f2 - f3) / f2) / (rp - 1)
    asym = gci23 / (rp * gci12)
    if abs(asym - 1) > asym_tol:
        status, ok = "수렴하는 듯하나 점근 범위 밖(격자를 더 줄여 볼 것)", False
    elif expected is not None and abs(p - expected) > order_tol:
        status, ok = f"관찰 차수가 이론 차수와 다름(p={p:.2f}, 이론 {expected:g}) - 점근 범위 밖이거나 해석·후처리 문제", False
    elif expected is None:
        status, ok = "수렴(점근 비 확인 - 이론 차수는 주지 않음)", True
    else:
        status, ok = f"수렴(점근 범위 안, 관찰 차수가 이론 차수 {expected:g}에 가까움)", True
    return {"p": p, "fext": fext, "gci12": gci12, "gci23": gci23, "asym": asym, "status": status, "ok": ok}


def two_mesh(f1: float, f2: float, r: float, p: float) -> dict:
    if not p > 0:
        raise InputError(f"--order {p:g} - 가정한 차수는 0보다 커야 함")
    if f1 == 0:
        raise InputError("가장 촘촘한 격자의 값이 0 - 상대 오차를 셀 수 없음")
    rp = r ** p
    return {"p": p, "fext": f1 + (f1 - f2) / (rp - 1), "gci12": FS_TWO * abs((f1 - f2) / f1) / (rp - 1),
            "status": f"격자 2개 - 차수를 p={p:g}로 가정(Fs={FS_TWO}), 점근 범위는 확인 못 함", "ok": False}


def mesh_ratio(hs: list[float]) -> float:
    ratios = [b / a for a, b in zip(hs, hs[1:])]
    if any(r < MIN_RATIO for r in ratios):
        raise InputError(f"격자 간격 비 {', '.join(f'{r:.3f}' for r in ratios)} - 적어도 {MIN_RATIO}이어야 함")
    if len(ratios) == 2 and abs(ratios[1] / ratios[0] - 1) > RATIO_TOL:
        raise InputError(f"격자 간격 비가 서로 다름({ratios[0]:.3f}, {ratios[1]:.3f}) - 이 도구는 일정한 r만 다룸")
    return ratios[0]


def study(files: list[Path], value: str, hs: list[float], spec: str = "max", x: str = "x", order: float | None = None,
          assume_unit: str | None = None, asym_tol: float = 0.1, expected: float | None = None,
          x_unit: str | None = None, ident: str | None = None) -> tuple[list[tuple[float, float, Result]], dict, str]:
    if len(files) not in (2, 3) or len(hs) != len(files):
        raise InputError("결과 파일 2~3개와 같은 수의 --h 값이 필요함")
    if any(h <= 0 for h in hs):
        raise InputError("--h 값은 0보다 커야 함")
    rows = []
    for path, h in zip(files, hs):
        res = read_result(path, value, x, ident=ident, assume_unit=assume_unit, x_unit=x_unit)
        rows.append((h, qoi(res, spec)[0], res))
    kinds = {res.kind for _, _, res in rows}
    if len(kinds) != 1:
        raise InputError(f"파일마다 값의 종류가 다름({', '.join(sorted(kinds))})")
    rows.sort(key=lambda t: t[0])  # 가장 촘촘한 격자(간격이 가장 작은 것)가 격자 1
    r = mesh_ratio([h for h, _, _ in rows])
    vals = [f for _, f, _ in rows]
    if len(rows) == 3:
        res = converge(vals[0], vals[1], vals[2], r, asym_tol=asym_tol, expected=expected)
    else:
        if order is None:
            raise InputError("격자 2개로는 차수를 셀 수 없음 - --order로 가정한 차수를 줄 것")
        res = two_mesh(vals[0], vals[1], r, order)
    res["r"] = r
    res["expected"] = expected
    return rows, res, kinds.pop()


def report(rows, res: dict, kind: str, spec: str, value: str, reference: float | None = None,
           allowable: float | None = None) -> list[str]:
    lines = [f"관심 값: {spec} {value} · 격자 {len(rows)}개(간격 {' / '.join(f'{h:g}' for h, _, _ in rows)}, r = {res['r']:.3f})"]
    for k, (h, f, r) in enumerate(rows, 1):
        lines.append(f"  격자 {k}{'(가장 촘촘)' if k == 1 else ''} h={h:g}: {show(f, kind)}   <- {r.path.name} ({r.unit})")
    if res["p"] is not None:
        lines.append(f"관찰 차수 p = {res['p']:.4f}" + ("(가정)" if len(rows) == 2 else ""))
    if res["fext"] is not None and res.get("gci12") is not None:
        extra = ""
        if res.get("gci23") is not None:
            extra = f" · GCI23 {res['gci23'] * 100:.4g}% · 점근 비 {res['asym']:.4f}"
        lines.append(f"외삽 값 {show(res['fext'], kind)} · GCI12 {res['gci12'] * 100:.4g}%{extra}")
    lines.append(f"판정: {res['status']}" + (f" - 가장 촘촘한 격자 값의 불확실성 약 +/-{res['gci12'] * 100:.3g}%" if res["ok"] else ""))
    f1 = rows[0][1]
    if reference is not None:
        tail = f" · 외삽 오차 {(res['fext'] - reference) / reference * 100:+.4g}%" if res["fext"] is not None else ""
        lines.append(f"기준값 {show(reference, kind)}과 비교: 격자 1 오차 {(f1 - reference) / reference * 100:+.4g}%{tail}")
    if allowable is not None:
        if res["ok"] and res["fext"] and res.get("expected") is not None:
            worst = max(abs(res["fext"]), abs(f1)) * (1 + res["gci12"])
            lines.append(f"허용 값 {show(allowable, kind)} 대비 여유 {allowable / worst:.3f}배(외삽 값·격자 1 중 큰 값에 GCI를 더한 값 기준)")
        elif res["ok"]:
            lines.append("허용 값 대비 여유: 계산하지 않음 - 이론 차수(--expected-order)와 견주지 않은 수렴은 약한 확인이라 여유를 말하지 않음")
        else:
            lines.append("허용 값 대비 여유: 계산하지 않음 - 수렴을 확인하지 못한 값으로는 여유를 말할 수 없음")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="FEA 결과 후처리")
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("qoi")
    q.add_argument("file")
    s = sub.add_parser("study")
    s.add_argument("files", nargs="+")
    s.add_argument("--h", required=True, help="파일 순서대로 격자 간격(비만 중요), 예: 4,2,1")
    s.add_argument("--order", type=float)
    s.add_argument("--reference")
    s.add_argument("--allowable")
    s.add_argument("--asym-tol", type=float, default=0.1)
    s.add_argument("--expected-order", type=float, help="해석 방법의 이론 차수(관찰 차수와 견줌)")
    for p in (q, s):
        p.add_argument("--value", required=True)
        p.add_argument("--x", default="x")
        p.add_argument("--qoi", default="max")
        p.add_argument("--assume-unit", help="값 열의 머리글에 단위가 없을 때 그 단위")
        p.add_argument("--x-unit", help="위치 열의 머리글에 단위가 없을 때 그 단위(예: mm)")
        p.add_argument("--ident", help="번호 열 이름 - 주면 같은 번호가 두 번 나오는지 검사(예: node)")
    g = sub.add_parser("gci")
    g.add_argument("f", nargs=3, type=float, help="격자 1(가장 촘촘)·2·3의 값")
    g.add_argument("--r", type=float, required=True)
    g.add_argument("--expected-order", type=float)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "gci":
            if a.r < MIN_RATIO:
                raise InputError(f"격자 간격 비 {a.r} - 적어도 {MIN_RATIO}이어야 함")
            res = converge(*a.f, a.r, expected=a.expected_order)
            print(f"p = {res['p']:.6f} · 외삽 {res['fext']:.6g} · GCI12 {res['gci12'] * 100:.6f}% · GCI23 {res['gci23'] * 100:.6f}% · "
                  f"점근 비 {res['asym']:.6f}" if res["p"] and res["p"] > 0 else f"p = {res['p']}")
            print(f"판정: {res['status']}")
            return 0 if res["ok"] else 1
        if a.cmd == "qoi":
            res = read_result(Path(a.file), a.value, a.x, ident=a.ident, assume_unit=a.assume_unit, x_unit=a.x_unit)
            v, where = qoi(res, a.qoi)
            print(f"{Path(a.file).name}: 행 {len(res.v)}개 · {a.qoi} {a.value} = {show(v, res.kind)} (위치 {show(where, 'length')})")
            return 0
        hs = [float(t) for t in a.h.split(",")]
        rows, res, kind = study([Path(f) for f in a.files], a.value, hs, a.qoi, a.x, a.order, a.assume_unit, a.asym_tol,
                                a.expected_order, x_unit=a.x_unit, ident=a.ident)
        ref = parse_quantity(a.reference, kind)[0] if a.reference else None
        allow = parse_quantity(a.allowable, kind)[0] if a.allowable else None
        print("\n".join(report(rows, res, kind, a.qoi, a.value, ref, allow)))
        return 0 if res["ok"] else 1
    except (InputError, ValueError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
