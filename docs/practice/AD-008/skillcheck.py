"""AD-008 반복 워크플로 Skills 점검 도구 (MIT — docs/practice/LICENSE).

SKILL.md를 Agent Skills 공개 사양(agentskills.io)과 Claude Code·Codex 문서의 규칙으로 점검하고,
두 도구가 어느 폴더에서 스킬을 읽는지 흉내 내며, 두 도구용 사본이 같은지 확인한다. 표준 라이브러리만 쓴다.

    python skillcheck.py lint 스킬폴더...            # SKILL.md 점검(사양·이식성·참조 파일·안전)
    python skillcheck.py discover --cwd 폴더 --repo-root 폴더 [--home 폴더]   # 두 도구가 볼 스킬 목록
    python skillcheck.py sync-check 저장소폴더       # .claude/skills 와 .agents/skills 의 같은 이름 스킬이 같은지
    python skillcheck.py new 이름 부모폴더           # 사양 필드만 쓴 새 스킬 뼈대

종료 코드: 0 경고 없음 · 1 경고 있음 · 2 입력·형식 오류
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Agent Skills 사양의 필드
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
# Claude Code 문서의 frontmatter 표에 있는 필드(사양 밖은 Claude Code에서만 뜻이 있음)
CLAUDE_FIELDS = SPEC_FIELDS | {"when_to_use", "argument-hint", "arguments", "disable-model-invocation", "user-invocable",
                               "disallowed-tools", "model", "effort", "context", "agent", "background", "hooks", "paths", "shell"}
NAME_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CLAUDE_LISTING_CAP = 1536  # description + when_to_use가 목록에서 잘리는 길이(Claude Code 문서)
CODEX_DEFAULT_BUDGET = 8000  # 문맥 창 크기를 모를 때 Codex 첫 목록의 기본 한도(글자, Codex 문서)
WHEN_HINT = re.compile(r"때|경우|사용|쓰|when|use|for ", re.IGNORECASE)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
INJECT = re.compile(r"(?:^|\s)!`([^`]+)`")
YAML_INDICATORS = "-?:,[]{}#&*!|>'\"%@`"  # YAML 예약 문자 - 따옴표 없는 값이 이 글자로 시작하면 받지 않음(표준 YAML이 거부하거나 다르게 읽음)
# 따옴표 없이 적으면 표준 YAML이 글자가 아닌 값(빈 값·참거짓·숫자·날짜)으로 읽는 꼴. 소문자 true·false만 참거짓으로 받는다.
YAML_TYPED = re.compile(r"""(?x)^(?:~|null|Null|NULL|True|TRUE|False|FALSE|yes|Yes|YES|no|No|NO|on|On|ON|off|Off|OFF
    |[-+]?(?:\.[0-9]+|[0-9][0-9_]*(?:\.[0-9_]*)?)(?:[eE][-+]?[0-9]+)?|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)
    |0x[0-9a-fA-F_]+|0o?[0-7_]+|0b[01_]+|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\.[0-9_]*)?
    |[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:[Tt ].*)?)$""")
DQ_ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}  # 큰따옴표 안에서 받는 이스케이프
BLOCK_STYLES = ("|", ">", "|-", ">-")
NO_FIELDS = "(Claude Code는 YAML이 읽히지 않으면 필드 없이 읽음 - 문서)"
TOOL_TOKEN = re.compile(r"[A-Za-z_][\w.:-]*(?:\([^)]*\))?")


class InputError(Exception):
    pass


@dataclass
class Finding:
    level: str  # 경고 · 참고
    code: str
    message: str


@dataclass
class Skill:
    path: Path
    meta: dict
    body: str
    findings: list = field(default_factory=list)

    def add(self, level: str, code: str, message: str) -> None:
        self.findings.append(Finding(level, code, message))

    @property
    def warnings(self) -> int:
        return sum(f.level == "경고" for f in self.findings)


# ---------------------------------------------------------------- frontmatter(YAML의 작은 부분 - 읽을 꼴만 받음)
# 막을 꼴을 하나씩 더하지 않고, 읽을 꼴을 정해 두고 나머지는 모두 형식 오류(종료 코드 2)로 멈춘다(검토 R-1).
#   맨 위 줄   key: 값 · key: (아래에 - 목록이나 한 단계 map) · key: | · key: > · key: |- · key: >-
#              key는 영문자로 시작하는 영문자·숫자·_·-, 콜론 뒤는 빈칸이나 줄 끝
#   값         '작은따옴표'(안의 '는 '') · "큰따옴표"(안에서는 \" \\ \n \t 만) · [가, 나] · true · false · 따옴표 없는 한 줄 글
#   따옴표 없는 글  YAML 예약 문자로 시작하지 않고, ': '나 끝의 ':'가 없고, 숫자·날짜·빈 값으로 읽히지 않는 것. ' #' 뒤는 주석
#   블록(| >)  모든 줄이 첫 줄과 같은 칸 이상 들여씀(> 블록은 같은 칸만)
#   어디서든   탭과 보이지 않는 글자(제어 문자 등)는 쓰지 않음


def _after_quote(rest: str, lineno: int, hint: str) -> None:
    if rest.strip() and not re.match(r"\s+#", rest):
        raise InputError(f"{lineno}번째 줄: 따옴표 값이 끝난 뒤에 글이 더 있음 - {hint}{NO_FIELDS}")


def _single(v: str, lineno: int) -> tuple[str, str]:
    out, i = [], 1
    while i < len(v):
        if v[i] == "'":
            if v[i + 1:i + 2] == "'":
                out.append("'")
                i += 2
                continue
            return "".join(out), v[i + 1:]
        out.append(v[i])
        i += 1
    raise InputError(f"{lineno}번째 줄: 작은따옴표가 닫히지 않음")


def _double(v: str, lineno: int) -> tuple[str, str]:
    out, i = [], 1
    while i < len(v):
        ch = v[i]
        if ch == "\\":
            nxt = v[i + 1:i + 2]
            if nxt not in DQ_ESCAPES:
                raise InputError(f"{lineno}번째 줄: 큰따옴표 안의 \\{nxt}는 이 도구가 읽지 않음 - \\\" \\\\ \\n \\t 만 쓸 것")
            out.append(DQ_ESCAPES[nxt])
            i += 2
            continue
        if ch == '"':
            return "".join(out), v[i + 1:]
        out.append(ch)
        i += 1
    raise InputError(f"{lineno}번째 줄: 큰따옴표가 닫히지 않음")


def _plain(v: str, lineno: int):
    v = re.sub(r"\s+#.*$", "", v).strip()  # ' #' 뒤는 주석(표준 YAML과 같음)
    if v[0] in YAML_INDICATORS and not (v[0] in "-?:" and len(v) > 1 and v[1] != " "):  # -·?·: 는 바로 뒤가 빈칸이 아닐 때만(표준 YAML과 같음)
        raise InputError(f"{lineno}번째 줄: 따옴표 없는 값이 '{v[0]}'로 시작함 - YAML 예약 문자라 표준 YAML이 읽지 못하거나 다르게 읽음, "
                         f"값을 따옴표로 감쌀 것{NO_FIELDS}")
    if ": " in v or v.endswith(":"):  # 따옴표 없는 값 안의 ': '는 표준 YAML에서 새 키로 읽혀 오류
        raise InputError(f"{lineno}번째 줄: 따옴표 없는 값에 ': '가 있어 표준 YAML이 읽지 못함 - 값을 따옴표로 감쌀 것{NO_FIELDS}")
    if YAML_TYPED.match(v):
        raise InputError(f"{lineno}번째 줄: 따옴표 없는 값 '{v}' - 표준 YAML이 글자가 아닌 값(빈 값·참거짓·숫자·날짜)으로 읽음, "
                         "글자로 쓰려면 따옴표로 감쌀 것")
    return {"true": True, "false": False}.get(v, v)


def _value(v: str, lineno: int):
    v = v.strip()
    if not v:
        return ""
    if v[0] == "'":
        out, rest = _single(v, lineno)
        _after_quote(rest, lineno, "작은따옴표 값 안의 '는 ''로 두 번 적을 것(예: 'It''s')")
        return out
    if v[0] == '"':
        out, rest = _double(v, lineno)
        _after_quote(rest, lineno, '큰따옴표 값 안의 "는 \\"로 적을 것')
        return out
    if v[0] == "[":
        close = v.find("]")
        if close < 0:
            raise InputError(f"{lineno}번째 줄: [ 목록이 닫히지 않음")
        inner, rest = v[1:close], v[close + 1:]
        if rest.strip() or any(c in inner for c in "[]{}#"):
            raise InputError(f"{lineno}번째 줄: [ 목록은 한 줄에 '[가, 나]' 꼴로만 읽음(겹친 목록·주석 없이)")
        parts = [x.strip() for x in inner.split(",")]
        if parts and not parts[-1]:
            parts.pop()  # [가, 나,] 의 끝 쉼표
        if parts == [""]:
            return []
        if any(not x for x in parts):
            raise InputError(f"{lineno}번째 줄: [ 목록에 빈 항목이 있음")
        return [_value(x, lineno) for x in parts]
    return _plain(v, lineno)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def parse_frontmatter(text: str) -> tuple[dict, str, int]:
    """(메타데이터, 본문, 본문이 시작하는 줄 번호). 읽는 꼴은 위 주석의 허용 목록뿐이고 나머지는 InputError."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise InputError("첫 줄이 --- 가 아님(frontmatter 없음)")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise InputError("frontmatter가 --- 로 닫히지 않음") from None
    for k in range(1, end):
        if "\t" in lines[k]:
            raise InputError(f"{k + 1}번째 줄: 탭을 씀 - frontmatter에는 탭 대신 빈칸을 쓸 것(이 도구는 탭이 든 줄을 읽지 않음, 표준 YAML도 들여쓰기의 탭은 받지 않음){NO_FIELDS}")
        if not lines[k].replace("\t", " ").isprintable():  # 탭은 위에서 따로 알림
            raise InputError(f"{k + 1}번째 줄: 보이지 않는 글자(제어 문자 등)가 있음")
    meta: dict = {}
    i = 1
    while i < end:
        raw = lines[i]
        if not raw.strip() or raw.startswith("#"):
            i += 1
            continue
        if raw[0] == " ":
            raise InputError(f"{i + 1}번째 줄: 앞 줄에 이어지지 않는 들여쓰기")
        m = re.match(r"([A-Za-z][A-Za-z0-9_-]*):(.*)$", raw)
        if not m:
            raise InputError(f"{i + 1}번째 줄: 'key: 값' 꼴이 아님")
        key, after = m.group(1), m.group(2)
        if after[:1] not in ("", " "):
            raise InputError(f"{i + 1}번째 줄: '{key}:' 뒤에 빈칸이 없음 - 콜론 뒤에 빈칸을 둘 것(표준 YAML은 '{key}:값'을 키로 읽지 않음){NO_FIELDS}")
        rest = after.strip()
        if key in meta:
            raise InputError(f"{i + 1}번째 줄: '{key}'가 두 번 나옴")
        block = []
        j = i + 1
        while j < end and (lines[j].startswith(" ") or not lines[j].strip()):
            block.append((j + 1, lines[j]))
            j += 1
        while block and not block[-1][1].strip():
            block.pop()
        if rest in BLOCK_STYLES:
            meta[key] = _block_scalar(rest, block)
        elif re.match(r"[|>]", rest):
            raise InputError(f"{i + 1}번째 줄: 블록 표시 '{rest}'는 이 도구가 읽지 않음 - | > |- >- 만 쓸 것")
        elif rest == "" and block:
            meta[key] = _nested(key, block)
        else:
            if block:
                raise InputError(f"{i + 1}번째 줄: 값 뒤에 들여쓴 줄이 이어짐(| 나 > 를 쓸 것)")
            meta[key] = _value(rest, i + 1)
        i = j
    return meta, "\n".join(lines[end + 1:]), end + 2


