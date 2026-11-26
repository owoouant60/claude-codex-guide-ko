"""SW-010 실습 실행기: 단위 테스트 → 돈 계산 → 멱등 키 → 재고 동시성(순진한 방식과 비교) → 웹훅 서명 →
중복·순서·금액 → 만료와 늦은 성공 → HTTP 끝에서 끝까지 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로와 포트 번호는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import json
import locale
import os
import platform
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mockpay  # noqa: E402
import shop as sp  # noqa: E402
from test_sw010 import ONE_MUG, Clock, stock  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []
PORTS: list[int] = []


def mask(s: str) -> str:
    for t in TMP_MARK:
        s = s.replace(t.replace("\\", "\\\\"), "<임시>").replace(t, "<임시>").replace(t.replace("\\", "/"), "<임시>")
    for port in PORTS:
        s = s.replace(f"127.0.0.1:{port}", "127.0.0.1:<포트>")
    return s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out.write(s + "\n")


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


def new_shop(base: Path, name: str, clock=None):
    clock = clock or Clock()
    secret = secrets.token_bytes(32)
    pay = mockpay.MockPay(secret, clock)
    s = sp.Shop(str(base / f"{name}.db"), secret, pay, clock)
    s.add_product("mug", "머그잔", 12345, 5)
    s.add_product("tee", "티셔츠", 19900, 10)
    s.add_product("pen", "볼펜", 1500, 100)
    return s, pay, clock


def attempt(fn, *a):
    try:
        r = fn(*a)
        return r[0], r[1]
    except sp.ApiError as e:
        return e.status, {"error": e.message}


def in_threads(fn, n: int) -> list:
    res, gate = [None] * n, threading.Barrier(n)

    def work(i):
        gate.wait()
        res[i] = attempt(fn, i)[0]

    ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return res


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# SW-010 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · SQLite {sqlite3.sqlite_version}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_sw010"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "12", "단위 테스트 12개 통과")

    with tempfile.TemporaryDirectory(prefix="sw010-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))

        log("")
        log("## 2. 돈 계산 - 원 단위 정수, 반올림은 정해서")
        log(f"  0.1 + 0.2 == 0.3 → {0.1 + 0.2 == 0.3} (float은 {0.1 + 0.2!r}) — 그래서 금액에 float을 쓰지 않음")
        half = Decimal(12345) * Decimal(10) / Decimal(100)
        even, up = int(half.quantize(Decimal(1))), sp.won_percent(12345, 10)
        log(f"  12,345원의 10% = {half}원 → Decimal 기본(ROUND_HALF_EVEN) {even}원 · 이 상점(ROUND_HALF_UP) {up}원")
        s, pay, clock = new_shop(base, "money")
        rows = []
        with sp.closing(s.connect()) as c:
            for body in ({"items": [{"product_id": "mug", "qty": 1}], "coupon": "TEN"},
                         {"items": [{"product_id": "mug", "qty": 2}, {"product_id": "tee", "qty": 1}], "coupon": "TEN"},
                         {"items": [{"product_id": "pen", "qty": 1}], "coupon": "W3000"}):
                q = s.quote(c, body)
                rows.append((q["subtotal"], q["discount"], q["total"]))
                log(f"  {json.dumps(body, ensure_ascii=False)} → 소계 {q['subtotal']:,} · 할인 {q['discount']:,} · 합계 {q['total']:,}")
            st, body = attempt(s.quote, c, {**ONE_MUG, "total": 1})
            log(f"  본문에 total을 넣으면 → {st} {body['error']}")
        expect(even == 1234 and up == 1235 and rows == [(12345, 1235, 11110), (44590, 4459, 40131), (1500, 1500, 0)] and st == 400,
               "반올림 규칙에 따라 1원이 달라짐(이 상점은 0.5원 올림), 정액 할인은 합계를 넘지 않음, 가격·합계는 본문에서 받지 않음")

        log("")
        log("## 3. 멱등 키(Idempotency-Key)")
        s, pay, clock = new_shop(base, "idem")
        steps = [("처음 요청(키 A)", ONE_MUG, "key-A"), ("같은 키·같은 본문으로 재시도", ONE_MUG, "key-A"),
                 ("같은 키·다른 본문(수량 2)", {"items": [{"product_id": "mug", "qty": 2}]}, "key-A"), ("키 없음", ONE_MUG, None),
                 ("256자 키", ONE_MUG, "x" * 256), ("없는 상품(키 B)", {"items": [{"product_id": "nope", "qty": 1}]}, "key-B"),
                 ("본문을 고쳐 같은 키 B로", ONE_MUG, "key-B")]
        got = []
        for label, body, key in steps:
            st, resp = attempt(s.create_order, body, key)
            got.append(st)
            what = resp.get("error") or f"주문 {resp['order']['id']} · 결제 {resp['payment']['id']}"
            log(f"  {label} → {st} {what}")
        with s.tx() as c:
            c.execute("INSERT INTO idempotency(key, fingerprint, state, created_at) VALUES(?,?,?,?)",
                      ("key-C", sp.fingerprint(ONE_MUG), "processing", 0))
        st, resp = attempt(s.create_order, ONE_MUG, "key-C")
        log(f"  (처리하다 멈춘 키 C를 흉내) 같은 키 C로 → {st} {resp['error']}")
        log(f"  주문 수 {s.count('orders')} · 결제 수 {len(pay.payments)} · 머그잔 재고 {stock(s, 'mug')}")
        expect(got == [201, 201, 422, 400, 400, 400, 201] and st == 409 and s.count("orders") == 2 and len(pay.payments) == 2,
               "재시도는 저장한 응답(주문 1개), 다른 본문 422, 키 없음·너무 긴 키 400, 처리 중 409, 검증 실패는 저장하지 않아 같은 키로 다시 가능")

        log("")
        log("## 4. 재고 동시성 - 재고 5개에 20명이 동시에 1개씩")
        naive_db = base / "naive.db"
        with sp.closing(sqlite3.connect(naive_db, isolation_level=None)) as c:
            c.execute("CREATE TABLE products(id TEXT PRIMARY KEY, stock INTEGER NOT NULL)")
            c.execute("INSERT INTO products VALUES('mug', 5)")
        sold = []

        def naive(i):  # 확인한 뒤 고치기(check-then-act): 읽고, 잠깐 다른 일, 계산한 값으로 덮어씀 — 거래 없음
            with sp.closing(sqlite3.connect(naive_db, timeout=5.0, isolation_level=None)) as c:
                left = c.execute("SELECT stock FROM products WHERE id='mug'").fetchone()[0]
                if left < 1:
                    return 409, None
                time.sleep(0.02)
                c.execute("UPDATE products SET stock = ? WHERE id='mug'", (left - 1,))
                sold.append(i)
                return 201, None

        naive_codes = in_threads(naive, 20)
        with sp.closing(sqlite3.connect(naive_db)) as c:
            naive_left = c.execute("SELECT stock FROM products").fetchone()[0]
        log(f"  순진한 방식(읽고 → 계산 → 덮어쓰기): 판매 {Counter(naive_codes)[201]}건, 남은 재고 {naive_left} → 실제로는 {Counter(naive_codes)[201] - 5}개를 더 팖")
        s, pay, clock = new_shop(base, "race")
        codes = in_threads(lambda i: s.create_order(ONE_MUG, f"k{i}"), 20)
        log(f"  이 상점(BEGIN IMMEDIATE + 'stock >= 수량'일 때만 줄임): {dict(sorted(Counter(codes).items()))}, 남은 재고 {stock(s, 'mug')}, 주문 {s.count('orders')}개")
        same = in_threads(lambda i: s.create_order({"items": [{"product_id": "tee", "qty": 1}]}, "same-key"), 10)
        log(f"  같은 키로 10번 동시에: {dict(sorted(Counter(same).items()))} → 티셔츠 주문 {sum(1 for o in range(1, s.count('orders') + 1) if s.order(f'ord_{o:04d}')['items'][0]['product_id'] == 'tee')}개, 티셔츠 재고 {stock(s, 'tee')}")
        expect(Counter(naive_codes)[201] > 5 and Counter(codes) == Counter({201: 5, 409: 15}) and stock(s, "mug") == 0
               and set(same) <= {201, 409} and stock(s, "tee") == 9,
               "순진한 방식은 재고보다 많이 팔지만, 거래 안의 조건부 차감은 정확히 5개만 팔고 같은 키 동시 요청은 주문 1개")

        log("")
        log("## 5. 웹훅 서명(HMAC-SHA256, '시각.본문 원문')과 시각 허용 범위(±300초)")
        s, pay, clock = new_shop(base, "sig")
        _, resp, _ = s.create_order(ONE_MUG, "key-1")
        pid = resp["payment"]["id"]
        ev = pay.event(pid, "succeeded")
        body, header = pay.signed(ev)
        t, sig = header.split(",")
        cases = [("다른 비밀로 서명", *pay.signed(ev, secret=b"other-secret")), ("본문의 금액을 바꿈", body.replace(b"12345", b"1"), header),
                 ("301초 전 시각", *pay.signed(ev, t=int(clock()) - 301)), ("301초 뒤 시각", *pay.signed(ev, t=int(clock()) + 301)),
                 ("서명 머리글 없음", body, ""), ("본문을 다시 직렬화(공백이 바뀜)", json.dumps(json.loads(body), separators=(",", ":")).encode(), header),
                 ("맞는 서명(v1 두 개 중 하나가 맞음)", body, f"{t},v1={'0' * 64},{sig}")]
        res = []
        for label, b, h in cases:
            st, r = attempt(s.handle_webhook, b, h)
            res.append(st)
            log(f"  {label} → {st} {r.get('error') or r.get('result')}")
        expect(res == [400] * 6 + [200] and s.order("ord_0001")["status"] == "paid",
               "비밀·본문·시각이 하나라도 다르면 400, 맞는 서명만 결제 완료(paid)")

        log("")
        log("## 6. 같은 이벤트 두 번, 순서가 바뀐 이벤트, 금액이 다른 이벤트")
        s, pay, clock = new_shop(base, "events")
        _, r1, _ = s.create_order(ONE_MUG, "e-1")
        _, r2, _ = s.create_order(ONE_MUG, "e-2")
        _, r3, _ = s.create_order(ONE_MUG, "e-3")
        old_fail = pay.event(r1["payment"]["id"], "failed")
        ok = pay.event(r1["payment"]["id"], "succeeded")
        seq = [("ord_0001 성공", ok), ("ord_0001 성공(같은 이벤트를 또 보냄)", ok), ("ord_0001 실패(먼저 만들어졌지만 늦게 도착)", old_fail),
               ("ord_0002 실패", pay.event(r2["payment"]["id"], "failed")), ("ord_0002 다시 결제해 성공", pay.event(r2["payment"]["id"], "succeeded")),
               ("ord_0003 성공인데 금액 1원", pay.event(r3["payment"]["id"], "succeeded", amount=1))]
        results = []
        for label, e in seq:
            st, r = s.handle_webhook(*pay.signed(e))
            results.append("duplicate" if r.get("duplicate") else r["result"])
            log(f"  {label} [{e['id']}] → {st} {results[-1]}")
        states = [s.order(f"ord_000{i}")["status"] for i in (1, 2, 3)]
        log(f"  주문 상태: {states} · 받은 이벤트 {s.count('events')}개")
        expect(results == ["paid", "duplicate", "ignored:paid", "payment_failed", "paid", "needs_review:amount-mismatch"]
               and states == ["paid", "paid", "needs_review"],
               "중복은 한 번만 처리, paid 뒤 늦은 실패는 무시, 실패 뒤 재결제 성공은 paid, 금액이 다르면 결제 완료로 보지 않음")

        log("")
        log("## 7. 결제를 기다리는 주문의 만료와 늦게 온 성공")
        s, pay, clock = new_shop(base, "expire")
        _, r1, _ = s.create_order({"items": [{"product_id": "mug", "qty": 2}]}, "x-1")
        log(f"  주문 직후 머그잔 재고 {stock(s, 'mug')}")
        clock.t += 899
        first = s.expire_orders()
        clock.t += 2
        second = s.expire_orders()
        log(f"  899초 뒤 만료 처리 → {first} · 901초 뒤 → {second}, 머그잔 재고 {stock(s, 'mug')}")
        st, r = s.handle_webhook(*pay.signed(pay.event(r1["payment"]["id"], "succeeded")))
        log(f"  만료 뒤 결제 성공 웹훅 → {st} {r['result']} (주문 상태 {s.order('ord_0001')['status']})")
        expect(first == [] and second == ["ord_0001"] and stock(s, "mug") == 5 and r["result"] == "needs_refund",
               "15분(900초)이 지나면 재고를 돌려주고, 그 뒤의 성공은 '환불 필요'로 둠")

        log("")
        log("## 8. HTTP 끝에서 끝까지(127.0.0.1의 wsgiref 서버)")
        s, pay, clock = new_shop(base, "http", clock=time.time)
        server, _ = sp.serve(s)
        port = server.server_address[1]
        PORTS.append(port)
        url = f"http://127.0.0.1:{port}"

        def call(method, path, body=None, headers=None):
            data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
            req = urllib.request.Request(url + path, data=data, method=method, headers=headers or {})
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.status, json.loads(resp.read()), dict(resp.headers)
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.loads(e.read()), dict(e.headers)

        try:
            hdr = {"Idempotency-Key": "web-1", "Content-Type": "application/json"}
            a = call("POST", "/orders", ONE_MUG, hdr)
            log(f"$ POST {url}/orders (Idempotency-Key: web-1) → {a[0]} 주문 {a[1]['order']['id']} 합계 {a[1]['order']['total']:,}원")
            b = call("POST", "/orders", ONE_MUG, hdr)
            log(f"$ 같은 요청을 다시 → {b[0]} Idempotent-Replayed: {b[2].get('Idempotent-Replayed')} 주문 {b[1]['order']['id']}")
            c_ = call("POST", "/orders", ONE_MUG)
            log(f"$ 키 없이 → {c_[0]} {c_[1]['error']}")
            ev = pay.event(a[1]["payment"]["id"], "succeeded")
            first_try = iter([503])

            def send(body, header):
                code = next(first_try, None)
                return code if code else call("POST", "/webhooks/mockpay", body, {"Mockpay-Signature": header})[0]

            d1 = pay.deliver(ev, send)
            d2 = pay.deliver(ev, send)
            log(f"$ 모의 결제 회사가 웹훅 전달(첫 시도 503 → 다시) → {d1} · 같은 이벤트를 또 → {d2}")
            g = call("GET", "/orders/ord_0001")
            log(f"$ GET {url}/orders/ord_0001 → {g[0]} 상태 {g[1]['status']} · 결제 {g[1]['payment_id']}")
            bad = call("POST", "/webhooks/mockpay", b'{"id": "evt_x"}', {"Mockpay-Signature": f"t={int(time.time())},v1={'0' * 64}"})
            log(f"$ 서명이 틀린 웹훅(시각은 지금) → {bad[0]} {bad[1]['error']}")
        finally:
            server.shutdown()
            server.server_close()
        expect(a[0] == 201 and b[0] == 201 and b[2].get("Idempotent-Replayed") == "true" and c_[0] == 400
               and d1 == [503, 200] and d2 == [200] and g[1]["status"] == "paid" and bad[0] == 400,
               "HTTP에서도 재시도는 같은 주문, 키 없음 400, 웹훅은 다시 보내도 한 번만 처리, 서명이 틀리면 400")

        log("")
        log("## 9. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("반올림을 기본(ROUND_HALF_EVEN)으로", "quantize(Decimal(1), rounding=ROUND_HALF_UP))", "quantize(Decimal(1)))",
             "test_sw010.Money.test_integer_won_and_half_up"),
            ("본문의 모르는 필드(가격·합계)를 받아들임", "        if extra:", "        if False:", "test_sw010.Money.test_body_rules"),
            ("멱등 키 없이도 주문을 받음", "        if not key:", "        if False:", "test_sw010.Idempotency.test_key_rules_400_422_409"),
            ("같은 키·다른 본문을 확인하지 않음(옛 응답을 줌)", "                if row[0] != fp:", "                if False:",
             "test_sw010.Idempotency.test_key_rules_400_422_409"),
            ("저장한 응답 대신 새로 처리", "                return row[2], json.loads(row[3]), True", "                pass",
             "test_sw010.Idempotency.test_retry_returns_saved_response"),
            ("재고 조건(stock >= 수량) 없이 줄임",
             '"UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?", (qty, pid, qty)',
             '"UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid)', "test_sw010.Concurrency.test_no_oversell"),
            ("서명 확인 끔", "        if not any(hmac.compare_digest(expected, s) for s in sigs):  # 상수 시간 비교(== 대신)",
             "        if False:", "test_sw010.Webhook.test_signature_and_time"),
            ("시각 허용 범위 확인 끔", "        if abs(self.clock() - t) > self.tolerance:", "        if False:",
             "test_sw010.Webhook.test_signature_and_time"),
            ("같은 이벤트를 다시 처리", "            if cur.rowcount == 0:  # 같은 이벤트가 또 옴 — 다시 처리하지 않고 받았다고만 답함",
             "            if False:", "test_sw010.Webhook.test_duplicate_and_out_of_order"),
            ("금액·통화 확인 끔", '            if d.get("amount") != total or d.get("currency") != currency:', "            if False:",
             "test_sw010.Webhook.test_failed_then_retry_and_amount_mismatch"),
            ("paid 뒤에 늦게 온 실패도 반영", '            if status == "pending_payment":\n                return move("payment_failed")',
             '            if status in ("pending_payment", "paid"):\n                return move("payment_failed")',
             "test_sw010.Webhook.test_duplicate_and_out_of_order"),
            ("만료 때 재고를 돌려주지 않음",
             '                    c.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, pid))  # 예약한 재고를 돌려줌',
             "                    pass", "test_sw010.Webhook.test_expiry_releases_stock_and_late_success"),
            ("웹훅 본문을 다시 직렬화해 서명 확인",
             '                status, data = self.handle_webhook(raw, environ.get("HTTP_MOCKPAY_SIGNATURE"))  # 서명은 받은 원문 바이트로 확인',
             '                status, data = self.handle_webhook(json.dumps(json.loads(raw), separators=(",", ":")).encode(), '
             'environ.get("HTTP_MOCKPAY_SIGNATURE"))', "test_sw010.Http.test_end_to_end"),
        ]
        src = (HERE / "shop.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_sw010.py", "mockpay.py"):
                shutil.copy(HERE / name, m_dir / name)
            assert src.count(old) == 1, label
            (m_dir / "shop.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError", "sqlite3."))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 10. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        code, text = run(["shop.py"], captured=True)
        log(f"$ (UTF-8 모드 없이) python shop.py   (종료 코드 {code}, {locale.getencoding()}로 읽음)\n{text}")
        expect(code == 0 and "중복=True" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 끝까지 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/SW-010/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
