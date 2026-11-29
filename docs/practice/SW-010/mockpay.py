"""모의 결제 회사 (가이드 SW-010 실습 자료, MIT — docs/practice/LICENSE).

실제 돈·카드 정보는 다루지 않는다. 결제를 만들고(멱등), 결과 이벤트를 만들어, 상점의 웹훅으로 서명해 보낸다.
실제 결제 회사처럼 같은 이벤트를 두 번 보내거나, 순서를 바꾸거나, 다른 비밀로 서명하거나, 옛 시각으로 서명하는 것을 흉내 낼 수 있다.
서명 형식: 머리글 `Mockpay-Signature: t=<유닉스 초>,v1=<HMAC-SHA256('t.' + 본문 원문)의 16진>` (이 실습이 정한 이름).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time


class MockPay:
    def __init__(self, secret: bytes, clock=time.time):
        self.secret, self.clock = secret, clock
        self.payments: dict[str, dict] = {}
        self.by_key: dict[str, dict] = {}
        self.seq = self.evseq = 0
        self.lock = threading.Lock()
        self.fail_next = False

    def create_payment(self, order_id: str, amount: int, currency: str, idempotency_key: str) -> dict:
        with self.lock:
            if self.fail_next:
                self.fail_next = False
                raise ConnectionError("모의 결제 회사가 응답하지 않음")
            if idempotency_key in self.by_key:  # 같은 키면 같은 결제(두 번 만들지 않음)
                return self.by_key[idempotency_key]
            self.seq += 1
            p = {"id": f"pay_{self.seq:04d}", "order_id": order_id, "amount": amount, "currency": currency,
                 "status": "requires_confirmation"}
            self.payments[p["id"]] = self.by_key[idempotency_key] = p
            return p

    def event(self, payment_id: str, outcome: str, amount: int | None = None) -> dict:
        """outcome: 'succeeded' | 'failed'. amount를 주면 금액을 바꾼(잘못된) 이벤트를 만든다."""
        with self.lock:
            p = self.payments[payment_id]
            self.evseq += 1
            return {"id": f"evt_{self.evseq:04d}", "type": f"payment.{outcome}", "created": int(self.clock()),
                    "data": {"payment_id": p["id"], "order_id": p["order_id"],
                             "amount": p["amount"] if amount is None else amount, "currency": p["currency"]}}

    def signed(self, event: dict, t: int | None = None, secret: bytes | None = None) -> tuple[bytes, str]:
        body = json.dumps(event, ensure_ascii=False).encode("utf-8")
        t = int(self.clock()) if t is None else t
        sig = hmac.new(secret or self.secret, f"{t}.".encode("ascii") + body, hashlib.sha256).hexdigest()
        return body, f"t={t},v1={sig}"

    def deliver(self, event: dict, send, tries: int = 3) -> list[int]:
        """send(본문, 서명 머리글) → 상태 코드. 2xx가 아니면 다시 보냄(실제 회사처럼). 받은 상태 코드 목록을 돌려준다."""
        codes = []
        for _ in range(tries):
            body, header = self.signed(event)
            codes.append(send(body, header))
            if 200 <= codes[-1] < 300:
                break
        return codes
