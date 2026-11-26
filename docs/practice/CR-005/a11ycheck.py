r"""HTML 문서 접근성 점검 (가이드 CR-005 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(html.parser)만 쓴다. 자동으로 판단할 수 있는 것만 본다.

    python a11ycheck.py <문서.html> [<문서.html> ...]

점검 (WCAG 2.2, W3C 권고안 2024-12-12 — 성공 기준 번호):
  오류  3.1.1 문서 언어(<html lang>) · 2.4.2 페이지 제목(<title>) · 1.1.1 이미지 대체 텍스트(alt 속성 없음)
        1.4.3 글자 대비(인라인 style의 color·background-color) — 보통 글자 4.5:1, 큰 글자 3:1
  권고  alt가 파일 이름처럼 보임 · 제목 단계 건너뜀·첫 제목이 h1 아님·빈 제목 · 뜻을 알 수 없는 링크 글(2.4.4)
        th 없는 표(1.3.1, 데이터 표라면) — 사람이 맥락을 보고 판단할 것

대비 계산: 상대 휘도 L = 0.2126R + 0.7152G + 0.0722B (sRGB 값 c가 0.04045 이하면 c/12.92, 아니면 ((c+0.055)/1.055)^2.4),
대비 = (L1 + 0.05)/(L2 + 0.05) — WCAG 2.2 용어 정의. 큰 글자 = 18pt(24px) 이상 또는 14pt(약 18.67px) 이상 굵게.
배경은 조상 요소의 인라인 background(-color)를 물려받고, 없으면 흰색으로 본다. <style>·외부 CSS는 읽지 않는다.

종료 코드: 0 오류 없음(권고는 있을 수 있음), 1 오류 있음, 2 입력 오류, 3 실행 오류.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

EXIT_OK, EXIT_ERRORS, EXIT_INPUT, EXIT_RUN = 0, 1, 2, 3
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
GENERIC_LINKS = {"여기", "여기를 클릭", "여기를 클릭하세요", "클릭", "자세히", "자세히 보기", "더 보기", "더보기", "바로가기", "링크",
                 "click here", "here", "more", "read more", "link"}
FILENAME_ALT = re.compile(r"(\.(png|jpe?g|gif|svg|webp|bmp)$)|^(img|dsc|image|스크린샷)[_\- ]?\d+", re.I)


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------- 대비 ----------

def parse_color(value: str) -> tuple[int, int, int] | None:
    v = value.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", v)
    if m and all(int(x) <= 255 for x in m.groups()):
        return tuple(int(x) for x in m.groups())
    names = {"black": (0, 0, 0), "white": (255, 255, 255)}
    return names.get(v)


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def lin(c8: int) -> float:
        c = c8 / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    l1, l2 = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def font_px(style: dict[str, str]) -> float | None:
    m = re.fullmatch(r"([\d.]+)\s*(px|pt)", style.get("font-size", "").strip())
    if not m:
        return None
    n = float(m.group(1))
    return n * 4 / 3 if m.group(2) == "pt" else n  # 1pt = 4/3px


def is_large(style: dict[str, str], tag: str) -> bool:
    px = font_px(style)
    if px is None:
        return False
    bold = tag in ("b", "strong") or style.get("font-weight", "").strip() in ("bold", "bolder", "700", "800", "900")
    return px >= 24 or (bold and px >= 14 * 4 / 3)


def parse_style(text: str) -> dict[str, str]:
    out = {}
    for part in text.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip().lower()
    return out


# ---------- 점검 ----------

@dataclass
class Issue:
    level: str  # 오류 / 권고
    line: int
    sc: str
    message: str


@dataclass
class Frame:
    tag: str
    line: int
    style: dict[str, str]
    fg: tuple[int, int, int]
    bg: tuple[int, int, int]
    own_color: bool
    text: list[str] = field(default_factory=list)
    attrs: dict[str, str] = field(default_factory=dict)


class Checker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.issues: list[Issue] = []
        self.stack: list[Frame] = []
        self.lang: str | None = None
        self.saw_html = False
        self.title: str | None = None
        self.headings: list[tuple[int, int, str]] = []
        self.tables: list[dict] = []

    def add(self, level: str, sc: str, msg: str, line: int | None = None) -> None:
        self.issues.append(Issue(level, line if line is not None else self.getpos()[0], sc, msg))

    def handle_starttag(self, tag: str, attrs_list) -> None:
        attrs = {k: (v or "") for k, v in attrs_list}
        line = self.getpos()[0]
        if tag == "html":
            self.saw_html = True
            self.lang = attrs.get("lang", "").strip()
        if tag == "img":
            alt = attrs.get("alt")
            src = attrs.get("src", "")
            if alt is None:
                self.add("오류", "1.1.1", f"<img src=\"{src}\">에 alt 속성이 없음(꾸밈 그림이면 alt=\"\")")
            elif FILENAME_ALT.search(alt.strip()):
                self.add("권고", "1.1.1", f"<img src=\"{src}\">의 alt \"{alt}\"가 파일 이름처럼 보임 - 그림이 전하는 내용을 쓰세요")
        if tag == "table":
            self.tables.append({"line": line, "th": False})
        if tag == "th" and self.tables:
            self.tables[-1]["th"] = True
        if tag in VOID:
            return
        parent = self.stack[-1] if self.stack else None
        style = parse_style(attrs.get("style", ""))
        fg = parent.fg if parent else (0, 0, 0)
        bg = parent.bg if parent else (255, 255, 255)
        own = False
        if "color" in style and parse_color(style["color"]):
            fg, own = parse_color(style["color"]), True
        for key in ("background-color", "background"):
            if key in style and parse_color(style[key]):
                bg, own = parse_color(style[key]), True
        self.stack.append(Frame(tag, line, style, fg, bg, own, attrs=attrs))

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        while self.stack:
            f = self.stack.pop()
            self.finish(f)
            if f.tag == tag:
                break

    def handle_data(self, data: str) -> None:
        if self.stack:
            self.stack[-1].text.append(data)
            for f in self.stack[:-1]:
                if f.tag in ("a", "title") or re.fullmatch(r"h[1-6]", f.tag):
                    f.text.append(data)  # 링크·제목 글은 자손 요소의 글까지 모은다

    def finish(self, f: Frame) -> None:
        text = " ".join("".join(f.text).split())
        if f.tag == "title":
            self.title = text
        if re.fullmatch(r"h[1-6]", f.tag):
            self.headings.append((int(f.tag[1]), f.line, text))
        if f.tag == "a" and "href" in f.attrs:
            label = (f.attrs.get("aria-label") or text).strip()
            if not label:
                self.add("오류", "2.4.4", f"<a href=\"{f.attrs['href']}\">에 링크 글이 없음", f.line)
            elif label.lower().rstrip(".!") in GENERIC_LINKS:
                self.add("권고", "2.4.4", f"링크 글 \"{label}\"만으로는 어디로 가는지 알기 어려움 - 목적지를 글에 넣으세요", f.line)
        if f.own_color and "".join(f.text).strip():
            ratio = contrast_ratio(f.fg, f.bg)
            large = is_large(f.style, f.tag)
            need = 3.0 if large else 4.5
            if ratio < need:
                kind = "큰 글자" if large else "보통 글자"
                self.add("오류", "1.4.3", f"<{f.tag}> 글자 대비 {ratio:.2f}:1 < {need:g}:1({kind}) - "
                         f"글자 rgb{f.fg} / 배경 rgb{f.bg}", f.line)

    def close(self) -> None:
        super().close()
        while self.stack:
            self.finish(self.stack.pop())
        if not self.saw_html or not self.lang:
            self.add("오류", "3.1.1", "<html lang=\"…\">이 없거나 비어 있음(예: lang=\"ko\")", 1)
        if not self.title:
            self.add("오류", "2.4.2", "<title>이 없거나 비어 있음", 1)
        prev = None
        for level, line, text in self.headings:
            if not text:
                self.add("권고", "1.3.1", f"<h{level}>가 비어 있음", line)
            if prev is None and level != 1:
                self.add("권고", "1.3.1", f"첫 제목이 h1이 아니라 h{level}", line)
            if prev is not None and level > prev + 1:
                self.add("권고", "1.3.1", f"제목 단계를 건너뜀: h{prev} 다음에 h{level}", line)
            prev = level
        for tb in self.tables:
            if not tb["th"]:
                self.add("권고", "1.3.1", "표에 <th>가 없음 - 데이터 표라면 머리글 칸을 <th>로", tb["line"])


def check_file(path: Path) -> list[Issue]:
    if not path.is_file():
        raise InputError(f"파일이 없습니다: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise InputError(f"{path.name}: UTF-8로 읽을 수 없습니다. UTF-8로 저장하세요.") from None
    c = Checker()
    c.feed(text)
    c.close()
    return sorted(c.issues, key=lambda i: (i.line, i.level != "오류"))


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="HTML 문서 접근성 점검 (WCAG 2.2 중 자동으로 볼 수 있는 항목)")
    ap.add_argument("files", type=Path, nargs="+")
    a = ap.parse_args(argv)
    try:
        total_err = 0
        for path in a.files:
            issues = check_file(path)
            errs = sum(i.level == "오류" for i in issues)
            total_err += errs
            print(f"{path.name}: 오류 {errs}개 · 권고 {len(issues) - errs}개")
            for i in issues:
                print(f"  [{i.level}] {i.line}행 · WCAG {i.sc} · {i.message}")
        print("자동 점검은 일부입니다. 대체 텍스트의 내용, 읽는 순서, 키보드 사용 등은 사람이 확인하세요.")
        return EXIT_ERRORS if total_err else EXIT_OK
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except OSError as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
