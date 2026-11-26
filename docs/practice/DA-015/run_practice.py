"""DA-015 실습 실행기: 단위 테스트 → 표본 데이터 4종 분석 → 표본 크기 → 시뮬레이션(거짓 양성·검정력·신뢰구간)
→ scipy 교차 확인 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import abtest as ab  # noqa: E402

out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE, timeout: int = 600) -> tuple[int, str]:
    """captured=True: UTF-8 모드 없이(시스템 로캘 인코딩) 출력을 파이프로 받는다 — 에이전트 셸·CI와 같은 방식."""
    env = dict(os.environ)
    cmd = [sys.executable, *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    try:
        import scipy
        scipy_ver = scipy.__version__
    except ImportError:
        scipy_ver = None
    log(f"# DA-015 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · scipy {scipy_ver or '없음(교차 확인 건너뜀)'}")
    log("")

    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_abtest"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(line)
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "19", "단위 테스트 19개 통과")
    if scipy_ver:
        expect(not re.search(r"\.\.\. skipped|skipped=", text), "scipy 교차 확인 시험도 건너뛰지 않고 실행됨")

    with tempfile.TemporaryDirectory(prefix="da015-") as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        run(["sample_data.py", str(t / "data")])

        log("")
        log("## 2. 표본 데이터 4종 분석 (python abtest.py analyze <임시>/data/<이름>.csv)")
        cases = [
            ("normal", 0, ["p=0.3", "-> 유의", "+0.84%p"]),
            ("srm", 4, ["실패(p < 0.001)", "해석하지 마세요"]),
            ("small", 0, ["-5.95%p", "-> 유의"]),
            ("leak", 4, ["40명 -> 실패"]),
        ]
        for name, want_code, wants in cases:
            code, text = run(["abtest.py", "analyze", str(t / "data" / f"{name}.csv")])
            log(f"$ python abtest.py analyze <임시>/data/{name}.csv   (종료 코드 {code})")
            log(mask(text))
            expect(code == want_code and all(w in text for w in wants), f"{name}: 종료 코드 {want_code}, {' · '.join(wants)} 포함")

        log("")
        log("## 3. 표본 크기 (python abtest.py size)")
        for args, want in [(["--base", "0.10", "--mde", "0.01"], "그룹당 14,751명"), (["--base", "0.10", "--mde", "0.02"], "그룹당 3,841명")]:
            code, text = run(["abtest.py", "size", *args])
            log(f"$ python abtest.py size {' '.join(args)}   (종료 코드 {code})")
            log(text)
            expect(code == 0 and want in text, want)

        log("")
        RUNS = 20000
        log(f"## 4. 시뮬레이션 (시드 고정, {RUNS:,}회씩 · ±는 시뮬레이션 횟수에서 오는 95% 오차)")
        log("### 4-1. A/A에서 결과를 몇 번 보느냐에 따른 거짓 양성률 (전환율 10%, 그룹당 10,000명)")
        rates = {}
        for looks in (1, 2, 5, 10, 20):
            mode = "fixed" if looks == 1 else "peeking"
            r = ab.simulate(mode, 0.10, 10000, looks, RUNS, seed=1)
            rates[looks] = r["positive_rate"]
            log(f"  {looks:>2}번 보기: 유의 판정 {r['positive_rate'] * 100:5.1f}% ±{ab.mc_error(r['positive_rate'], RUNS) * 100:.1f}%p"
                + (f" (마지막 전에 멈춘 실행이 전체의 {r['stopped_early_rate'] * 100:.1f}%)" if looks > 1 else ""))
        expect(0.045 <= rates[1] <= 0.055, f"한 번만 보면 명목 5% 근처 (실제 {rates[1] * 100:.1f}%)")
        expect(rates[1] < rates[2] < rates[5] < rates[10] < rates[20], "보는 횟수가 늘수록 거짓 양성률이 커짐")
        for runs in (2000, RUNS):
            code, text = run(["abtest.py", "simulate", "--mode", "peeking", "--runs", str(runs)])
            log(f"$ python abtest.py simulate --mode peeking --runs {runs}   (종료 코드 {code})")
            log(text)

        log("### 4-2. 검정력: 계획한 표본 크기와 작은 표본")
        for n, label in [(3841, "size 결과(그룹당 3,841명)"), (300, "small.csv와 같은 규모(그룹당 300명)")]:
            args = ["--mode", "fixed", "--p", "0.10", "--p-treat", "0.12", "--n", str(n), "--seed", "2", "--runs", str(RUNS)]
            code, text = run(["abtest.py", "simulate", *args])
            log(f"$ python abtest.py simulate {' '.join(args)}   ({label}, 종료 코드 {code})")
            log(text)
            power = float(re.search(r"유의 판정 ([\d.]+)%", text).group(1))
            if n == 3841:
                expect(78 <= power <= 82, f"계획한 크기에서 검정력 80% 근처 (실제 {power}%)")
            else:
                expect(power < 30, f"그룹당 300명이면 검정력이 낮음 (실제 {power}%)")

        log(f"### 4-3. 95% 신뢰구간 포함률 (진짜 차이 +3%p, 그룹당 2,000명, {RUNS:,}회)")
        rng, hits = random.Random(3), 0
        for _ in range(RUNS):
            r = ab.two_proportion(rng.binomialvariate(2000, 0.10), 2000, rng.binomialvariate(2000, 0.13), 2000)
            hits += r.ci_low <= 0.03 <= r.ci_high
        cover = hits / RUNS
        log(f"  진짜 차이를 담은 구간: {hits:,}/{RUNS:,} = {cover * 100:.1f}% ±{ab.mc_error(cover, RUNS) * 100:.1f}%p")
        expect(0.94 <= cover <= 0.96, "포함률 95% 근처")

        log("### 4-4. small.csv를 시드 1~3,000으로 만들면 '반대 방향으로 유의'가 몇 번 나오는가")
        import sample_data
        hits_seeds = []
        for seed in range(1, 3001):
            rows = sample_data.experiment(seed, 600, 0.10, 0.12)
            a = [c for _, v, c in rows if v == "A"]
            b = [c for _, v, c in rows if v == "B"]
            r = ab.two_proportion(sum(a), len(a), sum(b), len(b))
            if r.p_value < 0.05 and r.diff < 0:
                hits_seeds.append(seed)
        log(f"  진짜는 B가 +2%p 높은데 'B가 유의하게 낮다'가 나온 시드: {len(hits_seeds)}개/3,000 "
            f"({len(hits_seeds) / 30:.2f}%) · {', '.join(map(str, hits_seeds))}")
        expect(7 in hits_seeds and len(hits_seeds) / 3000 < 0.01, "드문 경우(1% 미만)이고 small.csv의 시드 7이 그중 하나")

        log("")
        log("## 5. scipy 교차 확인 (normal.csv 집계값)")
        if scipy_ver:
            from scipy import stats as sps
            r = ab.two_proportion(2018, 20103, 2164, 19897)
            table = [[2018, 20103 - 2018], [2164, 19897 - 2164]]
            _, p_plain, _, _ = sps.chi2_contingency(table, correction=False)
            _, p_yates, _, _ = sps.chi2_contingency(table)
            log(f"  abtest z 검정 p           = {r.p_value:.10f}")
            log(f"  chi2_contingency(correction=False) p = {p_plain:.10f}")
            log(f"  chi2_contingency(기본값, Yates 보정) p = {p_yates:.10f}")
            expect(abs(r.p_value - p_plain) < 1e-12, "보정 없는 카이제곱과 z 검정 p값이 같음")
            expect(p_yates > p_plain, "기본값(Yates 보정)은 p값이 더 큼 - 같은 데이터인데 다른 값이 나오는 함정")
            chi2, p = ab.srm_test(20103, 19419)
            res = sps.chisquare([20103, 19419], f_exp=[(20103 + 19419) / 2] * 2)
            log(f"  SRM(srm.csv): abtest p = {p:.10f} · scipy chisquare p = {res.pvalue:.10f}")
            expect(abs(p - res.pvalue) < 1e-12, "SRM p값이 scipy chisquare와 같음")
        else:
            log("  scipy가 없어 건너뜀(선택 사항)")

        log("")
        log("## 6. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("p값을 단측으로(2배 빠뜨림)", "    return math.erfc(abs(z) / math.sqrt(2))\n",
             "    return math.erfc(abs(z) / math.sqrt(2)) / 2\n", "test_abtest.Statistics.test_two_proportion_matches_hand_calculation"),
            ("SRM 판정 끄기", "    srm_ok = p_srm >= srm_alpha\n", "    srm_ok = True\n", "test_abtest.CsvAndExitCodes.test_exit_codes"),
            ("중복 행을 사용자로 합치지 않기", "                dup += 1\n                group[uid] = max(group[uid], int(conv))\n",
             "                dup += 1\n                group[uid + '#' + str(dup)] = int(conv)\n", "test_abtest.CsvAndExitCodes.test_duplicate_rows_are_merged_per_user"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_abtest.py", "sample_data.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "abtest.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "abtest.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError", "KeyError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 7. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["abtest.py", "analyze", str(t / "data" / "normal.csv")], captured=True)
        log(f"$ python abtest.py analyze <임시>/data/normal.csv   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "Traceback" not in text and "신뢰구간" in text, "중단 없이 결과 출력(콘솔 인코딩에 없는 문자는 ?로)")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/DA-015/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
