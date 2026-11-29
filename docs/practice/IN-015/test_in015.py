"""IN-015 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_in015

가짜 시계(FakeClock)를 써서 기다리지 않고 '하루 뒤'를 만든다. 네트워크는 127.0.0.1만 쓴다(마지막 시험).
"""
from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

import cachelab as cl

START = 1_800_000_000.0
LM = START - 10 * 86400


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        cl.write_site(self.tmp / "site", LM)
        self.mapping = cl.build(self.tmp / "site", self.tmp / "out")
        self.out = self.tmp / "out"
        self.clock = cl.FakeClock(START)
        self.origin = cl.Origin(self.out, self.clock)
        self.style = self.mapping["/style.css"]

    def tearDown(self):
        self._tmp.cleanup()

    def get(self, path, **headers):
        return self.origin.handle("GET", path, {k.replace("_", "-"): v for k, v in headers.items()})


class Origin(Base):
    def test_cache_control_by_path(self):
        want = {"/index.html": "no-cache", self.style: "public, max-age=31536000, immutable", "/logo.svg": "public, max-age=300",
                "/api/stock.json": "no-store", "/legacy/notice.txt": None}
        for path, cc in want.items():
            status, h, _ = self.get(path)
            self.assertEqual((status, h.get("Cache-Control")), (200, cc), path)
        self.assertEqual(self.get("/")[2], self.get("/index.html")[2])
        _, h, _ = self.get("/logo.svg")
        self.assertEqual((h["Date"], h["Last-Modified"]), (cl.http_date(START), cl.http_date(LM)))
        os.utime(self.out / "logo.svg", (START + 999, START + 999))  # 파일 시각이 서버 시각보다 늦어도
        self.assertEqual(self.get("/logo.svg")[1]["Last-Modified"], cl.http_date(START))
        off = cl.Origin(self.out, self.clock, policy=False)
        self.assertEqual(off.handle("GET", self.style, {})[1]["Cache-Control"], "no-store")

    def test_etag_gzip_and_vary(self):
        _, plain, body = self.get(self.style)
        self.assertRegex(plain["ETag"], r'^"[0-9a-f]{16}"$')
        self.assertNotIn("Content-Encoding", plain)
        self.assertEqual(plain["Vary"], "Accept-Encoding")
        _, gz, gbody = self.get(self.style, Accept_Encoding="br, gzip")
        self.assertEqual((gz["Content-Encoding"], gz["ETag"]), ("gzip", plain["ETag"][:-1] + '-gz"'))  # 부호화가 다르면 ETag도 다름
        self.assertEqual(gzip.decompress(gbody), body)
        self.assertEqual(int(gz["Content-Length"]), len(gbody))
        self.assertNotIn("Content-Encoding", self.get(self.style, Accept_Encoding="gzip;q=0")[1])
        small = self.get("/api/stock.json", Accept_Encoding="gzip")[1]
        self.assertEqual(("Content-Encoding" in small, small["Vary"]), (False, "Accept-Encoding"))

    def test_conditional_requests(self):
        _, h, _ = self.get("/logo.svg")
        tag, lm = h["ETag"], h["Last-Modified"]
        status, h304, body = self.get("/logo.svg", If_None_Match=tag)
        self.assertEqual((status, body), (304, b""))
        self.assertEqual(set(h304), {"Date", "ETag", "Vary", "Cache-Control"})
        self.assertEqual(self.get("/logo.svg", If_None_Match="W/" + tag)[0], 304)  # 약한 비교
        self.assertEqual(self.get("/logo.svg", If_None_Match="*")[0], 304)
        self.assertEqual(self.get("/logo.svg", If_None_Match='"other"', If_Modified_Since=lm)[0], 200)  # INM이 있으면 IMS는 무시
        self.assertEqual(self.get("/logo.svg", If_Modified_Since=lm)[0], 304)
        self.assertEqual(self.get("/logo.svg", If_Modified_Since=cl.http_date(LM - 1))[0], 200)
        status, h, body = self.origin.handle("HEAD", "/logo.svg", {})
        self.assertEqual((status, body, int(h["Content-Length"]) > 0), (200, b"", True))
        status, h, _ = self.origin.handle("POST", "/logo.svg", {})
        self.assertEqual((status, h["Allow"]), (405, "GET, HEAD"))

    def test_path_safety(self):
        (self.tmp / "secret.txt").write_text("비밀", encoding="utf-8")
        for path in ("/../secret.txt", "/legacy/../../secret.txt", "/legacy/", "/없음.txt"):
            self.assertEqual(self.get(path)[0], 404, path)


