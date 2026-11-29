"""모의 LLM API 서버 (가이드 AI-014 실습 자료, MIT — docs/practice/LICENSE).

실제 모델을 부르지 않고, Claude Messages API의 '모양'만 흉내 낸다(실제 API가 아님, 실제 한도 값도 아님).
- MockApi: 요청 하나를 받아 (상태, 머리글, 본문)을 돌려주는 논리. 시계를 넣으면 가짜 시간으로도 돈다.
- MockServer: 그 논리를 127.0.0.1의 HTTP 서버로 연다(POST /v1/messages).
- x-api-key·anthropic-version 머리글이 없으면 401·400.
- 서버 쪽에도 RPM·ITPM·OTPM 토큰 버킷이 있다. 요청 버킷은 1초 분량만 담아(60 RPM이면 초당 1번처럼) 몰아 보내면 429.
  넘으면 429 + retry-after + 오류 JSON({"type":"error","error":{...},"request_id":...}).
- 성공 응답은 usage(input_tokens·output_tokens·cache_creation_input_tokens·cache_read_input_tokens)와
  anthropic-ratelimit-{requests,input-tokens,output-tokens}-{limit,remaining,reset} 머리글, request-id를 준다.
- script로 미리 정한 실패를 차례로 낸다(overloaded 529, spend_cap 429, ramp 429, rate:N 429, server 500 등).
- 시험용 본문 필드 mock_output_tokens·mock_cache_read·mock_cache_write로 사용량을 정한다.
입력 토큰은 messages를 JSON으로 바꾼 길이 / 4로 셈한다(이 서버의 규칙 - 실제 토크나이저와 다름).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def estimate_tokens(messages) -> int:
    return math.ceil(len(json.dumps(messages, ensure_ascii=False)) / 4)


class Bucket:
    def __init__(self, per_minute: int, burst_seconds: float, now):
        self.limit, self.rate, self.now = per_minute, per_minute / 60.0, now
        self.cap = max(1.0, self.rate * burst_seconds)
        self.tokens, self.t = self.cap, now()

    def refill(self) -> None:
        t = self.now()
        self.tokens = min(self.cap, self.tokens + (t - self.t) * self.rate)
        self.t = t

    def wait(self, n: float) -> float:
        self.refill()
        return 0.0 if self.tokens >= n - 1e-6 else (n - self.tokens) / self.rate  # 부동소수 오차 허용

    def reset_at(self) -> str:
        secs = (self.cap - self.tokens) / self.rate
        return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=secs)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class MockApi:
    def __init__(self, rpm: int = 60, itpm: int = 60_000, otpm: int = 12_000, script: list[str] | None = None, now=None,
                 request_burst_s: float = 1.0, token_burst_s: float = 6.0):
        now = now or time.monotonic
        self.now = now
        self.buckets = {"requests": Bucket(rpm, request_burst_s, now), "input-tokens": Bucket(itpm, token_burst_s, now),
                        "output-tokens": Bucket(otpm, token_burst_s, now)}
        self.script = list(script or [])
        self.lock = threading.Lock()
        self.log: list[tuple[float, int]] = []  # (시각, 상태)
        self.bodies: list[bytes] = []  # 받은 본문(시험에서 '보내지 않았음'을 확인하려고)
        self.seq = 0

    def statuses(self) -> list[int]:
        return [s for _, s in self.log]

    def error(self, status: int, etype: str, message: str, rid: str, code: str | None = None, extra: dict | None = None):
        err = {"type": etype, "message": message}
        if code:
            err["details"] = {"error_code": code}
        return status, {"request-id": rid, **(extra or {})}, {"type": "error", "error": err, "request_id": rid}

    def handle(self, path: str, headers, raw: bytes):
        with self.lock:
            self.seq += 1
            self.bodies.append(raw)
            rid = f"req_mock_{self.seq:04d}"
            result = self._handle(path, headers, raw, rid)
            self.log.append((self.now(), result[0]))
            return result

    def _handle(self, path, headers, raw, rid):
        if path != "/v1/messages":
            return self.error(404, "not_found_error", "없는 경로", rid)
        if not headers.get("x-api-key"):
            return self.error(401, "authentication_error", "x-api-key 머리글이 없음", rid)
        if not headers.get("anthropic-version"):
            return self.error(400, "invalid_request_error", "anthropic-version 머리글이 없음", rid)
        try:
            req = json.loads(raw or b"{}")
            messages, max_tokens = req["messages"], int(req["max_tokens"])
        except (ValueError, KeyError, TypeError):
            return self.error(400, "invalid_request_error", "본문 형식이 틀림", rid)
        if self.script:
            action = self.script.pop(0)
            if action == "overloaded":
                return self.error(529, "overloaded_error", "모의: 일시적으로 과부하", rid)
            if action == "server_noretry":
                return self.error(500, "api_error", "모의: 내부 오류", rid, extra={"x-should-retry": "false"})
            if action == "server":
                return self.error(500, "api_error", "모의: 내부 오류", rid)
            if action == "spend_cap":  # 실제 문서: retry-after 없음
                return self.error(429, "rate_limit_error", "모의: 월 사용 한도에 닿음", rid, "enforced_spend_limit_reached")
            if action == "ramp":
                return self.error(429, "rate_limit_error", "모의: 사용량이 너무 빨리 늘어남", rid, "ramp_limit_exceeded",
                                  {"retry-after": "2"})
            if action.startswith("rate"):
                return self.error(429, "rate_limit_error", "모의: 요청 한도", rid,
                                  extra={"retry-after": action.split(":")[1] if ":" in action else "2"})
            if action == "user_spend_limit":
                return self.error(400, "invalid_request_error", "You have reached your specified API usage limits (mock)", rid)
            if action == "bad_request":
                return self.error(400, "invalid_request_error", "모의: 요청이 틀림", rid)
            # "ok"나 모르는 값이면 보통대로 처리
        inp = estimate_tokens(messages)
        cache_read, cache_write = int(req.get("mock_cache_read", 0)), int(req.get("mock_cache_write", 0))
        split = "mock_cache_write_5m" in req  # 있으면 응답에 5분·1시간 캐시 쓰기를 나눠 줌(usage.cache_creation)
        write_5m = int(req.get("mock_cache_write_5m", 0))
        cache_write += write_5m
        out = min(max_tokens, int(req.get("mock_output_tokens", 50)))
        need = {"requests": 1, "input-tokens": inp + cache_write, "output-tokens": out}  # 캐시 읽기는 ITPM에 넣지 않음
        for k, n in need.items():
            if n > self.buckets[k].limit:
                return self.error(429, "rate_limit_error", f"모의: 한 요청이 {k} 분당 한도보다 큼", rid)
        waits = {k: self.buckets[k].wait(min(n, self.buckets[k].cap)) for k, n in need.items()}
        worst = max(waits, key=waits.get)
        if waits[worst] > 0:
            return self.error(429, "rate_limit_error", f"모의: {worst} 한도를 넘음", rid,
                              extra={"retry-after": str(max(1, math.ceil(waits[worst]))), **self.rl_headers()})
        for k, n in need.items():
            self.buckets[k].tokens -= n
        body = {"id": f"msg_mock_{self.seq:04d}", "type": "message", "role": "assistant", "model": req.get("model"),
                "content": [{"type": "text", "text": "모의 응답"}], "stop_reason": "end_turn",
                "usage": {"input_tokens": inp, "output_tokens": out, "cache_creation_input_tokens": cache_write,  # envguard: allow (토큰 개수 필드, 비밀 아님)
                          "cache_read_input_tokens": cache_read}}
        if split:  # 문서: 캐시 쓰기 합계 = cache_creation 값들의 합
            body["usage"]["cache_creation"] = {  # envguard: allow (토큰 개수 필드, 비밀 아님)
                "ephemeral_5m_input_tokens": write_5m, "ephemeral_1h_input_tokens": cache_write - write_5m}  # envguard: allow (토큰 개수 필드, 비밀 아님)
        return 200, {"request-id": rid, **self.rl_headers()}, body

    def rl_headers(self) -> dict[str, str]:
        out = {}
        for kind, b in self.buckets.items():
            b.refill()
            out[f"anthropic-ratelimit-{kind}-limit"] = str(b.limit)
            out[f"anthropic-ratelimit-{kind}-remaining"] = str(max(0, int(b.tokens)))
            out[f"anthropic-ratelimit-{kind}-reset"] = b.reset_at()
        return out

    def local_send(self, payload: dict, headers: dict | None = None):
        """HTTP 없이 같은 프로세스에서 부름(가짜 시계 시험용). (상태, 소문자 머리글, 본문)."""
        h = {"x-api-key": "mock", "anthropic-version": "2023-06-01"} if headers is None else headers
        st, hd, body = self.handle("/v1/messages", h, json.dumps(payload).encode("utf-8"))
        return st, {k.lower(): v for k, v in hd.items()}, body


class MockServer:
    """with MockServer(api) as srv: srv.url -> http://127.0.0.1:<포트>"""

    def __init__(self, api: MockApi):
        self.api = api
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("content-length") or 0)
                raw = self.rfile.read(length)
                status, headers, body = outer.api.handle(self.path, self.headers, raw)
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            request_queue_size = 64

            def handle_error(self, request, client_address):
                pass

        self.Server, self.Handler = Server, Handler
        self.server = None
        self.url = ""

    def __enter__(self) -> "MockServer":
        self.server = self.Server(("127.0.0.1", 0), self.Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
