"""AU-007 실습용 가상 공지사항 사이트 (MIT — docs/practice/LICENSE).

127.0.0.1의 빈 포트에서만 열리고, 외부 네트워크를 쓰지 않는다. 받은 요청을 모두 기록해(log) 시험이
"금지된 경로를 요청하지 않았는가·간격을 지켰는가·조건부 요청을 보냈는가"를 서버 쪽에서 확인한다.

    with TestSite() as site:       # site.base == "http://127.0.0.1:<포트>"
        ...
        site.log                  # [Hit(t, path, status, user_agent, sender, if_none_match), ...]

robots 모드: "ok"(규칙 있음) · "404" · "403" · "503" · "big"(600 KiB가 넘는 robots.txt) ·
"partial"(이름 일부만 겹치는 collector 그룹과 * 그룹).
가상 사이트의 내용(공지 제목·날짜)은 모두 만들어 낸 것이다.
"""
from __future__ import annotations

import hashlib
import html
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROBOTS = """\
# 실습용 가상 사이트의 robots.txt
User-agent: *
Disallow: /notices/drafts/
Allow: /notices/drafts/public-
Disallow: /*?sort=
Disallow: /*.pdf$
Disallow: /admin/

User-agent: slow-bot
Crawl-delay: 5
Disallow:

User-agent: greedy-bot
Disallow: /

Sitemap: {base}/sitemap.xml
"""

PARTIAL_ROBOTS = """\
User-agent: collector
Allow: /
Crawl-delay: 9

User-agent: *
Disallow: /notices/drafts/
"""

NOTICES = {
    "1": ("시스템 점검 안내", "2026-11-02"),
    "2": ("휴무일 변경", "2026-11-09"),
    "3": ("요금표 개정", "2026-11-16"),
    "4": ("교육 일정 & 장소", "2026-11-20"),
    "5": ("📢 신규 서비스 오픈", "2026-11-24"),
    "drafts/public-8": ("공개 초안: 의견 수렴", "2026-11-25"),
    "drafts/7": ("비공개 초안(수집되면 안 됨)", "2026-11-25"),
}

LIST_1 = ["/notices/1", "/notices/2", "/notices/3", "/notices/old-7", "/notices/drafts/7",
          "/notices/drafts/public-8", "/notices/?sort=date", "/notices/attach/rules.pdf", "/admin/",
          "https://example.com/partner", "/notices/?page=2"]
LIST_2 = ["/notices/4", "/notices/5#본문", "/notices/9", "/notices/"]


@dataclass
class Hit:
    t: float
    path: str
    status: int
    user_agent: str
    sender: str | None
    if_none_match: str | None


def page(title: str, body: str) -> str:
    return (f"<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title></head>"
            f"<body><h1>{html.escape(title)}</h1>{body}</body></html>")


class TestSite:
    def __init__(self, robots: str = "ok", min_gap: float = 0.2) -> None:
        self.robots, self.min_gap = robots, min_gap
        self.notices = dict(NOTICES)
        self.log: list[Hit] = []
        self._lock = threading.Lock()
        self._last_arrival: float | None = None
        self._maintenance_done = False  # /notices/3은 처음 한 번 503(점검 중)

    # --- 수명 ---------------------------------------------------------------------------------
    def __enter__(self) -> "TestSite":
        site = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "AU007TestSite/1.0"

            def log_message(self, *args):  # 화면에 접속 기록을 찍지 않음
                pass

            def do_GET(self):
                status, headers, body = site.respond(self)
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def update_notice(self, key: str, title: str) -> None:
        self.notices[key] = (title, self.notices[key][1])

    # --- 응답 ---------------------------------------------------------------------------------
    def respond(self, h: BaseHTTPRequestHandler) -> tuple[int, dict, bytes]:
        now = time.monotonic()
        with self._lock:
            too_fast = self._last_arrival is not None and now - self._last_arrival < self.min_gap
            self._last_arrival = now
            status, headers, body = self._route(h, too_fast)
            self.log.append(Hit(now, h.path, status, h.headers.get("User-Agent", ""), h.headers.get("From"),
                                h.headers.get("If-None-Match")))
        return status, headers, body

    def _route(self, h, too_fast: bool) -> tuple[int, dict, bytes]:
        u = urlsplit(h.path)
        if u.path == "/robots.txt":
            if self.robots in ("404", "403", "503"):
                return int(self.robots), {"Content-Type": "text/plain; charset=utf-8"}, b"no robots"
            text = ROBOTS.format(base=self.base)
            if self.robots == "partial":  # 이름 일부만 겹치는 그룹(collector)과 * 그룹
                text = PARTIAL_ROBOTS
            if self.robots == "big":  # 앞쪽 규칙 + 600 KiB 넘는 주석 + 뒤쪽 규칙
                text = "User-agent: *\nDisallow: /notices/early\n" + ("#" + "x" * 99 + "\n") * 6200 \
                       + "Disallow: /notices/late\n"
            return 200, {"Content-Type": "text/plain; charset=utf-8"}, text.encode("utf-8")
        if too_fast:  # 사이트의 속도 제한(RFC 6585 §4의 429)
            return 429, {"Retry-After": "1", "Content-Type": "text/plain; charset=utf-8"}, b"too many requests"
        if u.path == "/notices/3" and not self._maintenance_done:
            self._maintenance_done = True
            return 503, {"Retry-After": "1", "Content-Type": "text/plain; charset=utf-8"}, b"maintenance"
        if u.path == "/notices/old-7":
            return 301, {"Location": "/notices/drafts/7"}, b""
        if u.path == "/notices/":
            links = LIST_2 if u.query == "page=2" else LIST_1
            title = "공지사항" + (" 2쪽" if u.query == "page=2" else "")
            body = page(title, "<ul>" + "".join(f'<li><a href="{html.escape(x)}">{html.escape(x)}</a></li>' for x in links)
                        + "</ul>")
        elif u.path.startswith("/notices/") and u.path[len("/notices/"):] in self.notices:
            title, date = self.notices[u.path[len("/notices/"):]]
            body = page(title, f'<p>게시일 <time datetime="{date}">{date}</time></p><p>가상의 공지 본문입니다.</p>'
                               '<a href="/notices/">목록</a>')
        else:
            return 404, {"Content-Type": "text/plain; charset=utf-8"}, b"not found"
        data = body.encode("utf-8")
        etag = '"' + hashlib.sha256(data).hexdigest()[:16] + '"'
        inm = h.headers.get("If-None-Match")
        if inm and etag in [t.strip().removeprefix("W/") for t in inm.split(",")]:
            return 304, {"ETag": etag}, b""
        return 200, {"Content-Type": "text/html; charset=utf-8", "ETag": etag}, data