def _block_scalar(style: str, block: list) -> str:
    filled = [(n, ln) for n, ln in block if ln.strip()]
    if not filled:
        return ""
    first = _indent(filled[0][1])
    texts = []
    for n, ln in block:
        if not ln.strip():
            texts.append("")
            continue
        ind = _indent(ln)
        if ind < first:
            raise InputError(f"{n}번째 줄: {style} 블록의 줄이 첫 줄보다 덜 들여써짐 - 블록 줄은 모두 첫 줄과 같은 칸 이상 들여쓸 것{NO_FIELDS}")
        if style.startswith(">") and ind > first:
            raise InputError(f"{n}번째 줄: > 블록 안에서 더 들여쓴 줄은 이 도구가 읽지 않음 - 들여쓰기를 맞추거나 | 를 쓸 것")
        texts.append(ln[first:])
    while texts and not texts[0]:
        texts.pop(0)
    if style.startswith("|"):
        out = "\n".join(texts)
    else:  # > : 이어진 줄은 빈칸 하나로, 빈 줄은 줄바꿈으로
        paras, cur = [], []
        for t in texts:
            if t:
                cur.append(t)
            else:
                paras.append(" ".join(cur))
                cur = []
        paras.append(" ".join(cur))
        out = "\n".join(paras)
    return out if style.endswith("-") else out + "\n"  # | > 는 끝 줄바꿈 하나를 남기고, |- >- 는 없앰(표준 YAML과 같음)


