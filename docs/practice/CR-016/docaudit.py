"""docaudit — Markdown 문서 묶음의 링크·앵커·참조·이미지·용어 일관성 감사 (MIT — docs/practice/LICENSE).

    python docaudit.py <폴더> [--terms terms.json] [--external] [--json] [--diff 파일] [--strict]

표준 라이브러리만 쓴다. CommonMark 0.31.2의 일부(펜스 코드 블록·코드 스팬·링크·참조 정의·자동 링크)와 GitHub의 제목 앵커
규칙을 따르는 '감사용' 해석기다. 완전한 Markdown 파서가 아니다(들여쓰기 코드 블록, 목록·인용 안의 세부 규칙, 여러 줄 참조 정의는
보지 않는다). 문서 파일은 고치지 않는다. --diff는 확실한 고침만 패치 파일로 쓴다.
"""
from __future__ import annotations

import argparse
import bisect
import difflib
import email.utils
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

MD_EXT = {".md", ".markdown"}
ENTRY_NAMES = {"readme.md", "index.md"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
MAX_BYTES = 5 * 1024 * 1024
UA = "docaudit/1.0 (link check)"
LEVEL_KO = {"error": "오류", "warning": "경고", "info": "정보"}
FIXABLE = {"case-mismatch", "anchor-case", "backslash-path", "external-moved", "space-in-destination"}

FENCE_OPEN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
CONTAINER = re.compile(r"^ {0,3}(?:>[ \t]?|(?:[-*+]|\d{1,9}[.)])[ \t]+)")  # 인용(>)·목록 표시
NOT_PARA = re.compile(r"^ {0,3}(?:[-*+][ \t]|\d{1,9}[.)][ \t]|>|#)|^(?: {4}|\t)")
DEF = re.compile(r"^ {0,3}\[((?:[^\[\]\\\n]|\\.){1,999})\]:[ \t]*(<[^<>\n]*>|[^\s<>]\S*)"
                 r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*$", re.M)
AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.\-]{1,31}:[^\s<>\x00-\x1f]*)>")
HTML_TAG = re.compile(r"<(a|img)\b[^>]*>", re.I)
ATTR = re.compile(r"""\b([a-zA-Z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
HTML_ID = re.compile(r"""<[A-Za-z][^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']""")
BARE = re.compile(r"(?<![\w/@])https?://[^\s<>()\[\]\"'`]+")
WIN_ABS = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")
SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.\-]*):")
ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")


@dataclass
class Issue:
    file: str
    line: int
    col: int
    level: str
    rule: str
    message: str
    suggestion: str | None = None


@dataclass
class Link:
    kind: str              # inline·image·ref·image-ref·definition·autolink·html·html-img·bare
    dest: str              # 원문 그대로의 주소(참조 링크는 이름)
    pos: int               # 원문에서 주소가 시작하는 위치
    span: tuple[int, int]  # 링크 전체
    blank: tuple[int, int]  # 용어 검사에서 가릴 부분(주소)
    text: str = ""
    alt: str | None = None


@dataclass
class Doc:
    path: Path
    rel: str
    text: str
    masked: str
    starts: list[int]
    anchors: dict[str, int] = field(default_factory=dict)
    unclosed: list[int] = field(default_factory=list)
    defs: dict[str, Link] = field(default_factory=dict)
    links: list[Link] = field(default_factory=list)
    dups: list[tuple[str, Link]] = field(default_factory=list)


# ---------- 가리기: 코드는 링크로 보지 않는다 ----------

def blank_out(chars: list[str], a: int, b: int) -> None:
    for i in range(a, b):
        if chars[i] != "\n":
            chars[i] = " "


def mask_blocks(text: str) -> tuple[str, list[int]]:
    """앞머리(YAML front matter)·펜스 코드 블록·HTML 주석을 같은 길이의 공백으로 바꾼다(위치·줄 번호 유지).
    닫히지 않은 펜스는 문서 끝까지 코드다(CommonMark) — 그 줄 번호를 함께 돌려준다."""
    chars = list(text)
    lines = text.split("\n")
    offs, pos = [], 0
    for line in lines:
        offs.append(pos)
        pos += len(line) + 1
    unclosed: list[int] = []
    i = 0
    if lines and lines[0].rstrip() == "---":
        for j in range(1, len(lines)):
            if lines[j].rstrip() in ("---", "..."):
                blank_out(chars, 0, offs[j] + len(lines[j]))
                i = j + 1
                break
    while i < len(lines):
        m = FENCE_OPEN.match(lines[i])
        if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            fence = m.group(2)
            close = re.compile(rf"^ {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$")
            j = i + 1
            while j < len(lines) and not close.match(lines[j]):
                j += 1
            if j >= len(lines):
                unclosed.append(i + 1)
                blank_out(chars, offs[i], len(text))
            else:
                blank_out(chars, offs[i], offs[j] + len(lines[j]))
            i = j + 1
            continue
        i += 1
    masked = "".join(chars)
    for m in re.finditer(r"<!--.*?-->", masked, re.S):
        blank_out(chars, m.start(), m.end())
    return "".join(chars), unclosed


