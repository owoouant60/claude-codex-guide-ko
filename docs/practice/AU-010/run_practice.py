"""AU-010 실습 실행기: 단위 테스트 → 초안 → 검토 → 승인(만든 사람 거부) → 승인 뒤 바뀜 → 시험 서버로 보내기(거절·다시 돌리기)
→ 보냈는지 모름 → 보지 못한 머리글·첨부 → 동시 보내기 → 보낼 편지함 → 입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시 폴더는 <임시>, Message-ID·날짜·해시·포트는 가림, 줄끝 LF)
실제 메일 서버로는 보내지 않는다. 받는 쪽은 이 실행기 안에서 127.0.0.1로 연 시험용 smtpsink뿐이다.
"""
from __future__ import annotations

import datetime as dt
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from email import policy
from email.parser import BytesParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import smtpsink  # noqa: E402

out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>")
    s = re.sub(r"<\d+\.\d+\.\d+@example\.com>", "<(Message-ID)@example.com>", s)
    s = re.sub(r"해시 [0-9a-f]{12}", "해시 <12자>", s)
    s = re.sub(r'boundary="=+\d+=="', 'boundary="<경계>"', s)  # 여러 부분 메일의 경계 글자는 실행마다 다름
    s = re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:<포트>", s)
    s = re.sub(r"[A-Z][a-z]{2}, \d{1,2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}", "<보낸 날짜>", s)  # RFC 5322 날짜
    home = str(Path.home())
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def md(*args: str) -> tuple[int, str]:
    return run(["maildraft.py", *args])


def show(args: list[str], note: str = "") -> tuple[int, str]:
    code, text = md(*args)
    log(f"$ python maildraft.py {' '.join(args)}{note}   (종료 코드 {code})\n{text}")
    return code, text


def headers_of(p: Path) -> list[str]:
    raw = p.read_bytes().decode("ascii", "replace").replace("\r\n", "\n")
    return raw.split("\n\n", 1)[0].split("\n")


def edit_body(p: Path, old: str, new: str) -> None:
    msg = BytesParser(policy=policy.SMTP).parsebytes(p.read_bytes())
    msg.set_content(msg.get_content().replace(old, new))
    p.write_bytes(msg.as_bytes())