def _nested(key: str, block: list):
    items = [(n, ln) for n, ln in block if ln.strip()]
    if len({_indent(ln) for _, ln in items}) > 1:
        raise InputError(f"{items[0][0]}번째 줄: '{key}' 아래 줄의 들여쓰기가 서로 다름 - 같은 칸으로 맞출 것(이 도구는 한 단계만 읽음)")
    stripped = [(n, ln.strip()) for n, ln in items]
    dashes = [x.startswith("- ") for _, x in stripped]
    if all(dashes):
        return [_value(x[2:], n) for n, x in stripped]
    if any(dashes) or any(x == "-" for _, x in stripped):
        raise InputError(f"{items[0][0]}번째 줄: '{key}' 아래에 '- 값' 목록이 아닌 줄이 섞임(빈 '-' 항목 포함)")
    sub = {}
    for n, x in stripped:
        mm = re.match(r"([A-Za-z0-9_][A-Za-z0-9_.-]*):(.*)$", x)
        if not mm:
            raise InputError(f"{n}번째 줄: '{key}' 아래 줄이 'key: 값' 꼴이 아님: {x[:30]}")
        sk, after = mm.group(1), mm.group(2)
        if after and not after.startswith(" "):
            raise InputError(f"{n}번째 줄: '{sk}:' 뒤에 빈칸이 없음 - 콜론 뒤에 빈칸을 둘 것{NO_FIELDS}")
        if not after.strip():
            raise InputError(f"{n}번째 줄: '{sk}'의 값이 비어 있음 - 이 도구는 두 단계 이상을 읽지 않음")
        if sk in sub:
            raise InputError(f"{n}번째 줄: '{key}' 아래 '{sk}'가 두 번 나옴")
        sub[sk] = _value(after, n)
    return sub


