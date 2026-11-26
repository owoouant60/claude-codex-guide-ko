"""SW-015 실습용 가상 저장소 만들기: 버그가 어느 커밋에서 들어왔는지 모르는 상황 (MIT — docs/practice/LICENSE).

    python history.py <빈 출력 폴더>

money.py(정산 금액 나누기)에 커밋 10개를 쌓는다. 그중 하나는 문법 오류로 시험할 수 없는 'WIP' 커밋이고,
하나는 "단순화"라는 이름으로 버그를 넣는다(합계가 total과 달라짐). 사용자 Git 설정의 영향을 받지 않게 전역·시스템 설정을 끄고
가상의 작성자를 쓴다. 모든 내용은 만들어 낸 것이다.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

CORRECT = '''def split_amount(total: int, n: int) -> list[int]:
    """total원을 n명이 나눈다. 나머지는 앞사람부터 1원씩 더한다."""
    base, rest = divmod(total, n)
    return [base + (1 if i < rest else 0) for i in range(n)]
'''
FORMAT = '''

def format_won(amount: int) -> str:
    return f"{amount:,}원"
'''
VALIDATE = '''def split_amount(total: int, n: int) -> list[int]:
    """total원을 n명이 나눈다. 나머지는 앞사람부터 1원씩 더한다."""
    if n < 1 or total < 0:
        raise ValueError("n은 1 이상, total은 0 이상이어야 합니다")
    base, rest = divmod(total, n)
    return [base + (1 if i < rest else 0) for i in range(n)]
'''
BUGGY = '''def split_amount(total: int, n: int) -> list[int]:
    """total원을 n명이 나눈다(단순화: 한 사람 몫을 반올림해 모두 같게)."""
    if n < 1 or total < 0:
        raise ValueError("n은 1 이상, total은 0 이상이어야 합니다")
    share = round(total / n)
    return [share] * n
'''
SUMMARY = '''

def summary(total: int, n: int) -> str:
    parts = split_amount(total, n)
    return f"{format_won(total)}을 {n}명이: " + ", ".join(format_won(p) for p in parts)
'''

STEPS = [
    ("나누기 함수 추가", {"money.py": CORRECT}),
    ("금액 표시 함수 추가", {"money.py": CORRECT + FORMAT}),
    ("README 추가", {"README.md": "# 정산 도우미(가상 예제)\n"}),
    ("WIP: 입력 검사 작성 중", {"money.py": CORRECT.replace("divmod(total, n)", "divmod(total, n") + FORMAT}),
    ("WIP 문법 오류 고침", {"money.py": CORRECT + FORMAT}),
    ("입력 검사 추가", {"money.py": VALIDATE + FORMAT}),
    ("나누기 단순화", {"money.py": BUGGY + FORMAT}),
    ("요약 문장 함수 추가", {"money.py": BUGGY + FORMAT + SUMMARY}),
    ("README에 사용법", {"README.md": "# 정산 도우미(가상 예제)\n\n`summary(10000, 3)`\n"}),
    ("표시 형식 다듬기", {"money.py": BUGGY + FORMAT.replace('f"{amount:,}원"', 'f"{amount:,} 원"') + SUMMARY}),
]


def isolate_git(folder: Path) -> None:
    empty = folder / "empty.gitconfig"
    empty.write_bytes(b"")
    os.environ.update({
        "GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_AUTHOR_NAME": "실습 작성자", "GIT_AUTHOR_EMAIL": "author@example.invalid",
        "GIT_COMMITTER_NAME": "실습 작성자", "GIT_COMMITTER_EMAIL": "author@example.invalid",
    })


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def build(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    isolate_git(out)
    repo = out / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "core.autocrlf", "false")
    commits = []
    for msg, files in STEPS:
        for name, text in files.items():
            (repo / name).write_bytes(text.encode("utf-8"))
        git(repo, "add", ".")
        git(repo, "commit", "-m", msg)
        commits.append((git(repo, "rev-parse", "HEAD").stdout.strip(), msg))
    git(repo, "tag", "v1.0", commits[2][0])  # 사용자가 '이때는 됐다'고 기억하는 판
    return {"repo": repo, "commits": commits, "correct": CORRECT}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    info = build(Path(sys.argv[1]))
    for sha, msg in info["commits"]:
        print(sha[:7], msg)
