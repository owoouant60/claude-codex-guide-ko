"""EN-001 실습 실행기: 단위 테스트와 대표 명령을 실행하고 기록한다.

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = io.StringIO()
failures: list[str] = []

COMMANDS = [
    (["convert", "1", "in", "mm"], 0, "1 in = 25.4 mm"),
    (["convert", "100", "psi", "kPa"], 0, "100 psi = 689.4757 kPa"),
    (["convert", "212", "degF", "degC"], 0, "212 degF = 100 degC"),
    (["convert", "-40", "degC", "degF"], 0, "-40 degC = -40 degF"),
    (["convert", "1", "psi", "mm"], 2, "차원이 다릅니다"),
    (["convert", "1", "mpa", "Pa"], 2, "혹시: MPa"),
    (["stress", "--force", "10", "kN", "--diameter", "20", "mm", "--to", "MPa", "--yield", "250", "MPa"], 0, "31.831 MPa"),
    (["stress", "--force", "1000", "lbf", "--diameter", "0.5", "in", "--to", "psi"], 0, "5093 psi"),
    (["stress", "--force", "1000", "lbf", "--diameter", "0.5", "in", "--to", "MPa"], 0, "35.115 MPa"),
]


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def run_captured(args: list[str]) -> tuple[int, str, str]:
    """에이전트 셸·CI처럼 출력을 파이프로 받는 상태로 실행한다(UTF-8 모드 없이, 시스템 로캘 인코딩)."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    p = subprocess.run([sys.executable, *args], cwd=HERE, capture_output=True, env=env)
    enc = locale.getencoding()
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").rstrip(), enc


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout + p.stderr).rstrip()


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    log(f"# EN-001 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_unitcalc"])
    for l in text.splitlines():
        if l.endswith((" ok", " FAIL", " ERROR")) or l.startswith(("Ran ", "OK", "FAILED")):
            log(l)
    if code != 0:
        failures.append("단위 테스트")
    log(f"  - 기대: 단위 테스트 통과 -> {'OK' if code == 0 else '불일치'}")

    log("")
    log("## 2. 대표 명령")
    for args, want_code, want_text in COMMANDS:
        code, text = run(["unitcalc.py", *args])
        log(f"$ python unitcalc.py {' '.join(args)}   (종료 코드 {code})")
        log(text)
        ok = code == want_code and want_text in text
        log(f"  - 기대: 종료 코드 {want_code}, '{want_text}' 포함 -> {'OK' if ok else '불일치'}")
        if not ok:
            failures.append(" ".join(args))

    log("")
    log("## 2-2. 출력 캡처 상태(UTF-8 모드 없이)")
    for args, want_code, want_text in [
        (["stress", "--force", "1000", "lbf", "--diameter", "0.5", "in", "--to", "MPa"], 0, "35.115 MPa"),
        (["stress", "--force", "abc", "lbf", "--diameter", "0.5", "in"], 2, "숫자가 아닌 값"),
    ]:
        code, text, enc = run_captured(["unitcalc.py", *args])
        log(f"$ python unitcalc.py {' '.join(args)}   (출력 캡처, 인코딩 {enc}, 종료 코드 {code})")
        log(text)
        ok = code == want_code and want_text in text and "Traceback" not in text
        log(f"  - 기대: 종료 코드 {want_code}, '{want_text}' 포함, 중단 없음 -> {'OK' if ok else '불일치'}")
        if not ok:
            failures.append("캡처 " + " ".join(args))

    log("")
    log("## 3. 단위 목록")
    code, text = run(["unitcalc.py", "units"])
    log(text)

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8")
        print(f"저장: {dest.relative_to(HERE.parents[2]).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
