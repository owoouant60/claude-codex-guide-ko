"""describe - CSV 하나의 기초 기술통계를 자동으로 내는 도구 (가이드 DA-002 실습 자료, MIT — docs/practice/LICENSE).

열마다 숫자 열인지 글자(범주) 열인지 알아보고 다음을 낸다.
- 숫자 열: 개수·빈칸·숫자가 아닌 값, 평균, 중앙값, 표본 표준편차(n-1), 최솟값·Q1·Q3·최댓값, IQR(Q3-Q1),
  이상값 후보(NIST: 안쪽 울타리 Q1-1.5×IQR·Q3+1.5×IQR 밖은 약한 이상값, 바깥 울타리 3×IQR 밖은 극단 이상값).
- 글자 열: 서로 다른 값의 수, 많은 순 상위 10개와 비율(빈칸 빼고).
- --by 열: 그 열의 값마다 숫자 열의 개수·평균·중앙값.
평균·중앙값·표준편차·사분위수는 Python statistics 모듈로 계산한다. 사분위수 방법(--method)은 기본 inclusive
(가진 자료의 최솟값·최댓값을 0·100번째 백분위로 봄), exclusive도 고를 수 있고 결과에 방법을 적는다.
숫자 읽기: 앞뒤 빈칸 무시, 1,234처럼 세 자리 쉼표 허용. 빈칸·NA·N/A·-·결측·null은 빈칸으로 본다. NaN·무한대·밑줄(1_000)은 숫자로 보지 않는다.
숫자 열 판정: 빈칸이 아닌 값의 절반 이상이 숫자이고, 앞에 0이 붙은 정수(01234 — 우편번호·코드)가 없을 때만. --text로 글자 열을 정할 수 있다.
숫자가 있는데 이 판정으로 글자 열이 된 열은 '주의'로 알리고 종료 코드 1(--text로 직접 정한 열과 --by 열은 빼고).
보고서의 숫자: 1 이상은 소수 둘째 자리까지 반올림, 1보다 작으면 유효 숫자 3자리(끝의 0은 지움, 지수 표기 없음). 정확한 값은 --json.

    python describe.py data.csv [--by 지점] [--columns 방문자,매출] [--text 상품코드,우편번호] [--method inclusive|exclusive] [--md 보고서.md] [--json]
종료 코드: 0 문제 없음 · 1 숫자 열에 숫자가 아닌 값이 섞여 빼고 계산함 · 2 입력 오류(파일 없음, UTF-8 아님, 칸 수가 다른 줄, 같은 열 이름 등)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, field

MISSING = {"", "na", "n/a", "-", "결측", "null", "none"}
THOUSANDS = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
LEADING_ZERO = re.compile(r"^[+-]?0\d+$")  # 01234처럼 앞에 0이 붙은 정수 — 우편번호·코드로 봄
INNER, OUTER = 1.5, 3.0  # NIST e-Handbook 7.1.6의 울타리 배수


class InputError(Exception):
    """CSV를 읽지 못함(종료 코드 2)."""


@dataclass
class Column:
    name: str
    values: list[float] = field(default_factory=list)  # 숫자 값(빈칸·숫자 아닌 값 빼고)
    lines: list[int] = field(default_factory=list)  # 숫자 값마다 CSV 줄 번호
    texts: list[str] = field(default_factory=list)  # 빈칸이 아닌 원래 글자
    missing: int = 0
    bad: list[tuple[int, str]] = field(default_factory=list)  # 숫자 열의 숫자가 아닌 값(줄 번호, 값)
    why_text: str = ""  # 숫자가 있어도 글자 열로 본 까닭
    text_lines: list[int] = field(default_factory=list)  # 빈칸이 아닌 값마다 CSV 줄 번호
    converted: bool = False  # 숫자가 있는데 판정 규칙으로 글자 열이 됨(--text로 정한 열은 아님)
    n_numbers: int = 0

    @property
    def numeric(self) -> bool:
        return bool(self.values)


def parse_number(text: str) -> float | None:
    s = text.strip()
    if "_" in s:
        return None  # 1_000은 Python float가 받지만 엑셀은 글자로 봄 — 숫자로 보지 않음
    if THOUSANDS.match(s):
        s = s.replace(",", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None  # NaN·무한대는 숫자로 보지 않음


def read_csv(path: str) -> tuple[list[str], list[tuple[int, list[str]]]]:
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            rows = [(reader.line_num, r) for r in reader]
    except OSError as e:
        raise InputError(f"{path}: 읽지 못함({e.strerror or e})") from None
    except UnicodeDecodeError:
        raise InputError(f"{path}: UTF-8로 읽지 못함 - 엑셀에서 'CSV UTF-8'로 다시 저장") from None
    except csv.Error as e:
        raise InputError(f"{path}: CSV 형식 오류({e})") from None
    rows = [(n, r) for n, r in rows if any(c.strip() for c in r)]  # 완전히 빈 줄은 건너뜀
    if not rows:
        raise InputError(f"{path}: 내용이 없음")
    header = [h.strip() for h in rows[0][1]]
    if any(not h for h in header):
        raise InputError(f"{path}: 이름이 빈 열이 있음(1번째 줄)")
    dup = sorted({h for h in header if header.count(h) > 1})
    if dup:
        raise InputError(f"{path}: 같은 열 이름이 두 번 이상 있음: {', '.join(dup)}")
    for n, r in rows[1:]:
        if len(r) != len(header):
            raise InputError(f"{path}: {n}번째 줄의 칸 수가 {len(r)}개 - 머리글은 {len(header)}개(쉼표·따옴표 확인)")
    return header, rows[1:]


def build_columns(header: list[str], rows: list[tuple[int, list[str]]], text_cols: frozenset[str] = frozenset()) -> dict[str, Column]:
    cols = {h: Column(h) for h in header}
    for n, r in rows:
        for h, cell in zip(header, r):
            c = cols[h]
            if cell.strip().lower() in MISSING:
                c.missing += 1
                continue
            c.texts.append(cell.strip())
            c.text_lines.append(n)
            v = parse_number(cell)
            if v is None:
                c.bad.append((n, cell.strip()))
            else:
                c.values.append(v)
                c.lines.append(n)
    for c in cols.values():
        why, n_num = "", len(c.values)
        lz = [(ln, t) for ln, t in zip(c.text_lines, c.texts) if LEADING_ZERO.match(t)]
        if c.name in text_cols:
            why = "--text로 글자 열로 정함"
        elif lz:
            why = ("앞에 0이 붙은 값이 있어(우편번호·코드 등) 글자 열로 봄: "
                   + ", ".join(f"{ln}번째 줄 '{t}'" for ln, t in lz[:3]) + (" …" if len(lz) > 3 else ""))
        elif n_num and n_num * 2 < len(c.texts):
            why = f"숫자가 절반 미만({n_num}/{len(c.texts)})이라 글자 열로 봄"
        if why or not c.values:  # 글자 열: 숫자가 아닌 값은 문제가 아님
            c.converted = bool(why) and c.name not in text_cols and n_num > 0
            c.n_numbers = n_num
            c.values, c.lines, c.bad, c.why_text = [], [], [], why
    return cols


def describe_numeric(c: Column, method: str) -> dict:
    v = c.values
    out = {"n": len(v), "missing": c.missing, "non_numeric": len(c.bad), "mean": statistics.mean(v),
           "median": statistics.median(v), "stdev": statistics.stdev(v) if len(v) >= 2 else None,
           "min": min(v), "max": max(v), "q1": None, "q3": None, "iqr": None, "outliers": []}
    if len(v) >= 2:
        q1, _, q3 = statistics.quantiles(v, n=4, method=method)
        iqr = q3 - q1
        out.update(q1=q1, q3=q3, iqr=iqr)
        lo_in, hi_in, lo_out, hi_out = q1 - INNER * iqr, q3 + INNER * iqr, q1 - OUTER * iqr, q3 + OUTER * iqr
        for x, line in zip(v, c.lines):
            if x < lo_out or x > hi_out:
                out["outliers"].append({"line": line, "value": x, "kind": "극단"})
            elif x < lo_in or x > hi_in:
                out["outliers"].append({"line": line, "value": x, "kind": "약한"})
        out["fences"] = {"inner": [lo_in, hi_in], "outer": [lo_out, hi_out]}
    return out


def describe_text(c: Column) -> dict:
    counts = Counter(c.texts)
    total = len(c.texts)
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return {"n": total, "missing": c.missing, "distinct": len(counts),
            "top": [{"value": k, "count": n, "share": n / total} for k, n in top]}


def group_by(cols: dict[str, Column], header: list[str], rows, by: str, numeric: list[str]) -> list[dict]:
    groups: dict[str, dict[str, list[float]]] = {}
    for _, r in rows:
        gname = r[header.index(by)].strip() or "(빈칸)"
        g = groups.setdefault(gname, {h: [] for h in numeric})
        for h in numeric:
            cell = r[header.index(h)]
            if cell.strip().lower() in MISSING:
                continue
            v = parse_number(cell)
            if v is not None:
                g[h].append(v)
    out = []
    for gname in sorted(groups):
        stats = {h: {"n": len(vs), "mean": statistics.mean(vs) if vs else None, "median": statistics.median(vs) if vs else None}
                 for h, vs in groups[gname].items()}
        out.append({"group": gname, "stats": stats})
    return out


def fmt(x) -> str:
    """보고서용 숫자: 1 이상은 소수 둘째 자리까지 반올림하고 끝의 0은 지움, 지수 표기 없음(1e+04 대신 9,999.6).
    1보다 작은 값은 비율처럼 구별되게 유효 숫자 3자리(0.015, 0.0099, 0.00365). 정확한 값은 --json."""
    if x is None:
        return "-"
    if x != 0 and abs(x) < 1:
        digits = 2 - math.floor(math.log10(abs(x)))
        return f"{x:.{digits}f}".rstrip("0").rstrip(".")
    s = f"{x:,.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def render(path: str, header, cols, results, groups, by, method, n_rows: int) -> str:
    lines = [f"# 기초 기술통계: {path}", "", f"- 행 {n_rows}개 · 열 {len(header)}개 · 사분위수 방법 {method}"]
    num = [h for h in header if h in results and results[h]["type"] == "number"]
    txt = [h for h in header if h in results and results[h]["type"] == "text"]
    if num:
        lines += ["", "## 숫자 열", "", "| 열 | 개수 | 빈칸 | 평균 | 중앙값 | 표준편차(표본) | 최솟값 | Q1 | Q3 | 최댓값 | 이상값 후보 |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for h in num:
            r = results[h]
            lines.append(f"| {h} | {r['n']} | {r['missing']} | {fmt(r['mean'])} | {fmt(r['median'])} | {fmt(r['stdev'])} | "
                         f"{fmt(r['min'])} | {fmt(r['q1'])} | {fmt(r['q3'])} | {fmt(r['max'])} | {len(r['outliers'])} |")
    for h in num:
        r = results[h]
        if r["non_numeric"]:
            bad = cols[h].bad
            lines.append(f"- 주의: {h}에 숫자가 아닌 값 {len(bad)}개를 빼고 계산함("
                         + ", ".join(f"{n}번째 줄 '{v}'" for n, v in bad[:3]) + (" …" if len(bad) > 3 else "") + ")")
        for o in r["outliers"]:
            lines.append(f"- 이상값 후보: {h} {o['line']}번째 줄 {fmt(o['value'])}({o['kind']} - "
                         f"{'바깥' if o['kind'] == '극단' else '안쪽'} 울타리 밖)")
        if r["outliers"]:
            lines.append(f"- 참고: {h} - 이상값 후보가 있어 평균({fmt(r['mean'])})보다 중앙값({fmt(r['median'])})이 대표값으로 나을 수 있음")
    if txt:
        lines += ["", "## 글자 열"]
        for h in txt:
            r = results[h]
            tops = ", ".join(f"{t['value']} {t['count']}개({t['share'] * 100:.0f}%)" for t in r["top"])
            c = cols[h]
            why = f" (참고: {c.why_text})" if c.why_text and not (c.converted and h != by) else ""
            lines.append(f"- {h}: 값 {r['n']}개 · 빈칸 {r['missing']} · 서로 다른 값 {r['distinct']}개 - {tops}{why}")
            if c.converted and h != by:
                lines.append(f"- 주의: {h} - 숫자 {c.n_numbers}개가 있지만 {c.why_text} - 숫자 열이면 값을 고치거나 --columns로 빼고, "
                             "코드·번호 열이면 --text에 이 열 이름을 줄 것")
    if groups:
        lines += ["", f"## {by}별", "", "| " + by + " | " + " | ".join(f"{h} 평균 | {h} 중앙값" for h in num) + " |",
                  "|---|" + "---|---|" * len(num)]
        for g in groups:
            lines.append(f"| {g['group']} | " + " | ".join(f"{fmt(g['stats'][h]['mean'])} | {fmt(g['stats'][h]['median'])}" for h in num) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CSV 기초 기술통계(Python statistics)")
    ap.add_argument("csv")
    ap.add_argument("--by", help="이 열의 값마다 평균·중앙값")
    ap.add_argument("--columns", help="볼 열만, 쉼표로(기본: 모두)")
    ap.add_argument("--text", help="숫자가 있어도 글자 열로 볼 열, 쉼표로(코드·우편번호·전화번호 등)")
    ap.add_argument("--method", choices=["inclusive", "exclusive"], default="inclusive", help="사분위수 방법(기본 inclusive)")
    ap.add_argument("--md", help="보고서를 마크다운 파일로도 저장")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        header, rows = read_csv(a.csv)
        want = [c.strip() for c in a.columns.split(",")] if a.columns else header
        text_cols = frozenset(c.strip() for c in a.text.split(",")) if a.text else frozenset()
        unknown = [c for c in want + ([a.by] if a.by else []) + sorted(text_cols) if c not in header]
        if unknown:
            raise InputError(f"없는 열: {', '.join(unknown)} (있는 열: {', '.join(header)})")
        cols = build_columns(header, rows, text_cols)
        results = {}
        for h in want:
            c = cols[h]
            if h == a.by:
                results[h] = {"type": "text", **describe_text(c)}
            elif c.numeric:
                results[h] = {"type": "number", **describe_numeric(c, a.method)}
            else:
                results[h] = {"type": "text", **describe_text(c)}
        num = [h for h in want if results[h]["type"] == "number"]
        groups = group_by(cols, header, rows, a.by, num) if a.by else []
        converted = [h for h in want if results[h]["type"] == "text" and cols[h].converted and h != a.by]
        for h in converted:
            results[h]["converted"], results[h]["note"] = True, cols[h].why_text
        code = 1 if any(results[h].get("non_numeric") for h in num) or converted else 0
        if a.json:
            print(json.dumps({"file": a.csv, "method": a.method, "columns": results, "groups": groups, "exit_code": code},
                             ensure_ascii=False, indent=1))
            return code
        text = render(a.csv, header, cols, results, groups, a.by, a.method, len(rows))
        print(text)
        if a.md:
            with open(a.md, "w", encoding="utf-8", newline="\n") as f:
                f.write(text + "\n")
        return code
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