class Cache(Base):
    def fetch(self, url, headers):
        return self.origin.handle("GET", url, headers)

    def test_freshness_and_revalidation(self):
        c = cl.Cache(self.clock)
        self.assertEqual(c.get(self.fetch, "/logo.svg", {})[1], "새로 받음 200")
        self.clock.advance(60)
        self.assertTrue(c.get(self.fetch, "/logo.svg", {})[1].startswith("캐시 그대로"))
        self.clock.advance(300)
        _, why, status = c.get(self.fetch, "/logo.svg", {})
        self.assertEqual((status, why.startswith("재검증 304")), (304, True))
        self.assertTrue(c.get(self.fetch, "/logo.svg", {})[1].startswith("캐시 그대로"))  # 304로 새로 고침
        c.get(self.fetch, "/index.html", {})
        self.assertEqual(c.get(self.fetch, "/index.html", {})[1], "재검증 304(no-cache)")
        c.get(self.fetch, "/api/stock.json", {})
        self.assertNotIn("/api/stock.json", c.entries)
        self.assertEqual(c.get(self.fetch, "/api/stock.json", {})[2], 200)
        self.assertFalse(c.store("/logo.svg", {}, 200, {"Cache-Control": "no-store"}, b"new", START, START))
        self.assertNotIn("/logo.svg", c.entries)  # 저장 금지 응답이 오면 옛 항목도 지움

    def test_heuristic_and_age_formula(self):
        c = cl.Cache(self.clock)
        c.get(self.fetch, "/legacy/notice.txt", {})
        lifetime, how = c.freshness_lifetime(c.lookup("/legacy/notice.txt", {}))
        self.assertEqual((lifetime, how.startswith("휴리스틱")), (86400.0, True))  # 열흘의 10%
        clock = cl.FakeClock(120)
        c2 = cl.Cache(clock)
        st = cl.Stored({"date": cl.http_date(100), "age": "10"}, b"", 105, 107, {})
        self.assertEqual(c2.current_age(st), 25)  # max(7, 10+2) + (120-107)
        st.headers.pop("age")
        self.assertEqual(c2.current_age(st), 20)
        both = cl.Stored({"date": cl.http_date(100), "expires": cl.http_date(1000), "cache-control": "max-age=5"}, b"", 100, 100, {})
        self.assertEqual(c2.freshness_lifetime(both), (5.0, "max-age"))
        both.headers.pop("cache-control")
        self.assertEqual(c2.freshness_lifetime(both), (900.0, "Expires"))
        for bad in ("0", "-1", "abc"):  # RFC 9111 5.3: 잘못된 날짜(특히 0)는 이미 지남 - 휴리스틱으로 넘어가지 않음
            st_bad = cl.Stored({"date": cl.http_date(100), "expires": bad, "last-modified": cl.http_date(0)}, b"", 100, 100, {})
            self.assertEqual(c2.freshness_lifetime(st_bad), (0.0, "Expires(잘못된 날짜 - 이미 지남)"), bad)
        no_date = cl.Stored({"expires": cl.http_date(1000)}, b"", 90, 100, {})
        self.assertEqual(c2.freshness_lifetime(no_date), (900.0, "Expires"))  # 4.2.1: Date가 없으면 받은 시각(100)

    def test_vary_and_reload(self):
        c = cl.Cache(self.clock)
        c.get(self.fetch, self.style, {"Accept-Encoding": "gzip"})
        self.assertEqual(c.get(self.fetch, self.style, {})[1], "새로 받음 200")  # 다른 Accept-Encoding은 따로 저장
        self.assertEqual(len(c.entries[self.style]), 2)
        c.entries["/x"] = [cl.Stored({"vary": "*", "cache-control": "max-age=99"}, b"", START, START, {})]
        self.assertIsNone(c.lookup("/x", {}))
        c.get(self.fetch, "/logo.svg", {})
        self.clock.advance(10)
        before = self.origin.requests
        self.assertTrue(c.get(self.fetch, self.style, {}, reload=True)[1].startswith("캐시 그대로"))  # immutable은 새로고침에도
        self.assertEqual(c.get(self.fetch, "/logo.svg", {}, reload=True)[1], "재검증 304(새로고침)")
        self.assertEqual(self.origin.requests - before, 1)


