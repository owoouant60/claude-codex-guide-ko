"""l10ncheck - 한국어·영어 기술 문서의 원문과 번역을 기계적으로 맞춰 보는 도구 (가이드 CR-011 실습 자료, MIT — docs/practice/LICENSE).

무엇을 보나(번역의 '뜻'은 보지 않고, 번역하면서 깨지기 쉬운 것만 본다):
- 구조: ATX 제목(1~6개 #, 수준까지)·펜스 코드 블록·GFM 표(행×열)는 같아야 함(오류), 목록 항목 수(주의), 문단 수(참고).
- 코드: 코드 블록 내용과 인라인 코드(`…`)는 그대로여야 함(오류). 코드 블록에서 주석 줄만 다르면 참고 -
  주석 기호는 정보 문자열(언어 이름)로 정하고(# 또는 //), 언어를 모르거나 #!·#include·#[ 같은 줄이면 코드로 본다.
- 링크·그림 주소(인라인·자동 링크·맨 주소, 문서 안 #앵커는 빼고)와 자리표시자({name}·{0}·%s·%(name)s)는 같아야 함(오류).
- 읽을 때 조합형(NFD) 한글을 완성형(NFC)으로 맞춘다. 목록 안에서 더 들여쓴 펜스도 코드 블록으로 본다.
- 숫자: 본문 숫자가 같아야 함(주의 - 10,000 ↔ 1만처럼 표기만 다를 수 있음).
- 용어집(CSV): term(번역어), dnt(번역하지 않는 이름), pair(한국어 번역에서 처음 나올 때 '한국어(English)' 병기),
  avoid(쓰지 말 말 - 있으면 오류). 영어 용어는 대소문자를 무시해 찾되 용어집과 다르면 참고.
- 번역 안 된 줄: 영어 번역의 본문에 남은 한글(주의), 한국어 번역에 원문과 같은 영어 줄(주의).
- 한국어 조사: 용어집의 한국어 용어 바로 뒤의 을/를·은/는·가·으로/로가 받침과 맞는지(주의).
  받침은 Unicode 한글 음절 분해(TIndex = (글자 - AC00) mod 28, 0이면 받침 없음, 8이면 ㄹ)로 본다.
종료 코드: 0 오류 없음 · 1 오류 있음 · 2 입력 오류(파일 없음·UTF-8 아님·용어집 형식 오류)

    python l10ncheck.py 원문.md 번역.md --from ko --to en --terms terms.csv [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field

ERROR, WARN, NOTE = "오류", "주의", "참고"
LEVELS = [ERROR, WARN, NOTE]
HANGUL = re.compile(r"[가-힣]")


class InputError(Exception):
    """파일이나 용어집을 읽지 못함(종료 코드 2)."""


@dataclass
class Finding:
    level: str
    kind: str
    message: str
    line: int = 0  # 번역 쪽 줄 번호(0이면 문서 전체)


@dataclass
class Block:
    kind: str  # heading·code·table·item·para
    line: int
    text: str
    level: int = 0  # 제목 수준
    info: str = ""  # 코드 블록의 info string
    shape: tuple[int, int] = (0, 0)  # 표의 (데이터 행 수, 열 수)


@dataclass
class Doc:
    lines: list[str]
    blocks: list[Block] = field(default_factory=list)
    prose: list[tuple[int, str]] = field(default_factory=list)  # (줄 번호, 코드 블록 밖 글)
    heading_lines: set[int] = field(default_factory=set)


@dataclass
class Term:
    ko: str
    en: str
    rule: str  # term·dnt·pair
    avoid: list[str]


# ---------- 읽기 ----------

def read_text(path: str) -> str:
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise InputError(f"{path}: 읽지 못함({e.strerror or e})") from None
    try:
        text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as e:
        raise InputError(f"{path}: UTF-8로 읽지 못함({e.start}번째 바이트) - 편집기에서 'UTF-8'로 다시 저장") from None
    return unicodedata.normalize("NFC", text)  # 조합형(NFD) 한글도 완성형으로 맞춤(정규 동등)


def load_terms(path: str | None) -> list[Term]:
    if not path:
        return []
    rows = list(csv.DictReader(read_text(path).splitlines()))
    need = {"ko", "en", "rule"}
    if not rows or not need <= set(rows[0]):
        raise InputError(f"{path}: 머리글에 ko,en,rule이 있어야 함(avoid는 선택)")
    terms = []
    for k, r in enumerate(rows, 2):
        rule = (r.get("rule") or "").strip()
        if rule not in ("term", "dnt", "pair") or not (r.get("ko") or "").strip() or not (r.get("en") or "").strip():
            raise InputError(f"{path}: {k}번째 줄 - ko·en이 비었거나 rule이 term·dnt·pair가 아님")
        avoid = [a.strip() for a in (r.get("avoid") or "").split(";") if a.strip()]
        terms.append(Term(r["ko"].strip(), r["en"].strip(), rule, avoid))
    return terms


FENCE = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")  # 들여쓰기는 parse에서 따짐(보통 0~3칸, 목록 안이면 그만큼 더)
ITEM_LEAD = re.compile(r"^(\s*(?:[-*+]|\d{1,9}[.)])[ \t]+)")
ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])[ \t]+\S")
DELIM_CELL = re.compile(r"^\s*:?-+:?\s*$")


def cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def parse(text: str) -> Doc:
    """마크다운의 일부만 읽는다: 펜스 코드 블록(CommonMark 4.5), ATX 제목(4.2), GFM 표(4.10), 목록 항목, 문단."""
    lines = text.split("\n")
    doc = Doc(lines)
    i = 0
    if lines and lines[0].strip() == "---":  # 머리말(front matter)은 건너뜀
        end = next((k for k in range(1, len(lines)) if lines[k].strip() == "---"), None)
        if end is not None:
            i = end + 1
    para_open = False
    list_indent: int | None = None  # 목록 항목의 글이 시작하는 칸 - 목록 안의 펜스는 이만큼 더 들여쓸 수 있음
    while i < len(lines):
        ln = lines[i]
        m = FENCE.match(ln)
        indent = len(ln) - len(ln.lstrip(" "))
        limit = 3 + (list_indent or 0)
        if m and indent <= limit and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            ch, n = m.group(2)[0], len(m.group(2))
            close = re.compile(r"^ {0," + str(max(3, indent + 3)) + r"}(" + re.escape(ch) + r"{" + str(n) + r",})[ \t]*$")
            body, j = [], i + 1
            while j < len(lines):
                if close.match(lines[j]):
                    break
                body.append(re.sub(r"^ {0," + str(indent) + "}", "", lines[j]))  # 여는 펜스만큼 들여쓰기를 뺌(CommonMark)
                j += 1
            doc.blocks.append(Block("code", i + 1, "\n".join(body), info=m.group(3).strip()))
            i, para_open = j + 1, False
            continue
        if not ln.strip():
            i, para_open = i + 1, False
            continue
        if list_indent is not None and not ITEM.match(ln) and indent < list_indent:
            list_indent = None  # 목록 밖으로 나옴
        h = ATX.match(ln)
        if h:
            list_indent = None
            doc.blocks.append(Block("heading", i + 1, (h.group(2) or "").strip(), level=len(h.group(1))))
            doc.prose.append((i + 1, h.group(2) or ""))
            doc.heading_lines.add(i + 1)
            i, para_open = i + 1, False
            continue
        if "|" in ln and i + 1 < len(lines) and "|" in lines[i + 1] and all(DELIM_CELL.match(c) for c in cells(lines[i + 1])):
            head = cells(ln)
            if len(head) == len(cells(lines[i + 1])):  # 머리글 행과 구분 행의 칸 수가 같아야 표(GFM)
                rows, j = 0, i + 2
                while j < len(lines) and lines[j].strip() and "|" in lines[j] and not FENCE.match(lines[j]):
                    rows += 1
                    j += 1
                doc.blocks.append(Block("table", i + 1, ln, shape=(rows, len(head))))
                for k in range(i, j):
                    if k != i + 1:
                        doc.prose.append((k + 1, lines[k]))
                i, para_open = j, False
                continue
        if ITEM.match(ln):
            doc.blocks.append(Block("item", i + 1, ln.strip()))
            list_indent = len(ITEM_LEAD.match(ln).group(1))
            para_open = True  # 항목 다음 줄(이어지는 글)은 같은 항목
        elif not para_open:
            doc.blocks.append(Block("para", i + 1, ln.strip()))
            para_open = True
        doc.prose.append((i + 1, ln))
        i += 1
    return doc


# ---------- 줄 안의 것 ----------

CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
# 인라인 링크·그림(CommonMark 6.3): 주소는 <…>(빈칸 가능) 또는 짝 맞는 괄호까지 든 꼴, 제목은 "…"·'…'·(…)
LINK = re.compile(r"!?\[([^\]]*)\]\(\s*(?:<([^<>\n]*)>|((?:[^\s()<]|\((?:[^\s()]|\([^\s()]*\))*\))+))?"
                  r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)")
# 자동 링크(CommonMark 6.5): <스킴:…>. 확장 자동 링크(GFM): 줄 처음·빈칸·*_~( 뒤의 http(s):// 또는 www.
AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*)>")
BARE_URL = re.compile(r"(?:^|(?<=[\s*_~(]))(?:https?://|www\.)[^\s<]+")


def link_dest(m: re.Match) -> str:
    return m.group(2) if m.group(2) is not None else (m.group(3) or "")


def bare_urls(s: str) -> list[str]:
    """맨 URL. 끝의 ? ! . , : * _ ~ 는 주소가 아님(GFM), 짝 없는 닫는 괄호도 뺌(이 도구의 단순화)."""
    out = []
    for m in BARE_URL.finditer(s):
        u = m.group(0).rstrip("?!.,:*_~")
        while u.endswith(")") and u.count(")") > u.count("("):
            u = u[:-1].rstrip("?!.,:*_~")
        out.append(u)
    return out
# 자리표시자: str.format의 {이름}·{0}(이중 {{ }}는 글자 그대로), printf 꼴의 %(이름)s·%s·%d(뒤에 영문이 붙으면 낱말로 봄 - 100% done)
PLACEHOLDER = re.compile(r"(?<!\{)\{(?:[A-Za-z_]\w*|\d+)?(?:![rsa])?(?::[^{}]*)?\}(?!\})"
                         r"|%\([A-Za-z_]\w*\)[-#0 +]*\d*(?:\.\d+)?[sdifr]|%[-#0+]?\d*(?:\.\d+)?[sdif](?![A-Za-z])")
# 숫자: 한국어는 숫자 바로 뒤에 단위·조사가 붙으므로(10,000줄·3단계) 한글은 경계로 보지 않음
NUMBER = re.compile(r"(?<![A-Za-z0-9_.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![A-Za-z0-9_])|(?<![A-Za-z0-9_.,])\d+(?:\.\d+)?(?![A-Za-z0-9_])")


def code_spans(s: str) -> list[str]:
    return [m.group(2).strip() if m.group(2).strip() else m.group(2) for m in CODE_SPAN.finditer(s)]


def strip_code(s: str) -> str:
    return CODE_SPAN.sub(" ", s)


def plain(s: str) -> str:
    """인라인 코드와 링크 주소(인라인·자동·맨 URL)를 뺀 글(링크 글자는 남김)."""
    t = LINK.sub(lambda m: " " + m.group(1) + " ", strip_code(s))
    return BARE_URL.sub(" ", AUTOLINK.sub(" ", t))


def collect(doc: Doc) -> dict[str, Counter]:
    out = {"code": Counter(), "link": Counter(), "anchor": Counter(), "ph": Counter(), "num": Counter()}
    for _, s in doc.prose:
        out["code"].update(code_spans(s))
        nocode = strip_code(s)
        for m in LINK.finditer(nocode):
            dest = link_dest(m)
            out["anchor" if dest.startswith("#") else "link"][dest] += 1
        rest = LINK.sub(" ", nocode)
        for m in AUTOLINK.finditer(rest):
            out["link"][m.group(1)] += 1
        rest = AUTOLINK.sub(" ", rest)
        for u in bare_urls(rest):
            out["link"][u] += 1
        text = plain(s)
        out["ph"].update(PLACEHOLDER.findall(text))
        out["num"].update(n.replace(",", "") for n in NUMBER.findall(PLACEHOLDER.sub(" ", text)))
    return out


def diff_counter(a: Counter, b: Counter) -> list[tuple[str, int, int]]:
    return [(k, a[k], b[k]) for k in sorted(set(a) | set(b), key=str) if a[k] != b[k]]


# ---------- 한국어 받침·조사 ----------

def final_index(ch: str) -> int | None:
    """한글 음절의 받침 번호(TIndex). 0 = 받침 없음, 8 = ㄹ(U+11AF). 한글 음절이 아니면 None."""
    code = ord(ch) - 0xAC00
    if 0 <= code < 11172:
        return code % 28
    return None


# (조사, 받침이 있어야 하는가(None=받침 없어야), ㄹ 받침을 '없음'과 같이 보는가)
JOSA_RULES = {"을": "final", "를": "open", "은": "final", "는": "open", "가": "open", "으로": "final_not_l", "로": "open_or_l"}
JOSA_FIX = {"을": "를", "를": "을", "은": "는", "는": "은", "가": "이", "으로": "로", "로": "으로"}


def josa_ok(josa: str, t: int) -> bool:
    rule = JOSA_RULES[josa]
    if rule == "final":
        return t != 0
    if rule == "open":
        return t == 0
    if rule == "final_not_l":
        return t not in (0, 8)
    return t in (0, 8)  # 로: 받침 없음 또는 ㄹ 받침


def check_josa(doc: Doc, terms: list[Term]) -> list[Finding]:
    out = []
    for t in terms:
        if t.rule == "dnt" or not HANGUL.search(t.ko[-1]):
            continue
        last = final_index(t.ko[-1])
        pat = re.compile(r"(?<![가-힣])" + re.escape(t.ko) + r"(으로|로|을|를|은|는|가)(?=[^가-힣]|$|[는도만서써])")
        for ln, s in doc.prose:
            for m in pat.finditer(plain(s)):
                j = m.group(1)
                if j == "로" and m.group(0).endswith("으로"):
                    continue
                if not josa_ok(j, last):
                    out.append(Finding(WARN, "조사", f"'{t.ko}{j}' - 받침에 맞으면 '{t.ko}{JOSA_FIX[j]}'", ln))
    return out


# ---------- 비교 ----------

def find_term(s: str, word: str, english: bool) -> list[re.Match]:
    if english:
        return list(re.finditer(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", s, re.IGNORECASE))
    return list(re.finditer(r"(?<![가-힣])" + re.escape(word), s))


def compare(src: Doc, tgt: Doc, src_lang: str, tgt_lang: str, terms: list[Term]) -> list[Finding]:
    out: list[Finding] = []
    # 구조
    sh = [b for b in src.blocks if b.kind == "heading"]
    th = [b for b in tgt.blocks if b.kind == "heading"]
    if [b.level for b in sh] != [b.level for b in th]:
        k = next((i for i, (a, b) in enumerate(zip(sh, th)) if a.level != b.level), min(len(sh), len(th)))
        near = f"원문 {sh[k].line}번째 줄 '{'#' * sh[k].level} {sh[k].text}'" if k < len(sh) else "원문 끝"
        out.append(Finding(ERROR, "구조", f"제목 {len(sh)}개 → {len(th)}개, 수준이 {k + 1}번째 제목부터 다름({near})",
                           th[k].line if k < len(th) else 0))
    sc = [b for b in src.blocks if b.kind == "code"]
    tc = [b for b in tgt.blocks if b.kind == "code"]
    if len(sc) != len(tc):
        out.append(Finding(ERROR, "구조", f"코드 블록 {len(sc)}개 → {len(tc)}개"))
    for k, (a, b) in enumerate(zip(sc, tc), 1):
        if a.text == b.text and a.info == b.info:
            continue
        if strip_comments(a.text, a.info) == strip_comments(b.text, b.info) and a.info == b.info:
            out.append(Finding(NOTE, "코드", f"{k}번째 코드 블록은 주석 줄만 다름(주석 번역은 팀 규칙에 따름)", b.line))
            continue
        # 주석 줄을 뺀 뒤 처음 다른 줄을 보인다(주석 번역과 코드 변경이 섞여도 바뀐 코드를 가리킴)
        first = next(((x, y) for x, y in zip(strip_comments(a.text, a.info).split("\n"), strip_comments(b.text, b.info).split("\n"))
                      if x != y), None)
        where = f"(주석 줄 빼고): 원문 '{first[0].strip()}' → 번역 '{first[1].strip()}'" if first else " (줄 수가 다름)"
        out.append(Finding(ERROR, "코드", f"{k}번째 코드 블록의 내용이 바뀜{where}", b.line))
    st = [b for b in src.blocks if b.kind == "table"]
    tt = [b for b in tgt.blocks if b.kind == "table"]
    if [b.shape for b in st] != [b.shape for b in tt]:
        out.append(Finding(ERROR, "구조", "표 모양(데이터 행×열)이 다름: " + ", ".join(f"{r}×{c}" for r, c in (b.shape for b in st))
                           + " → " + (", ".join(f"{r}×{c}" for r, c in (b.shape for b in tt)) or "표 없음"),
                           tt[0].line if tt else 0))
    si, ti = sum(b.kind == "item" for b in src.blocks), sum(b.kind == "item" for b in tgt.blocks)
    if si != ti:
        out.append(Finding(WARN, "구조", f"목록 항목 {si}개 → {ti}개"))
    sp, tp = sum(b.kind == "para" for b in src.blocks), sum(b.kind == "para" for b in tgt.blocks)
    if sp != tp:
        out.append(Finding(NOTE, "구조", f"문단 {sp}개 → {tp}개(나누거나 합쳤을 수 있음)"))
    # 줄 안의 것
    a, b = collect(src), collect(tgt)
    for key, level, label in (("code", ERROR, "인라인 코드"), ("link", ERROR, "링크·그림 주소"), ("ph", ERROR, "자리표시자"),
                              ("num", WARN, "숫자")):
        for k, x, y in diff_counter(a[key], b[key]):
            hint = " - 표기만 달라졌을 수 있음(예: 10,000 ↔ 1만)" if key == "num" else ""
            out.append(Finding(level, label, f"'{k}' 원문 {x}번 → 번역 {y}번{hint}", line_of(tgt, k) if y else 0))
    if a["anchor"] or b["anchor"]:
        out.append(Finding(NOTE, "앵커", f"문서 안 #앵커 링크 {sum(a['anchor'].values())}개 → {sum(b['anchor'].values())}개"
                           " - 제목을 번역하면 앵커가 바뀌므로 링크 감사(CR-016)로 따로 확인"))
    # 번역 안 된 줄
    src_lines = {s.strip() for _, s in src.prose if s.strip()}
    for ln, s in tgt.prose:
        text = plain(s)
        if tgt_lang == "en" and HANGUL.search(text):
            left = re.search(r"[가-힣][가-힣 ]*", text).group(0).strip()
            out.append(Finding(WARN, "번역 안 됨", f"한글이 남음: '{left[:40]}'", ln))
        elif tgt_lang == "ko" and s.strip() in src_lines and len(re.findall(r"[A-Za-z]+", text)) >= 3:
            out.append(Finding(WARN, "번역 안 됨", f"원문과 같은 줄: '{s.strip()[:40]}'", ln))
    # 용어집
    stext = "\n".join(plain(s) for _, s in src.prose)
    ttext = "\n".join(plain(s) for _, s in tgt.prose)
    tbody = "\n".join(plain(s) for ln, s in tgt.prose if ln not in tgt.heading_lines)  # 병기는 본문에서 처음 나올 때(제목 빼고)
    for t in terms:
        sword, tword = (t.ko, t.en) if src_lang == "ko" else (t.en, t.ko)
        n_src = len(find_term(stext, sword, src_lang == "en"))
        hits = find_term(ttext, tword, tgt_lang == "en")
        for bad in t.avoid:
            if find_term(ttext, bad, tgt_lang == "en" and not HANGUL.search(bad)):
                out.append(Finding(ERROR, "용어", f"쓰지 말 말 '{bad}'가 있음 - '{tword}'로", line_of(tgt, bad)))
        if n_src and not hits:
            out.append(Finding(WARN, "용어", f"원문의 '{sword}'({n_src}번)에 맞는 '{tword}'가 번역에 없음"))
        elif t.rule == "dnt" and n_src and len(hits) != n_src:
            out.append(Finding(WARN, "용어", f"번역하지 않는 이름 '{tword}' 원문 {n_src}번 → 번역 {len(hits)}번"))
        if tgt_lang == "en":
            odd = sorted({m.group(0) for m in hits if m.group(0) != tword})
            if odd:
                out.append(Finding(NOTE, "대소문자", f"{', '.join(repr(o) for o in odd)} → 용어집은 '{tword}'(같은 대소문자로)",
                                   line_of(tgt, odd[0])))
        body_hits = find_term(tbody, tword, False) if tgt_lang == "ko" and t.rule == "pair" else []
        if body_hits:
            first = body_hits[0]
            tail = tbody[first.end():first.end() + len(t.en) + 4]
            if not re.match(r"\s*\(\s*" + re.escape(t.en) + r"\s*\)", tail, re.IGNORECASE):
                out.append(Finding(WARN, "병기", f"'{t.ko}'가 본문에 처음 나올 때 원어를 함께 적지 않음 - '{t.ko}({t.en})'",
                                   line_of(tgt, t.ko, body=True)))
    if tgt_lang == "ko":
        out += check_josa(tgt, terms)
    return sorted(out, key=lambda f: (LEVELS.index(f.level), f.line))


# 주석 줄 기호는 코드 블록의 정보 문자열(언어 이름)로 정한다. 모르는 언어·언어 없음이면 주석으로 낮추지 않는다.
HASH_LANGS = {"python", "py", "bash", "sh", "shell", "zsh", "powershell", "ps1", "pwsh", "yaml", "yml", "toml", "ruby", "rb", "r"}
SLASH_LANGS = {"js", "javascript", "jsx", "ts", "typescript", "tsx", "java", "c", "cpp", "c++", "cs", "csharp", "go", "rust", "rs",
               "swift", "kotlin", "kt"}
# #로 시작해도 코드인 줄(전처리 지시문·Rust 속성·셔뱅) - 언어와 상관없이 코드로 본다
CODE_LIKE = re.compile(r"^\s*#(?:!|\[|(?:include|define|undef|pragma|if|ifdef|ifndef|elif|else|endif|region|endregion)\b)")


def comment_prefix(info: str) -> str | None:
    lang = info.split()[0].lower() if info.split() else ""
    if lang in HASH_LANGS:
        return "#"
    if lang in SLASH_LANGS:
        return "//"
    return None  # 모르는 언어·언어 없음: 주석으로 낮추지 않음


def strip_comments(code: str, info: str) -> str:
    prefix = comment_prefix(info)
    if prefix is None:
        return code
    return "\n".join(ln for ln in code.split("\n") if not ln.lstrip().startswith(prefix) or CODE_LIKE.match(ln))


def line_of(doc: Doc, needle: str, body: bool = False) -> int:
    for ln, s in doc.prose:
        if body and ln in doc.heading_lines:
            continue
        if needle in s or needle.lower() in s.lower():
            return ln
    return 0


def summary(doc: Doc) -> str:
    kinds = Counter(b.kind for b in doc.blocks)
    tables = [b.shape for b in doc.blocks if b.kind == "table"]
    return (f"제목 {kinds['heading']} · 목록 {kinds['item']} · 문단 {kinds['para']} · 코드 블록 {kinds['code']} · 표 "
            + (", ".join(f"{r}×{c}" for r, c in tables) or "0"))


def exit_code(findings: list[Finding]) -> int:
    return 1 if any(f.level == ERROR for f in findings) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="한국어·영어 기술 문서 번역 점검(구조·코드·링크·자리표시자·숫자·용어·조사)")
    ap.add_argument("source")
    ap.add_argument("target")
    ap.add_argument("--from", dest="src_lang", choices=["ko", "en"], required=True)
    ap.add_argument("--to", dest="tgt_lang", choices=["ko", "en"], required=True)
    ap.add_argument("--terms")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.src_lang == a.tgt_lang:
            raise InputError("--from과 --to가 같음")
        terms = load_terms(a.terms)
        src, tgt = parse(read_text(a.source)), parse(read_text(a.target))
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    findings = compare(src, tgt, a.src_lang, a.tgt_lang, terms)
    if a.json:
        print(json.dumps({"source": summary(src), "target": summary(tgt), "findings": [asdict(f) for f in findings],
                          "exit_code": exit_code(findings)}, ensure_ascii=False, indent=1))
        return exit_code(findings)
    print(f"원문({a.src_lang}): {summary(src)}")
    print(f"번역({a.tgt_lang}): {summary(tgt)}")
    if not findings:
        print("(알릴 것 없음)")
    for f in findings:
        where = f"{f.line}번째 줄 " if f.line else ""
        print(f"[{f.level}] {f.kind}: {where}{f.message}")
    counts = Counter(f.level for f in findings)
    print(f"결과: 오류 {counts[ERROR]} · 주의 {counts[WARN]} · 참고 {counts[NOTE]}"
          + (" - 고친 뒤 다시 점검" if counts[ERROR] else ""))
    return exit_code(findings)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
