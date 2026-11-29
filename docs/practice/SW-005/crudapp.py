"""SW-005 로그인·권한이 있는 CRUD 데모 (MIT — docs/practice/LICENSE). Python 표준 라이브러리만 쓴다.

메모(notes)를 만들고·읽고·고치고·지우는 JSON API에, 로그인(scrypt 비밀번호 해시)·세션(서버 쪽 저장, 시간 제한)·
CSRF 토큰·Origin 확인·역할(관리자·회원)과 소유자 확인을 붙인 실습용 서버. OWASP Cheat Sheet의 권고를 따르되,
실습용이라 운영에 쓰지 않는다(HTTPS·Argon2id·MFA 등은 본문 참고).

    python crudapp.py init 데이터.db --admin 관리자이름     # 비밀번호는 환경 변수 CRUD_ADMIN_PASSWORD에서 읽음
    python crudapp.py serve 데이터.db [--port 8000]         # 127.0.0.1에서만 엶
    python crudapp.py demo                                  # 임시 DB로 회원·관리자·공격 시나리오를 돌려 결과 표

종료 코드: 0 정상 · 2 입력 오류
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import http.server
import json
import os
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 17, 8, 1  # OWASP Password Storage: scrypt N=2^17(128 MiB), r=8, p=1
SCRYPT_MAXMEM = 2 ** 28  # 128 MiB를 넘게 써야 하므로 OpenSSL 기본 한도(32 MiB)보다 크게
IDLE, ABSOLUTE = 15 * 60, 8 * 60 * 60  # OWASP Session Management: 쉬는 시간 15~30분(낮은 위험), 절대 4~8시간
FREE_TRIES, MAX_LOCK = 3, 15 * 60  # 이 도구의 선택: 3번까지는 그냥, 그 뒤로 1·2·4…초 잠금(최대 15분)
MAX_HASHING, HASH_WAIT = 2, 10  # 동시에 도는 비밀번호 확인은 2개까지(scrypt 하나에 128 MiB), 자리를 10초 넘게 못 얻으면 503
PASSWORD_MIN, PASSWORD_MAX = 15, 128  # OWASP Authentication: MFA가 없으면 15자 미만은 약함, 최대 길이는 64자 이상 허용
MAX_BODY = 64 * 1024
GENERIC_FAIL = "로그인 실패: 아이디 또는 비밀번호가 맞지 않습니다"  # 없는 아이디·틀린 비밀번호·잠금 모두 같은 말
NAME_RE = re.compile(r"[a-z0-9_]{3,32}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw TEXT NOT NULL,
                                  role TEXT NOT NULL CHECK (role IN ('admin', 'member')));
CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                                     csrf TEXT NOT NULL, created REAL NOT NULL, last_seen REAL NOT NULL);
CREATE TABLE IF NOT EXISTS failures (username TEXT PRIMARY KEY, count INTEGER NOT NULL, locked_until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                                  title TEXT NOT NULL, body TEXT NOT NULL);
"""


class InputError(Exception):
    pass


class HTTPError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


# ---------------------------------------------------------------- 비밀번호

def hash_password(password: str, n: int = SCRYPT_N) -> str:
    salt = os.urandom(16)  # 비밀번호마다 다른 솔트(16바이트 이상, Python 문서)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=SCRYPT_R, p=SCRYPT_P, maxmem=SCRYPT_MAXMEM, dklen=32)
    return f"scrypt${n}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, want = stored.split("$")
        dk = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                            maxmem=SCRYPT_MAXMEM, dklen=len(want) // 2)
    except (ValueError, TypeError):
        return False
    return kind == "scrypt" and hmac.compare_digest(dk.hex(), want)  # 같은 시간에 비교(타이밍 공격 줄이기)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii", "replace")).hexdigest()  # DB에는 토큰 자체를 두지 않음


# ---------------------------------------------------------------- 앱