def mask_code_spans(text: str) -> str:
    """같은 길이의 백틱 줄로 열고 닫는 코드 스팬을 가린다(빈 줄을 넘지 않음). 짝이 없는 백틱은 글자 그대로."""
    runs = []
    for m in re.finditer(r"`+", text):
        s, e = m.start(), m.end()
        if s > 0 and text[s - 1] == "\\":
            s += 1
        if s < e:
            runs.append((s, e))
    chars = list(text)
    k = 0
    while k < len(runs):
        s, e = runs[k]
        for l in range(k + 1, len(runs)):
            s2, e2 = runs[l]
            if re.search(r"\n[ \t]*\n", text[e:s2]):
                break
            if e2 - s2 == e - s:
                blank_out(chars, s, e2)
                k = l
                break
        k += 1
    return "".join(chars)


# ---------- 제목 앵커(GitHub 규칙) ----------

def strip_markup(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"(`+)(.+?)\1", r"\2", s)
    s = re.sub(r"(\*{1,3})(\S(?:.*?\S)?)\1", r"\2", s)
    s = re.sub(r"(?<!\w)(_{1,3})(\S(?:.*?\S)?)\1(?!\w)", r"\2", s)
    s = re.sub(r"~~(.+?)~~", r"\1", s)
    return ESCAPE.sub(r"\1", s)


def slug(heading: str) -> str:
    """GitHub 문서의 규칙: 꾸밈은 내용만 남김 → 앞뒤 공백 제거 → 소문자 → 공백은 하이픈, 다른 공백·문장부호는 제거.
    글자(한글 포함)·숫자·결합 문자와 하이픈·밑줄은 남긴다(밑줄을 남기는 것은 이 도구의 판단 — 아래 시험 참고)."""
    s = html.unescape(strip_markup(heading)).strip().lower()  # &amp; 같은 엔티티는 글자로 푼 뒤 판단(CommonMark)
    s = "".join(ch for ch in s if ch in "-_ " or unicodedata.category(ch)[0] in "LNM")
    return s.replace(" ", "-")


def headings(block: str) -> list[tuple[int, str]]:
    lines = block.split("\n")
    out = []
    for i, line in enumerate(lines):
        inner = line
        while CONTAINER.match(inner):  # 인용(>)·목록 표시를 벗기고 그 안의 제목도 봄
            inner = CONTAINER.sub("", inner, count=1)
        m = ATX.match(inner)
        if m:
            out.append((i + 1, (m.group(2) or "").strip()))
            continue
        if (i + 1 < len(lines) and line.strip() and SETEXT.match(lines[i + 1]) and not NOT_PARA.match(line)
                and (i == 0 or not lines[i - 1].strip())):
            out.append((i + 1, line.strip()))
    return out


def anchors_for(heads: list[tuple[int, str]]) -> dict[str, int]:
    """같은 앵커가 또 나오면 하이픈과 1부터 늘어나는 수를 붙인다."""
    occ: dict[str, int] = {}
    out: dict[str, int] = {}
    for line, text in heads:
        base = slug(text)
        result = base
        while result in occ:
            occ[base] += 1
            result = f"{base}-{occ[base]}"
        occ[result] = 0
        if result:
            out[result] = line
    return out


# ---------- 링크 찾기 ----------

def norm_label(label: str) -> str:
    """참조 이름 맞추기: 유니코드 대소문자 접기, 앞뒤 공백 제거, 안쪽 연속 공백은 하나로(CommonMark)."""
    return re.sub(r"[ \t\r\n]+", " ", label.strip()).casefold()


def match_bracket(text: str, i: int) -> int:
    depth = 0
    k = i
    while k < len(text):
        c = text[k]
        if c == "\\":
            k += 2
            continue
        if c == "\n" and re.match(r"\n[ \t]*\n", text[k:k + 80]):
            return -1
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return k
        k += 1
    return -1


