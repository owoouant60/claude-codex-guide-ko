"""AI-014 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_ai014"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import random
import tempfile
import threading
import time
import unittest
from decimal import Decimal
from pathlib import Path

import llmguard
import mockapi
import scenario
from scenario import MODEL, FakeClock, payload


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.n = 0

    def ledger_path(self) -> Path:
        self.n += 1
        return self.base / f"ledger{self.n}.json"

    def setup_guard(self, script=None, clock=None, cap="5", api_kw=None, **kw):
        clock = clock or FakeClock()
        api = mockapi.MockApi(script=script, now=clock.now, **(api_kw or {}))
        guard = scenario.fake_guard(api, clock, self.ledger_path(), cap, **kw)
        return clock, api, guard

    def go(self, guard, p=None, **kw):
        p = p or payload()
        return guard.call(p, scenario.estimate(p), **kw)


class Cost(Base):
    def test_prices(self):
        m = 1_000_000
        self.assertEqual(llmguard.cost(MODEL, input=m), Decimal(4))
        self.assertEqual(llmguard.cost(MODEL, output=m), Decimal(20))
        self.assertEqual(llmguard.cost(MODEL, cache_read=m), Decimal("0.2"))
        self.assertEqual(llmguard.cost(MODEL, cache_write=m), Decimal(8))  # 기본은 1시간 쓰기
        self.assertEqual(llmguard.cost(MODEL, cache_write=m, cache_ttl="5m"), Decimal(5))
        self.assertEqual(llmguard.cost("claude-sonnet-5-5", input=m, output=m), Decimal(12))
        self.assertEqual(llmguard.cost(MODEL, input=1000, output=500), Decimal("0.014"))
        with self.assertRaises(llmguard.GuardError):
            llmguard.cost("claude-unknown", input=1)

    def test_haiku_long_prompt(self):
        h = "claude-haiku-5-5"
        self.assertEqual(llmguard.cost(h, input=100_000, output=1000), Decimal("0.0105"))  # 10만 이하: 낮은 가격
        # 입력 99,000 + 캐시 읽기 1,001 = 100,001 -> 요청 전체가 높은 가격(캐시 읽기도 프롬프트 길이에 듦)
        self.assertEqual(llmguard.cost(h, input=99_000, cache_read=1_001, output=1000), Decimal("0.05205005"))


class Pacing(Base):
    def test_even_spacing(self):
        clock, api, guard = self.setup_guard()
        plain = guard.send
        guard.send = lambda p: llmguard.Response(*(lambda r: (r.status, {k: v for k, v in r.headers.items()
                                                                            if not k.startswith("anthropic-ratelimit-")}, r.body))(plain(p)))
        for k in range(5):  # 남은 양 머리글이 오기 전(동시에 여러 개를 보낼 때)과 같은 상황: 간격만으로 지켜야 함
            self.go(guard, payload(f"문서 {k}"), est_output_tokens=64)
        self.assertEqual([round(t, 6) for t, _ in api.log], [0.0, 1.0, 2.0, 3.0, 4.0])  # 60 RPM -> 1초 간격
        self.assertEqual(api.statuses(), [200] * 5)
        raw = mockapi.MockApi(now=clock.now)  # 제한 없이 같은 순간에 3번
        self.assertEqual([raw.local_send(payload())[0] for _ in range(3)], [200, 429, 429])

    def test_http_burst(self):
        api = mockapi.MockApi(rpm=240)
        with mockapi.MockServer(api) as srv:
            naive = scenario.naive_burst(srv.url, 8)
        self.assertGreaterEqual(naive.count(429), 3)
        api = mockapi.MockApi(rpm=240)
        with mockapi.MockServer(api) as srv:
            statuses, _, guard = scenario.guarded_burst(srv.url, 8, self.ledger_path(), 240, 60_000, 12_000)
        self.assertEqual(statuses, [200] * 8)
        self.assertNotIn(429, api.statuses())

    def test_slots_keep_spacing(self):
        # 앞선 응답 4개가 같은 순간에 끝나도(동시 실행 자리가 한꺼번에 빔), 다음 요청들은 간격(0.1초)을 지켜 나간다
        sent, t0, lock = [], time.monotonic(), threading.Lock()

        def slow(p):
            with lock:
                sent.append(time.monotonic())
                k = len(sent)
            if k <= 4:
                time.sleep(max(0.0, t0 + 1.0 - time.monotonic()))
            return llmguard.Response(200, {}, {"usage": {"input_tokens": 5, "output_tokens": 10}})
        guard = llmguard.Guard(slow, MODEL, 600, 60_000, 12_000, llmguard.Ledger(self.ledger_path(), "5", llmguard.Clock()),
                               max_concurrency=4, rng=random.Random(14))
        threads = [threading.Thread(target=lambda: self.go(guard, est_output_tokens=64)) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        gaps = [b - a for a, b in zip(sent, sent[1:])]
        self.assertEqual(len(sent), 8)
        self.assertGreater(min(gaps), 0.07, [round(g, 3) for g in gaps])  # 60/600 = 0.1초 간격

    def test_itpm_cache_read_refund(self):
        clock, api, guard = self.setup_guard(api_kw={"itpm": 12_000}, itpm=12_000)
        big = payload("긴 문서 + 질문", cache_read=10_000)
        self.go(guard, big, est_output_tokens=64)
        self.go(guard, payload("다음 질문"), est_output_tokens=64)
        self.assertEqual(api.statuses(), [200, 200])
        self.assertLessEqual(guard.events[-1]["waited_s"], 1.0)  # 캐시 읽기 1만 토큰은 ITPM에 들지 않아 돌려받음
        self.assertEqual(guard.events[0]["cache_read"], 10_000)

    def test_otpm_estimate_adjust(self):
        clock, api, guard = self.setup_guard(api_kw={"otpm": 1200}, otpm=1200)
        for _ in range(2):
            self.go(guard, payload(max_tokens=2000, out=50))  # 출력 예상치를 주지 않음 -> 1,024로 예약
        self.assertLessEqual(guard.events[-1]["waited_s"], 2.6)  # 실제 50으로 맞춰 974를 돌려받음
        self.assertEqual(api.statuses(), [200, 200])
        with self.assertRaises(llmguard.GuardError):
            self.go(guard, payload(max_tokens=3000), est_output_tokens=2000)  # 출력 추정이 분당 한도보다 큼
        self.assertEqual(api.seq, 2)

    def test_header_sync(self):
        clock, api, guard = self.setup_guard(api_kw={"itpm": 1200}, itpm=1200)
        p = payload("가" * 400)
        est = scenario.estimate(p)
        api.buckets["input-tokens"].tokens = est + 5  # 다른 프로세스가 같은 한도를 거의 다 씀
        self.go(guard, p, est_output_tokens=64)
        self.go(guard, p, est_output_tokens=64)
        self.assertEqual(api.statuses(), [200, 200])  # 남은 양 머리글을 따라 기다렸으므로 429 없음
        self.assertGreater(guard.events[-1]["waited_s"], 5.0)


class Retry(Base):
    def test_retry_after_and_backoff(self):
        clock, api, guard = self.setup_guard(script=["rate:3", "overloaded", "overloaded"])
        self.go(guard, est_output_tokens=64)
        self.assertEqual(api.statuses(), [429, 529, 529, 200])
        waits = [e["wait_s"] for e in guard.events if e.get("decision") == "retry"]
        self.assertEqual(waits[0], 3.0)  # retry-after를 그대로
        self.assertTrue(0.5 <= waits[1] <= 1.0 and 1.0 <= waits[2] <= 2.0, waits)  # 지수 + 지터
        self.assertEqual(guard.events[-1]["attempt"], 4)
        for a in range(8):
            b = guard.backoff(a)
            self.assertTrue(min(8.0, 0.5 * 2 ** a) / 2 <= b <= min(8.0, 0.5 * 2 ** a) <= 8.0)

    def test_not_retried(self):
        for script, exc in ((["bad_request"], llmguard.ApiFailed), (["server_noretry"], llmguard.ApiFailed),
                            (["rate:120"], llmguard.RetryLater)):
            clock, api, guard = self.setup_guard(script=script)
            with self.assertRaises(exc, msg=script):
                self.go(guard)
            self.assertEqual(api.seq, 1, script)
        clock, api, guard = self.setup_guard(script=["overloaded"] * 4, max_retries=3)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)
        self.assertEqual(api.seq, 4)  # 처음 1번 + 다시 3번

        def down(_p):
            raise ConnectionRefusedError("모의: 연결 거부")
        clock = FakeClock()
        guard = llmguard.Guard(down, MODEL, 60, 60_000, 12_000, llmguard.Ledger(self.ledger_path(), "5", clock), clock=clock,
                               max_retries=2)
        with self.assertRaises(llmguard.ApiFailed) as cm:
            self.go(guard)
        self.assertIsNone(cm.exception.status)
        self.assertEqual([e["decision"] for e in guard.events], ["retry"] * 3)

    def test_spend_cap_stops_and_persists(self):
        clock, api, guard = self.setup_guard(script=["spend_cap"])
        with self.assertRaises(llmguard.SpendCapReached):
            self.go(guard)
        with self.assertRaises(llmguard.SpendCapReached):
            self.go(guard)  # 같은 Guard: 보내지 않음
        state = json.loads(guard.ledger.path.read_text(encoding="utf-8"))
        self.assertEqual(state["blocked"]["until"], "2026-12-01T00:00:00+00:00")
        again = llmguard.Guard(scenario.local_sender(api), MODEL, 60, 60_000, 12_000,
                               llmguard.Ledger(guard.ledger.path, "5", clock), clock=clock)
        with self.assertRaises(llmguard.SpendCapReached):
            self.go(again)  # 같은 장부로 새로 시작해도 보내지 않음
        self.assertEqual(api.seq, 1)
        clock.t += 2 * 86400  # 12월 1일 09:00 UTC
        self.go(again, est_output_tokens=64)
        self.assertEqual(api.seq, 2)

        clock, api, guard = self.setup_guard(script=["user_spend_limit"])
        with self.assertRaises(llmguard.SpendCapReached):
            self.go(guard)
        clock.t += 40 * 86400
        with self.assertRaises(llmguard.SpendCapReached):
            self.go(guard)  # 직접 정한 한도는 시간이 지나도 풀리지 않음
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(llmguard.main(["ledger", str(guard.ledger.path)]), 3)
            self.assertEqual(llmguard.main(["ledger", str(guard.ledger.path), "--unblock"]), 0)
        fresh = scenario.fake_guard(api, clock, guard.ledger.path)
        self.go(fresh, est_output_tokens=64)
        self.assertEqual(api.statuses(), [400, 200])

    def test_ramp_slowdown(self):
        clock, api, guard = self.setup_guard(script=["ramp"])
        for _ in range(33):
            self.go(guard, est_output_tokens=64)
        ok = [round(t, 6) for t, s in api.log if s == 200]
        gaps = [round(b - a, 6) for a, b in zip(ok, ok[1:])]
        self.assertEqual(ok[0], 2.0)  # retry-after 2초
        self.assertEqual(set(gaps[:29]), {2.0})  # 간격을 2배로
        self.assertEqual(gaps[-2:], [1.0, 1.0])  # 1분 뒤 한 단계 되돌림
        self.assertEqual(guard.slowdown, 1.0)

    def test_breaker_half_open_released_when_not_sent(self):
        # 닫힘 -> (서버 쪽 실패 5번) 열림 -> (30초) 반쯤 열림. 시험을 맡은 요청이 보내지 못하고 끝나도 다음 요청이 다시 시험한다
        clock, api, guard = self.setup_guard(script=["server"] * 5, max_retries=4, otpm=12_000)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)
        self.assertIsNotNone(guard.breaker.open_until)
        clock.t += 30
        with self.assertRaises(llmguard.BudgetExceeded):
            self.go(guard, payload(max_tokens=300_000))  # 최악 비용 $6 > 예산 $5 -> 보내지 않음
        with self.assertRaises(llmguard.GuardError):
            self.go(guard, payload(max_tokens=20_000), est_output_tokens=20_000)  # 출력 추정이 분당 한도보다 큼 -> 보내지 않음
        plain = guard.send

        def broken(p):
            guard.send = plain
            raise ValueError("모의: JSON이 아닌 200 응답")
        guard.send = broken
        with self.assertRaises(ValueError):
            self.go(guard)  # 보냈지만 결과를 읽지 못함
        self.assertEqual(api.seq, 5)  # 위 세 번은 모의 서버에 닿지 않음(마지막은 send 안에서 멈춤)
        self.go(guard, est_output_tokens=64)  # 다시 시험 -> 성공 -> 닫힘
        self.assertIsNone(guard.breaker.open_until)
        self.assertEqual(api.seq, 6)
        b = llmguard.Breaker(FakeClock(), threshold=1, cooldown=1)
        b.failure()
        b.clock.t += 1
        self.assertTrue(b.check())  # 시험 권한
        with self.assertRaises(llmguard.CircuitOpen) as cm:
            b.check()  # 시험 하나가 진행 중이면 다른 요청은 기다림
        self.assertIn("시험 요청", str(cm.exception))
        b.failure()  # 시험 실패 -> 다시 열림
        with self.assertRaises(llmguard.CircuitOpen):
            b.check()

    def test_breaker(self):
        clock, api, guard = self.setup_guard(script=["server"] * 5, max_retries=4)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)
        with self.assertRaises(llmguard.CircuitOpen):
            self.go(guard)
        self.assertEqual(api.seq, 5)
        clock.t += 30
        self.go(guard, est_output_tokens=64)  # 한 번 시험해 보고 성공 -> 닫힘
        self.assertIsNone(guard.breaker.open_until)

        clock, api, guard = self.setup_guard(script=["server"] * 6, max_retries=4)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)
        clock.t += 30
        with self.assertRaises(llmguard.CircuitOpen):
            self.go(guard)  # 시험한 요청도 실패 -> 다시 열림
        self.assertEqual(api.seq, 6)

        clock, api, guard = self.setup_guard(script=["server"] * 5 + ["bad_request"], max_retries=4)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)
        clock.t += 30
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard)  # 시험한 요청이 400 -> 서버는 답했으니 닫힘
        self.go(guard, est_output_tokens=64)
        self.assertEqual(api.statuses()[-2:], [400, 200])


class Budget(Base):
    def test_worst_case_reservation(self):
        clock, api, guard = self.setup_guard(cap="0.05")
        with self.assertRaises(llmguard.BudgetExceeded):
            self.go(guard, payload(max_tokens=4096))  # 최악 출력 4,096 x $20/백만 = $0.08192
        self.assertEqual(api.seq, 0)
        self.assertEqual(guard.events[-1]["decision"], "not_sent")
        resp = self.go(guard, payload(max_tokens=1000), est_output_tokens=64)
        u = resp.body["usage"]
        self.assertEqual(guard.ledger.spent, llmguard.cost(MODEL, input=u["input_tokens"], output=u["output_tokens"]))
        led = guard.ledger
        a, b = led.reserve(Decimal("0.02")), led.reserve(Decimal("0.02"))
        with self.assertRaises(llmguard.BudgetExceeded):
            led.reserve(Decimal("0.02"))  # 쓴 돈 + 아직 끝나지 않은 예약까지 셈
        led.release(a)
        led.release(b)
        api.script.append("bad_request")
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard, payload(max_tokens=1000))
        self.assertEqual(led.reserved, {})  # 실패한 요청의 예약은 풀림
        with self.assertRaises(llmguard.GuardError):
            guard.call({"model": MODEL, "messages": []}, 10)  # max_tokens 없음

    def test_cache_write_split_cost(self):
        clock, api, guard = self.setup_guard()
        resp = self.go(guard, payload("긴 지시문", cache_write=1000, cache_write_5m=3000), est_output_tokens=64)
        u = resp.body["usage"]
        self.assertEqual(u["cache_creation"], {"ephemeral_5m_input_tokens": 3000, "ephemeral_1h_input_tokens": 1000})
        split = llmguard.cost(MODEL, input=u["input_tokens"], output=50, cache_write=1000, cache_write_5m=3000)
        all_1h = llmguard.cost(MODEL, input=u["input_tokens"], output=50, cache_write=4000)
        self.assertEqual(guard.ledger.spent, split)  # 5분 쓰기 3,000은 $5/백만, 1시간 쓰기 1,000은 $8/백만
        self.assertEqual(all_1h - split, Decimal("0.009"))
        self.go(guard, payload("긴 지시문", cache_write=4000), est_output_tokens=64)  # 나뉘어 오지 않으면 1시간 값으로
        self.assertEqual(guard.ledger.spent, split + all_1h)

    def test_ledger_file(self):
        path = self.ledger_path()
        for text in ("{", json.dumps({"period": "2026-11", "spent_usd": "abc", "calls": 0}),
                     json.dumps({"period": "2026-11", "spent_usd": "-5", "calls": 0}),
                     json.dumps({"period": "2026-11", "spent_usd": "NaN", "calls": 0}), json.dumps({"period": "2026-11"})):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(llmguard.LedgerError, msg=text):
                llmguard.Ledger(path, "5", FakeClock())
        clock = FakeClock(dt.datetime(2026, 11, 30, 23, 59, tzinfo=dt.timezone.utc))
        path = self.ledger_path()
        led = llmguard.Ledger(path, "5", clock)
        led.commit(led.reserve(Decimal("0.01")), Decimal("0.01"))
        self.assertEqual((led.state["period"], led.spent), ("2026-11", Decimal("0.01")))
        self.assertEqual(list(self.base.glob("*.tmp")), [])
        clock.t += 120  # 12월로 넘어감
        led.commit(led.reserve(Decimal("0.02")), Decimal("0.02"))
        self.assertEqual((led.state["period"], led.spent, led.state["calls"]), ("2026-12", Decimal("0.02"), 1))

    def test_logs_without_prompt(self):
        log = self.base / "calls.jsonl"
        clock, api, guard = self.setup_guard(script=["ok", "bad_request"], log_path=log)
        marker = "회의록 원문 표식"
        self.go(guard, payload(marker), est_output_tokens=64)
        with self.assertRaises(llmguard.ApiFailed):
            self.go(guard, payload(marker))
        text = log.read_text(encoding="utf-8")
        rows = [json.loads(line) for line in text.splitlines()]
        self.assertEqual([r["request_id"] for r in rows], ["req_mock_0001", "req_mock_0002"])
        self.assertNotIn(marker, text)
        self.assertNotIn(marker, guard.ledger.path.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(api.bodies[0])["messages"][0]["content"], marker)  # 서버에는 보냈지만 기록에는 없음

    def test_cli(self):
        def cli(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = llmguard.main([str(a) for a in args])
            return code, out.getvalue()
        code, text = cli("cost", "--model", MODEL, "--input", 1000, "--output", 500)
        self.assertEqual(code, 0)
        self.assertIn("-> $0.01400000", text)
        self.assertEqual(cli("cost", "--model", "claude-unknown")[0], 2)
        path = self.ledger_path()
        self.assertEqual(cli("ledger", path), (0, "장부 " + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
                                                + ": 쓴 돈 $0 / 한도 $10 · 성공한 호출 0번 · 막힘 없음\n"))
        path.write_text("[]", encoding="utf-8")
        self.assertEqual(cli("ledger", path)[0], 2)


if __name__ == "__main__":
    unittest.main()
