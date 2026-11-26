r"""환경 변수·비밀정보 점검 도구 — Python 표준 라이브러리 + Git (가이드 IN-006 실습 자료, MIT — docs/practice/LICENSE).

    python envguard.py scan <파일·폴더 ...>              # 작업 트리의 파일 검사
    python envguard.py scan --staged [--repo 폴더]        # 커밋될 내용(인덱스)만 검사 — pre-commit 훅용
    python envguard.py scan --history [--repo 폴더]       # 지난 커밋에 들어갔던 비밀까지 검사
    python envguard.py check-env --example .env.example --env .env [--repo 폴더]
    python envguard.py run --env .env [--only 키,키] -- <명령 ...>
    python envguard.py install-hook [--repo 폴더] [--force]

비밀 값의 글자는 어디에도 출력하지 않는다. 접두어 규칙에 걸린 값은 공개된 접두어만(예: 'ghp_…'), 그 밖의 값은
'(값 숨김 #abc123)'처럼 실행마다 새로 만든 키로 계산한 HMAC 앞 6자리만 보인다(같은 실행 안에서 같은 값끼리 묶어 보려는 표시).
종료 코드: 0 문제 없음, 1 찾음/문제 있음, 2 입력 오류.

검사 규칙(휴리스틱이라 놓치거나 잘못 잡을 수 있다):
- 접두어·형식: GitHub 토큰(ghp_·gho_·ghu_·ghs_·ghr_·github_pat_), AWS 액세스 키 ID(AKIA·ASIA), Anthropic API 키(sk-ant-),
  Slack 토큰(xoxb-·xoxp-·xapp-·xoxe.xapp-·xwfp-), Stripe 키(sk_·rk_ + live_·test_), GitLab 개인 액세스 토큰(glpat-), JWT, 개인 키 머리글
- 이름: 이름에 KEY·SECRET·TOKEN·PASSWORD·PASSWD·PWD·CREDENTIAL이 들었거나 _PASS·PASS_ 꼴인 대입·JSON 키·딕셔너리 키의 값,
  os.getenv·os.environ.get·process.env의 기본값 — 값이 자리표시자·참조가 아니고 8자 이상, 엔트로피 3.0비트/글자 이상
- 접속 URL 안의 비밀번호(scheme://사용자:비밀번호@), Authorization의 Bearer 값
한 줄을 일부러 허용하려면 그 줄에 'envguard: allow'를 적는다. UTF-16(BOM 있음) 파일은 읽고, 1 MiB 초과·바이너리·읽기 오류로
검사하지 못한 파일은 수와 이유를 알린다.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import math
import os
import re
import secrets
import subprocess
import sys
from collections import Counter
from pathlib import Path

RULES = [  # (이름, 정규식) — 첫 묶음(group 1)이 있으면 그 공개 접두어만 보인다
    ("GitHub 토큰", re.compile(r"\b((?:ghp|gho|ghu|ghs|ghr)_)[A-Za-z0-9_]{20,}")),
    ("GitHub 세분화 토큰", re.compile(r"\b(github_pat_)[A-Za-z0-9_]{20,}")),
    ("AWS 액세스 키 ID", re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("Anthropic API 키", re.compile(r"\b(sk-ant-)[A-Za-z0-9_-]{20,}")),
    ("Slack 토큰", re.compile(r"\b(xoxe\.xapp-|xox[bp]-|xapp-|xwfp-)[A-Za-z0-9-]{10,}")),
    ("Stripe 키", re.compile(r"\b((?:sk|rk)_(?:live|test)_)[A-Za-z0-9]{10,}")),
    ("GitLab 개인 액세스 토큰", re.compile(r"\b(glpat-)[A-Za-z0-9_-]{20,}")),
    ("JWT", re.compile(r"\b(eyJ)[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("개인 키 머리글", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")),
]
NAME = r"(?:[a-z0-9_.-]*(?:key|secret|token|passw(?:or)?d|pwd|credential)[a-z0-9_.-]*|[a-z0-9_.-]*[_.-]pass|pass[_.-][a-z0-9_.-]*)"
ASSIGN = re.compile(rf"""(?ix)(?<![a-z0-9_.-])["']?({NAME})["']?\s*[:=]\s*
                        (?:"([^"]*)"|'([^']*)'|([^\s#'"`,;)]+))""")  # 이름=값 · 이름: 값 · "이름": "값"(JSON) · '이름': '값'(딕셔너리)
QV = r"""(?:"([^"]*)"|'([^']*)')"""  # 따옴표 값(큰·작은따옴표 → 그룹 2개)
ENVNAME = r"""["']([^"']+)["']"""
GETENV = r"\b(?:os\.getenv|getenv|os\.environ\.get|environ\.get)\(\s*"
DEFAULTS = [  # 환경 변수가 없을 때의 기본값(이름 그룹 … 값 그룹 2개)
    re.compile(rf"(?i){GETENV}{ENVNAME}\s*,\s*(?:default\s*=\s*)?{QV}"),  # getenv("X", "값") · environ.get("X", default="값")
    re.compile(rf"(?i){GETENV}{ENVNAME}\s*\)\s*or\s+{QV}"),  # os.getenv("X") or "값"
    re.compile(rf"(?i)\bprocess\.env(?:\.([A-Za-z0-9_]+)|\[\s*{ENVNAME}\s*\])\s*(?:\|\||\?\?)\s*{QV}"),  # process.env.X || · process.env["X"] ??
]
URLCRED = re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://(?:(?![:/@'\"])[!-~])+:((?:(?![@/'\"])[!-~])+)@")  # 사용자·비밀번호는 ASCII
BEARER = re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/=-]{16,})")
PLACEHOLDER = re.compile(r"""(?ix)^(?:|changeme|change_me|example|examples?_.*|your[_-].*|xxx+|\*+|<[^>]*>|\$\{[^}]*\}|\$[a-z_][a-z0-9_]*|
                             %[a-z_][a-z0-9_]*%|none|null|true|false|placeholder|dummy|test|todo|[.]{3}|password|passwd|pass|secret|pw)$""")
REFERENCE = re.compile(r"(?i)(os\.environ|os\.getenv|process\.env|getenv\(|environ\[|\$env:)")
CALL = re.compile(r"^[A-Za-z_][\w.]*\(")  # 값 자리가 함수 호출(예: 난수를 만드는 호출)이면 코드로 봄
ALLOW = "envguard: allow"
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
MAX_FILE = 1024 * 1024
RUN_KEY = secrets.token_bytes(16)  # 실행마다 새 키 — 표시만으로는 짧은 비밀번호를 대입해 맞혀 볼 수 없게(단순 해시 대신 HMAC)


class InputError(Exception):
    pass


def hidden(value: str) -> str:
    tag = hmac.new(RUN_KEY, value.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:6]
    return f"(값 숨김 #{tag})"


def mask_match(m: re.Match) -> str:
    """접두어 규칙에 걸린 문자열을 가린다: 공개 접두어만 남기고, 머리글은 이름만."""
    if m.re.groups and m.group(1):
        return m.group(1) + "…"
    return "(개인 키 머리글)"


def entropy(s: str) -> float:
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values()) if s else 0.0


def looks_secret(value: str) -> bool:
    return (len(value) >= 8 and not PLACEHOLDER.match(value) and not REFERENCE.search(value)
            and not value.startswith("{") and not CALL.match(value)
            and not re.search(r"\s", value)  # 공백이 든 값은 설명문으로 봄(공백 든 비밀번호는 놓침)
            and entropy(value) >= 3.0)


def find_secrets(text: str) -> list[tuple[int, str, str]]:
    """[(줄 번호, 규칙, 가린 표시)]"""
    found = []
    name_rx = re.compile(rf"(?i){NAME}")
    for no, line in enumerate(text.splitlines(), 1):
        if ALLOW in line:
            continue
        hits = [(no, name, mask_match(m)) for name, rx in RULES for m in rx.finditer(line)]
        if hits:  # 형식으로 잡힌 줄은 그것만 알린다(같은 값을 두 번 세지 않게)
            found += hits
            continue
        for m in ASSIGN.finditer(line):
            value = next(g for g in m.groups()[1:] if g is not None)
            if looks_secret(value):  # 값 자체가 os.getenv(…) 같은 참조면 넘어가고, 그 기본값은 아래 DEFAULT가 본다
                found.append((no, f"비밀 같은 대입({m.group(1)})", hidden(value)))
        for m in (m for rx in DEFAULTS for m in rx.finditer(line)):
            *names, dq, sq = m.groups()
            env_name = next(n for n in names if n is not None)
            value = dq if dq is not None else sq
            if name_rx.fullmatch(env_name) and looks_secret(value):
                found.append((no, f"환경 변수 기본값({env_name})", hidden(value)))
        for m in URLCRED.finditer(line):
            if len(m.group(1)) >= 4 and not PLACEHOLDER.match(m.group(1)):
                found.append((no, "접속 URL의 비밀번호", hidden(m.group(1))))
        for m in BEARER.finditer(line):
            if not PLACEHOLDER.match(m.group(1)):
                found.append((no, "Bearer 토큰", hidden(m.group(1))))
    return found


def decode(data: bytes) -> tuple[str | None, str | None]:
    """(글, 건너뛴 이유). UTF-16 BOM이면 UTF-16으로 읽는다(Windows PowerShell 5.1의 > · Out-File 기본)."""
    if len(data) > MAX_FILE:
        return None, "1 MiB 초과"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace"), None
    if b"\0" in data[:8000]:
        return None, "바이너리(NUL 포함)"
    return data.decode("utf-8-sig", "replace"), None


def read_text_file(path: Path) -> str:
    text, why = decode(path.read_bytes())
    if text is None:
        raise InputError(f"{path.name}를 읽지 못함: {why}")
    return text


# --- Git ---------------------------------------------------------------------------------------
def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and p.returncode != 0:
        raise InputError(f"git {' '.join(args)} 실패: {p.stderr.decode('utf-8', 'replace').strip()}")
    return p


def staged(repo: Path) -> tuple[list[tuple[str, str]], Counter]:
    """커밋될 내용: 인덱스에 올라간 파일의 '올라간 판'(작업 트리가 아니라)."""
    names = git(repo, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").stdout.decode("utf-8").split("\0")
    out, skipped = [], Counter()
    for name in filter(None, names):
        text, why = decode(git(repo, "show", f":{name}").stdout)
        if text is None:
            skipped[why] += 1
        else:
            out.append((name, text))
    return out, skipped


def history(repo: Path) -> tuple[list[tuple[str, str]], Counter]:
    """지난 커밋에서 더해진 줄들 — (커밋 앞 7자리:파일, 더해진 줄 모음). 덮어써서(amend·rebase) 없어진 커밋은 보지 못한다."""
    log = git(repo, "log", "--all", "-p", "--no-color", "--unified=0", "--format=COMMIT %H").stdout.decode("utf-8", "replace")
    chunks: dict[str, list[str]] = {}
    commit, path = "", ""
    for line in log.splitlines():
        if line.startswith("COMMIT "):
            commit = line.split()[1][:7]
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            chunks.setdefault(f"{commit}:{path}", []).append(line[1:])
    return [(k, "\n".join(v)) for k, v in chunks.items()], Counter()


def walk(paths: list[Path]) -> tuple[list[tuple[str, str]], Counter]:
    out, skipped = [], Counter()
    for p in paths:
        if not p.exists():
            raise InputError(f"없는 경로: {p}")
        files = [p] if p.is_file() else []
        if p.is_dir():
            for d, dirs, names in os.walk(p):
                dirs[:] = [x for x in dirs if x not in SKIP_DIRS]  # .git 등은 건너뜀
                files += [Path(d, n) for n in names]
        for f in files:
            try:
                text, why = decode(f.read_bytes())
            except OSError:
                text, why = None, "읽기 오류"
            if text is None:
                skipped[why] += 1
            else:
                out.append((str(f), text))
    return out, skipped


# --- .env --------------------------------------------------------------------------------------
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
KEYLINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
DQ = re.compile(r'^"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$')
SQ = re.compile(r"^'([^']*)'\s*(?:#.*)?$")


def parse_env(text: str, source: str = ".env") -> dict[str, str]:
    """KEY=VALUE · export KEY=VALUE · 따옴표 · 주석. 따옴표 없는 값에서는 공백 다음의 #만 주석으로 본다(P=abc#123은 abc#123).
    변수 펼치기($VAR)는 하지 않는다. 잘못된 줄은 값 없이 줄 번호만 알린다."""
    env = {}
    for no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = KEYLINE.match(line)
        if not m:
            raise InputError(f"{source} {no}번째 줄: KEY=VALUE 형식이 아님(값은 출력하지 않음)")
        key, rest = m.group(1), m.group(2)
        if rest.startswith('"'):
            q = DQ.match(rest)
            if not q:
                raise InputError(f"{source} {no}번째 줄: 큰따옴표가 닫히지 않음(값은 출력하지 않음)")
            env[key] = re.sub(r"\\(.)", lambda e: ESCAPES.get(e.group(1), "\\" + e.group(1)), q.group(1))
        elif rest.startswith("'"):
            q = SQ.match(rest)
            if not q:
                raise InputError(f"{source} {no}번째 줄: 작은따옴표가 닫히지 않음(값은 출력하지 않음)")
            env[key] = q.group(1)
        else:
            env[key] = re.split(r"\s#", rest, maxsplit=1)[0].strip()
    return env


def check_env(example: Path, envfile: Path, repo: Path | None) -> list[str]:
    example_text = read_text_file(example)
    want = parse_env(example_text, example.name)
    have = parse_env(read_text_file(envfile), envfile.name) if envfile.exists() else {}
    problems = []
    if not envfile.exists():
        problems.append(f"{envfile.name}가 없음: {example.name}를 복사해 값을 채울 것")
    for k in want:
        if k not in have:
            problems.append(f"{envfile.name}에 {k}가 없음({example.name}에는 있음)")
        elif have[k] == "":
            problems.append(f"{k} 값이 비어 있음")
    for k in have:
        if k not in want:
            problems.append(f"{k}는 {example.name}에 없음: 예시 파일에도 이름(값 없이)을 적어 둘 것")
    for no, rule, masked in find_secrets(example_text):
        problems.append(f"{example.name} {no}번째 줄에 실제 값으로 보이는 것({rule}, {masked}): 예시 파일은 커밋되므로 자리표시자만")
    if repo is not None:
        rel = os.path.relpath(envfile.resolve(), repo.resolve())
        if git(repo, "ls-files", "--error-unmatch", "--", rel, check=False).returncode == 0:
            problems.append(f"{rel}가 이미 Git에 추적되고 있음(값은 이미 커밋된 것). .gitignore는 추적 중인 파일에 영향이 없음: "
                            f"먼저 값을 폐기·회전하고, git rm --cached {rel}로 추적을 멈출 것")
        elif git(repo, "check-ignore", "-q", "--", rel, check=False).returncode != 0:
            problems.append(f"{rel}가 .gitignore에 없음: 실수로 커밋될 수 있음")
    return problems


def run_with_env(envfile: Path, command: list[str], only: list[str] | None) -> int:
    loaded = parse_env(read_text_file(envfile), envfile.name)
    if only is None:
        env = {**os.environ, **loaded}  # subprocess의 env는 통째로 바꾸므로, 현재 환경에 덧붙여 넘긴다
    else:
        # 꼭 필요한 시스템 변수 + 지정한 키만(최소 권한). 다른 변수(USERPROFILE·APPDATA 등)가 필요한 프로그램은 실패할 수 있음
        base = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP")}
        missing = [k for k in only if k not in loaded]
        if missing:
            raise InputError(f"--only의 {', '.join(missing)}가 {envfile.name}에 없음")
        env = {**base, **{k: loaded[k] for k in only}}
    return subprocess.run(command, env=env).returncode


MARK = "envguard pre-commit 훅"
HOOK = f"""#!/bin/sh
# {MARK}: 커밋될 내용(인덱스)에 비밀이 있으면 커밋을 멈춘다. --no-verify로 건너뛸 수 있으니 서버 쪽 검사도 함께 쓸 것
exec "{{python}}" "{{tool}}" scan --staged --repo "$(git rev-parse --show-toplevel)"
"""


def install_hook(repo: Path, force: bool = False) -> tuple[Path, Path | None, str]:
    """(설치한 훅, 옮겨 둔 기존 훅 또는 None, core.hooksPath 값)"""
    hooks = Path(git(repo, "rev-parse", "--git-path", "hooks").stdout.decode().strip())  # core.hooksPath를 따른다
    hooks = hooks if hooks.is_absolute() else repo / hooks
    hooks_path = git(repo, "config", "--get", "core.hooksPath", check=False).stdout.decode().strip()
    hooks.mkdir(parents=True, exist_ok=True)
    hook, backup = hooks / "pre-commit", None
    if hook.exists() and MARK not in hook.read_text(encoding="utf-8", errors="replace"):
        if not force:
            raise InputError(f"이미 다른 pre-commit 훅이 있음({hook.name}). 덮어쓰지 않음: 그 훅에서 envguard를 부르거나, "
                             "--force로 기존 훅을 .bak으로 옮긴 뒤 설치")
        backup = hook.with_name("pre-commit.bak")
        n = 1
        while backup.exists():
            backup, n = hook.with_name(f"pre-commit.bak{n}"), n + 1
        hook.replace(backup)
    hook.write_text(HOOK.format(python=Path(sys.executable).as_posix(), tool=Path(__file__).resolve().as_posix()),
                    encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    return hook, backup, hooks_path


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="환경 변수·비밀정보 점검")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("scan")
    s.add_argument("paths", nargs="*", type=Path)
    s.add_argument("--staged", action="store_true")
    s.add_argument("--history", action="store_true")
    s.add_argument("--repo", type=Path, default=Path("."))
    c = sp.add_parser("check-env")
    c.add_argument("--example", type=Path, required=True)
    c.add_argument("--env", type=Path, required=True)
    c.add_argument("--repo", type=Path)
    r = sp.add_parser("run")
    r.add_argument("--env", type=Path, required=True)
    r.add_argument("--only", help="자식 프로세스에 넘길 키(쉼표로). 주면 다른 환경 변수는 넘기지 않음")
    r.add_argument("command", nargs=argparse.REMAINDER)
    h = sp.add_parser("install-hook")
    h.add_argument("--repo", type=Path, default=Path("."))
    h.add_argument("--force", action="store_true", help="다른 pre-commit 훅이 있으면 .bak으로 옮기고 설치")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            if sum([bool(a.paths), a.staged, a.history]) != 1:
                raise InputError("파일·폴더, --staged, --history 중 하나만")
            items, skipped = staged(a.repo) if a.staged else history(a.repo) if a.history else walk(a.paths)
            hits = [(name, no, rule, masked) for name, text in items for no, rule, masked in find_secrets(text)]
            where = "커밋될 내용(인덱스)" if a.staged else "지난 커밋에서 더해진 줄" if a.history else "파일"
            for name, no, rule, masked in hits:
                print(f"  {name}:{no}  {rule}  {masked}")
            skip_note = (f" · {sum(skipped.values())}개 건너뜀: " + ", ".join(f"{k} {v}" for k, v in skipped.items())) if skipped else ""
            if skipped:
                print(f"  주의: 검사하지 못한 파일 {sum(skipped.values())}개 — 직접 확인할 것")
            if hits:
                print(f"비밀로 보이는 것 {len(hits)}개({where} {len(items)}개 검사{skip_note}): 값을 지우고, "
                      "이미 커밋·공유됐다면 먼저 폐기·회전할 것")
                return 1
            print(f"비밀로 보이는 것 없음({where} {len(items)}개 검사{skip_note})")
            return 0
        if a.cmd == "check-env":
            problems = check_env(a.example, a.env, a.repo)
            for p in problems:
                print(f"  문제: {p}")
            print("문제 없음" if not problems else f"문제 {len(problems)}개")
            return 1 if problems else 0
        if a.cmd == "run":
            cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
            if not cmd:
                raise InputError("실행할 명령이 없음(run --env .env -- 명령 ...)")
            return run_with_env(a.env, cmd, [k.strip() for k in a.only.split(",")] if a.only else None)
        hook, backup, hooks_path = install_hook(a.repo, a.force)
        print(f"설치: {hook}" + (f" (기존 훅은 {backup.name}로 옮김)" if backup else ""))
        if hooks_path:
            print(f"  참고: core.hooksPath = {hooks_path} — 팀이 함께 쓰는 훅 폴더일 수 있음")
        return 0
    except (InputError, OSError, UnicodeDecodeError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
