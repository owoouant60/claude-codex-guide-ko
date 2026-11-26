r"""실험 센서 로그 점검·정리 도구 (가이드 EN-004 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(csv·datetime·statistics)만 쓴다.

    python sensorlog.py <log.csv> [--cal 409:0 3686:100] [--check 2048:50 ...] [--check-tol 0.5] [--adc-bits 12] [--window 31]
                                  [--z 3.5] [--out cleaned.csv] [--strict]

입력 CSV: 머리글 time,raw — time은 ISO 8601(예: 2026-11-26T09:00:00+09:00), raw는 ADC 원시값(정수).
두 점 보정은 raw와 물리값이 그 범위에서 직선 관계일 때만 맞다. --check로 보정에 쓰지 않은 기준점(예: 기준 온도계와 함께 읽은 값)을
넣으면 보정값과의 차이를 보여 주고, --check-tol을 넘으면 문제로 센다.
점검: 시각 형식·시간대 섞임, 거꾸로 가는 시각, 같은 시각 중복, 빠진 구간(간격이 기준의 1.5배 초과),
      ADC 포화(0 또는 최댓값), 튀는 값(이동 창 안에서 수정 Z 점수 |M| > 3.5).

설계 근거 (2026-11-26 확인):
- 수정 Z 점수 M = 0.6745(x - 중앙값)/MAD, |M| > 3.5를 이상값 후보로 — NIST/SEMATECH e-Handbook 1.3.5.17
  (Iglewicz·Hoaglin 권장). 이 도구는 시간에 따라 값이 변하는 로그라서 전체가 아니라 '이동 창' 안에서 계산한다(이 가이드의 응용).
- MAD = 중앙값에서 떨어진 거리의 중앙값(SciPy median_abs_deviation 문서, 기본 scale=1.0).
- datetime: fromisoformat는 3.11부터 대부분의 ISO 8601 형식을 받는다. 시간대가 있는 값과 없는 값은 빼거나 크기를 비교하면
  TypeError -> 이 도구는 섞여 있으면 입력 오류로 알린다.
- 기준 간격은 이웃 시각 차이(양수)의 중앙값 — 빠진 구간·중복이 있어도 흔들리지 않게.

종료 코드: 0 점검 완료(문제를 찾아도 0), 1 --strict에서 문제 발견, 2 입력 오류, 3 실행 오류.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import statistics
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path

EXIT_OK, EXIT_PROBLEM, EXIT_INPUT, EXIT_RUN = 0, 1, 2, 3
K = 0.6745  # NIST 1.3.5.17 수정 Z 점수의 상수
GAP_FACTOR = 1.5  # 기준 간격의 1.5배를 넘으면 빠진 구간(이 도구의 기준)


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def mad(values: list[float]) -> float:
    m = statistics.median(values)
    return statistics.median(abs(v - m) for v in values)


def modified_z(x: float, values: list[float]) -> float | None:
    """NIST 1.3.5.17의 수정 Z 점수. MAD가 0이면(값이 거의 같음) 계산할 수 없어 None."""
    d = mad(values)
    return None if d == 0 else K * (x - statistics.median(values)) / d


def parse_point(text: str) -> tuple[float, float]:
    try:
        raw, value = map(float, text.split(":"))
    except ValueError:
        raise InputError(f"'원시값:물리값' 형식이 아닙니다: {text!r}") from None
    return raw, value


def check_points(points: list[str], slope: float, intercept: float, tol: float, unit: str) -> int:
    """보정에 쓰지 않은 기준점에서 보정값과 기준값의 차이를 보여 준다. 허용치를 넘은 개수를 돌려준다."""
    over = 0
    for text in points:
        raw, ref = parse_point(text)
        got = slope * raw + intercept
        bad = abs(got - ref) > tol
        over += bad
        print(f"  기준점 확인: raw {raw:g} -> 보정 {got:.2f}{unit} · 기준 {ref:g}{unit} · 차이 {got - ref:+.2f}{unit} -> "
              + (f"허용치 ±{tol:g}{unit} 초과(이 범위에서 센서가 직선이 아닐 수 있음 - 여러 점 보정이나 제조사 식 필요)" if bad else "통과"))
    return over


def parse_cal(pairs: list[str]) -> tuple[float, float]:
    """두 점 보정 '원시값:물리값' 두 개 -> (기울기, 절편)."""
    try:
        (r1, v1), (r2, v2) = (parse_point(p) for p in pairs)
    except InputError:
        raise InputError("--cal은 '원시값:물리값' 두 개입니다(예: --cal 409:0 3686:100).") from None
    if r1 == r2:
        raise InputError("--cal의 두 원시값이 같습니다.")
    slope = (v2 - v1) / (r2 - r1)
    return slope, v1 - slope * r1


@dataclass
class Row:
    line: int
    time: dt.datetime
    raw: int
    value: float = 0.0
    flag: str = "ok"


@dataclass
class Report:
    rows: list[Row]
    interval: float
    backwards: list[Row] = field(default_factory=list)
    duplicates: list[Row] = field(default_factory=list)
    gaps: list[tuple[Row, Row, float, int]] = field(default_factory=list)  # (앞, 뒤, 초, 빠진 표본 수)
    saturated: list[Row] = field(default_factory=list)
    spikes: list[tuple[Row, float]] = field(default_factory=list)


def load(path: Path) -> list[Row]:
    if not path.is_file():
        raise InputError(f"파일이 없습니다: {path}")
    rows: list[Row] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or not {"time", "raw"} <= set(reader.fieldnames):
            raise InputError(f"머리글에 time, raw 열이 있어야 합니다(실제: {reader.fieldnames}).")
        for line, r in enumerate(reader, start=2):
            try:
                t = dt.datetime.fromisoformat((r["time"] or "").strip())
            except ValueError:
                raise InputError(f"{line}행: ISO 8601 시각이 아닙니다({r['time']!r}).") from None
            try:
                raw = int((r["raw"] or "").strip())
            except ValueError:
                raise InputError(f"{line}행: raw는 정수여야 합니다({r['raw']!r}).") from None
            rows.append(Row(line, t, raw))
    if len(rows) < 3:
        raise InputError("표본이 3개 이상 있어야 합니다.")
    aware = {r.time.tzinfo is not None for r in rows}
    if len(aware) > 1:  # 섞이면 빼기·크기 비교에서 TypeError가 난다(datetime 문서)
        bad = next(r for r in rows if (r.time.tzinfo is None) != (rows[0].time.tzinfo is None))
        raise InputError(f"시간대가 있는 시각과 없는 시각이 섞여 있습니다(처음 다른 행: {bad.line}행).")
    return rows


def check(rows: list[Row], slope: float, intercept: float, adc_bits: int, window: int, z: float) -> Report:
    if window < 3 or window % 2 == 0:
        raise InputError("--window는 3 이상의 홀수여야 합니다.")
    top = 2 ** adc_bits - 1
    diffs = [(b.time - a.time).total_seconds() for a, b in zip(rows, rows[1:])]
    pos = [d for d in diffs if d > 0]
    if not pos:
        raise InputError("시각이 앞으로 가는 표본이 없습니다.")
    rep = Report(rows, statistics.median(pos))
    last = rows[0]
    for r in rows:
        r.value = slope * r.raw + intercept
    for r in rows[1:]:
        d = (r.time - last.time).total_seconds()
        if d < 0:
            r.flag = "backwards"
            rep.backwards.append(r)
            continue  # 기준 시각(last)은 그대로 둔다
        if d == 0:
            r.flag = "duplicate"
            rep.duplicates.append(r)
            continue
        if d > GAP_FACTOR * rep.interval:
            rep.gaps.append((last, r, d, round(d / rep.interval) - 1))
        last = r
    for r in rows:
        if r.flag == "ok" and (r.raw <= 0 or r.raw >= top):
            r.flag = "saturated"
            rep.saturated.append(r)
    ok = [r for r in rows if r.flag in ("ok", "saturated")]  # 포화값도 창에는 넣는다(중앙값·MAD는 몇 개쯤 견딤)
    h = window // 2
    for i, r in enumerate(ok):
        if r.flag != "ok":
            continue
        lo, hi = max(0, i - h), min(len(ok), i + h + 1)
        m = modified_z(r.value, [x.value for x in ok[lo:hi]])
        if m is not None and abs(m) > z:
            r.flag = "spike"
            rep.spikes.append((r, m))
    return rep


def write_clean(rep: Report, out: Path) -> None:
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["time", "raw", "value", "flag"])
        for r in rep.rows:
            w.writerow([r.time.isoformat(), r.raw, f"{r.value:.3f}", r.flag])


def print_report(rep: Report, unit: str, checks: list[str], slope: float, intercept: float, tol: float) -> int:
    n = len(rep.rows)
    clean = [r.value for r in rep.rows if r.flag == "ok"]
    first, last = rep.rows[0].time, max(r.time for r in rep.rows)
    print(f"표본 {n}개 · {first.isoformat()} ~ {last.isoformat()} · 기준 간격 {rep.interval:g}초(이웃 차이의 중앙값)")
    print(f"점검")
    print(f"  거꾸로 가는 시각: {len(rep.backwards)}개" + "".join(f" [{r.line}행 {r.time.isoformat()}]" for r in rep.backwards))
    print(f"  같은 시각 중복: {len(rep.duplicates)}개" + "".join(f" [{r.line}행]" for r in rep.duplicates))
    print(f"  빠진 구간(간격 > 기준 × {GAP_FACTOR:g}): {len(rep.gaps)}곳"
          + "".join(f" [{a.time.time()} ~ {b.time.time()}, {d:g}초, 약 {k}개 빠짐]" for a, b, d, k in rep.gaps))
    print(f"  ADC 포화(0 또는 최댓값): {len(rep.saturated)}개" + "".join(f" [{r.line}행 raw={r.raw}]" for r in rep.saturated))
    print(f"  튀는 값(이동 창 수정 Z 점수): {len(rep.spikes)}개"
          + "".join(f" [{r.line}행 {r.value:.2f}{unit}, M={m:+.1f}]" for r, m in rep.spikes))
    problems = len(rep.backwards) + len(rep.duplicates) + len(rep.gaps) + len(rep.saturated) + len(rep.spikes)
    if checks:
        problems += check_points(checks, slope, intercept, tol, unit)
    if clean:
        print(f"깨끗한 표본 {len(clean)}개: 최소 {min(clean):.2f}{unit} · 중앙값 {statistics.median(clean):.2f}{unit} "
              f"· 평균 {statistics.fmean(clean):.2f}{unit} · 최대 {max(clean):.2f}{unit}")
    print(f"결과: 문제 {problems}건" + (" -> 깨끗한 표본만으로 통계를 냈습니다" if problems else " -> 문제 없음"))
    return problems


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="실험 센서 로그 점검·정리 (시각·빠진 구간·포화·튀는 값)")
    ap.add_argument("csv", type=Path)
    ap.add_argument("--cal", nargs=2, default=["409:0", "3686:100"], help="두 점 보정 '원시값:물리값' (기본 실습용 값)")
    ap.add_argument("--check", action="append", default=[], help="보정에 쓰지 않은 기준점 '원시값:물리값'(여러 번 가능)")
    ap.add_argument("--check-tol", type=float, default=0.5, help="기준점 허용 차이(물리값 단위, 기본 0.5)")
    ap.add_argument("--unit", default="°C")
    ap.add_argument("--adc-bits", type=int, default=12)
    ap.add_argument("--window", type=int, default=31, help="튀는 값 판정 이동 창 크기(홀수). 31은 실습 표본으로 11·21·31·61을 비교해 고른 값")
    ap.add_argument("--z", type=float, default=3.5, help="수정 Z 점수 기준(NIST 1.3.5.17의 권장값 3.5)")
    ap.add_argument("--out", type=Path, help="표시(flag)를 붙인 CSV 저장")
    ap.add_argument("--strict", action="store_true", help="문제가 하나라도 있으면 종료 코드 1")
    a = ap.parse_args(argv)
    try:
        if not 1 <= a.adc_bits <= 32:
            raise InputError("--adc-bits는 1~32입니다.")
        slope, intercept = parse_cal(a.cal)
        rep = check(load(a.csv), slope, intercept, a.adc_bits, a.window, a.z)
        if a.check_tol < 0:
            raise InputError("--check-tol은 0 이상이어야 합니다.")
        for c in a.check:
            parse_point(c)  # 형식 오류는 점검 전에 알린다
        problems = print_report(rep, a.unit, a.check, slope, intercept, a.check_tol)
        if a.out:
            write_clean(rep, a.out)
            print(f"저장: {a.out.name} (flag 열: ok·duplicate·backwards·saturated·spike)")
        return EXIT_PROBLEM if a.strict and problems else EXIT_OK
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, csv.Error, UnicodeDecodeError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN
    except Exception:
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
