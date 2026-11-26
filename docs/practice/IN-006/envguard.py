r"""환경 변수·비밀정보 점검 도구 — Python 표준 라이브러리 + Git (가이드 IN-006 실습 자료, MIT — docs/practice/LICENSE).

    python envguard.py scan <파일·폴더 ...>              # 작업 트리의 파일 검사
    python envguard.py scan --staged [--repo 폴더]        # 커밋될 내용(인덱스)만 검사 — pre-commit 훅용
    python envguard.py scan --history [--repo 폴더]       # 지난 커밋에 들어갔던 비밀까지 검사
    python envguard.py check-env --example .env.example --env .env [--repo 폴더]
    python envguard.py run --env .env [--only 키,키] -- <명령 ...>
    python envguard.py install-hook [--repo 폴더]

비밀 값은 어디에도 그대로 출력하지 않는다(앞 4글자 + 길이만). 종료 코드: 0 문제 없음, 1 찾음/문제 있음, 2 입력 오류.
검사 규칙은 접두어·형식으로 잡는 것(GitHub 토큰, AWS 액세스 키 ID, PEM 개인 키)과, 이름이 KEY·SECRET·TOKEN·PASSWORD를
담은 대입문의 값(자리표시자가 아니고 8자 이상, 엔트로피 3.0비트/글자 이상)이다. 휴리스틱이라 놓치거나 잘못 잡을 수 있다.
한 줄을 일부러 허용하려면 그 줄에 'envguard: allow'를 적는다.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

RULES = [
    ("GitHub 토큰", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}")),
    ("GitHub 세분화 토큰", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("AWS 액세스 키 ID", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("PEM 개인 키", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
]
ASSIGN = re.compile(r"""(?ix)\b([a-z0-9_.-]*(?:key|secret|token|password|passwd)[a-z0-9_.-]*)\s*[:=]\s*
                        (?:"([^"]*)"|'([^']*)'|([^\s#'"`,;)]+))""")  # 따옴표 없는 값은 공백·`·,·;·)에서 끝(마크다운·코드 안)
PLACEHOLDER = re.compile(r"""(?ix)^(?:|changeme|change_me|example|examples?_.*|your[_-].*|xxx+|\*+|<[^>]*>|\$\{[^}]*\}|\$[a-z_][a-z0-9_]*|
                             %[a-z_][a-z0-9_]*%|none|null|true|false|placeholder|dummy|test|todo|[.]{3})$""")
REFERENCE = re.compile(r"(?i)(os\.environ|os\.getenv|process\.env|getenv\(|environ\[|\$env:)")
ALLOW = "envguard: allow"
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
MAX_FILE = 1024 * 1024


class InputError(Exception):
    pass


def mask(value: str) -> str:
    return f"{value[:4]}…({len(value)}자)"


def entropy(s: str) -> float:
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values()) if s else 0.0


def find_secrets(text: str) -> list[tuple[int, str, str]]:
    """[(줄 번호, 규칙, 가린 값)]"""
    found = []
    for no, line in enumerate(text.splitlines(), 1):
        if ALLOW in line:
            continue
        hit = False
        for name, rx in RULES:
            for m in rx.finditer(line):
                found.append((no, name, mask(m.group(0))))
                hit = True
        if hit or REFERENCE.search(line):
            continue
        for m in ASSIGN.finditer(line):
            value = next(g for g in m.groups()[1:] if g is not None)
            if value.startswith("{"):  # 템플릿·f-문자열 자리({변수}) — 값이 아니라 참조
                continue
            if len(value) >= 8 and not PLACEHOLDER.match(value) and entropy(value) >= 3.0:
                found.append((no, f"비밀 같은 대입({m.group(1)})", mask(value)))
    return found


# --- Git ---------------------------------------------------------------------------------------
def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and p.returncode != 0:
        raise InputError(f"git {' '.join(args)} 실패: {p.stderr.decode('utf-8', 'replace').strip()}")
    return p


