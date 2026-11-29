"""permcheck - Claude Code 권한 규칙과 Codex 샌드박스·승인 설정을 '읽기만 해서' 점검하는 도구 (가이드 AD-007 실습 자료, MIT — docs/practice/LICENSE).

claude: 설정 파일(사용자·프로젝트 공유·프로젝트 로컬)의 permissions를 합쳐서
  1) 위험하거나 깨지기 쉬운 규칙을 알리고, 2) '이 도구 호출은 막힘·물음·허용 중 무엇인가'를 규칙 순서대로 판정한다.
  판정 규칙(Claude Code 권한 문서 2026-11-29 확인): deny → ask → allow 순서로 처음 맞는 것이 이긴다.
  Bash의 *는 빈칸을 포함한 아무 글자, 끝의 ' *'는 맨 명령도 맞음, ':*'는 끝의 ' *'와 같음, 복합 명령(&& || ; | |& & 줄바꿈)은
  조각마다 본다(deny·ask는 조각 하나라도, allow는 모든 조각이). Read·Edit 경로는 gitignore 꼴(*는 한 칸, **는 여러 폴더),
  //는 루트부터, ~/는 홈, /는 설정 파일 기준(프로젝트 설정은 작업 폴더, 사용자 설정은 ~/.claude), 그 밖은 지금 폴더 기준.
  Windows 경로는 C:\\a → /c/a 꼴로 바꿔 맞춘다. Read·Edit deny는 cat·head·tail·sed·tee와 리디렉션 대상에도 적용한다.
codex: config.toml의 sandbox_mode·approval_policy·[sandbox_workspace_write] network_access를 읽어 위험·오류를 알리고,
  동작별(작업 폴더 쓰기·.git 쓰기·밖에 쓰기·네트워크)로 '허용·승인 요청·막힘'을 표로 보인다(Codex 보안 문서 2026-11-29 확인).
이 도구는 설정 파일을 읽기만 하고, 실제 Claude Code·Codex의 동작을 대신하지 않는다(문서로 확인한 규칙만 흉내 냄).

    python permcheck.py claude --project .claude/settings.json --cwd . --home ~ --call "Bash(npm run test)"
    python permcheck.py codex config.toml
종료 코드: 0 위험·오류 없음 · 1 위험이나 오류가 있음 · 2 입력 오류(파일 없음, JSON·TOML 형식 오류)
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import shlex
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from urllib.parse import urlsplit

DANGER, ERROR, WARN, NOTE = "위험", "오류", "주의", "참고"
LEVEL_ORDER = [DANGER, ERROR, WARN, NOTE]
DENY, ASK, ALLOW = "막힘", "물음", "허용"
SCOPES = ["user", "project", "local"]  # 뒤로 갈수록 우선(문서: managed > command line > local > shared project > user)
SCOPE_NAME = {"user": "사용자", "project": "프로젝트 공유", "local": "프로젝트 로컬"}
# 문서의 '읽기 전용' 기본 명령(모든 모드에서 묻지 않음). git의 읽기 전용 꼴은 이 도구가 구별하지 않는다.
READ_ONLY = {"ls", "cat", "echo", "pwd", "head", "tail", "grep", "find", "wc", "which", "diff", "stat", "du", "cd"}
READ_FILE_CMDS = {"cat", "head", "tail", "sed"}  # 파일을 읽는 명령(문서의 예) - 인자에 Read deny 적용
WRITE_FILE_CMDS = {"tee"}  # 파일에 쓰는 명령(문서의 예) - 인자에 Edit deny 적용
NET_CMDS = {"curl", "wget"}
OPS = ["&&", "||", "|&", ";", "|", "&", "\n"]  # 문서가 적은 명령 구분자
ABS_LIKE = {"users", "home", "tmp", "etc", "var", "opt", "usr", "mnt", "c", "d", "e"}  # '/Users/…'처럼 절대 경로로 착각하기 쉬운 첫 칸


class InputError(Exception):
    """설정 파일을 읽지 못함(종료 코드 2)."""


@dataclass
class Rule:
    kind: str  # allow·ask·deny
    text: str
    tool: str
    spec: str | None
    scope: str


@dataclass
class Finding:
    level: str
    where: str
    message: str
    fix: str = ""


@dataclass
class Verdict:
    call: str
    decision: str
    why: str
    rule: str = ""
    scope: str = ""


@dataclass
class Settings:
    rules: list[Rule] = field(default_factory=list)
    default_mode: tuple[str, str] | None = None  # (값, 범위)
    disable_bypass: tuple[str, str] | None = None
    disable_auto: tuple[str, str] | None = None
    bad: list[Finding] = field(default_factory=list)


@dataclass
class Ctx:
    cwd: str  # POSIX 꼴로 바꾼 작업 폴더(프로젝트 루트)
    home: str


# ---------- 경로 ----------

def to_posix(path: str) -> str:
    """Windows 경로를 문서의 POSIX 꼴로(C:\\Users\\a → /c/Users/a). 역슬래시는 /로."""
    p = path.replace("\\", "/")
    m = re.match(r"^([A-Za-z]):(/|$)", p)
    if m:
        p = "/" + m.group(1).lower() + p[2:]
    return p


def resolve(path: str, ctx: Ctx) -> str:
    """도구 호출의 대상 경로를 절대 POSIX 경로로(~는 홈, 상대 경로는 작업 폴더 기준)."""
    p = to_posix(path.strip())
    if p == "~" or p.startswith("~/"):
        p = ctx.home + p[1:]
    elif not p.startswith("/"):
        p = ctx.cwd + "/" + p
    return posixpath.normpath(p)


def glob_regex(pat: str) -> str:
    """gitignore 꼴: *는 한 칸(/ 넘지 않음), **는 여러 폴더, ?는 한 글자."""
    out, i = [], 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    return "".join(out)


def rule_pattern(spec: str, scope: str, ctx: Ctx) -> str:
    """Read·Edit 규칙의 경로 꼴을 절대 POSIX 꼴로: //루트, ~/홈, /설정 파일 기준, 그 밖은 지금 폴더 기준(빗금 없으면 아래 폴더 어디든)."""
    s = to_posix(spec.strip())
    if s.startswith("//"):
        return "/" + s[2:]
    if s.startswith("~/"):
        return ctx.home + s[1:]
    if s.startswith("/"):
        base = ctx.cwd if scope in ("project", "local") else ctx.home + "/.claude"
        return base + s
    rel = s[2:] if s.startswith("./") else s
    if "/" not in rel.rstrip("/") and not s.startswith("./"):
        return ctx.cwd + "/**/" + rel  # 빗금이 없는 꼴(.env, *.key)은 지금 폴더와 그 아래 어디든
    return ctx.cwd + "/" + rel


