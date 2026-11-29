"""llmguard - LLM API 호출의 요청 제한·재시도·예산을 클라이언트 쪽에서 지키는 도구 (가이드 AI-014 실습 자료, MIT — docs/practice/LICENSE).

Claude API 문서의 규칙을 따른다(2026-11-29 확인 — 바뀔 수 있으니 쓰기 전에 다시 확인):
- 한도는 분당 요청(RPM)·분당 입력 토큰(ITPM)·분당 출력 토큰(OTPM)이고, 토큰 버킷이라 용량이 계속 다시 찬다.
  60 RPM이 초당 1번처럼 적용될 수 있어, 이 도구는 요청 시작 간격을 60/RPM초로 고르게 두고 버킷도 몇 초 분량만 담는다.
- ITPM에는 캐시에서 읽은 입력이 들지 않는다: 셈 = input_tokens + cache_creation_input_tokens.
- OTPM은 실제로 만든 출력만 센다(max_tokens는 세지 않음) - 그래서 출력은 '예상치'로 예약했다가 실제 값으로 맞춘다.
- 재시도: x-should-retry가 있으면 따르고, 없으면 연결 오류·시간 초과·408·409·429·5xx를 다시 시도한다.
  retry-after가 있으면 그만큼, 없으면 0.5초부터 8초까지 지수적으로 늘려 기다린다(이 도구는 지터를 더함).
- 월 지출 한도 429(error.details.error_code = enforced_spend_limit_reached, retry-after 없음)는 다음 달 1일 00:00 UTC까지
  다시 시도해도 실패한다 - 멈추고 장부에 그 시각까지 막아 둔다(나중에 같은 장부로 시작한 프로세스도 보내지 않음).
- 급증 제한 429(ramp_limit_exceeded)는 retry-after만큼 기다리고, 요청 간격을 넓혔다가 1분에 한 단계씩 되돌린다.
- 예산: 보내기 전에 '최악의 비용'(추정 입력 + max_tokens 출력)을 예약하고, 받은 usage로 실제 비용을 장부에 적는다.
실제 API에는 공식 SDK를 쓰고, SDK의 자동 재시도와 이 도구의 재시도가 겹치지 않게 한 쪽만 쓴다(예: SDK 재시도 끄기).
요청·응답의 내용(프롬프트·답)은 기록하지 않는다 - 기록에는 요청 ID·상태·토큰 수·비용·판단만 남긴다.

    python llmguard.py cost --model claude-opus-5-5 --input 1000 --output 500 [--cache-read N] [--cache-write N]
    python llmguard.py ledger <장부.json> [--cap 10] [--unblock]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

# Claude 가격(USD / 백만 토큰, 2026-11-29 가격 문서 확인). 캐시 쓰기는 5분·1시간 값이 다르다.
PRICES = {
    "claude-opus-5-5": {"input": "4", "cache_write_5m": "5", "cache_write_1h": "8", "cache_read": "0.20", "output": "20"},
    "claude-sonnet-5-5": {"input": "2", "cache_write_5m": "2.50", "cache_write_1h": "4", "cache_read": "0.10", "output": "10"},
    "claude-haiku-5-5": {"input": "0.10", "cache_write_5m": "0.125", "cache_write_1h": "0.20", "cache_read": "0.01", "output": "0.50",
                         "long_over": 100_000,  # 프롬프트(입력 + 캐시 읽기·쓰기)가 10만 토큰을 넘으면 그 요청 전체가 높은 가격
                         "long": {"input": "0.50", "cache_write_5m": "0.625", "cache_write_1h": "1", "cache_read": "0.05",
                                  "output": "2.50"}},
}
USD = Decimal("0.00000001")
RETRYABLE_STATUS = {408, 409, 429}
DEFAULT_OUTPUT_GUESS = 1024


class GuardError(Exception):
    """이 도구가 요청을 보내지 않거나 멈춘 이유."""


class BudgetExceeded(GuardError):
    pass


class SpendCapReached(GuardError):
    pass


class CircuitOpen(GuardError):
    pass


class LedgerError(GuardError):
    pass


class RetryLater(GuardError):
    def __init__(self, message: str, seconds: float):
        super().__init__(message)
        self.seconds = seconds


class ApiFailed(GuardError):
    def __init__(self, message: str, status: int | None):
        super().__init__(message)
        self.status = status


def cost(model: str, input: int = 0, output: int = 0, cache_read: int = 0, cache_write: int = 0, cache_ttl: str = "1h",
         cache_write_5m: int = 0) -> Decimal:
    """토큰 수 -> USD. cache_write는 cache_ttl 값(기본은 더 비싼 1시간, 예산은 넉넉히 잡는 쪽), cache_write_5m은 5분 값으로 셈.
    응답에 5분·1시간이 나뉘어 오면(usage.cache_creation) 둘을 따로 넘긴다. Haiku 5.5의 길이 경계는 모든 입력을 합쳐 본다."""
    if model not in PRICES:
        raise GuardError(f"가격표에 없는 모델: {model} - PRICES에 직접 넣을 것")
    table = PRICES[model]
    if "long_over" in table and input + cache_read + cache_write + cache_write_5m > table["long_over"]:
        table = table["long"]
    parts = ((input, table["input"]), (output, table["output"]), (cache_read, table["cache_read"]),
             (cache_write, table[f"cache_write_{cache_ttl}"]), (cache_write_5m, table["cache_write_5m"]))
    return sum((Decimal(n) * Decimal(p) / Decimal(1_000_000) for n, p in parts), Decimal(0)).quantize(USD, ROUND_HALF_UP)


def next_month_utc(now: dt.datetime) -> dt.datetime:
    y, m = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return dt.datetime(y, m, 1, tzinfo=dt.timezone.utc)


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: dict


class Clock:
    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def wall(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc)


class TokenBucket:
    """분당 한도를 초당 한도/60씩 계속 채우는 버킷. 몇 초 분량(burst_seconds)만 담아 한꺼번에 몰아 쓰지 않게 한다.
    한 번에 담을 수 있는 양보다 큰 요청은 버킷이 가득 찰 때까지 기다렸다가 빌려 쓴다(음수 -> 다음 요청이 그만큼 기다림)."""

    def __init__(self, per_minute: int, clock: Clock, burst_seconds: float = 6.0):
        self.limit, self.rate, self.clock = per_minute, per_minute / 60.0, clock
        self.capacity = max(1.0, self.rate * burst_seconds)
        self.tokens, self.t = self.capacity, clock.now()

    def refill(self) -> None:
        now = self.clock.now()
        self.tokens = min(self.capacity, self.tokens + (now - self.t) * self.rate)
        self.t = now

    def wait_for(self, n: float) -> float:
        self.refill()
        need = min(n, self.capacity)
        return 0.0 if self.tokens >= need else (need - self.tokens) / self.rate

    def adjust(self, used: float) -> None:
        """used만큼 더 씀(음수면 돌려받음)."""
        self.refill()
        self.tokens = min(self.capacity, self.tokens - used)

    def cap(self, n: float) -> None:
        self.refill()
        self.tokens = min(self.tokens, n)


class Ledger:
    """월 예산 장부(JSON 파일). 읽지 못하면 0부터 다시 시작하지 않고 멈춘다 - 장부가 깨져 예산이 풀리는 일을 막음.
    한 프로세스가 쓰는 장부다(시작할 때 읽음). 여러 프로세스·서버가 한 예산을 나눠 쓰면 잠금이 있는 DB 같은 곳에 둘 것."""

    def __init__(self, path: Path, monthly_cap_usd: str, clock: Clock):
        self.path, self.cap, self.clock = Path(path), Decimal(monthly_cap_usd), clock
        self.lock = threading.Lock()
        self.reserved: dict[int, Decimal] = {}
        self.seq = 0
        self.state = {"period": self.period(), "spent_usd": "0", "calls": 0, "blocked": None}
        if self.path.exists():
            try:
                st = json.loads(self.path.read_text(encoding="utf-8"))
                spent = Decimal(st["spent_usd"])
                if not spent.is_finite() or spent < 0:  # NaN·음수로 예산이 풀리지 않게
                    raise ValueError("spent_usd")
                int(st["calls"])
                str(st["period"])
                b = st.get("blocked")
                if b is not None:
                    str(b["reason"])
                    if b["until"] is not None:
                        dt.datetime.fromisoformat(b["until"])
                st.setdefault("blocked", None)
                self.state = st
            except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as e:
                bad = type(e).__name__
            else:
                bad = None
            if bad:
                raise LedgerError(f"장부를 읽지 못함({bad}) - 예산을 모르므로 보내지 않음. 장부를 고치거나 사람이 확인할 것")

    def period(self) -> str:
        return self.clock.wall().strftime("%Y-%m")

    def _roll(self) -> None:
        if self.state["period"] != self.period():
            self.state.update(period=self.period(), spent_usd="0", calls=0)

    @property
    def spent(self) -> Decimal:
        return Decimal(self.state["spent_usd"])

    def blocked(self) -> str | None:
        b = self.state.get("blocked")
        if not b:
            return None
        if b["until"] and self.clock.wall() >= dt.datetime.fromisoformat(b["until"]):
            self.state["blocked"] = None
            self.save()
            return None
        return b["reason"] + (f" (풀리는 때: {b['until']})" if b["until"] else " (사람이 장부에서 풀 때까지)")

    def block(self, reason: str, until: dt.datetime | None) -> None:
        with self.lock:
            self.state["blocked"] = {"reason": reason, "until": until.isoformat() if until else None}
            self.save()

    def unblock(self) -> None:
        with self.lock:
            self.state["blocked"] = None
            self.save()

    def reserve(self, worst: Decimal) -> int:
        with self.lock:
            self._roll()
            why = self.blocked()
            if why:
                raise SpendCapReached(f"보내지 않음: {why}")
            held = sum(self.reserved.values(), Decimal(0))
            if self.spent + held + worst > self.cap:
                raise BudgetExceeded(f"이번 달 예산 ${self.cap} 중 쓴 돈 ${self.spent}, 예약 ${held} - "
                                     f"이 요청의 최악 비용 ${worst}을(를) 더하면 넘음")
            self.seq += 1
            self.reserved[self.seq] = worst
            return self.seq

    def commit(self, rid: int, actual: Decimal) -> None:
        with self.lock:
            self.reserved.pop(rid, None)
            self._roll()
            self.state["spent_usd"] = str((self.spent + actual).quantize(USD))
            self.state["calls"] = int(self.state["calls"]) + 1
            self.save()

    def release(self, rid: int) -> None:
        with self.lock:
            self.reserved.pop(rid, None)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)  # 다 쓴 뒤 한 번에 바꿈(쓰다 멈춰도 예전 장부가 남음)


@dataclass
class Breaker:
    """서버 쪽 실패(5xx·529·연결 오류)가 연속 threshold번이면 cooldown초 동안 보내지 않는다. 그 뒤 한 번만 시험해 본다."""

    clock: Clock
    threshold: int = 5
    cooldown: float = 30.0
    fails: int = 0
    open_until: float | None = None
    probing: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)

    def check(self) -> bool:
        """보내도 되면 돌아옴. True면 이 호출이 '반쯤 열림'의 시험 요청을 맡은 것(끝나면 success·failure·release_probe 중 하나를 꼭 부름)."""
        with self.lock:
            if self.open_until is None:
                return False
            if self.probing:
                raise CircuitOpen("서버 쪽 실패가 이어져, 시험 요청 하나의 결과를 기다리는 중 - 잠시 뒤 다시")
            if self.clock.now() < self.open_until:
                left = self.open_until - self.clock.now()
                raise CircuitOpen(f"서버 쪽 실패가 이어져 잠시 보내지 않음(남은 {left:.1f}초)")
            self.probing = True  # 반쯤 열림: 한 번만 시험
            return True

    def release_probe(self) -> None:
        """시험 요청을 맡았지만 보내지 못하고 끝났을 때(예산 거절·크기 초과·예외): 다음 호출이 다시 시험하게 둠."""
        with self.lock:
            self.probing = False

    def success(self) -> None:
        with self.lock:
            self.fails, self.open_until, self.probing = 0, None, False

    def failure(self) -> None:
        with self.lock:
            self.fails += 1
            if self.probing or self.fails >= self.threshold:
                self.open_until, self.probing = self.clock.now() + self.cooldown, False


def error_code(body: dict) -> str | None:
    err = body.get("error") if isinstance(body, dict) else None
    details = err.get("details") if isinstance(err, dict) else None
    return details.get("error_code") if isinstance(details, dict) else None


def parse_retry_after(value: str | None) -> float | None:
    try:
        return max(0.0, float(value)) if value is not None else None
    except ValueError:
        return None


class Guard:
    def __init__(self, send, model: str, rpm: int, itpm: int, otpm: int, ledger: Ledger, *, max_concurrency: int = 4,
                 max_retries: int = 3, max_wait: float = 60.0, burst_seconds: float = 6.0, clock: Clock | None = None,
                 rng: random.Random | None = None, breaker: Breaker | None = None, log_path: Path | None = None):
        self.send, self.model, self.ledger = send, model, ledger
        self.clock = clock or Clock()
        self.rng = rng or random.Random()
        self.rpm = rpm
        self.buckets = {"requests": TokenBucket(rpm, self.clock, burst_seconds),
                        "input-tokens": TokenBucket(itpm, self.clock, burst_seconds),
                        "output-tokens": TokenBucket(otpm, self.clock, burst_seconds)}
        self.slots = threading.BoundedSemaphore(max_concurrency)
        self.max_retries, self.max_wait = max_retries, max_wait
        self.breaker = breaker or Breaker(self.clock)
        self.lock = threading.Lock()
        self.log_lock = threading.Lock()
        self.next_start = self.clock.now()
        self.slowdown = 1.0  # 급증 제한을 받으면 2배씩 간격을 넓힘(최대 8배)
        self.last_change = self.clock.now()
        self.log_path = Path(log_path) if log_path else None
        self.events: list[dict] = []

    def _record(self, event: dict) -> None:
        with self.log_lock:
            self.events.append(event)
            if self.log_path:
                with self.log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(event, ensure_ascii=False) + "\n")

    # --- 요청 제한 ---
    def _acquire(self, est_in: int, est_out: int) -> float:
        for kind, n in (("input-tokens", est_in), ("output-tokens", est_out)):
            if n > self.buckets[kind].limit:
                raise GuardError(f"한 요청의 {kind} 추정({n:,})이 분당 한도({self.buckets[kind].limit:,})보다 큼 - 요청을 나누거나 한도를 확인할 것")
        waited = 0.0
        while True:
            with self.lock:
                now = self.clock.now()
                w = max(self.buckets["requests"].wait_for(1), self.buckets["input-tokens"].wait_for(est_in),
                        self.buckets["output-tokens"].wait_for(est_out), self.next_start - now)
                if w <= 1e-9:
                    self.buckets["requests"].adjust(1)
                    self.buckets["input-tokens"].adjust(est_in)
                    self.buckets["output-tokens"].adjust(est_out)
                    self.next_start = now + 60.0 / self.rpm * self.slowdown  # 요청 시작을 고르게(몰아 보내지 않음)
                    return waited
            self.clock.sleep(w)
            waited += w

    def _sync_headers(self, headers: dict[str, str]) -> None:
        """서버가 알려 준 남은 양이 내 계산보다 적으면 그쪽에 맞춘다(다른 프로세스도 같은 한도를 쓸 수 있으므로)."""
        with self.lock:
            for kind, bucket in self.buckets.items():
                try:
                    rem = headers.get(f"anthropic-ratelimit-{kind}-remaining")
                    if rem is not None:
                        bucket.cap(float(rem))
                except ValueError:
                    pass

    def _relax(self) -> None:
        with self.lock:
            if self.slowdown > 1.0 and self.clock.now() - self.last_change >= 60.0:  # 1분에 한 단계씩만 되돌림
                self.slowdown = max(1.0, self.slowdown / 2)
                self.last_change = self.clock.now()

    # --- 재시도 판단 ---
    def backoff(self, attempt: int) -> float:
        base = min(8.0, 0.5 * 2 ** attempt)  # 0.5 -> 1 -> 2 -> 4 -> 8초
        return self.rng.uniform(base / 2, base)  # 지터: 여러 클라이언트가 한꺼번에 다시 보내지 않게

    def classify(self, resp: Response | None, attempt: int) -> tuple[str, float, str]:
        """('retry', 기다릴 초, 이유) | ('stop', 0, 이유) | ('fail', 0, 이유)"""
        if resp is None:
            return "retry", self.backoff(attempt), "연결 오류·시간 초과"
        h, st = resp.headers, resp.status
        code = error_code(resp.body)
        err = resp.body.get("error") if isinstance(resp.body, dict) else None
        msg = err.get("message", "") if isinstance(err, dict) else ""
        if st == 429 and code == "enforced_spend_limit_reached":
            return "stop", 0.0, "월 지출 한도(429) - 다음 달 1일 00:00 UTC까지 다시 시도해도 실패하므로 멈춤"
        if st == 400 and str(msg).startswith("You have reached your specified"):
            return "stop", 0.0, "직접 정한 지출 한도(400) - 한도를 바꾸기 전에는 실패하므로 멈춤"
        should = h.get("x-should-retry")
        if should == "false":
            return "fail", 0.0, f"{st} - 서버가 다시 시도하지 말라고 함(x-should-retry: false)"
        if should == "true" or st in RETRYABLE_STATUS or st >= 500:
            ra = parse_retry_after(h.get("retry-after"))
            if st == 429 and code == "ramp_limit_exceeded":
                with self.lock:
                    self.slowdown = min(8.0, self.slowdown * 2)
                    self.last_change = self.clock.now()
            return "retry", ra if ra is not None else self.backoff(attempt), f"{st}" + (f"({code})" if code else "")
        return "fail", 0.0, f"{st} - 다시 보내도 같은 결과(요청을 고칠 것)"

    # --- 한 번의 호출 ---
    def call(self, payload: dict, est_input_tokens: int, est_output_tokens: int | None = None,
             cache_write_tokens: int = 0) -> Response:
        """est_input_tokens: 프롬프트 전체 추정(토큰 세기 API 등). cache_write_tokens: 그중 캐시에 새로 쓸 수 있는 양(값이 더 비쌈)."""
        max_tokens = int(payload.get("max_tokens") or 0)
        if max_tokens <= 0:
            raise GuardError("max_tokens를 정할 것 - 없으면 최악 비용을 셀 수 없음")
        est_out = min(max_tokens, est_output_tokens or DEFAULT_OUTPUT_GUESS)
        worst = cost(self.model, input=est_input_tokens - cache_write_tokens, cache_write=cache_write_tokens, output=max_tokens)
        probe = False  # 이 호출이 '반쯤 열림'의 시험 요청을 맡았는가
        try:
            probe = self.breaker.check()
            rid = self.ledger.reserve(worst)  # 최악: 출력이 max_tokens까지 나옴
        except GuardError as e:
            if probe:
                self.breaker.release_probe()  # 보내지 못했으니 시험 권한을 돌려줌(안 그러면 영영 닫히지 않음)
            self._record({"status": None, "decision": "not_sent", "why": str(e)})
            raise
        waited = 0.0
        try:
            for attempt in range(self.max_retries + 1):
                if attempt:
                    probe = self.breaker.check() or probe
                with self.slots:  # 자리를 먼저 잡고 그 안에서 간격을 지킴(자리를 기다리는 동안 출발 시각이 몰리지 않게)
                    waited += self._acquire(est_input_tokens, est_out)
                    try:
                        resp = self.send(payload)
                    except OSError:  # 연결 오류·시간 초과(TimeoutError, URLError 포함)
                        resp = None
                if resp is not None and resp.status == 200:
                    u = resp.body.get("usage") or {}
                    i, o, cw, cr = (int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                                                                  "cache_read_input_tokens"))
                    with self.lock:  # 예약한 추정치를 실제 사용량으로 맞춤(캐시 읽기는 ITPM에 넣지 않음)
                        self.buckets["input-tokens"].adjust((i + cw) - est_input_tokens)
                        self.buckets["output-tokens"].adjust(o - est_out)
                    self._sync_headers(resp.headers)
                    cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else {}
                    w5, w1 = int(cc.get("ephemeral_5m_input_tokens") or 0), int(cc.get("ephemeral_1h_input_tokens") or 0)
                    if cc and w5 + w1 == cw:  # 응답이 5분·1시간 캐시 쓰기를 나눠 알려 줌(합 = cache_creation_input_tokens)
                        actual = cost(self.model, input=i, output=o, cache_read=cr, cache_write=w1, cache_write_5m=w5)
                    else:  # 나뉘어 오지 않았거나 합이 맞지 않음 - 비싼 1시간 값으로
                        actual = cost(self.model, input=i, output=o, cache_read=cr, cache_write=cw)
                    self.ledger.commit(rid, actual)
                    self.breaker.success()
                    probe = False
                    self._relax()
                    self._record({"request_id": resp.headers.get("request-id"), "status": 200, "attempt": attempt + 1,
                                  "waited_s": round(waited, 2), "input_tokens": i, "cache_write": cw, "cache_read": cr,
                                  "output_tokens": o, "cost_usd": str(actual), "worst_usd": str(worst)})
                    return resp
                if resp is not None:  # 오류 응답: 처리되지 않았으니 토큰 예약을 돌려줌(시간 초과는 처리됐을 수 있어 돌려주지 않음)
                    with self.lock:
                        self.buckets["input-tokens"].adjust(-est_input_tokens)
                        self.buckets["output-tokens"].adjust(-est_out)
                    self._sync_headers(resp.headers)
                kind, wait, why = self.classify(resp, attempt)
                status = resp.status if resp is not None else None
                self._record({"request_id": resp.headers.get("request-id") if resp is not None else None, "status": status,
                              "attempt": attempt + 1, "decision": kind, "wait_s": round(wait, 2), "why": why})
                if status is None or status >= 500:
                    self.breaker.failure()
                else:
                    self.breaker.success()  # 서버는 답했음(429·4xx)
                probe = False  # success·failure가 시험 상태를 정리함
                if kind == "stop":
                    self.ledger.block(why, next_month_utc(self.clock.wall()) if status == 429 else None)
                    raise SpendCapReached(why)
                if kind == "fail":
                    raise ApiFailed(why, status)
                if attempt == self.max_retries:
                    raise ApiFailed(f"다시 시도 {self.max_retries}번 뒤에도 실패: {why}", status)
                if wait > self.max_wait:
                    raise RetryLater(f"retry-after {wait:.0f}초가 max_wait({self.max_wait:.0f}초)보다 김 - 나중에 다시", wait)
                if status == 429:
                    with self.lock:  # 같은 한도를 쓰는 다른 요청도 같이 쉼
                        self.next_start = max(self.next_start, self.clock.now() + wait)
                self.clock.sleep(wait)
                waited += wait
            raise AssertionError("도달하지 않음")
        finally:
            self.ledger.release(rid)
            if probe:  # 시험 요청을 맡고도 결과 없이 끝남(크기 초과·send의 다른 예외 등)
                self.breaker.release_probe()


def http_sender(base_url: str, api_key: str, timeout: float = 30.0, version: str = "2023-06-01"):
    """모의 서버에 JSON을 POST하는 send 함수(실습용). 실제 Claude API에는 공식 SDK를 쓸 것."""
    def send(payload: dict) -> Response:
        req = urllib.request.Request(base_url.rstrip("/") + "/v1/messages", data=json.dumps(payload).encode("utf-8"), method="POST",
                                     headers={"x-api-key": api_key, "anthropic-version": version, "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, json.loads(r.read() or b"{}"))
        except urllib.error.HTTPError as e:
            with e:
                raw = e.read()
                headers = {k.lower(): v for k, v in (e.headers or {}).items()}
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = {}
            return Response(e.code, headers, body)
    return send


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="LLM API 비용 계산·장부 보기")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cost")
    c.add_argument("--model", required=True)
    c.add_argument("--input", type=int, default=0)
    c.add_argument("--output", type=int, default=0)
    c.add_argument("--cache-read", type=int, default=0)
    c.add_argument("--cache-write", type=int, default=0)
    c.add_argument("--cache-ttl", choices=("5m", "1h"), default="1h")
    lg = sub.add_parser("ledger")
    lg.add_argument("path")
    lg.add_argument("--cap", default="10")
    lg.add_argument("--unblock", action="store_true", help="직접 정한 한도를 바꾼 뒤 막힘을 풂")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "cost":
            usd = cost(a.model, a.input, a.output, a.cache_read, a.cache_write, a.cache_ttl)
            print(f"{a.model}: 입력 {a.input:,} · 출력 {a.output:,} · 캐시 읽기 {a.cache_read:,} · "
                  f"캐시 쓰기({a.cache_ttl}) {a.cache_write:,} 토큰 -> ${usd}")
            return 0
        led = Ledger(Path(a.path), a.cap, Clock())
        if a.unblock:
            led.unblock()
        why = led.blocked()
        print(f"장부 {led.state['period']}: 쓴 돈 ${led.spent} / 한도 ${led.cap} · 성공한 호출 {led.state['calls']}번"
              + (f" · 막힘: {why}" if why else " · 막힘 없음"))
        return 3 if why else 0
    except GuardError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
