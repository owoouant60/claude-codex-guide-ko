"""정적 포트폴리오 사이트 점검기 (가이드 SW-001 실습 자료, Python 표준 라이브러리만 사용).

    python check_site.py site            # site/*.html 점검
    python check_site.py site --strict   # WARN도 실패로

ERROR: 페이지 기본 요건이 빠짐(문서 언어, 제목, 뷰포트, h1, 이미지 대체 텍스트, 깨진 내부 링크, 중복 id 등)
WARN : 고치는 것이 좋은 항목(제목 단계 건너뜀, 새 창 링크의 rel, 다크 모드·포커스 스타일 부재 등)
근거: MDN lang 전역 속성·viewport 메타 문서(2026-11-25 확인). 스타일 관련 항목은 이 실습의 휴리스틱이다.
종료 코드: ERROR가 있으면 1 (--strict 이면 WARN도 1).
"""
from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.charset = False
        self.viewport = None
        self.title = ""
        self._in_title = False
        self.headings: list[int] = []
        self.ids: list[str] = []
        self.links: list[dict] = []
        self.imgs: list[dict] = []
        self.svgs: list[dict] = []
        self.stylesheets: list[str] = []
        self._a_stack: list[dict] = []
        self._svg: dict | None = None
        self._in_svg_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "meta":
            if "charset" in a:
                self.charset = True
            if a.get("name") == "viewport":
                self.viewport = a.get("content", "")
        elif tag == "title" and self._svg is None:
            self._in_title = True
        elif tag == "title" and self._svg is not None:
            self._in_svg_title = True
        elif re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        elif tag == "a":
            link = {"href": a.get("href"), "target": a.get("target"), "rel": a.get("rel", ""), "label": a.get("aria-label", ""), "text": ""}
            self.links.append(link)
            self._a_stack.append(link)
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "svg":
            self._svg = {"role": a.get("role"), "label": a.get("aria-label") or a.get("aria-labelledby"), "title": ""}
            self.svgs.append(self._svg)
        elif tag == "link" and "stylesheet" in a.get("rel", "").split():
            self.stylesheets.append(a.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            self._in_svg_title = False
        elif tag == "a" and self._a_stack:
            self._a_stack.pop()
        elif tag == "svg":
            self._svg = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_svg_title and self._svg is not None:
            self._svg["title"] += data
        for link in self._a_stack:
            link["text"] += data


def check_page(page: Path) -> list[tuple[str, str]]:
    p = PageParser()
    p.feed(page.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    err = lambda m: out.append(("ERROR", m))
    warn = lambda m: out.append(("WARN", m))

    if not p.lang:
        err("<html lang> 이 없습니다(문서 언어를 알 수 없음).")
    if not p.charset:
        err("<meta charset> 이 없습니다.")
    if not p.viewport or "width=device-width" not in p.viewport:
        err("<meta name=viewport content='width=device-width, ...'> 가 없습니다(모바일에서 축소 표시됨).")
    if not p.title.strip():
        err("<title> 이 비어 있습니다.")
    h1 = p.headings.count(1)
    if h1 != 1:
        err(f"<h1> 이 {h1}개입니다(1개 권장).")
    for prev, cur in zip(p.headings, p.headings[1:]):
        if cur > prev + 1:
            warn(f"제목 단계 건너뜀: h{prev} 다음 h{cur}")
    dup = sorted({i for i in p.ids if p.ids.count(i) > 1})
    if dup:
        err(f"중복 id: {', '.join(dup)}")
    for img in p.imgs:
        if "alt" not in img:
            err(f"<img src={img.get('src')!r}> 에 alt가 없습니다.")
    for svg in p.svgs:
        if svg["role"] == "img" and not (svg["label"] or svg["title"].strip()):
            err("role=img 인 <svg>에 이름(aria-label/aria-labelledby/<title>)이 없습니다.")
    ids = set(p.ids)
    for link in p.links:
        href = link["href"]
        if not (link["text"].strip() or link["label"]):
            err(f"텍스트도 aria-label도 없는 링크: {href!r}")
        if not href:
            continue
        if href.startswith("#"):
            if href != "#" and href[1:] not in ids:
                err(f"내부 링크 대상 id 없음: {href}")
        else:
            u = urlparse(href)
            if not u.scheme and not href.startswith("//"):
                if not (page.parent / u.path).exists():
                    err(f"로컬 파일 없음: {href}")
            if link["target"] == "_blank" and "noopener" not in link["rel"]:
                warn(f"새 창 링크에 rel=noopener 없음: {href}")
    for css in p.stylesheets:
        css_path = page.parent / css
        if not css_path.exists():
            err(f"스타일시트 없음: {css}")
            continue
        text = css_path.read_text(encoding="utf-8")
        if "prefers-color-scheme" not in text:
            warn(f"(휴리스틱) {css}: 다크 모드(prefers-color-scheme) 규칙 없음")
        if ":focus" not in text:
            warn(f"(휴리스틱) {css}: 포커스 스타일(:focus/:focus-visible) 없음")
        if "@media" not in text:
            warn(f"(휴리스틱) {css}: 반응형 @media 규칙 없음")
    return out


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
    ap = argparse.ArgumentParser(description="정적 사이트 점검")
    ap.add_argument("root", type=Path)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    pages = sorted(a.root.glob("*.html"))
    if not pages:
        print(f"[ERROR] {a.root}: HTML 파일이 없습니다.")
        return 1
    errors = warns = 0
    for page in pages:
        found = check_page(page)
        errors += sum(1 for l, _ in found if l == "ERROR")
        warns += sum(1 for l, _ in found if l == "WARN")
        for level, msg in found:
            print(f"[{level}] {page.name}: {msg}")
        if not found:
            print(f"[OK] {page.name}: 기본 요건 통과")
    print(f"요약: 페이지 {len(pages)}개 · ERROR {errors} · WARN {warns}")
    return 1 if errors or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