def parse_dest(text: str, j: int) -> tuple[int, int, int] | None:
    """text[j] == '(' 에서 시작하는 '(주소 "제목")'을 읽어 (주소 시작, 주소 끝, 전체 끝)을 돌려준다."""
    n = len(text)
    k = j + 1
    while k < n and text[k] in " \t":
        k += 1
    if k < n and text[k] == "\n":
        k += 1
        while k < n and text[k] in " \t":
            k += 1
    if k < n and text[k] == "<":
        e = k + 1
        while e < n and text[e] not in "<>\n":
            e += 2 if text[e] == "\\" else 1
        if e >= n or text[e] != ">":
            return None
        ds, de, k = k + 1, e, e + 1
    else:
        ds = k
        depth = 0
        while k < n:
            c = text[k]
            if c == "\\" and k + 1 < n:
                k += 2
                continue
            if c in " \t\n" or ord(c) < 32:
                break
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break
                depth -= 1
            k += 1
        if depth:
            return None
        de = k
    while k < n and text[k] in " \t\n":
        k += 1
    if k < n and text[k] in "\"'(" and k > de:
        close = ")" if text[k] == "(" else text[k]
        e = text.find(close, k + 1)
        if e < 0:
            return None
        k = e + 1
        while k < n and text[k] in " \t\n":
            k += 1
    if k < n and text[k] == ")":
        return ds, de, k + 1
    return None


def find_links(text: str, masked: str) -> tuple[list[Link], dict[str, Link], list[tuple[str, Link]]]:
    """masked(코드를 가린 글)에서 링크를 찾고, 주소는 원문(text)에서 그대로 가져온다."""
    chars = list(masked)
    defs: dict[str, Link] = {}
    dups: list[tuple[str, Link]] = []
    links: list[Link] = []
    for m in DEF.finditer(masked):
        raw = m.group(2)
        ds = m.start(2) + (1 if raw.startswith("<") else 0)
        de = m.end(2) - (1 if raw.startswith("<") else 0)
        d = Link("definition", text[ds:de], ds, (m.start(), m.end()), (m.start(2), m.end()), text=m.group(1))
        key = norm_label(m.group(1))
        if key in defs:
            dups.append((key, d))  # 먼저 나온 정의가 쓰이므로 뒤의 정의는 주소도 검사하지 않음
        else:
            defs[key] = d
            links.append(d)
        blank_out(chars, m.start(), m.end())
    scan = "".join(chars)
    i = 0
    n = len(scan)
    skip: list[tuple[int, int]] = []
    while True:
        i = scan.find("[", i)
        if i < 0:
            break
        if any(a <= i < b for a, b in skip):
            i = next(b for a, b in skip if a <= i < b)
            continue
        if i > 0 and scan[i - 1] == "\\":
            i += 1
            continue
        img = i > 0 and scan[i - 1] == "!" and not (i > 1 and scan[i - 2] == "\\")
        close = match_bracket(scan, i)
        if close < 0:
            i += 1
            continue
        label = scan[i + 1:close]
        start = i - 1 if img else i
        j = close + 1
        if j < n and scan[j] == "(":
            got = parse_dest(scan, j)
            if got:
                ds, de, end = got
                links.append(Link("image" if img else "inline", text[ds:de], ds, (start, end), (j, end),
                                  text=label, alt=label if img else None))
                skip.append((j, end))
                i += 1
                continue
            sp = re.match(r"\(([^()<>\n]*)\)", scan[j:])
            if sp and re.search(r"\S\s", sp.group(1).strip()):  # 공백이 든 주소(뾰족 괄호 없음) — CommonMark상 링크가 아님
                inner = sp.group(1)
                body = inner.strip()
                tm = re.match(r"""^(.*?)\s+("[^"]*"|'[^']*')$""", body)
                dest = tm.group(1) if tm else body
                if re.search(r"\s", dest):
                    ds = j + 1 + len(inner) - len(inner.lstrip())
                    links.append(Link("space-dest", text[ds:ds + len(dest)], ds, (start, j + sp.end()), (j, j + sp.end()), text=label))
                    skip.append((j, j + sp.end()))
                    i += 1
                    continue
        if j < n and scan[j] == "[":
            c2 = match_bracket(scan, j)
            if c2 > 0 and "[" not in scan[j + 1:c2]:
                ref = scan[j + 1:c2]
                key = norm_label(ref) if ref.strip() else norm_label(label)
                links.append(Link("image-ref" if img else "ref", key, j + 1, (start, c2 + 1), (j, c2 + 1),
                                  text=label, alt=label if img else None))
                skip.append((j, c2 + 1))
                i += 1
                continue
        key = norm_label(label)
        if key and key in defs and not (j < n and scan[j] == "("):
            links.append(Link("image-ref" if img else "ref", key, i + 1, (start, close + 1), (close + 1, close + 1),
                              text=label, alt=label if img else None))
        i += 1
    for m in AUTOLINK.finditer(scan):
        if "@" in m.group(1) and not SCHEME.match(m.group(1)):
            continue
        links.append(Link("autolink", m.group(1), m.start(1), (m.start(), m.end()), (m.start(), m.end())))
    for m in HTML_TAG.finditer(scan):
        attrs = {a.group(1).lower(): (a.group(2) if a.group(2) is not None else a.group(3), a.start(2 if a.group(2) is not None else 3))
                 for a in ATTR.finditer(m.group(0))}
        key = "href" if m.group(1).lower() == "a" else "src"
        if key in attrs:
            value, off = attrs[key]
            kind = "html" if key == "href" else "html-img"
            alt = attrs["alt"][0] if "alt" in attrs else None
            links.append(Link(kind, value, m.start() + off, (m.start(), m.end()), (m.start(), m.end()), alt=alt))
    covered = list(scan)
    for lk in links:
        if lk.kind != "definition":
            blank_out(covered, *lk.span)
    for m in BARE.finditer("".join(covered)):
        url = re.sub(r"[.,;:!?]+$", "", m.group(0))
        links.append(Link("bare", url, m.start(), (m.start(), m.start() + len(url)), (m.start(), m.start() + len(url))))
    links.sort(key=lambda lk: lk.span[0])
    return links, defs, dups


