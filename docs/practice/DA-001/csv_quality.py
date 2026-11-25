"""CSV 데이터 품질 점검기 (가이드 DA-001 실습 자료, Python 표준 라이브러리만 사용).

사용법:
    python csv_quality.py data.csv                       # 스키마 없이 구조·결측·중복 점검
    python csv_quality.py data.csv --schema schema.json  # 열 규칙(형식·범위·허용값·정규식)까지 점검
    python csv_quality.py data.csv --schema schema.json --out report.md --json summary.json

종료 코드 (CI·예약 작업에서 원인을 구분할 수 있게):
    0 = 점검 완료, ERROR 없음    1 = 점검 완료, 데이터에 ERROR 있음
    2 = 명령줄 인수 오류(argparse)  3 = 실행 오류(파일 없음·스키마 JSON 오류·점검기 내부 예외)
출력: 콘솔·파이프 인코딩(cp949 등)에 없는 문자는 ?로 바꿔 출력하고 중단하지 않는다. --out 보고서는 항상 UTF-8.

근거로 삼은 공식 문서(2026-11-25 확인):
- csv 모듈: 파일은 newline='' 로 열어야 따옴표 안 줄바꿈을 올바르게 해석한다.
  DictReader는 헤더보다 필드가 많으면 restkey, 적으면 restval 로 채운다 -> 이 점검기는 개수 불일치를 직접 ERROR로 보고한다.
  reader.line_num 은 '읽은 물리적 줄 수'이며 레코드 번호와 다를 수 있다.
- codecs: 'utf-8-sig' 는 파일 앞의 UTF-8 BOM(EF BB BF)을 처리한다.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
import sys
import traceback
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

EXIT_OK, EXIT_DATA_ERROR, EXIT_RUN_ERROR = 0, 1, 3  # 2는 argparse 인수 오류
MISSING_TOKENS = {"", "na", "n/a", "null", "none", "-"}
MAX_EXAMPLES = 5


@dataclass
class Issue:
    level: str          # ERROR | WARN | INFO
    rule: str           # 규칙 이름(집계·테스트용)
    message: str
    rows: list[int] = field(default_factory=list)  # 레코드 번호(헤더 다음 행 = 2)


@dataclass
class Report:
    file: str
    encoding: str = ""
    delimiter: str = ","
    header: list[str] = field(default_factory=list)
    records: int = 0
    issues: list[Issue] = field(default_factory=list)
    missing_by_column: dict[str, int] = field(default_factory=dict)

    def add(self, level: str, rule: str, message: str, rows: list[int] | None = None) -> None:
        self.issues.append(Issue(level, rule, message, rows or []))

    def count(self, level: str) -> int:
        return sum(1 for i in self.issues if i.level == level)


def decode(raw: bytes, report: Report) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        report.encoding = "utf-8-sig"
        report.add("INFO", "bom", "UTF-8 BOM이 있습니다(Excel 'CSV UTF-8' 저장 파일에서 흔함). utf-8-sig로 읽었습니다.")
        return raw.decode("utf-8-sig")
    try:
        report.encoding = "utf-8"
        return raw.decode("utf-8")
    except UnicodeDecodeError as e:
        try:
            text = raw.decode("cp949")
            report.encoding = "cp949"
            report.add("WARN", "encoding", f"UTF-8이 아닙니다(바이트 {e.start}에서 실패). cp949로 읽었으니 UTF-8로 다시 저장하세요.")
            return text
        except UnicodeDecodeError:
            report.encoding = "unknown"
            report.add("ERROR", "encoding", "UTF-8·cp949 어느 쪽으로도 읽을 수 없습니다.")
            return ""


def is_missing(v: str) -> bool:
    return v.strip().lower() in MISSING_TOKENS


def check_value(col: str, v: str, rule: dict) -> str | None:
    """스키마 규칙 위반이면 이유를 돌려준다."""
    s = v.strip()
    t = rule.get("type", "str")
    num = None
    if t == "int":
        if not re.fullmatch(r"[+-]?\d+", s):
            return f"정수가 아님: {v!r}"
        num = int(s)
    elif t == "float":
        try:
            num = float(s)
        except ValueError:
            return f"숫자가 아님: {v!r}" + (" (천 단위 쉼표?)" if "," in s else "")
    elif t == "date":
        fmt = rule.get("date_format", "%Y-%m-%d")
        try:
            dt.datetime.strptime(s, fmt)
        except ValueError:
            return f"날짜 형식({fmt}) 아님 또는 없는 날짜: {v!r}"
    if num is not None:
        if "min" in rule and num < rule["min"]:
            return f"최솟값 {rule['min']} 미만: {v!r}"
        if "max" in rule and num > rule["max"]:
            return f"최댓값 {rule['max']} 초과: {v!r}"
    if "allowed" in rule and s not in rule["allowed"]:
        return f"허용값 아님: {v!r} (허용: {', '.join(rule['allowed'])})"
    if "pattern" in rule and not re.fullmatch(rule["pattern"], s):
        return f"형식(정규식 {rule['pattern']}) 불일치: {v!r}"
    return None


def analyze(path: Path, schema: dict | None = None) -> Report:
    report = Report(file=path.name)
    text = decode(path.read_bytes(), report)
    if not text:
        if report.encoding != "unknown":
            report.add("ERROR", "empty", "빈 파일입니다.")
        return report

    sample = text[:8192]
    try:
        report.delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        report.add("INFO", "delimiter", "구분자를 추정하지 못해 쉼표(,)로 읽었습니다.")
    if report.delimiter != ",":
        report.add("INFO", "delimiter", f"구분자: {report.delimiter!r}")

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=report.delimiter)
    try:
        header = next(reader)
    except StopIteration:
        report.add("ERROR", "empty", "헤더 행이 없습니다.")
        return report
    report.header = header

    # 헤더 점검
    stripped = [h.strip() for h in header]
    for i, (h, s) in enumerate(zip(header, stripped), start=1):
        if not s:
            report.add("ERROR", "header-empty", f"{i}번째 열 이름이 비어 있습니다.")
        elif h != s:
            report.add("WARN", "header-whitespace", f"열 이름 앞뒤 공백: {h!r} -> {s!r}로 비교합니다.")
    dup = [h for h, n in Counter(s.lower() for s in stripped if s).items() if n > 1]
    for h in dup:
        report.add("ERROR", "header-duplicate", f"열 이름 중복(대소문자 무시): {h!r}")

    rules: dict = (schema or {}).get("columns", {})
    for col in rules:
        if col not in stripped:
            report.add("ERROR", "schema-column-missing", f"스키마의 열 {col!r}이 파일에 없습니다.")
    key = (schema or {}).get("key")

    missing = Counter()
    violations: dict[tuple[str, str], list[int]] = defaultdict(list)
    examples: dict[tuple[str, str], str] = {}
    whitespace_rows: dict[str, list[int]] = defaultdict(list)
    seen_rows: dict[tuple, int] = {}
    dup_rows: list[int] = []
    keys: dict[str, list[int]] = defaultdict(list)
    width_rows: list[int] = []
    multiline_rows: list[int] = []
    blank_rows: list[int] = []

    record_no = 1  # 헤더 = 1
    prev_line = reader.line_num
    for row in reader:
        record_no += 1
        if reader.line_num - prev_line > 1:
            multiline_rows.append(record_no)
        prev_line = reader.line_num
        if not any(c.strip() for c in row):
            blank_rows.append(record_no)
            continue
        report.records += 1
        if len(row) != len(header):
            width_rows.append(record_no)
            examples.setdefault(("__width__", ""), f"헤더 {len(header)}개, 이 행 {len(row)}개")
            continue  # 열이 밀렸을 수 있으므로 값 검사는 하지 않는다
        t = tuple(c.strip() for c in row)
        if t in seen_rows:
            dup_rows.append(record_no)
        else:
            seen_rows[t] = record_no
        values = dict(zip(stripped, row))
        for col, v in values.items():
            if v != v.strip() and v.strip():
                whitespace_rows[col].append(record_no)
            if is_missing(v):
                missing[col] += 1
                if rules.get(col, {}).get("required"):
                    violations[(col, "required")].append(record_no)
                    examples.setdefault((col, "required"), f"값 없음: {v!r}")
                continue
            if col in rules:
                why = check_value(col, v, rules[col])
                if why:
                    rk = (col, why.split(":")[0])
                    violations[rk].append(record_no)
                    examples.setdefault(rk, why)
        if key and key in values and not is_missing(values[key]):
            keys[values[key].strip()].append(record_no)

    report.missing_by_column = {h: missing.get(h, 0) for h in stripped}

    if width_rows:
        report.add("ERROR", "field-count", f"필드 개수가 헤더와 다른 행 {len(width_rows)}개 ({examples[('__width__', '')]} 등)", width_rows)
    if blank_rows:
        report.add("WARN", "blank-row", f"빈 행 {len(blank_rows)}개", blank_rows)
    if multiline_rows:
        report.add("INFO", "multiline", f"따옴표 안 줄바꿈이 있는 행 {len(multiline_rows)}개 (newline=''로 읽어야 한 레코드로 해석됨)", multiline_rows)
    if dup_rows:
        report.add("WARN", "duplicate-row", f"앞 행과 완전히 같은 행 {len(dup_rows)}개", dup_rows)
    for k, rows in keys.items():
        if len(rows) > 1:
            report.add("ERROR", "duplicate-key", f"키 {key}={k!r}가 {len(rows)}번 나옵니다.", rows)
    for col, rows in whitespace_rows.items():
        report.add("WARN", "value-whitespace", f"{col}: 값 앞뒤 공백 {len(rows)}건", rows)
    for (col, kind), rows in violations.items():
        report.add("ERROR", f"schema-{kind if kind == 'required' else 'value'}", f"{col}: {examples[(col, kind)]} - {len(rows)}건", rows)
    if not schema:
        for col, n in report.missing_by_column.items():
            if n:
                report.add("INFO", "missing", f"{col}: 결측 {n}건 (스키마가 없어 오류로 보지 않음)")
    return report


def to_markdown(r: Report) -> str:
    lines = [f"# CSV 품질 보고서: {r.file}", "",
             f"- 인코딩: {r.encoding} · 구분자: {r.delimiter!r} · 열 {len(r.header)}개 · 데이터 행 {r.records}개",
             f"- 결과: ERROR {r.count('ERROR')} · WARN {r.count('WARN')} · INFO {r.count('INFO')}", "",
             "| 수준 | 규칙 | 내용 | 행(레코드 번호) |", "|---|---|---|---|"]
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    for i in sorted(r.issues, key=lambda x: order[x.level]):
        rows = ", ".join(map(str, i.rows[:MAX_EXAMPLES])) + (" …" if len(i.rows) > MAX_EXAMPLES else "")
        lines.append(f"| {i.level} | {i.rule} | {i.message.replace('|', '/')} | {rows} |")
    lines += ["", "## 열별 결측(빈 값·NA·null·-)", "", "| 열 | 결측 |", "|---|---|"]
    lines += [f"| {c} | {n} |" for c, n in r.missing_by_column.items()]
    return "\n".join(lines) + "\n"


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
    ap = argparse.ArgumentParser(description="CSV 데이터 품질 점검")
    ap.add_argument("csv", type=Path)
    ap.add_argument("--schema", type=Path)
    ap.add_argument("--out", type=Path, help="Markdown 보고서 저장 경로")
    ap.add_argument("--json", type=Path, help="JSON 요약 저장 경로")
    a = ap.parse_args(argv)  # 인수 오류는 argparse가 종료 코드 2로 끝낸다
    try:
        schema = json.loads(a.schema.read_text(encoding="utf-8")) if a.schema else None
        r = analyze(a.csv, schema)
        md = to_markdown(r)
        if a.out:
            a.out.write_text(md, encoding="utf-8")
        if a.json:
            a.json.write_text(json.dumps(asdict(r), ensure_ascii=False, indent=2), encoding="utf-8")
        sys.stdout.write(md)
    except (OSError, json.JSONDecodeError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN_ERROR
    except Exception:  # 점검기 결함 등 예상하지 못한 예외도 '데이터 오류(1)'와 구분한다
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN_ERROR
    return EXIT_DATA_ERROR if r.count("ERROR") else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