class Build(unittest.TestCase):
    def test_fingerprint_and_rewrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cl.write_site(t / "s1", LM)
            m1 = cl.build(t / "s1", t / "o1")
            self.assertEqual(sorted(m1), ["/app.js", "/style.css"])
            self.assertTrue(all(re.fullmatch(r"/(app|style)\.[0-9a-f]{8}\.(js|css)", v) for v in m1.values()))
            html = (t / "o1" / "index.html").read_text(encoding="utf-8")
            self.assertIn(m1["/app.js"], html)
            self.assertNotIn('"/app.js"', html)
            self.assertTrue((t / "o1" / "logo.svg").is_file())
            cl.write_site(t / "s2", LM, app_version=2)
            m2 = cl.build(t / "s2", t / "o2")
            self.assertNotEqual(m1["/app.js"], m2["/app.js"])  # 내용이 바뀐 파일만 이름이 바뀜
            self.assertEqual(m1["/style.css"], m2["/style.css"])
            with self.assertRaises(cl.InputError):
                cl.build(t / "s1", t / "o1")  # 비어 있지 않은 출력 폴더
            (t / "s3").mkdir()
            (t / "s3" / "index.html").write_text('<script src="/missing.js"></script>', encoding="utf-8")
            with self.assertRaises(cl.InputError):
                cl.build(t / "s3", t / "o3")
            cl.write_site(t / "s4", LM)  # 상대 경로 참조(검토 L-2)
            (t / "s4" / "rel.html").write_text('<link href="style.css"><script src="./app.js"></script><a href="/">처음</a>'
                                               '<a href="https://example.com/x.css">밖</a>', encoding="utf-8")
            (t / "s4" / "docs").mkdir()
            (t / "s4" / "docs" / "page.html").write_text('<link href="../style.css">', encoding="utf-8")
            m4 = cl.build(t / "s4", t / "o4")
            rel = (t / "o4" / "rel.html").read_text(encoding="utf-8")
            self.assertIn(f'href="{m4["/style.css"][1:]}"', rel)
            self.assertIn(f'src="./{m4["/app.js"][1:]}"', rel)
            self.assertIn('href="https://example.com/x.css"', rel)  # 다른 곳 주소는 그대로
            self.assertIn(f'href="..{m4["/style.css"]}"', (t / "o4" / "docs" / "page.html").read_text(encoding="utf-8"))
            for name, html in (("s5", '<link href="nope.css">'), ("s6", "<link href='style.css'>")):
                cl.write_site(t / name, LM)
                (t / name / "bad.html").write_text(html, encoding="utf-8")
                with self.assertRaises(cl.InputError, msg=name):  # 없는 상대 경로 파일, 작은따옴표 속성
                    cl.build(t / name, t / ("o" + name))


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cl.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_demo_over_localhost_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = cl.demo(Path(tmp))
        self.assertEqual([r[m]["requests"] for m in ("캐시 없음", "정책", "정책+gzip")], [30, 20, 20])
        self.assertLess(r["정책+gzip"]["bytes"], r["정책"]["bytes"])
        self.assertLess(r["정책"]["bytes"], r["캐시 없음"]["bytes"])
        visits = r["정책+gzip"]["visits"]
        self.assertEqual([v["requests"] for v in visits], [6, 2, 4, 4, 4])
        self.assertEqual([v["cache_only"] for v in visits], [0, 4, 2, 2, 2])
        with tempfile.TemporaryDirectory() as tmp:
            cl.write_site(Path(tmp) / "s", LM)
            cl.build(Path(tmp) / "s", Path(tmp) / "o")
            code, out = self.run_main("headers", str(Path(tmp) / "o"), "/index.html")
            self.assertEqual(code, 0)
            self.assertIn("Cache-Control: no-cache", out)
            self.assertEqual(self.run_main("build", str(Path(tmp) / "없음"), str(Path(tmp) / "x"))[0], 2)
        code, out = self.run_main("demo", "--json")
        self.assertEqual((code, json.loads(out)["정책+gzip"]["requests"]), (0, 20))


if __name__ == "__main__":
    unittest.main()