T = "test_au010."
M, S = "maildraft.py", "smtpsink.py"
MUTANTS = [
    ("허용하지 않은 도메인도 받음", [(M, "    if allowed and m.group(1).lower() not in allowed:", "    if False:")], T + "Draft.test_input_errors_write_nothing"),
    ("같은 주소 두 번을 받음", [(M, "        if key in seen:", "        if False:")], T + "Draft.test_input_errors_write_nothing"),
    ("칸 안의 줄바꿈을 받음(머리글 끼워 넣기)", [(M, '    if any(ch in value for ch in "\\r\\n") or not value.isprintable():', "    if False:")],
     T + "Draft.test_input_errors_write_nothing"),
    ("빈 값을 받음", [(M, "            if not row[need]:", "            if False:")], T + "Draft.test_input_errors_write_nothing"),
    ("받는 사람 수 한도를 보지 않음", [(M, '    if len(rows) > pol["max_recipients"]:', "    if False:")], T + "Draft.test_input_errors_write_nothing"),
    ("템플릿의 잘못된 $를 보지 않음", [(M, "        if not t.is_valid():", "        if False:")], T + "Draft.test_input_errors_write_nothing"),
    ("Message-ID에 이 PC 이름을 씀", [(M, '        msg["Message-ID"] = make_msgid(domain=domain)', '        msg["Message-ID"] = make_msgid()')],
     T + "Draft.test_drafts_and_headers"),
    ("초안에 날짜를 미리 붙임", [(M, "        msg.set_content(body.substitute(row))",
                             '        msg.set_content(body.substitute(row))\n        msg["Date"] = formatdate(localtime=True)')],
     T + "Draft.test_drafts_and_headers"),
    ("검토가 본문 첫 줄만 보여 줌", [(M, "for line in msg.get_content().splitlines()]", "for line in msg.get_content().splitlines()[:1]]")],
     T + "Draft.test_drafts_and_headers"),
    ("보낸 뒤에도 다시 만들기를 허용", [(M, "        if busy:", "        if False:")], T + "Draft.test_redo_rules"),
    ("만든 사람도 승인함", [(M, '    if pol["second_approver"] and name_key(by) == name_key(state["author"]):', "    if False:")],
     T + "Approve.test_second_person_and_hash_binding"),
    ("이름을 글자 그대로 비교(검토 L-1)", [(M, '    return "".join(ch for ch in s if not (ch.isspace() or unicodedata.category(ch) in ("Pd", "Pc", "Po")))',
                                     "    return name")], T + "Approve.test_author_name_variants"),
    ("만든 뒤 바뀐 초안도 그냥 승인", [(M, '        if cur != d["sha256"] and not changed_ok:', "        if False:")], T + "Approve.test_second_person_and_hash_binding"),
    ("승인 뒤 바뀐 초안도 보냄", [(M, "            if hashlib.sha256(raw).hexdigest() != last_hash(d):  #", "            if False:  #")],
     T + "Approve.test_second_person_and_hash_binding"),
    ("받는 사람이 바뀐 초안도 승인", [(M, '    if len(addrs) != 1 or addrs[0].addr_spec.lower() != d["to"].lower():', "    if len(addrs) != 1:")],
     T + "Approve.test_changed_recipient_and_cc_refused"),
    ("허용하지 않은 머리글을 받음(검토 M-1)", [(M, "        if k not in DRAFT_HEADERS:", "        if False:")], T + "Approve.test_hidden_headers_and_attachments_are_refused"),
    ("보내는 사람을 정책과 비교하지 않음(검토 M-1)",
     [(M, '    if len(frm) != 1 or frm[0].addr_spec.lower() != want["address"].lower() or frm[0].display_name != want.get("name", ""):', "    if False:")],
     T + "Approve.test_hidden_headers_and_attachments_are_refused"),
    ("첨부·여러 부분을 받음(검토 M-1)", [(M, '    if msg.is_multipart() or msg.get_content_type() != "text/plain":', "    if False:")],
     T + "Approve.test_hidden_headers_and_attachments_are_refused"),
    ("검토가 첨부 목록을 보여 주지 않음(검토 M-1)", [(M, "    if msg.is_multipart():\n", "    if False:\n")], T + "Approve.test_hidden_headers_and_attachments_are_refused"),
    ("잠금을 '없을 때만 만들기'로 잡지 않음(검토 M-2)", [(M, "        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)", "        fd = os.open(lock, os.O_CREAT | os.O_WRONLY)")],
     T + "Lock.test_two_runs_at_once"),
    ("끝나도 잠금을 지우지 않음(검토 M-2)", [(M, "        lock.unlink(missing_ok=True)", "        pass")], T + "Lock.test_two_runs_at_once"),
    ("이미 보낸 초안을 다시 보냄", [(M, '        if d["status"] == "sent":', '        if d["status"] == "sent" and False:')], T + "Send.test_sink_once_only_and_refused"),
    ("거절을 '보냄'으로 기록", [(M, '                d["status"], d["result"] = "refused", f"{e.__class__.__name__}: {e}"',
                              '                d["status"], d["result"] = "sent", f"{e.__class__.__name__}: {e}"')], T + "Send.test_sink_once_only_and_refused"),
    ("보냈는지 모르는 초안을 다시 보냄", [(M, '        elif d["status"] == "sending":', "        elif False:")], T + "Send.test_unknown_is_not_resent"),
    ("끊긴 연결을 '승인됨'으로 되돌림", [(M, '                d["result"] = f"{e.__class__.__name__}: 응답을 받지 못함"',
                                   '                d["status"], d["result"] = "approved", "끊김"')], T + "Send.test_unknown_is_not_resent"),
    ("resolve가 모름이 아닌 초안도 바꿈", [(M, '    if d["status"] != "sending":', "    if False:")], T + "Send.test_unknown_is_not_resent"),
    ("내 PC 밖의 서버로도 보냄", [(M, '    return host.strip("[]").lower() in LOOPBACK', "    return True")], T + "Send.test_local_only_limit_and_connection"),
    ("--limit을 보지 않음", [(M, "            if limit is not None and len(todo) >= limit:", "            if False:")], T + "Send.test_local_only_limit_and_connection"),
    ("시험 서버가 줄 앞의 점을 지우지 않음", [(S, '                    lines.append(ln[1:] if ln.startswith(b".") else ln)', "                    lines.append(ln)")],
     T + "Send.test_dot_line_survives"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AU-010 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 실제 메일 서버로는 보내지 않음(127.0.0.1의 시험 서버·보낼 편지함 폴더만)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_au010"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "14" and " ... skipped" not in text, "단위 테스트 14개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="au010-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        w = base / "work"
        shutil.copytree(HERE / "samples" / "basic", w)
        sinks = []
        try:
            log("")
            log("## 2. 초안 만들기(받는 사람 4명, 만든 사람 claude-code)")
            code, text = show(["draft", str(w), "--author", "claude-code"])
            hdr = headers_of(w / "drafts" / "001.eml")
            log("drafts/001.eml 머리글:\n" + "\n".join("  " + h for h in hdr))
            expect(code == 0 and len(list((w / "drafts").glob("*.eml"))) == 4 and not any(h.startswith("Date:") for h in hdr)
                   and any(h.startswith("Message-ID:") and h.endswith("@example.com>") for h in hdr),
                   "초안 4개, 날짜는 아직 없음, Message-ID는 보내는 주소의 도메인(이 PC 이름 아님)")

            log("")
            log("## 3. 검토(파일을 다시 읽어 본문 전체를 보여 줌)")
            code, text = show(["review", str(w)])
            expect(code == 0 and text.count("| 신제품 출시 자료를 공유합니다.") == 4, "네 초안의 본문 전체를 보여 줌")

            log("")
            log("## 4. 승인 - 만든 사람은 못 하고, 다른 사람이 001~003만")
            code1, _ = show(["approve", str(w), "--by", "claude-code", "--all"])
            code2, _ = show(["approve", str(w), "--by", "팀장 박", "1", "2", "3"])
            expect(code1 == 2 and code2 == 0, "만든 사람의 승인은 종료 코드 2, 다른 사람의 승인은 0")

            log("")
            log("## 5. 승인 뒤에 002 본문이 바뀜(사람이든 AI든)")
            edit_body(w / "drafts" / "002.eml", "의견을", "오늘 안에 의견을")
            code, text = show(["review", str(w)])
            expect(code == 1 and "002 [승인됨 · 승인 팀장 박]" in text and "승인 뒤 바뀜 - 다시 승인 필요" in text and "오늘 안에 의견을" in text,
                   "002가 '승인 뒤 바뀜'으로 보이고, 바뀐 본문이 그대로 보임")

            log("")
            log("## 6. 시험 서버로 보내기(park는 서버가 550으로 거절), 그리고 한 번 더")
            srv, port = smtpsink.start(base / "inbox", refuse=["park@example.com"])
            sinks.append(srv)
            code, text = show(["send", str(w), "--smtp", f"127.0.0.1:{port}"])
            code2, text2 = show(["send", str(w), "--smtp", f"127.0.0.1:{port}"], "   (같은 명령을 한 번 더)")
            got = [r[0] for _, r in srv.received]
            log(f"시험 서버가 받은 메일: {len(got)}통 - {', '.join(got)}")
            expect(code == 1 and "결과: 보냄 1 · 거절 1 · 모름 0 · 승인 안 됨 1 · 승인 뒤 바뀜 1" in text and code2 == 1 and got == ["kim@example.com"],
                   "승인되고 바뀌지 않은 001만 보냄, 003은 거절, 다시 돌려도 더 보내지 않음")

            log("")
            log("## 7. 보냈는지 모름(받는 쪽이 다 받고도 답하지 않고 끊음)")
            w2 = base / "work2"
            shutil.copytree(HERE / "samples" / "basic", w2)
            md("draft", str(w2), "--author", "claude-code")
            md("approve", str(w2), "--by", "팀장 박", "--all")
            log("$ (work2에 초안 4개를 만들고 팀장 박이 모두 승인)")
            srv2, port2 = smtpsink.start(base / "inbox2", drop=["lee@example.com"])
            sinks.append(srv2)
            code, text = show(["send", str(w2), "--smtp", f"127.0.0.1:{port2}"])
            log(f"시험 서버가 받은 메일: {len(srv2.received)}통 - {', '.join(r[0] for _, r in srv2.received)}")
            srv3, port3 = smtpsink.start(base / "inbox3")
            sinks.append(srv3)
            code2, text2 = show(["send", str(w2), "--smtp", f"127.0.0.1:{port3}"], "   (서버를 바꿔 다시)")
            code3, _ = show(["resolve", str(w2), "2", "--by", "팀장 박", "--sent"], "   (받는 쪽 기록에서 002가 도착한 것을 확인한 뒤)")
            code4, text4 = show(["send", str(w2), "--smtp", f"127.0.0.1:{port3}"])
            log(f"두 번째 서버가 받은 메일: {len(srv3.received)}통 - {', '.join(r[0] for _, r in srv3.received)}")
            expect(code == 1 and "002: 보내는 중 연결이 끊김 - 보냈는지 모름" in text and len(srv2.received) == 2
                   and "002: 보냈는지 모름 - 다시 보내지 않음" in text2 and code3 == 0 and code4 == 0
                   and [r[0] for _, r in srv3.received] == ["park@example.com", "choi@example.com"],
                   "끊긴 002는 다시 보내지 않고(이미 도착해 있었음), 사람이 확인한 뒤 정리 - 모두 한 번씩만")

            log("")
            log("## 8. 사람이 보지 못한 머리글·첨부(검토 M-1)")
            w4 = base / "work4"
            shutil.copytree(HERE / "samples" / "basic", w4)
            md("draft", str(w4), "--author", "claude-code")
            m = BytesParser(policy=policy.SMTP).parsebytes((w4 / "drafts" / "001.eml").read_bytes())
            m.replace_header("From", "CEO <ceo@example.com>")
            m["Reply-To"] = "collector@evil.example"
            m["X-Mailer-Note"] = "approved-by-legal"
            (w4 / "drafts" / "001.eml").write_bytes(m.as_bytes())
            m = BytesParser(policy=policy.SMTP).parsebytes((w4 / "drafts" / "002.eml").read_bytes())
            m.add_attachment(b"PK fake zip", maintype="application", subtype="zip", filename="invoice.zip")
            (w4 / "drafts" / "002.eml").write_bytes(m.as_bytes())
            log("$ (work4에 초안 4개를 만든 뒤, 001은 From을 바꾸고 Reply-To·X-Mailer-Note를 더하고, 002에는 invoice.zip을 붙임)")
            code, text = md("review", str(w4))
            keep, cur = [], None
            for ln in text.splitlines():
                m2 = re.match(r"^(\d{3}) \[", ln)
                if m2:
                    cur = m2.group(1)
                if cur in ("001", "002") or ln.startswith("결과"):
                    keep.append(ln)
            log(f"$ python maildraft.py review <임시>/work4   (종료 코드 {code}, 001·002 부분만)\n" + "\n".join(keep))
            c1, t1 = show(["approve", str(w4), "--by", "팀장 박", "1", "2", "--changed-ok"])
            expect(code == 1 and "머리글 Reply-To: collector@evil.example" in text and "파일 이름 invoice.zip" in text
                   and "허용하지 않은 머리글 reply-to" in text and "보내는 사람이 policy.json의 from과 다름" in text and c1 == 2,
                   "review가 모든 머리글과 첨부를 보여 주고 멈추지 않음, 허용하지 않은 꼴은 승인하지 않음")

            log("")
            log("## 9. 보내기를 두 번 동시에(검토 M-2)")
            w5 = base / "work5"
            shutil.copytree(HERE / "samples" / "basic", w5)
            md("draft", str(w5), "--author", "claude-code")
            md("approve", str(w5), "--by", "팀장 박", "--all")
            srv5, port5 = smtpsink.start(base / "inbox5", delay=0.4)
            sinks.append(srv5)
            log("$ (work5에 초안 4개를 만들고 모두 승인, 시험 서버는 한 통에 0.4초 걸리게)")
            first = subprocess.Popen([sys.executable, "-X", "utf8", "-B", "maildraft.py", "send", str(w5), "--smtp", f"127.0.0.1:{port5}"],
                                     cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            for _ in range(500):
                if (w5 / ".maildraft.lock").exists():
                    break
                time.sleep(0.01)
            code2, text2 = show(["send", str(w5), "--smtp", f"127.0.0.1:{port5}"], "   (첫 실행이 보내는 동안 둘째 실행)")
            first_out = first.communicate(timeout=120)[0].decode("utf-8", "replace").replace("\r\n", "\n").rstrip()
            log(f"$ python maildraft.py send <임시>/work5 --smtp 127.0.0.1:<포트>   (첫 실행, 종료 코드 {first.returncode})\n{first_out}")
            got5 = sorted(r[0] for _, r in srv5.received)
            log(f"시험 서버가 받은 메일: {len(got5)}통 - {', '.join(got5)}")
            expect(code2 == 2 and "다른 실행이 이 작업 폴더를 쓰는 중" in text2 and first.returncode == 0 and len(got5) == 4
                   and not (w5 / ".maildraft.lock").exists(), "둘째 실행은 잠금에 걸려 종료 코드 2, 받는 사람마다 한 통씩만(4통)")

            log("")
            log("## 10. 보낼 편지함 폴더로(서버 없이)")
            w3 = base / "work3"
            shutil.copytree(HERE / "samples" / "basic", w3)
            md("draft", str(w3), "--author", "claude-code")
            md("approve", str(w3), "--by", "팀장 박", "1")
            code, text = show(["send", str(w3), "--outbox"], "   (001만 승인한 뒤)")
            hdr = headers_of(w3 / "outbox" / "001.eml")
            log("outbox/001.eml 머리글:\n" + "\n".join("  " + h for h in hdr))
            expect(code == 1 and any(h.startswith("Date: ") for h in hdr) and len(list((w3 / "outbox").glob("*.eml"))) == 1,
                   "승인한 001만 보낼 편지함에, 날짜는 보낼 때 붙음")

            log("")
            log("## 11. 입력 오류(종료 코드 2, 아무것도 만들지 않음)")
            bad = base / "bad"
            shutil.copytree(HERE / "samples" / "basic", bad)
            (bad / "recipients.csv").write_text('name,email,project,due,dept\n"김민수\r\nBcc: x@evil.example",kim@example.com,신제품 출시,12월 5일,기획\n',
                                                encoding="utf-8", newline="")
            codes = []
            c, t = show(["draft", str(bad), "--author", "claude-code"], "   (이름 칸에 줄바꿈과 Bcc: 를 끼워 넣음)")
            codes.append(c)
            (bad / "recipients.csv").write_text("name,email,project,due,dept\n김민수,kim@evil.example,신제품 출시,12월 5일,기획\n", encoding="utf-8")
            c, t = show(["draft", str(bad), "--author", "claude-code"], "   (허용하지 않은 도메인)")
            codes.append(c)
            c, t = show(["send", str(w3), "--smtp", "smtp.example.com:587"], "   (내 PC 밖의 서버)")
            codes.append(c)
            c, t = show(["review", str(base / "없음")])
            codes.append(c)
            expect(codes == [2, 2, 2, 2] and not (bad / "drafts").exists(), "네 가지 모두 종료 코드 2, 초안 폴더도 만들지 않음")
        finally:
            for s in sinks:
                s.shutdown()
                s.server_close()

        log("")
        log("## 12. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for f in ("test_au010.py", M, S):
                shutil.copy(HERE / f, m_dir / f)
            shutil.copytree(HERE / "samples", m_dir / "samples")
            for fname, old_s, new_s in edits:
                src = (m_dir / fname).read_text(encoding="utf-8")
                assert src.count(old_s) == 1, label
                (m_dir / fname).write_text(src.replace(old_s, new_s), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "ValueError", "maildraft.InputError", "TypeError", "KeyError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

        log("")
        log("## 13. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["maildraft.py", "review", str(w)], captured=True)
        log(f"$ (UTF-8 모드 없이) python maildraft.py review <임시>/work   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
        expect(code == 0 and "결과: 초안 4개 · 확인 필요 0개" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AU-010/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
