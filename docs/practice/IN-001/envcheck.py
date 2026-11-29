"""envcheck - Windows 개발 환경 준비 상태를 '읽기만 해서' 점검하는 도구 (가이드 IN-001 실습 자료, MIT — docs/practice/LICENSE).

무엇을 보나(모두 읽기만, 설정을 바꾸거나 설치하지 않음):
- Windows 버전(Claude Code 문서: Windows 10 1809+ 필요), PowerShell 실행 정책(Get-ExecutionPolicy -List),
  Python(버전이 실제로 나오는지, 3.11 이상인지), 출력 인코딩(UTF-8 모드·locale), Git(설치·user.name/user.email이 정해졌는지),
  Node.js·npm, winget, Claude Code·Codex CLI, PATH(겹침·없는 폴더), 긴 경로 설정(LongPathsEnabled), 남은 디스크 공간.
개인정보: Git 이름·이메일 값은 출력하지 않는다. 내 사용자 폴더는 ~로, C:\\Users 아래 다른 사용자 폴더와 내 사용자 이름은 <사용자>로,
  회사 OneDrive 폴더('OneDrive - 이름')의 이름은 <조직>으로 가린다. 그 밖의 경로(예: D:\\다른사람\\tools)는 그대로 나올 수 있다.
설치하지 않음: python·py를 부를 때 PYTHON_MANAGER_AUTOMATIC_INSTALL=false를 넘긴다(Python install manager는 런타임이 하나도 없으면
  python·py 실행만으로 설치를 시작하는 것이 기본 — Python 문서의 설정 automatic_install).
고치는 방법은 '사람이 직접 실행할 명령'으로만 보여 준다.

    python envcheck.py            # 사람이 읽는 표
    python envcheck.py --json     # 자동 점검용
종료 코드: 0 모두 준비됨 · 1 주의할 것 있음 · 2 꼭 필요한 것(Python·Git)이 없음
"""
from __future__ import annotations

import argparse
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field

MIN_PYTHON = (3, 11)       # 이 사이트의 실습이 쓰는 최소 판
MIN_WIN_BUILD = 17763      # Windows 10 1809 = 빌드 17763 (Claude Code 문서의 최소 요구)
LOW_DISK_GB = 10           # 이 가이드가 정한 주의 기준
POLICY_ORDER = ["MachinePolicy", "UserPolicy", "Process", "CurrentUser", "LocalMachine"]
# Python install manager: 런타임이 없을 때 python·py가 내려받기·설치를 시작하지 않게 한다(Python 문서 설정 automatic_install, 기본 true)
NO_AUTO_INSTALL = {"PYTHON_MANAGER_AUTOMATIC_INSTALL": "false"}
OK, WARN, MISSING, INFO = "ok", "warn", "missing", "info"
MARK = {OK: "[준비됨]", WARN: "[주의]", MISSING: "[없음]", INFO: "[참고]"}


@dataclass
class Check:
    key: str
    title: str
    status: str
    detail: str
    fix: str = ""
    required: bool = False


class Probe:
    """실제 PC를 읽는 쪽. 시험에서는 같은 이름의 메서드를 가진 가짜로 바꾼다.
    부른 명령은 calls에, 그 명령에 덧붙인 환경 변수는 call_env에 같은 순서로 남긴다."""

    def __init__(self):
        self.calls: list[list[str]] = []
        self.call_env: list[dict[str, str]] = []

    def run(self, cmd: list[str], timeout: float = 15.0, extra_env: dict[str, str] | None = None) -> tuple[int, str] | None:
        """명령을 찾지 못하거나 시간이 넘으면 None. 셸을 거치지 않고, 지금 환경 변수에 extra_env를 덧붙여 실행한다."""
        exe = shutil.which(cmd[0])
        if exe is None:
            return None
        self.calls.append(cmd)
        self.call_env.append(dict(extra_env or {}))
        env = {**os.environ, **(extra_env or {})}
        try:
            p = subprocess.run([exe, *cmd[1:]], capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, env=env)
        except (OSError, subprocess.TimeoutExpired):
            return None
        text = (p.stdout + p.stderr).decode(locale.getencoding(), "replace")
        return p.returncode, text.strip()

    def env(self, name: str) -> str | None:
        return os.environ.get(name)

    def home(self) -> str:
        return os.path.expanduser("~")

    def is_dir(self, path: str) -> bool:
        return os.path.isdir(path)

    def windows(self) -> tuple[str, int] | None:
        if sys.platform != "win32":
            return None
        ver = sys.getwindowsversion()
        return platform.release(), ver.build

    def reg(self, path: str, name: str) -> int | None:
        if sys.platform != "win32":
            return None
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:  # 읽기만(기본 KEY_READ)
                return int(winreg.QueryValueEx(k, name)[0])
        except OSError:
            return None

    def disk_free(self, path: str) -> int:
        return shutil.disk_usage(path).free

    def encoding(self) -> tuple[str, int]:
        return locale.getencoding(), sys.flags.utf8_mode


