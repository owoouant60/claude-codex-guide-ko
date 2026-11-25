"""DA-001 실습 실행기: 표본 생성 → 단위 테스트 → 점검기 실행(문제 데이터·정상 데이터) → pandas 교차 확인.

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 와 evidence/report-orders_sample.md 저장
"""
from __future__ import annotations

import datetime as dt
import io
import platform
import subprocess
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout + p.stderr).rstrip()


def main() -> int:
    save = "--save" in sys.argv
    evidence = HERE / "evidence"
    evidence.mkdir(exist_ok=True)
    log(f"# DA-001 실습 실행 기록 — {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")

    log("## 1. 표본 생성")
    code, text = run(["make_samples.py"])
    log(f"$ python make_samples.py  (종료 코드 {code})\n{text}")

    log("")
    log("## 2. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_csv_quality"])
    tail = [l for l in text.splitlines() if l.endswith(" ok") or l.startswith(("Ran ", "OK", "FAILED")) or "FAIL:" in l or "ERROR:" in l]
    log(f"$ python -m unittest -v test_csv_quality  (종료 코드 {code})")
    for l in tail:
        log(l)
    expect(code == 0, "단위 테스트 11개 통과")

    log("")
    log("## 3. 문제 데이터 점검 (스키마 사용)")
    report_path = evidence / "report-orders_sample.md" if save else Path(HERE / "samples" / "_report.md")
    code, text = run(["csv_quality.py", "samples/orders_sample.csv", "--schema", "samples/orders_schema.json", "--out", str(report_path)])
    log(f"$ python csv_quality.py samples/orders_sample.csv --schema samples/orders_schema.json --out <보고서>  (종료 코드 {code})")
    log(text)
    expect(code == 1, "ERROR가 있어 종료 코드 1")
    if not save and report_path.exists():
        report_path.unlink()

    log("")
    log("## 4. 정상 데이터 점검")
    code, text = run(["csv_quality.py", "samples/orders_clean.csv", "--schema", "samples/orders_schema.json"])
    log(f"$ python csv_quality.py samples/orders_clean.csv --schema samples/orders_schema.json  (종료 코드 {code})")
    log("\n".join(text.splitlines()[:4]))
    expect(code == 0, "정상 데이터는 종료 코드 0")

    log("")
    log("## 5. pandas 교차 확인 (설치되어 있을 때만)")
    try:
        import pandas as pd
    except ImportError:
        log("pandas 없음 — 건너뜀(not-run)")
    else:
        log(f"pandas {pd.__version__}")
        src = HERE / "samples" / "orders_sample.csv"
        try:
            pd.read_csv(src, encoding="utf-8-sig", dtype=str, keep_default_na=False)
            log("기본 설정(on_bad_lines='error'): 오류 없이 읽힘")
            default_raised = False
        except Exception as e:  # pandas.errors.ParserError
            log(f"기본 설정(on_bad_lines='error'): {type(e).__name__}: {str(e).strip()}")
            default_raised = True
        expect(default_raised, "pandas 기본 설정은 필드가 많은 행에서 예외")
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            df = pd.read_csv(src, encoding="utf-8-sig", dtype=str, keep_default_na=False, on_bad_lines="warn")
        msgs = [str(x.message).strip() for x in w]
        log(f"on_bad_lines='warn': 경고 {len(msgs)}건 — {msgs[0] if msgs else ''}")
        log(f"읽힌 행 수: {len(df)} (점검기 데이터 행 16 + 빈 행 1 - 필드 초과로 버려진 행)")
        log(f"열 이름: {list(df.columns)}")
        dup = df[df['order_id'].duplicated(keep=False) & (df['order_id'] != '')]['order_id'].tolist()
        log(f"order_id 중복 값: {dup}")
        expect(sorted(set(dup)) == ["A-1003", "A-1005"], "중복 키는 점검기와 같은 A-1003·A-1005")
        short = df[df["order_id"] == "A-1015"]
        filled = short.iloc[0][["unit_price", "status"]].tolist() if len(short) else []
        log(f"필드가 부족한 A-1015 행: 버려지지 않고 남은 열이 빈 값으로 채워짐 → unit_price·status = {filled}")
        expect(len(short) == 1, "필드 부족 행은 pandas에서 경고 없이 읽힘(점검기는 ERROR)")
        expect(" customer" in df.columns, "pandas는 열 이름 앞 공백을 그대로 둠(' customer')")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + ', '.join(failures)}")
    if save:
        text = out.getvalue().replace(str(Path.home()), "~")
        dest = evidence / f"run-{dt.date.today().isoformat()}.txt"
        dest.write_text(text, encoding="utf-8")
        print(f"저장: {dest.relative_to(HERE.parents[2]).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