# ---------------------------------------------------------------- 점검

def load_skill(folder: Path) -> Skill:
    f = folder / "SKILL.md"
    if not f.is_file():
        raise InputError(f"SKILL.md가 없음: {folder.name}")
    try:
        text = f.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise InputError(f"SKILL.md를 UTF-8로 읽지 못함: {folder.name}") from None
    meta, body, _ = parse_frontmatter(text.replace("\r\n", "\n").lstrip("﻿"))
    return Skill(folder, meta, body)


def lint(skill: Skill) -> Skill:
    m, folder = skill.meta, skill.path
    name = m.get("name")
    if name is None:
        skill.add("경고", "name-missing", f"name이 없음 - 사양과 Codex는 name이 필요(Claude Code는 폴더 이름 '{folder.name}'을 씀)")
    else:
        name = str(name)
        if not (1 <= len(name) <= 64):
            skill.add("경고", "name-length", f"name은 1~64자(사양) - 지금 {len(name)}자")
        if not NAME_RE.fullmatch(name):
            skill.add("경고", "name-chars", f"name '{name}' - 소문자·숫자·하이픈만 쓰고, 하이픈으로 시작·끝나거나 두 번 이어지면 안 됨(사양)")
        if name != folder.name:
            skill.add("경고", "name-dir", f"name '{name}' ≠ 폴더 이름 '{folder.name}' - 사양은 같아야 한다고 적음")
    desc = m.get("description")
    if not isinstance(desc, str) or not desc.strip():
        skill.add("경고", "description-missing", "description이 없음 - 사양·Codex는 필요, 두 도구 모두 이것으로 쓸 때를 고름")
    else:
        if len(desc) > 1024:
            skill.add("경고", "description-length", f"description은 1~1024자(사양) - 지금 {len(desc)}자")
        if not WHEN_HINT.search(desc):
            skill.add("참고", "description-when", "언제 쓰는지(예: '…할 때')가 보이지 않음 - 사양은 무엇을·언제 둘 다 적으라고 권함")
        listing = len(desc) + len(str(m.get("when_to_use", "")))
        if listing > CLAUDE_LISTING_CAP:
            skill.add("경고", "listing-cap", f"description+when_to_use {listing}자 - Claude Code 목록에서 {CLAUDE_LISTING_CAP}자로 잘림(문서)")
    for k in m:
        if k not in CLAUDE_FIELDS:
            skill.add("경고", "unknown-field", f"'{k}' - 사양·Claude Code 문서에 없는 필드. Claude Code는 모르는 필드를 오류 없이 무시(문서), 오타인지 확인")
        elif k not in SPEC_FIELDS:
            skill.add("참고", "claude-only", f"'{k}' - Claude Code 전용 필드. Claude Code 밖에서는 사양의 필드만 쓸 수 있음(문서)")
    comp = m.get("compatibility")
    if comp is not None and not (1 <= len(str(comp)) <= 500):
        skill.add("경고", "compatibility-length", "compatibility는 1~500자(사양)")
    meta = m.get("metadata")
    if meta is not None and (not isinstance(meta, dict) or not all(isinstance(v, str) for v in meta.values())):
        skill.add("경고", "metadata-type", "metadata는 문자열 → 문자열 map(사양)")
    tools = m.get("allowed-tools")
    tool_list = tools if isinstance(tools, list) else TOOL_TOKEN.findall(str(tools or ""))  # 'Bash(git status *)'는 하나로
    for t in tool_list:
        if str(t) in ("Bash", "Bash(*)", "PowerShell", "PowerShell(*)"):
            skill.add("경고", "allowed-tools-broad", f"allowed-tools '{t}' - 스킬을 부른 턴 동안 모든 셸 명령을 묻지 않고 실행(문서: 허락이지 제한이 아님)")
    lines = skill.body.split("\n")
    if len(lines) > 500:
        skill.add("경고", "body-long", f"본문 {len(lines)}줄 - 두 문서 모두 500줄 아래로, 긴 자료는 다른 파일로 옮기라고 권함")
    for target in LINK.findall(skill.body):
        if re.match(r"[a-z]+:", target) and not re.match(r"[A-Za-z]:[\\/]", target):
            continue  # https: 등 주소
        t = target.split("#", 1)[0]
        if not t:
            continue
        if t.startswith(("/", "\\")) or re.match(r"[A-Za-z]:[\\/]", t) or t.startswith("~"):
            skill.add("경고", "ref-absolute", f"절대 경로 참조 '{t}' - 다른 PC·도구에서 깨짐(사양: 스킬 폴더 기준 상대 경로)")
            continue
        parts = Path(t).parts
        if ".." in parts:
            skill.add("경고", "ref-outside", f"스킬 폴더 밖 참조 '{t}' - 스킬을 복사하면 깨짐")
            continue
        if not (folder / t).exists():
            skill.add("경고", "ref-missing", f"참조한 파일이 없음: {t}")
        elif len(parts) > 2:
            skill.add("참고", "ref-deep", f"'{t}' - 사양은 SKILL.md에서 한 단계 깊이까지만 참조하라고 권함")
    cmds = [c.strip() for ln in lines for c in INJECT.findall(ln)]
    in_block = False
    for ln in lines:  # 여러 줄 명령 블록: ```! 로 열고 ``` 로 닫음(Claude Code 문서)
        t = ln.strip()
        if not in_block and t.startswith("```!"):
            in_block = True
        elif in_block and t.startswith("```"):
            in_block = False
        elif in_block and t:
            cmds.append(t)
    if cmds:
        skill.add("참고", "inject", f"Claude Code가 스킬을 부를 때 먼저 실행하는 명령 {len(cmds)}개: {', '.join(cmds)}")
    if "$ARGUMENTS" in skill.body and "argument-hint" not in m:
        skill.add("참고", "argument-hint", "$ARGUMENTS를 쓰는데 argument-hint가 없음 - 자동 완성에서 무엇을 넣을지 보이지 않음")
    return skill