def path_match(rule: Rule, target: str, ctx: Ctx) -> bool:
    if rule.spec is None:
        return True
    return re.fullmatch(glob_regex(rule_pattern(rule.spec, rule.scope, ctx)), target) is not None


# ---------- Bash ----------

def _close(s: str, i: int, open_c: str, close_c: str) -> int:
    """s[i]가 open_c일 때 짝이 되는 close_c의 위치(따옴표 안은 건너뜀). 없으면 -1."""
    depth, q, j = 0, None, i
    while j < len(s):
        c = s[j]
        if q:
            if c == q:
                q = None
            elif c == "\\" and q == '"':
                j += 1
        elif c in "'\"":
            q = c
        elif c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def split_commands(cmd: str) -> list[str]:
    """복합 명령을 조각으로 나눈다(따옴표 안의 연산자는 그대로). $(…)·`…`·( … ) 안의 명령도 조각으로 더한다."""
    out: list[str] = []
    cur: list[str] = []
    i, q = 0, None

    def flush():
        piece = "".join(cur).strip()
        if piece:
            out.append(piece)
        cur.clear()

    while i < len(cmd):
        c = cmd[i]
        if q == '"' and (cmd.startswith("$(", i) or c == "`"):  # 큰따옴표 안의 명령 치환도 실행됨
            j = _close(cmd, i + 1, "(", ")") if c == "$" else cmd.find("`", i + 1)
            j = len(cmd) - 1 if j < 0 else j
            out.extend(split_commands(cmd[i + 2:j] if c == "$" else cmd[i + 1:j]))
            cur.append(cmd[i:j + 1])
            i = j + 1
            continue
        if q:
            cur.append(c)
            if c == q:
                q = None
            elif c == "\\" and q == '"' and i + 1 < len(cmd):
                cur.append(cmd[i + 1])
                i += 1
            i += 1
            continue
        if c in "'\"":
            q = c
            cur.append(c)
            i += 1
            continue
        if c == "\\" and i + 1 < len(cmd):
            cur.append(cmd[i:i + 2])
            i += 2
            continue
        if cmd.startswith("$(", i):
            j = _close(cmd, i + 1, "(", ")")
            j = len(cmd) - 1 if j < 0 else j
            out.extend(split_commands(cmd[i + 2:j]))  # 안쪽 명령(명령 치환)
            cur.append(cmd[i:j + 1])
            i = j + 1
            continue
        if c == "`":
            j = cmd.find("`", i + 1)
            j = len(cmd) - 1 if j < 0 else j
            out.extend(split_commands(cmd[i + 1:j]))
            cur.append(cmd[i:j + 1])
            i = j + 1
            continue
        if c == "(" and not "".join(cur).strip():
            j = _close(cmd, i, "(", ")")
            j = len(cmd) - 1 if j < 0 else j
            out.extend(split_commands(cmd[i + 1:j]))  # ( … ) 묶음은 안쪽 명령만
            i = j + 1
            continue
        op = next((o for o in OPS if cmd.startswith(o, i)), None)
        if op == "&" and (i > 0 and cmd[i - 1] in "<>" or cmd.startswith("&>", i)):
            op = None  # 2>&1·&> 는 리디렉션
        if op:
            flush()
            i += len(op)
            continue
        cur.append(c)
        i += 1
    flush()
    return out


