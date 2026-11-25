"""단위 변환·축 응력 계산 도구 (가이드 EN-001 실습 자료, Python 표준 라이브러리만 사용).

사용법:
    python unitcalc.py convert 100 psi kPa
    python unitcalc.py convert 212 degF degC
    python unitcalc.py stress --force 1000 lbf --diameter 0.5 in --to MPa [--yield 250 MPa]
    python unitcalc.py units

변환 계수 출처 (2026-11-25 확인):
- NIST Guide to the SI (SP 811), Appendix B.8 "Factors for Units Listed Alphabetically"
  표에서 굵은 글씨 = 정확한 값(exact). 굵지 않은 값은 표에 적힌 7자리 반올림 값을 그대로 쓴다.
- NIST Metric (SI) Prefixes: kilo 10^3, mega 10^6, centi 10^-2, milli 10^-3

주의: 학습·검산용 도구다. 안전에 관계된 설계는 해당 규격·검증된 소프트웨어·전문가 검토를 따른다.
"""
from __future__ import annotations

import argparse
import difflib
import math
import sys
import traceback
from dataclasses import dataclass

# 종료 코드: 0 정상, 2 입력 오류(모르는 단위·차원 불일치·숫자 아님·argparse 인수 오류), 3 실행 오류(도구 내부 예외)
EXIT_OK, EXIT_INPUT_ERROR, EXIT_RUN_ERROR = 0, 2, 3


@dataclass(frozen=True)
class Unit:
    symbol: str
    quantity: str      # length | area | mass | force | pressure | temperature
    to_si: float       # SI 기본 단위로 바꾸는 곱수 (온도는 별도 처리)
    exact: bool        # NIST 표에서 정확한 값인지
    note: str


INCH = 0.0254   # NIST B.8: inch -> meter 2.54 E-02 (굵은 글씨, exact)
FOOT = 0.3048   # NIST B.8: foot -> meter 3.048 E-01 (exact)

UNITS: dict[str, Unit] = {u.symbol: u for u in [
    Unit("m", "length", 1.0, True, "SI"),
    Unit("km", "length", 1e3, True, "SI 접두어 kilo"),
    Unit("cm", "length", 1e-2, True, "SI 접두어 centi"),
    Unit("mm", "length", 1e-3, True, "SI 접두어 milli"),
    Unit("in", "length", INCH, True, "NIST B.8 inch"),
    Unit("ft", "length", FOOT, True, "NIST B.8 foot"),
    Unit("m2", "area", 1.0, True, "SI"),
    Unit("cm2", "area", 1e-4, True, "(centi)^2"),
    Unit("mm2", "area", 1e-6, True, "(milli)^2"),
    Unit("in2", "area", INCH ** 2, True, "inch^2 (정확한 inch에서 유도)"),
    Unit("ft2", "area", FOOT ** 2, True, "NIST B.8 square foot 9.290 304 E-02"),
    Unit("kg", "mass", 1.0, True, "SI"),
    Unit("g", "mass", 1e-3, True, "SI"),
    Unit("lb", "mass", 0.4535924, False, "NIST B.8 pound (avoirdupois) 4.535 924 E-01 (반올림 값)"),
    Unit("N", "force", 1.0, True, "SI"),
    Unit("kN", "force", 1e3, True, "SI 접두어 kilo"),
    Unit("kgf", "force", 9.80665, True, "NIST B.8 kilogram-force 9.806 65 E+00"),
    Unit("lbf", "force", 4.448222, False, "NIST B.8 pound-force 4.448 222 E+00 (반올림 값)"),
    Unit("Pa", "pressure", 1.0, True, "SI"),
    Unit("kPa", "pressure", 1e3, True, "SI 접두어 kilo"),
    Unit("MPa", "pressure", 1e6, True, "SI 접두어 mega"),
    Unit("bar", "pressure", 1e5, True, "NIST B.8 bar 1.0 E+05"),
    Unit("psi", "pressure", 6894.757, False, "NIST B.8 psi 6.894 757 E+03 (반올림 값)"),
    Unit("K", "temperature", 1.0, True, "SI"),
    Unit("degC", "temperature", 1.0, True, "NIST B.8: T/K = t/°C + 273.15"),
    Unit("degF", "temperature", 1.0, True, "NIST B.8: T/K = (t/°F + 459.67)/1.8"),
]}


class UnitError(ValueError):
    pass


