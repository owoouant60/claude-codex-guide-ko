r"""HTML 문서 접근성 점검 (가이드 CR-005 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(html.parser·colorsys)만 쓴다. 자동으로 판단할 수 있는 것만 보고, 판단할 수 없으면 '확인 불가'로 알린다.

    python a11ycheck.py <문서.html> [<문서.html> ...]

점검 (WCAG 2.2, W3C 권고안 2024-12-12 — 성공 기준 번호):
  오류  3.1.1 문서 언어(<html lang> 없음·형식 오류, 본문이 대부분 한글인데 ko가 아님) · 2.4.2 페이지 제목(<title>)
        1.1.1 이미지 대체 텍스트(alt 속성 없음) · 2.4.4 링크 이름 없음
        1.4.3 글자 대비(인라인 style의 color·background-color) — 보통 글자 4.5:1, 큰 글자 3:1
  권고  글자색·배경색 중 하나만 지정(WCAG 대비 정의 주석 4) · 색을 읽지 못해 대비를 계산하지 않음 · 흔히 틀리는 lang 값
        alt가 파일 이름처럼 보임 · 제목 단계 건너뜀·첫 제목이 h1 아님·빈 제목 · 뜻을 알 수 없는 링크 글(2.4.4)
        aria-labelledby의 id를 찾지 못함 · th 없는 표(1.3.1, 데이터 표라면) — 사람이 맥락을 보고 판단할 것

대비 계산: 상대 휘도 L = 0.2126R + 0.7152G + 0.0722B (sRGB 값 c가 0.04045 이하면 c/12.92, 아니면 ((c+0.055)/1.055)^2.4),
대비 = (L1 + 0.05)/(L2 + 0.05) — WCAG 2.2 용어 정의. 큰 글자 = 18pt(24px) 이상 또는 14pt(약 18.67px) 이상 굵게.
색과 배경은 조상 요소의 인라인 style에서 물려받는다. 둘 중 하나만 지정됐으면 주석 3대로 배경은 흰색, 글자는 검정으로 보고
계산하되 주석 4에 따라 권고를 낸다. 읽는 색: #rgb·#rrggbb·rgb()·rgba()·hsl()·hsla()·black·white·transparent.
알파(투명도)가 있으면 아래 배경과 합성해 계산한다(이 도구의 근사). 그 밖의 이름 색·var() 등은 '확인 불가'.
<style>·외부 CSS는 읽지 않는다.

링크 이름: aria-labelledby(가리키는 요소의 글) → aria-label → 링크 안의 글과 이미지 alt(aria-hidden="true" 안은 제외)
순서로 정한다(W3C Accessible Name Computation 1.2 작업 초안의 단계 순서, WCAG Technique H30).

종료 코드: 0 오류 없음(권고는 있을 수 있음), 1 오류 있음, 2 입력 오류, 3 실행 오류.
"""
from __future__ import annotations

import argparse
import colorsys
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
LANG_TAG = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*|[A-Za-z]{5,8}(-[A-Za-z0-9]{1,8})*")  # RFC 5646 기본 형태(간이)
LANG_MISTAKES = {"kr": "kr은 카누리어(Kanuri)의 코드(IANA 등록부) - 한국어는 ko", "kor": "한국어는 2글자 코드 ko",
                 "korean": "한국어는 ko", "kr-kr": "한국어(대한민국)는 ko-KR", "en-uk": "영어(영국)는 en-GB"}
HANGUL = re.compile(r"[가-힣]")
LETTER = re.compile(r"[A-Za-z가-힣]")

RGB = tuple[float, float, float]


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------- 색과 대비 ----------

def _num(text: str, scale: float) -> float:
    text = text.strip()
    return float(text[:-1]) / 100 * scale if text.endswith("%") else float(text)


def parse_color(value: str) -> tuple[RGB, float] | None:
    """(rgb 0~255, 알파 0~1) 또는 읽지 못하면 None."""
    v = value.strip().lower()
    if v == "transparent":
        return (0.0, 0.0, 0.0), 0.0
    if v in ("black", "white"):
        return ((0.0, 0.0, 0.0) if v == "black" else (255.0, 255.0, 255.0)), 1.0
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return tuple(float(int(h[i:i + 2], 16)) for i in (0, 2, 4)), 1.0
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", v)
    if not m:
        return None
    kind, body = m.group(1), m.group(2)
    parts = [p for p in re.split(r"[\s,/]+", body.strip()) if p]
    if len(parts) not in (3, 4):
        return None
    try:
        alpha = _num(parts[3], 1.0) if len(parts) == 4 else 1.0
        if kind.startswith("rgb"):
            rgb = tuple(_num(p, 255.0) for p in parts[:3])
        else:
            h = float(parts[0].removesuffix("deg")) % 360
            s, light = _num(parts[1], 1.0), _num(parts[2], 1.0)
            r, g, b = colorsys.hls_to_rgb(h / 360, light, s)
            rgb = (r * 255, g * 255, b * 255)
    except ValueError:
        return None
    if not all(0 <= c <= 255 for c in rgb) or not 0 <= alpha <= 1:
        return None
    return rgb, alpha


