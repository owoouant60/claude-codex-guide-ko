"""AI-014 예제 도우미: 가짜 시계, 요청 본문, 모의 서버에 붙인 Guard (MIT — docs/practice/LICENSE).

모든 값은 실습용이다. 모의 서버의 한도(분당 240요청 등)는 실제 Claude API의 한도가 아니다.
"""
from __future__ import annotations

import datetime as dt
import random
import threading
import time
from pathlib import Path

import llmguard
import mockapi

MODEL = "claude-opus-5-5"
START_WALL = dt.datetime(2026, 11, 29, 9, 0, tzinfo=dt.timezone.utc)


class FakeClock(llmguard.Clock):
    """sleep하면 시간만 앞으로 감(실제로 기다리지 않음)."""

    def __init__(self, wall: dt.datetime = START_WALL):
        self.t, self.start_wall, self.sleeps = 0.0, wall, []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            self.sleeps.append(seconds)
            self.t += seconds

    def wall(self) -> dt.datetime:
        return self.start_wall + dt.timedelta(seconds=self.t)


def payload(note: str = "요약해 줘", max_tokens: int = 256, out: int = 50, cache_read: int = 0, cache_write: int = 0,
            cache_write_5m: int | None = None) -> dict:
    p = {"model": MODEL, "max_tokens": max_tokens, "messages": [{"role": "user", "content": note}], "mock_output_tokens": out}  # envguard: allow (토큰 개수 필드, 비밀 아님)
    if cache_read:
        p["mock_cache_read"] = cache_read
    if cache_write:
        p["mock_cache_write"] = cache_write
    if cache_write_5m is not None:  # 응답에 5분·1시간 캐시 쓰기를 나눠 받음
        p["mock_cache_write_5m"] = cache_write_5m
    return p


def estimate(p: dict) -> int:
    """프롬프트 전체 추정(실제로는 토큰 세기 API가 돌려주는 값 - 캐시를 쓰지 않은 셈)."""
    return (mockapi.estimate_tokens(p["messages"]) + p.get("mock_cache_read", 0) + p.get("mock_cache_write", 0)
            + p.get("mock_cache_write_5m", 0))


def local_sender(api: mockapi.MockApi):
    def send(p: dict) -> llmguard.Response:
        return llmguard.Response(*api.local_send(p))
    return send


def fake_guard(api: mockapi.MockApi, clock: FakeClock, ledger_path: Path, cap: str = "5", *, rpm: int = 60, itpm: int = 60_000,
               otpm: int = 12_000, seed: int = 14, **kw) -> llmguard.Guard:
    ledger = llmguard.Ledger(ledger_path, cap, clock)
    return llmguard.Guard(local_sender(api), MODEL, rpm, itpm, otpm, ledger, clock=clock, rng=random.Random(seed), **kw)


def naive_burst(url: str, n: int) -> list[int]:
    """제한 없이 n개를 한꺼번에 보냄(나쁜 예)."""
    send = llmguard.http_sender(url, "mock")
    statuses: list[int] = [0] * n
    barrier = threading.Barrier(n)

    def one(k: int) -> None:
        barrier.wait()
        statuses[k] = send(payload(f"문서 {k}번 요약")).status

    threads = [threading.Thread(target=one, args=(k,)) for k in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return statuses


def guarded_burst(url: str, n: int, ledger_path: Path, rpm: int, itpm: int, otpm: int) -> tuple[list[int], float, llmguard.Guard]:
    """같은 n개를 Guard를 거쳐 동시에 맡김(스레드 n개, 동시 실행은 4개까지)."""
    ledger = llmguard.Ledger(ledger_path, "5", llmguard.Clock())
    guard = llmguard.Guard(llmguard.http_sender(url, "mock"), MODEL, rpm, itpm, otpm, ledger, max_concurrency=4,
                           rng=random.Random(14))
    statuses: list[int] = [0] * n

    def one(k: int) -> None:
        p = payload(f"문서 {k}번 요약")
        try:
            statuses[k] = guard.call(p, estimate(p), est_output_tokens=64).status
        except llmguard.GuardError as e:
            statuses[k] = getattr(e, "status", None) or -1

    t0 = time.monotonic()
    threads = [threading.Thread(target=one, args=(k,)) for k in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return statuses, time.monotonic() - t0, guard