def mask(text: str, home: str) -> str:
    """내 사용자 폴더는 ~로, C:\\Users 아래 다른 사용자 폴더와 내 사용자 이름은 <사용자>로, 'OneDrive - 이름'은 <조직>으로.
    역슬래시(\\)와 슬래시(/) 경로를 모두 보고, 대소문자는 가리지 않는다."""
    parts = [x for x in re.split(r"[\\/]+", home or "") if x]
    if parts:
        text = re.sub(r"[\\/]".join(map(re.escape, parts)) + r"(?=[\\/;\s)]|$)", "~", text, flags=re.IGNORECASE)
    text = re.sub(r"(?i)([A-Z]:[\\/]Users[\\/])[^\\/;\n)]+", r"\1<사용자>", text)
    text = re.sub(r"(?i)(OneDrive - )[^\\/;\n)]+", r"\1<조직>", text)
    name = parts[-1] if len(parts) > 1 else ""
    if len(name) >= 3:  # 내 사용자 이름은 어디에 있든 가림(짧은 이름은 경로 한 칸 전체일 때만)
        text = re.sub(re.escape(name), "<사용자>", text, flags=re.IGNORECASE)
    elif name:
        text = re.sub(rf"(?i)(?<=[\\/]){re.escape(name)}(?=[\\/;\n)]|$)", "<사용자>", text)
    return text


def version_of(out: str) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", out)
    return tuple(int(x) for x in m.groups() if x is not None) if m else None


def effective_policy(lines: dict[str, str]) -> tuple[str, str]:
    """새 터미널에서의 정책: Process(지금 창에만 적용)를 빼고 위에서부터 처음 정해진 범위. 없으면 Restricted(문서)."""
    for scope in POLICY_ORDER:
        if scope == "Process":
            continue
        v = lines.get(scope, "Undefined")
        if v != "Undefined":
            return v, scope
    return "Restricted", "(어느 범위에도 정하지 않음)"


def check_windows(p: Probe) -> Check:
    w = p.windows()
    if w is None:
        return Check("windows", "Windows 버전", INFO, "Windows가 아님 - 이 가이드는 Windows 기준")
    release, build = w
    if build < MIN_WIN_BUILD:
        return Check("windows", "Windows 버전", WARN, f"Windows {release} 빌드 {build}",
                     "Claude Code는 Windows 10 1809(빌드 17763) 이상이 필요함 - Windows 업데이트")
    return Check("windows", "Windows 버전", OK, f"Windows {release} 빌드 {build}")


def check_policy(p: Probe) -> Check:
    r = p.run(["powershell", "-NoProfile", "-Command",
               "Get-ExecutionPolicy -List | ForEach-Object { $_.Scope.ToString() + '=' + $_.ExecutionPolicy.ToString() }"])
    if r is None or r[0] != 0:
        return Check("policy", "PowerShell 실행 정책", INFO, "PowerShell을 실행하지 못해 확인 못 함")
    lines = dict(ln.split("=", 1) for ln in r[1].splitlines() if "=" in ln)
    eff, scope = effective_policy(lines)
    if lines.get("MachinePolicy", "Undefined") != "Undefined" or lines.get("UserPolicy", "Undefined") != "Undefined":
        return Check("policy", "PowerShell 실행 정책", INFO, f"새 터미널에서 {eff} ({scope}) - 조직(그룹 정책)이 정한 값이라 바꾸지 말 것")
    if eff in ("Restricted", "AllSigned"):
        return Check("policy", "PowerShell 실행 정책", WARN, f"새 터미널에서 {eff} ({scope}) - 내가 만든 스크립트(.ps1)도 실행되지 않음",
                     "필요할 때만 직접: Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser")
    return Check("policy", "PowerShell 실행 정책", OK, f"새 터미널에서 {eff} ({scope})")


