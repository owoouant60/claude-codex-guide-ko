"""PDF 구조 간이 점검기 (가이드 CR-003 실습 자료, 표준 라이브러리만 사용).

    python check_pdf.py report.pdf

PDF 내부를 바이트 수준에서 훑어 보는 간이 점검이다. 압축된 객체 스트림 안의 정보는 보지 못할 수 있으며,
그 경우 '측정 불가'로 표시한다. 글자가 제대로 보이는지는 PDF 뷰어로 사람이 확인해야 한다.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def inspect(pdf: Path) -> dict:
    data = pdf.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page(?![A-Za-z])", data))
    fonts = sorted({m.decode("latin-1") for m in re.findall(rb"/BaseFont\s*/([A-Za-z0-9+_.,-]+)", data)})
    return {
        "header": data[:8].decode("latin-1", "replace"),
        "eof": data.rstrip().endswith(b"%%EOF"),
        "bytes": len(data),
        "pages": pages,
        "fonts": fonts,
        "has_javascript": b"/JavaScript" in data or b"/JS" in data,
    }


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
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 1:
        print("사용법: python check_pdf.py <파일.pdf>")
        return 2
    info = inspect(Path(argv[0]))
    print(f"헤더: {info['header']!r} · 끝 표시(%%EOF): {info['eof']} · 크기: {info['bytes']:,} bytes")
    print(f"페이지(/Type /Page 개수): {info['pages'] if info['pages'] else '측정 불가'}")
    print(f"글꼴(/BaseFont): {', '.join(info['fonts']) if info['fonts'] else '측정 불가'}")
    print(f"자바스크립트 동작 포함: {info['has_javascript']}")
    ok = info["header"].startswith("%PDF-") and info["eof"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
