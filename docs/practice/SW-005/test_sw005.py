"""SW-005 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_sw005

App.handle을 바로 불러(네트워크 없이) 규칙을 보고, 마지막 시험만 127.0.0.1 서버로 시연을 돌린다.
시험은 빠르게 하려고 scrypt N을 2^12로 낮춘다(기본값 2^17은 test_password가 따로 확인).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import crudapp as ca

T0 = 1_800_000_000.0


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self._tmp.name) / "t.db")
        self.now = [T0]
        self.app = ca.App(self.db, clock=lambda: self.now[0], origin="http://127.0.0.1:8000", scrypt_n=2 ** 12)
        self.app.add_user("admin_kim", "admin practice 1234", "admin")
        self.app.add_user("member_lee", "lee practice 1234", "member")
        self.app.add_user("member_park", "park practice 5678", "member")

    def tearDown(self):
        self._tmp.cleanup()

    def req(self, method, path, data=None, cookie="", csrf="", **extra):
        h = {"Content-Type": "application/json"}
        if cookie:
            h["Cookie"] = cookie
        if csrf:
            h["X-CSRF-Token"] = csrf
        h.update(extra)
        status, headers, raw = self.app.handle(method, path, h, json.dumps(data).encode() if data is not None else b"")
        return status, headers, (json.loads(raw) if raw else {})

    def login(self, user, pw, cookie=""):
        status, headers, body = self.req("POST", "/api/login", {"username": user, "password": pw}, cookie=cookie)
        return status, headers.get("Set-Cookie", "").split(";", 1)[0], body.get("csrf", ""), headers

    def rows(self, sql):
        c = sqlite3.connect(self.db)
        try:
            return c.execute(sql).fetchall()
        finally:
            c.close()


class Password(unittest.TestCase):
    def test_hash_and_verify(self):
        h1, h2 = ca.hash_password("같은 비밀번호"), ca.hash_password("같은 비밀번호")
        self.assertTrue(h1.startswith("scrypt$131072$8$1$"))  # OWASP: N=2^17, r=8, p=1
        self.assertNotEqual(h1, h2)  # 비밀번호마다 다른 솔트
        self.assertEqual(len(h1.split("$")[4]), 32)  # 솔트 16바이트
        self.assertTrue(ca.verify_password("같은 비밀번호", h1))
        self.assertFalse(ca.verify_password("다른 비밀번호", h1))
        self.assertFalse(ca.verify_password("x", "깨진$값"))


class Login(Base):
    def test_generic_failures_and_cookie(self):
        a = self.req("POST", "/api/login", {"username": "nobody", "password": "x" * 9})
        b = self.req("POST", "/api/login", {"username": "member_lee", "password": "wrong guess 1"})
        self.assertEqual((a[0], a[2]), (b[0], b[2]))  # 없는 아이디와 틀린 비밀번호가 같은 코드·같은 말
        self.assertEqual(a[2]["error"], ca.GENERIC_FAIL)
        status, cookie, csrf, headers = self.login("member_lee", "lee practice 1234")
        self.assertEqual(status, 200)
        sc = headers["Set-Cookie"]
        self.assertTrue(sc.startswith("sid=") and "HttpOnly" in sc and "SameSite=Strict" in sc and "Path=/" in sc)
        self.assertGreaterEqual(len(cookie.split("=", 1)[1]), 43)  # token_urlsafe(32) - 256비트
        self.assertGreaterEqual(len(csrf), 43)
        token = cookie.split("=", 1)[1]
        self.assertNotIn(token, json.dumps(self.rows("SELECT * FROM sessions")))  # DB에는 토큰의 해시만
        self.assertEqual(self.req("GET", "/api/me", cookie=cookie)[2]["user"], "member_lee")
        injected = self.req("POST", "/api/login", {"username": "admin_kim' --", "password": "admin practice 1234"})
        self.assertEqual(injected[0], 401)  # 자리표시자(?)라 SQL로 해석되지 않음
        secure = ca.App(self.db, clock=lambda: self.now[0], secure_cookie=True, scrypt_n=2 ** 12)
        _, h2, _ = secure.handle("POST", "/api/login", {"Content-Type": "application/json"},
                                 json.dumps({"username": "member_lee", "password": "lee practice 1234"}).encode())
        self.assertTrue(h2["Set-Cookie"].startswith("__Host-sid=") and "Secure" in h2["Set-Cookie"])  # HTTPS용

    def test_lockout(self):
        for _ in range(3):  # 세 번까지는 잠그지 않음
            self.login("member_park", "wrong")
        self.assertEqual(self.login("member_park", "park practice 5678")[0], 200)  # 성공하면 셈을 지움
        for _ in range(4):
            self.login("member_park", "wrong")  # 넷째 실패부터 1초 잠금
        self.assertEqual(self.login("member_park", "park practice 5678")[0], 401)  # 잠긴 동안은 맞아도 같은 실패 말
        self.assertEqual(self.rows("SELECT count, locked_until FROM failures"), [(4, T0 + 1)])
        self.now[0] += 1
        self.login("member_park", "wrong")  # 다섯째 - 2초
        self.assertEqual(self.rows("SELECT count, locked_until FROM failures"), [(5, T0 + 1 + 2)])
        self.now[0] += 2
        self.assertEqual(self.login("member_park", "park practice 5678")[0], 200)
        self.assertEqual(self.rows("SELECT * FROM failures"), [])

    def test_concurrent_attempts_are_counted(self):
        # 검토 M-1: 동시에 보낸 틀린 비밀번호가 잠금을 한꺼번에 지나가고 셈이 사라지던 문제
        real, gate = ca.verify_password, threading.Event()
        calls, active, peak, lock = [0], [0], [0], threading.Lock()

        def slow(pw, stored):  # 틀린 비밀번호의 확인은 gate가 열릴 때까지 붙잡아 둠(느린 scrypt 흉내)
            with lock:
                calls[0] += 1
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            try:
                if pw == "wrong":
                    gate.wait(5)
                return real(pw, stored)
            finally:
                with lock:
                    active[0] -= 1

        with mock.patch.object(ca, "verify_password", slow):
            start = threading.Barrier(29)

            def wrong():
                start.wait()
                self.login("member_park", "wrong")

            threads = [threading.Thread(target=wrong) for _ in range(29)]
            for t in threads:
                t.start()
            for _ in range(200):  # 고친 코드는 확인 전에 세므로 셈이 곧 4가 됨(옛 코드는 확인이 끝나야 써서 0에 머묾)
                if self.rows("SELECT count FROM failures") == [(ca.FREE_TRIES + 1,)]:
                    break
                time.sleep(0.01)
            time.sleep(0.2)
            status = self.login("member_park", "park practice 5678")[0]  # 같은 묶음의 맞는 비밀번호
            gate.set()
            for t in threads:
                t.join(10)
        self.assertEqual(status, 401)  # 넷째 실패가 이미 잠가 맞는 비밀번호도 들어가지 못함
        self.assertEqual(calls[0], ca.FREE_TRIES + 1)  # 비밀번호 확인까지 간 요청은 넷뿐(나머지는 잠금으로 바로 거절)
        self.assertEqual(self.rows("SELECT count FROM failures"), [(ca.FREE_TRIES + 1,)])  # 확인한 만큼 셈(사라짐 없음)
        self.assertEqual(peak[0], 2)  # 동시에 도는 확인은 2개까지(MAX_HASHING - 하나에 128 MiB라 메모리를 지킴)


class Session(Base):
    def test_timeouts_logout_and_fixation(self):
        _, cookie, csrf, _ = self.login("member_lee", "lee practice 1234")
        self.now[0] += ca.IDLE + 1
        self.assertEqual(self.req("GET", "/api/me", cookie=cookie)[0], 401)  # 쉬는 시간 초과
        _, cookie, csrf, _ = self.login("member_lee", "lee practice 1234")
        for _ in range(ca.ABSOLUTE // (10 * 60)):  # 10분마다 쓰더라도
            self.now[0] += 10 * 60
            self.req("GET", "/api/me", cookie=cookie)
        self.now[0] += 10 * 60
        self.assertEqual(self.req("GET", "/api/me", cookie=cookie)[0], 401)  # 절대 시간(8시간) 초과
        _, old_cookie, _, _ = self.login("member_lee", "lee practice 1234")
        _, new_cookie, new_csrf, _ = self.login("member_lee", "lee practice 1234", cookie=old_cookie)
        self.assertEqual(self.req("GET", "/api/me", cookie=old_cookie)[0], 401)  # 로그인하면 옛 세션은 없어짐
        self.assertEqual(self.req("POST", "/api/logout", cookie=new_cookie, csrf=new_csrf)[0], 200)
        self.assertEqual(self.req("GET", "/api/me", cookie=new_cookie)[0], 401)  # 서버 쪽에서 세션을 없앰
        self.assertEqual(self.rows("SELECT * FROM sessions"), [])


class Csrf(Base):
    def test_token_origin_and_fetch_metadata(self):
        _, cookie, csrf, _ = self.login("member_lee", "lee practice 1234")
        note = {"title": "메모"}
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie)[0], 403)  # 토큰 없음
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf="x" * 43)[0], 403)  # 틀린 토큰
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf=csrf, Origin="https://evil.example")[0], 403)
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf=csrf, **{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.req("POST", "/api/login", {"username": "member_lee", "password": "lee practice 1234"},
                                  **{"Sec-Fetch-Site": "cross-site"})[0], 403)  # 로그인도(로그인 CSRF)
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf=csrf, Origin="http://127.0.0.1:8000")[0], 201)
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf=csrf, Origin="http://localhost:8000")[0], 201)  # 같은 PC
        self.assertEqual(self.req("POST", "/api/notes", note, cookie=cookie, csrf=csrf, Origin="http://localhost:9999")[0], 403)
        self.assertEqual(self.req("GET", "/api/notes", cookie=cookie)[0], 200)  # 읽기는 토큰 없이


class Authorization(Base):
    def test_roles_and_owners(self):
        _, lee, lee_t, _ = self.login("member_lee", "lee practice 1234")
        _, park, park_t, _ = self.login("member_park", "park practice 5678")
        _, adm, adm_t, _ = self.login("admin_kim", "admin practice 1234")
        nid = self.req("POST", "/api/notes", {"title": "lee의 메모", "body": "비밀"}, cookie=lee, csrf=lee_t)[2]["id"]
        self.assertEqual(self.req("GET", "/api/notes", cookie=park)[2]["notes"], [])  # 회원은 자기 것만
        for method, data in (("GET", None), ("PUT", {"title": "가로채기"}), ("DELETE", None)):
            self.assertEqual(self.req(method, f"/api/notes/{nid}", data, cookie=park, csrf=park_t)[0], 404, method)
        self.assertEqual(self.req("GET", "/api/users", cookie=park)[0], 403)
        self.assertEqual(self.req("GET", "/api/notes", cookie="")[0], 401)
        self.assertEqual(len(self.req("GET", "/api/notes", cookie=adm)[2]["notes"]), 1)  # 관리자는 모두
        self.assertEqual(self.req("PUT", f"/api/notes/{nid}", {"title": "관리자"}, cookie=adm, csrf=adm_t)[0], 404)  # 고치기는 주인만
        self.assertEqual(self.req("GET", f"/api/notes/{nid}", cookie=lee)[2]["title"], "lee의 메모")
        status, headers, users = self.req("GET", "/api/users", cookie=adm)
        self.assertEqual((status, headers["Cache-Control"], headers["X-Content-Type-Options"]), (200, "no-store", "nosniff"))
        self.assertNotIn("scrypt$", json.dumps(users))  # 비밀번호 해시는 내보내지 않음
        self.assertEqual(self.req("DELETE", f"/api/notes/{nid}", cookie=adm, csrf=adm_t)[0], 204)  # 지우기는 관리자도
        self.assertEqual(self.req("GET", "/api/nothing", cookie=lee)[0], 404)
        self.assertEqual(self.req("PATCH", "/api/notes", cookie=lee)[0], 405)


class Input(Base):
    def test_body_and_fields(self):
        _, cookie, csrf, _ = self.login("member_lee", "lee practice 1234")
        h = {"Cookie": cookie, "X-CSRF-Token": csrf}
        self.assertEqual(self.app.handle("POST", "/api/notes", {**h, "Content-Type": "text/plain"}, b"{}")[0], 415)
        self.assertEqual(self.app.handle("POST", "/api/notes", {**h, "Content-Type": "application/json"}, b"{x")[0], 400)
        self.assertEqual(self.app.handle("POST", "/api/notes", {**h, "Content-Type": "application/json"}, b" " * (ca.MAX_BODY + 1))[0], 413)
        for bad in ({"title": ""}, {"title": "x" * 101}, {"title": "t", "body": "x" * 10_001}, {"title": 3}):
            self.assertEqual(self.req("POST", "/api/notes", bad, cookie=cookie, csrf=csrf)[0], 400, bad)
        for user, pw, role, code in (("A", "long enough pass 1", "member", 400), ("new_one", "fourteen chars", "member", 400),
                                     ("new_one", "x" * 129, "member", 400), ("new_one", "long enough pass 1", "root", 400),
                                     ("member_lee", "long enough pass 1", "member", 409)):
            with self.assertRaises(ca.HTTPError) as cx:
                self.app.add_user(user, pw, role)
            self.assertEqual(cx.exception.status, code, pw)
        self.assertGreater(self.app.add_user("new_one", "fifteen chars 1", "member"), 0)  # 15자는 받음(OWASP: MFA 없으면 15자 이상)
        self.assertEqual(self.req("GET", "/api/notes/" + "9" * 23, cookie=cookie)[0], 404)  # 아주 큰 번호도 연결을 끊지 않음(검토 L-2)
        with mock.patch.object(ca.App, "do_me", side_effect=RuntimeError("비밀")), contextlib.redirect_stderr(io.StringIO()) as err:
            status, _, body = self.req("GET", "/api/me", cookie=cookie)
        self.assertEqual((status, body, "비밀" in err.getvalue()), (500, {"error": "서버 오류"}, False))  # 예외 내용은 내보내지 않음

    def test_bad_content_length_on_server(self):
        server = ca.make_server(self.app, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for value in ("abc", "-1"):
                with socket.create_connection(("127.0.0.1", server.server_address[1]), timeout=10) as sock:
                    sock.sendall(f"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: {value}\r\n\r\n".encode())
                    chunks = []
                    while chunk := sock.recv(4096):  # 서버가 답한 뒤 연결을 닫을 때까지
                        chunks.append(chunk)
                    reply = b"".join(chunks).decode("utf-8", "replace")
                self.assertTrue(reply.startswith("HTTP/1.1 400"), (value, reply[:40]))
                self.assertIn("Content-Length가 올바르지 않음", reply)
        finally:
            server.shutdown()
            server.server_close()


class Cli(unittest.TestCase):
    def run_main(self, *args, env=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.dict(os.environ, env or {}, clear=False):
            code = ca.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_init_and_demo(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "a.db")
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("CRUD_ADMIN_PASSWORD", None)
                self.assertEqual(self.run_main("init", db, "--admin", "admin_kim")[0], 2)  # 비밀번호는 환경 변수로만
            self.assertEqual(self.run_main("init", db, "--admin", "admin_kim", env={"CRUD_ADMIN_PASSWORD": "admin practice 1234"})[0], 0)
            self.assertEqual(self.run_main("serve", str(Path(tmp) / "없음.db"))[0], 2)
        code, out = self.run_main("demo")  # 127.0.0.1의 실제 서버로 28장면
        self.assertEqual(code, 0)
        self.assertIn("결과: 장면 28개 · 기대와 다름 0개", out)


if __name__ == "__main__":
    unittest.main()
