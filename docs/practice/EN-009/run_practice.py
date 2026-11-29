"""EN-009 실습 실행기: 단위 테스트 → NASA 예 다시 계산 → 막대 해석과 손 계산 → 변위 수렴 → 응력 수렴과 여유 →
점근 비의 한계와 이론 차수 → 가짜 결과(발산·진동) → 단위가 다른 내보내기 → 입력 검증 → 격자 간격 비 → 결함 사본 →
출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bar_fe  # noqa: E402
import feapost  # noqa: E402
import scenario  # noqa: E402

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
    return run([str(HERE / "feapost.py"), *[str(a) for a in args]])


def names(paths) -> str:
    return " ".join(Path(p).name for p in paths)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# EN-009 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_en009"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "11", "단위 테스트 11개 통과")

    with tempfile.TemporaryDirectory(prefix="en009-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))

        log("")
        log("## 2. NASA 쪽의 예를 다시 계산(격자 1이 가장 촘촘, r = 2, 압력 회복 값)")
        code, text = tool("gci", "0.97050", "0.96854", "0.96178", "--r", 2, "--expected-order", 2)
        log(f"$ python feapost.py gci 0.97050 0.96854 0.96178 --r 2 --expected-order 2   (종료 코드 {code})\n{text}")
        log("  쪽에 적힌 값: p = 1.786170 · 외삽 0.97130 · GCI12 0.103083% · GCI23 0.356249% · 점근 비 1.002019(반올림한 값으로 계산)")
        log(f"  f1 / f2 = {0.97050 / 0.96854:.6f}")
        expect(code == 0 and "p = 1.786170" in text and "GCI12 0.103083%" in text and "GCI23 0.356249%" in text,
               "쪽의 p·GCI12·GCI23을 소수 여섯째 자리까지 다시 얻음")

        log("")
        log("## 3. 막대 해석(요소 10·20·40개)과 손 계산")
        bar = scenario.BAR
        files = scenario.bar_set(base)
        log(f"  막대: L {bar.L} m · E {bar.E / 1e9:g} GPa · A0 {bar.A0 * 1e6:g} mm2 -> 끝 {bar.area(bar.L) * 1e6:g} mm2 · "
            f"끝 하중 P {bar.P / 1e3:g} kN · 고른 하중 q {bar.q / 1e3:g} kN/m")
        log(f"  손 계산(평형과 훅의 법칙): 끝 변위 {bar.u(bar.L) * 1e3:.6f} mm · 끝 응력 {bar.stress(bar.L) / 1e6:.6g} MPa(최대, P > qL)")
        for n in scenario.MESHES:
            xs, u, mids, s = bar_fe.solve(bar, n)
            log(f"  요소 {n}개: 끝 변위 {u[-1] * 1e3:.6f} mm · 최대 요소 응력 {max(s) / 1e6:.4f} MPa(요소 가운데 x = {mids[-1] * 1e3:g} mm)")
        c = bar_fe.Bar(t=0.0)
        xs, u, _, _ = bar_fe.solve(c, 7)
        worst = max(abs(v / c.u(x) - 1) for x, v in zip(xs[1:], u[1:]))
        log(f"  단면이 일정한 막대(요소 7개)의 절점 변위와 손 계산의 최대 상대 차: {worst:.1e}")
        expect(worst < 1e-12, "단면이 일정하면 선형 요소의 절점 변위가 손 계산과 같음(해석기 확인)")

        log("")
        log("## 4. 변위 수렴 연구 - 끝(x = 1000 mm) 변위, 이론 차수 2")
        nodes = [files[n][0] for n in scenario.MESHES]
        code, text = tool("study", *nodes, "--value", "u", "--h", "4,2,1", "--qoi", "at:1000mm", "--expected-order", 2,
                          "--reference", f"{bar.u(bar.L) * 1e3:.6f}mm")
        log(f"$ python feapost.py study {names(nodes)} --value u --h 4,2,1 --qoi at:1000mm --expected-order 2 --reference 0.754518mm"
            f"   (종료 코드 {code})\n{text}")
        expect(code == 0 and "관찰 차수 p = 1.99" in text, "관찰 차수가 2에 가깝고 외삽 값이 손 계산과 맞음")

        log("")
        log("## 5. 응력 수렴 연구와 여유 - 최대 요소 응력, 이론 차수 1")
        elems = [files[n][1] for n in scenario.MESHES]
        code, text = tool("study", *elems, "--value", "stress", "--h", "4,2,1", "--expected-order", 1, "--reference", "200MPa",
                          "--allowable", "250MPa")
        log(f"$ python feapost.py study {names(elems)} --value stress --h 4,2,1 --expected-order 1 --reference 200MPa --allowable 250MPa"
            f"   (종료 코드 {code})\n{text}")
        peaks = [feapost.qoi(feapost.read_result(p, "stress"))[0] for p in reversed(elems)]
        res = feapost.converge(*peaks, 2.0)
        inside = abs(200e6 - peaks[0]) / peaks[0] <= res["gci12"]
        log(f"  참값(200 MPa)과 격자 1의 상대 차 {abs(200e6 - peaks[0]) / peaks[0] * 100:.4g}% <= GCI12 {res['gci12'] * 100:.4g}%: {inside}")
        expect(code == 0 and inside and "여유 1.233배" in text, "응력은 1차로 수렴하고, 참값이 GCI 띠 안에 있으며, 여유를 GCI까지 더한 값으로 셈")

        log("")
        log("## 6. 점근 비의 한계 - 같은 세 값에서 p를 구하면 점근 비 = f1 / f2(이 가이드의 계산)")
        for label, f in (("막대 끝 변위", [bar_fe.solve(bar, n)[1][-1] for n in (40, 20, 10)]), ("막대 최대 응력", peaks),
                         ("NASA 예", [0.97050, 0.96854, 0.96178]), ("가짜: 1.0·1.01·1.05", [1.0, 1.01, 1.05])):
            r = feapost.converge(*f, 2.0)
            log(f"  {label}: 점근 비 {r['asym']:.9f} · f1/f2 {f[0] / f[1]:.9f} · p {r['p']:.4f}")
        code, text = tool("study", *elems, "--value", "stress", "--h", "4,2,1", "--expected-order", 2)
        log(f"$ python feapost.py study … --value stress --h 4,2,1 --expected-order 2   (응력인데 2차를 기대, 종료 코드 {code})\n"
            + "\n".join(ln for ln in text.splitlines() if ln.startswith(("관찰", "판정"))))
        c9, t9 = tool("study", *elems, "--value", "stress", "--h", "4,2,1", "--allowable", "250MPa")
        log(f"$ python feapost.py study … --value stress --h 4,2,1 --allowable 250MPa   (이론 차수를 주지 않음, 종료 코드 {c9})\n"
            + "\n".join(ln for ln in t9.splitlines() if ln.startswith(("판정", "허용"))))
        expect(code == 1 and "이론 차수와 다름" in text and c9 == 0 and "여유: 계산하지 않음" in t9,
               "점근 비는 f1/f2와 같아 약한 확인 - 이론 차수와 어긋나면 수렴으로 보지 않고, 이론 차수 없이 낸 수렴으로는 여유를 말하지 않음")

        log("")
        log("## 7. 가짜 결과 - 날카로운 모서리(격자를 줄일수록 최대 응력이 커짐)와 오르내림")
        notch = scenario.fake_peak(base, "notch", scenario.NOTCH)
        code, text = tool("study", *notch, "--value", "stress", "--h", "4,2,1", "--allowable", "250MPa")
        log(f"$ python feapost.py study {names(notch)} --value stress --h 4,2,1 --allowable 250MPa   (가짜 숫자, 종료 코드 {code})\n{text}")
        c2, t2 = tool("study", *scenario.fake_peak(base, "wobble", scenario.WOBBLE), "--value", "stress", "--h", "4,2,1")
        log(f"$ python feapost.py study wobble-1.csv wobble-2.csv wobble-3.csv --value stress --h 4,2,1   (가짜 숫자, 종료 코드 {c2})\n"
            + "\n".join(ln for ln in t2.splitlines() if ln.startswith("판정")))
        expect(code == 1 and "발산" in text and "여유: 계산하지 않음" in text and c2 == 1 and "진동" in t2,
               "수렴하지 않는 최댓값은 판정 1로 끝나고 여유를 계산하지 않음")

        log("")
        log("## 8. 단위가 다른 내보내기(in·psi)와 단위 문제")
        imp_nodes, imp_elems = scenario.imperial(base)
        head = imp_elems.read_text(encoding="utf-8").splitlines()[:2]
        log(f"  in·psi 파일 앞부분: {head[0]} / {head[1]}")
        c1, t1 = tool("qoi", imp_elems, "--value", "stress")
        c2, t2 = tool("qoi", files[40][1], "--value", "stress")
        log(f"$ python feapost.py qoi {imp_elems.name} --value stress   (종료 코드 {c1})\n{t1}")
        log(f"$ python feapost.py qoi {files[40][1].name} --value stress   (종료 코드 {c2})\n{t2}")
        bare = base / "bare.csv"
        bare.write_text("elem,x (mm),stress\n1,0,100\n2,10,120\n", encoding="utf-8")
        c3, t3 = tool("qoi", bare, "--value", "stress")
        c4, t4 = tool("qoi", bare, "--value", "stress", "--assume-unit", "MPa")
        weird = base / "weird.csv"
        weird.write_text("elem,x (mm),stress (N/mm2)\n1,0,1\n", encoding="utf-8")
        c5, t5 = tool("qoi", weird, "--value", "stress")
        log(f"$ python feapost.py qoi bare.csv --value stress   (머리글에 단위 없음, 종료 코드 {c3})\n{t3}")
        log(f"$ python feapost.py qoi bare.csv --value stress --assume-unit MPa   (종료 코드 {c4})\n{t4}")
        log(f"$ python feapost.py qoi weird.csv --value stress   (종료 코드 {c5})\n{t5}")
        barex = base / "bare-x.csv"
        barex.write_text("elem,x,stress (MPa)\n" + "".join(f"{k},{x},{200 - 0.08 * x:g}\n" for k, x in enumerate((0, 250, 500, 750, 1000), 1)),
                         encoding="utf-8")
        c6, t6 = tool("qoi", barex, "--value", "stress", "--qoi", "at:500mm")
        c7, t7 = tool("qoi", barex, "--value", "stress", "--qoi", "at:500mm", "--x-unit", "mm")
        log(f"$ python feapost.py qoi bare-x.csv --value stress --qoi at:500mm   (위치 열 머리글이 'x'뿐, 값은 mm 위치, 종료 코드 {c6})\n{t6}")
        log(f"$ python feapost.py qoi bare-x.csv --value stress --qoi at:500mm --x-unit mm   (종료 코드 {c7})\n{t7}")
        expect(c1 == 0 and t1.split(" = ")[1] == t2.split(" = ")[1] and c3 == 2 and c4 == 0 and c5 == 2 and c6 == 2
               and c7 == 0 and "= 160 MPa" in t7,
               "in·psi 파일을 SI로 바꾸면 같은 값, 값·위치 열에 단위가 없거나 모르는 단위면 멈춤(m로 짐작하지 않음)")

        log("")
        log("## 9. 입력 검증 - 실패한 요소·잘린 줄·번호 중복은 건너뛰지 않고 멈춤")
        cases = [("nan.csv", "elem,x (mm),stress (MPa)\n1,0,10\n2,10,nan\n", ["--value", "stress"]),
                 ("extra.csv", "elem,x (mm),stress (MPa)\n1,0,10,99\n", ["--value", "stress"]),
                 ("short.csv", "elem,x (mm),stress (MPa)\n1,0\n", ["--value", "stress"])]
        codes = []
        for name, body, args in cases:
            path = base / name
            path.write_text(body, encoding="utf-8")
            c, t = tool("qoi", path, *args)
            codes.append(c)
            log(f"$ python feapost.py qoi {name} {' '.join(args)}   (종료 코드 {c})\n{t}")
        dup = base / "dup.csv"
        dup.write_text("node,x (mm),u (mm)\n1,0,0\n1,10,0.1\n", encoding="utf-8")
        try:
            feapost.read_result(dup, "u", ident="node")
            msg = "(오류 없음)"
        except feapost.InputError as e:
            msg = str(e)
        log(f"  번호 열(node)을 확인하면: {msg}")
        ci, ti = tool("qoi", dup, "--value", "u", "--ident", "node")
        log(f"$ python feapost.py qoi dup.csv --value u --ident node   (종료 코드 {ci})\n{ti}")
        twice = base / "twice.csv"
        twice.write_text("elem,x (mm),stress (MPa),stress (Pa)\n1,0,10,10000000\n", encoding="utf-8")
        cw, tw = tool("qoi", twice, "--value", "stress")
        log(f"$ python feapost.py qoi twice.csv --value stress   (이름이 같은 열 둘, 종료 코드 {cw})\n{tw}")
        ko = base / "cp949.csv"
        ko.write_bytes("요소,x (mm),stress (MPa)\n1,0,10\n".encode("cp949"))
        ck, tk = tool("qoi", ko, "--value", "stress")
        log(f"$ python feapost.py qoi cp949.csv --value stress   (cp949로 저장한 파일, 종료 코드 {ck})\n{tk}")
        bom = base / "bom.csv"
        bom.write_bytes("﻿elem,x (mm),stress (MPa)\r\n1,0,10\r\n".encode("utf-8"))
        c, t = tool("qoi", bom, "--value", "stress")
        log(f"$ python feapost.py qoi bom.csv --value stress   (엑셀식 BOM·CRLF, 종료 코드 {c})\n{t}")
        expect(codes == [2, 2, 2] and "두 번 나옴" in msg and c == 0 and ci == 2 and cw == 2 and ck == 2 and "CSV UTF-8" in tk,
               "NaN·칸 수 불일치·번호 중복(--ident)·같은 이름 열은 멈추고, cp949 파일은 'CSV UTF-8'로 저장하라고 알림, BOM·CRLF는 읽음")

        log("")
        log("## 10. 격자 간격 비 - 일정해야 하고 1.1 이상")
        c1, t1 = tool("study", *elems, "--value", "stress", "--h", "4,2,1.5")
        c2, t2 = tool("gci", "1", "2", "3", "--r", "1.05")
        c3, t3 = tool("study", *elems[1:], "--value", "stress", "--h", "2,1", "--order", 1)
        log(f"$ python feapost.py study … --h 4,2,1.5   (종료 코드 {c1})\n{t1}")
        log(f"$ python feapost.py gci 1 2 3 --r 1.05   (종료 코드 {c2})\n{t2}")
        log(f"$ python feapost.py study bar-n20-elements.csv bar-n40-elements.csv --value stress --h 2,1 --order 1   (격자 2개, 종료 코드 {c3})\n"
            + "\n".join(ln for ln in t3.splitlines() if ln.startswith(("외삽", "판정"))))
        c4, t4 = tool("study", *elems[1:], "--value", "stress", "--h", "2,1", "--order", 0)
        log(f"$ python feapost.py study … --h 2,1 --order 0   (종료 코드 {c4})\n{t4}")
        expect(c1 == 2 and c2 == 2 and c3 == 1 and "Fs=3.0" in t3 and c4 == 2 and "Traceback" not in t4,
               "간격 비가 다르거나 1.1 미만이면 거절, 격자 2개는 Fs 3.0으로 추정만, 가정한 차수 0은 입력 오류(2)")

        log("")
        log("## 11. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("feapost.py", "관찰 차수 분모에 ln(r) 대신 r", "p = math.log(ratio) / math.log(r)", "p = math.log(ratio) / r",
             "test_en009.Gci.test_nasa_example"),
            ("feapost.py", "외삽 부호 반대", "fext = f1 + (f1 - f2) / (rp - 1)", "fext = f1 - (f1 - f2) / (rp - 1)",
             "test_en009.Gci.test_nasa_example"),
            ("feapost.py", "격자 3개에도 Fs 3.0", "FS_THREE, FS_TWO = 1.25, 3.0", "FS_THREE, FS_TWO = 3.0, 3.0",
             "test_en009.Gci.test_nasa_example"),
            ("feapost.py", "GCI를 상대 오차로 나누지 않음", "gci12 = fs * abs((f1 - f2) / f1) / (rp - 1)",
             "gci12 = fs * abs(f1 - f2) / (rp - 1)", "test_en009.Gci.test_nasa_example"),
            ("feapost.py", "점근 비에서 r^p를 뺌", "asym = gci23 / (rp * gci12)", "asym = gci23 / gci12", "test_en009.Gci.test_nasa_example"),
            ("feapost.py", "진동을 알아채지 못함", "    if ratio < 0:\n", "    if False:\n", "test_en009.Gci.test_status_classes"),
            ("feapost.py", "발산을 수렴으로 봄", "    if p <= 0:\n", "    if False:\n", "test_en009.Gci.test_status_classes"),
            ("feapost.py", "이론 차수와 견주지 않음", "    elif expected is not None and abs(p - expected) > order_tol:", "    elif False:",
             "test_en009.Gci.test_status_classes"),
            ("feapost.py", "격자를 간격 순으로 정렬하지 않음", "    rows.sort(key=lambda t: t[0])", "    pass",
             "test_en009.Study.test_order_ratio_checks"),
            ("feapost.py", "간격 비가 달라도 계산", "    if len(ratios) == 2 and abs(ratios[1] / ratios[0] - 1) > RATIO_TOL:", "    if False:",
             "test_en009.Study.test_order_ratio_checks"),
            ("feapost.py", "간격 비 1.1 미만 허용", "    if any(r < MIN_RATIO for r in ratios):", "    if False:",
             "test_en009.Study.test_order_ratio_checks"),
            ("feapost.py", "단위 환산을 하지 않음", "        xs.append(xv * xf)\n        vs.append(vv * vf)",
             "        xs.append(xv)\n        vs.append(vv)", "test_en009.Study.test_units"),
            ("feapost.py", "단위 없는 열을 그냥 받음", "        if not assume_unit:", "        if False:", "test_en009.Study.test_units"),
            ("feapost.py", "위치 열의 단위 없음을 m로 짐작", "        xu = x_unit or require_x_unit(path, xc)", '        xu = x_unit or "m"',
             "test_en009.Study.test_position_unit_required"),
            ("feapost.py", "NaN을 받음", "        if not (math.isfinite(xv) and math.isfinite(vv)):", "        if False:",
             "test_en009.Study.test_bad_rows"),
            ("feapost.py", "칸이 많은 행을 받음", "        if EXTRA in row:", "        if False:", "test_en009.Study.test_bad_rows"),
            ("feapost.py", "번호 중복을 받음", "            if num in seen:", "            if False:", "test_en009.Study.test_bad_rows"),
            ("feapost.py", "이름이 같은 열을 받음", "    if dup:\n", "    if False:\n", "test_en009.Study.test_bad_rows"),
            ("feapost.py", "가정한 차수 0을 받음", "    if not p > 0:", "    if False:", "test_en009.Study.test_order_ratio_checks"),
            ("feapost.py", "--ident를 명령줄에서 넘기지 않음", "res = read_result(Path(a.file), a.value, a.x, ident=a.ident,",
             "res = read_result(Path(a.file), a.value, a.x, ident=None,", "test_en009.Cli.test_exit_codes_and_margin"),
            ("feapost.py", "이론 차수 없이도 여유 계산", '        if res["ok"] and res["fext"] and res.get("expected") is not None:',
             '        if res["ok"] and res["fext"]:', "test_en009.Cli.test_exit_codes_and_margin"),
            ("feapost.py", "선형 보간 대신 가까운 점", "                return v0 + t * (v1 - v0), where  # 두 점 사이를 직선으로",
             "                return (v0 if t < 0.5 else v1), where", "test_en009.Study.test_qoi_at"),
            ("feapost.py", "수렴 못 해도 여유 계산", '        if res["ok"] and res["fext"] and res.get("expected") is not None:', "        if True:",
             "test_en009.Cli.test_exit_codes_and_margin"),
            ("bar_fe.py", "요소 강성에 가운데 대신 왼쪽 끝 단면", "k = [bar.E * bar.area((xs[e] + xs[e + 1]) / 2) / h for e in range(n)]",
             "k = [bar.E * bar.area(xs[e]) / h for e in range(n)]", "test_en009.Solver.test_orders_and_gci_band"),
            ("bar_fe.py", "고른 하중을 한쪽 절점에만", "        f[e] += bar.q * h / 2\n        f[e + 1] += bar.q * h / 2",
             "        f[e + 1] += bar.q * h", "test_en009.Solver.test_constant_area_nodes_exact"),
        ]
        m_dir = base / "결함사본"
        caught = 0
        for target, label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_en009.py", "scenario.py", "bar_fe.py", "feapost.py"):
                shutil.copy(HERE / name, m_dir / name)
            src = (HERE / target).read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m_dir / target).write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "ValueError", "TypeError", "feapost."))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본 {target}: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(mutants)}개 중 {caught}개를 시험이 잡음")

        log("")
        log("## 12. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        code, text = run([str(HERE / "feapost.py"), "study", *[str(p) for p in elems], "--value", "stress", "--h", "4,2,1",
                          "--expected-order", "1", "--allowable", "250MPa"], captured=True)
        log(f"$ (UTF-8 모드 없이) python feapost.py study … --value stress --h 4,2,1 --expected-order 1 --allowable 250MPa"
            f"   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 두 줄)\n" + "\n".join(text.splitlines()[-2:]))
        expect(code == 0 and "여유" in text and "�" not in text and "?" not in text, "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/EN-009/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
