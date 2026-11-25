"""AI-002 실습 실행기: 검증 → 단위 테스트 → 임시 프로젝트에 설치(드라이런·적용·재실행) → 복사본 대조.

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장 (개인 경로는 ~ 와 <임시 프로젝트>로 바꿈)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(cmd: list[str], encoding: str = "utf-8") -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, encoding=encoding, errors="replace")
    return p.returncode, (p.stdout + p.stderr).rstrip()


def py(*args: str) -> tuple[int, str]:
    return run([sys.executable, "-X", "utf8", *args])


def ps(*args: str) -> tuple[int, str]:
    # Windows PowerShell 콘솔 출력은 OEM 코드 페이지(한국어 Windows는 cp949)로 나온다
    return run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "Install-Skills.ps1"), *args],
               encoding="oem" if sys.platform == "win32" else "utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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
    log(f"# AI-002 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")

    log("## 1. 라이브러리 검증 (--strict)")
    code, text = py("validate_skills.py", "skills", "--strict")
    log(f"$ python validate_skills.py skills --strict   (종료 코드 {code})\n{text}")
    expect(code == 0, "스킬 3개 모두 ERROR·WARN 없음")

    log("")
    log("## 2. 단위 테스트")
    code, text = py("-m", "unittest", "-v", "test_validate_skills")
    for l in text.splitlines():
        if l.endswith((" ok", " FAIL", " ERROR")) or l.startswith(("Ran ", "OK", "FAILED")):
            log(l)
    expect(code == 0, "단위 테스트 10개 통과")

    with tempfile.TemporaryDirectory(prefix="ai002-project-") as tmp:
        project = Path(tmp)
        mask = lambda s: s.replace(str(project), "<임시 프로젝트>")

        log("")
        log("## 3. 설치 드라이런")
        code, text = ps("-Project", str(project), "-Tool", "both")
        log(f"PS> .\\Install-Skills.ps1 -Project <임시 프로젝트> -Tool both   (종료 코드 {code})\n{mask(text)}")
        expect(code == 0 and "DRY RUN" in text and not (project / ".claude").exists() and not (project / ".agents").exists(),
               "드라이런은 아무 폴더도 만들지 않음")

        log("")
        log("## 4. 설치 적용")
        code, text = ps("-Project", str(project), "-Tool", "both", "-Apply")
        log(f"PS> .\\Install-Skills.ps1 -Project <임시 프로젝트> -Tool both -Apply   (종료 코드 {code})")
        log(mask("\n".join(l for l in text.splitlines() if l.startswith("APPLIED"))))
        same = True
        for skill in sorted(p.parent.name for p in (HERE / "skills").glob("*/SKILL.md")):
            for base in (".claude/skills", ".agents/skills"):
                dest = project / base / skill / "SKILL.md"
                ok = dest.is_file() and sha(dest) == sha(HERE / "skills" / skill / "SKILL.md")
                log(f"  {base}/{skill}/SKILL.md : {'일치' if ok else '없음/불일치'}")
                same = same and ok
        expect(same, "두 위치(.claude/skills, .agents/skills)에 6개 파일이 원본과 같은 해시로 복사됨")

        log("")
        log("## 5. 다시 적용 (덮어쓰기 방지)")
        code, text = ps("-Project", str(project), "-Tool", "both", "-Apply")
        log(f"PS> .\\Install-Skills.ps1 -Project <임시 프로젝트> -Tool both -Apply   (종료 코드 {code})\n{mask(text)}")
        expect("APPLIED: copied 0, skipped 6" in text, "이미 있는 스킬 6개는 skip-exists로 건너뜀")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8")
        print(f"저장: {dest.relative_to(HERE.parents[2]).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
