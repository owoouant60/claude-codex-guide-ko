"""AU-010 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_au010

실제 메일 서버로는 보내지 않는다. 보내기는 127.0.0.1의 시험용 받는 쪽(smtpsink)이나 보낼 편지함 폴더로만 한다.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from email import policy
from email.parser import BytesParser
from pathlib import Path

import maildraft as md
import smtpsink

HERE = Path(__file__).resolve().parent
BASIC = HERE / "samples" / "basic"


def run(*args: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = md.main(list(args))
    return code, out.getvalue() + err.getvalue()


def parse(p: Path):
    return BytesParser(policy=policy.SMTP).parsebytes(p.read_bytes())


def edit_body(p: Path, old: str, new: str) -> None:
    msg = parse(p)
    body = msg.get_content()
    assert old in body
    msg.set_content(body.replace(old, new))
    p.write_bytes(msg.as_bytes())


def state(w: Path) -> dict:
    return json.loads((w / "state.json").read_text(encoding="utf-8"))


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)
        self.w = self.t / "work"
        shutil.copytree(BASIC, self.w)
        self.sinks = []

    def tearDown(self):
        for s in self.sinks:
            s.shutdown()
            s.server_close()
        self._t.cleanup()

    def sink(self, name="inbox", **kw):
        srv, port = smtpsink.start(self.t / name, **kw)
        self.sinks.append(srv)
        return srv, f"127.0.0.1:{port}"

    def write(self, name: str, text: str) -> None:
        (self.w / name).write_text(text, encoding="utf-8", newline="")

    def drafted(self) -> None:
        self.assertEqual(run("draft", str(self.w), "--author", "claude-code")[0], 0)


class Draft(Base):
    def test_drafts_and_headers(self):
        code, out = run("draft", str(self.w), "--author", "claude-code")
        self.assertEqual(code, 0, out)
        self.assertIn("쓰지 않은 열: dept", out)
        files = sorted((self.w / "drafts").glob("*.eml"))
        self.assertEqual([f.name for f in files], ["001.eml", "002.eml", "003.eml", "004.eml"])
        m = parse(files[0])
        self.assertEqual((m["From"].addresses[0].display_name, m["From"].addresses[0].addr_spec), ("기획팀", "planning@example.com"))
        self.assertEqual((str(m["To"]), str(m["Subject"])), ("김민수 <kim@example.com>", "[신제품 출시] 자료 검토 요청"))
        self.assertTrue(str(m["Message-ID"]).endswith("@example.com>"))  # 이 PC 이름이 아니라 보내는 주소의 도메인
        self.assertIsNone(m["Date"])  # 날짜는 보낼 때 붙임(RFC 5322 origination date)
        self.assertIn("12월 5일까지 의견을", m.get_content())
        s = state(self.w)
        self.assertEqual([d["status"] for d in s["drafts"]], ["draft"] * 4)
        self.assertEqual(len({d["message_id"] for d in s["drafts"]}), 4)
        code, out = run("review", str(self.w))
        self.assertEqual(code, 0)
        self.assertIn("| 신제품 출시 자료를 공유합니다. 12월 5일까지 의견을 주시면 반영하겠습니다.", out)  # 본문 전체를 보여 줌

    def test_input_errors_write_nothing(self):
        head = "name,email,project,due,dept\n"
        ok_row = "김민수,kim@example.com,신제품 출시,12월 5일,기획\n"
        cases = {
            "열이 없음": head.replace(",due", "") + "김민수,kim@example.com,신제품 출시,기획\n",
            "비어 있음": head + "김민수,kim@example.com,신제품 출시,,기획\n",
            "주소 꼴이 아님(): kim@@": head + "김민수,kim@@example.com,신제품 출시,12월 5일,기획\n",
            "주소 꼴이 아님(): 이름만": head + "김민수,kim,신제품 출시,12월 5일,기획\n",
            "주소 꼴이 아님(): 두 주소": head + '김민수,"kim@example.com, x@example.com",신제품 출시,12월 5일,기획\n',
            "허용하지 않은 도메인": head + "김민수,kim@evil.example,신제품 출시,12월 5일,기획\n",
            "겹침": head + ok_row + "김민수2,KIM@example.com,신제품 출시,12월 5일,기획\n",
            "줄바꿈": head + '"김민수\r\nBcc: x@evil.example",kim@example.com,신제품 출시,12월 5일,기획\n',
            "칸 수가": head + "김민수,kim@example.com,신제품 출시\n",
        }
        for want, csv_text in cases.items():
            with self.subTest(want=want):
                shutil.rmtree(self.w)
                shutil.copytree(BASIC, self.w)
                self.write("recipients.csv", csv_text)
                code, out = run("draft", str(self.w), "--author", "claude-code")
                self.assertEqual(code, 2, out)
                self.assertIn(want.split("(")[0], out)
                self.assertFalse((self.w / "drafts").exists() or (self.w / "state.json").exists())
        shutil.rmtree(self.w)
        shutil.copytree(BASIC, self.w)
        pol = json.loads((self.w / "policy.json").read_text(encoding="utf-8"))
        pol["max_recipients"] = 2
        self.write("policy.json", json.dumps(pol, ensure_ascii=False))
        self.assertIn("max_recipients(2)를 넘음", run("draft", str(self.w), "--author", "a")[1])
        for bad, want in (("Subject: $5 할인 안내\n\n본문\n", "잘못된 $ 자리"), ("제목 없음\n\n본문\n", "첫 줄 'Subject: 제목'")):
            shutil.copy(BASIC / "policy.json", self.w / "policy.json")
            self.write("template.txt", bad)
            code, out = run("draft", str(self.w), "--author", "a")
            self.assertEqual((code, want in out), (2, True), out)

    def test_redo_rules(self):
        self.drafted()
        before = {d["n"]: d["message_id"] for d in state(self.w)["drafts"]}
        code, out = run("draft", str(self.w), "--author", "claude-code")
        self.assertEqual((code, "이미 초안이 있음" in out), (2, True))
        self.assertEqual(run("approve", str(self.w), "--by", "팀장 박", "1")[0], 0)
        self.assertEqual(run("draft", str(self.w), "--author", "claude-code", "--redo")[0], 0)
        after = state(self.w)["drafts"]
        self.assertTrue(all(d["message_id"] != before[d["n"]] for d in after))  # 고친 판은 새 Message-ID(RFC 5322)
        self.assertEqual([d["status"] for d in after], ["draft"] * 4)  # 승인 기록은 사라짐
        run("approve", str(self.w), "--by", "팀장 박", "1")
        self.assertEqual(run("send", str(self.w), "--outbox")[0], 1)
        code, out = run("draft", str(self.w), "--author", "claude-code", "--redo")
        self.assertEqual((code, "이미 보냈거나" in out), (2, True))


class Approve(Base):
    def test_second_person_and_hash_binding(self):
        self.drafted()
        code, out = run("approve", str(self.w), "--by", "claude-code", "--all")
        self.assertEqual((code, "만든 사람(claude-code)은 승인할 수 없음" in out), (2, True))
        self.assertEqual(run("approve", str(self.w), "--by", "팀장 박", "1")[0], 0)
        d1 = state(self.w)["drafts"][0]
        self.assertEqual(d1["approvals"][0]["sha256"], md.sha256_file(self.w / "drafts" / "001.eml"))
        edit_body(self.w / "drafts" / "001.eml", "의견을", "꼭 의견을")  # 승인 뒤에 누가(사람이든 AI든) 고침
        code, out = run("review", str(self.w))
        self.assertEqual((code, "승인 뒤 바뀜" in out, "12월 5일까지 꼭 의견을" in out), (1, True, True))  # 파일을 다시 읽어 보여 줌
        code, out = run("send", str(self.w), "--outbox")
        self.assertEqual((code, "승인 뒤 내용이 바뀜" in out), (1, True))
        self.assertFalse((self.w / "outbox" / "001.eml").exists())
        self.assertEqual(state(self.w)["drafts"][0]["status"], "draft")
        code, out = run("approve", str(self.w), "--by", "팀장 박", "1")
        self.assertEqual((code, "--changed-ok" in out), (2, True))  # 만든 뒤 바뀐 초안은 바뀐 곳을 읽었다고 밝혀야
        run("approve", str(self.w), "--by", "팀장 박", "1", "--changed-ok")
        self.assertEqual(run("send", str(self.w), "--outbox")[0], 1)  # 나머지 셋은 아직 승인 전
        sent = parse(self.w / "outbox" / "001.eml")
        self.assertIsNotNone(sent["Date"])
        self.assertIn("꼭 의견을", sent.get_content())
        self.assertIsNone(parse(self.w / "drafts" / "001.eml")["Date"])
        pol = json.loads((self.w / "policy.json").read_text(encoding="utf-8"))
        pol["second_approver"] = False
        self.write("policy.json", json.dumps(pol, ensure_ascii=False))
        self.assertEqual(run("approve", str(self.w), "--by", "claude-code", "2")[0], 0)

    def test_author_name_variants(self):
        # 검토 L-1: 끝 빈칸·대소문자·다른 하이픈 글자만 다른 이름도 만든 사람
        self.drafted()
        for name in ("claude-code ", "Claude-Code", "claude\u2010code", "claude_code", "CLAUDE CODE", "ｃｌａｕｄｅ-code"):
            code, out = run("approve", str(self.w), "--by", name, "1")
            self.assertEqual((code, "승인할 수 없음" in out), (2, True), repr(name))
        self.assertEqual(run("approve", str(self.w), "--by", "claude-coder", "1")[0], 0)  # 다른 이름은 됨

    def test_hidden_headers_and_attachments_are_refused(self):
        # 검토 M-1: review에 보이지 않던 머리글·첨부가 그 해시로 승인되어 나가던 문제
        self.drafted()
        p1, p2, p3, p4 = (self.w / "drafts" / f"00{i}.eml" for i in range(1, 5))
        m = parse(p1)
        m.replace_header("From", "CEO <ceo@example.com>")
        m["Reply-To"] = "collector@evil.example"
        m["X-Mailer-Note"] = "approved-by-legal"
        p1.write_bytes(m.as_bytes())
        m = parse(p2)
        m.add_attachment(b"PK\x03\x04 fake", maintype="application", subtype="zip", filename="invoice.zip")
        p2.write_bytes(m.as_bytes())
        code, out = run("review", str(self.w))
        self.assertEqual(code, 1, out)
        for text in ("머리글 Reply-To: collector@evil.example", "머리글 X-Mailer-Note: approved-by-legal", "머리글 From: CEO <ceo@example.com>",
                     "허용하지 않은 머리글 reply-to", "보내는 사람이 policy.json의 from과 다름", "파일 이름 invoice.zip",
                     "본문이 text/plain 한 부분이 아님(multipart/mixed)"):
            self.assertIn(text, out)  # 승인 해시에 들어가는 것을 빠짐없이 보여 주고 멈추지 않음
        for n in ("1", "2"):
            code, out = run("approve", str(self.w), "--by", "팀장 박", n, "--changed-ok")
            self.assertEqual((code, "draft --redo" in out), (2, True), out)
        run("approve", str(self.w), "--by", "팀장 박", "3", "4")
        m = parse(p3)
        m["Reply-To"] = "collector@evil.example"  # 승인 뒤에 머리글을 더함
        p3.write_bytes(m.as_bytes())
        srv, addr = self.sink()
        code, out = run("send", str(self.w), "--smtp", addr)
        self.assertEqual((code, [r[0] for _, r in srv.received]), (1, ["choi@example.com"]), out)
        got = parse(self.t / "inbox" / "001.eml")
        self.assertEqual((got["Reply-To"], str(got["From"])), (None, "기획팀 <planning@example.com>"))


class Lock(Base):
    def test_two_runs_at_once(self):
        # 검토 M-2: send를 두 프로세스로 동시에 돌리면 모두 두 번 나가던 문제
        self.drafted()
        run("approve", str(self.w), "--by", "팀장 박", "--all")
        srv, addr = self.sink(delay=0.4)  # 한 통에 0.4초 - 첫 실행이 잠금을 쥔 동안 둘째를 돌림
        first = subprocess.Popen([sys.executable, "-X", "utf8", "-B", str(HERE / "maildraft.py"), "send", str(self.w), "--smtp", addr],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for _ in range(500):
            if (self.w / md.LOCK).exists():
                break
            time.sleep(0.01)
        code, out = run("send", str(self.w), "--smtp", addr)
        first_out = first.communicate(timeout=60)[0].decode("utf-8", "replace")
        self.assertEqual((code, "다른 실행이 이 작업 폴더를 쓰는 중" in out), (2, True), out)
        self.assertEqual(first.returncode, 0, first_out)
        self.assertEqual(sorted(r[0] for _, r in srv.received), ["choi@example.com", "kim@example.com", "lee@example.com", "park@example.com"])
        self.assertFalse((self.w / md.LOCK).exists())  # 끝나면 잠금을 지움
        self.assertEqual(sorted(f.name for f in self.w.iterdir() if f.suffix == ".tmp"), [])  # 임시 상태 파일도 남지 않음

    def test_leftover_lock(self):
        self.drafted()
        (self.w / md.LOCK).write_text("12345\n", encoding="utf-8")
        code, out = run("approve", str(self.w), "--by", "팀장 박", "--all")
        self.assertEqual((code, "비정상 종료로 남은 것이니 확인한 뒤" in out), (2, True))
        self.assertEqual(run("review", str(self.w))[0], 0)  # 읽기만 하는 review는 잠그지 않음
        (self.w / md.LOCK).unlink()
        self.assertEqual(run("approve", str(self.w), "--by", "팀장 박", "--all")[0], 0)

    def test_changed_recipient_and_cc_refused(self):
        self.drafted()
        p2, p3 = self.w / "drafts" / "002.eml", self.w / "drafts" / "003.eml"
        m = parse(p2)
        m.replace_header("To", "이서연 <lee@evil.example>")
        p2.write_bytes(m.as_bytes())
        code, out = run("approve", str(self.w), "--by", "팀장 박", "2")
        self.assertEqual((code, "받는 사람이 초안을 만들 때(lee@example.com)와 다름" in out), (2, True), out)
        m = parse(p3)
        m["Cc"] = "outside@example.com"
        p3.write_bytes(m.as_bytes())
        code, out = run("approve", str(self.w), "--by", "팀장 박", "3")
        self.assertEqual((code, "허용하지 않은 머리글 cc" in out), (2, True), out)
        code, out = run("review", str(self.w))
        self.assertEqual((code, out.count("확인 필요:")), (1, 2))


class Send(Base):
    def test_sink_once_only_and_refused(self):
        self.drafted()
        run("approve", str(self.w), "--by", "팀장 박", "--all")
        srv, addr = self.sink(refuse=["park@example.com"])
        code, out = run("send", str(self.w), "--smtp", addr)
        self.assertEqual(code, 1, out)
        self.assertIn("결과: 보냄 3 · 거절 1 · 모름 0", out)
        self.assertEqual([r[0] for _, r in srv.received], ["kim@example.com", "lee@example.com", "choi@example.com"])
        code, out = run("send", str(self.w), "--smtp", addr)
        self.assertEqual((code, len(srv.received), "이미 보냄 3" in out), (1, 3, True))  # 다시 돌려도 다시 보내지 않음
        self.assertEqual([d["status"] for d in state(self.w)["drafts"]], ["sent", "sent", "refused", "sent"])
        got = parse(self.t / "inbox" / "001.eml")
        self.assertEqual((str(got["To"]), got["Bcc"]), ("김민수 <kim@example.com>", None))

    def test_unknown_is_not_resent(self):
        self.drafted()
        run("approve", str(self.w), "--by", "팀장 박", "--all")
        srv, addr = self.sink(drop=["lee@example.com"])
        code, out = run("send", str(self.w), "--smtp", addr)
        self.assertEqual((code, "002: 보내는 중 연결이 끊김 - 보냈는지 모름" in out), (1, True), out)
        self.assertEqual(len(srv.received), 2)  # 받는 쪽은 받았지만 보낸 쪽은 모름
        self.assertEqual([d["status"] for d in state(self.w)["drafts"]], ["sent", "sending", "approved", "approved"])
        srv2, addr2 = self.sink("inbox2")
        code, out = run("send", str(self.w), "--smtp", addr2)
        self.assertEqual((code, "002: 보냈는지 모름 - 다시 보내지 않음" in out), (1, True))
        self.assertEqual([r[0] for _, r in srv2.received], ["park@example.com", "choi@example.com"])
        self.assertEqual(run("resolve", str(self.w), "1", "--by", "팀장 박", "--sent")[0], 2)  # 모름 상태만
        self.assertEqual(run("resolve", str(self.w), "2", "--by", "팀장 박", "--sent")[0], 0)
        self.assertEqual(run("send", str(self.w), "--smtp", addr2)[0], 0)
        self.assertEqual(len(srv2.received), 2)
        w2 = self.t / "work2"
        shutil.copytree(BASIC, w2)
        run("draft", str(w2), "--author", "claude-code")
        run("approve", str(w2), "--by", "팀장 박", "--all")
        srv3, addr3 = self.sink("inbox3", drop=["kim@example.com"])
        run("send", str(w2), "--smtp", addr3, "--limit", "1")
        self.assertEqual(run("resolve", str(w2), "1", "--by", "팀장 박", "--not-sent")[0], 0)
        self.assertEqual(json.loads((w2 / "state.json").read_text(encoding="utf-8"))["drafts"][0]["status"], "approved")

    def test_local_only_limit_and_connection(self):
        self.assertTrue(md.is_local("127.0.0.1") and md.is_local("localhost") and md.is_local("[::1]"))
        self.assertFalse(md.is_local("mail.invalid") or md.is_local("192.0.2.1"))
        self.drafted()
        run("approve", str(self.w), "--by", "팀장 박", "--all")
        for args, want in ((["--smtp", "mail.invalid:25"], "내 PC 안의 시험 서버"), (["--smtp", "127.0.0.1"], "호스트:포트"),
                           (["--outbox", "--smtp", "127.0.0.1:25"], "하나만"), (["--outbox", "--limit", "0"], "1 이상")):
            code, out = run("send", str(self.w), *args)
            self.assertEqual((code, want in out), (2, True), out)
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
        s.close()
        code, out = run("send", str(self.w), "--smtp", f"127.0.0.1:{free}")
        self.assertEqual((code, "연결하지 못함" in out), (1, True))
        self.assertEqual([d["status"] for d in state(self.w)["drafts"]], ["approved"] * 4)  # 아무것도 바뀌지 않음
        srv, addr = self.sink()
        code, out = run("send", str(self.w), "--smtp", addr, "--limit", "1")
        self.assertEqual((code, len(srv.received), "한도로 남김 3" in out), (1, 1, True))

    def test_dot_line_survives(self):
        self.write("template.txt", "Subject: Notice for $name\n\nHello $name,\n.NET event is on Friday.\n.\nBye\n")
        self.drafted()
        self.assertEqual(parse(self.w / "drafts" / "001.eml")["Content-Transfer-Encoding"], "8bit")  # 짧은 줄이라 그대로 - 점 줄이 실제로 오감
        run("approve", str(self.w), "--by", "lead", "1")
        srv, addr = self.sink()
        run("send", str(self.w), "--smtp", addr)
        body = parse(self.t / "inbox" / "001.eml").get_content()
        self.assertIn("\n.NET event is on Friday.\n.\nBye", body.replace("\r\n", "\n"))  # 점으로 시작하는 줄(RFC 5321 4.5.2)


class Cli(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run("--help")[0], 0)
        self.assertEqual(run("draft")[0], 2)
        self.assertEqual(run("review", "없는-폴더")[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            code, out = run("review", tmp)
            self.assertEqual((code, "policy.json이 없음" in out), (2, True))


if __name__ == "__main__":
    unittest.main()
