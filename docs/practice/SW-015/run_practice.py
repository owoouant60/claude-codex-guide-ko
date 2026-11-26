"""SW-015 실습 실행기: 단위 테스트 → 가상 저장소 → 판정 스크립트(0·1·125) → git bisect run → 속성 시험·반례 축소
→ 고치기와 회귀 시험 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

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
sys.path.insert(0, str(HERE))
import history  # noqa: E402

out = io.StringIO()
failures: list[str] = []
CHECK = str(HERE / "check_split.py")


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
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
    gitv = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    log(f"# SW-015 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · {gitv}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_sw015"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "6", "단위 테스트 6개 통과")

    with tempfile.TemporaryDirectory(prefix="sw015-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        info = history.build(t)  # 이 프로세스와 자식 프로세스의 git 설정을 격리
        repo = info["repo"]
        mask = lambda s: s.replace(str(t), "<임시>").replace(str(t).replace("\\", "/"), "<임시>").replace(CHECK, "<실습>/check_split.py") \
            .replace(CHECK.replace("\\", "/"), "<실습>/check_split.py").replace(sys.executable, "python")
        g = lambda *a: history.git(repo, *a, check=False)
        sha_of = {msg: sha for sha, msg in info["commits"]}

        log("")
        log("## 2. 가상 저장소(버그 보고: \"10,000원을 3명이 나누면 합이 9,999원\")")
        log("$ git log --oneline --reverse")
        log(g("log", "--oneline", "--reverse").stdout.strip())

        log("")
        log("## 3. 판정 스크립트를 커밋마다 돌려 보기(0 좋음 · 1 나쁨 · 125 시험할 수 없음)")
        for label, rev, want in [("v1.0(이때는 됐다)", "v1.0", 0), ("WIP 커밋", sha_of["WIP: 입력 검사 작성 중"], 125), ("HEAD", "main", 1)]:
            g("checkout", "--quiet", "--detach", rev)
            code, text = run(["-B", CHECK], cwd=repo)
            log(f"$ (git checkout {label}) python -B check_split.py   (종료 코드 {code})\n{text}")
            expect(code == want, f"{label}: 종료 코드 {want}")
        g("checkout", "--quiet", "main")

        log("")
        log("## 4. git bisect run")
        g("bisect", "start", "HEAD", "v1.0")
        p = g("bisect", "run", sys.executable, "-X", "utf8", "-B", CHECK)
        log(f"$ git bisect start HEAD v1.0\n$ git bisect run python -X utf8 -B <실습>/check_split.py   (종료 코드 {p.returncode})")
        log(mask((p.stdout + p.stderr).strip()))
        bad = g("rev-parse", "refs/bisect/bad").stdout.strip()
        log("$ git bisect log")
        log(mask(g("bisect", "log").stdout.strip()))
        g("bisect", "reset")
        status = g("status", "--porcelain").stdout
        expect(bad == sha_of["나누기 단순화"], "첫 나쁜 커밋 = '나누기 단순화'")
        expect(status == "", "bisect 뒤 작업 트리 깨끗함(판정 스크립트가 __pycache__ 등을 남기지 않음)")

        log("")
        log("## 5. 속성 기반 무작위 시험과 반례 축소(HEAD)")
        code, text = run(["propcheck.py", str(repo)])
        log(f"$ python propcheck.py <임시>/repo   (종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "가장 작은 반례 split_amount(1, 2) = [0, 0]" in text, "가장 작은 반례 (1, 2)")
        log(f"  참고: round(0.5) = {round(0.5)}, round(1.5) = {round(1.5)}, round(2.5) = {round(2.5)} (동점이면 짝수 쪽)")

        log("")
        log("## 6. 고치기와 회귀 시험")
        src = (repo / "money.py").read_text(encoding="utf-8")
        assert history.BUGGY in src
        (repo / "money.py").write_bytes(src.replace(history.BUGGY, history.VALIDATE).encode("utf-8"))
        (repo / "test_money.py").write_bytes(
            "import unittest\nfrom money import split_amount\n\n\nclass Regression(unittest.TestCase):\n"
            "    def test_bug_report_10000_by_3(self):  # 버그 보고 그대로\n"
            "        self.assertEqual(sum(split_amount(10000, 3)), 10000)\n\n"
            "    def test_smallest_counterexample(self):  # 속성 시험이 줄인 가장 작은 반례\n"
            "        self.assertEqual(split_amount(1, 2), [1, 0])\n\n\nif __name__ == '__main__':\n    unittest.main()\n".encode("utf-8"))
        code, text = run(["-B", "-m", "unittest", "-v", "test_money"], cwd=repo)
        log(f"$ python -B -m unittest -v test_money   (저장소 안, 종료 코드 {code})\n" + "\n".join(
            re.sub(r"in [\d.]+s", "in <시간>s", ln) for ln in text.splitlines() if ln.endswith(" ok") or ln.startswith(("Ran", "OK", "FAILED"))))
        history.git(repo, "add", ".")
        history.git(repo, "commit", "-m", "나누기 고침 + 회귀 시험")
        code2, text2 = run(["propcheck.py", str(repo)])
        code3, text3 = run(["-B", CHECK], cwd=repo)
        log(f"$ python propcheck.py <임시>/repo   (종료 코드 {code2})\n{text2}\n$ python -B check_split.py   (종료 코드 {code3})\n{text3}")
        expect(code == 0 and code2 == 0 and code3 == 0, "고친 뒤 회귀 시험·속성 시험·판정 스크립트 모두 통과")

        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("check_split.py", "시험할 수 없는 커밋을 나쁨(1)으로", "        return 125", "        return 1",
             "test_sw015.BisectScript.test_exit_codes"),
            ("check_split.py", "불러오기 오류 일부만 125로(NameError는 1)",
             "    except Exception as e:  # 불러오기 단계의 실패는",
             "    except (SyntaxError, ImportError, AttributeError, OSError) as e:  # 불러오기 단계의 실패는",
             "test_sw015.BisectScript.test_exit_codes"),
            ("propcheck.py", "반례 축소 끄기", "    while True:\n", "    return total, n\n    while True:\n",
             "test_sw015.Properties.test_buggy_version_shrinks_to_smallest"),
        ]
        for target, label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_sw015.py", "history.py", "check_split.py", "propcheck.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / target).read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / target).write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
        g("checkout", "--quiet", "--detach", sha_of["표시 형식 다듬기"])
        code, text = run(["propcheck.py", str(repo)], captured=True)
        log(f"$ python propcheck.py <임시>/repo   (버그가 있는 커밋, 출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "Traceback" not in text, "중단 없이 결과 출력")
        g("checkout", "--quiet", "main")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/SW-015/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
