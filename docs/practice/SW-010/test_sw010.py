"""SW-010 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_sw010"""
from __future__ import annotations

import json
import secrets
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from collections import Counter
from contextlib import closing
from pathlib import Path

import mockpay
import shop as sp

T0 = 1_800_000_000


class Clock:
    def __init__(self, t: float = T0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def make(case: unittest.TestCase, clock=None):
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    case.addCleanup(tmp.cleanup)
    clock = clock or Clock()
    secret = secrets.token_bytes(32)  # 웹훅 비밀은 실행할 때 만듦(저장소에 두지 않음)
    pay = mockpay.MockPay(secret, clock)
    s = sp.Shop(str(Path(tmp.name) / "shop.db"), secret, pay, clock)
    s.add_product("mug", "머그잔", 12345, 5)
    s.add_product("tee", "티셔츠", 19900, 10)
    s.add_product("pen", "볼펜", 1500, 100)
    return s, pay, clock


def stock(s: sp.Shop, pid: str) -> int:
    return next(p["stock"] for p in s.products() if p["id"] == pid)


def err(fn, *a):
    try:
        fn(*a)
    except sp.ApiError as e:
        return e.status, e.message
    return None


ONE_MUG = {"items": [{"product_id": "mug", "qty": 1}]}


class Money(unittest.TestCase):
    def test_integer_won_and_half_up(self):
        self.assertEqual(sp.won_percent(12345, 10), 1235)  # 1234.5원 → 1235원(0.5원은 올림)
        self.assertEqual(sp.won_percent(12344, 10), 1234)
        self.assertEqual(sp.won_percent(24690, 10), 2469)
        s, _, _ = make(self)
        with closing(s.connect()) as c:
            q = s.quote(c, {"items": [{"product_id": "mug", "qty": 1}], "coupon": "TEN"})
            self.assertEqual((q["subtotal"], q["discount"], q["total"]), (12345, 1235, 11110))
            q = s.quote(c, {"items": [{"product_id": "pen", "qty": 1}], "coupon": "W3000"})
            self.assertEqual(q["total"], 0)  # 정액 할인은 합계를 넘지 않음
            self.assertTrue(all(type(v) is int for v in (q["subtotal"], q["discount"], q["total"])))

    def test_add_product_rejects_non_integer(self):
        s, _, _ = make(self)
        for price, stk in ((1000.5, 5), (True, 5), (-1, 5), (1000, 2.0), ("1000", 5)):
            with self.subTest(price=price, stock=stk):
                self.assertRaises(ValueError, s.add_product, "x", "엑스", price, stk)
        with s.tx() as c:  # 함수를 거치지 않아도 표 제약이 막음(INTEGER 열의 실수는 REAL로 저장되므로 typeof로 확인)
            self.assertRaises(sp.sqlite3.IntegrityError, c.execute, "INSERT INTO products VALUES('y', 'y', 1000.5, 1)")

    def test_body_rules(self):
        s, _, _ = make(self)
        bad = [{"items": [{"product_id": "mug", "qty": 2.0}]}, {"items": [{"product_id": "mug", "qty": True}]},
               {"items": [{"product_id": "mug", "qty": 0}]}, {"items": [{"product_id": "mug", "qty": 100}]},
               {"items": [{"product_id": "mug", "qty": 1}], "total": 1}, {"items": [{"product_id": "mug", "qty": 1, "price": 1}]},
               {"items": [{"product_id": "nope", "qty": 1}]}, {"items": [{"product_id": "mug", "qty": 1}, {"product_id": "mug", "qty": 1}]},
               {"items": []}, {"items": [{"product_id": "mug", "qty": 1}], "coupon": "FREE"}, ["mug"]]
        with closing(s.connect()) as c:
            for body in bad:
                with self.subTest(body=body):
                    self.assertEqual(err(s.quote, c, body)[0], 400)
        self.assertIn("가격·합계는 서버가 정함", err(s.create_order, {**ONE_MUG, "total": 1}, "k1")[1])


class Idempotency(unittest.TestCase):
    def test_retry_returns_saved_response(self):
        s, pay, _ = make(self)
        a = s.create_order(ONE_MUG, "key-1")
        b = s.create_order({"items": [{"qty": 1, "product_id": "mug"}]}, "key-1")  # 키 순서가 달라도 같은 내용
        self.assertEqual((a[0], a[2], b[0], b[2]), (201, False, 201, True))
        self.assertEqual(a[1], b[1])
        self.assertEqual((s.count("orders"), stock(s, "mug"), len(pay.payments)), (1, 4, 1))

    def test_key_rules_400_422_409(self):
        s, _, _ = make(self)
        self.assertEqual(err(s.create_order, ONE_MUG, None)[0], 400)
        self.assertEqual(err(s.create_order, ONE_MUG, "x" * 256)[0], 400)
        s.create_order(ONE_MUG, "key-1")
        self.assertEqual(err(s.create_order, {"items": [{"product_id": "mug", "qty": 2}]}, "key-1")[0], 422)
        with s.tx() as c:  # 처리하다 멈춘 요청(예: 2단계 전에 프로세스가 죽음)을 흉내
            c.execute("INSERT INTO idempotency(key, fingerprint, state, created_at) VALUES(?,?,?,?)",
                      ("key-2", sp.fingerprint(ONE_MUG), "processing", 0))
        self.assertEqual(err(s.create_order, ONE_MUG, "key-2")[0], 409)
        self.assertEqual(err(s.create_order, {"items": [{"product_id": "nope", "qty": 1}]}, "key-3")[0], 400)
        self.assertEqual(s.create_order(ONE_MUG, "key-3")[0], 201)  # 검증 실패는 저장하지 않음 → 본문을 고쳐 같은 키로 다시

    def test_provider_failure_saved(self):
        s, pay, _ = make(self)
        pay.fail_next = True
        a = s.create_order(ONE_MUG, "key-1")
        b = s.create_order(ONE_MUG, "key-1")
        self.assertEqual((a[0], b[0], b[2]), (502, 502, True))
        self.assertEqual(len(pay.payments), 0)  # 재시도에서 결제 회사를 다시 부르지 않음(저장한 답)


class Concurrency(unittest.TestCase):
    def run_threads(self, fn, n: int) -> list:
        out, gate = [None] * n, threading.Barrier(n)

        def work(i):
            gate.wait()
            try:
                out[i] = fn(i)[0]
            except sp.ApiError as e:
                out[i] = e.status

        ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        return out

    def test_no_oversell(self):
        s, _, _ = make(self)
        codes = self.run_threads(lambda i: s.create_order(ONE_MUG, f"k{i}"), 20)
        self.assertEqual(Counter(codes), Counter({201: 5, 409: 15}))
        self.assertEqual((stock(s, "mug"), s.count("orders")), (0, 5))

    def test_same_key_at_once_makes_one_order(self):
        s, pay, _ = make(self)
        codes = self.run_threads(lambda i: s.create_order(ONE_MUG, "same"), 10)
        self.assertTrue(set(codes) <= {201, 409})
        self.assertEqual((s.count("orders"), len(pay.payments), stock(s, "mug")), (1, 1, 4))


class Webhook(unittest.TestCase):
    def order_and_event(self, outcome="succeeded", **kw):
        s, pay, clock = make(self)
        _, resp, _ = s.create_order(ONE_MUG, "key-1")
        return s, pay, clock, resp["payment"]["id"], pay.event(resp["payment"]["id"], outcome, **kw)

    def test_signature_and_time(self):
        s, pay, clock, pid, ev = self.order_and_event()
        body, header = pay.signed(ev)
        cases = {"다른 비밀": pay.signed(ev, secret=b"other-secret"), "본문 바꿈": (body.replace(b"12345", b"1"), header),
                 "301초 전": pay.signed(ev, t=int(clock()) - 301), "301초 뒤": pay.signed(ev, t=int(clock()) + 301),
                 "머리글 없음": (body, ""), "다시 직렬화한 본문": (json.dumps(json.loads(body), separators=(",", ":")).encode(), header)}
        for label, (b, h) in cases.items():
            with self.subTest(label=label):
                self.assertEqual(err(s.handle_webhook, b, h)[0], 400)
        self.assertEqual(s.count("events"), 0)
        t, sig = header.split(",")
        two = f"{t},v1={'0' * 64},{sig}"  # 서명이 여럿이면 하나만 맞아도 됨(비밀 교체 기간)
        self.assertEqual(s.handle_webhook(body, two), (200, {"received": True, "result": "paid"}))
        self.assertEqual(s.order("ord_0001")["status"], "paid")

    def test_duplicate_and_out_of_order(self):
        s, pay, _, pid, ok = self.order_and_event()
        old_fail = pay.event(pid, "failed")  # 먼저 만들어졌지만 늦게 도착한 실패
        self.assertEqual(s.handle_webhook(*pay.signed(ok))[1]["result"], "paid")
        self.assertEqual(s.handle_webhook(*pay.signed(ok)), (200, {"received": True, "duplicate": True}))
        self.assertEqual(s.handle_webhook(*pay.signed(old_fail))[1]["result"], "ignored:paid")
        self.assertEqual((s.order("ord_0001")["status"], s.count("events")), ("paid", 2))

    def test_failed_then_retry_and_amount_mismatch(self):
        s, pay, _, pid, fail = self.order_and_event("failed")
        self.assertEqual(s.handle_webhook(*pay.signed(fail))[1]["result"], "payment_failed")
        self.assertEqual(s.handle_webhook(*pay.signed(pay.event(pid, "succeeded")))[1]["result"], "paid")
        s, pay, _, pid, cheap = self.order_and_event(amount=1)
        self.assertEqual(s.handle_webhook(*pay.signed(cheap))[1]["result"], "needs_review:amount-mismatch")
        self.assertEqual(s.order("ord_0001")["status"], "needs_review")
        s, pay, _, pid, ok = self.order_and_event()
        s.handle_webhook(*pay.signed(ok))
        late = s.handle_webhook(*pay.signed(pay.event(pid, "succeeded", amount=1)))[1]["result"]  # 결제된 뒤 금액이 다른 성공(새 이벤트)
        self.assertEqual((late, s.order("ord_0001")["status"]), ("ignored:amount-mismatch:paid", "paid"))

    def test_expiry_releases_stock_and_late_success(self):
        s, pay, clock, pid, ok = self.order_and_event()
        self.assertEqual(stock(s, "mug"), 4)
        clock.t += 899
        self.assertEqual(s.expire_orders(), [])
        clock.t += 2
        self.assertEqual(s.expire_orders(), ["ord_0001"])
        self.assertEqual((stock(s, "mug"), s.order("ord_0001")["status"]), (5, "expired"))
        self.assertEqual(s.handle_webhook(*pay.signed(ok))[1]["result"], "needs_refund")


def wsgi(s: sp.Shop, method: str, path: str, body: bytes = b"", **headers) -> tuple[str, dict, dict]:
    import io
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "wsgi.input": io.BytesIO(body), **headers}
    got = {}
    out = b"".join(s.app(env, lambda status, hdrs: got.update(status=status, headers=dict(hdrs))))
    return got["status"], json.loads(out), got["headers"]