def bash_match(spec: str | None, cmd: str) -> bool:
    """Bash 규칙 하나가 명령 조각 하나와 맞는가(문서의 와일드카드 규칙)."""
    if spec is None:
        return True  # 도구 이름만 적은 규칙(Bash)은 모든 명령
    s = spec.strip()
    if s.endswith(":*"):
        s = s[:-2] + " *"  # ':*'는 끝에서만 끝의 ' *'와 같음
    c = cmd.strip()
    if "*" not in s:
        return c == s
    if s.endswith(" *") and s.count("*") == 1 and c == s[:-2]:
        return True  # 끝의 ' *'가 유일한 별표면 맨 명령도 맞음(ls * → ls)
    return re.fullmatch(".*".join(re.escape(p) for p in s.split("*")), c, re.S) is not None


def file_targets(piece: str) -> tuple[list[str], list[str]]:
    """명령 조각이 읽거나 쓰는 파일(문서의 예: cat·head·tail·sed·tee와 리디렉션). (읽기, 쓰기)."""
    try:
        lex = shlex.shlex(piece, posix=True, punctuation_chars="<>&")
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return [], []
    reads, writes, args = [], [], []
    k = 0
    while k < len(toks):
        t = toks[k]
        if t.isdigit() and k + 1 < len(toks) and toks[k + 1][:1] in "<>":
            k += 1  # 2> 의 2
            continue
        if t in (">", ">>", "&>", "&>>") and k + 1 < len(toks):
            writes.append(toks[k + 1])
            k += 2
            continue
        if t == "<" and k + 1 < len(toks):
            reads.append(toks[k + 1])
            k += 2
            continue
        if t in (">&", "<&") and k + 1 < len(toks):
            k += 2  # 2>&1 같은 번호 넘기기
            continue
        args.append(t)
        k += 1
    while args and re.fullmatch(r"[A-Za-z_]\w*=.*", args[0]):
        args.pop(0)  # VAR=값 앞말
    if not args:
        return reads, writes
    prog, rest = posixpath.basename(args[0]), args[1:]
    files, skip_script, j = [], prog == "sed", 0
    while j < len(rest):
        a = rest[j]
        if prog in ("head", "tail") and a in ("-n", "-c") and j + 1 < len(rest):
            j += 2
            continue
        if prog == "sed" and a in ("-e", "-f") and j + 1 < len(rest):
            skip_script = False
            j += 2
            continue
        if a.startswith("-") and a != "-":
            j += 1
            continue
        if skip_script:
            skip_script = False  # sed의 첫 인자는 스크립트
        else:
            files.append(a)
        j += 1
    if prog in READ_FILE_CMDS:
        reads += files
    elif prog in WRITE_FILE_CMDS:
        writes += files
    return reads, writes


