"""AU-011 실습 실행기: 단위 테스트 → 작은 표본 시연 → 3,000개 파일 성능 관찰 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import re
import sqlite3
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


def run(args: list[str], captured: bool = False) -> tuple[int, str]:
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
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, env=env)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").rstrip()


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    log(f"# AU-011 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · SQLite {sqlite3.sqlite_version}")
    log("")

    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_findex"])
    for line in text.splitlines():
        if line.endswith((" ok", " FAIL", " ERROR")) or line.startswith(("Ran ", "OK", "FAILED")):
            log(line)
    expect(code == 0, "단위 테스트 8개 통과")

    with tempfile.TemporaryDirectory(prefix="au011-") as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        small, db = t / "표본", t / "small.sqlite"
        run(["sample_corpus.py", str(small)])

        log("")
        log("## 2. 작은 표본 시연")
        steps = [
            (["index", str(small), "--max-kb", "8"], "추가 5"),
            (["search", "예산안"], "색인(trigram MATCH)"),
            (["search", "예산"], "전체 훑기(LIKE"),
            (["search", "budget"], "docs/budget-notes.txt"),
            (["search", "예산 계획"], "docs/sub/plan.md"),
            (["index", str(small), "--max-kb", "8"], "그대로 5"),
            (["stats"], "파일 5개"),
        ]
        for args, want in steps:
            code, text = run(["findex.py", "--db", str(db), *args])
            shown = ["findex.py", *[mask(a) for a in args]]
            log(f"$ python {' '.join(shown)}   (종료 코드 {code})")
            log(re.sub(r"\d+(\.\d+)? ms", "<시간> ms", mask(text)))
            expect(code == 0 and want in text, f"{shown[1]} {mask(args[1]) if len(args) > 1 else ''} -> '{want}' 포함")

        log("")
        log("## 3. 3,000개 파일 성능 관찰 (이 PC 기준, 참고용)")
        bulk, bdb = t / "대량", t / "bulk.sqlite"
        run(["sample_corpus.py", str(bulk), "--bulk", "3000"])
        for label, args in [("첫 색인", ["index", str(bulk)]), ("바뀐 것 없이 다시 색인", ["index", str(bulk)])]:
            code, text = run(["findex.py", "--db", str(bdb), *args])
            log(f"{label}: {mask(text)}")
        con = sqlite3.connect(bdb)
        n = con.execute("select count(*) from files").fetchone()[0]
        con.close()
        expect(n == 3000, f"색인된 파일 3000개 (실제 {n})")
        timings = {}
        for q in ["예산안을", "예산"]:
            ms = []
            for _ in range(5):
                code, text = run(["findex.py", "--db", str(bdb), "search", q, "--limit", "5"])
                ms.append(float(re.search(r"([\d.]+) ms", text).group(1)))
                head = text.splitlines()[0]
            timings[q] = sum(ms) / len(ms)
            log(f"search '{q}': {re.sub(r' · [\d.]+ ms', '', head)} · 5회 평균 {timings[q]:.1f} ms")
        expect(run(["findex.py", "--db", str(bdb), "search", "예산안을", "--limit", "100"])[1].startswith("6건"),
               "'예산안을'은 6개 파일(500개마다 1개)에서만 찾음")
        log(f"관찰: 3글자 이상(색인) {timings['예산안을']:.1f} ms vs 2글자(전체 훑기) {timings['예산']:.1f} ms — 수치는 PC마다 다름")

        log("")
        log("## 4. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["findex.py", "--db", str(db), "search", "예산안"], captured=True)
        log(f"$ python findex.py --db <임시>/small.sqlite search 예산안   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(re.sub(r"\d+(\.\d+)? ms", "<시간> ms", text))
        expect(code == 0 and "Traceback" not in text and "[예산안]" in text, "중단 없이 결과·강조 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8")
        print(f"저장: docs/practice/AU-011/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