class Http(unittest.TestCase):
    def test_input_bounds(self):
        s, pay, clock = make(self)
        body = json.dumps(ONE_MUG).encode()
        for cl in ("-1", "abc", "1.5", "\u0661"):
            with self.subTest(cl=cl):
                status, data, _ = wsgi(s, "POST", "/orders", body, CONTENT_LENGTH=cl, HTTP_IDEMPOTENCY_KEY="k")
                self.assertTrue(status.startswith("400"), (cl, status))
        self.assertTrue(wsgi(s, "POST", "/orders", b"x" * 70000, CONTENT_LENGTH="70000")[0].startswith("413"))
        t = int(clock())
        for header in (f"t={t},v1=\u00e9", f"t=\u0661\u0662,v1={'0' * 64}", f"t={t},v1={'0' * 63}"):
            with self.subTest(header=header):
                status, data, hdrs = wsgi(s, "POST", "/webhooks/mockpay", b"{}", CONTENT_LENGTH="2", HTTP_MOCKPAY_SIGNATURE=header)
                self.assertTrue(status.startswith("400"), (header, status, data))
                self.assertEqual(hdrs.get("X-Content-Type-Options"), "nosniff")


    def test_end_to_end(self):
        s, pay, _ = make(self)
        server, thread = sp.serve(s)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}"

        def call(method, path, body=None, headers=None):
            data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
            req = urllib.request.Request(url + path, data=data, method=method, headers=headers or {})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read()), dict(r.headers)
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read()), dict(e.headers)

        a = call("POST", "/orders", ONE_MUG, {"Idempotency-Key": "web-1", "Content-Type": "application/json"})
        b = call("POST", "/orders", ONE_MUG, {"Idempotency-Key": "web-1", "Content-Type": "application/json"})
        self.assertEqual((a[0], b[0], b[2].get("Idempotent-Replayed")), (201, 201, "true"))
        self.assertEqual(a[1]["order"]["id"], b[1]["order"]["id"])
        self.assertEqual(call("POST", "/orders", ONE_MUG)[0], 400)
        self.assertEqual(call("POST", "/orders", b"{not json", {"Idempotency-Key": "web-2"})[0], 400)
        ev = pay.event(a[1]["payment"]["id"], "succeeded")
        flaky = iter([503])

        def send(body, header):  # 첫 전달은 상점에 닿기 전에 실패한 것처럼(503) — 결제 회사가 다시 보냄
            code = next(flaky, None)
            return code if code else call("POST", "/webhooks/mockpay", body, {"Mockpay-Signature": header})[0]

        self.assertEqual(pay.deliver(ev, send), [503, 200])
        self.assertEqual(pay.deliver(ev, send), [200])  # 같은 이벤트를 또 보내도 200(한 번만 처리)
        self.assertEqual(call("GET", "/orders/ord_0001")[1]["status"], "paid")
        bad = call("POST", "/webhooks/mockpay", b'{"id": "evt_x"}', {"Mockpay-Signature": "t=1,v1=00"})
        self.assertEqual(bad[0], 400)
        self.assertEqual(call("GET", "/orders/none")[0], 404)


if __name__ == "__main__":
    unittest.main()
