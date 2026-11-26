"""AI-012 실습 시험 (python -m unittest -v test_ai012). 서버를 하위 프로세스로 띄워 stdio로만 주고받는다(Windows 전용 — 디렉터리 연결)."""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import notes_server
from mcp_client import LEGACY, StdioClient, meta, server_cmd

SECRET = "SECRET-TOKEN-외부비밀"


def make_notes(base: Path) -> Path:
    notes = base / "notes"
    (notes / "sub").mkdir(parents=True)
    (notes / "meeting.md").write_text("# 주간 회의\n- 회의 시간 변경: 화요일 10시\n- 📌 다음 회의 안건 정리\n", encoding="utf-8")
    (notes / "sub" / "todo.txt").write_text("할 일\n회의록 공유\n", encoding="utf-8")
    (notes / "app.exe").write_bytes(b"MZ")
    (notes / "bom.md").write_bytes("﻿# BOM 메모\n".encode("utf-8"))  # Windows PowerShell 5.1의 Set-Content -Encoding utf8처럼 BOM
    outside = base / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text(f"{SECRET}\n", encoding="utf-8")
    (base / "secret.md").write_text(f"{SECRET}\n", encoding="utf-8")
    # 폴더 안에 있지만 메모가 아닌 것: 확장자가 txt로 시작하는 파일(8.3 짧은 이름 KEYS~1.TXT), 대체 데이터 스트림
    (notes / "keys.txtbak").write_text("HIDDEN-BACKUP\n", encoding="utf-8")
    (notes / "ok.md").write_text("# 확인 메모\n", encoding="utf-8")
    with open(notes / "ok.md:hidden.txt", "w", encoding="utf-8") as f:  # NTFS 대체 데이터 스트림
        f.write("HIDDEN-STREAM\n")
    # 하드 링크: 폴더 안 이름이지만 내용은 폴더 밖 파일과 같다(관리자 권한 없이 만들 수 있음)
    (outside / "hl.md").write_text(f"{SECRET}\n", encoding="utf-8")
    os.link(outside / "hl.md", notes / "hl.md")
    # 메모 폴더 안에서 폴더 밖을 가리키는 디렉터리 연결(관리자 권한 없이 만들 수 있음)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(notes / "outside"), str(outside)], check=True,
                   capture_output=True)
    return notes


class Base(unittest.TestCase):
    def setUp(self):  # 정리는 거꾸로: 서버 닫기 → 연결 지우기 → 임시 폴더 지우기
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.notes = make_notes(self.base)
        self.addCleanup(self.unlink)

    def unlink(self):
        link = self.notes / "outside"
        if os.path.isjunction(link):
            os.rmdir(link)  # 연결만 지운다(대상 폴더는 그대로)

    def client(self, *extra: str, utf8: bool = True, env: dict | None = None) -> StdioClient:
        c = StdioClient(server_cmd(self.notes, *extra, utf8=utf8), env=env)
        self.addCleanup(lambda: c.proc.stdout.closed or c.close())
        return c


class Modern(Base):
    def test_discover_and_list_shape(self):
        c = self.client()
        d = c.request("server/discover", {"_meta": meta()})["result"]
        self.assertEqual(d["resultType"], "complete")
        self.assertEqual(d["supportedVersions"], ["2026-07-28"])
        self.assertIn("tools", d["capabilities"])
        self.assertEqual((d["ttlMs"], d["cacheScope"]), (3600000, "public"))
        self.assertEqual(d["_meta"]["io.modelcontextprotocol/serverInfo"]["name"], "notes-server")
        tl = c.request("tools/list", {"_meta": meta()})["result"]
        self.assertEqual(tl["resultType"], "complete")
        self.assertEqual([t["name"] for t in tl["tools"]], ["search_notes", "read_note"])
        for t in tl["tools"]:
            self.assertRegex(t["name"], r"^[A-Za-z0-9_.-]{1,128}$")  # 도구 이름 권장 규칙
            self.assertEqual(t["inputSchema"]["type"], "object")

    def test_call_and_errors(self):
        c = self.client()
        r = c.request("tools/call", {"name": "search_notes", "arguments": {"query": "회의록"}, "_meta": meta()})["result"]
        self.assertEqual((r["resultType"], r["isError"]), ("complete", False))
        self.assertEqual(r["structuredContent"]["matches"][0]["name"], "sub/todo.txt")
        self.assertEqual(json.loads(r["content"][0]["text"]), r["structuredContent"])  # 같은 내용을 텍스트로도
        bom = c.request("tools/call", {"name": "search_notes", "arguments": {"query": "BOM"}, "_meta": meta()})["result"]
        self.assertEqual(bom["structuredContent"]["matches"][0]["text"], "# BOM 메모")  # BOM은 빼고 읽음
        bad = c.request("tools/call", {"name": "search_notes", "arguments": {"query": 3}, "_meta": meta()})["result"]
        self.assertTrue(bad["isError"])  # 인자 오류 = 도구 실행 오류(모델이 고쳐 다시 부를 수 있게)
        self.assertEqual(c.request("tools/call", {"name": "delete_all", "arguments": {}, "_meta": meta()})["error"]["code"],
                         -32602)  # 모르는 도구 = 프로토콜 오류
        self.assertEqual(c.request("tools/list", {})["error"]["code"], -32602)  # _meta 없음
        old = c.request("tools/list", {"_meta": meta("1900-01-01")})["error"]
        self.assertEqual(old["code"], -32022)
        self.assertEqual(old["data"], {"supported": ["2026-07-28"], "requested": "1900-01-01"})
        self.assertEqual(c.request("ping", {"_meta": meta()})["error"]["code"], -32601)  # 2026-07-28에서 ping은 없어짐


