"""IN-006 실습 실행기: 단위 테스트 → .gitignore 확인 → .env 점검 → 비밀 검사(작업 트리·인덱스) → pre-commit 훅 →
이미 커밋한 비밀 → 자식 프로세스 환경 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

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
import envguard  # noqa: E402
import scenario  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TOOL = str(HERE / "envguard.py")


def scrub(s: str) -> str:
    """기록에 토큰 모양 문자열·사용자 폴더가 남지 않게(결함 사본이 값을 그대로 출력해도) 한 번 더 가린다."""
    for _, rx in envguard.RULES:
        s = rx.sub(lambda m: envguard.mask(m.group(0)), s)
    home = str(Path.home())
    return s.replace(home.replace("\\", "\\\\"), "~").replace(home, "~")


def log(s: str = "") -> None:
    s = scrub(s)
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE, env: dict | None = None) -> tuple[int, str]:
    env = dict(os.environ if env is None else env)
    cmd = [sys.executable, "-B", *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", "-B", *args]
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
    log(f"# IN-006 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · {gitv}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_in006"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "7", "단위 테스트 7개 통과")

    saved = dict(os.environ)
    with tempfile.TemporaryDirectory(prefix="in006-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        info = scenario.build(t)  # 이 프로세스와 자식의 Git 설정을 격리
        repo, tok = info["repo"], info["tokens"]
        mask = lambda s: s.replace(str(t), "<임시>").replace(str(t).replace("\\", "/"), "<임시>").replace(str(HERE), "<실습>")
        g = lambda *a: scenario.git(repo, *a, check=False)
        ev = lambda *a: run([TOOL, *a])

        log("")
        log("## 2. .gitignore가 무엇을 막는가(git check-ignore -v)")
        log("$ <임시>/repo/.gitignore\n" + (repo / ".gitignore").read_text(encoding="utf-8").rstrip())
        (repo / ".env.local").write_text("LOCAL=1\n", encoding="utf-8")
        for name in (".env", ".env.local", ".env.example", "app.py"):
            p = g("check-ignore", "-v", name)
            log(f"$ git check-ignore -v {name}   (종료 코드 {p.returncode}) {p.stdout.strip() or '(무시되지 않음)'}")
        expect(g("check-ignore", "-q", ".env").returncode == 0 and g("check-ignore", "-q", ".env.example").returncode == 1,
               ".env·.env.local은 무시, '!'로 되살린 .env.example은 무시되지 않음")

        log("")
        log("## 3. .env 점검(check-env)")
        code, text = ev("check-env", "--example", str(repo / ".env.example"), "--env", str(repo / ".env"), "--repo", str(repo))
        log(f"$ python envguard.py check-env --example .env.example --env .env --repo <임시>/repo   (종료 코드 {code})\n{text}")
        expect(code == 0, "예시 파일의 키가 모두 있고, .env는 무시되며 추적되지 않음")

        log("")
        log("## 4. 비밀 검사 - 작업 트리와 커밋될 내용(인덱스)")
        (repo / "config.py").write_text(f'GITHUB_TOKEN = "{tok["github"]}"\nAWS_ACCESS_KEY_ID = "{tok["aws_id"]}"\n'
                                        f'PRIVATE_KEY = """{tok["pem"]}\n..."""\n', encoding="utf-8")
        code, text = ev("scan", str(repo))
        log(f"$ python envguard.py scan <임시>/repo   (종료 코드 {code})\n{mask(text)}")
        raw_shown = any(v in text for v in (tok["github"], tok["aws_id"], tok["api_key"], tok["db_password"]))
        expect(code == 1 and "config.py:1" in text and ".env:2" in text and not raw_shown,
               "config.py의 토큰 3개와 .env의 값 2개를 찾고, 값은 앞 4글자와 길이만 표시")
        g("add", "config.py")
        code, text = ev("scan", "--staged", "--repo", str(repo))
        log(f"$ git add config.py; python envguard.py scan --staged   (종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and ".env" not in text, "인덱스 검사는 커밋될 config.py만 본다(.env는 무시되어 올라가지 않음)")

        log("")
        log("## 5. pre-commit 훅")
        code, text = ev("install-hook", "--repo", str(repo))
        log(f"$ python envguard.py install-hook --repo <임시>/repo   (종료 코드 {code})\n{mask(text)}")
        head = g("rev-parse", "--short", "HEAD").stdout.strip()
        p = subprocess.run(["git", "commit", "-m", "설정 추가"], cwd=repo, capture_output=True)
        hook_out = (p.stdout + p.stderr).decode(locale.getencoding(), "replace").replace("\r\n", "\n").strip()
        log(f"$ git commit -m \"설정 추가\"   (종료 코드 {p.returncode})\n{mask(hook_out)}")
        log(f"  HEAD: {head} → {g('rev-parse', '--short', 'HEAD').stdout.strip()}")
        expect(p.returncode != 0 and g("rev-parse", "--short", "HEAD").stdout.strip() == head, "훅이 커밋을 막음(HEAD 그대로)")
        p = g("commit", "--no-verify", "-q", "-m", "설정 추가(검사 건너뜀)")
        log(f"$ git commit --no-verify -m \"설정 추가(검사 건너뜀)\"   (종료 코드 {p.returncode}) → HEAD {g('rev-parse', '--short', 'HEAD').stdout.strip()}")
        expect(p.returncode == 0, "--no-verify로 훅을 건너뛸 수 있음(로컬 훅은 강제 수단이 아님)")
        (repo / "config.py").write_text('import os\nGITHUB_TOKEN = os.environ["GITHUB_TOKEN"]\n', encoding="utf-8")
        p = g("commit", "-q", "-am", "토큰을 환경 변수로")
        log(f"$ (config.py를 os.environ으로 고침) git commit -am \"토큰을 환경 변수로\"   (종료 코드 {p.returncode}, 훅 통과)")
        code, text = ev("scan", "--history", "--repo", str(repo))
        log(f"$ python envguard.py scan --history --repo <임시>/repo   (종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "GitHub 토큰" in text, "지금 파일에서 지워도 지난 커밋에는 남아 있음 → 폐기·회전이 먼저")

        log("")
        log("## 6. 이미 커밋한 .env")
        g("add", "-f", ".env")
        p = g("commit", "-q", "-m", "실수로 .env 커밋")
        log(f"$ git add -f .env; git commit -m \"실수로 .env 커밋\"   (종료 코드 {p.returncode}: 5단계의 훅이 막음)")
        p2 = g("commit", "--no-verify", "-q", "-m", "실수로 .env 커밋")
        log(f"$ git commit --no-verify -m \"실수로 .env 커밋\"   (종료 코드 {p2.returncode}: 훅을 건너뛴 실수를 흉내)")
        code, text = ev("check-env", "--example", str(repo / ".env.example"), "--env", str(repo / ".env"), "--repo", str(repo))
        log(f"$ python envguard.py check-env ...   (종료 코드 {code})\n{text}")
        g("rm", "-q", "--cached", ".env")
        g("commit", "-q", "-m", ".env 추적 중지")
        code2, text2 = ev("check-env", "--example", str(repo / ".env.example"), "--env", str(repo / ".env"), "--repo", str(repo))
        log(f"$ git rm --cached .env; git commit; python envguard.py check-env ...   (종료 코드 {code2}) {text2}")
        hist = g("log", "--oneline", "--", ".env").stdout.strip()
        log("$ git log --oneline -- .env\n" + re.sub(r"^[0-9a-f]{7}", "<커밋>", hist, flags=re.M))
        code3, text3 = ev("scan", "--history", "--repo", str(repo))
        log(f"$ python envguard.py scan --history   (종료 코드 {code3})\n{mask(text3)}")
        expect(p.returncode != 0 and p2.returncode == 0 and code == 1 and "이미 Git에 추적" in text and code2 == 0
               and ".env:2" in text3 and len(hist.splitlines()) == 2,
               "추적 중이면 .gitignore가 소용없음 → git rm --cached로 멈춰도 이력에는 값이 남음")

        log("")
        log("## 7. 자식 프로세스에 넘기는 환경")
        probe = "import os; print('API_KEY_len', len(os.environ.get('API_KEY', '')), 'PATH', 'PATH' in os.environ, 'PARENT_TOKEN', 'PARENT_TOKEN' in os.environ)"
        env = {**os.environ, "PARENT_TOKEN": "부모 프로세스의 가짜 토큰"}
        code, text = run([TOOL, "run", "--env", str(repo / ".env"), "--", sys.executable, "-c", probe], env=env)
        log(f"$ (PARENT_TOKEN이 있는 셸에서) python envguard.py run --env .env -- python -c <환경 확인>   (종료 코드 {code})\n  {text}")
        code2, text2 = run([TOOL, "run", "--env", str(repo / ".env"), "--only", "API_KEY", "--", sys.executable, "-c", probe], env=env)
        log(f"$ python envguard.py run --env .env --only API_KEY -- python -c <환경 확인>   (종료 코드 {code2})\n  {text2}")
        p = subprocess.run([sys.executable, "-c", "import subprocess; subprocess.run(['git', '--version'])"],
                           env={"API_KEY": "1"}, capture_output=True)
        err = p.stderr.decode(locale.getencoding(), "replace").strip().splitlines()
        log(f"$ 비교: subprocess.run(..., env={{'API_KEY': '1'}})로 띄운 Python이 다시 git을 부르면   (종료 코드 {p.returncode})\n  {err[-1] if err else ''}")
        expect(code == 0 and "PARENT_TOKEN True" in text and code2 == 0 and "PARENT_TOKEN False" in text2
               and "PATH True" in text2 and p.returncode != 0 and "FileNotFoundError" in (err[-1] if err else ""),
               "기본은 현재 환경 + .env, --only는 지정한 키와 시스템 변수만, env를 통째로 바꾸면 PATH가 사라져 git을 못 찾음")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("값을 가리지 않음", '    return f"{value[:4]}…({len(value)}자)"', "    return value",
             "test_in006.Scan.test_rules_detect_and_mask"),
            ("--staged가 작업 트리를 읽음", '        blob = git(repo, "show", f":{name}").stdout', "        blob = (repo / name).read_bytes()",
             "test_in006.Scan.test_staged_scans_index_not_worktree"),
            ("자리표시자 거르기 끔", "            if len(value) >= 8 and not PLACEHOLDER.match(value) and entropy(value) >= 3.0:",
             "            if len(value) >= 8:", "test_in006.Scan.test_placeholders_and_references_not_flagged"),
            ("run이 환경을 통째로 바꿈", "        env = {**os.environ, **loaded}  # subprocess의 env는 통째로 바꾸므로, 현재 환경에 덧붙여 넘긴다",
             "        env = dict(loaded)", "test_in006.EnvFiles.test_run_merges_env_and_only_limits"),
            ("check-env가 추적 여부를 보지 않음",
             '        if git(repo, "ls-files", "--error-unmatch", "--", rel, check=False).returncode == 0:',
             "        if False:", "test_in006.EnvFiles.test_check_env"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_in006.py", "envguard.py", "scenario.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "envguard.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "envguard.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m, env=saved)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {mask(' / '.join(last[-2:]))}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        (repo / "leak.txt").write_text(f"token: {tok['github']}\n", encoding="utf-8")
        code, text = run([TOOL, "scan", str(repo / "leak.txt")], captured=True)
        log(f"$ python envguard.py scan <임시>/repo/leak.txt   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "Traceback" not in text and tok["github"] not in text, "중단 없이 결과 출력, 값은 가림")
    os.environ.clear()
    os.environ.update(saved)

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue(), encoding="utf-8", newline="\n")  # log()에서 이미 가림
        print(f"저장: docs/practice/IN-006/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