def get_unit(symbol: str) -> Unit:
    if symbol in UNITS:
        return UNITS[symbol]
    # 대소문자만 다른 단위는 제안만 하고 자동으로 고치지 않는다 (mPa 와 MPa 는 10^9배 차이)
    same_letters = [s for s in UNITS if s.lower() == symbol.lower()]
    close = same_letters + [s for s in difflib.get_close_matches(symbol, UNITS.keys(), n=3, cutoff=0.4) if s not in same_letters]
    hint = f" 혹시: {', '.join(close[:3])}" if close else ""
    raise UnitError(f"모르는 단위 '{symbol}'.{hint} (목록: python unitcalc.py units)")


def _to_kelvin(value: float, u: Unit) -> float:
    if u.symbol == "K":
        return value
    if u.symbol == "degC":
        return value + 273.15
    return (value + 459.67) / 1.8   # degF


def _from_kelvin(k: float, u: Unit) -> float:
    if u.symbol == "K":
        return k
    if u.symbol == "degC":
        return k - 273.15
    return k * 1.8 - 459.67          # degF


def convert(value: float, src: str, dst: str) -> float:
    a, b = get_unit(src), get_unit(dst)
    if a.quantity != b.quantity:
        raise UnitError(f"차원이 다릅니다: {src}({a.quantity}) -> {dst}({b.quantity})")
    if a.quantity == "temperature":
        if a.symbol == "K" and value < 0:
            raise UnitError("절대온도는 0 K보다 낮을 수 없습니다.")
        return _from_kelvin(_to_kelvin(value, a), b)
    return value * a.to_si / b.to_si


def axial_stress(force: float, force_unit: str, diameter: float, length_unit: str, out_unit: str) -> dict:
    """원형 봉의 축 응력 σ = F / A, A = π d² / 4."""
    if diameter <= 0:
        raise UnitError("지름은 0보다 커야 합니다.")
    f_n = convert(force, force_unit, "N")
    d_m = convert(diameter, length_unit, "m")
    area_m2 = math.pi * d_m ** 2 / 4
    sigma_pa = f_n / area_m2
    used = [get_unit(force_unit), get_unit(length_unit), get_unit(out_unit)]
    return {
        "force_N": f_n,
        "area_m2": area_m2,
        "area_mm2": area_m2 / 1e-6,
        "stress": convert(sigma_pa, "Pa", out_unit),
        "stress_unit": out_unit,
        "inexact_factors": [u.symbol for u in used if not u.exact],
    }


def sig(x: float, digits: int = 6) -> str:
    return f"{x:.{digits}g}"


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="단위 변환·축 응력 계산")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert", help="값 변환")
    c.add_argument("value", type=float)
    c.add_argument("src")
    c.add_argument("dst")
    s = sub.add_parser("stress", help="원형 봉 축 응력")
    s.add_argument("--force", nargs=2, metavar=("VALUE", "UNIT"), required=True)
    s.add_argument("--diameter", nargs=2, metavar=("VALUE", "UNIT"), required=True)
    s.add_argument("--to", default="MPa")
    s.add_argument("--yield", dest="yield_", nargs=2, metavar=("VALUE", "UNIT"), help="항복 강도(안전율 계산용)")
    sub.add_parser("units", help="단위 목록")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "units":
            for u in UNITS.values():
                print(f"{u.symbol:5} {u.quantity:11} {'exact ' if u.exact else 'rounded'}  {u.note}")
            return 0
        if a.cmd == "convert":
            r = convert(a.value, a.src, a.dst)
            flags = [x for x in (a.src, a.dst) if not get_unit(x).exact]
            print(f"{sig(a.value)} {a.src} = {sig(r, 7)} {a.dst}" + (f"   (반올림 계수 사용: {', '.join(flags)})" if flags else ""))
            return 0
        r = axial_stress(float(a.force[0]), a.force[1], float(a.diameter[0]), a.diameter[1], a.to)
        print(f"하중 F = {sig(r['force_N'])} N")
        print(f"단면적 A = π d²/4 = {sig(r['area_mm2'])} mm²")
        print(f"축 응력 σ = F/A = {sig(r['stress'], 5)} {a.to}")
        if a.yield_:
            y = convert(float(a.yield_[0]), a.yield_[1], a.to)
            print(f"안전율(항복 강도/응력) = {sig(y / r['stress'], 3)}")
        if r["inexact_factors"]:
            print(f"참고: 반올림된 NIST 계수 사용({', '.join(r['inexact_factors'])}) - 유효숫자 약 7자리")
        return 0
    except UnitError as e:
        print(f"오류: {e}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    except ValueError as e:  # --force abc lbf 처럼 숫자가 아닌 값
        print(f"오류: 숫자가 아닌 값 - {e}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    except Exception:  # 도구 내부 결함은 입력 오류(2)와 구분한다
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN_ERROR


if __name__ == "__main__":
    sys.exit(main())