def check_python(p: Probe) -> Check:
    found = []
    for cmd in (["python", "--version"], ["py", "--version"]):
        r = p.run(cmd, extra_env=NO_AUTO_INSTALL)  # 버전만 묻고, 런타임이 없어도 설치를 시작하지 않게
        if r and r[0] == 0 and version_of(r[1]):
            found.append((cmd[0], version_of(r[1])))
    if not found:
        return Check("python", "Python", MISSING,
                     "python·py 명령으로 버전이 나오지 않음(없거나, Microsoft Store를 여는 바로 가기(별칭)만 있거나, install manager에 Python이 아직 없음)",
                     "python.org에서 Python install manager를 받아 설치(Python 문서의 안내) - install manager만 있으면 py install default",
                     required=True)
    name, ver = found[0]
    shown = ", ".join(f"{n} {'.'.join(map(str, v))}" for n, v in found)
    if ver[:2] < MIN_PYTHON:
        return Check("python", "Python", WARN, f"{shown} - 이 사이트의 실습은 3.11 이상이 필요함",
                     "Python install manager로 새 판을 설치", required=True)
    return Check("python", "Python", OK, shown, required=True)


def check_encoding(p: Probe) -> Check:
    enc, utf8 = p.encoding()
    if utf8 or enc.lower().replace("-", "") in ("utf8",):
        return Check("encoding", "출력 인코딩", OK, f"UTF-8 (locale {enc}, UTF-8 모드 {'켜짐' if utf8 else '꺼짐'})")
    return Check("encoding", "출력 인코딩", INFO, f"locale {enc}, UTF-8 모드 꺼짐 - 한글을 파일·다른 프로그램에 넘길 때 깨질 수 있음",
                 "실행할 때 python -X utf8 (Python 3.15부터는 UTF-8 모드가 기본)")


def check_git(p: Probe) -> Check:
    r = p.run(["git", "--version"])
    if r is None or r[0] != 0:
        return Check("git", "Git", MISSING, "git 명령이 없음", "winget install --id Git.Git -e --source winget (Git 공식 안내)",
                     required=True)
    ver = version_of(r[1])
    missing = []
    for key in ("user.name", "user.email"):
        c = p.run(["git", "config", "--global", "--get", key])
        if c is None or c[0] != 0 or not c[1]:
            missing.append(key)
    shown = f"Git {'.'.join(map(str, ver)) if ver else '(버전 모름)'}"
    if missing:
        return Check("git", "Git", WARN, f"{shown} - {', '.join(missing)}이(가) 정해지지 않음(커밋마다 쓰는 이름·이메일)",
                     'git config --global user.name "이름"  /  git config --global user.email 메일주소', required=True)
    return Check("git", "Git", OK, f"{shown} - user.name·user.email 정해짐(값은 출력하지 않음)", required=True)


def check_tool(p: Probe, key: str, title: str, cmd: list[str], absent: str) -> Check:
    r = p.run(cmd)
    if r is None or r[0] != 0:
        return Check(key, title, INFO, "없음", absent)
    ver = version_of(r[1])
    return Check(key, title, OK, ".".join(map(str, ver)) if ver else "있음")


def check_winget(p: Probe) -> Check:
    r = p.run(["winget", "--version"])
    if r is None or r[0] != 0:
        return Check("winget", "winget(패키지 관리자)", WARN, "없음",
                     "Microsoft Store에서 '앱 설치 관리자(App Installer)'를 업데이트(처음 로그인한 뒤부터 쓸 수 있음)")
    return Check("winget", "winget(패키지 관리자)", OK, r[1].splitlines()[0])