class App:
    def __init__(self, db: str, clock=time.time, origin: str | None = None, secure_cookie: bool = False, scrypt_n: int = SCRYPT_N):
        self.db, self.clock, self.origin, self.secure_cookie, self.scrypt_n = db, clock, origin, secure_cookie, scrypt_n
        self._dummy, self._dummy_lock = None, threading.Lock()
        self._hashing = threading.BoundedSemaphore(MAX_HASHING)
        with self.conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def conn(self):
        """요청마다 연결을 열고, 끝나면 커밋(오류면 되돌림)한 뒤 꼭 닫는다(sqlite3의 with는 닫지 않음)."""
        c = sqlite3.connect(self.db, timeout=5)
        c.execute("PRAGMA foreign_keys = ON")
        try:
            with c:
                yield c
        finally:
            c.close()

    @property
    def cookie_name(self) -> str:
        return "__Host-sid" if self.secure_cookie else "sid"  # HTTPS에서는 __Host- 접두어(Secure·Path=/ 필요)

    def add_user(self, username: str, password: str, role: str) -> int:
        if not NAME_RE.fullmatch(username):
            raise HTTPError(400, "아이디는 소문자·숫자·밑줄 3~32자")
        if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
            raise HTTPError(400, f"비밀번호는 {PASSWORD_MIN}~{PASSWORD_MAX}자(OWASP: MFA가 없으면 15자 미만은 약함)")
        if role not in ("admin", "member"):
            raise HTTPError(400, "역할은 admin 또는 member")
        with self.conn() as c:
            try:
                cur = c.execute("INSERT INTO users (username, pw, role) VALUES (?, ?, ?)",
                                (username, hash_password(password, self.scrypt_n), role))
            except sqlite3.IntegrityError:
                raise HTTPError(409, "이미 있는 아이디") from None
            return cur.lastrowid

    # ---------- 요청 처리(네트워크 없이도 부를 수 있음)

    def handle(self, method: str, path: str, headers: dict, body: bytes) -> tuple[int, dict, bytes]:
        h = {k.lower(): v for k, v in headers.items()}
        out_headers: dict[str, str] = {}
        try:
            route, params = self.route(method, path)
            data = self.parse_body(method, h, body)
            user = self.current_user(h) if route[2] != "anon" else None
            if route[2] in ("member", "admin") and user is None:
                raise HTTPError(401, "로그인이 필요함")
            if route[2] == "admin" and user["role"] != "admin":
                raise HTTPError(403, "관리자만 할 수 있음")
            if method in ("POST", "PUT", "DELETE"):
                self.check_request_source(h)
                if route[3] != "login":
                    self.check_csrf(h, user)
            status, payload = getattr(self, "do_" + route[3])(user, params, data, h, out_headers)
        except HTTPError as e:
            status, payload = e.status, {"error": e.message}
        except sqlite3.OperationalError:  # 예: 동시 쓰기가 몰려 database is locked
            status, payload = 503, {"error": "잠시 뒤 다시(데이터베이스가 바쁨)"}
        except Exception as e:  # 그 밖의 예외도 연결을 끊지 않고 JSON 오류로 답함 - 자세한 내용은 서버 쪽 출력에만(검토 L-2)
            print(f"서버 오류: {e.__class__.__name__}", file=sys.stderr)
            status, payload = 500, {"error": "서버 오류"}
        return self.respond(status, payload, out_headers)

    @staticmethod
    def respond(status: int, payload: dict, out_headers: dict | None = None) -> tuple[int, dict, bytes]:
        out_headers = dict(out_headers or {})
        out_headers.update({"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store",
                            "X-Content-Type-Options": "nosniff"})  # nosniff: 브라우저가 내용 종류를 넘겨짚지 않게
        raw = b"" if status == 204 else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        out_headers["Content-Length"] = str(len(raw))
        return status, out_headers, raw

    ROUTES = [  # (방법, 경로, 필요한 권한, 처리 함수) — 표에 없는 요청은 막음(기본은 거부)
        ("POST", r"/api/login", "anon", "login"),
        ("POST", r"/api/logout", "member", "logout"),
        ("GET", r"/api/me", "member", "me"),
        ("GET", r"/api/notes", "member", "list_notes"),
        ("POST", r"/api/notes", "member", "create_note"),
        ("GET", r"/api/notes/(\d{1,18})", "member", "get_note"),
        ("PUT", r"/api/notes/(\d{1,18})", "member", "update_note"),
        ("DELETE", r"/api/notes/(\d{1,18})", "member", "delete_note"),
        ("GET", r"/api/users", "admin", "list_users"),
        ("POST", r"/api/users", "admin", "create_user"),
    ]

    def route(self, method: str, path: str):
        path = path.split("?", 1)[0]
        known = False
        for r in self.ROUTES:
            m = re.fullmatch(r[1], path)
            if m:
                known = True
                if r[0] == method:
                    return r, m.groups()
        raise HTTPError(405 if known else 404, "허용하지 않는 방법" if known else "없는 경로")

    def parse_body(self, method: str, h: dict, body: bytes) -> dict:
        if method not in ("POST", "PUT"):
            return {}
        if len(body) > MAX_BODY:
            raise HTTPError(413, "본문이 너무 큼(64 KiB까지)")
        if not h.get("content-type", "").split(";")[0].strip() == "application/json":
            raise HTTPError(415, "Content-Type은 application/json")
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise HTTPError(400, "JSON이 아님") from None
        if not isinstance(data, dict):
            raise HTTPError(400, "JSON 객체가 아님")
        return data

    def check_request_source(self, h: dict) -> None:
        """OWASP CSRF: Sec-Fetch-Site가 cross-site면 막고, Origin이 있으면 우리 주소와 같은지 본다(없으면 토큰으로만 판단)."""
        if h.get("sec-fetch-site", "").lower() == "cross-site":
            raise HTTPError(403, "다른 사이트에서 온 요청(Sec-Fetch-Site)")
        origin = h.get("origin")
        allowed = {self.origin, self.origin.replace("://127.0.0.1:", "://localhost:")} if self.origin else set()  # 같은 PC의 localhost도
        if origin is not None and allowed and origin not in allowed:
            raise HTTPError(403, f"다른 출처에서 온 요청(Origin {origin})")

    def check_csrf(self, h: dict, user: dict | None) -> None:
        sent = h.get("x-csrf-token", "")
        if user is None or not sent or not hmac.compare_digest(sent, user["csrf"]):
            raise HTTPError(403, "CSRF 토큰이 없거나 맞지 않음")

    def current_user(self, h: dict) -> dict | None:
        cookie = SimpleCookie()
        try:
            cookie.load(h.get("cookie", ""))
        except Exception:  # 깨진 쿠키는 없는 것으로
            return None
        if self.cookie_name not in cookie:
            return None
        th, now = token_hash(cookie[self.cookie_name].value), self.clock()
        with self.conn() as c:
            row = c.execute("SELECT s.user_id, s.csrf, s.created, s.last_seen, u.username, u.role FROM sessions s "
                            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?", (th,)).fetchone()
            if row is None:
                return None
            if now - row[3] > IDLE or now - row[2] > ABSOLUTE:  # 시간 제한은 서버 쪽에서
                c.execute("DELETE FROM sessions WHERE token_hash = ?", (th,))
                return None
            c.execute("UPDATE sessions SET last_seen = ? WHERE token_hash = ?", (now, th))
        return {"id": row[0], "csrf": row[1], "username": row[4], "role": row[5], "token_hash": th}

    def set_cookie(self, out: dict, value: str, max_age: int | None = None) -> None:
        c = SimpleCookie()
        c[self.cookie_name] = value
        m = c[self.cookie_name]
        m["path"], m["httponly"], m["samesite"] = "/", True, "Strict"
        if self.secure_cookie:
            m["secure"] = True
        if max_age is not None:
            m["max-age"] = max_age
        out["Set-Cookie"] = m.OutputString()

    # ---------- 처리 함수

    def dummy_hash(self) -> str:
        """없는 아이디에 쓸 가짜 해시. 서버를 열 때 미리 만들어, 첫 '없는 아이디'만 느려지지 않게(검토 참고)."""
        with self._dummy_lock:
            if self._dummy is None:
                self._dummy = hash_password("dummy-password", self.scrypt_n)
            return self._dummy

    def count_attempt(self, username: str, now: float) -> bool:
        """비밀번호를 보기 전에 이번 시도를 실패로 미리 센다(검토 M-1). 잠겨 있으면 세지 않고 False.

        쓰기 트랜잭션(BEGIN IMMEDIATE)을 먼저 잡으므로, 동시에 온 요청도 하나씩 읽고 더해 셈이 사라지지 않는다.
        성공하면 do_login이 셈을 지운다."""
        with self.conn() as c:
            c.execute("BEGIN IMMEDIATE")
            fail = c.execute("SELECT count, locked_until FROM failures WHERE username = ?", (username,)).fetchone()
            if fail and now < fail[1]:
                return False
            count = (fail[0] if fail else 0) + 1
            lock = min(MAX_LOCK, 2 ** (count - FREE_TRIES - 1)) if count > FREE_TRIES else 0  # 1·2·4…초
            c.execute("INSERT INTO failures (username, count, locked_until) VALUES (?, ?, ?) "
                      "ON CONFLICT(username) DO UPDATE SET count = excluded.count, locked_until = excluded.locked_until",
                      (username, count, now + lock))
        return True

    def check_password(self, username: str, password: str):
        with self.conn() as c:
            row = c.execute("SELECT id, pw, role FROM users WHERE username = ?", (username,)).fetchone()
        if not self._hashing.acquire(timeout=HASH_WAIT):  # 동시에 도는 scrypt 수를 묶음(하나에 128 MiB)
            raise HTTPError(503, "로그인 요청이 많음 - 잠시 뒤 다시")
        try:
            if row is None:
                verify_password(password, self.dummy_hash())  # 없는 아이디도 비슷한 시간이 걸리게
                return False, None
            return verify_password(password, row[1]), row
        finally:
            self._hashing.release()

    def do_login(self, _user, _p, data, h, out):
        username, password = str(data.get("username", "")), str(data.get("password", ""))
        now = self.clock()
        if not self.count_attempt(username, now):  # 비밀번호를 보기 전에 셈(동시 요청으로 잠금을 비켜 가지 못하게)
            raise HTTPError(401, GENERIC_FAIL)  # 잠겨 있어도 같은 말·같은 코드(계정이 있는지 드러내지 않음)
        ok, row = self.check_password(username, password)
        if not ok:
            raise HTTPError(401, GENERIC_FAIL)  # 셈은 이미 더해 둠
        old = self.current_user(h)  # 로그인 전 세션이 있으면 지우고 새로(세션 고정 막기)
        with self.conn() as c:
            c.execute("DELETE FROM failures WHERE username = ?", (username,))
            if old:
                c.execute("DELETE FROM sessions WHERE token_hash = ?", (old["token_hash"],))
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)  # 256비트
            c.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, ?)", (token_hash(token), row[0], csrf, now, now))
        self.set_cookie(out, token)
        return 200, {"user": username, "role": row[2], "csrf": csrf}

    def do_logout(self, user, _p, _d, _h, out):
        with self.conn() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (user["token_hash"],))  # 서버 쪽에서 세션을 없앰
        self.set_cookie(out, "", max_age=0)
        return 200, {"ok": True}

    def do_me(self, user, *_):
        return 200, {"user": user["username"], "role": user["role"], "csrf": user["csrf"]}

    def do_list_notes(self, user, *_):
        with self.conn() as c:
            if user["role"] == "admin":
                rows = c.execute("SELECT n.id, n.title, u.username FROM notes n JOIN users u ON u.id = n.owner_id ORDER BY n.id").fetchall()
            else:
                rows = c.execute("SELECT n.id, n.title, u.username FROM notes n JOIN users u ON u.id = n.owner_id "
                                 "WHERE n.owner_id = ? ORDER BY n.id", (user["id"],)).fetchall()
        return 200, {"notes": [{"id": i, "title": t, "owner": o} for i, t, o in rows]}

    @staticmethod
    def note_fields(data: dict) -> tuple[str, str]:
        title, body = data.get("title"), data.get("body", "")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            raise HTTPError(400, "title은 1~100자 글자")
        if not isinstance(body, str) or len(body) > 10_000:
            raise HTTPError(400, "body는 10,000자 이하 글자")
        return title.strip(), body

    def do_create_note(self, user, _p, data, *_):
        title, body = self.note_fields(data)
        with self.conn() as c:
            nid = c.execute("INSERT INTO notes (owner_id, title, body) VALUES (?, ?, ?)", (user["id"], title, body)).lastrowid
        return 201, {"id": nid}

    def own_note(self, user, nid: str, admin_ok: bool):
        """요청마다 그 메모의 주인인지 확인(IDOR 막기). 남의 메모는 있는지도 알리지 않고 404."""
        with self.conn() as c:
            row = c.execute("SELECT id, owner_id, title, body FROM notes WHERE id = ?", (int(nid),)).fetchone()
        if row is None or (row[1] != user["id"] and not (admin_ok and user["role"] == "admin")):
            raise HTTPError(404, "없는 메모")
        return row

    def do_get_note(self, user, p, *_):
        row = self.own_note(user, p[0], admin_ok=True)
        return 200, {"id": row[0], "title": row[2], "body": row[3]}

    def do_update_note(self, user, p, data, *_):
        self.own_note(user, p[0], admin_ok=False)  # 고치기는 주인만(관리자도 남의 글은 고치지 않음 — 이 도구의 선택)
        title, body = self.note_fields(data)
        with self.conn() as c:
            c.execute("UPDATE notes SET title = ?, body = ? WHERE id = ?", (title, body, int(p[0])))
        return 200, {"id": int(p[0])}

    def do_delete_note(self, user, p, *_):
        self.own_note(user, p[0], admin_ok=True)
        with self.conn() as c:
            c.execute("DELETE FROM notes WHERE id = ?", (int(p[0]),))
        return 204, {}

    def do_list_users(self, *_):
        with self.conn() as c:
            rows = c.execute("SELECT username, role FROM users ORDER BY id").fetchall()
        return 200, {"users": [{"username": u, "role": r} for u, r in rows]}  # 비밀번호 해시는 내보내지 않음

    def do_create_user(self, _user, _p, data, *_):
        uid = self.add_user(str(data.get("username", "")), str(data.get("password", "")), str(data.get("role", "member")))
        return 201, {"id": uid}