# ---------------------------------------------------------------- 어디서 읽나(흉내)

def skill_dirs(base: Path) -> list[Path]:
    return sorted(p for p in base.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()) if base.is_dir() else []


def chain(cwd: Path, repo_root: Path) -> list[Path]:
    cwd, repo_root = cwd.resolve(), repo_root.resolve()
    if cwd != repo_root and repo_root not in cwd.parents:
        raise InputError("--cwd가 --repo-root 안에 있지 않음")
    out, d = [], cwd
    while True:
        out.append(d)
        if d == repo_root:
            return out
        d = d.parent


def skill_name(folder: Path) -> str:
    try:
        return str(load_skill(folder).meta.get("name") or folder.name)
    except InputError:
        return folder.name


def discover(cwd: Path, repo_root: Path, home: Path | None) -> dict:
    dirs = chain(cwd, repo_root)
    claude, codex, notes = [], [], []
    if home:
        claude += [(skill_name(s), "개인", s, "시작할 때") for s in skill_dirs(home / ".claude" / "skills")]
    for d in dirs:
        claude += [(skill_name(s), "프로젝트", s, "시작할 때") for s in skill_dirs(d / ".claude" / "skills")]
    for nested in sorted(cwd.resolve().rglob(".claude/skills")):
        if nested.parent.parent.resolve() != cwd.resolve():  # 시작 폴더 자신의 .claude/skills 는 빼고 그 아래만
            claude += [(skill_name(s), "중첩", s, "그 폴더의 파일을 처음 읽거나 고칠 때") for s in skill_dirs(nested)]
    for d in dirs:
        codex += [(skill_name(s), "REPO", s, "시작할 때") for s in skill_dirs(d / ".agents" / "skills")]
    if home:
        codex += [(skill_name(s), "USER", s, "시작할 때") for s in skill_dirs(home / ".agents" / "skills")]
    by_name: dict[str, list] = {}
    for n, scope, p, when in claude:
        by_name.setdefault(n, []).append((scope, p))
    for n, items in by_name.items():
        scopes = [s for s, _ in items]
        if len(items) > 1:
            if "개인" in scopes and "프로젝트" in scopes:
                notes.append(f"Claude Code: '{n}' - 개인·프로젝트에 모두 있음, 개인 쪽이 쓰임(문서: 개인이 프로젝트보다 앞섬)")
            elif "중첩" in scopes and scopes.count("중첩") < len(scopes):
                notes.append(f"Claude Code: '{n}' - 중첩 폴더에도 있음, /{n} 명령은 시작 폴더 쪽, 중첩 쪽은 /<경로>:{n}(문서)")
            else:
                notes.append(f"Claude Code: '{n}' - {len(items)}곳에 있음({', '.join(scopes)}), 이 도구는 우선순위를 정하지 않음, 하나로 정리할 것")
    cx: dict[str, int] = {}
    for n, *_ in codex:
        cx[n] = cx.get(n, 0) + 1
    for n, k in cx.items():
        if k > 1:
            notes.append(f"Codex: '{n}' - {k}곳에 있음, 합치지 않고 모두 목록에 나올 수 있음(문서)")
    budget = sum(len(n) + len(str(_desc(p))) + len(str(p)) for n, _, p, _ in codex)
    if budget > CODEX_DEFAULT_BUDGET:
        notes.append(f"Codex: 첫 목록(이름·설명·경로) 약 {budget}자 - 문맥 창을 모를 때 기본 한도 {CODEX_DEFAULT_BUDGET}자를 넘어 설명이 줄거나 일부가 빠질 수 있음(문서)")
    return {"claude": claude, "codex": codex, "notes": notes, "codex_chars": budget}