def program_of(piece: str) -> str:
    try:
        toks = shlex.split(piece)
    except ValueError:
        toks = piece.split()
    while toks and re.fullmatch(r"[A-Za-z_]\w*=.*", toks[0]):
        toks.pop(0)
    return toks[0] if toks else ""


# ---------- 설정 읽기와 판정 ----------

def parse_rule(text: str) -> tuple[str, str | None]:
    m = re.fullmatch(r"([A-Za-z_][\w-]*)(?:\((.*)\))?", text.strip(), re.S)
    if not m:
        raise ValueError(text)
    return m.group(1), m.group(2)


def read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        raise InputError(f"{path}: 읽지 못함({e.strerror or e})") from None
    except UnicodeDecodeError:
        raise InputError(f"{path}: UTF-8로 읽지 못함") from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{path}: JSON 형식 오류({e.lineno}번째 줄 {e.colno}번째 글자)") from None
    if not isinstance(data, dict):
        raise InputError(f"{path}: 맨 바깥이 {{ }} 객체가 아님")
    return data


def load_settings(files: dict[str, str]) -> Settings:
    """범위별 설정 파일을 읽어 합친다. allow·ask·deny 목록은 합치고(문서), 하나만 쓰는 값은 우선순위가 높은 범위의 것."""
    st = Settings()
    for scope in SCOPES:
        if scope not in files:
            continue
        data = read_json(files[scope])
        perm = data.get("permissions", {})
        if not isinstance(perm, dict):
            st.bad.append(Finding(WARN, SCOPE_NAME[scope], "permissions가 객체가 아님 - 무시함"))
            continue
        for kind in ("allow", "ask", "deny"):
            items = perm.get(kind, [])
            if not isinstance(items, list):
                st.bad.append(Finding(WARN, f"{SCOPE_NAME[scope]} {kind}", "목록이 아님 - 무시함"))
                continue
            for text in items:
                try:
                    tool, spec = parse_rule(str(text))
                except ValueError:
                    st.bad.append(Finding(WARN, f"{SCOPE_NAME[scope]} {kind}", f"규칙 형식이 아님: {text}",
                                          "Tool 또는 Tool(내용) 꼴로 적기"))
                    continue
                st.rules.append(Rule(kind, str(text).strip(), tool, spec, scope))
        if "defaultMode" in perm:
            st.default_mode = (str(perm["defaultMode"]), scope)
        if "disableBypassPermissionsMode" in perm:
            st.disable_bypass = (str(perm["disableBypassPermissionsMode"]), scope)
        if "disableAutoMode" in perm:
            st.disable_auto = (str(perm["disableAutoMode"]), scope)
    return st


def _first(rules: list[Rule], kind: str, tool: str, test) -> Rule | None:
    return next((r for r in rules if r.kind == kind and r.tool == tool and test(r)), None)


def evaluate(call: str, st: Settings, ctx: Ctx) -> Verdict:
    """도구 호출 하나를 판정한다: deny → ask → allow 순서로 처음 맞는 규칙. 없으면 문서의 기본 동작(default 모드)."""
    tool, spec = parse_rule(call)
    if tool == "Bash":
        return _eval_bash(call, spec or "", st, ctx)
    if tool in ("Read", "Edit"):
        target = resolve(spec or "", ctx)
        for kind, decision in (("deny", DENY), ("ask", ASK), ("allow", ALLOW)):
            r = _first(st.rules, kind, tool, lambda r: path_match(r, target, ctx))
            if r:
                return Verdict(call, decision, f"{kind} 규칙", r.text, r.scope)
        if tool == "Read" and (target == ctx.cwd or target.startswith(ctx.cwd + "/")):
            return Verdict(call, ALLOW, "규칙 없음 - 작업 폴더 안 읽기는 묻지 않음(문서)")
        return Verdict(call, ASK, "규칙 없음 - " + ("작업 폴더 밖 읽기는 묻지 않는 범위가 아님(문서)" if tool == "Read"
                                                   else "파일 고치기는 물음(문서)"))
    if tool == "WebFetch":
        host = (urlsplit(spec or "").hostname or (spec or "")).lower()
        for kind, decision in (("deny", DENY), ("ask", ASK), ("allow", ALLOW)):
            r = _first(st.rules, kind, "WebFetch", lambda r: domain_match(r.spec, host))
            if r:
                return Verdict(call, decision, f"{kind} 규칙", r.text, r.scope)
        return Verdict(call, ASK, "규칙 없음 - 웹 가져오기는 물음(미리 허용된 문서 도메인은 예외, 문서)")
    for kind, decision in (("deny", DENY), ("ask", ASK), ("allow", ALLOW)):
        r = _first(st.rules, kind, tool, lambda r: r.spec is None or r.spec == spec)
        if r:
            return Verdict(call, decision, f"{kind} 규칙", r.text, r.scope)
    return Verdict(call, ASK, "규칙 없음 - 이 도구는 기본 동작을 모름(물음으로 봄)")


