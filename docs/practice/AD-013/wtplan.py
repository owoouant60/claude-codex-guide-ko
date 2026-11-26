r"""병렬 작업 브랜치 병합 사전 점검 (가이드 AD-013 실습 자료, MIT — docs/practice/LICENSE).

여러 worktree에서 동시에 진행한 브랜치들을 기준 브랜치에 합치기 전에, 어느 브랜치가 기준과·서로 충돌하는지,
어떤 파일을 함께 고쳤는지 미리 보여 준다. 작업 트리·인덱스·브랜치는 바꾸지 않는다.

    python wtplan.py [--repo .] [--base main] <브랜치> [<브랜치> ...]
    python wtplan.py [--repo .] --cleanup      # worktree를 지우기 전 점검(아무것도 지우지 않음)

--cleanup이 알려 주는 것(이 PC의 Git 2.56.0에서 확인한 동작):
- git이 무시하는 파일(.env·로컬 DB 등): git status에는 안 보이지만 git worktree remove가 --force 없이도 함께 지운다.
- detached HEAD에서 만든, 어느 브랜치에도 없는 커밋: remove 뒤에는 기준 저장소의 참조·reflog 어디에서도 닿지 않는다
  (git fsck --lost-found로만 찾을 수 있고, gc가 유예 기간(기본 2주) 뒤 지울 수 있음).
- 잠긴 worktree: remove --force도 거부한다. 잠근 까닭을 확인한 뒤 git worktree unlock.
- 저장 안 한 변경(고친 파일·추적 안 하는 파일): remove가 거부한다(--force면 지움).

설계 근거 (2026-11-26 확인):
- git merge-tree --write-tree: 새 커밋을 만들지 않고 작업 트리·인덱스를 읽거나 쓰지 않으며, 충돌이 있으면 종료 코드 1
  (git-merge-tree 문서). 출력 첫 줄은 트리 OID, 이어서 '<mode> <object> <stage> <filename>' 형식의 충돌 파일 정보.
- git worktree: 다른 worktree가 이미 체크아웃한 브랜치는 기본적으로 다시 체크아웃할 수 없다. refs/로 시작하는 참조는
  모든 worktree가 공유한다(git-worktree 문서 REFS) -> 브랜치·stash도 공유된다.

종료 코드: 0 충돌 예상 없음(--cleanup: 주의할 worktree 없음), 1 충돌 예상 있음(--cleanup: 주의할 worktree 있음), 2 입력 오류(저장소 아님, 없는 브랜치, merge-tree --write-tree 미지원), 3 실행 오류.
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


def worktrees(repo: Path) -> list[dict]:
    items, cur = [], None
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            cur = {"path": line[len("worktree "):], "branch": None, "detached": False, "locked": False}
            items.append(cur)
        elif cur is not None and line.startswith("branch refs/heads/"):
            cur["branch"] = line[len("branch refs/heads/"):]
        elif cur is not None and line == "detached":
            cur["detached"] = True
        elif cur is not None and (line == "locked" or line.startswith("locked ")):
            cur["locked"] = True
    return items


def cleanup(repo: Path) -> int:
    """worktree를 지우기 전에 잃을 수 있는 것을 보여 준다. 아무것도 지우거나 바꾸지 않는다."""
    git(repo, "rev-parse", "--git-dir")
    items = worktrees(repo)[1:]  # 첫 항목은 기준 저장소
    print(f"정리 전 점검 (worktree {len(items)}개, 기준 저장소 제외 · 아무것도 지우지 않음)")
    risky = 0
    for w in items:
        path = Path(w["path"])
        label = f"[{w['branch']}]" if w["branch"] else "[detached]"
        notes = []
        if not path.exists():
            notes.append("폴더가 없음 - git worktree prune으로 기록 정리")
        else:
            lines = git(path, "status", "--ignored", "--porcelain").stdout.splitlines()
            ignored = [ln[3:] for ln in lines if ln.startswith("!! ")]
            dirty = [ln for ln in lines if not ln.startswith("!! ")]
            if dirty:
                notes.append(f"저장 안 한 변경 {len(dirty)}개 - remove가 거부함(--force면 지움)")
            if ignored:
                notes.append(f"git이 무시하는 파일 {len(ignored)}개({', '.join(ignored[:5])}) - remove가 경고 없이 함께 지움, 필요하면 먼저 옮기세요")
            if w["detached"]:
                lost = git(path, "log", "--oneline", "HEAD", "--not", "--branches").stdout.splitlines()
                if lost:
                    notes.append(f"브랜치에 없는 커밋 {len(lost)}개({lost[0]}) - 먼저 git -C <경로> branch <이름>으로 남기세요")
        if w["locked"]:
            notes.append("잠김 - 잠근 까닭(다른 세션 실행 중 등)을 확인한 뒤 git worktree unlock")
        risky += bool(notes)
        print(f"  {w['path']} {label} -> " + (" / ".join(notes) if notes else "지워도 잃을 것 없음"))
    if risky:
        print(f"결과: 주의할 worktree {risky}곳 (종료 코드 1)")
        return EXIT_CONFLICT
    print("결과: 주의할 worktree 없음")
    return EXIT_OK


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
    ap.add_argument("--cleanup", action="store_true", help="worktree를 지우기 전 점검")
    ap.add_argument("branches", nargs="*")
    a = ap.parse_args(argv)
    try:
        if not a.repo.is_dir():
            raise InputError(f"폴더가 없습니다: {a.repo}")
        if a.cleanup:
            return cleanup(a.repo)
        if not a.branches:
            raise InputError("점검할 브랜치를 하나 이상 주세요(또는 --cleanup).")
        return plan(a.repo, a.base, a.branches)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, subprocess.SubprocessError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
