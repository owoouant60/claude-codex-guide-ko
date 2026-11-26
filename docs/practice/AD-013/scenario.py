"""AD-013 실습 시나리오: 임시 저장소에 worktree 3개를 만들고 병렬 작업을 흉내 낸다 (MIT — docs/practice/LICENSE).

    python scenario.py <빈 출력 폴더>

사용자 Git 설정의 영향을 받지 않도록 전역·시스템 설정을 끄고(GIT_CONFIG_GLOBAL을 빈 파일로, GIT_CONFIG_NOSYSTEM=1),
작성자 이름·메일은 가상의 값으로 정한다. 만드는 것:
  main/    기준 저장소(main 브랜치): app.py, README.md
  wt-a/    task-a: app.py의 할인율 줄을 0.10 -> 0.15로
  wt-b/    task-b: 같은 줄을 0.10 -> 0.20으로(task-a와 충돌)
  wt-c/    task-c: README.md만 고침
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

APP = "def price(amount):\n    discount = 0.10\n    return amount * (1 - discount)\n"
README = "# 가게 계산기\n\n가상의 예제입니다.\n"


def isolate_git(folder: Path) -> None:
    """이 프로세스와 자식 프로세스의 git이 사용자 설정을 읽지 않게 한다."""
    empty = folder / "empty.gitconfig"
    empty.write_bytes(b"")
    os.environ.update({
        "GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "실습 작성자", "GIT_AUTHOR_EMAIL": "author@example.invalid",
        "GIT_COMMITTER_NAME": "실습 작성자", "GIT_COMMITTER_EMAIL": "author@example.invalid",
    })


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def write(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def add_cleanup_cases(paths: dict[str, Path], out: Path) -> dict[str, Path]:
    """지우기 전 점검용: wt-c에 무시된 파일, detached worktree wt-d에 브랜치 없는 커밋, wt-a 잠금."""
    main = paths["main"]
    write(paths["wt-c"] / ".env", "API_KEY=실습용-가짜-값\n")
    write(paths["wt-c"] / "local.db", "가상의 로컬 데이터\n")
    wd = out / "wt-d"
    git(main, "worktree", "add", "--detach", str(wd))
    write(wd / "note.txt", "detached HEAD에서 한 작업\n")
    git(wd, "add", "note.txt")
    git(wd, "commit", "-m", "detached 작업")
    git(main, "worktree", "lock", "--reason", "claude -p 실행 중(흉내)", str(paths["wt-a"]))
    paths["wt-d"] = wd
    return paths


def build(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    isolate_git(out)
    main = out / "main"
    main.mkdir()
    git(main, "init", "-b", "main")
    git(main, "config", "core.autocrlf", "false")  # Windows 줄끝 변환 경고·차이를 없앰(IN-002 참고)
    write(main / "app.py", APP)
    write(main / "README.md", README)
    write(main / ".gitignore", ".env\n*.db\n")  # 로컬 비밀·데이터는 커밋하지 않음
    git(main, "add", ".")
    git(main, "commit", "-m", "처음 버전")
    paths = {"main": main}
    for name, edit in [("a", lambda p: write(p / "app.py", APP.replace("0.10", "0.15"))),
                       ("b", lambda p: write(p / "app.py", APP.replace("0.10", "0.20"))),
                       ("c", lambda p: write(p / "README.md", README + "\n사용법을 더했습니다.\n"))]:
        wt = out / f"wt-{name}"
        git(main, "worktree", "add", "-b", f"task-{name}", str(wt))
        edit(wt)
        git(wt, "commit", "-am", f"task-{name} 작업")
        paths[f"wt-{name}"] = wt
    return paths


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    for k, v in build(Path(sys.argv[1])).items():
        print(f"{k}: {v}")
