"""DA-002 실습 실행기: 단위 테스트 → 예시 자료 → 보고서 → 사분위수 방법 비교 → 고친 자료 → JSON·마크다운 →
입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
예시 자료 samples/sales.csv는 이 가이드가 만든 가상의 지점 매출이다.
"""
from __future__ import annotations

import datetime as dt
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


MUTANTS = [
    ("평균 자리에 중앙값을 넣음", '"mean": statistics.mean(v),', '"mean": statistics.median(v),', "test_da002.Stats.test_against_statistics_module"),
    ("표본 대신 모집단 표준편차", '"stdev": statistics.stdev(v) if len(v) >= 2 else None,', '"stdev": statistics.pstdev(v) if len(v) >= 2 else None,',
     "test_da002.Stats.test_against_statistics_module"),
    ("값이 하나여도 표준편차를 냄", '"stdev": statistics.stdev(v) if len(v) >= 2 else None,', '"stdev": statistics.stdev(v),',
     "test_da002.Stats.test_against_statistics_module"),
    ("사분위수 방법을 무시(늘 exclusive)", "        q1, _, q3 = statistics.quantiles(v, n=4, method=method)",
     "        q1, _, q3 = statistics.quantiles(v, n=4)", "test_da002.Stats.test_quantile_methods"),
    ("안쪽 울타리를 1.5×IQR이 아닌 2×IQR로", "INNER, OUTER = 1.5, 3.0  # NIST e-Handbook 7.1.6의 울타리 배수", "INNER, OUTER = 2.0, 3.0",
     "test_da002.Stats.test_outlier_fences"),
    ("울타리 위의 값도 이상값으로 봄", "            elif x < lo_in or x > hi_in:", "            elif x <= lo_in or x >= hi_in:",
     "test_da002.Stats.test_outlier_fences"),
    ("극단 이상값을 구분하지 않음", "            if x < lo_out or x > hi_out:", "            if False:", "test_da002.Stats.test_outlier_fences"),
    ("세 자리 쉼표(1,234)를 읽지 못함", '    if THOUSANDS.match(s):\n        s = s.replace(",", "")', '    if False:\n        s = s.replace(",", "")',
     "test_da002.Parse.test_numbers"),
    ("아무 쉼표나 지움(1,23도 숫자로)", r'THOUSANDS = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")', 'THOUSANDS = re.compile(r".*")',
     "test_da002.Parse.test_numbers"),
    ("NaN·무한대를 숫자로 봄", "    return v if math.isfinite(v) else None  # NaN·무한대는 숫자로 보지 않음", "    return v",
     "test_da002.Parse.test_numbers"),
    ("결측 표시(-·NA)를 모름", 'MISSING = {"", "na", "n/a", "-", "결측", "null", "none"}', 'MISSING = {""}',
     "test_da002.Parse.test_columns_missing_and_mixed"),
    ("섞인 글자가 있어도 종료 코드 0", '        code = 1 if any(results[h].get("non_numeric") for h in num) or converted else 0', "        code = 0",
     "test_da002.Cli.test_sample_report_json_and_errors"),
    ("칸 수가 다른 줄을 받아들임", "        if len(r) != len(header):", "        if False:", "test_da002.Cli.test_sample_report_json_and_errors"),
    ("같은 열 이름을 받아들임", "    if dup:", "    if False:", "test_da002.Cli.test_sample_report_json_and_errors"),
    ("그룹을 나누지 않음", '        gname = r[header.index(by)].strip() or "(빈칸)"', '        gname = "전체"',
     "test_da002.TextAndGroups.test_text_counts_and_groups"),
    ("비율의 분모에 빈칸을 넣음", "    total = len(c.texts)", "    total = len(c.texts) + c.missing",
     "test_da002.TextAndGroups.test_text_counts_and_groups"),
    ("많은 순으로 정렬하지 않음", "    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]", "    top = list(counts.items())[:10]",
     "test_da002.TextAndGroups.test_text_counts_and_groups"),
    ("숫자가 하나만 있어도 숫자 열(검토 L-1)", "        elif n_num and n_num * 2 < len(c.texts):", "        elif False:",
     "test_da002.Parse.test_code_columns_are_text"),
    ("앞에 0이 붙은 코드를 숫자로(검토 L-1)", "        elif lz:", "        elif False:",
     "test_da002.Parse.test_code_columns_are_text"),
    ("--text를 무시", "        if c.name in text_cols:", "        if False:", "test_da002.Parse.test_code_columns_are_text"),
    ("밑줄 숫자(1_000)를 받음", '    if "_" in s:\n        return None', '    if False:\n        return None', "test_da002.Parse.test_numbers"),
    ("유효 숫자 4자리로 되돌림(검토 L-2)", '    s = f"{x:,.2f}".rstrip("0").rstrip(".")', '    s = f"{x:,.4g}"', "test_da002.Format.test_report_numbers"),
    ("작은 값을 0으로 보임", "    if x != 0 and abs(x) < 1:", "    if False:", "test_da002.Format.test_report_numbers"),
    ("0.01~1 사이 값을 소수 둘째 자리로(재확인 R-2)", "    if x != 0 and abs(x) < 1:", "    if x != 0 and abs(x) < 0.01:", "test_da002.Format.test_report_numbers"),
    ("숫자가 있는데 글자 열로 바꾼 열을 알리지 않음(재확인 R-1)", "            c.converted = bool(why) and c.name not in text_cols and n_num > 0",
     "            c.converted = False", "test_da002.Parse.test_code_columns_are_text"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# DA-002 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 예시 자료는 만든 가상 지점 매출")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_da002"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "9" and " ... skipped" not in text, "단위 테스트 9개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 예시 자료(samples/sales.csv - 가상의 지점 3곳 × 10일)")
    lines = (HERE / "samples" / "sales.csv").read_text(encoding="utf-8").splitlines()
    log("\n".join(lines[:4]) + f"\n… (모두 {len(lines) - 1}행) · 일부러 넣은 것: 15번째 줄 홍대 행사 날(방문자 980), 7번째 줄 매출 '-', 24번째 줄 방문자 '집계 중'")

    log("")
    log("## 3. 보고서(지점별까지)")
    code, text = run(["describe.py", "samples/sales.csv", "--by", "지점"])
    log(f"$ python describe.py samples/sales.csv --by 지점   (종료 코드 {code})\n{text}")
    expect(code == 1 and "24번째 줄 '집계 중'" in text and "방문자 15번째 줄 980(극단" in text and "| 방문자 | 29 | 0 | 150.45 | 123 |" in text
           and "| 홍대 | 206.5 | 122 |" in text,
           "숫자가 아닌 값 1개를 빼고 계산함(종료 코드 1), 행사 날을 극단 이상값으로 찾고, 평균(150.45)과 중앙값(123)이 크게 다름")

    log("")
    log("## 4. 사분위수 방법 비교(방문자)")
    res = {}
    for m in ("inclusive", "exclusive"):
        code, text = run(["describe.py", "samples/sales.csv", "--columns", "방문자", "--method", m, "--json"])
        d = json.loads(text)["columns"]["방문자"]
        res[m] = d
        log(f"$ python describe.py samples/sales.csv --columns 방문자 --method {m} --json -> Q1 {d['q1']} · Q3 {d['q3']} · IQR {d['iqr']} · "
            f"이상값 후보 {len(d['outliers'])}개")
    expect(res["inclusive"]["q1"] != res["exclusive"]["q1"] and res["inclusive"]["mean"] == res["exclusive"]["mean"],
           "같은 자료라도 사분위수 방법에 따라 Q1·Q3가 다르고, 평균은 같음")

    with tempfile.TemporaryDirectory(prefix="da002-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 5. 고친 자료(방문자 '집계 중'을 숫자로 채움)와 마크다운 보고서")
        fixed = base / "sales-fixed.csv"
        fixed.write_text((HERE / "samples" / "sales.csv").read_text(encoding="utf-8").replace("집계 중", "88"), encoding="utf-8")
        md = base / "보고서.md"
        code, text = run(["describe.py", str(fixed), "--by", "지점", "--md", str(md)])
        log(f"$ python describe.py sales-fixed.csv --by 지점 --md 보고서.md   (종료 코드 {code})\n" + "\n".join(text.splitlines()[5:9]))
        expect(code == 0 and "숫자가 아닌 값" not in text and md.read_text(encoding="utf-8").startswith("# 기초 기술통계"),
               "섞인 글자가 없으면 종료 코드 0, 같은 내용을 마크다운 파일로 저장")

        log("")
        log("## 6. 입력 오류")
        (base / "ragged.csv").write_text("지점,방문자\n강남,10\n홍대\n", encoding="utf-8")
        (base / "dup.csv").write_text("지점,지점\n강남,홍대\n", encoding="utf-8")
        (base / "cp949.csv").write_bytes("지점,방문자\n강남,10\n".encode("cp949"))
        for label, args, needle in [("칸 수가 다른 줄", [str(base / "ragged.csv")], "3번째 줄의 칸 수가 1개"),
                                    ("같은 열 이름", [str(base / "dup.csv")], "같은 열 이름"),
                                    ("cp949로 저장한 CSV", [str(base / "cp949.csv")], "UTF-8로 읽지 못함"),
                                    ("없는 열", ["samples/sales.csv", "--by", "점포"], "없는 열: 점포")]:
            code, text = run(["describe.py", *args])
            log(f"$ ({label})   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
            expect(code == 2 and needle in text, f"{label}: 종료 코드 2")

        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "describe.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old_s, new_s, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_da002.py", m_dir / "test_da002.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            assert src.count(old_s) == 1, label
            (m_dir / "describe.py").write_text(src.replace(old_s, new_s), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError", "statistics.StatisticsError", "KeyError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["describe.py", "samples/sales.csv", "--by", "지점"], captured=True)
    log(f"$ (UTF-8 모드 없이) 3단계 명령   (종료 코드 {code}, {locale.getencoding()}로 읽은 첫 줄)\n{text.splitlines()[0]}")
    expect(code == 1 and "�" not in text and "?" not in text and "## 지점별" in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    with tempfile.TemporaryDirectory(prefix="da002-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 9. 코드·우편번호 열과 보고서 숫자(검토 L-1·L-2의 재현)")
        codes = base / "codes.csv"
        codes.write_text("상품,우편번호,가격,사번\n사과,01234,9999.6,A-1\n배,04524,9999.6,1002\n2,13579,1234.5,1003\n", encoding="utf-8")
        code, text = run(["describe.py", str(codes), "--text", "사번"])
        log(f"$ python describe.py codes.csv --text 사번   (종료 코드 {code})\n" + "\n".join(text.splitlines()[2:]))
        expect(code == 1 and "| 가격 | 3 | 0 | 7,077.9 | 9,999.6 |" in text and "01234 1개" in text and "절반 미만(1/3)" in text
               and "--text로 글자 열로 정함" in text and "주의: 우편번호 - 숫자 3개가 있지만" in text,
               "상품·우편번호는 글자 열(앞의 0 그대로)이지만 숫자가 있어 주의·종료 코드 1, 사번(--text)은 주의 없음, 가격은 지수 표기 없이")
        code, text = run(["describe.py", str(codes), "--text", "상품,우편번호,사번"])
        log(f"$ python describe.py codes.csv --text 상품,우편번호,사번   (종료 코드 {code}) -> 주의 {text.count('주의')}줄")
        expect(code == 0 and "주의" not in text, "코드 열을 --text로 직접 정하면 주의 없이 종료 코드 0")
        mixed = base / "nan.csv"
        mixed.write_text("측정\n1\n2\n3\n4\n" + "NaN\n" * 6, encoding="utf-8")
        code, text = run(["describe.py", str(mixed)])
        log(f"$ python describe.py nan.csv   (종료 코드 {code}) -> " + next(ln for ln in text.splitlines() if ln.startswith("- 주의")))
        expect(code == 1, "NaN이 절반을 넘어 글자 열이 된 숫자 열도 주의·종료 코드 1(재확인 R-1)")
        rate = base / "rate.csv"
        rate.write_text("전환율\n0.011\n0.013\n0.017\n0.019\n", encoding="utf-8")
        code, text = run(["describe.py", str(rate)])
        log(f"$ python describe.py rate.csv   (종료 코드 {code}) -> " + next(ln for ln in text.splitlines() if ln.startswith("| 전환율")))
        expect(code == 0 and "| 전환율 | 4 | 0 | 0.015 | 0.015 | 0.00365 | 0.011 |" in text, "비율 자료도 유효 숫자 3자리로 구별됨(재확인 R-2)")
        small = base / "small.csv"
        small.write_text("농도\n0.00001234\n0.00001234\n", encoding="utf-8")
        code, text = run(["describe.py", str(small)])
        log(f"$ python describe.py small.csv   (종료 코드 {code}) -> " + next(ln for ln in text.splitlines() if ln.startswith("| 농도")))
        expect(code == 0 and "| 농도 | 2 | 0 | 0.0000123 |" in text, "아주 작은 값도 0이나 1.234e-05가 아닌 0.0000123")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/DA-002/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