def domain_match(spec: str | None, host: str) -> bool:
    if spec is None:
        return True
    if not spec.startswith("domain:"):
        return False
    d = spec[len("domain:"):].strip().lower()
    if d.startswith("*."):
        return host.endswith(d[1:])  # 하위 도메인 어디든(맨 도메인 자신은 아님)
    return host == d


def _eval_bash(call: str, cmd: str, st: Settings, ctx: Ctx) -> Verdict:
    pieces = split_commands(cmd)
    if not pieces:
        return Verdict(call, ASK, "빈 명령")
    for p in pieces:  # deny: 조각 하나라도
        r = _first(st.rules, "deny", "Bash", lambda r: bash_match(r.spec, p))
        if r:
            return Verdict(call, DENY, f"deny 규칙(조각 '{p}')", r.text, r.scope)
    for p in pieces:  # Read·Edit deny는 cat·head·tail·sed·tee와 리디렉션 대상에도
        reads, writes = file_targets(p)
        for files, tool in ((reads, "Read"), (writes, "Edit")):
            for f in files:
                target = resolve(f, ctx)
                r = _first(st.rules, "deny", tool, lambda r: path_match(r, target, ctx))
                if r:
                    return Verdict(call, DENY, f"{tool} deny 규칙(조각 '{p}'의 파일)", r.text, r.scope)
    for p in pieces:  # ask: 조각 하나라도
        r = _first(st.rules, "ask", "Bash", lambda r: bash_match(r.spec, p))
        if r:
            return Verdict(call, ASK, f"ask 규칙(조각 '{p}')", r.text, r.scope)
    used, missing = [], []
    for p in pieces:  # allow: 모든 조각이 허용 규칙이나 읽기 전용 명령이어야
        r = _first(st.rules, "allow", "Bash", lambda r: bash_match(r.spec, p))
        if r:
            used.append(r)
        elif program_of(p) not in READ_ONLY:
            missing.append(p)
    if not missing:
        if used:
            return Verdict(call, ALLOW, "allow 규칙" + (" + 읽기 전용 명령" if len(used) < len(pieces) else ""),
                           ", ".join(dict.fromkeys(r.text for r in used)), used[0].scope)
        return Verdict(call, ALLOW, "규칙 없음 - 읽기 전용 기본 명령은 묻지 않음(문서)")
    return Verdict(call, ASK, f"규칙 없음 - 허용되지 않은 조각 '{missing[0]}'(셸 명령은 물음, 문서)")


# ---------- 점검(lint) ----------