def _desc(folder: Path) -> str:
    try:
        return str(load_skill(folder).meta.get("description", ""))
    except InputError:
        return ""


# ---------------------------------------------------------------- 두 도구용 사본이 같은지

def tree_digest(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def sync_check(repo: Path) -> list[str]:
    a, b = repo / ".claude" / "skills", repo / ".agents" / "skills"
    left = {p.name: p for p in skill_dirs(a)}
    right = {p.name: p for p in skill_dirs(b)}
    problems = []
    for n in sorted(set(left) | set(right)):
        if n not in right:
            problems.append(f"{n}: .claude/skills 에만 있음 - Codex는 이 스킬을 보지 못함")
        elif n not in left:
            problems.append(f"{n}: .agents/skills 에만 있음 - Claude Code는 이 스킬을 보지 못함")
        else:
            da, db = tree_digest(left[n]), tree_digest(right[n])
            diff = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))
            if diff:
                problems.append(f"{n}: 두 사본이 다름({', '.join(diff)})")
    return problems


TEMPLATE = """---
name: {name}
description: {desc}
license: MIT
metadata:
  version: "0.1"
---

# {name}

## 언제 쓰나
- (이 스킬을 쓸 때와 쓰지 않을 때를 적는다)

## 절차
1. (단계)

## 참고 자료
- 긴 설명은 [references/guide.md](references/guide.md)에 둔다.
"""