def staged(repo: Path) -> list[tuple[str, str]]:
    """커밋될 내용: 인덱스에 올라간 파일의 '올라간 판'(작업 트리가 아니라)."""
    names = git(repo, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").stdout.decode("utf-8").split("\0")
    out = []
    for name in filter(None, names):
        blob = git(repo, "show", f":{name}").stdout
        if b"\0" not in blob[:8000] and len(blob) <= MAX_FILE:
            out.append((name, blob.decode("utf-8", "replace")))
    return out


def history(repo: Path) -> list[tuple[str, str]]:
    """지난 커밋에서 더해진 줄들 — (커밋 앞 7자리:파일, 더해진 줄 모음)."""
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
    return [(k, "\n".join(v)) for k, v in chunks.items()]


def walk(paths: list[Path]) -> list[tuple[str, str]]:
    out = []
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
                data = f.read_bytes()
            except OSError:
                continue
            if len(data) <= MAX_FILE and b"\0" not in data[:8000]:
                out.append((str(f), data.decode("utf-8", "replace")))
    return out


# --- .env --------------------------------------------------------------------------------------
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
LINE = re.compile(r"""^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([^#]*?))\s*(?:#.*)?$""")


def parse_env(text: str, source: str = ".env") -> dict[str, str]:
    """KEY=VALUE · export KEY=VALUE · 따옴표 · # 주석. 변수 펼치기($VAR)는 하지 않는다. 잘못된 줄은 값 없이 줄 번호만 알린다."""
    env = {}
    for no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = LINE.match(line)
        if not m:
            raise InputError(f"{source} {no}번째 줄: KEY=VALUE 형식이 아님(값은 출력하지 않음)")
        key, dq, sq, bare = m.groups()
        if dq is not None:  # 큰따옴표 안에서는 \n \t \" \\ 만 풀어 쓴다
            env[key] = re.sub(r"\\(.)", lambda e: ESCAPES.get(e.group(1), "\\" + e.group(1)), dq)
        else:
            env[key] = sq if sq is not None else bare
    return env


def check_env(example: Path, envfile: Path, repo: Path | None) -> list[str]:
    want = parse_env(example.read_text(encoding="utf-8"), example.name)
    have = parse_env(envfile.read_text(encoding="utf-8"), envfile.name) if envfile.exists() else {}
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
    for no, rule, masked in find_secrets(example.read_text(encoding="utf-8")):
        problems.append(f"{example.name} {no}번째 줄에 실제 값으로 보이는 것({rule}, {masked}): 예시 파일은 커밋되므로 자리표시자만")
    if repo is not None:
        rel = os.path.relpath(envfile.resolve(), repo.resolve())
        if git(repo, "ls-files", "--error-unmatch", "--", rel, check=False).returncode == 0:
            problems.append(f"{rel}가 이미 Git에 추적되고 있음. .gitignore는 추적 중인 파일에 영향이 없음: "
                            f"git rm --cached {rel} 뒤 값을 바꿀(회전) 것")
        elif git(repo, "check-ignore", "-q", "--", rel, check=False).returncode != 0:
            problems.append(f"{rel}가 .gitignore에 없음: 실수로 커밋될 수 있음")
    return problems


def run_with_env(envfile: Path, command: list[str], only: list[str] | None) -> int:
    loaded = parse_env(envfile.read_text(encoding="utf-8"), envfile.name)
    if only is None:
        env = {**os.environ, **loaded}  # subprocess의 env는 통째로 바꾸므로, 현재 환경에 덧붙여 넘긴다
    else:
        # 꼭 필요한 시스템 변수 + 지정한 키만(최소 권한). Windows는 SystemRoot가 없으면 일부 프로그램이 못 뜬다
        base = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP")}
        missing = [k for k in only if k not in loaded]
        if missing:
            raise InputError(f"--only의 {', '.join(missing)}가 {envfile.name}에 없음")
        env = {**base, **{k: loaded[k] for k in only}}
    return subprocess.run(command, env=env).returncode


HOOK = """#!/bin/sh
# envguard pre-commit 훅: 커밋될 내용(인덱스)에 비밀이 있으면 커밋을 멈춘다. --no-verify로 건너뛸 수 있으니 서버 쪽 검사도 함께 쓸 것
exec "{python}" "{tool}" scan --staged --repo "$(git rev-parse --show-toplevel)"
"""


def install_hook(repo: Path) -> Path:
    hooks = Path(git(repo, "rev-parse", "--git-path", "hooks").stdout.decode().strip())
    hooks = hooks if hooks.is_absolute() else repo / hooks
    hooks.mkdir(parents=True, exist_ok=True)
    hook = hooks / "pre-commit"
    hook.write_text(HOOK.format(python=Path(sys.executable).as_posix(), tool=Path(__file__).resolve().as_posix()),
                    encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    return hook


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
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            if sum([bool(a.paths), a.staged, a.history]) != 1:
                raise InputError("파일·폴더, --staged, --history 중 하나만")
            items = staged(a.repo) if a.staged else history(a.repo) if a.history else walk(a.paths)
            hits = [(name, no, rule, masked) for name, text in items for no, rule, masked in find_secrets(text)]
            where = "커밋될 내용(인덱스)" if a.staged else "지난 커밋에서 더해진 줄" if a.history else "파일"
            for name, no, rule, masked in hits:
                print(f"  {name}:{no}  {rule}  {masked}")
            if hits:
                print(f"비밀로 보이는 것 {len(hits)}개({where}): 값을 지우고, 이미 커밋·공유됐다면 먼저 폐기·회전할 것")
                return 1
            print(f"비밀로 보이는 것 없음({where} {len(items)}개 검사)")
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
        hook = install_hook(a.repo)
        print(f"설치: {hook}")
        return 0
    except (InputError, OSError, UnicodeDecodeError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
