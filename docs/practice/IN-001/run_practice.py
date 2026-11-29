"""IN-001 실습 실행기: 단위 테스트 → 이 PC 점검(읽기만) → JSON 요약 → 가짜 '새 PC' → 실제로 부른 명령(읽기만인가) →
개인정보 가리기 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 줄끝 LF)
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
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
sys.path.insert(0, str(HERE))
import envcheck as ec  # noqa: E402
import test_in001 as t  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str, narrow: bool = False) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>")
    if narrow:  # 결함 사본의 시험 메시지: 시험의 가짜 이름은 그대로 두고, 이 PC의 사용자 폴더·이름만 가림
        home = str(Path.home())
        s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
        name = Path(home).name
        return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s
    return ec.mask(s, str(Path.home()))


def log(s: str = "", narrow: bool = False) -> None:
    s = mask(s, narrow)
    print(s)
    out.write(s + "\n")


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


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# IN-001 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_in001"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "11" and not re.search(r" \.\.\. skipped", text),
           "단위 테스트 11개 통과(실제 PC를 읽는 시험 포함, 건너뛴 것 없음)")

    log("")
    log("## 2. 이 PC 점검 - 읽기만(PATH는 이 도구를 실행한 창의 값이라, 직접 여는 PowerShell 창과 다를 수 있음)")
    msys = os.environ.get("MSYSTEM")
    log(f"(이 실행기를 연 창: {'Git Bash 창, MSYSTEM=' + msys if msys else 'MSYSTEM 없음 - Git Bash 창이 아님'})")
    code, text = run([str(HERE / "envcheck.py")])
    log(f"$ python envcheck.py   (종료 코드 {code})\n{text}")
    expect(code in (0, 1) and "Python: " in text and "읽기만 했고" in text and str(Path.home()) not in text,
           "Python·Git이 있어 종료 코드 0 또는 1, 사용자 폴더 경로는 출력에 없음")

    log("")
    log("## 3. 같은 점검의 JSON(자동 점검용) 요약")
    code, text = run([str(HERE / "envcheck.py"), "--json"])
    data = json.loads(text)
    counts: dict[str, int] = {}
    for c in data["checks"]:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    log(f"$ python envcheck.py --json   (종료 코드 {code}) -> 항목 {len(data['checks'])}개 · "
        + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f" · exit_code {data['exit_code']}")
    expect(len(data["checks"]) == 13 and data["exit_code"] == code, "항목 13개, JSON의 exit_code와 실제 종료 코드가 같음")

    log("")
    log("## 4. 가짜 '처음 산 PC' - Python·Git·winget 없음, 실행 정책을 정하지 않음, 출력 인코딩 cp949")
    fresh = t.Fake(cmds={}, policy="\n".join(f"{s}=Undefined" for s in ec.POLICY_ORDER), enc=("cp949", 0))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = ec.main([], probe=fresh)
    log(f"(가짜 환경) python envcheck.py   (종료 코드 {code})\n{buf.getvalue().rstrip()}")
    expect(code == 2 and "Restricted" in buf.getvalue() and "Python install manager" in buf.getvalue()
           and "winget install --id Git.Git" in buf.getvalue(),
           "꼭 필요한 Python·Git이 없으면 종료 코드 2, 고치는 법은 사람이 실행할 명령으로만 보여 줌")

    log("")
    log("## 5. 실제로 부른 명령 - 읽기만인가")
    p = ec.Probe()
    ec.run_all(p)
    for cmd, extra in zip(p.calls, p.call_env):
        added = f"   (덧붙인 환경 변수: {', '.join(f'{k}={v}' for k, v in extra.items())})" if extra else ""
        log("  " + " ".join(cmd) + added)
    bad = [c for c in p.calls if not (" ".join(c).endswith("--version") or "--get" in c
                                       or " ".join(c).startswith("powershell -NoProfile -Command Get-ExecutionPolicy -List"))]
    log("  + 레지스트리 1곳 읽기(HKLM ... FileSystem\\LongPathsEnabled), 환경 변수 PATH·MSYSTEM 읽기, 디스크 남은 공간 읽기")
    log(f"  (없는 프로그램은 부르지 않음: claude·codex는 PATH에서 찾지 못해 건너뜀) · 부른 명령 {len(p.calls)}개")
    expect(not bad and len(p.calls) >= 8, "버전 묻기·설정 '읽기'(--get)·정책 '목록 보기'만 부르고, 바꾸거나 설치하는 명령은 없음")
    py = [e for c, e in zip(p.calls, p.call_env) if c[0] in ("python", "py")]
    expect(len(py) == 2 and all(e == ec.NO_AUTO_INSTALL for e in py),
           "python·py는 자동 설치를 끈 채(PYTHON_MANAGER_AUTOMATIC_INSTALL=false) 버전만 물음")

    log("")
    log("## 6. 개인정보 가리기 - 가짜 사용자 폴더·이름·이메일, 여러 꼴의 경로, Git Bash 창")
    fake = t.Fake(path=";".join([t.HOME + r"\AppData\Local\bin", t.HOME + r"\AppData\Local\bin", r"C:\Users\다른사람\tools"]),
                  dirs=[t.HOME + r"\AppData\Local\bin"])  # 내 폴더가 두 번(겹침), 다른 사용자 폴더는 없음
    shown = ec.render(ec.run_all(fake))
    log("\n".join("  " + ln for ln in shown.splitlines() if ln.lstrip().startswith(("[주의]", "[준비됨]    Git"))))
    expect("예시사용자" not in shown and "다른사람" not in shown and "someone@example.invalid" not in shown
           and "~\\AppData" in shown and "<사용자>" in shown,
           "사용자 폴더는 ~, 다른 사용자 폴더는 <사용자>, Git 이름·이메일 값은 나오지 않음")
    demo_home = r"C:\Users\demouser"  # 가짜 사용자 이름(영문), Git Bash 창이라고 가정
    demo = t.Fake(path=r"D:\demouser\tools;D:\demouser\tools", home=demo_home, env={"MSYSTEM": "UCRT64"})
    shown = ec.render(ec.run_all(demo))
    path_lines = [ln for ln in shown.splitlines() if "PATH:" in ln]
    fix_line = shown.splitlines()[shown.splitlines().index(path_lines[0]) + 1] if path_lines else ""
    log("  (가짜 Git Bash 창, 사용자 demouser)")
    log("\n".join("  " + ln for ln in path_lines + [fix_line]))
    samples = [("C:\\Users 밖의 내 사용자 이름", r"D:\demouser\tools"), ("슬래시(/)로 적은 다른 사용자 폴더", "C:/Users/otheruser/bin"),
               ("회사 OneDrive 폴더", r"~\OneDrive - 예시회사\bin"), ("한계 - C:\\Users 밖의 다른 사람 이름은 그대로", r"D:\otheruser\tools")]
    masked = [ec.mask(raw, demo_home) for _, raw in samples]
    for (label, _), m in zip(samples, masked):
        log(f"  {label}: {m}")
    expect("demouser" not in shown and "Git Bash 창의 값" in shown and "새 PowerShell 창에서 다시 점검해" in fix_line
           and masked[:3] == [r"D:\<사용자>\tools", "C:/Users/<사용자>/bin", r"~\OneDrive - <조직>\bin"] and masked[3] == samples[3][1],
           "C:\\Users 밖의 내 이름·슬래시 경로·회사 OneDrive 이름도 가리고, Git Bash 창이면 새 PowerShell 창에서 다시 보라고 알림(한계 1개는 그대로 보임)")

    with tempfile.TemporaryDirectory(prefix="in001-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("지금 창의 Process 정책까지 새 터미널 정책으로 봄", '        if scope == "Process":\n            continue\n', "",
             "test_in001.Policy.test_effective_policy"),
            ("아무 범위에도 없으면 Restricted라는 규칙을 바꿈", '    return "Restricted", "(어느 범위에도 정하지 않음)"',
             '    return "RemoteSigned", "(어느 범위에도 정하지 않음)"', "test_in001.Policy.test_effective_policy"),
            ("조직(그룹 정책)이 정한 값도 바꾸라고 함",
             '    if lines.get("MachinePolicy", "Undefined") != "Undefined" or lines.get("UserPolicy", "Undefined") != "Undefined":',
             "    if False:", "test_in001.Policy.test_effective_policy"),
            ("버전이 실제로 나오는지 보지 않음(Store 별칭도 통과)", "        if r and r[0] == 0 and version_of(r[1]):", "        if r:",
             "test_in001.Tools.test_python"),
            ("3.11 미만도 통과", "    if ver[:2] < MIN_PYTHON:", "    if False:", "test_in001.Tools.test_python"),
            ("Git user.email을 보지 않음", '    for key in ("user.name", "user.email"):', '    for key in ("user.name",):',
             "test_in001.Tools.test_git_and_privacy"),
            ("출력의 사용자 폴더를 가리지 않음", "        c.detail, c.fix = mask(c.detail, home), mask(c.fix, home)", "        pass",
             "test_in001.System.test_path_duplicates_missing_and_mask"),
            ("PATH 겹침에서 대소문자·끝의 역슬래시를 다르게 봄",
             r'        key = os.path.normcase(os.path.expandvars(x.strip()).rstrip("\\/"))', "        key = x",
             "test_in001.System.test_path_duplicates_missing_and_mask"),
            ("PATH의 없는 폴더를 보지 않음", "        if not p.is_dir(os.path.expandvars(x.strip())):", "        if False:",
             "test_in001.System.test_path_duplicates_missing_and_mask"),
            ("다른 사용자 폴더를 가리지 않음", r'    text = re.sub(r"(?i)([A-Z]:[\\/]Users[\\/])[^\\/;\n)]+", r"\1<사용자>", text)',
             "    text = text", "test_in001.System.test_path_duplicates_missing_and_mask"),
            ("슬래시(/)로 적은 다른 사용자 폴더를 가리지 않음", r'    text = re.sub(r"(?i)([A-Z]:[\\/]Users[\\/])[^\\/;\n)]+", r"\1<사용자>", text)',
             r'    text = re.sub(r"(?i)([A-Z]:\\Users\\)[^\\/;\n)]+", r"\1<사용자>", text)', "test_in001.System.test_mask_other_forms"),
            ("회사 OneDrive 폴더 이름을 가리지 않음", r'    text = re.sub(r"(?i)(OneDrive - )[^\\/;\n)]+", r"\1<조직>", text)' + "\n", "",
             "test_in001.System.test_mask_other_forms"),
            ("C:\\Users 밖의 내 사용자 이름을 가리지 않음", '    name = parts[-1] if len(parts) > 1 else ""', '    name = ""',
             "test_in001.System.test_mask_other_forms"),
            ("python·py를 부를 때 자동 설치 끄기를 넘기지 않음",
             "        r = p.run(cmd, extra_env=NO_AUTO_INSTALL)  # 버전만 묻고, 런타임이 없어도 설치를 시작하지 않게",
             "        r = p.run(cmd)", "test_in001.Tools.test_python_never_installs"),
            ("실제 명령에 덧붙인 환경 변수를 넘기지 않음", "        env = {**os.environ, **(extra_env or {})}", "        env = dict(os.environ)",
             "test_in001.Tools.test_python_never_installs"),
            ("Git Bash 창의 PATH인지 알리지 않음", '        if p.env("MSYSTEM"):  # Git Bash 창은 이 값을 세우고, 그 창에만 폴더를 더한다',
             "        if False:", "test_in001.System.test_path_git_bash_window"),
            ("꼭 필요한 것이 없어도 종료 코드 1", "        return 2\n", "        return 1\n", "test_in001.System.test_exit_codes_and_json"),
            ("Windows 최소 빌드를 보지 않음", "    if build < MIN_WIN_BUILD:", "    if False:",
             "test_in001.System.test_windows_longpath_disk_encoding"),
        ]
        src = (HERE / "envcheck.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_in001.py", m_dir / "test_in001.py")
            assert src.count(old) == 1, label
            (m_dir / "envcheck.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}",
                narrow=True)
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(mutants)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run([str(HERE / "envcheck.py")], captured=True)
    enc_line = next((ln for ln in text.splitlines() if "출력 인코딩" in ln), "")
    log(f"$ (UTF-8 모드 없이) python envcheck.py   (종료 코드 {code}, {locale.getencoding()}로 읽은 인코딩 줄·끝 줄)\n{enc_line}\n{text.splitlines()[-1]}")
    expect(code in (0, 1) and "?" not in text and "\ufffd" not in text and "UTF-8 모드 꺼짐" in enc_line,
           "콘솔 인코딩으로 캡처해도 깨지지 않고, UTF-8 모드가 꺼진 것을 알림")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue(), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/IN-001/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