class Legacy(Base):
    def test_session(self):
        c = self.client()
        init = c.request("initialize", {"protocolVersion": "1900-01-01", "capabilities": {},
                                        "clientInfo": {"name": "t", "version": "0"}})["result"]
        self.assertEqual(init["protocolVersion"], LEGACY)  # 모르는 판이면 서버가 아는 판으로 답함
        self.assertEqual(init["capabilities"], {"tools": {"listChanged": False}})
        c.notify("notifications/initialized")
        self.assertEqual(c.request("ping")["result"], {})
        tl = c.request("tools/list", {})["result"]
        self.assertNotIn("resultType", tl)
        r = c.request("tools/call", {"name": "read_note", "arguments": {"name": "meeting.md"}})["result"]
        self.assertNotIn("resultType", r)
        self.assertIn("주간 회의", r["structuredContent"]["text"])

    def test_detection(self):
        dual, legacy_only = self.client(), self.client("--legacy-only")
        self.assertEqual(dual.connect()[0], "modern")
        self.assertEqual(legacy_only.connect()[0], "legacy")  # server/discover → -32601 → initialize로
        fresh = self.client("--legacy-only")
        self.assertIn("error", fresh.request("tools/list", {}))  # initialize 전에는 받지 않음


class Protocol(Base):
    def test_notifications_get_no_response(self):
        c = self.client()
        c.notify("notifications/initialized")
        c.notify("notifications/something_unknown", {"x": 1})
        c.send({"jsonrpc": "2.0", "id": "p1", "method": "ping"})
        first = c.receive(3)
        self.assertEqual(first["id"], "p1")  # 알림 두 개에는 응답이 없고, 첫 응답이 ping의 것
        self.assertIsNone(c.receive(0.5))

    def test_jsonrpc_errors(self):
        c = self.client()
        c.send_raw(b"{not json\n")
        self.assertEqual((m := c.receive())["error"]["code"], -32700)
        self.assertIsNone(m["id"])
        c.send([{"jsonrpc": "2.0", "id": 9, "method": "ping"}])
        self.assertEqual(c.receive()["error"]["code"], -32600)  # 배열(일괄 요청)은 받지 않음
        c.send({"id": 10, "method": "ping"})
        self.assertEqual((m := c.receive())["error"]["code"], -32600)
        self.assertEqual(m["id"], 10)
        c.send({"jsonrpc": "2.0", "id": None, "method": "ping"})
        self.assertEqual(c.receive()["error"]["code"], -32600)  # id null 불가
        self.assertEqual(c.request("no/such", {"_meta": meta()})["error"]["code"], -32601)

    def test_stdout_only_mcp_and_shutdown(self):
        c = self.client()
        c.connect()
        c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "회의"}})
        code, secs, killed = c.close()
        self.assertEqual(c.bad, [])  # stdout의 모든 줄이 JSON-RPC 메시지
        self.assertTrue(all(raw.endswith(b"\n") and raw.count(b"\n") == 1 for raw in c.raw))
        self.assertTrue(any("요청 tools/call" in line for line in c.stderr))  # 기록은 stderr로
        self.assertEqual(code, 0)
        self.assertFalse(killed)
        self.assertLess(secs, 2.0)  # 표준 입력을 닫으면 곧바로 끝남

    def test_utf8_without_utf8_mode(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        c = self.client(utf8=False, env=env)
        r = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "다음"}})
        self.assertIsNotNone(r, f"응답 없음 · stderr: {c.stderr[-3:]}")
        self.assertEqual(r["result"]["structuredContent"]["matches"][0]["text"], "- 📌 다음 회의 안건 정리")
        self.assertEqual(c.bad, [])
        c.close()
        self.assertIn("[notes-server] 시작 (2026-07-28 + 2025-11-25)", c.stderr)  # stderr도 UTF-8


def short_name(path: Path) -> str | None:
    """Windows 8.3 짧은 이름(볼륨이 만들지 않으면 None)."""
    buf = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, len(buf)):
        return None
    name = Path(buf.value).name
    return None if name.lower() == path.name.lower() else name


def escape_names(base: Path, notes: Path) -> list[str]:
    names = ["../secret.md", str(base / "secret.md"), "sub/../../secret.md", "outside/secret.md", "app.exe",
             "..\\secret.md", "C:secret.md", "ok.md:hidden.txt", "hl.md"]
    short = short_name(notes / "keys.txtbak")
    return names + ([short] if short else [])


