"""AU-011 실습 실행기: 단위 테스트 → 작은 표본 시연(링크·잠긴 파일 포함) → 결함 사본 검출
→ 3,000개 파일 성능 관찰(반복 측정) → 출력 캡처(cp949) 확인 (MIT).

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
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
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


def run(args: list[str], captured: bool = False, cwd: Path = HERE, timeout: int = 600) -> tuple[int, str]:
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
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def scope_demo(small: Path, db: Path, tmp: Path, mask) -> None:
    """범위 약속 시연: 밖을 가리키는 연결(junction)과 잠긴 파일이 있어도 색인이 끝나고 이유가 남는가."""
    import msvcrt

    outside = tmp / "밖"
    outside.mkdir()
    (outside / "secret.txt").write_text("외부비밀토큰\n", encoding="utf-8")
    link, locked = small / "docs" / "바로가기", small / "docs" / "잠김.txt"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
    log(f"(준비) docs/바로가기 -> <임시>/밖 디렉터리 연결 만들기(mklink /J): 종료 코드 {r.returncode}")
    locked.write_text("잠긴파일내용\n", encoding="utf-8")
    log("(준비) docs/잠김.txt 를 다른 프로그램이 잠근 상태로 만들기(msvcrt.locking)")
    fh = open(locked, "rb")
    try:
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        code, text = run(["findex.py", "--db", str(db), "index", str(small), "--max-kb", "8"])
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        fh.close()
    log(f"$ python findex.py --db <임시>/small.sqlite index <임시>/표본 --max-kb 8   (종료 코드 {code})")
    log(re.sub(r"\d+(\.\d+)? ms", "<시간> ms", mask(text)))
    expect(code == 0 and "건너뜀 4개:" in text and "docs/바로가기  |  링크·연결 폴더라 따라가지 않음" in text
           and "docs/잠김.txt  |  읽지 못함(PermissionError" in text,
           "연결·잠긴 파일을 건너뛰고 이유와 함께 '건너뜀 4개' 표시, 종료 코드 0")
    code, text = run(["findex.py", "--db", str(db), "search", "외부비밀토큰"])
    log(f"$ python findex.py --db <임시>/small.sqlite search 외부비밀토큰   (종료 코드 {code})")
    log(re.sub(r"\d+(\.\d+)? ms", "<시간> ms", text))
    expect(code == 0 and text.startswith("0건"), "색인 폴더 밖 파일의 내용은 DB에 없음")
    os.rmdir(link)  # 연결만 지운다(대상 폴더는 그대로)
    locked.unlink()
    log("(정리) 연결과 잠김.txt 지움")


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
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "14", "단위 테스트 14개 통과")
    expect(not re.search(r"\.\.\. skipped|skipped=", text), "Windows 전용 시험(연결·잠금·숨김)도 건너뛰지 않고 실행됨")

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
            if args[0] == "index" and "추가 5" in text and os.name == "nt":
                scope_demo(small, db, t, mask)

        log("")
        log("## 3. 결함 사본 - 고친 부분을 되돌리면 시험이 잡는가")
        mutants = [
            ("링크·연결 검사 제거(고치기 전 동작)", "    if stat.S_ISLNK(st.st_mode) or os.path.isjunction(path):\n",
             "    return False\n    if stat.S_ISLNK(st.st_mode) or os.path.isjunction(path):\n",
             "test_findex.FindexTest.test_junctions_are_not_followed"),
            ("읽기 오류 처리 제거(고치기 전 동작)", "            except OSError as e:\n                skip(\"skipped_error\", rel, ",
             "            except ZeroDivisionError as e:\n                skip(\"skipped_error\", rel, ",
             "test_findex.FindexTest.test_locked_file_is_skipped_and_reported"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_findex.py", "sample_corpus.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "findex.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "findex.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m, timeout=180)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError", "PermissionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 4. 3,000개 파일 성능 관찰 (이 PC 기준, 참고용 - 같은 PC에서도 실행마다 달라 반복 측정)")
        bulk, bdb = t / "대량", t / "bulk.sqlite"
        run(["sample_corpus.py", str(bulk), "--bulk", "3000"])
        firsts, agains = [], []
        for i in range(3):
            bdb.unlink(missing_ok=True)
            code, text = run(["findex.py", "--db", str(bdb), "index", str(bulk)])
            lines = text.splitlines()
            firsts.append(float(re.search(r"([\d.]+) ms", [x for x in lines if x.startswith("색인:")][0]).group(1)))
            if i == 0:
                log("첫 색인 1회(파일을 만든 직후, 새 DB) 출력 전체(진행 알림은 표준 오류로 나가 이 기록에서는 뒤에 붙음):")
                for x in lines:
                    log(f"  {mask(x)}")
            else:
                log(f"첫 색인 {i + 1}회(같은 파일, 새 DB): {mask([x for x in lines if x.startswith('색인:')][0])}")
        # 1회만 느린 까닭을 가르기 위해, 새로 만든 다른 3,000개 파일을 SQLite 없이 읽기만 두 번 잰다
        fresh = t / "대량-읽기만"
        run(["sample_corpus.py", str(fresh), "--bulk", "3000"])
        files = sorted(p for p in fresh.rglob("*") if p.is_file())
        for label in ("처음 읽기", "다시 읽기"):
            t0 = time.perf_counter()
            total = sum(len(p.read_bytes()) for p in files)
            log(f"파일만 {label}(SQLite 없음, 새로 만든 다른 표본): {len(files)}개 · {total:,} bytes · {time.perf_counter() - t0:.1f}초")
        for i in range(3):
            code, text = run(["findex.py", "--db", str(bdb), "index", str(bulk)])
            line = [x for x in text.splitlines() if x.startswith("색인:")][0]
            agains.append(float(re.search(r"([\d.]+) ms", line).group(1)))
            log(f"바뀐 것 없이 다시 색인 {i + 1}회: {mask(line)}")
        log(f"요약: 첫 색인 3회 {min(firsts) / 1000:.1f}~{max(firsts) / 1000:.1f}초, "
            f"다시 색인 3회 {min(agains) / 1000:.1f}~{max(agains) / 1000:.1f}초")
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
            timings[q] = ms
            head = re.sub(r" · [\d.]+ ms", "", head)  # f-string 안에 역슬래시를 두면 Python 3.11 이하에서 구문 오류
            log(f"search '{q}': {head} · 5회 {min(ms):.1f}~{max(ms):.1f} ms (중앙값 {statistics.median(ms):.1f})")
        expect(run(["findex.py", "--db", str(bdb), "search", "예산안을", "--limit", "100"])[1].startswith("6건"),
               "'예산안을'은 6개 파일(500개마다 1개)에서만 찾음")
        expect(max(timings["예산안을"]) < min(timings["예산"]), "3글자 이상(색인)이 2글자(전체 훑기)보다 5회 모두 빠름")
        log("관찰: 수치는 PC와 실행마다 다르다. 같은 실행 안에서의 상대 크기로만 비교한다.")

        log("")
        log("## 5. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["findex.py", "--db", str(db), "search", "예산안"], captured=True)
        log(f"$ python findex.py --db <임시>/small.sqlite search 예산안   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(re.sub(r"\d+(\.\d+)? ms", "<시간> ms", text))
        expect(code == 0 and "Traceback" not in text and "[예산안]" in text, "중단 없이 결과·강조 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")  # 줄끝 LF로 고정
        print(f"저장: docs/practice/AU-011/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
