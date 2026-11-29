"""toolloop - 모델이 부른 도구를 실행하고, 위험한 도구는 사람이 승인하게 하는 '도구 호출 루프' (가이드 AI-010 실습 자료, MIT — docs/practice/LICENSE).

Claude Messages API의 도구 사용 형식(문서 2026-11-29 확인)을 그대로 쓴다.
- 모델 응답: content에 {"type": "tool_use", "id", "name", "input"} 블록, stop_reason "tool_use".
- 내 응답: 다음 user 메시지 하나에 모든 tool_use에 대한 {"type": "tool_result", "tool_use_id", "content", "is_error"}를
  같은 순서로, 글보다 먼저 넣는다. 실패·거절·잘못된 입력은 is_error: true와 설명하는 문장으로 알린다.
- stop_reason이 max_tokens나 refusal이면 그 응답의 도구는 실행하지 않는다(잘렸거나 거절된 호출).
실제 API는 부르지 않는다. ScriptedModel이 정해 둔 응답을 돌려주고, 문서의 형식 규칙을 어기면 '모의 400'으로 거절한다.
도구는 메모리 안의 가짜 폴더(FakeFS)에서만 동작한다 - 내 PC의 파일은 건드리지 않는다.

    python toolloop.py demo 정리 --approve move_file        # 시나리오 실행(move_file만 승인, 나머지 승인 도구는 거절)
    python toolloop.py demo 정리 --interactive              # 승인할지 하나씩 묻기
    python toolloop.py list                                 # 시나리오 목록
종료 코드: 0 모델이 끝냄(end_turn) · 1 도중에 멈춤(max_tokens·refusal·최대 반복) · 2 입력 오류·모의 400(형식 규칙 위반)
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Callable

NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")  # 도구 이름 규칙(문서)


class ProtocolError(Exception):
    """모의 API가 요청을 거절함(문서의 형식 규칙 위반 - 실제 API라면 400 invalid_request_error)."""


class ToolError(Exception):
    """도구가 실행 중 실패함 - tool_result의 is_error: true로 모델에 알린다."""


# ---------- 도구와 입력 확인 ----------

@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    func: Callable[[dict], str]
    needs_approval: bool = False  # 파일을 바꾸거나 밖으로 보내는 도구는 사람이 승인

    def definition(self) -> dict:
        if not NAME_RE.match(self.name):
            raise ValueError(f"도구 이름 규칙에 맞지 않음: {self.name}")
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list}


def validate(schema: dict, value: dict) -> list[str]:
    """JSON Schema의 일부(type·required·properties·additionalProperties·enum·maxLength·minimum·maximum)만 본다."""
    errs = []
    if not isinstance(value, dict):
        return ["입력이 객체가 아님"]
    props = schema.get("properties", {})
    for req in schema.get("required", []):
        if req not in value:
            errs.append(f"필수 항목 '{req}'이(가) 없음")
    if schema.get("additionalProperties") is False:
        errs += [f"모르는 항목 '{k}'" for k in value if k not in props]
    for k, v in value.items():
        spec = props.get(k)
        if not spec:
            continue
        want = TYPES.get(spec.get("type", ""))
        if want and (not isinstance(v, want) or (spec.get("type") in ("integer", "number") and isinstance(v, bool))):
            errs.append(f"'{k}'의 형식이 {spec['type']}이(가) 아님")
            continue
        if "enum" in spec and v not in spec["enum"]:
            errs.append(f"'{k}'는 {spec['enum']} 중 하나여야 함")
        if isinstance(v, str) and "maxLength" in spec and len(v) > spec["maxLength"]:
            errs.append(f"'{k}'가 {spec['maxLength']}자를 넘음")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if "minimum" in spec and v < spec["minimum"]:
                errs.append(f"'{k}'가 {spec['minimum']}보다 작음")
            if "maximum" in spec and v > spec["maximum"]:
                errs.append(f"'{k}'가 {spec['maximum']}보다 큼")
    return errs


# ---------- 가짜 폴더와 예시 도구 ----------

class FakeFS:
    """메모리 안의 가짜 파일들. 실제 파일 시스템은 건드리지 않는다."""

    def __init__(self, files: dict[str, str]):
        self.files = dict(files)
        self.sent: list[dict] = []

    def tools(self) -> dict[str, Tool]:
        def s(name, maxlen=200):
            return {name: {"type": "string", "maxLength": maxlen}}

        def obj(props: dict, required: list[str]) -> dict:
            return {"type": "object", "properties": props, "required": required, "additionalProperties": False}

        return {t.name: t for t in [
            Tool("list_files", "폴더 안의 파일 이름을 보여 준다. 읽기만 한다.", obj(s("folder"), ["folder"]), self.list_files),
            Tool("read_file", "파일 내용을 읽는다. 읽기만 한다.", obj(s("path"), ["path"]), self.read_file),
            Tool("move_file", "파일을 다른 폴더로 옮긴다. 대상에 같은 이름이 있으면 실패한다.", obj({**s("src"), **s("dst")}, ["src", "dst"]),
                 self.move_file, needs_approval=True),
            Tool("delete_file", "파일을 지운다. 되돌릴 수 없다.", obj(s("path"), ["path"]), self.delete_file, needs_approval=True),
            Tool("send_message", "팀이나 나에게 메시지를 보낸다.",
                 obj({"to": {"type": "string", "enum": ["team", "me"]}, **s("text", 500)}, ["to", "text"]), self.send_message,
                 needs_approval=True),
        ]}

    def list_files(self, a):
        folder = a["folder"].rstrip("/") + "/"
        names = sorted(p[len(folder):] for p in self.files if p.startswith(folder))
        if not names:
            raise ToolError(f"폴더 '{a['folder']}'에 파일이 없거나 폴더가 없음 - list_files로 다른 폴더 이름을 확인할 것")
        return "\n".join(names)

    def read_file(self, a):
        if a["path"] not in self.files:
            raise ToolError(f"파일 '{a['path']}'이(가) 없음 - list_files로 이름을 확인할 것")
        return self.files[a["path"]]

    def move_file(self, a):
        src, dst = a["src"], a["dst"]
        if src not in self.files:
            raise ToolError(f"옮길 파일 '{src}'이(가) 없음")
        if dst in self.files:
            raise ToolError(f"대상 '{dst}'에 같은 이름이 있음 - 덮어쓰지 않음")
        self.files[dst] = self.files.pop(src)
        return f"옮김: {src} -> {dst}"

    def delete_file(self, a):
        if a["path"] not in self.files:
            raise ToolError(f"지울 파일 '{a['path']}'이(가) 없음")
        del self.files[a["path"]]
        return f"지움: {a['path']}"

    def send_message(self, a):
        self.sent.append(dict(a))
        return f"보냄: {a['to']}"


# ---------- 모의 모델(정해 둔 응답 + 형식 검사) ----------

def merge_turns(messages: list[dict]) -> list[dict]:
    """Messages API 문서: 연속한 user·assistant 차례는 하나로 합쳐짐. 글자 content는 text 블록 하나로 본다."""
    out: list[dict] = []
    for m in messages:
        blocks = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        if out and out[-1]["role"] == m["role"]:
            out[-1]["content"] = out[-1]["content"] + list(blocks)
        else:
            out.append({"role": m["role"], "content": list(blocks)})
    return out


def check_request(messages: list[dict]) -> None:
    """문서의 형식 규칙: tool_use 바로 다음 user 메시지에 모든 tool_use_id의 tool_result가 있어야 하고, 글은 모든 tool_result 뒤에.
    연속한 같은 역할의 메시지는 먼저 합친다(나눠 보내도 오류는 아님 - 다만 모델이 병렬 호출을 덜 하게 된다고 문서가 적음)."""
    messages = merge_turns(messages)
    for i, m in enumerate(messages):
        if m["role"] != "assistant" or not isinstance(m["content"], list):
            continue
        ids = [b["id"] for b in m["content"] if b.get("type") == "tool_use"]
        if not ids:
            continue
        if i + 1 >= len(messages):
            continue  # 마지막 assistant 메시지(아직 답하지 않음) - 이 함수는 요청을 보낼 때만 부름
        nxt = messages[i + 1]
        if nxt["role"] != "user" or not isinstance(nxt["content"], list):
            raise ProtocolError(f"모의 400: tool_use ids were found without tool_result blocks immediately after: {ids}")
        blocks = nxt["content"]
        kinds = [b.get("type") for b in blocks]
        if "tool_result" in kinds:
            last = len(kinds) - 1 - kinds[::-1].index("tool_result")
            if "text" in kinds[:last]:  # 첫 결과 앞만이 아니라 마지막 결과 앞까지
                raise ProtocolError("모의 400: tool_result 블록이 모두 user 메시지 content의 앞에 와야 함(글은 모든 결과 뒤에)")
        got = [b["tool_use_id"] for b in blocks if b.get("type") == "tool_result"]
        missing = [x for x in ids if x not in got]
        if missing:
            raise ProtocolError(f"모의 400: tool_use ids were found without tool_result blocks immediately after: {missing}")
    for i, m in enumerate(messages):  # 거꾸로: tool_result는 바로 앞 assistant 메시지의 tool_use에 대한 답이어야 함
        if m["role"] != "user" or not isinstance(m["content"], list):
            continue
        got = [b["tool_use_id"] for b in m["content"] if b.get("type") == "tool_result"]
        prev = messages[i - 1] if i > 0 else {"role": "", "content": []}
        prev_ids = [b["id"] for b in prev["content"] if isinstance(prev["content"], list) and b.get("type") == "tool_use"] \
            if prev["role"] == "assistant" else []
        extra = [x for x in got if x not in prev_ids]
        if extra:
            raise ProtocolError(f"모의 400: 바로 앞 assistant 메시지의 tool_use에 없는 tool_use_id: {extra}")


class ScriptedModel:
    """정해 둔 응답을 차례로 돌려주는 모의 모델. 부를 때마다 요청의 형식 규칙을 확인한다."""

    def __init__(self, responses: list[dict] | Callable[[int, list[dict]], dict]):
        self.responses = responses
        self.calls = 0
        self.requests: list[list[dict]] = []

    def create(self, messages: list[dict], tools: list[dict]) -> dict:
        check_request(messages)
        self.requests.append(copy.deepcopy(messages))
        self.calls += 1
        if callable(self.responses):
            return self.responses(self.calls, messages)
        if self.calls > len(self.responses):
            raise ProtocolError("모의 모델: 준비한 응답을 다 씀")
        return copy.deepcopy(self.responses[self.calls - 1])


# ---------- 루프 ----------

@dataclass
class Outcome:
    status: str  # end_turn · max_tokens · refusal · max_iterations · unexpected_stop
    text: str
    messages: list[dict]
    audit: list[dict] = field(default_factory=list)


Approver = Callable[[Tool, dict], bool]


def deny_all(tool: Tool, inp: dict) -> bool:
    return False


def allow_only(names: set[str]) -> Approver:
    return lambda tool, inp: tool.name in names


def run_tool_calls(blocks: list[dict], tools: dict[str, Tool], approve: Approver, audit: list[dict], step: int) -> list[dict]:
    """tool_use 블록마다 tool_result 하나(같은 순서). 승인이 필요한 도구는 실행하기 전에 묻는다."""
    results = []
    for b in blocks:
        tid, name, inp = b["id"], b["name"], b.get("input", {})
        tool = tools.get(name)
        decision, is_error = "", True
        if tool is None:
            content, decision = f"모르는 도구 '{name}' - 쓸 수 있는 도구: {', '.join(sorted(tools))}", "모르는 도구"
        elif errs := validate(tool.input_schema, inp):
            content, decision = "입력이 맞지 않음: " + "; ".join(errs), "입력 오류"
        elif tool.needs_approval and not approve(tool, inp):
            content, decision = "사용자가 이 호출을 거절함 - 실행하지 않았음. 다른 방법을 제안하거나 사용자에게 물을 것", "거절"
        else:
            try:
                content, is_error = tool.func(inp), False
                decision = "승인 후 실행" if tool.needs_approval else "자동 실행(읽기만)"
            except ToolError as e:
                content, decision = f"실행 실패: {e}", "실행 오류"
            except Exception as e:  # 도구의 예상 못 한 오류도 루프를 멈추지 않고 모델에 알림
                content, decision = f"실행 실패(예상 못 한 오류): {type(e).__name__}", "실행 오류"
        audit.append({"step": step, "tool": name, "input": inp, "decision": decision, "result": content})
        results.append({"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": is_error})
    return results


def run(model, tools: dict[str, Tool], user_text: str, approve: Approver = deny_all, max_iterations: int = 8) -> Outcome:
    messages: list[dict] = [{"role": "user", "content": user_text}]
    audit: list[dict] = []
    defs = [t.definition() for t in tools.values()]
    for step in range(1, max_iterations + 1):
        resp = model.create(messages=messages, tools=defs)
        content, stop = resp["content"], resp["stop_reason"]
        messages.append({"role": "assistant", "content": content})  # 응답 전체(tool_use 포함)를 그대로 이어 붙임
        text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
        if stop == "end_turn":
            return Outcome("end_turn", text, messages, audit)
        if stop in ("max_tokens", "refusal"):  # 잘렸거나 거절된 응답의 도구는 실행하지 않음
            return Outcome(stop, text, messages, audit)
        if stop != "tool_use":
            return Outcome("unexpected_stop", text, messages, audit)
        uses = [b for b in content if b.get("type") == "tool_use"]
        messages.append({"role": "user", "content": run_tool_calls(uses, tools, approve, audit, step)})  # 결과는 한 메시지에
    return Outcome("max_iterations", "", messages, audit)


# ---------- 시나리오 ----------

def tu(i: str, name: str, inp: dict) -> dict:
    return {"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": inp}


def txt(t: str) -> dict:
    return {"type": "text", "text": t}


START = {"drafts/a.md": "# 1분기 초안", "drafts/b.md": "# 2분기 초안", "notes/todo.txt": "할 일"}
SCENARIOS: dict[str, tuple[str, str, list[dict] | Callable]] = {
    "정리": ("drafts의 초안을 archive로 옮기고 팀에 알려 줘(병렬 호출·승인)", "drafts의 초안을 archive로 옮기고 팀에 알려 줘", [
        {"content": [txt("폴더부터 볼게요."), tu("01", "list_files", {"folder": "drafts"})], "stop_reason": "tool_use"},
        {"content": [tu("02", "move_file", {"src": "drafts/a.md", "dst": "archive/a.md"}),
                     tu("03", "move_file", {"src": "drafts/b.md", "dst": "archive/b.md"}),
                     tu("04", "send_message", {"to": "team", "text": "초안 2개를 archive로 옮겼습니다"})], "stop_reason": "tool_use"},
        {"content": [txt("a.md·b.md를 archive로 옮겼습니다. 팀 알림은 승인되지 않아 보내지 않았습니다.")], "stop_reason": "end_turn"},
    ]),
    "입력오류": ("필수 항목을 빠뜨린 호출을 모델이 고침", "a.md를 읽어 줘", [
        {"content": [tu("11", "read_file", {})], "stop_reason": "tool_use"},
        {"content": [tu("12", "read_file", {"path": "drafts/a.md"})], "stop_reason": "tool_use"},
        {"content": [txt("a.md의 제목은 '1분기 초안'입니다.")], "stop_reason": "end_turn"},
    ]),
    "모르는도구": ("정의하지 않은 도구를 부름", "디스크를 정리해 줘", [
        {"content": [tu("21", "format_disk", {"drive": "C"})], "stop_reason": "tool_use"},
        {"content": [txt("그 도구는 없어서 정리할 수 없습니다.")], "stop_reason": "end_turn"},
    ]),
    "잘린응답": ("max_tokens로 잘린 응답의 도구는 실행하지 않음", "drafts를 지워 줘", [
        {"content": [txt("drafts의 파일을 지우겠습니다."), tu("31", "delete_file", {"path": "drafts/a.md"})], "stop_reason": "max_tokens"},
    ]),
    "거절된응답": ("refusal 응답의 도구는 실행하지 않음", "notes를 지워 줘", [
        {"content": [tu("41", "delete_file", {"path": "notes/todo.txt"})], "stop_reason": "refusal"},
    ]),
    "끝없는호출": ("같은 도구를 계속 부르면 최대 반복에서 멈춤", "파일을 계속 확인해 줘",
              lambda n, m: {"content": [tu(f"5{n}", "list_files", {"folder": "drafts"})], "stop_reason": "tool_use"}),
    "실행오류": ("없는 파일을 읽으면 is_error로 알리고 계속", "c.md를 읽어 줘", [
        {"content": [tu("61", "read_file", {"path": "drafts/c.md"})], "stop_reason": "tool_use"},
        {"content": [txt("c.md는 없습니다. drafts에는 a.md·b.md가 있습니다.")], "stop_reason": "end_turn"},
    ]),
}


def interactive(tool: Tool, inp: dict) -> bool:
    print(f"  승인 요청: {tool.name}({json.dumps(inp, ensure_ascii=False)}) - {tool.description}")
    try:
        ans = input("  실행할까요? [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    return ans in ("y", "yes", "예", "ㅇ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="도구 호출 루프와 승인 단계(모의 모델, 실제 API를 부르지 않음)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    d = sub.add_parser("demo")
    d.add_argument("scenario")
    g = d.add_mutually_exclusive_group()
    g.add_argument("--approve", default="", help="승인할 도구 이름(쉼표로). 나머지 승인 도구는 거절")
    g.add_argument("--interactive", action="store_true", help="승인할지 하나씩 묻기")
    d.add_argument("--max-iterations", type=int, default=8)
    d.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        for k, (desc, _, _) in SCENARIOS.items():
            print(f"{k}: {desc}")
        return 0
    if a.scenario not in SCENARIOS:
        print(f"입력 오류: 모르는 시나리오 {a.scenario!r} - python toolloop.py list", file=sys.stderr)
        return 2
    _, prompt, script = SCENARIOS[a.scenario]
    fs = FakeFS(START)
    approver = interactive if a.interactive else allow_only({x.strip() for x in a.approve.split(",") if x.strip()})
    try:
        if a.max_iterations < 1:
            print("입력 오류: --max-iterations는 1 이상", file=sys.stderr)
            return 2
        out = run(ScriptedModel(script), fs.tools(), prompt, approver, a.max_iterations)
    except ProtocolError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    code = 0 if out.status == "end_turn" else 1
    if a.json:
        print(json.dumps({"status": out.status, "text": out.text, "audit": out.audit, "files": sorted(fs.files), "sent": fs.sent,
                          "exit_code": code}, ensure_ascii=False, indent=1))
        return code
    print(f"사용자: {prompt}")
    for e in out.audit:
        print(f"  [{e['step']}단계] {e['tool']}({json.dumps(e['input'], ensure_ascii=False)}) -> {e['decision']}: {e['result'].replace(chr(10), ', ')}")
    reason = {"end_turn": "모델이 끝냄", "max_tokens": "max_tokens로 잘림 - 도구를 실행하지 않음(max_tokens를 늘려 다시 요청)",
              "refusal": "모델이 거절함 - 도구를 실행하지 않음", "max_iterations": f"최대 반복({a.max_iterations})에서 멈춤",
              "unexpected_stop": "예상하지 못한 stop_reason"}[out.status]
    print(f"모델: {out.text or '(글 없음)'}")
    print(f"결과: {reason} · 가짜 폴더의 파일 {', '.join(sorted(fs.files))} · 보낸 메시지 {len(fs.sent)}개")
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
