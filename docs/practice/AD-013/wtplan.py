r"""병렬 작업 브랜치 병합 사전 점검 (가이드 AD-013 실습 자료, MIT — docs/practice/LICENSE).

여러 worktree에서 동시에 진행한 브랜치들을 기준 브랜치에 합치기 전에, 어느 브랜치가 기준과·서로 충돌하는지,
어떤 파일을 함께 고쳤는지 미리 보여 준다. 작업 트리·인덱스·브랜치는 바꾸지 않는다.

    python wtplan.py [--repo .] [--base main] <브랜치> [<브랜치> ...]

설계 근거 (2026-11-26 확인):
- git merge-tree --write-tree: 새 커밋을 만들지 않고 작업 트리·인덱스를 읽거나 쓰지 않으며, 충돌이 있으면 종료 코드 1
  (git-merge-tree 문서). 출력 첫 줄은 트리 OID, 이어서 '<mode> <object> <stage> <filename>' 형식의 충돌 파일 정보.
- git worktree: 다른 worktree가 이미 체크아웃한 브랜치는 기본적으로 다시 체크아웃할 수 없다. refs/로 시작하는 참조는
  모든 worktree가 공유한다(git-worktree 문서 REFS) -> 브랜치·stash도 공유된다.

종료 코드: 0 충돌 예상 없음, 1 충돌 예상 있음, 2 입력 오류(저장소 아님, 없는 브랜치, merge-tree --write-tree 미지원), 3 실행 오류.
"""
from __future__ import annotations

import argparse
import itertools
import subprocess
import sys
from pathlib import Path

EXIT_OK, EXIT_CONFLICT, EXIT_INPUT, EXIT_RUN = 0, 1, 2, 3


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def git(repo: Path, *args: str, ok=(0,)) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode not in ok:
        raise InputError(f"git {' '.join(args)} 실패(종료 코드 {p.returncode}): {(p.stderr or p.stdout).strip()}")
    return p


def merge_conflicts(repo: Path, a: str, b: str) -> list[str]:
    """a와 b를 합치면 충돌하는 파일 목록(없으면 빈 목록). 작업 트리·인덱스는 건드리지 않는다."""
    p = git(repo, "merge-tree", "--write-tree", "--name-only", a, b, ok=(0, 1))
    if p.returncode == 0:
        return []
    lines = p.stdout.splitlines()[1:]  # 첫 줄은 트리 OID
    files = []
    for line in lines:
        if not line.strip():
            break  # 빈 줄 뒤는 안내 문구
        files.append(line.strip())
    return sorted(set(files))


def changed_files(repo: Path, base: str, branch: str) -> set[str]:
    return set(filter(None, git(repo, "diff", "--name-only", f"{base}...{branch}").stdout.splitlines()))


def checked_out(repo: Path) -> dict[str, str]:
    """브랜치 -> 그 브랜치를 체크아웃한 worktree 경로."""
    out, path = {}, None
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.startswith("branch refs/heads/"):
            out[line[len("branch refs/heads/"):]] = path
    return out


def plan(repo: Path, base: str, branches: list[str]) -> int:
    git(repo, "rev-parse", "--git-dir")
    for name in [base, *branches]:
        if git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}", ok=(0, 1)).returncode:
            raise InputError(f"브랜치가 없습니다: {name}")
    if len(set(branches)) != len(branches) or base in branches:
        raise InputError("브랜치는 서로 달라야 하고 기준 브랜치와도 달라야 합니다.")
    help_ = git(repo, "merge-tree", "-h", ok=(0, 1, 129))
    if "--write-tree" not in (help_.stdout + help_.stderr):
        raise InputError("이 Git은 merge-tree --write-tree를 지원하지 않습니다(새 Git 필요).")
    where = checked_out(repo)
    files = {b: changed_files(repo, base, b) for b in branches}
    conflict = False
    print(f"기준 {base} · 점검할 브랜치 {len(branches)}개 (작업 트리·인덱스·브랜치는 바꾸지 않음)")
    print("브랜치별(기준과 합치면)")
    for b in branches:
        c = merge_conflicts(repo, base, b)
        conflict |= bool(c)
        loc = f" · worktree {where[b]}" if b in where else ""
        print(f"  {b}: 바꾼 파일 {len(files[b])}개{loc} -> " + (f"충돌 {', '.join(c)}" if c else "충돌 없음"))
    print("둘씩(둘 다 합치면)")
    for a, b in itertools.combinations(branches, 2):
        both = sorted(files[a] & files[b])
        c = merge_conflicts(repo, a, b)
        conflict |= bool(c)
        tag = f"충돌 {', '.join(c)}" if c else ("같은 파일을 고쳤지만 자동 병합 가능" if both else "겹치는 파일 없음")
        print(f"  {a} + {b}: 함께 고친 파일 {', '.join(both) or '없음'} -> {tag}")
    if conflict:
        print("결과: 충돌 예상 있음 -> 충돌하는 브랜치는 하나씩 합치고, 다음 브랜치는 새 기준 위에서 다시 점검하세요(종료 코드 1).")
        return EXIT_CONFLICT
    print("결과: 충돌 예상 없음")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="병렬 작업 브랜치 병합 사전 점검 (git merge-tree --write-tree)")
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--base", default="main")
    ap.add_argument("branches", nargs="+")
    a = ap.parse_args(argv)
    try:
        if not a.repo.is_dir():
            raise InputError(f"폴더가 없습니다: {a.repo}")
        return plan(a.repo, a.base, a.branches)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, subprocess.SubprocessError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
