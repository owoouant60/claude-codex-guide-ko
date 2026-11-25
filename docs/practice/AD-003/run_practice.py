"""AD-003 실습 실행기: 예시 프로젝트를 임시 폴더에 만들고 check_instructions.py로 점검한다.

    python run_practice.py            # 결과를 화면에 출력
    python run_practice.py --save     # evidence/run-<날짜>.txt 로도 저장(개인 경로는 ~ 로 바꿔 기록)

임시 폴더만 만들고 지운다. 저장소 파일은 읽기만 한다.
"""
from __future__ import annotations

import datetime as dt
import io
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "templates"
CHECKER = HERE / "check_instructions.py"
REPO_ROOT = HERE.parents[2]  # docs/practice/AD-003 -> 저장소 루트

out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def run_checker(root: Path) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", str(CHECKER), "--root", str(root)],
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def expect(cond: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if cond else '불일치'}")
    if not cond:
        failures.append(label)


def build_good(project: Path) -> None:
    (project / ".claude" / "rules").mkdir(parents=True)
    (project / "docs").mkdir()
    shutil.copy(TEMPLATES / "AGENTS.sample.md", project / "AGENTS.md")
    shutil.copy(TEMPLATES / "CLAUDE.sample.md", project / "CLAUDE.md")
    shutil.copy(TEMPLATES / "rules-api.sample.md", project / ".claude" / "rules" / "api.md")
    shutil.copy(TEMPLATES / "api-conventions.sample.md", project / "docs" / "api-conventions.md")
    (project / ".gitignore").write_text("CLAUDE.local.md\n.env\n", encoding="utf-8")


def build_broken(project: Path) -> None:
    build_good(project)
    fake_key = "sk-" + "proj-" + "A1b2C3d4" * 5  # 실행 중에만 만드는 가짜 키(파일로 저장하지 않음)
    filler = "\n".join(f"- 규칙 {i}: 코드를 적절히 정리한다." for i in range(1, 231))
    (project / "CLAUDE.md").write_text(
        "# 지침\n상세 내용은 @docs/missing.md 참고\n"
        f"테스트용 키: {fake_key}\n" + filler + "\n",
        encoding="utf-8",
    )
    (project / ".claude" / "rules" / "api.md").write_text(
        "---\ndescription: API 규칙\npaths:\n  - \"src/api/**/*.ts\"\n---\n- 입력값을 검증한다.\n", encoding="utf-8")


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    log(f"# AD-003 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")

    with tempfile.TemporaryDirectory(prefix="ad003-") as tmp:
        tmp_path = Path(tmp)

        log("## 사례 A: 권장 구조(AGENTS.md 공유 + CLAUDE.md에서 @AGENTS.md 가져오기 + 경로 규칙)")
        a = tmp_path / "good"
        a.mkdir()
        build_good(a)
        code, text = run_checker(a)
        log(f"$ python check_instructions.py --root <임시>/good   (종료 코드 {code})")
        log(text.rstrip())
        expect(code == 0, "종료 코드 0 (ERROR 없음)")
        expect("[WARN]" not in text, "WARN 없음")

        log("")
        log("## 사례 B: 일부러 망가뜨린 구조(233줄·없는 파일 가져오기·가짜 키·모호한 표현·규칙 필드 오류)")
        b = tmp_path / "broken"
        b.mkdir()
        build_broken(b)
        code, text = run_checker(b)
        log(f"$ python check_instructions.py --root <임시>/broken   (종료 코드 {code})")
        # 출력에서 같은 INFO가 230번 반복되므로 첫 3개만 기록
        lines = text.rstrip().splitlines()
        vague = [l for l in lines if "휴리스틱" in l]
        others = [l for l in lines if "휴리스틱" not in l]
        for l in others:
            log(l)
        log(f"(휴리스틱 INFO {len(vague)}건 중 처음 3건)")
        for l in vague[:3]:
            log(l)
        expect(code == 1, "종료 코드 1 (ERROR 있음)")
        expect("가져올 파일이 없습니다: @docs/missing.md" in text, "없는 가져오기 파일을 ERROR로 표시")
        expect("비밀정보로 보이는 값" in text, "가짜 키를 ERROR로 표시")
        expect("[WARN] CLAUDE.md 233줄" in text, "200줄 이상(233줄)을 WARN으로 표시")
        expect("'description' 필드는 Claude Code가 읽지 않습니다" in text, "규칙 파일의 paths 외 필드를 WARN으로 표시")
        expect("@AGENTS.md를 넣으세요" in text, "AGENTS.md 미가져오기를 WARN으로 표시")

    log("")
    log("## 사례 C: 이 저장소의 실제 CLAUDE.md·AGENTS.md (읽기만 함)")
    code, text = run_checker(REPO_ROOT)
    log(f"$ python check_instructions.py --root <저장소 루트>   (종료 코드 {code})")
    log(text.rstrip())

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + ', '.join(failures)}")

    if save:
        text = out.getvalue().replace(str(Path.home()), "~")
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        print(f"저장: {dest.relative_to(REPO_ROOT).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