def read_doc(path: Path, root: Path) -> tuple[Doc | None, Issue | None]:
    rel = path.relative_to(root).as_posix()
    try:
        data = path.read_bytes()
    except OSError as e:
        return None, Issue(rel, 1, 1, "error", "read-error", f"읽지 못함({type(e).__name__})")
    if len(data) > MAX_BYTES:
        return None, Issue(rel, 1, 1, "info", "skipped", "5 MiB를 넘어 검사하지 않음")
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None, Issue(rel, 1, 1, "error", "read-error", "UTF-8이 아님 — UTF-8로 저장한 뒤 다시 검사할 것")
    block, unclosed = mask_blocks(text)
    masked = mask_code_spans(block)
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    doc = Doc(path, rel, text, masked, starts, unclosed=unclosed)
    doc.anchors = anchors_for(headings(block))
    for m in HTML_ID.finditer(masked):
        doc.anchors.setdefault(m.group(1), starts[bisect.bisect_right(starts, m.start()) - 1])
    doc.links, doc.defs, doc.dups = find_links(text, masked)
    return doc, None


# ---------- 감사 ----------

class NoRedirect(urllib.request.HTTPRedirectHandler):
    """리디렉션을 따라가지 않고 3xx를 그대로 받는다(영구 이동이면 주소를 고치라고 알리기 위해)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


class Auditor:
    def __init__(self, root: Path, terms: dict[str, list[str]] | None = None, external: bool = False,
                 timeout: float = 10.0, delay: float = 1.0, max_external: int = 100, max_retry_wait: float = 30.0,
                 exclude_hosts: list[str] | None = None):
        self.root = root.resolve()
        self.terms = terms or {}
        self.external = external
        self.timeout = timeout
        self.delay = delay
        self.max_external = max_external
        self.issues: list[Issue] = []
        self.docs: dict[str, Doc] = {}
        self.dir_cache: dict[Path, list[str]] = {}
        self.fixes: dict[tuple[str, int, int], tuple[str, str]] = {}
        self.stats = {"docs": 0, "links": 0, "external": 0, "external_checked": 0}
        self.opener = urllib.request.build_opener(NoRedirect())
        self.last_hit: dict[str, float] = {}
        self.max_retry_wait = max_retry_wait
        self.paused: dict[str, float] = {}  # 호스트 → 다시 물어도 되는 시각(429·Retry-After 뒤)
        self.exclude = {h.lower() for h in exclude_hosts or []}

    # --- 도움 함수 ---
    def add(self, doc: Doc, pos: int, level: str, rule: str, message: str, suggestion: str | None = None) -> None:
        i = bisect.bisect_right(doc.starts, pos) - 1
        self.issues.append(Issue(doc.rel, i + 1, pos - doc.starts[i] + 1, level, rule, message, suggestion))

    def listdir(self, d: Path) -> list[str]:
        if d not in self.dir_cache:
            self.dir_cache[d] = os.listdir(d)
        return self.dir_cache[d]

    def walk(self) -> list[Path]:
        out = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for f in sorted(filenames):
                if Path(f).suffix.lower() in MD_EXT:
                    out.append(Path(dirpath) / f)
        return out

    def resolve(self, doc: Doc, path_part: str) -> dict:
        """상대 경로를 감사 폴더 기준으로 풀고, 실제 이름과 대소문자까지 같은지 확인한다(Windows의 exists()는 대소문자를 무시)."""
        p = urllib.parse.unquote(ESCAPE.sub(r"\1", path_part)).replace("\\", "/")
        parts = [] if p.startswith("/") else list(Path(doc.rel).parent.parts)
        for x in p.split("/"):
            if x in ("", "."):
                continue
            if x == "..":
                if not parts:
                    return {"state": "outside"}
                parts.pop()
            else:
                parts.append(x)
        cur = self.root
        fixed: list[str] = []
        case = False
        for idx, x in enumerate(parts):
            try:
                entries = self.listdir(cur)
            except (NotADirectoryError, FileNotFoundError):
                return {"state": "missing", "near": None}
            if x in entries:
                fixed.append(x)
            else:
                same = [e for e in entries if e.casefold() == x.casefold()]
                if not same:
                    nfc = unicodedata.normalize("NFC", x)
                    norm = [e for e in entries if unicodedata.normalize("NFC", e) == nfc]
                    if norm:  # 한글 이름이 NFD(자모 분리)로 저장된 경우 등
                        return {"state": "missing", "near": "/".join(fixed + norm[:1]), "norm": True}
                    near = difflib.get_close_matches(x, entries, n=1, cutoff=0.6)
                    return {"state": "missing", "near": "/".join(fixed + near) if near else None}
                fixed.append(same[0])
                case = True
            cur = cur / fixed[-1]
        return {"state": "ok", "path": cur, "rel": "/".join(fixed), "case": case, "parts": parts, "fixed": fixed}

    def rebuild(self, path_part: str, mapping: dict[str, str]) -> str:
        segs = path_part.replace("\\", "/").split("/")
        out = []
        for s in segs:
            plain = urllib.parse.unquote(s)
            if plain in mapping:
                new = mapping[plain]
                out.append(new if s == plain else urllib.parse.quote(new))
            else:
                out.append(s)
        return "/".join(out)

    def check_anchor(self, doc: Doc, lk: Link, target: Doc, frag: str, prefix: str) -> None:
        want = urllib.parse.unquote(frag)
        if not want or want in target.anchors:
            return
        same = [a for a in target.anchors if a.casefold() == want.casefold()]
        where = "이 문서" if target is doc else target.rel
        if same:
            new = prefix + "#" + same[0]
            self.add(doc, lk.pos, "error", "anchor-case", f"#{want} — {where}의 앵커는 #{same[0]}(대소문자만 다름)", new)
            self.fix(doc, lk, new, "anchor-case")
            return
        near = difflib.get_close_matches(want, list(target.anchors), n=1, cutoff=0.6)
        self.add(doc, lk.pos, "error", "missing-anchor", f"#{want} — {where}에 그런 제목·앵커가 없음",
                 (prefix + "#" + near[0] + " (확인 필요)") if near else None)

    def check_dest(self, doc: Doc, lk: Link) -> None:
        dest = lk.dest.strip()
        if lk.kind in ("image", "html-img", "image-ref"):
            if lk.kind == "html-img" and lk.alt is None:
                self.add(doc, lk.span[0], "warning", "image-no-alt", "이미지에 alt 속성이 없음(꾸밈용이면 alt=\"\")")
            elif lk.kind != "html-img" and not (lk.alt or "").strip():
                self.add(doc, lk.span[0], "warning", "image-no-alt", "이미지 대체 텍스트가 비어 있음")
        if lk.kind in ("ref", "image-ref"):
            return
        if lk.kind == "space-dest":
            sug = f"<{dest}>"
            self.add(doc, lk.pos, "warning", "space-in-destination",
                     f"{dest} — 공백이 든 주소는 <…>로 감싸거나 %20으로 써야 함(지금은 링크가 아니라 글자로 보임)", sug)
            r = self.resolve(doc, dest.partition("#")[0]) if not SCHEME.match(dest) else {}
            if r.get("state") == "ok" and not r.get("case"):
                self.fix(doc, lk, sug, "space-in-destination")
            return
        if not dest:
            self.add(doc, lk.pos, "warning", "empty-link", "주소가 비어 있음")
            return
        if dest.startswith("#"):
            self.check_anchor(doc, lk, doc, dest[1:], "")
            return
        if WIN_ABS.match(dest) or dest.lower().startswith("file:"):
            self.add(doc, lk.pos, "error", "local-absolute-path", "이 PC의 절대 경로 — 다른 사람에게는 열리지 않고 폴더 이름이 드러남")
            return
        m = SCHEME.match(dest)
        if dest.startswith("//") or (m and m.group(1).lower() in ("http", "https")):
            self.stats["external"] += 1
            self.ext.append((doc, lk))
            return
        if m:
            return  # mailto: 등은 검사하지 않음
        path_part, _, frag = dest.partition("#")
        path_part = path_part.split("?", 1)[0]
        if not path_part:
            self.check_anchor(doc, lk, doc, frag, "")
            return
        r = self.resolve(doc, path_part)
        if r["state"] == "outside":
            self.add(doc, lk.pos, "error", "outside-root", f"{path_part} — 감사 폴더(저장소) 밖을 가리킴")
            return
        if r["state"] == "missing" and r.get("norm"):
            self.add(doc, lk.pos, "error", "missing-file",
                     f"{path_part} — 파일 없음: 이름의 유니코드 정규화(NFC·NFD)만 다름(실제 이름 {r['near']}) — 파일 이름을 NFC로 맞출 것")
            return
        if r["state"] == "missing":
            self.add(doc, lk.pos, "error", "missing-file", f"{path_part} — 파일 없음",
                     (r["near"] + " (확인 필요)") if r["near"] else None)
            return
        tail = dest[len(dest.partition("#")[0]):]
        query = dest.partition("#")[0][len(path_part):]
        mapping = {a: b for a, b in zip(r["parts"], r["fixed"]) if a != b}
        fixed_path = self.rebuild(path_part, mapping)
        if r["case"]:
            self.add(doc, lk.pos, "error", "case-mismatch",
                     f"{path_part} — 실제 이름은 {r['rel']}(대소문자만 다름: Windows에서는 열리지만 GitHub·Linux에서는 깨짐)",
                     fixed_path + query + tail)
            self.fix(doc, lk, fixed_path + query + tail, "case-mismatch")
        elif "\\" in path_part:
            self.add(doc, lk.pos, "warning", "backslash-path", f"{path_part} — 역슬래시 경로는 Windows에서만 통함, / 로 쓸 것",
                     fixed_path + query + tail)
            self.fix(doc, lk, fixed_path + query + tail, "backslash-path")
        target: Path = r["path"]
        if target.suffix.lower() in MD_EXT and target.is_file():
            if target.relative_to(self.root).as_posix() != doc.rel:
                self.linked.add(target.relative_to(self.root).as_posix())
            if frag:
                tdoc = self.docs.get(target.relative_to(self.root).as_posix())
                if tdoc:
                    self.check_anchor(doc, lk, tdoc, frag, fixed_path + query)
        elif frag:
            self.add(doc, lk.pos, "info", "fragment-unchecked", f"#{frag} — Markdown이 아닌 파일의 위치 표시는 확인하지 않음")

    @staticmethod
    def retry_after(value: str | None) -> float | None:
        """Retry-After: 초 또는 HTTP 날짜 → 기다릴 초(읽지 못하면 None)."""
        if not value:
            return None
        if value.strip().isdigit():
            return float(value.strip())
        try:
            when = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        return max(0.0, when.timestamp() - time.time())

    def http(self, url: str) -> tuple[str, int | None, str | None]:
        host = urllib.parse.urlsplit(url).netloc
        for method in ("HEAD", "GET"):
            left = self.paused.get(host, 0.0) - time.monotonic()
            if left > self.max_retry_wait:
                return "paused", None, f"{left:.0f}"
            if left > 0:
                time.sleep(left)  # Retry-After만큼 기다림(--max-retry-wait 이하일 때)
            wait = self.last_hit.get(host, -1e9) + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.last_hit[host] = time.monotonic()
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    return "ok", resp.status, None
            except urllib.error.HTTPError as e:
                if method == "HEAD" and e.code in (405, 501):
                    e.close()
                    continue
                hdr = e.headers or {}
                extra = hdr.get("Location") or hdr.get("Retry-After")
                secs = self.retry_after(hdr.get("Retry-After"))
                if e.code == 429 or (e.code == 503 and secs is not None):  # 그 호스트는 Retry-After 동안 묻지 않음(없으면 이번 실행 내내)
                    self.paused[host] = time.monotonic() + (secs if secs is not None else float("inf"))
                e.close()
                return "http", e.code, extra
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                reason = getattr(e, "reason", e)
                return "unreachable", None, type(reason).__name__
        return "unreachable", None, None

    def check_external(self) -> None:
        results: dict[str, tuple] = {}
        for doc, lk in self.ext:
            url = lk.dest.strip()
            if url.startswith("//"):
                url = "https:" + url
            url = urllib.parse.urldefrag(url)[0]
            if not self.external:
                continue
            hostname = (urllib.parse.urlsplit(url).hostname or "").lower()
            if hostname in self.exclude or any(hostname.endswith("." + h) for h in self.exclude):
                self.add(doc, lk.pos, "info", "external-skipped", f"{url} — 제외한 호스트(--exclude-host)라 요청하지 않음")
                continue
            if url not in results:
                if len(results) >= self.max_external:
                    self.add(doc, lk.pos, "info", "external-skipped", f"외부 링크 확인 상한({self.max_external}개)을 넘어 확인하지 않음")
                    continue
                results[url] = self.http(url)
                self.stats["external_checked"] += results[url][0] != "paused"
            state, code, extra = results[url]
            if state == "ok":
                continue
            if state == "paused":
                self.add(doc, lk.pos, "warning", "external-unchecked",
                         f"{url} — 같은 호스트가 요청 제한(429)을 알려 이번 실행에서는 묻지 않음(남은 대기 {extra}초 > --max-retry-wait)")
                continue
            if state == "unreachable":
                self.add(doc, lk.pos, "warning", "external-unchecked", f"{url} — 연결하지 못함({extra}): 링크가 깨졌다는 뜻은 아님, 나중에 다시")
            elif code in (301, 308):
                new = urllib.parse.urljoin(url, extra) if extra else None
                self.add(doc, lk.pos, "warning", "external-moved", f"{url} — 영구 이동({code})", new)
                if new:
                    self.fix(doc, lk, new, "external-moved")
            elif code in (302, 303, 307):
                self.add(doc, lk.pos, "info", "external-redirect", f"{url} — 임시 이동({code}), 주소는 그대로 둠")
            elif code == 429 or code in (401, 403) or (code or 0) >= 500:
                why = {429: "요청 제한", 401: "로그인 필요", 403: "접근 거부(봇 차단일 수 있음)"}.get(code, "서버 오류")
                after = f", Retry-After {extra}" if code == 429 and extra else ""
                self.add(doc, lk.pos, "warning", "external-unchecked", f"{url} — {why}({code}{after}): 깨졌다고 단정하지 않음")
            else:
                self.add(doc, lk.pos, "error", "external-broken", f"{url} — 응답 {code}")

    def check_terms(self, doc: Doc) -> None:
        chars = list(doc.masked)
        for lk in doc.links:
            blank_out(chars, *lk.blank)
        for m in HTML_TAG.finditer(doc.masked):
            blank_out(chars, m.start(), m.end())
        prose = "".join(chars)
        for good, variants in self.terms.items():
            for v in variants:
                for m in re.finditer(rf"(?<![A-Za-z0-9_]){re.escape(v)}(?![A-Za-z0-9_])", prose):
                    self.add(doc, m.start(), "warning", "term-variant", f"'{v}' → '{good}'(용어 표기 통일)", good)

    def run(self) -> list[Issue]:
        self.ext: list[tuple[Doc, Link]] = []
        self.linked: set[str] = set()
        for path in self.walk():
            doc, err = read_doc(path, self.root)
            if err:
                self.issues.append(err)
            if doc:
                self.docs[doc.rel] = doc
        self.stats["docs"] = len(self.docs)
        for doc in self.docs.values():
            for line in doc.unclosed:
                self.add(doc, doc.starts[line - 1], "warning", "unclosed-fence",
                         "닫히지 않은 코드 블록 — 문서 끝까지 코드로 보임(아래 제목·링크는 검사하지 못함)")
            for key, d in doc.dups:
                first = doc.defs[key]
                self.add(doc, d.span[0], "warning", "duplicate-definition",
                         f"참조 [{d.text}] 정의가 또 있음 — 먼저 나온 정의(줄 {bisect.bisect_right(doc.starts, first.span[0])})가 쓰임")
            used = set()
            for lk in doc.links:
                self.stats["links"] += lk.kind != "definition"
                if lk.kind in ("ref", "image-ref"):
                    if lk.dest in doc.defs:
                        used.add(lk.dest)
                    else:
                        self.add(doc, lk.span[0], "warning", "undefined-reference",
                                 f"참조 [{lk.dest}]의 정의가 없음 — 링크가 아니라 글자 그대로 보임")
                self.check_dest(doc, lk)
            for key, d in doc.defs.items():
                if key not in used:
                    self.add(doc, d.span[0], "info", "unused-definition", f"쓰이지 않는 참조 정의 [{d.text}]")
            if self.terms:
                self.check_terms(doc)
        for rel, doc in self.docs.items():
            if rel not in self.linked and Path(rel).name.lower() not in ENTRY_NAMES:
                self.add(doc, 0, "warning", "orphan", "다른 문서에서 링크하지 않는 문서(찾아 들어올 길이 없음)")
        self.check_external()
        self.issues.sort(key=lambda x: (x.file, x.line, x.col, x.rule))
        return self.issues

    def fix(self, doc: Doc, lk: Link, new: str, rule: str) -> None:
        assert rule in FIXABLE
        self.fixes[(doc.rel, lk.pos, lk.pos + len(lk.dest))] = (new, rule)

    def patch(self, ignored: set[str] = frozenset()) -> tuple[str, int]:
        """확실한 고침(대소문자·역슬래시·앵커 대소문자·영구 이동·공백 든 주소를 <…>로)만 모은 통합 diff와 고친 곳 수.
        문서 파일은 고치지 않는다."""
        by_file: dict[str, list[tuple[int, int, str]]] = {}
        for (rel, a, b), (new, rule) in self.fixes.items():
            if rule not in ignored:
                by_file.setdefault(rel, []).append((a, b, new))
        out = []
        for rel in sorted(by_file):
            old = self.docs[rel].text
            new = old
            for a, b, rep in sorted(by_file[rel], reverse=True):
                new = new[:a] + rep + new[b:]
            out.extend(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                            fromfile=f"a/{rel}", tofile=f"b/{rel}"))
        return "".join(out), sum(len(v) for v in by_file.values())


def summary(a: Auditor) -> dict:
    count = {lv: sum(1 for i in a.issues if i.level == lv) for lv in LEVEL_KO}
    return {**a.stats, **count}


def format_text(a: Auditor) -> str:
    lines = []
    for i in a.issues:
        s = f"{i.file}:{i.line}:{i.col}  {LEVEL_KO[i.level]}  {i.rule}  {i.message}"
        if i.suggestion:
            s += f"  → 제안: {i.suggestion}"
        lines.append(s)
    s = summary(a)
    ext = (f"외부 {s['external']}개 중 {s['external_checked']}개 주소 확인" if a.external
           else f"외부 {s['external']}개는 확인하지 않음(--external로 확인)")
    lines.append(f"문서 {s['docs']}개 · 링크 {s['links']}개 · {ext} · 오류 {s['error']} · 경고 {s['warning']} · 정보 {s['info']}")
    return "\n".join(lines)


def load_terms(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, list) and all(isinstance(x, str) and x for x in v)
                                             for k, v in data.items()):
        raise ValueError('형식: {"바른 표기": ["다른 표기", ...]}')
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Markdown 문서 묶음의 링크·앵커·참조·이미지·용어 감사")
    ap.add_argument("root", help="감사할 폴더(저장소 뿌리로 봄 — '/'로 시작하는 링크의 기준)")
    ap.add_argument("--terms", help='용어 표기 JSON: {"바른 표기": ["다른 표기", ...]}')
    ap.add_argument("--external", action="store_true", help="외부 링크를 실제로 요청해 확인(기본은 확인하지 않음)")
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--delay", type=float, default=1.0, help="같은 호스트에 다시 요청하기 전 기다릴 초")
    ap.add_argument("--max-external", type=int, default=100)
    ap.add_argument("--max-retry-wait", type=float, default=30.0,
                    help="429·Retry-After를 받은 호스트를 이만큼(초)까지는 기다렸다 다시 묻고, 더 길면 그 호스트는 건너뜀")
    ap.add_argument("--exclude-host", action="append", default=[], metavar="호스트",
                    help="요청하지 않을 호스트(하위 도메인 포함, 여러 번 쓸 수 있음)")
    ap.add_argument("--json", action="store_true", help="결과를 JSON으로")
    ap.add_argument("--diff", metavar="파일", help="확실한 고침만 담은 패치 파일을 UTF-8로 씀(문서는 고치지 않음)")
    ap.add_argument("--strict", action="store_true", help="경고도 실패(종료 코드 1)로")
    ap.add_argument("--ignore-rule", action="append", default=[], metavar="규칙",
                    help="이 규칙의 결과는 빼고 보고(여러 번 쓸 수 있음, 예: --ignore-rule orphan)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"폴더가 없음: {args.root}", file=sys.stderr)
        return 2
    try:
        terms = load_terms(Path(args.terms)) if args.terms else None
    except (OSError, ValueError) as e:
        print(f"용어 파일을 읽지 못함: {e}", file=sys.stderr)
        return 2
    a = Auditor(root, terms, args.external, args.timeout, args.delay, args.max_external, args.max_retry_wait, args.exclude_host)
    a.run()
    a.issues = [i for i in a.issues if i.rule not in set(args.ignore_rule)]
    if args.json:
        print(json.dumps({"summary": summary(a), "issues": [asdict(i) for i in a.issues]}, ensure_ascii=False, indent=1))
    else:
        print(format_text(a))
    if args.diff:
        text, n = a.patch(set(args.ignore_rule))
        Path(args.diff).write_text(text, encoding="utf-8", newline="\n")
        if not args.json:
            print(f"패치: {n}곳 → {args.diff}(문서는 고치지 않음)")
    s = summary(a)
    return 1 if s["error"] or (args.strict and s["warning"]) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
