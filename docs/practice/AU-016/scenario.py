"""AU-016 실습용 원본 폴더와 가짜 시계 (MIT — docs/practice/LICENSE). 내용은 가짜이고 개인정보가 없다."""
from __future__ import annotations

import datetime as dt
import os
import random
from pathlib import Path

T0 = dt.datetime(2026, 11, 1, 9, 0, 0, tzinfo=dt.timezone.utc)


class Clock:
    """스냅숏 ID·만든 시각을 정해진 값으로(정리 시험에서 날짜를 옮기기 위해)."""

    def __init__(self, t: dt.datetime = T0):
        self.t = t

    def __call__(self) -> dt.datetime:
        return self.t

    def advance(self, **kw) -> None:
        self.t += dt.timedelta(**kw)


def craft_manifest(repo, sid: str, manifest: dict) -> None:
    """목록을 바꾸고 확인 값도 함께 맞춰 씀 - 저장소 전체를 손에 쥔 사람이 만든 목록을 흉내(경로 검사 시험용)."""
    repo.write_manifest(sid, manifest)


def build(base: Path) -> Path:
    src = base / "원본"
    rng = random.Random(16)
    report = "11월 결산\n매출 1,234,000원\n비용 987,000원\n".encode("utf-8")
    files = {
        "보고서/2026-11 결산.txt": report,
        "보고서/2026-11 결산 사본.txt": report,  # 같은 내용 — 보관본은 하나
        "사진/a.bin": bytes(rng.getrandbits(8) for _ in range(200_000)),
        "설정/app.ini": b"[app]\nlang = ko\n",
        "메모.txt": "할 일: 백업 복원 시험\n".encode("utf-8"),
        "빈 파일.txt": b"",
        "cache/run.tmp": b"temporary",
    }
    for rel, data in files.items():
        p = src.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (src / "빈 폴더").mkdir()
    old = T0.timestamp() - 86400
    for p in src.rglob("*"):
        if p.is_file():
            os.utime(p, (old, old))  # 수정 시각을 정해 둠(증분 판단이 시각에 기대므로)
    return src
