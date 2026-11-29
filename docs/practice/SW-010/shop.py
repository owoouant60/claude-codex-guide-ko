"""작은 상점 API와 모의 결제 연동 (가이드 SW-010 실습 자료, MIT — docs/practice/LICENSE).

표준 라이브러리만 쓴다: sqlite3(저장), wsgiref(HTTP — 참조 구현이라 운영용 아님), hmac(웹훅 서명).

- 돈은 원 단위 정수로만 다룬다(float 금지). 할인율 계산은 Decimal + ROUND_HALF_UP(0.5원은 올림)으로 정한 뒤 정수로.
- 가격은 서버가 상품 표에서 정한다. 요청 본문에 가격·합계 같은 모르는 필드가 있으면 거절한다.
- 주문 만들기(POST /orders)는 Idempotency-Key 머리글이 꼭 있어야 한다.
  같은 키 + 같은 본문 → 저장한 응답을 그대로, 같은 키 + 다른 본문 → 422, 같은 키를 아직 처리 중 → 409, 키 없음 → 400.
- 재고는 거래(BEGIN IMMEDIATE) 안에서 'stock >= 수량'일 때만 줄인다 — 동시에 주문이 몰려도 더 팔지 않는다.
- 결제 결과는 웹훅으로만 믿는다: 서명(HMAC-SHA256, '시각.본문 원문'), 시각 허용 범위(기본 ±300초),
  같은 이벤트는 한 번만, 늦게 온 옛 이벤트(paid 뒤의 failed)는 무시, 금액·통화가 주문과 다르면 결제 완료로 보지 않는다.
- 결제를 기다리는 주문은 만료되면 재고를 돌려준다. 만료 뒤에 성공이 오면 '환불 필요'로 둔다.
"""
from __future__ import annotations

import hashlib
import hmac
import http
import json
import re
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from decimal import ROUND_HALF_UP, Decimal
from wsgiref.simple_server import WSGIRequestHandler, make_server

