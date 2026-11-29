"""AI-014 실습 실행기: 단위 테스트 → 가격 계산 → 몰아 보내기 대 고르게 보내기(HTTP 모의 서버) → 캐시 읽기와 ITPM →
출력 예약 맞추기(OTPM) → 남은 양 머리글 → 재시도 판단 표 → 급증 제한 → 지출 한도 → 회로 차단기 → 예산 예약 →
기록에 프롬프트 없음 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

실제 Claude API는 부르지 않는다(모의 서버만, 비용 0). 대부분은 가짜 시계로 돌려 기다리지 않는다.

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import json
import locale
import os
import platform
import random
import re
import threading
import time
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import llmguard  # noqa: E402
import mockapi  # noqa: E402
import scenario  # noqa: E402
from scenario import MODEL, FakeClock, payload  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for t in TMP_MARK:
        s = s.replace(t.replace("\\", "\\\\"), "<임시>").replace(t, "<임시>").replace(t.replace("\\", "/"), "<임시>")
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


def tool(*args) -> tuple[int, str]:
    return run([str(HERE / "llmguard.py"), *[str(a) for a in args]])


def setup(base: Path, name: str, script=None, cap="5", api_kw=None, clock=None, **kw):
    clock = clock or FakeClock()
    api = mockapi.MockApi(script=script, now=clock.now, **(api_kw or {}))
    return clock, api, scenario.fake_guard(api, clock, base / f"{name}.json", cap, **kw)


def go(guard, p=None, **kw):
    p = p or payload()
    return guard.call(p, scenario.estimate(p), **kw)


def outcome(fn) -> str:
    try:
        r = fn()
        return f"성공 {r.status}"
    except llmguard.GuardError as e:
        return f"{type(e).__name__}: {e}"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AI-014 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("실제 Claude API는 부르지 않음(127.0.0.1 모의 서버와 같은 프로세스 안 모의 논리만, 비용 0)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_ai014"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "19", "단위 테스트 19개 통과")

    with tempfile.TemporaryDirectory(prefix="ai014-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))

        log("")
        log("## 2. 가격 계산(2026-11-29 가격 문서의 값, USD)")
        rows = [("claude-opus-5-5", ["--input", 1000, "--output", 500]),
                ("claude-opus-5-5", ["--input", 52_000, "--output", 500]),
                ("claude-opus-5-5", ["--input", 2_000, "--cache-read", 50_000, "--output", 500]),
                ("claude-haiku-5-5", ["--input", 100_000, "--output", 1000]),
                ("claude-haiku-5-5", ["--input", 99_000, "--cache-read", 1_001, "--output", 1000])]
        texts = []
        for model, args in rows:
            code, text = tool("cost", "--model", model, *args)
            texts.append(text)
            log(f"$ python llmguard.py cost --model {model} {' '.join(str(a) for a in args)}\n{text}")
        expect(texts[0].endswith("$0.01400000") and texts[2].endswith("$0.02800000") and texts[1].endswith("$0.21800000")
               and texts[4].endswith("$0.05205005"),
               "같은 5만 2천 토큰도 5만이 캐시 읽기면 $0.218 -> $0.028, Haiku 5.5는 프롬프트가 10만을 넘으면 요청 전체가 높은 가격")

        log("")
        log("## 3. 몰아 보내기 대 고르게 보내기 - HTTP 모의 서버(분당 240요청, 요청 버킷은 1초 분량 = 4개)")
        api = mockapi.MockApi(rpm=240)
        with mockapi.MockServer(api) as srv:
            naive = scenario.naive_burst(srv.url, 16)
        log(f"  제한 없이 16개를 한꺼번에: 200 {naive.count(200)}개 · 429 {naive.count(429)}개")
        api = mockapi.MockApi(rpm=240)
        with mockapi.MockServer(api) as srv:
            statuses, elapsed, guard = scenario.guarded_burst(srv.url, 16, base / "burst.json", 240, 60_000, 12_000)
        times = [t for t, _ in api.log]
        gaps = [b - a for a, b in zip(times, times[1:])]
        log(f"  Guard로 16개(스레드 16개, 동시 실행 4개까지): 200 {statuses.count(200)}개 · 서버가 본 429 {api.statuses().count(429)}개 · "
            f"걸린 시간 {elapsed:.1f}초 · 요청 사이 최소 간격 {min(gaps):.2f}초")
        expect(naive.count(429) >= 6 and statuses == [200] * 16 and 429 not in api.statuses() and min(gaps) >= 0.15,
               "몰아 보내면 1초 분량을 넘는 요청이 429, 60/RPM초(0.25초) 간격으로 보내면 429 없이 모두 성공"
               "(서버 쪽에서 잰 간격은 스레드·통신 시간만큼 흔들림)")

        log("")
        log("## 4. 캐시 읽기는 ITPM에 들지 않음 - 추정으로 예약했다가 실제 사용량으로 맞춤(가짜 시계, ITPM 12,000)")
        clock, api, g = setup(base, "cache", api_kw={"itpm": 12_000}, itpm=12_000)
        big = payload("긴 문서 + 질문", cache_read=10_000)
        go(g, big, est_output_tokens=64)
        go(g, payload("다음 질문"), est_output_tokens=64)
        e0, e1 = g.events
        log(f"  1번째: 프롬프트 추정 {scenario.estimate(big):,}토큰으로 예약 -> 실제 새 입력 {e0['input_tokens']} · 캐시 읽기 {e0['cache_read']:,} · "
            f"ITPM에 든 양 {e0['input_tokens'] + e0['cache_write']} · 비용 ${e0['cost_usd']}")
        log(f"  2번째: 기다린 시간 {e1['waited_s']}초(요청 간격 1초뿐 - 1만 토큰을 돌려받았으므로)")
        nocache = llmguard.cost(MODEL, input=scenario.estimate(big), output=50)
        log(f"  같은 프롬프트를 캐시 없이 보냈다면 비용 ${nocache}")
        expect(api.statuses() == [200, 200] and e1["waited_s"] <= 1.0 and Decimal(e0["cost_usd"]) < nocache / 5,
               "캐시 읽기를 ITPM에서 빼 다음 요청이 기다리지 않고, 비용도 크게 줄어듦")

        log("")
        clock, api, g = setup(base, "cache-split")
        go(g, payload("긴 지시문", cache_write=1000, cache_write_5m=3000), est_output_tokens=64)
        e2 = g.events[-1]
        all_1h = llmguard.cost(MODEL, input=e2["input_tokens"], output=50, cache_write=4000)
        log(f"  캐시 쓰기 4,000(응답의 usage.cache_creation: 5분 3,000 · 1시간 1,000) -> 장부의 실제 비용 ${e2['cost_usd']}"
            f" (모두 1시간 값으로 셌다면 ${all_1h})")
        expect(Decimal(e2["cost_usd"]) == all_1h - Decimal("0.009"),
               "응답이 5분·1시간 캐시 쓰기를 나눠 알려 주면 각각의 가격으로 셈")

        log("")
        log("## 4-1. 응답이 느려 동시 실행 자리가 한꺼번에 비어도 요청 간격을 지킴(60/600 = 0.1초)")
        sent_at, t_start, lk = [], time.monotonic(), threading.Lock()

        def slow(p):
            with lk:
                sent_at.append(time.monotonic())
                k = len(sent_at)
            if k <= 4:
                time.sleep(max(0.0, t_start + 1.0 - time.monotonic()))  # 앞선 4개가 같은 순간(1초 뒤)에 끝남
            return llmguard.Response(200, {}, {"usage": {"input_tokens": 5, "output_tokens": 10}})
        gs = llmguard.Guard(slow, MODEL, 600, 60_000, 12_000, llmguard.Ledger(base / "slots.json", "5", llmguard.Clock()),
                            max_concurrency=4, rng=random.Random(14))
        ths = [threading.Thread(target=lambda: go(gs, est_output_tokens=64)) for _ in range(8)]
        for t in ths:
            t.start()
        for t in ths:
            t.join()
        gaps2 = [b - a for a, b in zip(sent_at, sent_at[1:])]
        log(f"  요청 8개(동시 실행 4개까지) · 자리가 비는 순간(1초) 뒤의 출발 간격: {', '.join(f'{x:.2f}' for x in gaps2[3:])}초 · 최소 {min(gaps2):.2f}초")
        expect(len(sent_at) == 8 and min(gaps2) > 0.07, "자리를 먼저 잡고 그 안에서 간격을 지켜, 자리가 한꺼번에 비어도 몰아 보내지 않음")

        log("")
        log("## 5. 출력은 예상치로 예약했다가 실제 값으로 맞춤(OTPM 1,200, max_tokens 2,000)")
        clock, api, g = setup(base, "otpm", api_kw={"otpm": 1200}, otpm=1200)
        for _ in range(2):
            go(g, payload(max_tokens=2000, out=50))
        log(f"  출력 예상치를 주지 않음 -> 1,024로 예약, 실제 출력 {g.events[0]['output_tokens']} -> 974를 돌려받음 · "
            f"2번째가 기다린 시간 {g.events[1]['waited_s']}초")
        r = outcome(lambda: go(g, payload(max_tokens=3000), est_output_tokens=2000))
        log(f"  출력 예상치 2,000(분당 한도 1,200보다 큼): {r}")
        expect(api.statuses() == [200, 200] and g.events[1]["waited_s"] <= 2.6 and "분당 한도" in r and api.seq == 2,
               "max_tokens가 아니라 실제 출력으로 셈하고, 한 요청이 분당 한도를 넘으면 보내기 전에 거절")

        log("")
        log("## 6. 서버가 알려 준 남은 양(anthropic-ratelimit-*-remaining)을 따름 - 다른 프로세스가 한도를 거의 다 쓴 상황")
        results = {}
        for label, sync in (("머리글을 따름", True), ("머리글을 무시", False)):
            clock, api, g = setup(base, f"sync{sync}", api_kw={"itpm": 1200}, itpm=1200)
            if not sync:
                g._sync_headers = lambda headers: None
            p = payload("가" * 400)
            api.buckets["input-tokens"].tokens = scenario.estimate(p) + 5
            go(g, p, est_output_tokens=64)
            go(g, p, est_output_tokens=64)
            results[label] = api.statuses()
            log(f"  {label}: 서버가 본 상태 {api.statuses()} · 2번째 요청이 기다린 시간 {g.events[-1]['waited_s']}초")
        expect(results["머리글을 따름"] == [200, 200] and 429 in results["머리글을 무시"],
               "남은 양 머리글을 따르면 429 없이 기다리고, 무시하면 429를 받고서야 기다림")

        log("")
        log("## 7. 재시도 판단 표(max_retries 3, max_wait 60초)")

        tries = []

        def down(_p):
            tries.append(1)
            raise ConnectionRefusedError("모의: 연결 거부")
        cases = [("429 + retry-after 3", ["rate:3"]), ("529 과부하 2번", ["overloaded", "overloaded"]),
                 ("500(x-should-retry 없음)", ["server"]), ("500 + x-should-retry: false", ["server_noretry"]),
                 ("400 요청 오류", ["bad_request"]), ("429 + retry-after 120", ["rate:120"]), ("529 4번", ["overloaded"] * 4),
                 ("연결 거부(서버 없음)", None)]
        table = {}
        for label, script in cases:
            if script is None:
                clock = FakeClock()
                g = llmguard.Guard(down, MODEL, 60, 60_000, 12_000, llmguard.Ledger(base / "down.json", "5", clock), clock=clock,
                                   rng=random.Random(14))
            else:
                clock, api, g = setup(base, f"retry{len(table)}", script=script)
            res = outcome(lambda: go(g, est_output_tokens=64))
            sent = len(tries) if script is None else api.seq
            steps = " -> ".join(f"{e['status']}:{e['decision']}" + (f"({e['wait_s']}초)" if e["decision"] == "retry" else "")
                                for e in g.events if "decision" in e)
            table[label] = (sent, res)
            log(f"  {label}: 보낸 횟수 {sent} · {steps or '-'} · 결과 {res}")
        expect(table["429 + retry-after 3"][1] == "성공 200" and table["529 과부하 2번"][1] == "성공 200"
               and table["500 + x-should-retry: false"][0] == 1 and table["400 요청 오류"][0] == 1
               and table["429 + retry-after 120"][1].startswith("RetryLater") and table["529 4번"][0] == 4
               and table["연결 거부(서버 없음)"][1].startswith("ApiFailed"),
               "retry-after·지수 대기로 다시 시도, x-should-retry: false·400은 1번으로 끝, 너무 긴 대기는 나중으로, 횟수 제한")

        log("")
        log("## 8. 급증 제한(429 ramp_limit_exceeded) - 간격을 넓혔다가 1분에 한 단계씩 되돌림(60 RPM)")
        clock, api, g = setup(base, "ramp", script=["ramp"])
        for _ in range(33):
            go(g, est_output_tokens=64)
        ok = [round(t, 3) for t, s in api.log if s == 200]
        gaps = [round(b - a, 3) for a, b in zip(ok, ok[1:])]
        log(f"  429 ramp -> retry-after 2초 뒤 성공 시각: {ok[:4]} … {ok[-4:]}(초)")
        log(f"  간격: 처음 {gaps[0]}초 x {gaps.count(2.0)}번 -> 1분 뒤 {gaps[-1]}초 · 지금 배율 {g.slowdown}")
        expect(ok[0] == 2.0 and gaps.count(2.0) == 30 and gaps[-2:] == [1.0, 1.0],
               "급증 제한을 받으면 요청 간격을 2배로, 1분 뒤 원래대로")

        log("")
        log("## 9. 월 지출 한도(429 enforced_spend_limit_reached)와 직접 정한 한도(400) - 다시 시도하지 않고 멈춤")
        clock, api, g = setup(base, "spend", script=["spend_cap"])
        r1 = outcome(lambda: go(g))
        r2 = outcome(lambda: go(g))
        st = json.loads(g.ledger.path.read_text(encoding="utf-8"))
        log(f"  1번째: {r1}")
        log(f"  2번째(같은 Guard): {r2}")
        log(f"  장부의 막힘: until={st['blocked']['until']} · 서버가 받은 요청 {api.seq}개")
        c3, t3 = tool("ledger", g.ledger.path, "--cap", 5)
        log(f"$ python llmguard.py ledger spend.json --cap 5   (종료 코드 {c3})\n{t3}")
        shutil.copy(g.ledger.path, base / "spend-blocked.json")  # 14번에서 다시 씀
        clock.t += 2 * 86400
        again = scenario.fake_guard(api, clock, g.ledger.path)
        r4 = outcome(lambda: go(again, est_output_tokens=64))
        log(f"  가짜 시계를 12월 1일 09:00 UTC로 옮긴 뒤 같은 장부로 새로 시작: {r4} · 서버가 받은 요청 {api.seq}개")
        clock, api, g = setup(base, "userlimit", script=["user_spend_limit"])
        r5 = outcome(lambda: go(g))
        c6, t6 = tool("ledger", g.ledger.path, "--cap", 5, "--unblock")
        log(f"  직접 정한 한도(400): {r5}")
        log(f"$ python llmguard.py ledger userlimit.json --cap 5 --unblock   (한도를 바꾼 뒤 사람이 풂, 종료 코드 {c6})\n{t6}")
        expect(r2.startswith("SpendCapReached: 보내지 않음") and st["blocked"]["until"] == "2026-12-01T00:00:00+00:00" and c3 == 3
               and r4 == "성공 200" and api.seq == 1 and r5.startswith("SpendCapReached") and c6 == 0,
               "지출 한도 429는 1번만 보내고 다음 달 1일 00:00 UTC까지 막음, 400 한도는 사람이 풀 때까지")

        log("")
        log("## 10. 회로 차단기 - 서버 쪽 실패 5번 연속이면 30초 동안 보내지 않음")
        clock, api, g = setup(base, "breaker", script=["server"] * 5, max_retries=4)
        r1 = outcome(lambda: go(g))
        r2 = outcome(lambda: go(g))
        sent = api.seq
        clock.t += 30
        r3 = outcome(lambda: go(g, est_output_tokens=64))
        log(f"  500 x 5: {r1}")
        log(f"  바로 다음 호출: {r2} · 서버가 받은 요청 {sent}개")
        log(f"  30초 뒤 시험 호출: {r3} · 차단기 {'닫힘' if g.breaker.open_until is None else '열림'}")
        clock, api, g = setup(base, "breaker2", script=["server"] * 5, max_retries=4)
        outcome(lambda: go(g))
        clock.t += 30
        r4 = outcome(lambda: go(g, payload(max_tokens=300_000)))
        r5 = outcome(lambda: go(g, est_output_tokens=64))
        log(f"  (다시) 열린 뒤 30초, 시험을 맡은 요청이 예산에 걸림: {r4}")
        log(f"  그다음 요청: {r5} · 서버가 받은 요청 {api.seq}개 · 차단기 {'닫힘' if g.breaker.open_until is None else '열림'}")
        expect(r2.startswith("CircuitOpen") and sent == 5 and r3 == "성공 200" and r4.startswith("BudgetExceeded")
               and r5 == "성공 200" and api.seq == 6 and g.breaker.open_until is None,
               "연속 실패 뒤에는 보내지 않고 기다렸다가 한 번 시험, 시험을 맡은 요청이 보내지 못하고 끝나면 다음 요청이 다시 시험")

        log("")
        log("## 11. 예산 - 보내기 전에 최악 비용(추정 입력 + max_tokens 출력)을 예약(이번 달 한도 $0.05)")
        clock, api, g = setup(base, "budget", cap="0.05")
        r1 = outcome(lambda: go(g, payload(max_tokens=4096)))
        sent0 = api.seq
        r2 = outcome(lambda: go(g, payload(max_tokens=1000), est_output_tokens=64))
        e = g.events[-1]
        log(f"  max_tokens 4,096: {r1} · 서버가 받은 요청 {sent0}개")
        log(f"  max_tokens 1,000: {r2} · 예약한 최악 비용 ${e['worst_usd']} -> 실제 ${e['cost_usd']}(출력 {e['output_tokens']}토큰)")
        bad = base / "budget-broken.json"
        bad.write_text('{"period": "2026-11", "spent_usd": "-5", "calls": 0}', encoding="utf-8")
        c3, t3 = tool("ledger", bad)
        log(f"$ python llmguard.py ledger budget-broken.json   (쓴 돈이 음수인 장부, 종료 코드 {c3})\n{t3}")
        expect(r1.startswith("BudgetExceeded") and sent0 == 0 and api.seq == 1 and r2 == "성공 200" and c3 == 2,
               "최악 비용이 남은 예산을 넘으면 보내지 않고, 깨진 장부로는 0부터 다시 시작하지 않음")

        log("")
        log("## 12. 기록에는 요청 ID·상태·토큰·비용만 - 프롬프트는 남기지 않음")
        logfile = base / "calls.jsonl"
        clock, api, g = setup(base, "logs", script=["ok", "bad_request"], log_path=logfile)
        marker = "회의록 원문 표식"
        go(g, payload(marker), est_output_tokens=64)
        outcome(lambda: go(g, payload(marker)))
        text = logfile.read_text(encoding="utf-8")
        for line in text.splitlines():
            log(f"  {line}")
        expect(marker not in text and marker not in g.ledger.path.read_text(encoding="utf-8")
               and json.loads(api.bodies[0])["messages"][0]["content"] == marker,
               "서버에는 프롬프트를 보냈지만 기록·장부에는 남지 않음")

        log("")
        log("## 13. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("캐시 읽기도 ITPM에 셈", "adjust((i + cw) - est_input_tokens)", "adjust((i + cw + cr) - est_input_tokens)",
             "test_ai014.Pacing.test_itpm_cache_read_refund"),
            ("출력 예약을 실제 값으로 맞추지 않음", '                        self.buckets["output-tokens"].adjust(o - est_out)\n', "",
             "test_ai014.Pacing.test_otpm_estimate_adjust"),
            ("남은 양 머리글을 무시", "                        bucket.cap(float(rem))", "                        pass",
             "test_ai014.Pacing.test_header_sync"),
            ("요청 간격 없이 몰아 보냄", "self.next_start = now + 60.0 / self.rpm * self.slowdown", "self.next_start = now",
             "test_ai014.Pacing.test_even_spacing"),
            ("retry-after 무시", "ra if ra is not None else self.backoff(attempt)", "self.backoff(attempt)",
             "test_ai014.Retry.test_retry_after_and_backoff"),
            ("x-should-retry: false 무시", 'if should == "false":', "if False:", "test_ai014.Retry.test_not_retried"),
            ("월 지출 한도 429도 다시 시도", 'if st == 429 and code == "enforced_spend_limit_reached":', "if False:",
             "test_ai014.Retry.test_spend_cap_stops_and_persists"),
            ("지출 한도를 장부에 남기지 않음",
             "                    self.ledger.block(why, next_month_utc(self.clock.wall()) if status == 429 else None)",
             "                    pass", "test_ai014.Retry.test_spend_cap_stops_and_persists"),
            ("급증 제한에도 간격을 넓히지 않음", "self.slowdown = min(8.0, self.slowdown * 2)", "self.slowdown = self.slowdown",
             "test_ai014.Retry.test_ramp_slowdown"),
            ("간격을 한꺼번에 되돌림", "self.clock.now() - self.last_change >= 60.0", "self.clock.now() - self.last_change >= 0.0",
             "test_ai014.Retry.test_ramp_slowdown"),
            ("회로 차단기가 열리지 않음", "if self.probing or self.fails >= self.threshold:", "if False:", "test_ai014.Retry.test_breaker"),
            ("4xx 답을 받아도 차단기를 닫지 않음", "                    self.breaker.success()  # 서버는 답했음(429·4xx)",
             "                    pass", "test_ai014.Retry.test_breaker"),
            ("최악 비용에 max_tokens 대신 출력 예상치", "cache_write=cache_write_tokens, output=max_tokens)",
             "cache_write=cache_write_tokens, output=est_out)", "test_ai014.Budget.test_worst_case_reservation"),
            ("진행 중인 예약을 세지 않음", "if self.spent + held + worst > self.cap:", "if self.spent + worst > self.cap:",
             "test_ai014.Budget.test_worst_case_reservation"),
            ("실패한 요청의 예약을 풀지 않음", "            self.ledger.release(rid)", "            pass",
             "test_ai014.Budget.test_worst_case_reservation"),
            ("깨진 장부를 0부터 다시 시작", "            if bad:", "            if False:", "test_ai014.Budget.test_ledger_file"),
            ("Haiku 긴 프롬프트 판단에서 캐시 읽기를 뺌", 'input + cache_read + cache_write + cache_write_5m > table["long_over"]',
             'input + cache_write + cache_write_5m > table["long_over"]', "test_ai014.Cost.test_haiku_long_prompt"),
            ("기록에 프롬프트를 넣음", '"status": 200, "attempt": attempt + 1,',
             '"status": 200, "prompt": payload.get("messages"), "attempt": attempt + 1,', "test_ai014.Budget.test_logs_without_prompt"),
            ("예산에 걸린 시험 요청이 시험 권한을 돌려주지 않음", "                self.breaker.release_probe()  # 보내지 못했으니",
             "                pass  # 보내지 못했으니", "test_ai014.Retry.test_breaker_half_open_released_when_not_sent"),
            ("결과 없이 끝난 시험 요청이 시험 권한을 돌려주지 않음", "            if probe:  # 시험 요청을 맡고도 결과 없이 끝남",
             "            if False:  # 시험 요청을 맡고도 결과 없이 끝남", "test_ai014.Retry.test_breaker_half_open_released_when_not_sent"),
            ("자리를 기다리기 전에 간격을 잡음",
             "                with self.slots:  # 자리를 먼저 잡고 그 안에서 간격을 지킴(자리를 기다리는 동안 출발 시각이 몰리지 않게)\n"
             "                    waited += self._acquire(est_input_tokens, est_out)\n",
             "                waited += self._acquire(est_input_tokens, est_out)\n                with self.slots:\n",
             "test_ai014.Pacing.test_slots_keep_spacing"),
            ("캐시 쓰기를 5분·1시간으로 나누지 않음", "                    if cc and w5 + w1 == cw:", "                    if False:",
             "test_ai014.Budget.test_cache_write_split_cost"),
        ]
        src = (HERE / "llmguard.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_ai014.py", "scenario.py", "mockapi.py"):
                shutil.copy(HERE / name, m_dir / name)
            assert src.count(old) == 1, label
            (m_dir / "llmguard.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "llmguard."))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(mutants)}개 중 {caught}개를 시험이 잡음")

        log("")
        log("## 14. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        spend = base / "spend-blocked.json"  # 9번에서 막힌 상태로 복사해 둔 장부
        code, text = run([str(HERE / "llmguard.py"), "ledger", str(spend), "--cap", "5"], captured=True)
        code2, text2 = run([str(HERE / "llmguard.py"), "cost", "--model", MODEL, "--input", "1000", "--output", "500"], captured=True)
        log(f"$ (UTF-8 모드 없이) python llmguard.py ledger spend-blocked.json --cap 5   (종료 코드 {code}, {locale.getencoding()}로 읽음)\n{text}")
        log(f"$ (UTF-8 모드 없이) python llmguard.py cost --model {MODEL} --input 1000 --output 500   (종료 코드 {code2})\n{text2}")
        expect(code == 3 and code2 == 0 and "막힘" in text and "�" not in text + text2 and "?" not in text + text2,
               "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AI-014/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
