r"""MCP 서버를 stdio로 띄워 확인하는 작은 시험용 클라이언트 (가이드 AI-012 실습 자료, MIT — docs/practice/LICENSE).

    python mcp_client.py <메모 폴더> [--legacy-only] [--query 회의]

1. 서버를 하위 프로세스로 띄운다(stdin·stdout은 MCP 메시지, stderr는 기록).
2. 개정 감지(2026-07-28 stdio 하위 호환 규칙): 먼저 server/discover를 보낸다.
   DiscoverResult면 새 방식 / UnsupportedProtocolVersionError(-32022)면 새 방식이지만 판이 안 맞음(initialize로 돌아가지 않음) /
   그 밖의 오류나 시간 초과면 옛 방식 → initialize · notifications/initialized.
3. tools/list · tools/call을 부르고, 표준 입력을 닫아 끝낸다(정해진 시간 안에 안 끝나면 강제 종료).
보낸 메시지(→)와 받은 메시지(←)를 그대로 출력한다. stdout에서 JSON이 아닌 줄이 나오면 따로 모은다.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODERN = "2026-07-28"
LEGACY = "2025-11-25"
CLIENT_INFO = {"name": "practice-client", "version": "1.0.0"}


def meta(version: str = MODERN) -> dict:
    return {"io.modelcontextprotocol/protocolVersion": version, "io.modelcontextprotocol/clientInfo": CLIENT_INFO,
            "io.modelcontextprotocol/clientCapabilities": {}}


class StdioClient:
    def __init__(self, cmd: list[str], env: dict | None = None, echo=None) -> None:
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env=env)
        self.lines: queue.Queue = queue.Queue()
        self.raw: list[bytes] = []  # stdout에서 받은 모든 줄
        self.bad: list[str] = []  # JSON-RPC 메시지가 아닌 stdout 줄
        self.stderr: list[str] = []
        self.ids = itertools.count(1)
        self.echo = echo or (lambda s: None)
        self.readers = [threading.Thread(target=self._read_out, daemon=True),
                        threading.Thread(target=self._read_err, daemon=True)]
        for t in self.readers:
            t.start()

    def _read_out(self) -> None:
        for raw in self.proc.stdout:
            self.raw.append(raw)
            text = raw.rstrip(b"\r\n")
            try:
                msg = json.loads(text.decode("utf-8"))
                if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
                    raise ValueError
            except (UnicodeDecodeError, ValueError):
                self.bad.append(text.decode("utf-8", "replace"))
                continue
            self.lines.put(msg)
        self.lines.put(None)

    def _read_err(self) -> None:
        for raw in self.proc.stderr:
            self.stderr.append(raw.decode("utf-8", "replace").rstrip())

    def send_raw(self, data: bytes) -> None:
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, obj) -> None:
        self.echo("→ " + json.dumps(obj, ensure_ascii=False))
        self.send_raw(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")

    def receive(self, timeout: float = 5.0) -> dict | None:
        try:
            msg = self.lines.get(timeout=timeout)
        except queue.Empty:
            return None
        if msg is not None:
            self.echo("← " + json.dumps(msg, ensure_ascii=False))
        return msg

    def request(self, method: str, params: dict | None = None, timeout: float = 5.0) -> dict | None:
        rid = next(self.ids)
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, **({"params": params} if params is not None else {})})
        deadline = time.monotonic() + timeout
        while (left := deadline - time.monotonic()) > 0:
            msg = self.receive(left)
            if msg is None:
                return None
            if msg.get("id") == rid:
                return msg
        return None

    def notify(self, method: str, params: dict | None = None) -> None:
        self.send({"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})})

    def close(self, grace: float = 3.0) -> tuple[int, float, bool]:
        """표준 입력을 닫고 기다린다. grace초 안에 안 끝나면 강제 종료. (종료 코드, 걸린 초, 강제 종료 여부)"""
        t0 = time.monotonic()
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            code = self.proc.wait(timeout=grace)
            killed = False
        except subprocess.TimeoutExpired:
            self.proc.kill()
            code, killed = self.proc.wait(), True
        secs = time.monotonic() - t0
        for t in self.readers:  # 남은 출력을 다 읽은 뒤 파이프를 닫는다
            t.join(timeout=2)
        self.proc.stdout.close()
        self.proc.stderr.close()
        return code, secs, killed

    # --- 개정 감지 ------------------------------------------------------------------------------
    def connect(self, timeout: float = 3.0) -> tuple[str, dict | None]:
        """('modern' | 'modern-unsupported' | 'legacy', 응답)"""
        r = self.request("server/discover", {"_meta": meta()}, timeout=timeout)
        if r and "result" in r and "supportedVersions" in r["result"]:
            return "modern", r
        if r and r.get("error", {}).get("code") == -32022:
            return "modern-unsupported", r  # 새 방식 서버 — initialize로 돌아가지 않는다
        init = self.request("initialize", {"protocolVersion": LEGACY, "capabilities": {}, "clientInfo": CLIENT_INFO})
        if init and "result" in init:
            self.notify("notifications/initialized")
        return "legacy", init

    def call(self, era: str, method: str, params: dict | None = None) -> dict | None:
        params = dict(params or {})
        if era.startswith("modern"):
            params["_meta"] = meta()
        return self.request(method, params)


def server_cmd(notes: Path, *extra: str, utf8: bool = True) -> list[str]:
    return [sys.executable, *(["-X", "utf8"] if utf8 else []), "-B", str(HERE / "notes_server.py"), str(notes), *extra]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="MCP stdio 서버 시험용 클라이언트")
    ap.add_argument("notes", type=Path)
    ap.add_argument("--legacy-only", action="store_true", help="서버를 2025-11-25만 아는 모드로 띄움")
    ap.add_argument("--query", default="회의")
    a = ap.parse_args(argv)
    c = StdioClient(server_cmd(a.notes, *(["--legacy-only"] if a.legacy_only else [])), echo=print)
    era, _ = c.connect()
    print(f"# 감지한 방식: {era}")
    c.call(era, "tools/list")
    r = c.call(era, "tools/call", {"name": "search_notes", "arguments": {"query": a.query, "limit": 3}})
    code, secs, killed = c.close()
    print(f"# 표준 입력을 닫음 → 서버 종료 코드 {code}, {secs:.2f}초{' (강제 종료)' if killed else ''}")
    for line in c.stderr:
        print(f"# 서버 stderr: {line}")
    if c.bad:
        print(f"# stdout에 MCP 메시지가 아닌 줄 {len(c.bad)}개: {c.bad[:3]}")
    ok = r is not None and "result" in r and not r["result"].get("isError") and not c.bad and code == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
