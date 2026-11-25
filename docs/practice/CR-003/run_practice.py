"""CR-003 실습 실행기: report.md → HTML → PDF 변환 후 HTML·PDF 기대값을 검사한다.

    python run_practice.py          # 임시 폴더에 생성하고 검사
    python run_practice.py --save   # evidence/ 에 report.html·report.pdf·run-<날짜>.txt 저장
"""
from __future__ import annotations

import datetime as dt
import io
import platform
import re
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


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout + p.stderr).rstrip()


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
    target_dir = HERE / "evidence" if save else Path(tempfile.mkdtemp(prefix="cr003-out-"))
    target_dir.mkdir(exist_ok=True)
    pdf = target_dir / "report.pdf"
    html_file = target_dir / "report.html"
    import mistune  # 버전 기록용
    log(f"# CR-003 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · mistune {mistune.__version__}")
    log("")

    log("## 1. 변환")
    code, text = run(["build_pdf.py", "report.md", "--out", str(pdf)])
    log(f"$ python build_pdf.py report.md --out <evidence>/report.pdf   (종료 코드 {code})\n{text}")
    expect(code == 0 and pdf.exists(), "PDF 생성")

    log("")
    log("## 2. 중간 HTML 검사")
    h = html_file.read_text(encoding="utf-8")
    md = (HERE / "report.md").read_text(encoding="utf-8")
    md_headings = len(re.findall(r"^#{1,6}\s", re.sub(r"```.*?```", "", md, flags=re.S), flags=re.M))
    html_headings = len(re.findall(r"<h[1-6][ >]", h))
    log(f"마크다운 제목 {md_headings}개 · HTML 제목 {html_headings}개 · 표 {h.count('<table')}개 · 취소선 {h.count('<del>')}개 · 구분선 {h.count('<hr')}개")
    expect(md_headings == html_headings, "제목 수가 같음")
    expect(h.count("<table") == 1 and h.count("<del>") == 1, "표·취소선 플러그인 동작")
    expect("&lt;script&gt;" in h and "<script" not in h, "원시 <script>가 글자로 이스케이프됨(실행 코드 없음)")
    expect('<html lang="ko">' in h, "문서 언어 ko")

    log("")
    log("## 3. PDF 검사")
    code, text = run(["check_pdf.py", str(pdf)])
    log(f"$ python check_pdf.py <evidence>/report.pdf   (종료 코드 {code})\n{text}")
    expect(code == 0, "PDF 헤더(%PDF-)와 끝 표시(%%EOF)")
    expect("페이지(/Type /Page 개수): 2" in text, "구분선(---)에서 페이지가 나뉘어 2페이지")
    expect("MalgunGothic" in text, "본문 글꼴(맑은 고딕)이 PDF에 포함됨")
    expect("Consolas" in text, "코드 블록 글꼴(Consolas)이 PDF에 포함됨")
    expect("자바스크립트 동작 포함: False" in text, "PDF에 자바스크립트 동작 없음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8")
        print(f"저장: {dest.relative_to(HERE.parents[2]).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
