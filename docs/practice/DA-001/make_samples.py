"""DA-001 실습용 표본 CSV를 만든다 (samples/ 폴더).

- orders_sample.csv : 일부러 문제를 넣은 주문 데이터(UTF-8 BOM 포함 - Excel 'CSV UTF-8' 저장 형태를 흉내)
- orders_clean.csv  : 같은 스키마를 모두 지키는 데이터(BOM 없음)
- orders_schema.json: 열 규칙

이름·주문은 모두 만들어 낸 가짜 데이터다.
"""
from __future__ import annotations

import sys

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "samples"

FLAWED = (
    "order_id,order_date, customer,region,quantity,unit_price,status,memo\r\n"
    "A-1001,2026-11-01,김하나,Seoul,2,15000,paid,\r\n"
    'A-1002,2026-11-02,이둘,Busan,1,8500,shipped,"문 앞에 두세요\r\n경비실 X"\r\n'   # 따옴표 안 줄바꿈
    "A-1003,2026-11-02,박셋,Daegu,3,4200,paid,\r\n"
    "A-1003,2026-11-03,최넷,Incheon,1,9900,paid,\r\n"                               # 키 중복
    "A-1005,2026-11-03,정다섯,Seoul,5,1200,cancelled,\r\n"
    "A-1005,2026-11-03,정다섯,Seoul,5,1200,cancelled,\r\n"                          # 완전 중복 행
    "A-1007,2026-11-04,,Busan,1,30000,paid,\r\n"                                    # 필수값 없음
    "A-1008,2026-13-01,한여덟,Daegu,2,5000,paid,\r\n"                               # 없는 날짜
    "A-1009,2026/11/05,윤아홉,Seoul,1,7000,shipped,\r\n"                            # 날짜 형식 다름
    "A-1010,2026-11-05,임열,Seoul ,-2,3000,paid,\r\n"                               # 값 뒤 공백, 음수 수량
    'A-1011,2026-11-06,오열하나,Busan,1,"12,000",paid,\r\n'                         # 천 단위 쉼표
    "A-1012,2026-11-06,서열둘,Gwangju,1,6000,paid,\r\n"                             # 허용값 아님
    "A-1013,2026-11-07,강열셋,Seoul,1,4000,NA,\r\n"                                 # NA = 결측
    "A-1014,2026-11-07,조열넷,Seoul,1,4000,paid,,extra\r\n"                         # 필드 1개 많음
    "A-1015,2026-11-08,배열다섯,Busan,1\r\n"                                        # 필드 부족
    ",,,,,,,\r\n"                                                                   # 빈 행
    "1016,2026-11-08,신열여섯,Daegu,2,2500,paid,\r\n"                               # 키 형식 불일치
)

CLEAN = (
    "order_id,order_date,customer,region,quantity,unit_price,status,memo\r\n"
    "A-2001,2026-11-10,김하나,Seoul,2,15000,paid,\r\n"
    'A-2002,2026-11-10,이둘,Busan,1,8500.5,shipped,"문 앞에 두세요"\r\n'
    "A-2003,2026-11-11,박셋,Daegu,3,4200,cancelled,\r\n"
    "A-2004,2026-11-12,최넷,Incheon,10,990,paid,재주문\r\n"
)

SCHEMA = {
    "key": "order_id",
    "columns": {
        "order_id": {"type": "str", "required": True, "pattern": r"^A-\d{4}$"},
        "order_date": {"type": "date", "required": True, "date_format": "%Y-%m-%d"},
        "customer": {"type": "str", "required": True},
        "region": {"type": "str", "required": True, "allowed": ["Seoul", "Busan", "Daegu", "Incheon"]},
        "quantity": {"type": "int", "required": True, "min": 1, "max": 1000},
        "unit_price": {"type": "float", "required": True, "min": 0},
        "status": {"type": "str", "required": True, "allowed": ["paid", "shipped", "cancelled"]},
        "memo": {"type": "str", "required": False},
    },
}


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> None:
    _safe_stdio()
    OUT.mkdir(exist_ok=True)
    (OUT / "orders_sample.csv").write_bytes(b"\xef\xbb\xbf" + FLAWED.encode("utf-8"))
    (OUT / "orders_clean.csv").write_bytes(CLEAN.encode("utf-8"))
    (OUT / "orders_schema.json").write_text(json.dumps(SCHEMA, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("samples/orders_sample.csv, samples/orders_clean.csv, samples/orders_schema.json 작성")


if __name__ == "__main__":
    main()
