"""AD-013 실습 실행기: 단위 테스트 → worktree 시연(같은 브랜치 두 번, stash 공유, 사전 점검, 순서대로 병합, 정리)
→ 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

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
import scenario as sc  # noqa: E402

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
    log(f"# AD-013 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · {gitv}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_wtplan"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "11", "단위 테스트 11개 통과")

    with tempfile.TemporaryDirectory(prefix="ad013-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        p = sc.build(t)  # 이 프로세스의 git 설정도 격리된다(자식 프로세스에 물려줌)
        mask = lambda s: s.replace(str(t), "<임시>").replace(str(t).replace("\\", "/"), "<임시>")
        main_ = p["main"]

        def g(cwd, *args):
            r = sc.git(cwd, *args, check=False)
            return r.returncode, mask((r.stdout + r.stderr).strip())

        log("")
        log("## 2. worktree 시연 (임시 저장소: main + wt-a·wt-b·wt-c)")
        code, text = g(main_, "worktree", "list")
        log(f"$ git worktree list   (종료 코드 {code})\n{text}")
        code, text = g(main_, "worktree", "add", str(t / "wt-a2"), "task-a")
        log(f"$ git worktree add <임시>/wt-a2 task-a   (같은 브랜치를 한 번 더, 종료 코드 {code})\n{text}")
        expect(code != 0 and "already used by worktree" in text, "이미 다른 worktree가 쓰는 브랜치는 거부")
        sc.write(p["wt-c"] / "README.md", "임시 변경\n")
        sc.git(p["wt-c"], "stash", "push", "-m", "wt-c-temp")
        code, text = g(main_, "stash", "list")
        log(f"$ git stash list   (main에서, wt-c가 만든 stash, 종료 코드 {code})\n{text}")
        expect("wt-c-temp" in text, "stash는 모든 worktree가 공유")
        sc.git(p["wt-c"], "stash", "pop")
        sc.git(p["wt-c"], "checkout", "--", "README.md")

        log("")
        log("## 3. 병합 전 사전 점검 (python wtplan.py)")
        before = sc.git(main_, "for-each-ref").stdout + sc.git(main_, "status", "--porcelain").stdout
        code, text = run(["wtplan.py", "--repo", str(main_), "task-a", "task-b", "task-c"])
        log(f"$ python wtplan.py --repo <임시>/main task-a task-b task-c   (종료 코드 {code})\n{mask(text)}")
        after = sc.git(main_, "for-each-ref").stdout + sc.git(main_, "status", "--porcelain").stdout
        expect(code == 1 and "task-a + task-b: 함께 고친 파일 app.py -> 충돌 app.py" in text, "task-a와 task-b의 충돌을 미리 찾음")
        expect(before == after, "점검 뒤 참조·작업 트리 그대로")

        log("")
        log("## 4. 충돌 없는 것부터 합치고 다시 점검")
        for b in ("task-a", "task-c"):
            code, text = g(main_, "merge", "--no-edit", b)
            log(f"$ git merge --no-edit {b}   (종료 코드 {code})")
            expect(code == 0, f"{b} 병합 성공")
        code, text = run(["wtplan.py", "--repo", str(main_), "task-b"])
        log(f"$ python wtplan.py --repo <임시>/main task-b   (종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "-> 충돌 app.py" in text, "task-b는 새 기준과 충돌 -> 기준 위로 다시 올린 뒤 합쳐야 함")

        log("")
        log("## 5. 정리")
        sc.write(p["wt-c"] / "new.txt", "추적 안 되는 파일\n")
        code, text = g(main_, "worktree", "remove", str(p["wt-c"]))
        log(f"$ git worktree remove <임시>/wt-c   (추적 안 되는 파일이 있음, 종료 코드 {code})\n{text}")
        expect(code != 0 and p["wt-c"].exists(), "깨끗하지 않은 worktree는 지우지 않음")
        shutil.rmtree(p["wt-b"])
        code, text = g(main_, "worktree", "prune", "-v")
        log(f"$ (wt-b 폴더를 직접 지운 뒤) git worktree prune -v   (종료 코드 {code})\n{text}")
        code, text = g(main_, "worktree", "list")
        expect("wt-b" not in text, "prune 뒤 목록에서 wt-b가 사라짐")

        log("")
        log("## 5-2. 지우기 전 점검(--cleanup)과 지울 때 잃는 것")
        t2 = t / "cleanup"
        q = sc.add_cleanup_cases(sc.build(t2), t2)
        m2 = q["main"]
        code, text = run(["wtplan.py", "--repo", str(m2), "--cleanup"])
        log(f"$ python wtplan.py --repo <임시>/cleanup/main --cleanup   (종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "git이 무시하는 파일 2개(.env, local.db)" in text and "브랜치에 없는 커밋 1개" in text and "잠김" in text,
               "무시된 파일·브랜치 없는 커밋·잠금을 지우기 전에 알림")
        c1, s1 = g(q["wt-c"], "status", "--short")
        c2, s2 = g(q["wt-c"], "status", "--ignored", "--short")
        log(f"$ git -C <임시>/cleanup/wt-c status --short   -> '{s1}' (비어 있음)\n$ git -C <임시>/cleanup/wt-c status --ignored --short\n{s2}")
        code, text = g(m2, "worktree", "remove", str(q["wt-c"]))
        log(f"$ git worktree remove <임시>/cleanup/wt-c   (--force 없음, 종료 코드 {code}) -> .env 남음: {(q['wt-c'] / '.env').exists()}")
        expect(code == 0 and not (q["wt-c"] / ".env").exists(), "무시된 파일만 있으면 remove가 경고 없이 .env까지 지움")
        sha = sc.git(q["wt-d"], "rev-parse", "HEAD").stdout.strip()
        code, text = g(m2, "worktree", "remove", str(q["wt-d"]))
        log(f"$ git worktree remove <임시>/cleanup/wt-d   (detached, 브랜치 없는 커밋 {sha[:7]}, 종료 코드 {code})")
        in_reflog = sha[:7] in sc.git(m2, "reflog", "--all", "--format=%h").stdout
        code, text = g(m2, "fsck", "--lost-found")
        log(f"$ git reflog --all 에 {sha[:7]} 있음: {in_reflog}\n$ git fsck --lost-found   (종료 코드 {code})\n{text}")
        code2, _ = g(m2, "branch", "rescue", sha)
        log(f"$ git branch rescue {sha[:7]}   (종료 코드 {code2}) -> {sc.git(m2, 'log', '--oneline', '-1', 'rescue').stdout.strip()}")
        expect(not in_reflog and f"dangling commit {sha}" in text and code2 == 0, "지운 뒤 reflog에는 없고 fsck --lost-found로만 찾아 브랜치로 되살림")
        code, text = g(m2, "worktree", "remove", "--force", str(q["wt-a"]))
        log(f"$ git worktree remove --force <임시>/cleanup/wt-a   (잠김, 종료 코드 {code})\n{text}")
        code2, _ = g(m2, "worktree", "unlock", str(q["wt-a"]))
        code3, _ = g(m2, "worktree", "remove", "--force", str(q["wt-a"]))
        log(f"$ git worktree unlock <임시>/cleanup/wt-a   (종료 코드 {code2}) -> 다시 remove --force   (종료 코드 {code3})")
        expect(code != 0 and code2 == 0 and code3 == 0, "잠긴 worktree는 unlock 뒤에 지워짐")
        g(m2, "worktree", "remove", "--force", str(q["wt-b"]))

        log("")
        log("## 6. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("merge-tree 종료 코드 무시", "    if p.returncode == 0:\n        return []", "    if True:\n        return []",
             "test_wtplan.Worktrees.test_predicts_pair_conflict_without_touching_anything"),
            ("둘씩 점검 빼기", "    for a, b in itertools.combinations(branches, 2):", "    for a, b in []:",
             "test_wtplan.Worktrees.test_predicts_pair_conflict_without_touching_anything"),
            ("정리 점검에서 무시된 파일 빼기", '            ignored = [ln[3:] for ln in lines if ln.startswith("!! ")]', "            ignored = []",
             "test_wtplan.Worktrees.test_cleanup_report_lists_what_remove_would_lose"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_wtplan.py", "scenario.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "wtplan.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "wtplan.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-1:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 7. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["wtplan.py", "--repo", str(main_), "task-b"], captured=True)
        log(f"$ python wtplan.py --repo <임시>/main task-b   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "Traceback" not in text, "중단 없이 결과 출력")
        for wt in ("wt-a", "wt-c"):  # 임시 폴더를 지우기 전에 worktree를 정리(파일 잠금 방지)
            sc.git(main_, "worktree", "remove", "--force", str(p[wt]), check=False)

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AD-013/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