def lint_claude(st: Settings, ctx: Ctx) -> list[Finding]:
    out = list(st.bad)
    texts = {(r.kind, r.text) for r in st.rules}
    for r in st.rules:
        where = f"{SCOPE_NAME[r.scope]} {r.kind} {r.text}"
        if r.tool == "Bash":
            spec = (r.spec or "").strip()
            if spec.endswith(":*"):
                spec = spec[:-2] + " *"
            first = spec.split()[0] if spec.split() else ""
            if r.kind == "allow":
                if r.spec is None or spec == "*":
                    out.append(Finding(DANGER, where, "모든 셸 명령을 묻지 않고 실행함", "필요한 명령만 Bash(npm run test *)처럼 적기"))
                elif "*" in spec[:-1]:
                    out.append(Finding(WARN, where, "*가 끝이 아닌 곳에 있음 - 그 자리에 하위 명령·옵션(git -c 포함)이 모두 맞음(문서)",
                                       "*는 하위 명령 뒤에 두기(문서)"))
                elif re.fullmatch(r"[^\s*]+\*", spec):
                    out.append(Finding(WARN, where, f"빈칸 없이 붙은 *: {first[:-1]}로 시작하는 다른 명령도 맞음(예: ls* 는 lsof)",
                                       f"Bash({first[:-1]} *)처럼 빈칸을 두기"))
                elif re.fullmatch(r"[^\s*]+ \*", spec) and first not in READ_ONLY:
                    out.append(Finding(WARN, where, f"{first}의 모든 하위 명령을 허용함(예: 지우기·밀어 넣기)",
                                       f"Bash({first} 하위명령 *)처럼 하위 명령까지 적기(문서: * after the subcommand)"))
                if first in NET_CMDS and re.search(r"https?://", spec):
                    out.append(Finding(WARN, where, "인자(주소)를 제한하려는 Bash 규칙은 깨지기 쉬움 - 옵션·리디렉션·변수로 비껴감(문서)",
                                       "curl·wget은 deny하고 WebFetch(domain:…) 규칙을 쓰기(문서)"))
            elif r.kind == "deny" and first in NET_CMDS:
                out.append(Finding(NOTE, where, f"다른 꼴(/usr/bin/{first} 등)로 부르면 맞지 않음 - 보안 경계가 아님(문서)",
                                   "샌드박스와 함께 쓰기"))
        if r.tool in ("Read", "Edit") and r.spec:
            s = r.spec.strip()
            seg = s[1:].split("/")[0].lower() if s.startswith("/") and not s.startswith("//") else ""
            if seg in ABS_LIKE:
                out.append(Finding(WARN, where, "빗금 하나로 시작하면 절대 경로가 아님 - 설정 파일 기준 경로임(문서)",
                                   "루트부터는 //로 시작(Windows는 //c/…)"))
            if "\\" in s:
                out.append(Finding(WARN, where, "역슬래시가 있음 - 규칙은 / 꼴로 맞춤(문서: Windows 경로는 /c/… 로 바꿔 맞춤)",
                                   "/ 로 적기"))
        if r.kind == "allow" and ("deny", r.text) in texts:
            out.append(Finding(NOTE, where, "같은 규칙이 deny에도 있음 - deny가 이김(문서)"))
    for probe in (".env", "config/.env"):
        v = evaluate(f"Read({probe})", st, ctx)
        if v.decision != DENY:
            out.append(Finding(NOTE, f"Read({probe})", ".env 같은 비밀 파일 읽기를 막는 deny가 없음",
                               'permissions.deny에 "Read(**/.env)"를 더하기'))
            break
    if st.default_mode and st.default_mode[0] == "bypassPermissions":
        out.append(Finding(DANGER, f"{SCOPE_NAME[st.default_mode[1]]} defaultMode", "bypassPermissions: 권한 묻기를 건너뜀(문서)",
                           "default·plan·acceptEdits 중에서 고르기"))
    mode_where = f"{SCOPE_NAME[st.default_mode[1]]} defaultMode" if st.default_mode else ""
    mode = st.default_mode[0] if st.default_mode else ""
    if mode == "auto":
        out.append(Finding(WARN, mode_where, "auto: 평소에는 묻지 않고, 셸 명령·네트워크 요청 전에는 사람 대신 백그라운드 분류기가 확인함(문서)",
                           '팀 설정의 기본은 default나 plan으로, auto를 막으려면 permissions.disableAutoMode를 "disable"로(문서)'))
    elif mode == "acceptEdits":
        out.append(Finding(NOTE, mode_where, "acceptEdits: 파일 고치기와 흔한 파일 명령(mkdir·touch·mv·cp 등)을 묻지 않고 받아들임(문서)",
                           "고친 내용은 변경 내역(diff)으로 확인하기"))
    elif mode == "dontAsk":
        out.append(Finding(NOTE, mode_where, "dontAsk: 물어야 할 호출을 모두 거절함(문서) - 허용 규칙에 없는 일은 멈춤"))
    if not st.disable_bypass or st.disable_bypass[0] != "disable":
        out.append(Finding(NOTE, "permissions", "disableBypassPermissionsMode가 disable이 아님 - bypassPermissions 모드를 쓸 수 있음",
                           'permissions.disableBypassPermissionsMode를 "disable"로(문서)'))
    if not st.disable_auto or st.disable_auto[0] != "disable":
        out.append(Finding(NOTE, "permissions", "disableAutoMode가 disable이 아님 - auto 모드를 쓸 수 있음",
                           'permissions.disableAutoMode를 "disable"로(문서)'))
    return sorted(out, key=lambda f: LEVEL_ORDER.index(f.level))


