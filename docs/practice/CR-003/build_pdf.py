"""마크다운 → HTML → PDF 변환기 (가이드 CR-003 실습 자료).

    python build_pdf.py report.md                 # report.html, report.pdf 생성
    python build_pdf.py report.md --css print.css --out out\\report.pdf

필요: Python 3, mistune 3 (pip 패키지, BSD-3-Clause), Microsoft Edge 또는 Google Chrome.

1) mistune.create_markdown(): 공식 문서상 '원시 HTML을 이스케이프하고 안전하지 않은 URL 스킴을 거부'하는 기본 설정.
   (mistune.html()은 HTML을 이스케이프하지 않으므로 믿을 수 있는 문서에만 쓰라고 문서에 적혀 있다)
2) CSS를 HTML 안에 넣어 파일 하나로 만든다(file:// 로 열어도 스타일이 적용되게).
3) 브라우저 헤드리스 모드의 --print-to-pdf 로 인쇄한다. --no-pdf-header-footer 로 날짜·URL 머리글/바닥글을 뺀다.
   임시 사용자 데이터 폴더를 써서 평소 브라우저 프로필을 건드리지 않는다.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import mistune

BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]

TEMPLATE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
{css}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def md_to_html(md_text: str, css: str) -> str:
    markdown = mistune.create_markdown(plugins=["table", "strikethrough"])  # 기본: 원시 HTML 이스케이프
    body = markdown(md_text)
    m = re.search(r"^#\s+(.+)$", md_text, flags=re.M)
    title = html.escape(m.group(1).strip()) if m else "보고서"
    return TEMPLATE.format(title=title, css=css, body=body)


def print_pdf_once(html_path: Path, pdf_path: Path, browser: Path, limit_s: int) -> str:
    """한 번 인쇄를 시도하고 결과를 문자열로 돌려준다('ok', 'timeout', 'exit N, PDF 없음')."""
    if pdf_path.exists():
        pdf_path.unlink()
    with tempfile.TemporaryDirectory(prefix="cr003-profile-", ignore_cleanup_errors=True) as profile:
        cmd = [str(browser), "--headless", "--disable-gpu", "--no-first-run", "--timeout=10000",
               f"--user-data-dir={profile}", "--no-pdf-header-footer",
               f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit_s)
        except subprocess.TimeoutExpired:
            # 이 PC에서 헤드리스 브라우저가 가끔 끝나지 않는 일이 있었다. PDF가 이미 써졌으면 성공으로 본다.
            return "ok(시간 초과였지만 PDF 생성됨)" if pdf_path.exists() and pdf_path.stat().st_size > 0 else "timeout"
    if pdf_path.exists() and pdf_path.stat().st_size > 0:
        return "ok"
    return f"exit {p.returncode}, PDF 없음"


def print_pdf(html_path: Path, pdf_path: Path, attempts: int = 2, limit_s: int = 60) -> tuple[Path | None, list[str]]:
    """Edge → Chrome 순으로, 브라우저마다 최대 attempts번 시도한다."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    log: list[str] = []
    for browser in [b for b in BROWSERS if b.exists()]:
        for i in range(1, attempts + 1):
            result = print_pdf_once(html_path, pdf_path, browser, limit_s)
            log.append(f"{browser.name} 시도 {i}: {result}")
            if result.startswith("ok"):
                return browser, log
    if not log:
        log.append("Edge 또는 Chrome을 찾지 못했습니다. BROWSERS 경로를 고치세요.")
    return None, log


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="Markdown → PDF")
    ap.add_argument("markdown", type=Path)
    ap.add_argument("--css", type=Path, default=Path(__file__).with_name("print.css"))
    ap.add_argument("--out", type=Path, help="PDF 경로 (기본: 마크다운과 같은 이름 .pdf)")
    a = ap.parse_args(argv)

    pdf_path = (a.out or a.markdown.with_suffix(".pdf")).resolve()
    html_path = pdf_path.with_suffix(".html")
    html_path.write_text(md_to_html(a.markdown.read_text(encoding="utf-8"), a.css.read_text(encoding="utf-8")), encoding="utf-8")
    browser, attempts = print_pdf(html_path, pdf_path)
    ok = browser is not None
    print(f"HTML: {html_path.name} ({html_path.stat().st_size:,} bytes)")
    for line in attempts:
        print(f"인쇄: {line}")
    print(f"PDF : {pdf_path.name} ({pdf_path.stat().st_size:,} bytes)" if ok else "PDF 생성 실패")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