SCHEMA = """
CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY, name TEXT NOT NULL,
    price INTEGER NOT NULL CHECK(typeof(price) = 'integer' AND price >= 0),
    stock INTEGER NOT NULL CHECK(typeof(stock) = 'integer' AND stock >= 0));  -- INTEGER 열도 실수는 REAL로 저장하므로 형까지 확인
CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, status TEXT NOT NULL, subtotal INTEGER NOT NULL,
    discount INTEGER NOT NULL, total INTEGER NOT NULL, currency TEXT NOT NULL, payment_id TEXT,
    created_at REAL NOT NULL, expires_at REAL NOT NULL, paid_at REAL);
CREATE TABLE IF NOT EXISTS order_items(order_id TEXT NOT NULL, product_id TEXT NOT NULL, qty INTEGER NOT NULL,
    unit_price INTEGER NOT NULL, PRIMARY KEY(order_id, product_id));
CREATE TABLE IF NOT EXISTS idempotency(key TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
    status INTEGER, body TEXT, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, type TEXT NOT NULL, received_at REAL NOT NULL, result TEXT);
"""
COUPONS = {"TEN": ("percent", 10), "W3000": ("fixed", 3000)}
CURRENCY = "KRW"
MAX_QTY = 99
MAX_ITEMS = 20
KEY_MAX = 255
MAX_BODY = 64 * 1024
OPEN = ("pending_payment", "payment_failed")
HEX64 = re.compile(r"[0-9a-f]{64}")
DIGITS = re.compile(r"[0-9]{1,12}")


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def won_percent(amount: int, percent: int) -> int:
    """정수 원 금액의 percent%를 1원 단위로(ROUND_HALF_UP — 0.5원은 올림). float는 쓰지 않는다."""
    return int((Decimal(amount) * Decimal(percent) / Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def fingerprint(body: dict) -> str:
    """멱등 키와 함께 저장할 요청 지문(키 순서·공백과 상관없이 같은 내용이면 같은 값)."""
    canon = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def sign(secret: bytes, raw_body: bytes, t: int) -> str:
    """서명 = HMAC-SHA256(비밀, '시각.' + 본문 원문 바이트)."""
    return hmac.new(secret, f"{t}.".encode("ascii") + raw_body, hashlib.sha256).hexdigest()


def parse_signature(header: str | None) -> tuple[int, list[str]]:
    t, sigs = None, []
    for part in (header or "").split(","):
        k, _, v = part.strip().partition("=")
        if k == "t" and DIGITS.fullmatch(v):  # ASCII 숫자만(str.isdigit은 다른 문자의 숫자도 받음)
            t = int(v)
        elif k == "v1" and HEX64.fullmatch(v):  # 16진 64자가 아닌 서명은 버림(형식 오류는 400)
            sigs.append(v)
    if t is None or not sigs:
        raise ApiError(400, "서명 머리글 형식이 틀림(t=시각,v1=서명 필요)")
    return t, sigs


class Shop:
    def __init__(self, path: str, webhook_secret: bytes, pay, clock=time.time, tolerance: int = 300, order_ttl: int = 900):
        self.path, self.secret, self.pay, self.clock = path, webhook_secret, pay, clock
        self.tolerance, self.order_ttl = tolerance, order_ttl
        with closing(self.connect()) as c:
            c.executescript(SCHEMA)

    def connect(self) -> sqlite3.Connection:
        # 자동 커밋(isolation_level=None)으로 열고, 거래는 BEGIN IMMEDIATE로 직접 연다. 잠겨 있으면 5초까지 기다림.
        return sqlite3.connect(self.path, timeout=5.0, isolation_level=None)

    @contextmanager
    def tx(self):
        c = self.connect()
        try:
            c.execute("BEGIN IMMEDIATE")  # 처음부터 쓰기 거래 — 다른 연결의 쓰기는 끝날 때까지 기다림
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    # ---------- 상품·금액 ----------
    def add_product(self, pid: str, name: str, price: int, stock: int) -> None:
        if type(price) is not int or price < 0 or type(stock) is not int or stock < 0:  # 1000.5원·True 같은 값은 거절
            raise ValueError("가격·재고는 0 이상의 정수(원 단위)여야 함")
        with self.tx() as c:
            c.execute("INSERT INTO products VALUES(?,?,?,?)", (pid, name, price, stock))

    def products(self) -> list[dict]:
        with closing(self.connect()) as c:
            return [dict(zip(("id", "name", "price", "stock"), r)) for r in c.execute("SELECT * FROM products ORDER BY id")]

    def quote(self, c: sqlite3.Connection, body) -> dict:
        if not isinstance(body, dict):
            raise ApiError(400, "본문은 JSON 객체여야 함")
        extra = set(body) - {"items", "coupon"}
        if extra:
            raise ApiError(400, f"알 수 없는 필드: {', '.join(sorted(extra))} — 가격·합계는 서버가 정함")
        items = body.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
            raise ApiError(400, f"items는 1~{MAX_ITEMS}개의 목록이어야 함")
        lines, seen = [], set()
        for it in items:
            if not isinstance(it, dict) or set(it) - {"product_id", "qty"}:
                raise ApiError(400, "항목은 product_id와 qty만 가짐")
            pid, qty = it.get("product_id"), it.get("qty")
            if not isinstance(pid, str) or pid in seen:
                raise ApiError(400, "product_id가 문자열이 아니거나 겹침")
            if type(qty) is not int or not 1 <= qty <= MAX_QTY:  # bool·float(2.0)·문자열은 거절
                raise ApiError(400, f"qty는 1~{MAX_QTY}의 정수여야 함")
            row = c.execute("SELECT price FROM products WHERE id = ?", (pid,)).fetchone()
            if row is None:
                raise ApiError(400, f"없는 상품: {pid}")
            seen.add(pid)
            lines.append((pid, qty, row[0]))
        subtotal = sum(q * p for _, q, p in lines)
        coupon = body.get("coupon")
        discount = 0
        if coupon is not None:
            if coupon not in COUPONS:
                raise ApiError(400, "없는 쿠폰")
            kind, value = COUPONS[coupon]
            discount = won_percent(subtotal, value) if kind == "percent" else min(value, subtotal)
        return {"lines": lines, "subtotal": subtotal, "discount": discount, "total": subtotal - discount}

    # ---------- 주문(멱등) ----------
    def create_order(self, body, key: str | None) -> tuple[int, dict, bool]:
        """(상태 코드, 응답 본문, 저장된 응답을 다시 준 것인가)."""
        if not key:
            raise ApiError(400, "Idempotency-Key 머리글이 필요함")
        if len(key) > KEY_MAX:
            raise ApiError(400, f"Idempotency-Key는 {KEY_MAX}자 이하")
        fp = fingerprint(body) if isinstance(body, dict) else hashlib.sha256(repr(body).encode()).hexdigest()
        now = self.clock()
        with self.tx() as c:  # 1단계: 키 잡기 + 재고 예약 + 주문 — 한 거래(실패하면 키도 함께 되돌림)
            row = c.execute("SELECT fingerprint, state, status, body FROM idempotency WHERE key = ?", (key,)).fetchone()
            if row is not None:
                if row[0] != fp:
                    raise ApiError(422, "같은 Idempotency-Key를 다른 본문에 다시 씀")
                if row[1] == "processing":
                    raise ApiError(409, "같은 Idempotency-Key의 요청을 아직 처리하는 중")
                return row[2], json.loads(row[3]), True
            c.execute("INSERT INTO idempotency(key, fingerprint, state, created_at) VALUES(?,?,?,?)", (key, fp, "processing", now))
            q = self.quote(c, body)
            for pid, qty, _ in q["lines"]:
                cur = c.execute("UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?", (qty, pid, qty))
                if cur.rowcount != 1:
                    raise ApiError(409, f"재고 부족: {pid}")
            oid = f"ord_{c.execute('SELECT COUNT(*) FROM orders').fetchone()[0] + 1:04d}"
            c.execute("INSERT INTO orders(id, status, subtotal, discount, total, currency, created_at, expires_at) "
                      "VALUES(?,?,?,?,?,?,?,?)", (oid, "pending_payment", q["subtotal"], q["discount"], q["total"], CURRENCY,
                                                  now, now + self.order_ttl))
            c.executemany("INSERT INTO order_items VALUES(?,?,?,?)", [(oid, pid, qty, price) for pid, qty, price in q["lines"]])
        # 2단계: 결제 회사 호출은 DB 거래 밖에서(오래 걸려도 다른 주문을 막지 않게). 결제 회사에도 멱등 키(주문 번호)를 줌.
        try:
            payment = self.pay.create_payment(oid, q["total"], CURRENCY, idempotency_key=oid)
            status, resp = 201, {"order": self.order(oid), "payment": {"id": payment["id"], "status": payment["status"]}}
            with self.tx() as c:
                c.execute("UPDATE orders SET payment_id = ? WHERE id = ?", (payment["id"], oid))
        except Exception as e:  # 결제 회사 오류도 응답을 저장해 같은 키의 재시도에 같은 답을 줌(주문은 만료되면 재고를 돌려줌)
            status, resp = 502, {"error": f"결제 회사 호출 실패({type(e).__name__})", "order_id": oid}
        resp = {**resp, "order": self.order(oid)} if status == 201 else resp
        with self.tx() as c:
            c.execute("UPDATE idempotency SET state = 'done', status = ?, body = ? WHERE key = ?",
                      (status, json.dumps(resp, ensure_ascii=False), key))
        return status, resp, False

    def order(self, oid: str) -> dict | None:
        with closing(self.connect()) as c:
            r = c.execute("SELECT id, status, subtotal, discount, total, currency, payment_id FROM orders WHERE id = ?", (oid,)).fetchone()
            if r is None:
                return None
            items = [{"product_id": p, "qty": q, "unit_price": u}
                     for p, q, u in c.execute("SELECT product_id, qty, unit_price FROM order_items WHERE order_id = ? ORDER BY product_id", (oid,))]
        return dict(zip(("id", "status", "subtotal", "discount", "total", "currency", "payment_id"), r)) | {"items": items}

    def count(self, table: str) -> int:
        assert table in ("orders", "events", "idempotency")
        with closing(self.connect()) as c:
            return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    # ---------- 웹훅 ----------
    def handle_webhook(self, raw: bytes, header: str | None) -> tuple[int, dict]:
        t, sigs = parse_signature(header)
        if abs(self.clock() - t) > self.tolerance:
            raise ApiError(400, f"서명 시각이 허용 범위(±{self.tolerance}초) 밖 — 다시 보낸(replay) 요청일 수 있음")
        expected = sign(self.secret, raw, t)
        if not any(hmac.compare_digest(expected, s) for s in sigs):  # 상수 시간 비교(== 대신)
            raise ApiError(400, "서명이 맞지 않음")
        try:
            ev = json.loads(raw.decode("utf-8"))
            eid, etype, data = ev["id"], ev["type"], ev["data"]
            if not (isinstance(eid, str) and isinstance(etype, str) and isinstance(data, dict)):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            raise ApiError(400, "이벤트 형식이 틀림") from None
        with self.tx() as c:
            cur = c.execute("INSERT OR IGNORE INTO events(id, type, received_at) VALUES(?,?,?)", (eid, etype, self.clock()))
            if cur.rowcount == 0:  # 같은 이벤트가 또 옴 — 다시 처리하지 않고 받았다고만 답함
                return 200, {"received": True, "duplicate": True}
            result = self.apply_event(c, etype, data)
            c.execute("UPDATE events SET result = ? WHERE id = ?", (result, eid))
        return 200, {"received": True, "result": result}

    def apply_event(self, c: sqlite3.Connection, etype: str, d: dict) -> str:
        row = c.execute("SELECT status, total, currency, payment_id FROM orders WHERE id = ?", (d.get("order_id"),)).fetchone()
        if row is None:
            return "unknown-order"
        status, total, currency, payment_id = row
        if d.get("payment_id") != payment_id:
            return "payment-mismatch"

        def move(new: str, **cols) -> str:
            sets = ", ".join(["status = ?"] + [f"{k} = ?" for k in cols])
            c.execute(f"UPDATE orders SET {sets} WHERE id = ?", (new, *cols.values(), d["order_id"]))
            return new

        if etype == "payment.succeeded":
            mismatch = d.get("amount") != total or d.get("currency") != currency
            if mismatch and status in OPEN:
                return move("needs_review") + ":amount-mismatch"  # 금액·통화가 다르면 결제 완료로 보지 않음(재고는 잡아 둔 채 사람이 처리)
            if mismatch:
                return f"ignored:amount-mismatch:{status}"  # 이미 정해진 상태(paid 등)는 되돌리지 않고 기록만
            if status in OPEN:
                return move("paid", paid_at=self.clock())
            if status == "expired":
                return move("needs_refund", paid_at=self.clock())  # 재고를 이미 돌려준 뒤의 성공 → 환불 필요
            return f"ignored:{status}"
        if etype == "payment.failed":
            if status == "pending_payment":
                return move("payment_failed")
            return f"ignored:{status}"  # paid 뒤에 늦게 온 실패 등 — 순서가 바뀐 이벤트
        return "ignored:type"

    # ---------- 만료 ----------
    def expire_orders(self) -> list[str]:
        now = self.clock()
        with self.tx() as c:
            ids = [r[0] for r in c.execute(
                f"SELECT id FROM orders WHERE status IN ({','.join('?' * len(OPEN))}) AND expires_at <= ?", (*OPEN, now))]
            for oid in ids:
                for pid, qty in c.execute("SELECT product_id, qty FROM order_items WHERE order_id = ?", (oid,)).fetchall():
                    c.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, pid))  # 예약한 재고를 돌려줌
                c.execute("UPDATE orders SET status = 'expired' WHERE id = ?", (oid,))
        return ids

    # ---------- HTTP(WSGI) ----------
    def app(self, environ, start_response):
        method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "")
        extra: list[tuple[str, str]] = []
        try:
            cl = environ.get("CONTENT_LENGTH") or "0"
            if not re.fullmatch(r"[0-9]+", cl):  # 음수(-1이면 끝까지 읽음)·숫자 아닌 길이는 400
                raise ApiError(400, "Content-Length가 0 이상의 정수가 아님")
            length = int(cl)
            if length > MAX_BODY:
                raise ApiError(413, "본문이 너무 큼")
            raw = environ["wsgi.input"].read(length) if length else b""
            if method == "POST" and path == "/orders":
                try:
                    body = json.loads(raw.decode("utf-8"))
                except ValueError:
                    raise ApiError(400, "본문이 JSON이 아님") from None
                status, data, replayed = self.create_order(body, environ.get("HTTP_IDEMPOTENCY_KEY"))
                if replayed:
                    extra.append(("Idempotent-Replayed", "true"))
            elif method == "POST" and path == "/webhooks/mockpay":
                status, data = self.handle_webhook(raw, environ.get("HTTP_MOCKPAY_SIGNATURE"))  # 서명은 받은 원문 바이트로 확인
            elif method == "GET" and path.startswith("/orders/"):
                data = self.order(path.rsplit("/", 1)[1])
                status, data = (200, data) if data else (404, {"error": "없는 주문"})
            elif method == "GET" and path == "/products":
                status, data = 200, {"products": self.products()}
            else:
                status, data = 404, {"error": "없는 경로"}
        except ApiError as e:
            status, data = e.status, {"error": e.message}
        except Exception as e:  # 처리하지 못한 예외도 JSON 500으로(내부 내용은 응답에 넣지 않음)
            status, data = 500, {"error": "서버 오류", "kind": type(e).__name__}
        start_response(f"{status} {http.HTTPStatus(status).phrase}",
                       [("Content-Type", "application/json; charset=utf-8"), ("X-Content-Type-Options", "nosniff"), *extra])
        return [json.dumps(data, ensure_ascii=False).encode("utf-8")]


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def serve(shop: Shop, port: int = 0):
    """127.0.0.1에만 여는 시험용 서버(wsgiref — 운영용 아님). (서버, 스레드)를 돌려준다."""
    server = make_server("127.0.0.1", port, shop.app, handler_class=QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def demo() -> int:
    """python shop.py — 임시 DB로 주문 → 같은 키로 재시도 → 결제 성공 웹훅 → 같은 웹훅 한 번 더."""
    import os
    import secrets
    import tempfile

    from mockpay import MockPay

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        secret = secrets.token_bytes(32)
        pay = MockPay(secret)
        s = Shop(os.path.join(tmp, "shop.db"), secret, pay)
        s.add_product("mug", "머그잔", 12345, 5)
        body = {"items": [{"product_id": "mug", "qty": 2}], "coupon": "TEN"}
        status, resp, _ = s.create_order(body, "demo-1")
        o = resp["order"]
        print(f"주문 {o['id']}: {status} · 소계 {o['subtotal']:,}원 - 할인 {o['discount']:,}원 = 합계 {o['total']:,}원 · 결제 {resp['payment']['id']}")
        status2, _, replayed = s.create_order(body, "demo-1")
        print(f"같은 Idempotency-Key로 다시: {status2}(저장한 응답={replayed}) · 주문 수 {s.count('orders')}")
        ev = pay.event(resp["payment"]["id"], "succeeded")
        code, out = s.handle_webhook(*pay.signed(ev))
        print(f"웹훅 {ev['type']}: {code} {out['result']} → 주문 상태 {s.order(o['id'])['status']}")
        code, out = s.handle_webhook(*pay.signed(ev))
        print(f"같은 웹훅 한 번 더: {code} 중복={out.get('duplicate', False)}")
    return 0


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(demo())