def composite(fg: RGB, alpha: float, bg: RGB) -> RGB:
    return tuple(alpha * f + (1 - alpha) * b for f, b in zip(fg, bg))


def relative_luminance(rgb: RGB) -> float:
    def lin(c8: float) -> float:
        c = c8 / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: RGB, b: RGB) -> float:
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


def fmt(rgb: RGB) -> str:
    return "rgb(" + ", ".join(str(round(c)) for c in rgb) + ")"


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
    fg: RGB
    bg: RGB
    fg_set: bool  # 이 요소나 조상이 글자색을 지정했는가
    bg_set: bool  # 이 요소나 조상이 배경색을 지정했는가
    unknown: str | None  # 읽지 못한 색 값(이 요소나 조상)
    own_color: bool  # 이 요소가 색이나 배경을 직접 지정했는가
    hidden: bool
    alpha: bool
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
        self.links: list[dict] = []
        self.ids: dict[str, str] = {}
        self.body_text: list[str] = []
        self.reported: set = set()

    def add(self, level: str, sc: str, msg: str, line: int | None = None) -> None:
        self.issues.append(Issue(level, line if line is not None else self.getpos()[0], sc, msg))

    def collecting(self, f: Frame) -> bool:
        return f.tag in ("a", "title") or bool(re.fullmatch(r"h[1-6]", f.tag)) or "id" in f.attrs

    def feed_text(self, text: str, hidden: bool) -> None:
        """글을 열린 요소들에 모은다. aria-hidden 안의 글은 링크·id 이름에는 넣지 않는다."""
        if not self.stack:
            return
        self.stack[-1].text.append(text)
        if not hidden:
            for f in self.stack[:-1]:
                if self.collecting(f):
                    f.text.append(text)

    def handle_starttag(self, tag: str, attrs_list) -> None:
        attrs = {k: (v or "") for k, v in attrs_list}
        line = self.getpos()[0]
        parent = self.stack[-1] if self.stack else None
        hidden = (parent.hidden if parent else False) or attrs.get("aria-hidden", "").strip().lower() == "true"
        if tag == "html":
            self.saw_html = True
            self.lang = attrs.get("lang", "").strip()
        if tag == "img":
            alt = attrs.get("alt")
            src = attrs.get("src", "")
            if alt is None:
                self.add("오류", "1.1.1", f"<img src=\"{src}\">에 alt 속성이 없음(꾸밈 그림이면 alt=\"\")")
            else:
                if FILENAME_ALT.search(alt.strip()):
                    self.add("권고", "1.1.1", f"<img src=\"{src}\">의 alt \"{alt}\"가 파일 이름처럼 보임 - 그림이 전하는 내용을 쓰세요")
                if alt.strip() and not hidden:
                    for f in self.stack:
                        if self.collecting(f):
                            f.text.append(" " + alt + " ")  # 링크 안 이미지의 alt는 링크 이름이 된다(H30)
        if tag == "table":
            self.tables.append({"line": line, "th": False})
        if tag == "th" and self.tables:
            self.tables[-1]["th"] = True
        if tag in VOID:
            return
        style = parse_style(attrs.get("style", ""))
        fg = parent.fg if parent else (0.0, 0.0, 0.0)
        bg = parent.bg if parent else (255.0, 255.0, 255.0)
        fg_set = parent.fg_set if parent else False
        bg_set = parent.bg_set if parent else False
        unknown = parent.unknown if parent else None
        own, alpha_used = False, False
        bg_val = style.get("background-color") or style.get("background")
        if bg_val is not None:
            c = parse_color(bg_val)
            if c is None:
                unknown = bg_val
            else:
                bg, bg_set, own = composite(c[0], c[1], bg), True, True
                alpha_used |= c[1] < 1
        if "color" in style:
            c = parse_color(style["color"])
            if c is None:
                unknown = style["color"]
            else:
                fg, fg_set, own = c[0], True, True  # 글자 알파는 계산할 때 배경과 합성
                if c[1] < 1:
                    fg = composite(c[0], c[1], bg)
                    alpha_used = True
        frame = Frame(tag, line, style, fg, bg, fg_set, bg_set, unknown, own, hidden, alpha_used, attrs=attrs)
        if unknown is not None and (parent is None or parent.unknown != unknown):
            self.add("권고", "1.4.3", f"<{tag}> 색 값 \"{unknown}\"을 읽지 못해 대비를 계산하지 않음 - 직접 확인하세요", line)
        self.stack.append(frame)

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
            self.feed_text(data, self.stack[-1].hidden)
            if any(f.tag == "body" for f in self.stack):
                self.body_text.append(data)

    def finish(self, f: Frame) -> None:
        text = " ".join("".join(f.text).split())
        if "id" in f.attrs:
            self.ids[f.attrs["id"]] = text
        if f.tag == "title":
            self.title = text
        if re.fullmatch(r"h[1-6]", f.tag):
            self.headings.append((int(f.tag[1]), f.line, text))
        if f.tag == "a" and "href" in f.attrs:
            self.links.append({"href": f.attrs["href"], "labelledby": f.attrs.get("aria-labelledby", "").split(),
                               "label": f.attrs.get("aria-label", "").strip(), "text": text, "line": f.line})
        own_text = "".join(f.text).strip()
        # 글자가 있는 요소마다, 직접 지정했든 조상에게서 물려받았든 실제로 쓰이는 글자색·배경색으로 계산한다
        if f.unknown is None and own_text and (f.fg_set or f.bg_set):
            if f.own_color and f.fg_set != f.bg_set:
                which = "배경색만 지정되고 글자색이 없음" if f.bg_set else "글자색만 지정되고 배경색이 없음"
                self.add("권고", "1.4.3", f"<{f.tag}> {which} - 사용자 기본 색이 다르면 대비를 알 수 없음(WCAG 대비 정의 주석 4)"
                         ", 여기서는 " + ("글자를 검정" if f.bg_set else "배경을 흰색") + "으로 보고 계산", f.line)
            ratio = contrast_ratio(f.fg, f.bg)
            large = is_large(f.style, f.tag)
            need = 3.0 if large else 4.5
            key = (tuple(round(c) for c in f.fg), tuple(round(c) for c in f.bg), large)
            if ratio < need and key not in self.reported:  # 같은 색 조합은 처음 한 번만 알린다
                self.reported.add(key)
                kind = "큰 글자" if large else "보통 글자"
                note = ", 알파 합성" if f.alpha else ""
                origin = "" if f.own_color else (" - 기본 글자색(검정)" if not f.fg_set else " - 조상에게서 물려받은 색")
                self.add("오류", "1.4.3", f"<{f.tag}> 글자 대비 {ratio:.2f}:1 < {need:g}:1({kind}{note}) - "
                         f"글자 {fmt(f.fg)} / 배경 {fmt(f.bg)}{origin}", f.line)

    def close(self) -> None:
        super().close()
        while self.stack:
            self.finish(self.stack.pop())
        self.check_lang()
        if not self.title:
            self.add("오류", "2.4.2", "<title>이 없거나 비어 있음", 1)
        for ln in self.links:
            name, how = "", ""
            if ln["labelledby"]:
                found = [self.ids[i] for i in ln["labelledby"] if i in self.ids]
                missing = [i for i in ln["labelledby"] if i not in self.ids]
                if missing:
                    self.add("권고", "2.4.4", f"aria-labelledby가 가리키는 id({', '.join(missing)})를 찾지 못함", ln["line"])
                name, how = " ".join(x for x in found if x).strip(), "aria-labelledby"
            if not name and ln["label"]:
                name, how = ln["label"], "aria-label"
            if not name:
                name, how = ln["text"], "내용"
            if not name:
                self.add("오류", "2.4.4", f"<a href=\"{ln['href']}\">의 링크 이름이 없음(글·이미지 alt·aria-label 모두 없음)", ln["line"])
            elif name.lower().rstrip(".!") in GENERIC_LINKS:
                self.add("권고", "2.4.4", f"링크 이름 \"{name}\"({how})만으로는 어디로 가는지 알기 어려움 - 목적지를 이름에 넣으세요", ln["line"])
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

    def check_lang(self) -> None:
        lang = self.lang or ""
        if not self.saw_html or not lang:
            self.add("오류", "3.1.1", "<html lang=\"…\">이 없거나 비어 있음(예: lang=\"ko\")", 1)
            return
        if not LANG_TAG.fullmatch(lang):
            self.add("오류", "3.1.1", f"lang=\"{lang}\"이 언어 태그 형식이 아님(하위 태그는 하이픈으로 구분, 예: ko-KR)", 1)
            return
        letters = LETTER.findall("".join(self.body_text))
        hangul = sum(1 for ch in letters if HANGUL.match(ch))
        primary = lang.split("-")[0].lower()
        if letters and hangul / len(letters) > 0.5 and primary != "ko":
            hint = LANG_MISTAKES.get(lang.lower(), "한국어는 ko")
            self.add("오류", "3.1.1", f"본문의 글자 대부분이 한글인데 lang=\"{lang}\" - {hint}", 1)
        elif lang.lower() in LANG_MISTAKES:
            self.add("권고", "3.1.1", f"lang=\"{lang}\": {LANG_MISTAKES[lang.lower()]}", 1)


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
