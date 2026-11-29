"""AU-010 시험용 SMTP 받는 쪽 (MIT — docs/practice/LICENSE).

127.0.0.1에서만 열고, 받은 메일을 폴더에 저장한다. 어디로도 전달하지 않는다. RFC 5321의 명령 몇 개만 흉내 낸다.

    python smtpsink.py --port 8025 --save 받은편지함폴더 [--refuse 주소] [--drop-after-data 주소]

--refuse 주소          그 받는 사람을 550으로 거절
--drop-after-data 주소  그 받는 사람의 메일은 본문을 다 받은 뒤 답하지 않고 연결을 끊음(보냈는지 모르는 상황 흉내)
"""
from __future__ import annotations

import argparse
import re
import socketserver
import sys
import threading
import time
from pathlib import Path


class Sink(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, save: Path, refuse=(), drop=(), port: int = 0, delay: float = 0.0):
        self.save, self.refuse, self.drop, self.delay = save, {a.lower() for a in refuse}, {a.lower() for a in drop}, delay
        self.lock, self.received = threading.Lock(), []
        save.mkdir(parents=True, exist_ok=True)
        super().__init__(("127.0.0.1", port), Handler)


class Handler(socketserver.StreamRequestHandler):
    def reply(self, line: str) -> None:
        self.wfile.write(line.encode("ascii") + b"\r\n")

    def handle(self) -> None:
        srv: Sink = self.server
        self.reply("220 sink.invalid test SMTP sink - nothing is relayed")
        sender, rcpts = None, []
        while True:
            raw = self.rfile.readline(1002)
            if not raw:
                return
            cmd = raw.decode("ascii", "replace").rstrip("\r\n")
            up = cmd.upper()
            if up.startswith("EHLO"):
                self.wfile.write(b"250-sink.invalid\r\n250 8BITMIME\r\n")
            elif up.startswith("HELO"):
                self.reply("250 sink.invalid")
            elif up.startswith("MAIL FROM:"):
                sender, rcpts = cmd[10:].strip(), []
                self.reply("250 OK")
            elif up.startswith("RCPT TO:"):
                m = re.match(r"<([^>]*)>", cmd[8:].strip())
                addr = m.group(1) if m else cmd[8:].strip()
                if sender is None:
                    self.reply("503 MAIL first")
                elif addr.lower() in srv.refuse:
                    self.reply("550 Requested action not taken: mailbox unavailable")
                else:
                    rcpts.append(addr)
                    self.reply("250 OK")
            elif up == "DATA":
                if not rcpts:
                    self.reply("503 RCPT first")
                    continue
                self.reply("354 Start mail input; end with <CRLF>.<CRLF>")
                lines = []
                while True:
                    ln = self.rfile.readline()
                    if not ln:
                        return
                    if ln in (b".\r\n", b".\n"):
                        break
                    lines.append(ln[1:] if ln.startswith(b".") else ln)  # RFC 5321 4.5.2: 맨 앞의 점 하나를 지움
                with srv.lock:
                    n = len(srv.received) + 1
                    (srv.save / f"{n:03d}.eml").write_bytes(b"".join(lines))
                    srv.received.append((sender, list(rcpts)))
                if any(r.lower() in srv.drop for r in rcpts):
                    return  # 받아 두고도 답하지 않고 끊음 - 보낸 쪽은 전달됐는지 알 수 없음
                time.sleep(srv.delay)  # 느린 서버 흉내(동시 실행 시험용)
                self.reply("250 OK")
                sender, rcpts = None, []
            elif up == "RSET":
                sender, rcpts = None, []
                self.reply("250 OK")
            elif up == "NOOP":
                self.reply("250 OK")
            elif up == "QUIT":
                self.reply("221 sink.invalid closing")
                return
            else:
                self.reply("502 Command not implemented")


def start(save: Path, refuse=(), drop=(), port: int = 0, delay: float = 0.0) -> tuple[Sink, int]:
    srv = Sink(save, refuse, drop, port, delay)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="smtpsink.py", description="시험용 SMTP 받는 쪽(127.0.0.1만)")
    ap.add_argument("--port", type=int, default=8025)
    ap.add_argument("--save", required=True)
    ap.add_argument("--refuse", action="append", default=[])
    ap.add_argument("--drop-after-data", action="append", default=[])
    args = ap.parse_args(argv)
    srv = Sink(Path(args.save), args.refuse, args.drop_after_data, args.port)
    print(f"시험용 SMTP: 127.0.0.1:{srv.server_address[1]} · 받은 메일은 {args.save} 에 저장 · 끝내려면 Ctrl+C", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