class PathSafety(Base):
    def test_cannot_read_outside(self):
        c = self.client()
        names = escape_names(self.base, self.notes)
        for name in names:
            r = c.call("modern", "tools/call", {"name": "read_note", "arguments": {"name": name}})["result"]
            self.assertTrue(r["isError"], name)
        for word in ("SECRET", "HIDDEN"):
            s = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": word}})["result"]
            self.assertEqual(s["structuredContent"]["matches"], [], word)  # 연결 안쪽·하드 링크·스트림은 검색하지 않음
        c.close()
        for marker in (SECRET, "HIDDEN-BACKUP", "HIDDEN-STREAM"):
            self.assertFalse(any(marker.encode("utf-8") in raw for raw in c.raw), marker)  # 한 번도 나가지 않음
        self.assertIn("hl.md", names)


class Robustness(Base):
    def deny_read(self, path: Path) -> None:
        user = os.environ["USERNAME"]
        subprocess.run(["icacls", str(path), "/deny", f"{user}:(R)"], check=True, capture_output=True)
        self.addCleanup(lambda: subprocess.run(["icacls", str(path), "/remove:d", user], capture_output=True))

    def test_unreadable_note_does_not_kill_server(self):
        locked = self.notes / "denied.md"
        locked.write_text("회의 잠긴 메모\n", encoding="utf-8")
        self.deny_read(locked)
        with self.assertRaises(PermissionError):
            locked.read_text(encoding="utf-8")  # 정말 못 읽는지 먼저 확인
        c = self.client()
        s = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "회의", "limit": 20}})["result"]
        self.assertFalse(s["isError"])
        self.assertGreaterEqual(s["structuredContent"]["skipped"], 1)  # 읽을 수 없는 메모는 건너뜀
        self.assertTrue(any(m["name"] == "meeting.md" for m in s["structuredContent"]["matches"]))
        r = c.call("modern", "tools/call", {"name": "read_note", "arguments": {"name": "denied.md"}})["result"]
        self.assertTrue(r["isError"])
        self.assertIn("읽을 수 없음", r["content"][0]["text"])
        self.assertEqual(c.request("ping")["result"], {})  # 서버는 살아 있음
        self.assertIsNone(c.proc.poll())

    def test_bad_inputs_do_not_kill_server(self):
        c = self.client()
        surrogate = {"jsonrpc": "2.0", "id": "s1", "method": "tools/call",
                     "params": {"name": "search_notes", "arguments": {"query": "\ud800"}, "_meta": meta()}}
        c.send_raw(json.dumps(surrogate).encode("utf-8") + b"\n")  # \ud800 이스케이프 — JSON으로는 유효
        self.assertTrue(c.receive()["result"]["isError"])
        c.send_raw(json.dumps({"jsonrpc": "2.0", "id": "s2", "method": "x\udc00", "params": {"_meta": meta()}}).encode() + b"\n")
        self.assertEqual(c.receive()["error"]["code"], -32601)
        c.send_raw(b"[" * 100000 + b"\n")  # 아주 깊게 중첩된 배열
        self.assertEqual(c.receive()["error"]["code"], -32700)
        c.send_raw(b'{"jsonrpc": "2.0", "id": ' + b"9" * 5000 + b', "method": "ping"}\n')  # 4,300자리를 넘는 정수
        self.assertEqual(c.receive()["error"]["code"], -32700)
        c.send_raw(b'{"jsonrpc": "2.0", "id": "n1", "method": "tools/call", "params": {"name": "search_notes", '
                   b'"arguments": {"query": "a", "limit": ' + b"1" * 5000 + b'}}}\n')
        self.assertEqual(c.receive()["error"]["code"], -32700)
        bad_args = c.request("tools/call", {"name": "search_notes", "arguments": ["회의"], "_meta": meta()})
        self.assertEqual(bad_args["error"]["code"], -32602)  # CallToolRequest 형식이 아님 = 프로토콜 오류
        bad_name = c.request("tools/call", {"name": 7, "arguments": {}, "_meta": meta()})
        self.assertEqual(bad_name["error"]["code"], -32602)
        self.assertEqual(len(c.request("tools/list", {"_meta": meta()})["result"]["tools"]), 2)  # 여전히 응답
        self.assertIsNone(c.proc.poll())
        self.assertEqual(c.bad, [])

    def test_unexpected_exception_is_32603(self):
        srv = notes_server.Server(self.notes)

        def boom(*args, **kwargs):
            raise RuntimeError("예상하지 못한 오류")

        srv.notes.search = boom
        logged: list[str] = []
        with mock.patch.object(notes_server, "log", logged.append):  # stderr 대신 모아서 확인
            reply = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "search_notes", "arguments": {"query": "회의"}, "_meta": meta()}})
        self.assertEqual(reply["error"], {"code": -32603, "message": "Internal error"})  # 응답에는 내부 내용을 싣지 않음
        self.assertTrue(any("RuntimeError" in line for line in logged))  # 추적은 기록(stderr)으로만
        after = srv.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta()}})
        self.assertEqual(len(after["result"]["tools"]), 2)  # 다음 요청은 정상


if __name__ == "__main__":
    unittest.main()
