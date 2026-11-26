r"""속성 기반 무작위 시험과 반례 축소 (가이드 SW-015 실습 자료, MIT — docs/practice/LICENSE).

외부 패키지 없이 random.Random(시드)로 입력을 만들고, 성질(불변식)이 깨지는 입력을 찾으면 더 작은 입력으로 줄여
'가장 작은 반례'를 보여 준다.

    python propcheck.py <money.py가 있는 폴더> [--cases 1000] [--seed 1] [--max-total 100000] [--max-n 50]

split_amount(total, n)의 성질: 결과가 n개 · 합이 total · 가장 큰 몫과 작은 몫의 차이가 1 이하 · 모두 0 이상 정수.
종료 코드: 0 반례 없음, 1 반례 있음, 2 입력 오류.
"""
from __future__ import annotations

import argparse
import importlib.util
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def violation(split, total: int, n: int) -> str | None:
    try:
        parts = split(total, n)
    except Exception as e:  # 성질 검사에서는 예외도 반례
        return f"예외 {type(e).__name__}: {e}"
    if len(parts) != n:
        return f"개수 {len(parts)} != n {n}"
    if not all(isinstance(p, int) and p >= 0 for p in parts):
        return f"0 이상 정수가 아닌 몫 {parts}"
    if sum(parts) != total:
        return f"합 {sum(parts)} != total {total}"
    if max(parts) - min(parts) > 1:
        return f"몫 차이 {max(parts) - min(parts)} > 1"
    return None


def shrink(split, total: int, n: int) -> tuple[int, int]:
    """여전히 실패하는 더 작은 입력으로 계속 줄인다(크기 = total + n)."""
    while True:
        # 반으로 줄이면 짝수만 남아 반례가 사라질 수 있어(홀수 total) total//2 + 1, total-1, total-2 등도 함께 시도한다
        candidates = {(total // 2, n), (total // 2 + 1, n), (total - 1, n), (total - 2, n), (0, n), (1, n),
                      (total, n // 2), (total, n - 1), (total, 1), (total, 2), (total // 2, n // 2)}
        for t, k in sorted(candidates, key=lambda x: (x[0] + x[1], x)):
            if t >= 0 and k >= 1 and (t, k) != (total, n) and violation(split, t, k):
                total, n = t, k
                break
        else:
            return total, n


def run(split, cases: int, seed: int, max_total: int, max_n: int) -> tuple[tuple[int, int], tuple[int, int], str] | None:
    rng = random.Random(seed)
    for _ in range(cases):
        total, n = rng.randint(0, max_total), rng.randint(1, max_n)
        if violation(split, total, n):
            small = shrink(split, total, n)
            return (total, n), small, violation(split, *small)
    return None


def load(folder: Path):
    path = folder / "money.py"
    if not path.is_file():
        raise FileNotFoundError(path)
    spec = importlib.util.spec_from_file_location("money_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.split_amount


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="split_amount 속성 기반 무작위 시험과 반례 축소")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--cases", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-total", type=int, default=100000)
    ap.add_argument("--max-n", type=int, default=50)
    a = ap.parse_args(argv)
    try:
        if a.cases < 1 or a.max_total < 0 or a.max_n < 1:
            raise ValueError("--cases·--max-n은 1 이상, --max-total은 0 이상")
        split = load(a.folder)
    except (FileNotFoundError, ValueError, SyntaxError) as e:
        print(f"입력 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    found = run(split, a.cases, a.seed, a.max_total, a.max_n)
    if found is None:
        print(f"반례 없음: 무작위 {a.cases:,}개(시드 {a.seed}, total 0~{a.max_total:,}, n 1~{a.max_n})")
        return 0
    first, small, why = found
    print(f"반례 발견: split_amount{first} -> 축소 -> 가장 작은 반례 split_amount{small} = {split(*small)}: {why}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