SANDBOXES = {"read-only", "workspace-write", "danger-full-access"}
APPROVALS = {"on-request", "never"}
ACTIONS = ["작업 폴더 안 읽기", "작업 폴더 안 쓰기", "작업 폴더의 .git 쓰기", "작업 폴더 밖 쓰기", "네트워크"]


def read_toml(path: str) -> dict:
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise InputError(f"{path}: 읽지 못함({e.strerror or e})") from None
    try:
        return tomllib.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise InputError(f"{path}: UTF-8로 읽지 못함") from None
    except tomllib.TOMLDecodeError as e:
        raise InputError(f"{path}: TOML 형식 오류({e})") from None


def codex_settings(cfg: dict) -> tuple[str | None, str | None, bool]:
    sw = cfg.get("sandbox_workspace_write", {})
    net = bool(sw.get("network_access", False)) if isinstance(sw, dict) else False
    return cfg.get("sandbox_mode"), cfg.get("approval_policy"), net


def lint_codex(cfg: dict) -> list[Finding]:
    sm, ap, net = codex_settings(cfg)
    out = []
    if ap == "untrusted":
        out.append(Finding(ERROR, "approval_policy", "untrusted는 더는 지원하지 않음 - Codex가 시작하지 못할 수 있음(문서)",
                           'approval_policy = "on-request"로 바꾸기'))
    elif ap is None:
        out.append(Finding(NOTE, "approval_policy", "정하지 않음 - Codex 기본값을 따름(이 도구는 판단하지 않음)",
                           'approval_policy = "on-request"처럼 적어 두기'))
    elif ap not in APPROVALS:
        out.append(Finding(WARN, "approval_policy", f"{ap}: 이 가이드가 승인 문서로 확인한 값(on-request·never)이 아님",
                           "공식 설정 참조에서 확인하기"))
    if sm == "danger-full-access":
        out.append(Finding(DANGER, "sandbox_mode", "샌드박스 없음 - 명령이 PC 전체에 닿음" +
                           (", 승인도 묻지 않음(문서: 권하지 않음)" if ap == "never" else ""),
                           'sandbox_mode = "workspace-write" 또는 "read-only"'))
    elif sm is None:
        out.append(Finding(NOTE, "sandbox_mode", "정하지 않음 - Codex 기본값을 따름(이 도구는 판단하지 않음)",
                           'sandbox_mode = "read-only"처럼 적어 두기'))
    elif sm not in SANDBOXES:
        out.append(Finding(WARN, "sandbox_mode", f"{sm}: 문서의 세 값(read-only·workspace-write·danger-full-access)이 아님"))
    if net and sm == "workspace-write":
        out.append(Finding(WARN, "sandbox_workspace_write.network_access",
                           "네트워크를 켬 - 내려받은 것을 실행하거나 파일을 밖으로 보낼 수 있게 됨(문서는 '위험 높음'으로 표시)",
                           "필요한 작업에서만 켜기"))
    return sorted(out, key=lambda f: LEVEL_ORDER.index(f.level))


def codex_matrix(cfg: dict) -> list[tuple[str, str]]:
    """동작별 결과(문서의 샌드박스 규칙 + 승인 정책). 샌드박스 밖 동작은 on-request면 승인 요청, never면 막힘."""
    sm, ap, net = codex_settings(cfg)
    beyond = {"on-request": "승인 요청", "never": "막힘(묻지 않음)"}.get(
        ap or "", "모름(승인 정책을 정하지 않음)" if ap is None else f"모름({ap}: 이 가이드가 확인한 값이 아님)")
    if sm == "danger-full-access":
        return [(a, "허용(샌드박스 없음)") for a in ACTIONS]
    if sm == "workspace-write":
        inside = {"작업 폴더 안 읽기", "작업 폴더 안 쓰기"} | ({"네트워크"} if net else set())
    elif sm == "read-only":
        inside = {"작업 폴더 안 읽기"}
    else:
        return [(a, "모름(sandbox_mode를 정하지 않음)") for a in ACTIONS]
    return [(a, "허용" if a in inside else beyond) for a in ACTIONS]


