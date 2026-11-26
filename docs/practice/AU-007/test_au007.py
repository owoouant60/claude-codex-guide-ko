"""AU-007 실습 시험 (python -m unittest -v test_au007). 127.0.0.1의 가상 사이트만 쓴다(외부 네트워크 없음)."""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import socket
import tempfile
import unittest
from pathlib import Path

import collect
import testsite

UA = "notice-collector/1.0"
DELAY = 0.3


def run_cli(args: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = collect.main(args)
    return code, buf.getvalue()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Rules(unittest.TestCase):
    def test_selfcheck_passes_on_this_python(self):
        self.assertEqual(collect.robots_selfcheck(), [])  # 최장 일치·동점 Allow·*·$·/robots.txt·그룹 없음

    def test_retry_after_forms(self):
        now = dt.datetime(2026, 11, 26, 9, 0, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(collect.parse_retry_after("120", now), 120.0)  # 초
        self.assertEqual(collect.parse_retry_after("Thu, 26 Nov 2026 09:00:30 GMT", now), 30.0)  # HTTP 날짜
        self.assertEqual(collect.parse_retry_after("Thu, 26 Nov 2026 08:00:00 GMT", now), 0.0)  # 이미 지난 시각
        self.assertIsNone(collect.parse_retry_after("soon", now))
        self.assertIsNone(collect.parse_retry_after("-5", now))

    def test_bad_user_agent_is_input_error(self):
        code, out = run_cli(["http://127.0.0.1:9/notices/", "--user-agent", "공지 수집기/1.0"])
        self.assertEqual(code, 2, out)


class RobotsStatus(unittest.TestCase):
    def mode(self, robots: str) -> tuple[str, bool]:
        with testsite.TestSite(robots=robots) as s:
            c = collect.Collector(s.base + "/notices/", UA, delay=0, log=lambda *_: None)
            return c.load_robots(), c.allowed(s.base + "/notices/1")

    def test_status_codes(self):
        self.assertEqual(self.mode("404"), ("allow-all", True))  # RFC 9309 §2.3.1.3
        self.assertEqual(self.mode("403"), ("deny-all", False))  # 이 도구의 보수적 선택
        mode, ok = self.mode("503")  # RFC 9309 §2.3.1.4
        self.assertTrue(mode.startswith("undefined"), mode)
        self.assertFalse(ok)
        c = collect.Collector(f"http://127.0.0.1:{free_port()}/notices/", UA, delay=0, timeout=3)
        self.assertTrue(c.load_robots().startswith("undefined"))  # 연결 거부
        with testsite.TestSite(robots="503") as s:
            code, out = run_cli([s.base + "/notices/", "--user-agent", UA, "--delay", "0"])
            self.assertEqual(code, 3, out)
            self.assertEqual([h.path for h in s.log], ["/robots.txt"])  # 본문 페이지는 하나도 요청하지 않음

    def test_partial_name_group_not_used(self):
        with testsite.TestSite(robots="partial") as s:
            c = collect.Collector(s.base + "/notices/", UA, delay=0, log=lambda *_: None)
            self.assertEqual(c.load_robots(), "ok")
            self.assertFalse(c.allowed(s.base + "/notices/drafts/7"))  # collector 그룹이 아니라 * 그룹을 따름
            self.assertTrue(c.allowed(s.base + "/notices/1"))
            self.assertIsNone(c.robots_delay()[1])  # collector 그룹의 Crawl-delay 9도 쓰지 않음

    def test_parse_limit_500kib(self):
        with testsite.TestSite(robots="big") as s:
            c = collect.Collector(s.base + "/notices/", UA, delay=0, log=lambda *_: None)
            self.assertEqual(c.load_robots(), "ok")
            self.assertFalse(c.allowed(s.base + "/notices/early"))
            self.assertTrue(c.allowed(s.base + "/notices/late"))  # 500 KiB 뒤의 규칙은 읽지 않음


class Crawl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):  # 첫 수집 → 공지 2만 바꿈 → 두 번째 수집(상태 파일의 ETag 사용)
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        state = str(Path(cls.tmp.name, "state.json"))
        with testsite.TestSite() as s:
            cls.code1, cls.out1 = run_cli([s.base + "/notices/", "--user-agent", UA, "--from", "ops@example.com",
                                           "--delay", str(DELAY), "--state", state])
            cls.log1 = list(s.log)
            s.log.clear()
            s.update_notice("2", "휴무일 변경(수정)")
            cls.code2, cls.out2 = run_cli([s.base + "/notices/", "--user-agent", UA, "--delay", str(DELAY),
                                           "--state", state])
            cls.log2 = list(s.log)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_disallowed_never_requested(self):
        self.assertEqual(self.code1, 0, self.out1)
        paths = [h.path for h in self.log1 + self.log2]
        for bad in ("/notices/drafts/7", "/notices/?sort=date", "/notices/attach/rules.pdf", "/admin/"):
            self.assertNotIn(bad, paths)
        self.assertIn("/notices/old-7", paths)  # 리다이렉트 응답은 받았지만 금지된 대상은 요청하지 않음
        self.assertIn("/notices/drafts/public-8", paths)  # 더 긴 Allow가 이김
        self.assertTrue(all(h.user_agent == UA and h.sender == "ops@example.com" for h in self.log1))

    def test_polite_gap_and_retry_after(self):
        gaps = [b.t - a.t for a, b in zip(self.log1, self.log1[1:])]
        self.assertGreaterEqual(min(gaps), DELAY * 0.9)
        self.assertNotIn(429, [h.status for h in self.log1 + self.log2])
        i = next(i for i, h in enumerate(self.log1) if h.status == 503)
        self.assertEqual(self.log1[i + 1].path, "/notices/3")
        self.assertGreaterEqual(gaps[i], 0.95)  # Retry-After: 1

    def test_second_run_uses_304(self):
        self.assertEqual(self.code2, 0, self.out2)
        status = {h.path: h.status for h in self.log2}
        self.assertEqual(status["/notices/2"], 200)
        self.assertEqual(sum(h.status == 304 for h in self.log2), 7)
        self.assertIn("새로 받음 1 · 변경 없음 7", self.out2)


if __name__ == "__main__":
    unittest.main()