def check_path(p: Probe) -> Check:
    raw = p.env("PATH") or ""
    parts = [x for x in raw.split(";") if x.strip()]
    seen, dups, gone = {}, [], []
    for x in parts:
        key = os.path.normcase(os.path.expandvars(x.strip()).rstrip("\\/"))
        if key in seen:
            dups.append(x)
        seen[key] = True
        if not p.is_dir(os.path.expandvars(x.strip())):
            gone.append(x)
    detail = f"폴더 {len(parts)}개 · 겹침 {len(dups)}개 · 없는 폴더 {len(gone)}개"
    if dups or gone:
        examples = list(dict.fromkeys(dups + gone))[:3]  # 같은 줄은 한 번만(사용자 폴더 가리기는 run_all 끝에서 한 번에)
        where = ""
        if p.env("MSYSTEM"):  # Git Bash 창은 이 값을 세우고, 그 창에만 폴더를 더한다
            where = " - Git Bash 창의 값이라 이 창이 더한 폴더가 섞임, 새 PowerShell 창에서 다시 점검할 것"
        return Check("path", "PATH", WARN, f"{detail} (예: {'; '.join(examples)}){where}",
                     "새 PowerShell 창에서 다시 점검해 같은 줄이 보일 때만, 설정 > 시스템 > 정보 > 고급 시스템 설정 > 환경 변수에서 그 줄을 한 줄씩 직접 지움")
    return Check("path", "PATH", OK, detail)


def check_longpath(p: Probe) -> Check:
    v = p.reg(r"SYSTEM\CurrentControlSet\Control\FileSystem", "LongPathsEnabled")
    if v == 1:
        return Check("longpath", "긴 경로(260자 넘음)", OK, "LongPathsEnabled = 1")
    return Check("longpath", "긴 경로(260자 넘음)", INFO, f"LongPathsEnabled = {v if v is not None else '없음'} - 경로가 260자를 넘으면 일부 프로그램이 실패할 수 있음",
                 "필요할 때만 관리자가 설정(Microsoft '최대 경로 길이 제한' 문서) - 이 도구는 바꾸지 않음")


def check_disk(p: Probe) -> Check:
    gb = p.disk_free(p.home()) / 1024 ** 3
    if gb < LOW_DISK_GB:
        return Check("disk", "남은 디스크 공간", WARN, f"{gb:.1f} GB", f"{LOW_DISK_GB} GB 이상 비워 두기를 권함(이 가이드의 기준)")
    return Check("disk", "남은 디스크 공간", OK, f"{gb:.0f} GB")


def run_all(p: Probe) -> list[Check]:
    checks = [check_windows(p), check_policy(p), check_python(p), check_encoding(p), check_git(p),
              check_tool(p, "node", "Node.js", ["node", "--version"], "필요한 가이드에서만 설치(nodejs.org)"),
              check_tool(p, "npm", "npm", ["npm", "--version"], "Node.js와 함께 설치됨"),
              check_winget(p),
              check_tool(p, "claude", "Claude Code", ["claude", "--version"], "공식 설치 안내(code.claude.com/docs/en/setup)를 따름 - Git for Windows가 있으면 Bash 도구를 씀"),
              check_tool(p, "codex", "Codex CLI", ["codex", "--version"], "공식 안내를 따름"),
              check_path(p), check_longpath(p), check_disk(p)]
    home = p.home()
    for c in checks:
        c.detail, c.fix = mask(c.detail, home), mask(c.fix, home)
    return checks


def exit_code(checks: list[Check]) -> int:
    if any(c.status == MISSING and c.required for c in checks):
        return 2
    return 1 if any(c.status in (WARN, MISSING) for c in checks) else 0


def render(checks: list[Check]) -> str:
    lines = []
    for c in checks:
        lines.append(f"{MARK[c.status]:<8} {c.title}: {c.detail}")
        if c.fix:
            lines.append(f"{'':<8}   고치는 법: {c.fix}")
    code = exit_code(checks)
    verdict = {0: "모두 준비됨", 1: "주의할 것이 있음(실습은 대부분 할 수 있음)", 2: "꼭 필요한 것(Python·Git)이 없음"}[code]
    lines.append(f"결과: {verdict} - 이 도구는 읽기만 했고, 아무것도 바꾸거나 설치하지 않았음")
    return "\n".join(lines)


def main(argv: list[str] | None = None, probe: Probe | None = None) -> int:
    ap = argparse.ArgumentParser(description="Windows 개발 환경 준비 상태 점검(읽기만)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    checks = run_all(probe or Probe())
    if a.json:
        print(json.dumps({"checks": [asdict(c) for c in checks], "exit_code": exit_code(checks)}, ensure_ascii=False, indent=1))
    else:
        print(render(checks))
    return exit_code(checks)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
