r"""A/B 실험 결과 해석 도구 (가이드 DA-015 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(csv·math·statistics·random)만 쓴다.

    python abtest.py analyze <data.csv> [--control A] [--treatment B] [--expected-ratio 0.5] [--alpha 0.05] [--srm-alpha 0.001]
    python abtest.py size --base 0.10 --mde 0.01 [--alpha 0.05] [--power 0.8]
    python abtest.py simulate --mode fixed|peeking [--p 0.10] [--n 10000] [--looks 10] [--runs 2000] [--seed 1]

입력 CSV: 머리글 user_id,variant,converted (converted는 0 또는 1). 한 사용자의 여러 행은 사용자 단위로 합친다(하나라도 1이면 1).

설계 근거 (2026-11-26 확인):
- 두 비율 비교 z 검정: NIST/SEMATECH e-Handbook 7.3.3 Case 1 — 합동 비율 p̂=(x1+x2)/(n1+n2),
  z=(p̂1-p̂2)/sqrt(p̂(1-p̂)(1/n1+1/n2)), 표본이 충분히 클 때의 정규 근사. 작은 표본은 같은 절 Case 2(Fisher 정확 검정).
- 표본 비율 불일치(SRM): 관찰한 그룹 비율이 설계한 비율과 다른 상황(Fabijan 외, KDD 2019). 두 그룹이면 자유도 1의
  카이제곱 적합도 검정이고, 자유도 1의 p값은 erfc(sqrt(카이제곱/2))로 정확히 계산된다.
- 차이의 신뢰구간은 각 그룹 분산을 따로 쓰는 정규 근사(Wald)다. 이 실습은 시뮬레이션으로 포함률을 확인한다.
- 미리 정한 표본 크기 전에 결과를 반복해서 보고 멈추면(peeking) 고정 표본 p값은 믿을 수 없다
  (Johari 외, "Always Valid Inference", arXiv 1512.04922) -> simulate로 거짓 양성률을 직접 잰다.

종료 코드: 0 분석 완료(유의 여부와 무관), 2 입력 오류, 3 실행 오류, 4 신뢰 점검 실패(SRM·배정 누수) — 결과를 해석하지 말 것.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist

EXIT_OK, EXIT_INPUT, EXIT_RUN, EXIT_UNTRUSTED = 0, 2, 3, 4
Z = NormalDist()
SMALL_COUNT = 10  # 이 가이드의 경험칙: 그룹마다 전환·비전환이 10개 미만이면 정규 근사를 믿지 않고 경고


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------- 통계 계산 ----------

def two_sided_p(z: float) -> float:
    """표준정규 양측 p값. 1-cdf 대신 erfc를 써서 아주 작은 p값도 0으로 뭉개지지 않게 한다."""
    return math.erfc(abs(z) / math.sqrt(2))


@dataclass
class Result:
    x1: int
    n1: int
    x2: int
    n2: int
    p1: float
    p2: float
    diff: float  # p2 - p1 (처리 - 대조)
    ci_low: float
    ci_high: float
    z: float
    p_value: float
    lift: float | None  # 상대 변화 (p2-p1)/p1, p1=0이면 None


def two_proportion(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> Result:
    if min(n1, n2) <= 0:
        raise InputError("그룹마다 사용자가 1명 이상 있어야 합니다.")
    if not (0 <= x1 <= n1 and 0 <= x2 <= n2):
        raise InputError("전환 수가 사용자 수를 넘습니다.")
    p1, p2 = x1 / n1, x2 / n2
    pooled = (x1 + x2) / (n1 + n2)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se_pooled == 0:
        raise InputError("두 그룹 모두 전환이 0%이거나 100%라 검정할 수 없습니다.")
    z = (p2 - p1) / se_pooled  # 검정은 '차이 없음' 가정 아래의 합동 표준오차(NIST 7.3.3)
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)  # 구간은 그룹별 분산(Wald)
    zc = Z.inv_cdf(1 - alpha / 2)
    diff = p2 - p1
    return Result(x1, n1, x2, n2, p1, p2, diff, diff - zc * se, diff + zc * se, z, two_sided_p(z),
                  (diff / p1) if p1 > 0 else None)


def srm_test(n1: int, n2: int, expected_ratio: float = 0.5) -> tuple[float, float]:
    """표본 비율 불일치 검정(두 그룹, 자유도 1). expected_ratio = 대조 그룹의 기대 비율. (카이제곱, p값)."""
    if not 0 < expected_ratio < 1:
        raise InputError("--expected-ratio는 0과 1 사이여야 합니다.")
    total = n1 + n2
    e1, e2 = total * expected_ratio, total * (1 - expected_ratio)
    chi2 = (n1 - e1) ** 2 / e1 + (n2 - e2) ** 2 / e2
    return chi2, math.erfc(math.sqrt(chi2 / 2))  # 자유도 1 카이제곱 = 표준정규의 제곱


def sample_size(base: float, mde: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """그룹당 필요한 사용자 수(양측, 같은 크기 두 그룹, 정규 근사). mde는 절대 차이(예: 0.01 = 1%p)."""
    p1, p2 = base, base + mde
    if not (0 < p1 < 1 and 0 < p2 < 1) or mde == 0:
        raise InputError("--base와 --base+--mde는 0과 1 사이여야 하고 --mde는 0이 아니어야 합니다.")
    if not (0 < alpha < 1 and 0 < power < 1):
        raise InputError("--alpha와 --power는 0과 1 사이여야 합니다.")
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    pbar = (p1 + p2) / 2
    n = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / mde ** 2
    return math.ceil(n)


def mc_error(rate: float, runs: int) -> float:
    """시뮬레이션 비율의 95% 몬테카를로 오차(정규 근사): 1.96 × √(r(1-r)/runs)."""
    return Z.inv_cdf(0.975) * math.sqrt(rate * (1 - rate) / runs)


def simulate(mode: str, p: float, n: int, looks: int, runs: int, seed: int, alpha: float = 0.05,
             p_treat: float | None = None) -> dict[str, float]:
    """두 그룹 실험을 runs번 흉내 낸다. p_treat가 없으면 A/A(진짜 차이 없음).

    fixed: 그룹당 n명을 다 모은 뒤 한 번만 검정. peeking: n/looks명마다 검정하고 처음 유의하면 멈춤.
    결과: 'positive_rate'(유의 판정 비율). A/A면 거짓 양성률, 진짜 차이가 있으면 검정력이다.
    'wrong_sign_rate': 진짜 차이가 있을 때, 유의 판정이면서 방향(부호)까지 반대인 비율.
    """
    if mode not in ("fixed", "peeking"):
        raise InputError("--mode는 fixed 또는 peeking입니다.")
    if not (0 < p < 1) or n < looks or looks < 1 or runs < 1:
        raise InputError("--p는 0과 1 사이, --n은 --looks 이상, --runs는 1 이상이어야 합니다.")
    q = p if p_treat is None else p_treat
    rng = random.Random(seed)
    step = n // looks
    positives = stopped_early = wrong_sign = 0
    for _ in range(runs):
        x1 = x2 = m = 0
        hit = False
        for look in range(1, looks + 1):
            k = step if look < looks else n - step * (looks - 1)
            x1 += rng.binomialvariate(k, p)
            x2 += rng.binomialvariate(k, q)
            m += k
            if mode == "peeking" or look == looks:
                pooled = (x1 + x2) / (2 * m)
                se = math.sqrt(pooled * (1 - pooled) * 2 / m)
                if se > 0 and two_sided_p((x2 - x1) / m / se) < alpha:
                    hit = True
                    stopped_early += look < looks
                    wrong_sign += q != p and (x2 > x1) != (q > p)
                    break
        positives += hit
    return {"positive_rate": positives / runs, "stopped_early_rate": stopped_early / runs,
            "wrong_sign_rate": wrong_sign / runs, "runs": runs}


# ---------- 입력 ----------

@dataclass
class Data:
    rows: int
    users: dict[str, dict[str, int]]  # variant -> {user_id: converted}
    duplicate_rows: int
    leaked: set[str]  # 두 그룹 모두에 있는 사용자


def load_csv(path: Path, control: str, treatment: str) -> Data:
    if not path.is_file():
        raise InputError(f"파일이 없습니다: {path}")
    if control == treatment:
        raise InputError("--control과 --treatment가 같습니다.")
    users: dict[str, dict[str, int]] = {control: {}, treatment: {}}
    try:
        return _read(path, control, treatment, users)
    except UnicodeDecodeError as e:
        raise InputError(f"UTF-8로 읽을 수 없습니다({e.reason}, {e.start}바이트 근처). CSV를 UTF-8로 저장하세요.") from None


def _read(path: Path, control: str, treatment: str, users: dict[str, dict[str, int]]) -> Data:
    rows = dup = 0
    unknown: dict[str, int] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        need = {"user_id", "variant", "converted"}
        if reader.fieldnames is None or not need <= set(reader.fieldnames):
            raise InputError(f"머리글에 {', '.join(sorted(need))} 열이 있어야 합니다(실제: {reader.fieldnames}).")
        for line_no, r in enumerate(reader, start=2):
            rows += 1
            uid, var, conv = (r["user_id"] or "").strip(), (r["variant"] or "").strip(), (r["converted"] or "").strip()
            if not uid:
                raise InputError(f"{line_no}행: user_id가 비어 있습니다.")
            if conv not in ("0", "1"):
                raise InputError(f"{line_no}행: converted는 0 또는 1이어야 합니다(실제: {conv!r}).")
            if var not in users:
                unknown[var] = unknown.get(var, 0) + 1
                continue
            group = users[var]
            if uid in group:
                dup += 1
                group[uid] = max(group[uid], int(conv))
            else:
                group[uid] = int(conv)
    if unknown:
        listed = ", ".join(f"{k!r} {v}행" for k, v in sorted(unknown.items()))
        raise InputError(f"알 수 없는 variant: {listed} (--control {control!r} --treatment {treatment!r}로 지정)")
    leaked = set(users[control]) & set(users[treatment])
    return Data(rows, users, dup, leaked)


# ---------- 출력 ----------

def pct(v: float) -> str:
    return f"{v * 100:.2f}%"


def pp(v: float) -> str:
    return f"{v * 100:+.2f}%p"


def analyze(path: Path, control: str, treatment: str, expected_ratio: float, alpha: float, srm_alpha: float) -> int:
    if not (0 < alpha < 1 and 0 < srm_alpha < 1):
        raise InputError("--alpha와 --srm-alpha는 0과 1 사이여야 합니다.")
    d = load_csv(path, control, treatment)
    a = {u: c for u, c in d.users[control].items() if u not in d.leaked}
    b = {u: c for u, c in d.users[treatment].items() if u not in d.leaked}
    n1, n2, x1, x2 = len(a), len(b), sum(a.values()), sum(b.values())
    print(f"데이터: {d.rows:,}행 · 사용자 {n1 + n2 + len(d.leaked):,}명"
          + (f" (중복 행 {d.duplicate_rows:,}개는 사용자 단위로 합침)" if d.duplicate_rows else ""))

    print("신뢰 점검")
    chi2, p_srm = srm_test(n1, n2, expected_ratio)
    srm_ok = p_srm >= srm_alpha
    r1 = round(expected_ratio * 100)
    print(f"  표본 비율(SRM): {control} {n1:,} · {treatment} {n2:,} (기대 {r1}:{100 - r1}) · 카이제곱 {chi2:.2f} "
          f"· p={p_srm:.4g} -> {'통과' if srm_ok else f'실패(p < {srm_alpha:g})'}")
    leak_ok = not d.leaked
    print(f"  배정 누수(두 그룹 모두에 있는 사용자): {len(d.leaked):,}명"
          + (" -> 통과" if leak_ok else " -> 실패(그 사용자는 분석에서 뺌)"))

    res = two_proportion(x1, n1, x2, n2, alpha)
    trusted = srm_ok and leak_ok
    print(f"결과 ({treatment} - {control})" + ("" if trusted else " - 참고용, 해석하지 마세요"))
    print(f"  전환율: {control} {pct(res.p1)} ({x1:,}/{n1:,}) · {treatment} {pct(res.p2)} ({x2:,}/{n2:,})")
    lift = f" · 상대 변화 {res.lift * 100:+.1f}%" if res.lift is not None else ""
    conf = round((1 - alpha) * 100)
    print(f"  차이: {pp(res.diff)} · {conf}% 신뢰구간 [{pp(res.ci_low)}, {pp(res.ci_high)}]{lift}")
    sig = res.p_value < alpha
    print(f"  검정: z={res.z:.2f} · p={res.p_value:.4g} (양측, α={alpha:g}) -> {'유의' if sig else '유의하지 않음'}")
    if min(x1, n1 - x1, x2, n2 - x2) < SMALL_COUNT:
        print(f"  주의: 어떤 그룹의 전환 또는 비전환이 {SMALL_COUNT}명 미만입니다. 정규 근사가 맞지 않을 수 있어 "
              "Fisher 정확 검정(NIST 7.3.3 Case 2)을 쓰세요.")
    # 검정은 합동 표준오차, 구간은 그룹별 표준오차라 그룹 크기가 다를 때 경계에서 판정이 엇갈릴 수 있다
    ci_excludes_zero = res.ci_low > 0 or res.ci_high < 0
    split = sig != ci_excludes_zero
    if split:
        print(f"  주의: 검정은 '{'유의' if sig else '유의하지 않음'}'인데 신뢰구간은 0을 "
              f"{'포함합니다' if sig else '포함하지 않습니다'}. 검정(합동 표준오차)과 구간(그룹별 표준오차)이 경계에서 다릅니다.")

    print("해석")
    if not trusted:
        print("  신뢰 점검에 실패했습니다. 배정·기록 과정의 결함을 먼저 찾으세요. 이 상태의 p값과 신뢰구간은 믿을 수 없습니다.")
        return EXIT_UNTRUSTED
    if split:
        print(f"  검정과 신뢰구간의 판정이 경계에서 엇갈립니다. 어느 쪽으로도 단정하지 말고, 계획한 인원이 다 모였는지와 "
              f"구간 {pp(res.ci_low)} ~ {pp(res.ci_high)}를 함께 보고하세요.")
    elif sig:
        word = "높다" if res.diff > 0 else "낮다"
        print(f"  처리 그룹({treatment})이 대조 그룹({control})보다 {word}고 볼 근거가 있습니다(유의수준 {alpha:g}). "
              f"효과 크기는 신뢰구간으로 말하세요: {pp(res.ci_low)} ~ {pp(res.ci_high)}.")
    else:
        print(f"  이 표본으로는 차이를 구별하지 못했습니다. '차이가 없다'는 뜻이 아닙니다 - "
              f"{pp(res.ci_low)} ~ {pp(res.ci_high)} 안의 값은 모두 데이터와 맞습니다.")
    print("  이 p값은 미리 정한 표본 크기에서 한 번만 본다는 가정의 값입니다. 중간에 여러 번 보고 멈췄다면 맞지 않습니다.")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="A/B 실험 결과 해석 (두 비율 비교, SRM 점검, 표본 크기, 엿보기 시뮬레이션)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="CSV 실험 데이터 분석")
    a.add_argument("csv", type=Path)
    a.add_argument("--control", default="A")
    a.add_argument("--treatment", default="B")
    a.add_argument("--expected-ratio", type=float, default=0.5, help="대조 그룹의 설계 비율(기본 0.5)")
    a.add_argument("--alpha", type=float, default=0.05)
    a.add_argument("--srm-alpha", type=float, default=0.001, help="SRM 판정 기준 p값(이 가이드의 기본값 0.001)")
    s = sub.add_parser("size", help="그룹당 필요한 사용자 수")
    s.add_argument("--base", type=float, required=True, help="대조 그룹의 예상 전환율(예: 0.10)")
    s.add_argument("--mde", type=float, required=True, help="찾고 싶은 최소 절대 차이(예: 0.01 = 1%%p)")
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    m = sub.add_parser("simulate", help="A/A 시뮬레이션: 한 번 보기(fixed) vs 여러 번 보고 멈추기(peeking)")
    m.add_argument("--mode", choices=["fixed", "peeking"], required=True)
    m.add_argument("--p", type=float, default=0.10, help="A의 전환율")
    m.add_argument("--p-treat", type=float, default=None, help="B의 진짜 전환율(없으면 A와 같음 = A/A)")
    m.add_argument("--n", type=int, default=10000, help="그룹당 최종 사용자 수")
    m.add_argument("--looks", type=int, default=10)
    m.add_argument("--runs", type=int, default=2000)
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("--alpha", type=float, default=0.05)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "analyze":
            return analyze(args.csv, args.control, args.treatment, args.expected_ratio, args.alpha, args.srm_alpha)
        if args.cmd == "size":
            n = sample_size(args.base, args.mde, args.alpha, args.power)
            print(f"그룹당 {n:,}명 (두 그룹 합계 {2 * n:,}명) · 기준 전환율 {pct(args.base)} · 최소 차이 {pp(args.mde)} "
                  f"· α={args.alpha:g} · 검정력 {args.power:g}")
            return EXIT_OK
        looks = 1 if args.mode == "fixed" else args.looks
        if args.p_treat is not None and not 0 < args.p_treat < 1:
            raise InputError("--p-treat는 0과 1 사이여야 합니다.")
        r = simulate(args.mode, args.p, args.n, looks, args.runs, args.seed, args.alpha, args.p_treat)
        how = "끝에서 한 번만 검정" if args.mode == "fixed" else f"{args.n // args.looks:,}명마다 {args.looks}번 보고 처음 유의하면 멈춤"
        err = f"±{mc_error(r['positive_rate'], args.runs) * 100:.1f}%p"
        if args.p_treat is None or args.p_treat == args.p:
            print(f"A/A {args.runs:,}회 (진짜 차이 없음, 전환율 {pct(args.p)}, 그룹당 {args.n:,}명, {how}): "
                  f"유의 판정 {r['positive_rate'] * 100:.1f}% {err} (= 거짓 양성률, 명목 α {args.alpha * 100:g}%; "
                  f"±는 시뮬레이션 횟수에서 오는 95% 오차)")
        else:
            print(f"A/B {args.runs:,}회 (진짜 전환율 A {pct(args.p)} · B {pct(args.p_treat)}, 그룹당 {args.n:,}명, {how}): "
                  f"유의 판정 {r['positive_rate'] * 100:.1f}% {err} (= 검정력) · 방향까지 반대로 유의 판정 "
                  f"{r['wrong_sign_rate'] * 100:.1f}%"
                  + (f"(유의 판정의 {r['wrong_sign_rate'] / r['positive_rate'] * 100:.1f}%)" if r["positive_rate"] else ""))
        return EXIT_OK
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, csv.Error) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN
    except Exception:
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