# ---------- 출력 ----------

def exit_code(findings: list[Finding]) -> int:
    return 1 if any(f.level in (DANGER, ERROR) for f in findings) else 0


def render_findings(findings: list[Finding]) -> list[str]:
    if not findings:
        return ["(알릴 것 없음)"]
    lines = []
    for f in findings:
        lines.append(f"[{f.level}] {f.where}: {f.message}")
        if f.fix:
            lines.append(f"       고치는 법: {f.fix}")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Claude Code 권한 규칙·Codex 샌드박스 설정 점검(읽기만)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("claude")
    c.add_argument("--user")
    c.add_argument("--project")
    c.add_argument("--local")
    c.add_argument("--cwd", required=True, help="작업 폴더(프로젝트 루트)")
    c.add_argument("--home", required=True, help="홈 폴더(~ 규칙 풀이용)")
    c.add_argument("--call", action="append", default=[], help='판정할 도구 호출, 예: "Bash(npm run test)"')
    c.add_argument("--calls", help="한 줄에 하나씩 적은 도구 호출 파일(# 줄은 건너뜀)")
    c.add_argument("--json", action="store_true")
    x = sub.add_parser("codex")
    x.add_argument("config")
    x.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "codex":
            cfg = read_toml(a.config)
            findings, matrix = lint_codex(cfg), codex_matrix(cfg)
            sm, apol, net = codex_settings(cfg)
            if a.json:
                print(json.dumps({"settings": {"sandbox_mode": sm, "approval_policy": apol, "network_access": net},
                                  "findings": [asdict(f) for f in findings], "matrix": dict(matrix),
                                  "exit_code": exit_code(findings)}, ensure_ascii=False, indent=1))
            else:
                print(f"설정: sandbox_mode={sm or '(없음)'} · approval_policy={apol or '(없음)'} · network_access={'true' if net else 'false'}")
                print("\n".join(render_findings(findings)))
                print("동작별 결과:")
                for act, res in matrix:
                    print(f"  {act}: {res}")
            return exit_code(findings)
        files = {s: getattr(a, s) for s in SCOPES if getattr(a, s)}
        if not files:
            raise InputError("설정 파일을 하나 이상 주어야 함(--user·--project·--local)")
        st = load_settings(files)
        ctx = Ctx(posixpath.normpath(to_posix(a.cwd)), posixpath.normpath(to_posix(a.home)))
        calls = list(a.call)
        if a.calls:
            try:
                with open(a.calls, encoding="utf-8-sig") as f:
                    calls += [ln.strip() for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
            except OSError as e:
                raise InputError(f"{a.calls}: 읽지 못함({e.strerror or e})") from None
        findings = lint_claude(st, ctx)
        verdicts = []
        for call in calls:
            try:
                verdicts.append(evaluate(call, st, ctx))
            except ValueError:
                raise InputError(f"도구 호출 형식이 아님: {call}") from None
        if a.json:
            print(json.dumps({"rules": len(st.rules), "default_mode": st.default_mode[0] if st.default_mode else None,
                              "findings": [asdict(f) for f in findings], "verdicts": [asdict(v) for v in verdicts],
                              "exit_code": exit_code(findings)}, ensure_ascii=False, indent=1))
        else:
            print(f"규칙 {len(st.rules)}개(" + ", ".join(f"{SCOPE_NAME[s]} {sum(r.scope == s for r in st.rules)}" for s in SCOPES if s in files)
                  + f") · 기본 모드 {st.default_mode[0] + ' (' + SCOPE_NAME[st.default_mode[1]] + ')' if st.default_mode else '(정하지 않음)'}")
            print("\n".join(render_findings(findings)))
            if verdicts:
                print("도구 호출 판정:")
                for v in verdicts:
                    src = f" <- {v.rule} ({SCOPE_NAME[v.scope]})" if v.rule else ""
                    print(f"  [{v.decision}] {v.call}{src} - {v.why}")
        return exit_code(findings)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
