"""DA-005 실습 실행기: 단위 테스트 → 예제 자료 → I-MR 관리도(그림 저장) → σ 추정 비교 → 기준 구간 비교 →
규칙 묶음과 오경보(평균 런 길이 흉내) → 규격 한계와 관리 한계 → X̄-R 관리도 → 입력 검증 → 결함 사본 검출 →
출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt와 evidence/imr-<날짜>.svg 저장(임시 경로는 가림, 줄끝 LF)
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
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scenario  # noqa: E402
import spc  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for t in TMP_MARK:
        s = s.replace(t.replace("\\", "\\\\"), "<임시>").replace(t, "<임시>").replace(t.replace("\\", "/"), "<임시>")
    return s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def tool(*args) -> tuple[int, str]:
    return run([str(HERE / "spc.py"), *[str(a) for a in args]])


def first_signal_after(ch: spc.Chart, start: int) -> int | None:
    later = [i for i in ch.signals if i >= start]
    return min(later) + 1 if later else None  # 1부터 센 점 번호


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# DA-005 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_da005"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "14", "단위 테스트 14개 통과")

    with tempfile.TemporaryDirectory(prefix="da005-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        fill = scenario.write_csv(base / "fill.csv")
        dia = scenario.write_groups_csv(base / "dia.csv")
        xs = scenario.fill_weights()

        log("")
        log("## 2. 예제 자료(가짜 충전 무게 g, 목표 500, 공정 σ 0.6)")
        log("  1~49번째: 관리 상태 · 50~69번째: 평균이 +0.9g(1.5σ) 옮겨 감 · 70~80번째: 다시 맞췄지만 조금씩 오름")
        log("  앞 10개: " + ", ".join(f"{v:.2f}" for v in xs[:10]) + f" … (모두 {len(xs)}개)")
        log(f"  규격 한계(고객 요구) {scenario.SPEC[0]}~{scenario.SPEC[1]}g")

        log("")
        log("## 3. I-MR 관리도 - 처음 30개로 한계를 정하고(Phase I) 나머지를 감시(Phase II)")
        svg_path = base / "imr.svg"
        code, text = tool("imr", fill, "--column", "무게", "--baseline", 30, "--spec", "498,502", "--svg", svg_path)
        lines = text.splitlines()
        sig_lines = [ln for ln in lines if ln.startswith("  신호")]
        log(f"$ python spc.py imr fill.csv --column 무게 --baseline 30 --spec 498,502 --svg imr.svg   (종료 코드 {code})")
        log("\n".join(lines[:2] + sig_lines[:4] + [f"  … (신호 {len(sig_lines)}점 중 앞 4점만 보임)"] + lines[-3:]))
        ch = spc.imr_chart(xs, 30)
        first = first_signal_after(ch, 49)
        log(f"  옮겨 간 뒤(50번째부터) 첫 신호: {first}번째 점 · 기준 구간 신호 {sum(1 for i in ch.signals if i < 30)}점")
        expect(code == 1 and first is not None and first <= 55 and not any(i < 30 for i in ch.signals) and "벗어난 점 0개" in text,
               "옮겨 간 지 몇 점 안에 신호, 기준 구간에는 신호 없음, 모든 점이 규격 안이어도 관리 상태가 아님을 알림")

        log("")
        log("## 4. σ를 어떻게 추정하나 - 이동 범위(MR̄/1.128) 대 표준편차")
        mr_lim, _ = spc.imr_limits(xs[:30])
        sd_base = statistics.stdev(xs[:30])
        sd_all = statistics.stdev(xs)
        rows = []
        for label, sigma in (("MR̄/1.128(기준 30개)", mr_lim.sigma), ("표준편차(기준 30개)", sd_base), ("표준편차(전체 80개, 잘못)", sd_all)):
            lim = spc.Limits(mr_lim.center, sigma)
            sig = spc.check_rules(xs, lim, spc.RULE_SETS["basic"])
            rows.append((label, sigma, len(sig)))
            log(f"  {label}: σ {sigma:.4f} → 한계 {lim.lcl:.3f}~{lim.ucl:.3f} · 규칙 1 신호 {len(sig)}점")
        expect(rows[2][1] > rows[0][1] and rows[2][2] <= rows[0][2],
               "옮겨 간 구간까지 섞은 표준편차는 σ를 부풀려 한계가 넓어지고 신호가 줄어듦")

        log("")
        log("## 5. 기준 구간 - 옮겨 간 구간까지 넣어 한계를 다시 계산하면")
        absorbed = spc.imr_chart(xs, len(xs))
        log(f"  처음 30개로: 한계 {ch.limits.lcl:.3f}~{ch.limits.ucl:.3f} · 신호 {len(ch.signals)}점")
        log(f"  80개 전부로: 한계 {absorbed.limits.lcl:.3f}~{absorbed.limits.ucl:.3f} · 신호 {len(absorbed.signals)}점")
        expect(len(absorbed.signals) < len(ch.signals) and absorbed.limits.center > ch.limits.center,
               "문제 구간을 한계 계산에 넣으면 중심선이 따라 움직여 신호를 덜 냄 — 한계는 관리 상태였던 구간으로")

        log("")
        log("## 6. 규칙을 더하면 빨리 잡지만 오경보도 늘어남(평균 런 길이 흉내, 평균·σ를 아는 관리 상태 공정)")
        rng = random.Random(371)
        arl = {}
        for name in ("basic", "weco"):
            runs = [spc.run_length(rng, spc.RULE_SETS[name]) for _ in range(3000)]
            arl[name] = statistics.fmean(runs)
            log(f"  {name}({'1번' if name == 'basic' else '1~4번'}): 오경보까지 평균 {arl[name]:.1f}점(3,000번 흉내)")
        log("  참고: NIST e-Handbook — 1번 규칙만이면 평균 약 371점마다, WECO 규칙을 더하면 약 91.75점마다 오경보")
        det = {name: first_signal_after(spc.imr_chart(xs, 30, spc.RULE_SETS[name]), 49) for name in ("basic", "weco", "all")}
        log(f"  예제 자료에서 옮겨 간 뒤 첫 신호: basic {det['basic']}번째 · weco {det['weco']}번째 · all {det['all']}번째")
        expect(340 < arl["basic"] < 400 and 85 < arl["weco"] < 100 and det["weco"] is not None
               and (det["basic"] is None or det["weco"] <= det["basic"]),
               "흉내 낸 오경보 간격이 NIST 값(371·91.75) 근처, WECO는 옮겨 간 것을 1번 규칙보다 빨리(또는 같이) 잡음")

        log("")
        log("## 7. 규격 한계와 관리 한계는 다른 질문")
        in_spec = all(scenario.SPEC[0] <= v <= scenario.SPEC[1] for v in xs)
        log(f"  모든 점이 규격({scenario.SPEC[0]}~{scenario.SPEC[1]}g) 안: {in_spec} · 관리 한계 신호: {len(ch.signals)}점")
        log("  규격 한계: 제품이 쓸 만한가 / 관리 한계: 공정이 늘 같은 방식으로 만들고 있는가(NIST e-Handbook)")
        expect(in_spec and len(ch.signals) > 0, "규격 안의 제품이어도 공정은 바뀌었을 수 있음")

        log("")
        log("## 8. X̄-R 관리도 - 한 시간에 5개씩(n=5) 잰 지름")
        code, text = tool("xbar", dia, "--column", "지름", "--subgroup", "시간", "--baseline-groups", 25)
        lines = text.splitlines()
        sig = [ln for ln in lines if ln.startswith("  신호")]
        log(f"$ python spc.py xbar dia.csv --column 지름 --subgroup 시간 --baseline-groups 25   (종료 코드 {code})")
        log("\n".join(lines[:2] + sig[:2] + [f"  … (신호 {len(sig)}묶음 중 앞 2개만 보임)", lines[-1]]))
        expect(code == 1 and "A2" not in text and "R 관리도(n=5)" in text and sig and "묶음 31(" in sig[0],
               "31번째 묶음부터 평균이 커진 것을 그 묶음에서 바로 잡음, 기준 묶음에는 신호 없음")

        log("")
        log("## 9. 입력 검증")
        bad = base / "bad.csv"
        bad.write_text("번호,무게\n" + "\n".join(f"{i},{500 + (i % 3) * 0.1:.2f}" for i in range(1, 31)) + "\n31,\n32,abc\n33,nan\n",
                       encoding="utf-8")
        c1, t1 = tool("imr", bad, "--column", "무게", "--baseline", 25)
        log(f"$ python spc.py imr bad.csv --column 무게 --baseline 25   (빈 칸·글자·nan이 든 자료, 종료 코드 {c1})\n"
            + "\n".join(ln for ln in t1.splitlines() if "주의" in ln or ln.startswith("I 관리도")))
        c2, t2 = tool("imr", bad, "--column", "무게", "--baseline", 10)
        log(f"$ … --baseline 10   (종료 코드 {c2}) {t2}")
        uneven = base / "uneven.csv"
        uneven.write_text("시간,지름\n" + "\n".join(f"{g},{25 + 0.001 * k}" for g in range(1, 26) for k in range(5 if g != 3 else 4)) + "\n",
                          encoding="utf-8")
        c3, t3 = tool("xbar", uneven, "--column", "지름", "--subgroup", "시간")
        log(f"$ python spc.py xbar uneven.csv …   (3번 묶음만 4개, 종료 코드 {c3}) {t3}")
        expect(t1.count("숫자가 아님") == 3 and c2 == 2 and c3 == 2,
               "숫자가 아닌 칸은 건너뛰고 알림, 기준 구간이 20개 미만이거나 묶음 크기가 다르면 거절(2)")

        log("")
        log("## 9-1. 퍼짐만 커진 공정, 변동이 0인 기준 구간, X-bar 관리도의 규격")
        imr = base / "spread.csv"
        xs = [500 + (0.375 if k % 2 else -0.375) for k in range(30)] + [500 + (1.5 if k % 2 else -1.5) for k in range(10)]
        imr.write_text("v\n" + "\n".join(str(v) for v in xs) + "\n", encoding="utf-8")
        c4, t4 = tool("imr", imr, "--column", "v", "--baseline", 30, "--rules", "basic")
        l4 = t4.splitlines()
        log(f"$ python spc.py imr spread.csv --column v --baseline 30 --rules basic   (평균은 그대로 500, 31번째부터 퍼짐만 4배, 종료 코드 {c4})\n"
            + "\n".join(l4[:3] + [f"  … (변동 {sum(1 for ln in l4 if ln.startswith('  변동'))}점)"] + l4[-2:]))
        grp = base / "spread-groups.csv"
        rows = [f"{g},{v}" for g in range(1, 31) for v in (25.0, 25.0625, 25.0, 24.9375, 25.0)]
        rows += [f"{g},{v}" for g in range(31, 41) for v in (24.75, 25.25, 25.0, 25.0, 25.0)]
        grp.write_text("시간,지름\n" + "\n".join(rows) + "\n", encoding="utf-8")
        c5, t5 = tool("xbar", grp, "--column", "지름", "--subgroup", "시간", "--baseline-groups", 30, "--rules", "basic")
        log(f"$ python spc.py xbar spread-groups.csv … --baseline-groups 30 --rules basic   (묶음 평균은 모두 25.0, 31번째부터 범위만 4배, 종료 코드 {c5})\n"
            + "\n".join(t5.splitlines()[-1:]))
        same = base / "same.csv"
        same.write_text("v\n" + "\n".join(["500.0"] * 30 + ["510.0"] * 5) + "\n", encoding="utf-8")
        c6, t6 = tool("imr", same, "--column", "v", "--baseline", 30)
        log(f"$ python spc.py imr same.csv --column v --baseline 30   (기준 30점이 모두 500.0, 그 뒤 510.0, 종료 코드 {c6})\n{t6}")
        wide = base / "spec-groups.csv"
        wide.write_text("시간,지름\n" + "\n".join(f"{g},{v}" for g in range(1, 26) for v in (24, 26, 25, 25, 25)) + "\n", encoding="utf-8")
        c7, t7 = tool("xbar", wide, "--column", "지름", "--subgroup", "시간", "--spec", "24.5,25.5")
        log(f"$ python spc.py xbar spec-groups.csv … --spec 24.5,25.5   (묶음마다 24·26·25·25·25, 종료 코드 {c7})\n"
            + "\n".join(ln for ln in t7.splitlines() if ln.startswith("규격")))
        expect(c4 == 1 and "MR 9개" in t4 and c5 == 1 and "R 10개" in t5 and c6 == 2 and "변동이 0" in t6
               and "벗어난 측정값 50개 / 125개" in t7,
               "퍼짐만 커져도 MR·R 신호로 종료 코드 1, 기준 구간 변동 0은 거절(2), X-bar의 규격은 측정값 하나하나로")

        log("")
        log("## 10. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("d2(1.128)로 나누지 않음", "    return Limits(statistics.fmean(xs), mr_bar / D2_N2), mr_bar",
             "    return Limits(statistics.fmean(xs), mr_bar), mr_bar", "test_da005.Limits.test_imr_formula"),
            ("σ를 표준편차로 추정", "    return Limits(statistics.fmean(xs), mr_bar / D2_N2), mr_bar",
             "    return Limits(statistics.fmean(xs), statistics.stdev(xs)), mr_bar", "test_da005.Limits.test_sigma_from_mr_not_stdev"),
            ("X̄ 한계에 A2를 쓰지 않음", "Limits(xbb, a2 * r_bar / 3)", "Limits(xbb, r_bar / 3)", "test_da005.Limits.test_xbar_constants"),
            ("규칙 2·3에서 같은 쪽인지 보지 않음",
             "                if (sum(x > thr for x in w) >= m and z[i] > thr) or (sum(x < -thr for x in w) >= m and z[i] < -thr):",
             "                if sum(abs(x) > thr for x in w) >= m and abs(z[i]) > thr:", "test_da005.Rules.test_each_rule_and_near_misses"),
            ("8점 대신 7점 연속", "        if 4 in rules and i >= 7:\n            w = z[i - 7:i + 1]",
             "        if 4 in rules and i >= 6:\n            w = z[i - 6:i + 1]", "test_da005.Rules.test_each_rule_and_near_misses"),
            ("추세 규칙(5번) 끔", "        if 5 in rules and i >= 5:", "        if False:", "test_da005.Rules.test_each_rule_and_near_misses"),
            ("번갈아 규칙(6번) 끔", "        if 6 in rules and i >= 13:", "        if False:", "test_da005.Rules.test_each_rule_and_near_misses"),
            ("기준 구간 대신 전체로 한계", "    lim, mr_bar = imr_limits(values[:baseline])", "    lim, mr_bar = imr_limits(values)",
             "test_da005.Phases.test_baseline_only_limits_catch_shift"),
            ("기준 구간 최소 개수 확인 끔", "    if baseline < MIN_BASELINE or baseline > len(values):", "    if baseline > len(values):",
             "test_da005.Io.test_csv_problems_and_exit_codes"),
            ("묶음 크기가 달라도 계산", "    if len(sizes) != 1:", "    if False:", "test_da005.Io.test_subgroups"),
            ("숫자가 아닌 칸을 0으로", "                    problems.append(f\"{lineno}행: '{raw}'은(는) 숫자가 아님 - 건너뜀\")\n                    continue",
             "                    v = 0.0", "test_da005.Io.test_csv_problems_and_exit_codes"),
            ("SVG 글자를 이스케이프하지 않음", '             f"<title>{escape(title)}</title>",', '             f"<title>{title}</title>",',
             "test_da005.Io.test_svg"),
            ("MR·R 신호를 종료 코드에서 뺌", '    return bool(ch.signals or ch.extra["var_signals"])', "    return bool(ch.signals)",
             "test_da005.Io.test_variation_only_signals"),
            ("기준 구간 변동 0을 받음", "    if not lim.sigma > 0:", "    if False:", "test_da005.Io.test_zero_spread_refused"),
            ("X-bar 규격을 묶음 평균으로 셈", '            ind = e["individuals"]', "            ind = ch.values",
             "test_da005.Io.test_spec_uses_individual_values_in_xbar"),
        ]
        src = (HERE / "spc.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_da005.py", "scenario.py"):
                shutil.copy(HERE / name, m_dir / name)
            assert src.count(old) == 1, label
            (m_dir / "spc.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "xml.etree"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 11. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        code, text = run([str(HERE / "spc.py"), "imr", str(fill), "--column", "무게", "--baseline", "30"], captured=True)
        log(f"$ (UTF-8 모드 없이) python spc.py imr fill.csv --column 무게 --baseline 30   (종료 코드 {code}, {locale.getencoding()}로 읽은 첫 줄·끝 줄)\n"
            f"{text.splitlines()[0]}\n{text.splitlines()[-1]}")
        expect(code == 1 and "신호" in text.splitlines()[-1] and "�" not in text and "?" not in text,
               "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 끝까지 출력(cp949에 없는 글자가 ?로 바뀌지 않음)")
        saved_svg = svg_path.read_text(encoding="utf-8")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        (HERE / "evidence" / f"imr-{today}.svg").write_text(saved_svg, encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/DA-005/evidence/{dest.name}, imr-{today}.svg")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
