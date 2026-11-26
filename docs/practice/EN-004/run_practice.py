"""EN-004 실습 실행기: 단위 테스트 → 표본 로그 점검 → 이동 창 크기 비교 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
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
out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    """captured=True: UTF-8 모드 없이(시스템 로캘 인코딩) 출력을 파이프로 받는다 — 에이전트 셸·CI와 같은 방식."""
    env = dict(os.environ)
    cmd = [sys.executable, *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        import scipy
        scipy_ver = scipy.__version__
    except ImportError:
        scipy_ver = None
    log(f"# EN-004 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · scipy {scipy_ver or '없음(교차 확인 건너뜀)'}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_sensorlog"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(line)
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "10", "단위 테스트 10개 통과")
    if scipy_ver:
        expect(not re.search(r"\.\.\. skipped|skipped=", text), "scipy 교차 확인 시험도 건너뛰지 않고 실행됨")

    with tempfile.TemporaryDirectory(prefix="en004-") as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        run(["sample_data.py", str(t / "data")])
        csv_path = t / "data" / "sensor.csv"

        log("")
        log("## 2. 표본 로그 점검 (python sensorlog.py <임시>/data/sensor.csv --out <임시>/clean.csv)")
        code, text = run(["sensorlog.py", str(csv_path), "--out", str(t / "clean.csv")])
        log(f"$ python sensorlog.py <임시>/data/sensor.csv --out <임시>/clean.csv   (종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "거꾸로 가는 시각: 1개" in text and "같은 시각 중복: 2개" in text and "약 5개 빠짐" in text
               and "ADC 포화(0 또는 최댓값): 4개" in text and "튀는 값(이동 창 수정 Z 점수): 3개" in text,
               "넣은 문제(거꾸로 1, 중복 2, 빠진 구간 1곳·5개, 포화 4, 튀는 값 3)를 모두 찾음")
        head = (t / "clean.csv").read_text(encoding="utf-8").splitlines()[:3]
        log("clean.csv 처음 3줄: " + " / ".join(head))
        code, _ = run(["sensorlog.py", str(csv_path), "--strict"])
        log(f"$ python sensorlog.py <임시>/data/sensor.csv --strict   (종료 코드 {code})")
        expect(code == 1, "--strict에서 문제가 있으면 종료 코드 1")

        log("")
        log("## 3. 이동 창 크기 비교 (넣은 튀는 값은 3개)")
        counts = {}
        for w in (11, 21, 31, 61):
            code, text = run(["sensorlog.py", str(csv_path), "--window", str(w)])
            line = next(x for x in text.splitlines() if "튀는 값" in x)
            counts[w] = int(re.search(r"튀는 값\(이동 창 수정 Z 점수\): (\d+)개", line).group(1))
            log(f"  --window {w}: 튀는 값 {counts[w]}개" + (f" · {line.split('개', 1)[1].strip()}" if counts[w] <= 4 else ""))
        expect(counts[31] == 3 and counts[61] == 3 and counts[11] > 3, "창 31·61은 3개, 창 11은 헛경보가 생김")

        log("")
        log("## 3-2. 보정에 쓰지 않은 중간 기준점으로 선형 보정 확인 (--check)")
        for args, label, want_code, want in [
            (["--check", "2048:50"], "실습 센서(직선) - 50°C 기준점", 0, "-> 통과"),
            (["--check", "1500:50", "--strict"], "가상의 휘는 센서 - 같은 보정으로 50°C 기준점이 raw 1500", 1, "허용치 ±0.5°C 초과"),
        ]:
            code, text = run(["sensorlog.py", str(csv_path), *args])
            line = next(x for x in text.splitlines() if "기준점 확인" in x)
            log(f"$ python sensorlog.py <임시>/data/sensor.csv {' '.join(args)}   ({label}, 종료 코드 {code})")
            log(line)
            expect(code == want_code and want in line, f"{label}: 종료 코드 {want_code}, '{want}'")

        log("")
        log("## 4. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("수정 Z 점수의 0.6745 빼기", "K = 0.6745", "K = 1.0", "test_sensorlog.Formulas.test_modified_z_hand_calculation"),
            ("포화 검사 끄기", "        if r.flag == \"ok\" and (r.raw <= 0 or r.raw >= top):",
             "        if False:", "test_sensorlog.OnSampleLog.test_finds_every_injected_problem"),
            ("기준 간격을 중앙값 대신 평균으로", "rep = Report(rows, statistics.median(pos))", "rep = Report(rows, statistics.fmean(pos))",
             "test_sensorlog.OnSampleLog.test_finds_every_injected_problem"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_sensorlog.py", "sample_data.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "sensorlog.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "sensorlog.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 5. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["sensorlog.py", str(csv_path)], captured=True)
        log(f"$ python sensorlog.py <임시>/data/sensor.csv   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "Traceback" not in text and "결과: 문제 11건" in text, "중단 없이 결과 출력(콘솔 인코딩에 없는 문자는 ?로)")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/EN-004/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
