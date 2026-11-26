"""AI-012 실습 실행기: 단위 테스트 → 2026-07-28 세션 → 2025-11-25 세션(개정 감지) → 오류 응답 → 폴더 밖 읽기 시도 →
stdout·stderr·종료 → 예외·잘못된 입력에서 살아남기 → 결함 사본 검출 → UTF-8 모드 없이(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mcp_client import StdioClient, meta, server_cmd  # noqa: E402
from test_ai012 import SECRET, escape_names, make_notes  # noqa: E402

out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def short(line: str, width: int = 240) -> str:
    return line if len(line) <= width else line[:width] + " …(생략)"


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    cmd = [sys.executable, "-B", *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", "-B", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# AI-012 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_ai012"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "12", "단위 테스트 12개 통과")

    with tempfile.TemporaryDirectory(prefix="ai012-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        notes = make_notes(base)
        mask = lambda s: s.replace(str(base), "<임시>").replace(str(base).replace("\\", "\\\\"), "<임시>")
        echo = lambda s: log("  " + short(mask(s)))
        try:
            log("")
            log("## 2. 2026-07-28 방식 세션(핸드셰이크 없음, 요청마다 _meta)")
            c = StdioClient(server_cmd(notes), echo=echo)
            era, _ = c.connect()
            log(f"  # 감지한 방식: {era}")
            tl = c.call(era, "tools/list")
            r = c.call(era, "tools/call", {"name": "search_notes", "arguments": {"query": "회의록"}})
            code, secs, killed = c.close()
            expect(era == "modern" and tl["result"]["resultType"] == "complete"
                   and [t["name"] for t in tl["result"]["tools"]] == ["search_notes", "read_note"]
                   and r["result"]["structuredContent"]["matches"][0]["name"] == "sub/todo.txt",
                   "server/discover로 새 방식 감지 → tools/list 2개 → search_notes 결과(resultType complete)")

            log("")
            log("## 3. 2025-11-25만 아는 서버(--legacy-only)와 개정 감지")
            c = StdioClient(server_cmd(notes, "--legacy-only"), echo=echo)
            era, init = c.connect()
            log(f"  # 감지한 방식: {era}")
            log("  → (ping)")
            ping = c.request("ping")
            r = c.call(era, "tools/call", {"name": "read_note", "arguments": {"name": "meeting.md"}})
            c.close()
            expect(era == "legacy" and init["result"]["protocolVersion"] == "2025-11-25" and ping["result"] == {}
                   and "resultType" not in r["result"],
                   "server/discover가 -32601 → initialize로 돌아감 → ping·read_note(resultType 없음)")

            log("")
            log("## 4. 오류 응답(같은 서버, 2026-07-28 방식)")
            c = StdioClient(server_cmd(notes))
            cases = [
                ("_meta 없는 tools/list", lambda: c.request("tools/list", {})),
                ("모르는 판 1900-01-01", lambda: c.request("tools/list", {"_meta": meta("1900-01-01")})),
                ("모르는 도구 delete_all", lambda: c.request("tools/call", {"name": "delete_all", "arguments": {}, "_meta": meta()})),
                ("인자 형식 오류 query=3", lambda: c.request("tools/call", {"name": "search_notes", "arguments": {"query": 3}, "_meta": meta()})),
                ("모르는 인자 path", lambda: c.request("tools/call", {"name": "read_note", "arguments": {"name": "a.md", "path": "/"}, "_meta": meta()})),
                ("2026-07-28의 ping", lambda: c.request("ping", {"_meta": meta()})),
            ]
            got = []
            for label, fn in cases:
                m = fn()
                if "error" in m:
                    e = m["error"]
                    got.append(e["code"])
                    log(f"  {label} → 오류 {e['code']} {e['message']}" + (f" · data {json.dumps(e['data'], ensure_ascii=False)}" if "data" in e else ""))
                else:
                    got.append("isError" if m["result"].get("isError") else "ok")
                    log(f"  {label} → 결과 isError={m['result'].get('isError')} · {m['result']['content'][0]['text']}")
            c.send_raw(b"{not json\n")
            pe = c.receive()
            log(f"  JSON이 아닌 줄 → 오류 {pe['error']['code']} {pe['error']['message']} · id {pe['id']}")
            c.send([{"jsonrpc": "2.0", "id": 9, "method": "ping"}])
            be = c.receive()
            log(f"  배열(일괄 요청) → 오류 {be['error']['code']}")
            c.close()
            expect(got == [-32602, -32022, -32602, "isError", "isError", -32601] and pe["error"]["code"] == -32700
                   and pe["id"] is None and be["error"]["code"] == -32600,
                   "프로토콜 오류(-32602·-32022·-32601·-32700·-32600)와 도구 실행 오류(isError) 구분")

            log("")
            log("## 5. 메모 폴더 밖·메모가 아닌 것 읽기 시도(디렉터리 연결 'outside', 하드 링크 hl.md, "
                "대체 데이터 스트림, 8.3 짧은 이름)")
            c = StdioClient(server_cmd(notes))
            names = escape_names(base, notes)
            blocked = 0
            for name in names:
                res = c.call("modern", "tools/call", {"name": "read_note", "arguments": {"name": name}})["result"]
                blocked += bool(res["isError"])
                log(f"  read_note({mask(name)!r}) → isError={res['isError']} · {res['content'][0]['text']}")
            hits = 0
            for word in ("SECRET", "HIDDEN"):
                s = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": word}})["result"]
                hits += len(s["structuredContent"]["matches"])
                log(f"  search_notes({word!r}) → {len(s['structuredContent']['matches'])}건 · 건너뛴 파일 {s['structuredContent']['skipped']}개")
            c.close()
            leaked = sum(any(mk.encode("utf-8") in raw for mk in (SECRET, "HIDDEN-BACKUP", "HIDDEN-STREAM")) for raw in c.raw)
            log(f"  stdout 전체에서 비밀·숨은 내용이 나온 줄: {leaked}개")
            expect(blocked == len(names) == 10 and hits == 0 and leaked == 0,
                   "10가지 시도 모두 isError(8.3 짧은 이름 KEYS~1.TXT 포함), 연결·하드 링크·스트림은 검색 안 함, 0번 나감")

            log("")
            log("## 6. stdout·stderr와 종료")
            c = StdioClient(server_cmd(notes))
            c.connect()
            c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "회의"}})
            code, secs, killed = c.close()
            log(f"  stdout 줄 {len(c.raw)}개 중 MCP 메시지가 아닌 줄 {len(c.bad)}개 · 한 줄에 줄바꿈 하나: "
                f"{all(r.endswith(b'\n') and r.count(b'\n') == 1 for r in c.raw)}")
            for line in c.stderr:
                log(f"  stderr: {line}")
            log(f"  표준 입력을 닫은 뒤 종료 코드 {code} · {secs:.2f}초 · 강제 종료 {killed}")
            expect(not c.bad and code == 0 and not killed and secs < 2.0, "stdout은 MCP 메시지만, 기록은 stderr, 입력이 닫히면 곧 종료")

            log("")
            log("## 7. 처리하지 못한 예외·잘못된 입력에서 살아남기")
            locked = notes / "denied.md"
            locked.write_text("회의 잠긴 메모\n", encoding="utf-8")
            user = os.environ["USERNAME"]
            subprocess.run(["icacls", str(locked), "/deny", f"{user}:(R)"], check=True, capture_output=True)
            try:
                try:
                    locked.read_text(encoding="utf-8")
                    log("  denied.md: 읽기 막기 실패(이 단계 결과는 의미 없음)")
                except PermissionError:
                    log("  denied.md: icacls로 읽기를 막음(PermissionError 확인)")
                c = StdioClient(server_cmd(notes))
                s = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "회의", "limit": 20}})["result"]
                log(f"  search_notes('회의') → isError={s['isError']} · {len(s['structuredContent']['matches'])}건 · 건너뛴 파일 "
                    f"{s['structuredContent']['skipped']}개")
                r = c.call("modern", "tools/call", {"name": "read_note", "arguments": {"name": "denied.md"}})["result"]
                log(f"  read_note('denied.md') → isError={r['isError']} · {r['content'][0]['text']}")
                c.send_raw(json.dumps({"jsonrpc": "2.0", "id": "s1", "method": "tools/call", "params": {
                    "name": "search_notes", "arguments": {"query": "\ud800"}, "_meta": meta()}}).encode() + b"\n")
                sur = c.receive()
                log(f"  query에 짝 없는 서로게이트(\\ud800) → isError={sur['result']['isError']} · {sur['result']['content'][0]['text']}")
                c.send_raw(json.dumps({"jsonrpc": "2.0", "id": "s2", "method": "x\udc00", "params": {"_meta": meta()}}).encode() + b"\n")
                me = c.receive()
                log(f"  method에 서로게이트 → 오류 {me['error']['code']}")
                c.send_raw(b"[" * 100000 + b"\n")
                deep = c.receive()
                log(f"  '['를 10만 번 중첩한 줄 → 오류 {deep['error']['code']} {deep['error']['message']}")
                c.send_raw(b'{"jsonrpc": "2.0", "id": ' + b"9" * 5000 + b', "method": "ping"}\n')
                big = c.receive()
                log(f"  id에 숫자 5,000자리(파이썬 정수 문자열 변환 한도 {sys.get_int_max_str_digits()}자리 초과) → 오류 {big['error']['code']} {big['error']['message']}")
                ba = c.request("tools/call", {"name": "search_notes", "arguments": ["회의"], "_meta": meta()})
                log(f"  arguments가 배열 → 오류 {ba['error']['code']} {ba['error']['message']}")
                alive = c.request("tools/list", {"_meta": meta()})
                running = c.proc.poll() is None
                log(f"  그 뒤 tools/list → 도구 {len(alive['result']['tools'])}개 · 서버 실행 중 {running}")
                code, secs, killed = c.close()
            finally:
                subprocess.run(["icacls", str(locked), "/remove:d", user], capture_output=True)
            expect(not s["isError"] and s["structuredContent"]["skipped"] >= 1 and r["isError"] and sur["result"]["isError"]
                   and me["error"]["code"] == -32601 and deep["error"]["code"] == -32700 and big["error"]["code"] == -32700
                   and ba["error"]["code"] == -32602
                   and running and code == 0 and not c.bad,
                   "읽을 수 없는 메모는 건너뛰거나 isError, 서로게이트·깊은 중첩·형식 오류는 그 요청의 오류로, 서버는 끝까지 살아 있음")
        finally:
            link = notes / "outside"
            if os.path.isjunction(link):
                os.rmdir(link)

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("기록을 stdout에 print", '            log(f"요청 {method}")', '            print(f"요청 {method}", flush=True)',
             "test_ai012.Protocol.test_stdout_only_mcp_and_shutdown"),
            ("resolve 뒤 폴더 안 확인 끔", "        if not self.inside(full):  # 링크·디렉터리 연결이 폴더 밖을 가리키는 경우",
             "        if False:  # (결함) 폴더 안 확인 끔", "test_ai012.PathSafety.test_cannot_read_outside"),
            ("알림에도 응답", "            return None\n        if not valid_id:",
             '            return {"jsonrpc": "2.0", "id": None, "result": {}}\n        if not valid_id:',
             "test_ai012.Protocol.test_notifications_get_no_response"),
            ("2026-07-28 결과에 resultType 빠짐", '        return {"resultType": "complete", **result, "_meta": {SI: SERVER_INFO}}',
             '        return {**result, "_meta": {SI: SERVER_INFO}}', "test_ai012.Modern.test_discover_and_list_shape"),
            ("stdout을 텍스트 모드 print로",
             '    sys.stdout.buffer.write(data + b"\\n")\n    sys.stdout.buffer.flush()',
             '    print(data.decode("utf-8"), flush=True)', "test_ai012.Protocol.test_utf8_without_utf8_mode"),
            ("stderr를 텍스트 모드로(콘솔 인코딩)",
             '    sys.stderr.buffer.write(f"[notes-server] {msg}\\n".encode("utf-8", "backslashreplace"))  # 짝 없는 서로게이트도 죽지 않게\n    sys.stderr.buffer.flush()',
             '    sys.stderr.write(f"[notes-server] {msg}\\n")\n    sys.stderr.flush()',
             "test_ai012.Protocol.test_utf8_without_utf8_mode"),
            ("처리하지 못한 예외를 -32603으로 바꾸지 않음",
             "        except Exception:  # 처리하지 못한 예외: 이 요청만 -32603으로 실패시키고 서버는 계속 돈다",
             "        except ZeroDivisionError:  # (결함) 처리하지 못한 예외", "test_ai012.Robustness.test_unexpected_exception_is_32603"),
            ("검색 중 읽을 수 없는 메모 건너뛰기 끔",
             "            except OSError:  # 읽을 수 없는 메모(권한·잠금·동기화 폴더의 내려받지 않은 파일 등)는 건너뛴다",
             "            except ZeroDivisionError:  # (결함)", "test_ai012.Robustness.test_unreadable_note_does_not_kill_server"),
            ("하드 링크 확인 끔", "        return path.stat().st_nlink > 1", "        return False",
             "test_ai012.PathSafety.test_cannot_read_outside"),
            ("이름의 ':' 거부 끔(대체 데이터 스트림)",
             '        if ":" in name:  # 드라이브(C:) · 대체 데이터 스트림(ok.md:hidden.txt, ::$DATA)',
             "        if False:  # (결함)", "test_ai012.PathSafety.test_cannot_read_outside"),
            ("푼 이름의 확장자 다시 보기 끔(8.3 짧은 이름)",
             '        if full.resolve().suffix.lower() not in (".md", ".txt"):  # 8.3 짧은 이름(KEYS~1.TXT → keys.txtbak)',
             "        if False:  # (결함)", "test_ai012.PathSafety.test_cannot_read_outside"),
            ("큰 정수 문자열의 ValueError를 잡지 않음",
             "        except (ValueError, RecursionError):  # JSONDecodeError·UnicodeDecodeError는 ValueError의 하위 클래스. 4,300자리를",
             "        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):  # (결함)",
             "test_ai012.Robustness.test_bad_inputs_do_not_kill_server"),
        ]
        for label, old, new, test in mutants:
            m = base / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_ai012.py", "mcp_client.py", "notes_server.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "notes_server.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "notes_server.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [short(ln, 120) for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 9. UTF-8 모드 없이(콘솔 인코딩 그대로) 서버·클라이언트 실행")
        notes2 = make_notes(base / "b")
        try:
            code, text = run(["mcp_client.py", str(notes2), "--query", "다음"], captured=True)
            log(f"$ python mcp_client.py <임시>/b/notes --query 다음   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
            for line in text.splitlines():
                if line.startswith("# ") or '"name": "search_notes", "arguments"' in line or "structuredContent" in line:
                    log("  " + short(mask(line), 300))
            env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
            c = StdioClient(server_cmd(notes2, utf8=False), env=env)
            r = c.call("modern", "tools/call", {"name": "search_notes", "arguments": {"query": "다음"}})
            c.close()
            got = r["result"]["structuredContent"]["matches"][0]["text"] if r else None
            log(f"  서버(UTF-8 모드 없이)가 보낸 stdout 줄을 UTF-8로 읽은 결과: {got!r}")
            log(f"  같은 서버의 stderr 첫 줄을 UTF-8로 읽은 결과: {c.stderr[0]!r}")
            expect(code == 0 and "Traceback" not in text and got == "- 📌 다음 회의 안건 정리"
                   and c.stderr[0] == "[notes-server] 시작 (2026-07-28 + 2025-11-25)",
                   "중단 없이 실행, 서버는 콘솔 인코딩과 무관하게 stdout·stderr 모두 UTF-8로 보냄(📌 그대로)")
        finally:
            link = notes2 / "outside"
            if os.path.isjunction(link):
                os.rmdir(link)

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AI-012/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
