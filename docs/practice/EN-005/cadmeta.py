"""EN-005 CAD 파일 메타데이터 검사 (MIT — docs/practice/LICENSE).

STEP(ISO 10303-21, 'Part 21') 파일의 머리 구역과 길이 단위, ASCII DXF 파일의 HEADER 변수를 읽어
밖으로 보내기 전에 확인할 것(작성자·조직, 단위, 스키마·판, 날짜, 경로)을 보고한다. Python 표준 라이브러리만 쓴다.

    python cadmeta.py check 파일이나_폴더... [--policy 정책.json] [--internal] [--json] [--encoding utf-8]
    python cadmeta.py redact 원본.step 새파일.step     # 작성자·조직·승인자 칸을 비운 사본(원본은 그대로)
    python cadmeta.py jdate 2451544.91568287           # DXF 날짜 값(줄리안 날짜) → 날짜·시각

종료 코드: 0 경고 없음 · 1 경고 있음(정책·공유 전 확인) · 2 입력·형식 오류
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

STEP_EXT = {".stp", ".step", ".p21"}
DXF_EXT = {".dxf"}
DEFAULT_POLICY = {"length_unit": "mm", "step_schemas": [], "dxf_min_version": "AC1015"}

# Autodesk DXF Reference — HEADER Section Group Codes($ACADVER·$INSUNITS·$MEASUREMENT)의 표
ACADVER = {"AC1006": "R10", "AC1009": "R11·R12", "AC1012": "R13", "AC1014": "R14", "AC1015": "AutoCAD 2000",
           "AC1018": "AutoCAD 2004", "AC1021": "AutoCAD 2007", "AC1024": "AutoCAD 2010", "AC1027": "AutoCAD 2013",
           "AC1032": "AutoCAD 2018"}
INSUNITS = {0: ("Unitless", None), 1: ("Inches", "inch"), 2: ("Feet", "feet"), 3: ("Miles", "mile"), 4: ("Millimeters", "mm"),
            5: ("Centimeters", "cm"), 6: ("Meters", "m"), 7: ("Kilometers", "km"), 8: ("Microinches", "microinch"),
            9: ("Mils", "mil"), 10: ("Yards", "yard"), 11: ("Angstroms", "angstrom"), 12: ("Nanometers", "nm"),
            13: ("Microns", "um"), 14: ("Decimeters", "dm"), 15: ("Decameters", "dam"), 16: ("Hectometers", "hm"),
            17: ("Gigameters", "Gm"), 18: ("Astronomical units", "au"), 19: ("Light years", "ly"), 20: ("Parsecs", "pc"),
            21: ("US Survey Feet", "us-ft"), 22: ("US Survey Inch", "us-in"), 23: ("US Survey Yard", "us-yd"),
            24: ("US Survey Mile", "us-mi")}
DXF_DATES = {"$TDCREATE": "만든 때, 현지 시각", "$TDUCREATE": "만든 때, 세계 시각",
             "$TDUPDATE": "마지막 저장, 현지 시각", "$TDUUPDATE": "마지막 저장, 세계 시각"}
DXF_PATHLIKE = ("$PROJECTNAME", "$HYPERLINKBASE", "$MENU")
# STEP Tools의 EXPRESS 문서(si_prefix·si_unit_name): 접두어 + metre
SI_PREFIX = {None: "m", "MILLI": "mm", "CENTI": "cm", "DECI": "dm", "KILO": "km", "MICRO": "um", "NANO": "nm"}
# STEP Tools의 EXPRESS 문서(step_merged_ap_schema): 사람·조직·주소(이름·전화·전자우편 등)를 적는 레코드
PEOPLE = {"PERSON": "사람", "ORGANIZATION": "조직", "ADDRESS": "주소", "PERSONAL_ADDRESS": "개인 주소",
          "ORGANIZATIONAL_ADDRESS": "조직 주소", "PERSON_AND_ORGANIZATION_ADDRESS": "사람·조직 주소"}
TIME_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}(:?\d{2})?)?")


class InputError(Exception):
    """읽을 수 없는 파일·형식 오류(종료 코드 2)."""


@dataclass
class Finding:
    level: str  # 경고 · 참고
    field: str
    message: str


@dataclass
class Report:
    path: str
    kind: str
    info: dict = field(default_factory=dict)
    findings: list = field(default_factory=list)
    error: str | None = None

    def add(self, level: str, fld: str, message: str) -> None:
        self.findings.append(Finding(level, fld, message))

    @property
    def warnings(self) -> int:
        return sum(f.level == "경고" for f in self.findings)


# ---------------------------------------------------------------- STEP (Part 21)

@dataclass(frozen=True)
class Enum:
    name: str


@dataclass(frozen=True)
class Ref:
    id: int


DERIVED = "*"


def blank_comments(text: str) -> str:
    """문자열 밖의 /* … */ 주석을 같은 길이의 공백으로 바꾼다(줄바꿈은 남겨 위치가 그대로)."""
    out = list(text)
    i, n, in_str = 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            if c == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if c == "'":
            in_str = True
            i += 1
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise InputError("주석이 닫히지 않음(/* 다음에 */ 없음)")
            for k in range(i, j + 2):
                if out[k] not in "\r\n":
                    out[k] = " "
            i = j + 2
            continue
        i += 1
    if in_str:
        raise InputError("문자열이 닫히지 않음(' 짝이 맞지 않음)")
    return "".join(out)


def statements(text: str) -> list[tuple[str, int, int]]:
    """문자열 밖의 ; 로 나눈 문장과 그 위치(앞뒤 공백을 뺀 시작·끝)."""
    result, start, in_str, i, n = [], 0, False, 0, len(text)
    while i < n:
        c = text[i]
        if c == "'":
            if in_str and i + 1 < n and text[i + 1] == "'":
                i += 2
                continue
            in_str = not in_str
        elif c == ";" and not in_str:
            seg = text[start:i]
            s = start + (len(seg) - len(seg.lstrip()))
            e = start + len(seg.rstrip())
            result.append((text[s:e], s, e))
            start = i + 1
        i += 1
    tail = text[start:].strip()
    if tail:
        result.append((tail, -1, -1))  # ; 로 끝나지 않은 나머지
    return result


def decode_string(raw: str) -> str:
    """Part 21 문자열(따옴표 안) → 글자. '' · \\\\ · \\X2\\ · \\X4\\ · \\X\\ · \\S\\ 를 푼다."""
    out, i, n = [], 0, len(raw)
    while i < n:
        c = raw[i]
        if c == "'":
            if raw.startswith("''", i):
                out.append("'")
                i += 2
                continue
            raise InputError("문자열 안의 ' 는 '' 로 적어야 함")
        if c != "\\":
            out.append(c)
            i += 1
            continue
        if raw.startswith("\\\\", i):
            out.append("\\")
            i += 2
        elif raw.startswith(("\\X2\\", "\\X4\\"), i):
            width = 4 if raw[i + 2] == "2" else 8  # \X2\ 는 16비트(4자리), \X4\ 는 32비트(8자리)
            end = raw.find("\\X0\\", i + 4)
            hexs = raw[i + 4:end] if end >= 0 else ""
            if end < 0 or not hexs or len(hexs) % width or not re.fullmatch(r"[0-9A-Fa-f]+", hexs):
                raise InputError(f"{raw[i:i + 4]} 다음에는 {width}자리 16진수가 이어지고 \\X0\\ 로 끝나야 함")
            out.extend(chr(int(hexs[k:k + width], 16)) for k in range(0, len(hexs), width))
            i = end + 4
        elif raw.startswith("\\X\\", i):
            h = raw[i + 3:i + 5]
            if not re.fullmatch(r"[0-9A-Fa-f]{2}", h):
                raise InputError("\\X\\ 다음에는 16진수 2자리가 와야 함")
            out.append(chr(int(h, 16)))
            i += 5
        elif raw.startswith("\\S\\", i) and i + 3 < n:
            out.append(chr(ord(raw[i + 3]) + 128))  # 기본 ISO 8859-1 기준
            i += 4
        else:
            raise InputError(f"이 도구가 다루지 않는 제어 지시: {raw[i:i + 4]!r}")
    return "".join(out)


class Parser:
    """Part 21 레코드(KEYWORD(값, …))와 값을 읽는 작은 파서."""

    NUM = re.compile(r"[+-]?\d+(\.\d*)?([Ee][+-]?\d+)?")

    def __init__(self, text: str):
        self.t, self.i = text, 0

    def ws(self) -> None:
        while self.i < len(self.t) and self.t[self.i].isspace():
            self.i += 1

    def peek(self) -> str:
        self.ws()
        return self.t[self.i] if self.i < len(self.t) else ""

    def expect(self, ch: str) -> None:
        if self.peek() != ch:
            raise InputError(f"'{ch}'가 와야 할 곳에 {self.t[self.i:self.i + 12]!r}")
        self.i += 1

    def keyword(self) -> str:
        self.ws()
        m = re.compile(r"!?[A-Za-z_][A-Za-z0-9_]*").match(self.t, self.i)
        if not m:
            raise InputError(f"이름이 와야 할 곳에 {self.t[self.i:self.i + 12]!r}")
        self.i = m.end()
        return m.group().upper()

    def record(self) -> tuple[str, list, list[tuple[int, int]]]:
        name = self.keyword()
        params, spans = self.params()
        return name, params, spans

    def params(self) -> tuple[list, list[tuple[int, int]]]:
        self.expect("(")
        vals, spans = [], []
        if self.peek() == ")":
            self.i += 1
            return vals, spans
        while True:
            self.ws()
            s = self.i
            vals.append(self.value())
            spans.append((s, self.i))
            c = self.peek()
            self.i += 1
            if c == ")":
                return vals, spans
            if c != ",":
                raise InputError(f"',' 나 ')' 가 와야 할 곳에 {c!r}")

    def value(self):
        c = self.peek()
        if c == "'":
            j = self.i + 1
            while True:
                j = self.t.find("'", j)
                if j < 0:
                    raise InputError("문자열이 닫히지 않음")
                if self.t.startswith("''", j):
                    j += 2
                    continue
                break
            raw, self.i = self.t[self.i + 1:j], j + 1
            return decode_string(raw)
        if c == "(":
            return self.params()[0]
        if c in "$*":
            self.i += 1
            return None if c == "$" else DERIVED
        if c == ".":
            j = self.t.find(".", self.i + 1)
            name, self.i = self.t[self.i + 1:j], j + 1
            return Enum(name.upper())
        if c == "#":
            m = re.compile(r"#(\d+)").match(self.t, self.i)
            self.i = m.end()
            return Ref(int(m.group(1)))
        if c == '"':
            j = self.t.find('"', self.i + 1)
            val, self.i = self.t[self.i:j + 1], j + 1
            return val
        m = self.NUM.match(self.t, self.i)
        if m and m.group():
            self.i = m.end()
            return float(m.group()) if any(ch in m.group() for ch in ".Ee") else int(m.group())
        name = self.keyword()  # 형식이 붙은 값: LENGTH_MEASURE(25.4)
        return (name, self.params()[0])


STEP_STRING = re.compile(r"'(?:[^']|'')*'")


def record_names(body: str) -> set[str]:
    """'#id=' 뒤 내용에서 레코드 이름만(대문자): '=' 바로 뒤의 이름, 복합 인스턴스 (A()B()) 안의 이름. 글자 값 안의 말은 빼고 본다."""
    bare = STEP_STRING.sub("''", body).strip()
    want, depth, names = (1 if bare.startswith("(") else 0), 0, set()
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[()]", bare):
        if tok == "(":
            depth += 1
        elif tok == ")":
            depth -= 1
        elif depth == want:
            names.add(tok.upper())
    return names


def parse_body(body: str) -> list[tuple[str, list]]:
    """'#id=' 뒤의 내용 → [(이름, 값들)]. 복합 인스턴스 (A()B()…)는 여러 개."""
    p = Parser(body)
    if p.peek() == "(":
        p.i += 1
        recs = []
        while p.peek() != ")":
            name, vals, _ = p.record()
            recs.append((name, vals))
        p.i += 1
    else:
        name, vals, _ = p.record()
        recs = [(name, vals)]
    if p.peek():
        raise InputError(f"레코드 뒤에 남은 글자: {body[p.i:p.i + 12]!r}")
    return recs


def strings_in(vals) -> list[str]:
    found = []
    for v in vals:
        if isinstance(v, str) and v is not DERIVED and not v.startswith('"'):
            found.append(v)
        elif isinstance(v, list):
            found += strings_in(v)
        elif isinstance(v, tuple):
            found += strings_in(v[1])
    return found


def refs_in(vals) -> list[int]:
    found = []
    for v in vals:
        if isinstance(v, Ref):
            found.append(v.id)
        elif isinstance(v, list):
            found += refs_in(v)
        elif isinstance(v, tuple):
            found += refs_in(v[1])
    return found


def read_text(data: bytes, encoding: str, rep: Report) -> tuple[str, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        rep.add("참고", "인코딩", "파일 앞에 UTF-8 BOM이 있음(이 도구는 건너뛰고 읽음)")
        data = data[3:]
    try:
        return data.decode(encoding), encoding
    except UnicodeDecodeError as e:
        m = re.search(rb"\$DWGCODEPAGE[ \t]*\r?\n[ \t]*3[ \t]*\r?\n([^\r\n]*)", data)
        hint = f" · $DWGCODEPAGE = {m.group(1).decode('latin-1').strip()}" if m else ""
        raise InputError(f"{encoding}로 읽지 못함(바이트 {e.start}){hint} - --encoding 으로 파일의 인코딩을 지정(예: cp949)") from None


def parse_step(text: str) -> dict:
    stm = statements(blank_comments(text))
    words = [s for s, _, _ in stm]
    if not words or words[0] != "ISO-10303-21":
        raise InputError("첫 문장이 ISO-10303-21; 이 아님")
    if "END-ISO-10303-21" not in words:
        raise InputError("END-ISO-10303-21; 이 없음(파일이 잘렸을 수 있음)")
    if len(words) < 2 or words[1] != "HEADER":
        raise InputError("ISO-10303-21; 다음에 HEADER; 가 없음")
    try:
        h_end = words.index("ENDSEC", 2)
    except ValueError:
        raise InputError("HEADER 구역이 ENDSEC; 로 닫히지 않음") from None
    header = []
    for s, a, b in stm[2:h_end]:
        name, vals, spans = Parser(s).record()
        header.append((name, vals, spans, a, b))
    names = [h[0] for h in header]
    if names[:3] != ["FILE_DESCRIPTION", "FILE_NAME", "FILE_SCHEMA"]:
        raise InputError(f"머리 구역은 FILE_DESCRIPTION, FILE_NAME, FILE_SCHEMA 순서여야 함(지금: {', '.join(names[:3]) or '없음'})")
    fd, fn, fs = header[0][1], header[1][1], header[2][1]
    if len(fd) != 2 or len(fn) != 7 or len(fs) != 1:
        raise InputError("머리 구역 레코드의 값 개수가 맞지 않음(FILE_DESCRIPTION 2 · FILE_NAME 7 · FILE_SCHEMA 1)")
    units, conv_bases, people, end_idx = {}, set(), [], words.index("END-ISO-10303-21")
    data_from = h_end + 1
    for s, _, _ in stm[data_from:end_idx]:
        m = re.match(r"#(\d+)\s*=\s*(.*)\Z", s, re.S)
        if not m:
            continue
        names = record_names(m.group(2))  # 글자 값에 'ADDRESS' 같은 말이 있어도 그 레코드는 읽지 않음(검토 참고)
        if "LENGTH_UNIT" not in names and not names & PEOPLE.keys():
            continue
        recs = dict(parse_body(m.group(2)))
        iid = int(m.group(1))
        hit = [n for n in recs if n in PEOPLE]
        if hit:
            texts = [t for n in hit for t in strings_in(recs[n]) if t.strip()]
            if texts:  # 사람·조직·주소 레코드에 글자 값(이름·전화·전자우편 등)이 있음
                people.append((iid, hit, texts))
        if "LENGTH_UNIT" not in recs:
            continue
        if "SI_UNIT" in recs:
            prefix, name = (recs["SI_UNIT"] + [None, None])[:2]
            p = prefix.name if isinstance(prefix, Enum) else None
            if isinstance(name, Enum) and name.name == "METRE" and p in SI_PREFIX:
                units[iid] = SI_PREFIX[p]
            else:
                units[iid] = f"{p or ''}{name.name if isinstance(name, Enum) else name}"
        elif "CONVERSION_BASED_UNIT" in recs:
            vals = recs["CONVERSION_BASED_UNIT"]
            units[iid] = str(vals[0]).upper() if vals else "?"
            conv_bases.update(r for r in refs_in(vals[1:]))
        else:
            units[iid] = "알 수 없는 꼴"
    data_text = text[stm[h_end][2]:]
    return {"fd": fd, "fn": fn, "fs": fs, "fn_record": header[1], "units": units, "conv_refs": conv_bases, "people": people,
            "statements": {int(m.group(1)): s for s, _, _ in stm[data_from:end_idx]
                           if (m := re.match(r"#(\d+)\s*=", s))}, "data_sha256": hashlib.sha256(data_text.encode("utf-8")).hexdigest()}


def length_units(parsed: dict) -> tuple[dict, dict]:
    """(후보, 환산 기준). 환산 단위(INCH 등)의 환산 값만 가리키는 SI 단위는 '환산 기준'으로 따로 둔다.
    그 단위를 다른 문장(예: GLOBAL_UNIT_ASSIGNED_CONTEXT)도 가리키면 모델의 단위일 수 있어 후보에 남긴다."""
    units, base, conv = dict(parsed["units"]), {}, set(parsed["conv_refs"])
    referrers: dict[int, set[int]] = {}
    for sid, stmt in parsed["statements"].items():
        for rid in {int(x) for x in re.findall(r"#(\d+)", stmt.split("=", 1)[-1])}:
            referrers.setdefault(rid, set()).add(sid)
    for ref in conv:  # 환산 값 인스턴스(#n)가 가리키는 길이 단위
        stmt = parsed["statements"].get(ref, "")
        for rid in [int(x) for x in re.findall(r"#(\d+)", stmt.split("=", 1)[-1])]:
            if rid in units and referrers.get(rid, set()) <= conv:  # 환산 값 말고는 가리키는 곳이 없을 때만
                base[rid] = units.pop(rid)
    return units, base


def check_step(rep: Report, text: str, policy: dict, external: bool) -> None:
    p = parse_step(text)
    desc, level = p["fd"]
    name, stamp, author, org, prep, origin, auth = p["fn"]
    schemas = [str(s) for s in p["fs"][0]]
    schema_names = [s.split("{")[0].strip() for s in schemas]
    rep.info.update({"이름": name, "만든 때": stamp, "스키마": ", ".join(schemas), "구현 수준": level})
    if level == "2;1":
        rep.add("참고", "구현 수준", "'2;1'은 문서상 제1판 적합성 등급 1을 뜻함(옛 파일)")
    if not TIME_STAMP.fullmatch(str(stamp or "")):
        rep.add("경고", "time_stamp", f"ISO 8601 확장 형식(예: 2026-11-29T10:00:00+09:00)이 아님: {stamp!r}")
    people = [("author", author, "사람 이름과 우편 주소를 적는 칸"), ("organization", org, "작성자가 속한 조직을 적는 칸"),
              ("authorization", auth, "보내기를 승인한 사람의 이름과 우편 주소를 적는 칸")]
    for fld, val, what in people:
        vals = [str(v) for v in (val if isinstance(val, list) else [val]) if v not in (None, DERIVED) and str(v).strip()]
        if vals:
            rep.add("경고" if external else "참고", fld, f"{what}(문서)에 값이 있음: {' / '.join(vals)}")
    for fld, val in (("preprocessor_version", prep), ("originating_system", origin)):
        if val and str(val).strip():
            rep.add("참고", fld, f"만든 프로그램이 드러남: {val}")
    for iid, kinds, texts in p["people"]:
        what = "·".join(PEOPLE[k] for k in kinds)
        rep.add("경고" if external else "참고", "DATA 사람·조직",
                f"#{iid} {'·'.join(kinds)}({what} 레코드)에 값이 있음: {' / '.join(texts)[:120]} - redact는 DATA 구역을 바꾸지 않음")
    if re.search(r"[\\/]|^[A-Za-z]:", str(name or "")):
        rep.add("경고" if external else "참고", "name", f"파일 이름 칸에 경로가 들어 있음: {name}")
    allowed = policy.get("step_schemas") or []
    for s in schema_names:
        if allowed and s not in allowed:
            rep.add("경고", "스키마", f"{s}이(가) 정책 목록({', '.join(allowed)})에 없음")
    units, base = length_units(p)
    shown = sorted(set(units.values()))
    rep.info["길이 단위"] = ", ".join(f"{u} (#{i})" for i, u in sorted(units.items())) or "없음"
    if base:
        rep.info["환산 기준"] = ", ".join(f"{u} (#{i})" for i, u in sorted(base.items()))
    want = policy.get("length_unit")
    if not units:
        rep.add("경고", "길이 단위", "LENGTH_UNIT을 찾지 못함 - 받는 쪽과 단위를 따로 확인")
    elif len(shown) > 1:
        rep.add("경고", "길이 단위", f"길이 단위 후보가 여럿({', '.join(shown)}) - 이 도구는 어느 것이 모델의 단위인지 판단하지 않음")
    elif want and shown[0].lower() != want.lower():
        rep.add("경고", "길이 단위", f"{shown[0]} - 정책 단위 {want}와 다름")
    rep.info["DATA SHA-256"] = p["data_sha256"][:16]


# ---------------------------------------------------------------- DXF

def julian_to_datetime(value: float) -> datetime:
    """DXF 날짜 값 → 날짜·시각. 문서의 예(2451544.91568287 = 1999-12-31 21:58:35)에 맞춰
    정수 부분은 날짜(줄리안 날짜), 소수 부분은 그날 자정부터 지난 시간으로 본다."""
    if not math.isfinite(value) or not 1721426 <= value < 5373485:  # 1년 1월 1일 ~ 9999년 12월 31일
        raise ValueError("날짜 값이 아님")
    days = int(value)
    if days < 1721426:
        raise ValueError("날짜 값이 아님")
    d = date.fromordinal(days - 1721425)
    return datetime(d.year, d.month, d.day) + timedelta(seconds=round((value - days) * 86400))


def parse_dxf(text: str) -> tuple[dict, list[str]]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
    if len(lines) % 2:
        raise InputError(f"줄 수가 홀수({len(lines)}) - 그룹 코드와 값이 짝을 이루지 않음")
    pairs = []
    for k in range(0, len(lines), 2):
        code = lines[k].strip()
        if not re.fullmatch(r"-?\d+", code):
            raise InputError(f"{k + 1}번째 줄: 그룹 코드가 정수가 아님({code[:20]!r})")
        pairs.append((int(code), lines[k + 1]))
    if not pairs or pairs[-1][0] != 0 or pairs[-1][1].strip() != "EOF":
        raise InputError("끝에 0 / EOF 가 없음(파일이 잘렸을 수 있음)")
    header, sections, i = {}, [], 0
    while i < len(pairs):
        code, val = pairs[i]
        if code == 0 and val.strip() == "SECTION":
            if i + 1 >= len(pairs) or pairs[i + 1][0] != 2:
                raise InputError("SECTION 다음에 2 / 구역 이름이 없음")
            sec = pairs[i + 1][1].strip()
            sections.append(sec)
            i += 2
            var = None
            while i < len(pairs) and not (pairs[i][0] == 0 and pairs[i][1].strip() == "ENDSEC"):
                if pairs[i][0] == 0 and pairs[i][1].strip() in ("SECTION", "EOF"):
                    raise InputError(f"{sec} 구역이 ENDSEC 로 닫히지 않음")
                if sec == "HEADER":
                    c, v = pairs[i]
                    if c == 9:
                        var = v.strip()
                        header[var] = []
                    elif var is not None:
                        header[var].append((c, v))
                i += 1
            if i >= len(pairs):
                raise InputError(f"{sec} 구역이 ENDSEC 로 닫히지 않음")
        i += 1
    return header, sections


def first(header: dict, var: str):
    vals = header.get(var)
    return vals[0][1].strip() if vals else None


def check_dxf(rep: Report, text: str, policy: dict, external: bool) -> None:
    header, sections = parse_dxf(text)
    rep.info["구역"] = ", ".join(sections) or "없음"
    if "HEADER" not in sections:
        rep.add("경고", "HEADER", "HEADER 구역이 없음(문서상 생략 가능) - 판·단위를 알 수 없음")
        return
    ver = first(header, "$ACADVER")
    rep.info["$ACADVER"] = f"{ver} ({ACADVER.get(ver, '표에 없는 값')})" if ver else "없음"
    minimum = policy.get("dxf_min_version")
    if ver and minimum and re.fullmatch(r"AC\d+", ver) and int(ver[2:]) < int(minimum[2:]):
        rep.add("경고", "$ACADVER", f"{ver}({ACADVER.get(ver, '?')})는 정책의 최소 판 {minimum}({ACADVER.get(minimum, '?')})보다 오래됨")
    ins = first(header, "$INSUNITS")
    want = policy.get("length_unit")
    if ins is not None:
        label, unit = INSUNITS.get(int(ins), ("표에 없는 값", None)) if re.fullmatch(r"-?\d+", ins) else ("정수가 아님", None)
        rep.info["$INSUNITS"] = f"{ins} = {label}"
        if want and (unit or "").lower() != want.lower():
            rep.add("경고", "$INSUNITS", f"{ins} = {label} - 정책 단위 {want}와 다름(문서: DesignCenter 블록의 기본 단위)")
    else:
        rep.add("경고", "$INSUNITS", "없음 - 받는 쪽과 단위를 따로 확인")
    meas = first(header, "$MEASUREMENT")
    if meas is not None:
        rep.info["$MEASUREMENT"] = {"0": "0 = English", "1": "1 = Metric"}.get(meas, meas)
        if want in ("mm", "cm", "m") and meas == "0":
            rep.add("참고", "$MEASUREMENT", "0 = English(영국식) - 미터 단위 정책과 다름")
    for var, what in DXF_DATES.items():
        v = first(header, var)
        if v is not None:
            try:
                rep.info[var] = f"{julian_to_datetime(float(v)):%Y-%m-%d %H:%M:%S} ({what})"
            except ValueError:
                rep.add("참고", var, f"날짜로 읽지 못함: {v}")
    for var in ("$FINGERPRINTGUID", "$VERSIONGUID"):
        v = first(header, var)
        if v:
            rep.add("참고", var, f"도면을 구별하는 값(문서) - 공유하면 같은 도면임을 알 수 있음: {v}")
    for var in DXF_PATHLIKE:
        v = first(header, var)
        if v and re.search(r"[\\/:]", v):
            rep.add("경고" if external else "참고", var, f"경로가 들어 있음: {v}")
    cp = first(header, "$DWGCODEPAGE")
    if cp:
        rep.info["$DWGCODEPAGE"] = cp


# ---------------------------------------------------------------- 공통

def kind_of(path: Path, data: bytes) -> str:
    if data.startswith(b"AutoCAD Binary DXF"):
        raise InputError("바이너리 DXF(문서: 'AutoCAD Binary DXF'로 시작)는 읽지 않음 - CAD 프로그램에서 ASCII DXF로 저장")
    if path.suffix.lower() in STEP_EXT:
        return "STEP"
    if path.suffix.lower() in DXF_EXT:
        return "DXF"
    raise InputError(f"확장자 {path.suffix or '(없음)'}는 다루지 않음(.stp .step .p21 .dxf)")


def check_file(path: Path, policy: dict, external: bool, encoding: str) -> Report:
    rep = Report(str(path).replace("\\", "/"), "?")
    try:
        data = path.read_bytes()
        rep.kind = kind_of(path, data)
        text, _ = read_text(data, encoding, rep)
        (check_step if rep.kind == "STEP" else check_dxf)(rep, text, policy, external)
    except (InputError, OSError) as e:
        rep.error = str(e) if isinstance(e, InputError) else f"읽지 못함: {e.strerror or e}"
    return rep


def collect(paths: list[str]) -> list[Path]:
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in STEP_EXT | DXF_EXT)
        else:
            files.append(p)
    return files


def load_policy(path: str | None) -> dict:
    policy = dict(DEFAULT_POLICY)
    if not path:
        return policy
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as e:
        raise InputError(f"정책 파일을 읽지 못함: {e}") from None
    if not isinstance(data, dict):
        raise InputError("정책 파일은 JSON 객체여야 함")
    unknown = sorted(set(data) - set(DEFAULT_POLICY))
    if unknown:
        raise InputError(f"정책 파일의 모르는 항목: {', '.join(unknown)}")
    if not isinstance(data.get("step_schemas", []), list):
        raise InputError("step_schemas는 목록이어야 함")
    if "dxf_min_version" in data and not re.fullmatch(r"AC\d{4}", str(data["dxf_min_version"])):
        raise InputError("dxf_min_version은 AC1015 꼴이어야 함")
    policy.update(data)
    return policy


def redact_step(src: Path, dst: Path, encoding: str = "utf-8") -> str:
    """FILE_NAME의 author·organization·authorization만 비운 사본을 만든다. 나머지 바이트는 그대로."""
    if src.suffix.lower() not in STEP_EXT:
        raise InputError("redact는 STEP 파일만 다룸(DXF는 CAD 프로그램에서 직접 고칠 것)")
    if dst.exists():
        raise InputError(f"이미 있는 파일에는 쓰지 않음: {dst.name}")
    rep = Report(str(src), "STEP")
    raw = src.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text, _ = read_text(raw, encoding, rep)
    before = parse_step(text)
    _, _, spans, start, end = before["fn_record"]  # 값 위치는 레코드 안의 위치, start·end는 파일 안의 위치
    keep = [text[start + a:start + b] for a, b in spans]
    new = "FILE_NAME(" + ",".join([keep[0], keep[1], "('')", "('')", keep[4], keep[5], "''"]) + ")"
    out = text[:start] + new + text[end:]
    after = parse_step(out)
    if after["fn"][2] != [""] or after["fn"][3] != [""] or after["fn"][6] != "":
        raise InputError("비운 결과를 다시 읽었더니 값이 남아 있음")
    if after["data_sha256"] != before["data_sha256"]:
        raise InputError("DATA 구역이 바뀜 - 쓰지 않음")
    with open(dst, "xb") as f:  # 이미 있으면 실패(덮어쓰지 않음)
        f.write((b"\xef\xbb\xbf" if bom else b"") + out.encode(encoding))
    return after["data_sha256"], after["people"]


def print_report(reports: list[Report]) -> None:
    for r in reports:
        print(f"[{r.kind}] {r.path}")
        if r.error:
            print(f"  형식 오류: {r.error}")
            continue
        for k, v in r.info.items():
            print(f"  {k}: {v}")
        for f in r.findings:
            print(f"  {f.level} {f.field}: {f.message}")
        print(f"  판정: {'경고 ' + str(r.warnings) + '건' if r.warnings else '경고 없음'}")


def exit_code(reports: list[Report]) -> int:
    if any(r.error for r in reports):
        return 2
    return 1 if any(r.warnings for r in reports) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cadmeta.py", description="STEP·DXF 메타데이터 검사")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="파일·폴더 검사")
    c.add_argument("paths", nargs="+")
    c.add_argument("--policy")
    c.add_argument("--internal", action="store_true", help="사내 공유: 작성자·경로 경고를 참고로 낮춤")
    c.add_argument("--json", action="store_true")
    c.add_argument("--encoding", default="utf-8")
    r = sub.add_parser("redact", help="STEP 작성자·조직·승인자 칸을 비운 사본")
    r.add_argument("src")
    r.add_argument("dst")
    j = sub.add_parser("jdate", help="DXF 날짜 값 → 날짜·시각")
    j.add_argument("value")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "jdate":
            print(f"{julian_to_datetime(float(args.value)):%Y-%m-%d %H:%M:%S}")
            return 0
        if args.cmd == "redact":
            digest, people = redact_step(Path(args.src), Path(args.dst))
            print(f"만듦: {Path(args.dst).name} - author·organization·authorization을 비움, DATA 구역 SHA-256 같음({digest[:16]})")
            for iid, kinds, _ in people:
                print(f"경고 DATA 사람·조직: #{iid} {'·'.join(kinds)} 레코드가 사본에도 남음 - 이 도구는 DATA 구역을 바꾸지 않음(CAD 프로그램의 내보내기 설정에서 끄거나 받는 쪽과 정할 것)")
            return 1 if people else 0
        policy = load_policy(args.policy)
        files = collect(args.paths)
        if not files:
            raise InputError("검사할 파일이 없음")
        reports = [check_file(f, policy, not args.internal, args.encoding) for f in files]
    except (InputError, ValueError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"입력 오류: {e.strerror or e}", file=sys.stderr)
        return 2
    code = exit_code(reports)
    if args.json:
        print(json.dumps({"exit_code": code, "files": [{"path": r.path, "kind": r.kind, "error": r.error, "info": r.info,
                                                         "findings": [f.__dict__ for f in r.findings]} for r in reports]},
                         ensure_ascii=False, indent=2))
    else:
        print_report(reports)
        bad = sum(1 for r in reports if r.error)
        warn = sum(1 for r in reports if not r.error and r.warnings)
        print(f"결과: 파일 {len(reports)}개 · 형식 오류 {bad} · 경고 있는 파일 {warn} · 종료 코드 {code}")
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
