r"""메모 폴더 검색·읽기 MCP 서버 — stdio, Python 표준 라이브러리만 (가이드 AI-012 실습 자료, MIT — docs/practice/LICENSE).

    python notes_server.py <메모 폴더>                 # 2026-07-28(요청마다 _meta) + 2025-11-25(initialize) 둘 다
    python notes_server.py <메모 폴더> --legacy-only   # 비교용: 2025-11-25만 아는 서버처럼 동작

두 개정을 함께 받는다.
- 2026-07-28: 핸드셰이크가 없다. 요청마다 params._meta에 io.modelcontextprotocol/protocolVersion과
  io.modelcontextprotocol/clientCapabilities가 있어야 한다. server/discover, 결과마다 resultType.
- 2025-11-25: initialize → notifications/initialized → tools/list·tools/call, ping.
stdio 규칙: 한 줄에 JSON 메시지 하나(UTF-8, 메시지 안에 줄바꿈 없음). stdout에는 MCP 메시지만 쓰고, 기록은 stderr로.
표준 입력이 닫히면 바로 끝낸다.

도구: search_notes(query, limit) — 메모(.md·.txt)에서 대소문자 무시 부분 일치 / read_note(name) — 메모 하나 읽기.
메모 폴더 밖(.. · 절대 경로 · 폴더 밖을 가리키는 링크·디렉터리 연결 · 하드 링크)은 읽지 않는다. 이름에 ':'가 있으면
(드라이브·대체 데이터 스트림) 거부하고, 확장자는 경로를 푼 뒤(8.3 짧은 이름 → 긴 이름)에도 다시 본다.

오류 처리: 도구 하나의 실패는 그 요청의 응답으로만 돌려주고 서버는 계속 돈다.
- 인자가 inputSchema에 안 맞음·읽을 수 없는 메모 → 도구 실행 오류(결과의 isError: true)
- 모르는 도구·CallToolRequest 형식이 아님(arguments가 객체가 아님 등) → JSON-RPC 오류 -32602
- 그 밖의 예상하지 못한 예외 → JSON-RPC 오류 -32603(Internal error), 추적은 stderr
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
from pathlib import Path, PurePosixPath

SERVER_INFO = {"name": "notes-server", "version": "1.0.0"}
MODERN = ["2026-07-28"]  # 요청의 _meta로 받는 개정
LEGACY = ["2025-11-25"]  # initialize로 받는 개정
PV, CC, SI = ("io.modelcontextprotocol/protocolVersion", "io.modelcontextprotocol/clientCapabilities",
              "io.modelcontextprotocol/serverInfo")
INSTRUCTIONS = "메모 폴더를 검색(search_notes)하고 읽는(read_note) 읽기 전용 서버입니다."
MAX_FILE = 100 * 1024
TOOLS = [
    {"name": "search_notes", "title": "메모 검색",
     "description": "메모(.md·.txt)에서 검색어를 대소문자 구분 없이 찾아 파일 이름·줄 번호·그 줄을 돌려준다.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["query"],
                     "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 200},
                                    "limit": {"type": "integer", "minimum": 1, "maximum": 20}}},
     "annotations": {"readOnlyHint": True}},
    {"name": "read_note", "title": "메모 읽기",
     "description": "메모 폴더 안의 메모 하나(.md·.txt, 100 KiB 이하)를 읽는다. 이름은 search_notes가 돌려준 상대 경로.",
     "inputSchema": {"type": "object", "additionalProperties": False, "required": ["name"],
                     "properties": {"name": {"type": "string", "minLength": 1, "maxLength": 260}}},
     "annotations": {"readOnlyHint": True}},
]


class RpcError(Exception):
    def __init__(self, code: int, message: str, data=None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


class ToolInputError(Exception):
    """도구 실행 오류(isError: true)로 돌려줄 입력 문제 — 모델이 고쳐서 다시 부를 수 있게."""


def log(msg: str) -> None:
    # stderr도 UTF-8 문자열로(stdio 규칙). 콘솔 인코딩(예: cp949)에 맡기지 않고 바이트로 쓴다
    sys.stderr.buffer.write(f"[notes-server] {msg}\n".encode("utf-8", "backslashreplace"))  # 짝 없는 서로게이트도 죽지 않게
    sys.stderr.buffer.flush()


def has_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def check_args(schema: dict, args) -> None:
    if not isinstance(args, dict):
        raise ToolInputError("arguments는 객체여야 함")
    props = schema["properties"]
    for key in schema.get("required", []):
        if key not in args:
            raise ToolInputError(f"필수 인자 '{key}'가 없음")
    for key, value in args.items():
        if key not in props:
            raise ToolInputError(f"모르는 인자 '{key}'")
        rule = props[key]
        if rule["type"] == "string":
            if not isinstance(value, str):
                raise ToolInputError(f"'{key}'는 문자열이어야 함")
            if has_surrogate(value):  # JSON으로는 쓸 수 있지만(\ud800) 유효한 유니코드 문자가 아님
                raise ToolInputError(f"'{key}'에 짝 없는 서로게이트(유효하지 않은 유니코드)")
            if not rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", 10**9):
                raise ToolInputError(f"'{key}' 길이는 {rule.get('minLength', 0)}~{rule.get('maxLength')}자")
        elif rule["type"] == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ToolInputError(f"'{key}'는 정수여야 함")
            if not rule.get("minimum", -10**9) <= value <= rule.get("maximum", 10**9):
                raise ToolInputError(f"'{key}'는 {rule.get('minimum')}~{rule.get('maximum')}")


class Notes:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def inside(self, path: Path) -> bool:
        return path.resolve().is_relative_to(self.root)

    def files(self) -> list[tuple[str, Path]]:
        found = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            keep = []
            for d in sorted(dirnames):  # 링크·디렉터리 연결은 따라가지 않는다(os.walk는 연결로는 내려감)
                full = os.path.join(dirpath, d)
                if not (os.path.islink(full) or os.path.isjunction(full)):
                    keep.append(d)
            dirnames[:] = keep
            for f in sorted(filenames):
                full = Path(dirpath, f)
                if full.suffix.lower() in (".md", ".txt") and not full.is_symlink() and self.inside(full):
                    found.append((full.relative_to(self.root).as_posix(), full))
        return found

    @staticmethod
    def hard_linked(path: Path) -> bool:
        # 하드 링크는 경로를 풀어도 폴더 안이라 resolve로는 알 수 없다 — 이름이 둘 이상이면 읽지 않는다
        return path.stat().st_nlink > 1

    def resolve(self, name: str) -> Path:
        if "\x00" in name:
            raise ToolInputError("이름에 NUL 문자")
        if ":" in name:  # 드라이브(C:) · 대체 데이터 스트림(ok.md:hidden.txt, ::$DATA)
            raise ToolInputError("이름에 ':'를 쓸 수 없음(드라이브·대체 데이터 스트림)")
        rel = PurePosixPath(name.replace("\\", "/"))
        if rel.is_absolute() or ".." in rel.parts:
            raise ToolInputError("메모 폴더 안의 상대 경로만 읽음(.. · 절대 경로 금지)")
        if rel.suffix.lower() not in (".md", ".txt"):
            raise ToolInputError("메모(.md·.txt)만 읽음")
        full = self.root.joinpath(*rel.parts)
        if not self.inside(full):  # 링크·디렉터리 연결이 폴더 밖을 가리키는 경우
            raise ToolInputError("메모 폴더 밖을 가리키는 경로는 읽지 않음")
        if not full.is_file():
            raise ToolInputError(f"메모가 없음: {rel.as_posix()}")
        if full.resolve().suffix.lower() not in (".md", ".txt"):  # 8.3 짧은 이름(KEYS~1.TXT → keys.txtbak)
            raise ToolInputError("메모(.md·.txt)만 읽음(경로를 푼 실제 이름 기준)")
        if self.hard_linked(full):
            raise ToolInputError("하드 링크인 파일은 읽지 않음(폴더 밖 파일과 같은 내용일 수 있음)")
        if full.stat().st_size > MAX_FILE:
            raise ToolInputError("100 KiB보다 큰 메모는 읽지 않음")
        return full

    def search(self, query: str, limit: int = 5) -> dict:
        q, matches, skipped = query.casefold(), [], 0
        for name, path in self.files():
            try:
                if self.hard_linked(path) or path.stat().st_size > MAX_FILE:
                    skipped += 1
                    continue
                text = path.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:  # 읽을 수 없는 메모(권한·잠금·동기화 폴더의 내려받지 않은 파일 등)는 건너뛴다
                skipped += 1
                continue
            for no, line in enumerate(text.splitlines(), 1):
                if q in line.casefold():
                    matches.append({"name": name, "line": no, "text": line.strip()[:200]})
                    if len(matches) >= limit:
                        return {"query": query, "matches": matches, "skipped": skipped}
        return {"query": query, "matches": matches, "skipped": skipped}

    def read(self, name: str) -> dict:
        path = self.resolve(name)
        return {"name": PurePosixPath(name.replace("\\", "/")).as_posix(),
                "text": path.read_text(encoding="utf-8-sig", errors="replace")}


class Server:
    def __init__(self, root: Path, legacy_only: bool = False) -> None:
        self.notes, self.legacy_only = Notes(root), legacy_only
        self.legacy = False  # initialize를 받으면 이 프로세스는 2025-11-25 방식(stdio에서는 프로세스 단위)

    # --- 도구 ----------------------------------------------------------------------------------
    def call_tool(self, params: dict, modern: bool) -> dict:
        name = params.get("name")
        if not isinstance(name, str) or not isinstance(params.get("arguments", {}), dict):
            # CallToolRequest 형식이 아님(명세: 형식이 잘못된 요청 = 프로토콜 오류)
            raise RpcError(-32602, "Invalid params: name은 문자열, arguments는 객체여야 함")
        tool = next((t for t in TOOLS if t["name"] == name), None)
        if tool is None:  # 모르는 도구 = 프로토콜 오류
            raise RpcError(-32602, f"Unknown tool: {name}")
        try:
            check_args(tool["inputSchema"], params.get("arguments", {}))
            args = params.get("arguments", {})
            data = self.notes.search(args["query"], args.get("limit", 5)) if name == "search_notes" \
                else self.notes.read(args["name"])
            result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                      "structuredContent": data, "isError": False}
        except ToolInputError as e:  # 도구 실행 오류 = 결과 안의 isError(모델이 보고 고칠 수 있게)
            result = {"content": [{"type": "text", "text": f"입력 오류: {e}"}], "isError": True}
        except OSError as e:  # 읽을 수 없는 메모도 도구 실행 오류 — 서버는 계속 돈다
            result = {"content": [{"type": "text", "text": f"메모를 읽을 수 없음: {type(e).__name__}"}], "isError": True}
        return self.complete(result) if modern else result

    @staticmethod
    def complete(result: dict) -> dict:
        return {"resultType": "complete", **result, "_meta": {SI: SERVER_INFO}}

    # --- 요청 처리 -------------------------------------------------------------------------------
    def handle(self, msg) -> dict | None:
        if not isinstance(msg, dict):
            return error(None, -32600, "Invalid Request: 배열(일괄 요청)이나 객체가 아닌 메시지는 받지 않음")
        rid = msg.get("id")
        valid_id = isinstance(rid, (str, int)) and not isinstance(rid, bool)
        if msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            return error(rid if valid_id else None, -32600, "Invalid Request")
        method, params = msg["method"], msg.get("params", {})
        if "id" not in msg:  # 알림: 응답하지 않는다
            if method == "notifications/initialized":
                log("notifications/initialized 받음")
            return None
        if not valid_id:
            return error(None, -32600, "Invalid Request: id는 문자열이나 정수(null 불가)")
        try:
            if not isinstance(params, dict):
                raise RpcError(-32602, "params는 객체여야 함")
            log(f"요청 {method}")
            meta = params.get("_meta")
            if not self.legacy_only and isinstance(meta, dict) and PV in meta:
                return {"jsonrpc": "2.0", "id": rid, "result": self.modern(method, params, meta)}
            return {"jsonrpc": "2.0", "id": rid, "result": self.old(method, params)}
        except RpcError as e:
            return error(rid, e.code, e.message, e.data)
        except Exception:  # 처리하지 못한 예외: 이 요청만 -32603으로 실패시키고 서버는 계속 돈다
            log("내부 오류(이 요청만 실패, 서버는 계속):\n" + traceback.format_exc().rstrip())
            return error(rid, -32603, "Internal error")

    def modern(self, method: str, params: dict, meta: dict) -> dict:
        version = meta[PV]
        if version not in MODERN:
            raise RpcError(-32022, "Unsupported protocol version", {"supported": MODERN, "requested": version})
        if not isinstance(meta.get(CC), dict):
            raise RpcError(-32602, f"_meta에 {CC}가 없음")
        if method == "server/discover":
            return self.complete({"supportedVersions": MODERN, "capabilities": {"tools": {}},
                                  "instructions": INSTRUCTIONS, "ttlMs": 3600000, "cacheScope": "public"})
        if method == "tools/list":
            return self.complete({"tools": TOOLS, "ttlMs": 3600000, "cacheScope": "public"})
        if method == "tools/call":
            return self.call_tool(params, modern=True)
        raise RpcError(-32601, f"Method not found: {method} (2026-07-28)")

    def old(self, method: str, params: dict) -> dict:
        if method == "initialize":
            requested = params.get("protocolVersion")
            self.legacy = True
            return {"protocolVersion": requested if requested in LEGACY else LEGACY[-1],
                    "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO,
                    "instructions": INSTRUCTIONS}
        if method == "ping":
            return {}
        if self.legacy_only and method == "server/discover":
            raise RpcError(-32601, "Method not found: server/discover")
        if not self.legacy:
            if self.legacy_only:
                raise RpcError(-32600, "initialize를 먼저 보내야 함")
            raise RpcError(-32602, f"요청 _meta에 {PV}·{CC}가 없음 — 2026-07-28 방식이면 _meta를, "
                                   "2025-11-25 방식이면 initialize를 먼저 보낼 것")
        if method == "tools/list":
            return {"tools": TOOLS}
        if method == "tools/call":
            return self.call_tool(params, modern=False)
        raise RpcError(-32601, f"Method not found: {method}")


def error(rid, code: int, message: str, data=None) -> dict:
    err = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": rid, "error": err}


def send(obj: dict) -> None:
    # json.dumps는 문자열 안의 줄바꿈을 \n으로 바꾸므로 메시지 안에 실제 줄바꿈이 없다. 콘솔 인코딩과 무관하게 UTF-8 바이트로 쓴다
    try:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:  # 짝 없는 서로게이트가 섞이면 \uXXXX로 이스케이프(그래도 유효한 JSON·UTF-8)
        data = json.dumps(obj).encode("utf-8")
    sys.stdout.buffer.write(data + b"\n")
    sys.stdout.buffer.flush()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or not Path(argv[0]).is_dir():
        sys.stderr.write("사용법: python notes_server.py <메모 폴더> [--legacy-only]\n")
        return 2
    server = Server(Path(argv[0]), legacy_only="--legacy-only" in argv[1:])
    log(f"시작 ({'2025-11-25만' if server.legacy_only else '2026-07-28 + 2025-11-25'})")
    for raw in sys.stdin.buffer:  # 표준 입력이 닫히면 반복이 끝나고 바로 종료한다
        line = raw.rstrip(b"\r\n")
        if not line.strip():
            continue
        try:
            msg = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):  # JSONDecodeError·UnicodeDecodeError는 ValueError의 하위 클래스. 4,300자리를
            # 넘는 정수 문자열(파이썬의 정수 문자열 변환 한도)도 ValueError, 아주 깊게 중첩된 배열·객체는 RecursionError
            send(error(None, -32700, "Parse error"))
            continue
        try:
            reply = server.handle(msg)
            if reply is not None:
                send(reply)
        except Exception:  # 마지막 안전망: 어떤 줄도 서버를 끝내지 못하게
            log("처리하지 못한 오류:\n" + traceback.format_exc().rstrip())
            send(error(None, -32603, "Internal error"))
    log("표준 입력이 닫혀 종료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
