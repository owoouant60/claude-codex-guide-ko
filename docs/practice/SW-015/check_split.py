"""git bisect run에 넘기는 판정 스크립트 (가이드 SW-015 실습 자료, MIT — docs/practice/LICENSE).

    git bisect run python -B <이 파일의 전체 경로>

현재 폴더(bisect가 체크아웃한 저장소)의 money.py를 불러와 버그 보고의 재현 사례를 돌린다.
종료 코드(git-bisect 문서의 규칙): 0 = 좋음(버그 없음), 1 = 나쁨(버그 재현), 125 = 이 커밋은 시험할 수 없음(건너뜀).
불러오기 단계의 실패(문법 오류·모듈 위쪽의 NameError·파일 없음 등)는 종류를 가리지 않고 125,
재현 사례를 돌리는 단계의 실패(예외 포함)만 1이다.
스크립트는 저장소 밖에 두고, 작업 트리를 바꾸지 않는다(.pyc도 쓰지 않음).
"""
from __future__ import annotations

import importlib.util
import os
import sys

sys.dont_write_bytecode = True  # 커밋을 오가는 동안 저장소에 __pycache__를 남기지 않는다

CASES = [(10000, 3), (10, 4), (1, 2), (0, 5), (7, 7)]  # 버그 보고의 사례 + 경계값


def load(folder: str):
    path = os.path.join(folder, "money.py")
    spec = importlib.util.spec_from_file_location("money_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def problems(split) -> list[str]:
    out = []
    for total, n in CASES:
        try:
            parts = split(total, n)
        except Exception as e:  # 재현 단계의 예외는 버그가 재현된 것(나쁨)으로 본다
            out.append(f"split_amount({total}, {n}) 예외 {type(e).__name__}: {e}")
            continue
        if len(parts) != n or sum(parts) != total or max(parts) - min(parts) > 1:
            out.append(f"split_amount({total}, {n}) = {parts} (합 {sum(parts)})")
    return out


def main() -> int:
    try:
        mod = load(os.getcwd())
        split = mod.split_amount
    except Exception as e:  # 불러오기 단계의 실패는 종류를 가리지 않고 '시험할 수 없음'
        print(f"시험할 수 없음(건너뜀): {type(e).__name__}: {e}")
        return 125
    bad = problems(split)
    if bad:
        print("나쁨: " + "; ".join(bad))
        return 1
    print("좋음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