def make_server(app: App, port: int = 0) -> http.server.ThreadingHTTPServer:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self):
            length = self.headers.get("Content-Length") or "0"
            if not re.fullmatch(r"[0-9]{1,12}", length):  # 숫자가 아니거나 음수면 연결을 끊지 않고 400(검토 L-2)
                status, headers, raw = app.respond(400, {"error": "Content-Length가 올바르지 않음"})
                self.close_connection = True  # 읽지 않은 본문이 다음 요청으로 섞이지 않게
            else:
                n = int(length)
                body = self.rfile.read(min(n, MAX_BODY + 1))
                if n > MAX_BODY:
                    self.close_connection = True
                status, headers, raw = app.handle(self.command, self.path, dict(self.headers.items()), body)
            self.send_response_only(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        do_GET = do_POST = do_PUT = do_DELETE = _serve

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    app.origin = app.origin or f"http://127.0.0.1:{server.server_address[1]}"
    app.dummy_hash()  # 미리 만들어 둠
    return server


# ---------------------------------------------------------------- 시연

class Client:
    """http.client로 한 사용자처럼 요청한다(쿠키·CSRF 토큰을 기억)."""

    def __init__(self, port: int, origin: str):
        import http.client
        self.http, self.port, self.origin, self.cookie, self.csrf = http.client, port, origin, "", ""

    def call(self, method: str, path: str, data=None, csrf: bool = True, extra: dict | None = None):
        conn = self.http.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Content-Type": "application/json", "Origin": self.origin}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if csrf and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        headers.update(extra or {})
        conn.request(method, path, body=json.dumps(data).encode("utf-8") if data is not None else None, headers=headers)
        r = conn.getresponse()
        raw = r.read()
        set_cookie = r.getheader("Set-Cookie")
        conn.close()
        if set_cookie:
            self.cookie = set_cookie.split(";", 1)[0]
        body = json.loads(raw) if raw else {}
        if isinstance(body, dict) and "csrf" in body:
            self.csrf = body["csrf"]
        return r.status, body


def demo(work: Path) -> list[tuple[str, int, int, str]]:
    """(장면, 기대 코드, 실제 코드, 짧은 결과). 가짜 시계로 시간 제한도 본다."""
    clock = [1_800_000_000.0]
    app = App(str(work / "demo.db"), clock=lambda: clock[0], scrypt_n=2 ** 14)  # 시연은 빠르게(시험이 기본값 2^17을 따로 봄)
    app.add_user("admin_kim", "admin practice 1234", "admin")
    app.add_user("member_lee", "lee practice 1234", "member")
    app.add_user("member_park", "park practice 5678", "member")
    server = make_server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port, origin = server.server_address[1], app.origin
    lee, park, adm, anon = (Client(port, origin) for _ in range(4))
    rows = []

    def step(label, client, method, path, data=None, want=200, **kw):
        status, body = client.call(method, path, data, **kw)
        short = body.get("error") if isinstance(body, dict) and "error" in body else (
            f"메모 {len(body['notes'])}개" if isinstance(body, dict) and "notes" in body else
            json.dumps({k: (f"(토큰 {len(v)}자)" if k == "csrf" else v) for k, v in body.items()}, ensure_ascii=False)
            if isinstance(body, dict) and body else "-")  # 토큰 값은 보이지 않게(실행마다 달라짐)
        rows.append((label, want, status, short))
        return body

    try:
        step("익명이 메모 목록", anon, "GET", "/api/notes", want=401)
        step("없는 아이디로 로그인", anon, "POST", "/api/login", {"username": "nobody", "password": "x" * 10}, want=401)
        step("틀린 비밀번호로 로그인", anon, "POST", "/api/login", {"username": "member_lee", "password": "wrong guess 1"}, want=401)
        step("lee 로그인", lee, "POST", "/api/login", {"username": "member_lee", "password": "lee practice 1234"})
        note = step("lee 메모 만들기", lee, "POST", "/api/notes", {"title": "회의 준비", "body": "자료 모으기"}, want=201)
        step("park 로그인", park, "POST", "/api/login", {"username": "member_park", "password": "park practice 5678"})
        step("park가 lee 메모 읽기", park, "GET", f"/api/notes/{note['id']}", want=404)
        step("park가 lee 메모 고치기", park, "PUT", f"/api/notes/{note['id']}", {"title": "가로채기"}, want=404)
        step("park가 사용자 목록", park, "GET", "/api/users", want=403)
        step("CSRF 토큰 없이 lee 메모 만들기", lee, "POST", "/api/notes", {"title": "x"}, want=403, csrf=False)
        step("다른 출처(Origin)에서 lee 메모 지우기", lee, "DELETE", f"/api/notes/{note['id']}", want=403,
             extra={"Origin": "https://evil.example"})
        step("다른 사이트(Sec-Fetch-Site)에서 요청", lee, "POST", "/api/notes", {"title": "x"}, want=403, extra={"Sec-Fetch-Site": "cross-site"})
        step("SQL 끼워 넣기로 로그인", anon, "POST", "/api/login", {"username": "member_lee' --", "password": "x"}, want=401)
        step("관리자 로그인", adm, "POST", "/api/login", {"username": "admin_kim", "password": "admin practice 1234"})
        step("관리자가 모든 메모 목록", adm, "GET", "/api/notes")
        step("관리자가 lee 메모 고치기", adm, "PUT", f"/api/notes/{note['id']}", {"title": "관리자 수정"}, want=404)
        step("관리자가 사용자 만들기", adm, "POST", "/api/users", {"username": "member_choi", "password": "choi practice 1234"}, want=201)
        clock[0] += IDLE + 1
        step("16분 쉬고 lee 메모 목록", lee, "GET", "/api/notes", want=401)
        step("lee 다시 로그인", lee, "POST", "/api/login", {"username": "member_lee", "password": "lee practice 1234"})
        step("lee 로그아웃", lee, "POST", "/api/logout")
        step("로그아웃한 쿠키로 메모 목록", lee, "GET", "/api/notes", want=401)
        for i in range(5):
            step(f"park 비밀번호 틀림 {i + 1}번째", anon, "POST", "/api/login", {"username": "member_park", "password": "wrong"}, want=401)
        step("잠긴 동안 맞는 비밀번호", anon, "POST", "/api/login", {"username": "member_park", "password": "park practice 5678"}, want=401)
        clock[0] += MAX_LOCK
        step("잠금이 풀린 뒤 맞는 비밀번호", anon, "POST", "/api/login", {"username": "member_park", "password": "park practice 5678"})
    finally:
        server.shutdown()
        server.server_close()
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="crudapp.py", description="로그인·권한이 있는 CRUD 데모")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("db")
    i.add_argument("--admin", required=True)
    s = sub.add_parser("serve")
    s.add_argument("db")
    s.add_argument("--port", type=int, default=8000)
    sub.add_parser("demo")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "init":
            password = os.environ.get("CRUD_ADMIN_PASSWORD", "")  # 명령줄 인자는 기록에 남으므로 환경 변수로
            if not password:
                raise InputError("환경 변수 CRUD_ADMIN_PASSWORD에 관리자 비밀번호를 넣고 다시 실행")
            app = App(args.db)
            app.add_user(args.admin, password, "admin")
            print(f"만듦: {Path(args.db).name} - 관리자 {args.admin}")
            return 0
        if args.cmd == "serve":
            if not Path(args.db).exists():
                raise InputError(f"DB가 없음: {args.db} - 먼저 init")
            app = App(args.db)
            server = make_server(app, args.port)
            print(f"{app.origin}/api/... (실습용 - 운영에 쓰지 말 것, Ctrl+C로 끝냄)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0
        if args.cmd == "demo":
            with tempfile.TemporaryDirectory(prefix="sw005-") as tmp:
                rows = demo(Path(tmp))
            width = max(len(r[0]) for r in rows)
            bad = 0
            for label, want, got, short in rows:
                mark = "OK" if want == got else "다름"
                bad += want != got
                print(f"  {label:<{width}}  기대 {want} · 실제 {got} {mark} · {short}")
            print(f"결과: 장면 {len(rows)}개 · 기대와 다름 {bad}개")
            return 0 if bad == 0 else 1
    except (InputError, HTTPError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    except sqlite3.Error as e:
        print(f"입력 오류: DB({e})", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