def new_skill(name: str, parent: Path) -> Path:
    if not NAME_RE.fullmatch(name) or len(name) > 64:
        raise InputError(f"이름 '{name}' - 소문자·숫자·하이픈 1~64자여야 함(사양)")
    folder = parent / name
    if folder.exists():
        raise InputError(f"이미 있음: {name} - 덮어쓰지 않음")
    (folder / "references").mkdir(parents=True)
    (folder / "scripts").mkdir()
    (folder / "SKILL.md").write_text(TEMPLATE.format(name=name, desc=f"{name} 작업을 반복할 때 쓰는 절차. (무엇을·언제 쓰는지 고쳐 적기)"),
                                     encoding="utf-8", newline="\n")
    (folder / "references" / "guide.md").write_text(f"# {name} 참고\n", encoding="utf-8", newline="\n")
    return folder


# ---------------------------------------------------------------- 명령

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="skillcheck.py", description="SKILL.md 점검")
    sub = ap.add_subparsers(dest="cmd", required=True)
    li = sub.add_parser("lint")
    li.add_argument("folders", nargs="+")
    li.add_argument("--json", action="store_true")
    di = sub.add_parser("discover")
    di.add_argument("--cwd", required=True)
    di.add_argument("--repo-root", required=True)
    di.add_argument("--home")
    sy = sub.add_parser("sync-check")
    sy.add_argument("repo")
    nw = sub.add_parser("new")
    nw.add_argument("name")
    nw.add_argument("parent")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "lint":
            skills = []
            for f in map(Path, args.folders):
                if not f.is_dir():
                    raise InputError(f"폴더가 없음: {f}")
                skills.append(lint(load_skill(f)))
            code = 1 if any(s.warnings for s in skills) else 0
            if args.json:
                print(json.dumps({"exit_code": code, "skills": [{"folder": s.path.name, "findings": [x.__dict__ for x in s.findings]}
                                                                for s in skills]}, ensure_ascii=False, indent=2))
            else:
                for s in skills:
                    print(f"[{s.path.name}]")
                    for x in s.findings:
                        print(f"  {x.level} {x.code}: {x.message}")
                    print(f"  판정: {'경고 ' + str(s.warnings) + '건' if s.warnings else '경고 없음'}")
                print(f"결과: 스킬 {len(skills)}개 · 경고 있는 스킬 {sum(1 for s in skills if s.warnings)} · 종료 코드 {code}")
            return code
        if args.cmd == "discover":
            r = discover(Path(args.cwd), Path(args.repo_root), Path(args.home) if args.home else None)
            base = Path(args.repo_root).resolve()

            def show(p: Path) -> str:
                p = p.resolve()
                if p == base or base in p.parents:
                    return p.relative_to(base).as_posix()
                return "(홈)/" + p.relative_to(Path(args.home).resolve()).as_posix() if args.home else p.as_posix()
            for label, rows in (("Claude Code", r["claude"]), ("Codex", r["codex"])):
                print(f"## {label}")
                for n, scope, p, when in rows:
                    print(f"  {n:<16} {scope:<6} {show(p)} ({when})")
            for n in r["notes"]:
                print(f"참고: {n}")
            print(f"결과: Claude Code {len(r['claude'])}개 · Codex {len(r['codex'])}개 · 참고 {len(r['notes'])}건")
            return 0
        if args.cmd == "sync-check":
            repo = Path(args.repo)
            if not repo.is_dir():
                raise InputError(f"폴더가 없음: {repo}")
            problems = sync_check(repo)
            for p in problems:
                print(f"경고 {p}")
            print(f"결과: 맞지 않는 스킬 {len(problems)}개 · 종료 코드 {1 if problems else 0}")
            return 1 if problems else 0
        if args.cmd == "new":
            folder = new_skill(args.name, Path(args.parent))
            print(f"만듦: {folder.name}/SKILL.md, references/guide.md, scripts/ - description을 고쳐 적을 것")
            return 0
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"입력 오류: {e.strerror or e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
