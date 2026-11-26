"""EN-007 실습 실행기: 단위 테스트 → 정상 메시 → 함정 메시 → 꼭짓점 용접 → 고치기 → 형식 오류 → 큰 메시 →
결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import math
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_meshes  # noqa: E402
import stlcheck as sc  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TOOL = str(HERE / "stlcheck.py")


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    cmd = [sys.executable, "-B", *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", "-B", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# EN-007 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_en007"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "15", "단위 테스트 15개 통과")

    with tempfile.TemporaryDirectory(prefix="en007-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        m = make_meshes.make_all(t)
        mask = lambda s: s.replace(str(t).replace("\\", "\\\\"), "<임시>").replace(str(t), "<임시>")  # 오류 메시지의 '\\' 표기도

        log("")
        log("## 2. 정상 메시(한 변 20, 좌표 10~30)")
        for name in ("cube_ascii.stl", "cube_binary.stl", "binary_solid_header.stl"):
            code, text = run([TOOL, str(m[name])])
            log(f"$ python stlcheck.py <임시>/{name}   (종료 코드 {code})\n{mask(text)}")
            expect(code == 0 and ("binary" in text.splitlines()[0]) == (name != "cube_ascii.stl"),
                   f"{name}: 문제 없음, 형식 {'ascii' if name == 'cube_ascii.stl' else 'binary'}")
        log(f"  binary_solid_header.stl의 첫 16바이트: {m['binary_solid_header.stl'].read_bytes()[:16]!r}")

        log("")
        log("## 3. 함정 메시")
        want = {"hole.stl": "열린 모서리 3개", "tjunction.stl": "열린 모서리 3개", "flipped_face.stl": "방향 불일치 모서리 3개",
                "inside_out.stl": "안팎이 뒤집힌 닫힌 덩어리 1개", "bad_normals.stl": "반대인 삼각형 12개",
                "nonmanifold.stl": "비다양체 모서리 1개", "corner_touch.stl": "비다양체 꼭짓점 1개",
                "degenerate.stl": "퇴화 삼각형(넓이가 거의 0) 1개", "near_collinear.stl": "퇴화 삼각형(넓이가 거의 0) 1개",
                "duplicate.stl": "중복 삼각형 1개", "nan.stl": "유한하지 않은 좌표",
                "empty_binary.stl": "빈 메시", "empty_ascii.stl": "빈 메시",
                "hollow_wrong.stl": "안팎이 뒤집힌 닫힌 덩어리 1개", "two_shells_one_inverted.stl": "안팎이 뒤집힌 닫힌 덩어리 1개",
                "hollow_cube.stl": "속 빈 공간 1개", "attr.stl": "속성 바이트 수가 0이 아닌", "origin_cube.stl": "양수 팔분공간"}
        passing = ("attr.stl", "origin_cube.stl", "hollow_cube.stl")
        for name, needle in want.items():
            code, text = run([TOOL, str(m[name])])
            body = [ln for ln in text.splitlines()[2:]]
            log(f"$ python stlcheck.py <임시>/{name}   (종료 코드 {code})")
            for ln in body:
                log(ln)
            expect(needle in text and code == (0 if name in passing else 1),
                   f"{name}: '{needle}' · 종료 코드 {0 if name in passing else 1}")

        log("")
        log("## 4. 꼭짓점 용접(한 꼭짓점이 약 0.000004 어긋난 near_weld.stl)")
        f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
        log(f"  32비트 부동소수점에서 30.0 바로 다음 값: {f32(30.000002) - 30.0:.3g} 차이 · 10.0 바로 다음 값: {f32(10.000001) - 10.0:.3g} 차이")
        for extra in ([], ["--weld", "0"]):
            code, text = run([TOOL, str(m["near_weld.stl"]), *extra])
            shown = " ".join(["python stlcheck.py <임시>/near_weld.stl", *extra])
            log(f"$ {shown}   (종료 코드 {code})")
            log(mask(text))
            expect(code == (0 if not extra else 1), "기본 허용 오차(대각선 × 1e-6)면 닫힘" if not extra else "허용 오차 0이면 열린 모서리 4개")

        log("")
        log("## 5. 고치기(--fix: 퇴화·중복 제거, 방향 맞추기, 안팎 뒤집기, 법선 다시 계산)")
        for name in ("flipped_face.stl", "inside_out.stl", "bad_normals.stl", "degenerate.stl", "hollow_cube.stl",
                     "hollow_wrong.stl", "two_shells_one_inverted.stl", "hole.stl", "nonmanifold.stl"):
            fixed = t / f"fixed_{name}"
            code, text = run([TOOL, str(m[name]), "--fix", str(fixed)])
            line = [ln for ln in text.splitlines() if "고친 파일" in ln or "남은 문제:" in ln]
            log(f"$ python stlcheck.py <임시>/{name} --fix <임시>/fixed_{name}")
            for ln in line:
                log(mask(ln))
            after = sc.analyze(sc.read_stl(fixed.read_bytes())[1])
            rest = after["problems"]
            want_vol = {"hollow_cube.stl": 7000.0, "hollow_wrong.stl": 7000.0, "two_shells_one_inverted.stl": 8125.0}.get(name)
            if want_vol:
                log(f"  고친 뒤 부피 {after['volume']:g}(기대 {want_vol:g} — 속 빈 공간을 메우지 않음)")
            expect((not rest) == (name not in ("hole.stl", "nonmanifold.stl"))
                   and (want_vol is None or abs(after["volume"] - want_vol) < 1e-6),
                   f"{name}: " + ("고친 뒤 문제 없음" if name not in ("hole.stl", "nonmanifold.stl") else "구멍·비다양체는 남음(메우지 않음)")
                   + (f", 부피 {want_vol:g}" if want_vol else ""))

        log("")
        log("## 6. 형식 오류와 잘못된 인자(종료 코드 2)")
        (t / "empty.stl").write_bytes(b"")
        for name in ("broken_ascii.stl", "truncated.stl", "empty.stl", "two_solids.stl"):
            code, text = run([TOOL, str(t / name)])
            log(f"$ python stlcheck.py <임시>/{name}   (종료 코드 {code}) → {mask(text)}")
            expect(code == 2, f"{name}: 입력 오류")
        guard = t / "guard.stl"
        guard.write_bytes(m["inside_out.stl"].read_bytes())
        before = guard.read_bytes()
        cases = [("--fix에 원본과 같은 경로", [str(guard), "--fix", str(guard)]),
                 ("--fix에 이미 있는 파일(--force 없이)", [str(guard), "--fix", str(m["cube_binary.stl"])]),
                 ("--weld nan", [str(m["cube_binary.stl"]), "--weld", "nan"]),
                 ("--weld 1e-310", [str(m["cube_binary.stl"]), "--weld", "1e-310"]),
                 ("--fix에 없는 폴더", [str(m["cube_binary.stl"]), "--fix", str(t / "no_dir" / "x.stl")])]
        codes = []
        for label, args in cases:
            code, text = run([TOOL, *args])
            codes.append(code)
            log(f"$ ({label})   (종료 코드 {code}) → {mask(text.splitlines()[-1])}")
        expect(codes == [2] * len(cases) and guard.read_bytes() == before, "모두 종료 코드 2, 원본은 그대로")

        log("")
        log("## 7. 큰 메시(구, 반지름 10, 삼각형 19,800개)")
        t0 = time.perf_counter()
        code, text = run([TOOL, str(m["sphere.stl"])])
        secs = time.perf_counter() - t0
        log(f"$ python stlcheck.py <임시>/sphere.stl   (종료 코드 {code}, 프로세스 시작 포함 {secs:.1f}초)\n{mask(text)}")
        vol = sc.analyze(sc.read_stl(m["sphere.stl"].read_bytes())[1])["volume"]
        log(f"  부피 {vol:.1f} / 구의 부피 4/3·π·10³ = {4 / 3 * math.pi * 1000:.1f} → 비율 {vol / (4 / 3 * math.pi * 1000):.4f}")
        expect(code == 0 and abs(vol / (4 / 3 * math.pi * 1000) - 1) < 0.002, "닫힌 메시, 부피가 구의 부피와 0.2% 안")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("'solid'로 시작하면 ASCII로 판별",
             "    \"\"\"('binary' | 'ascii', [(저장된 법선, (v0, v1, v2), 속성 바이트 수)])\"\"\"\n",
             "    \"\"\"('binary' | 'ascii', [(저장된 법선, (v0, v1, v2), 속성 바이트 수)])\"\"\"\n"
             "    if data.lstrip()[:5].lower() == b\"solid\":\n        return \"ascii\", read_ascii(data)\n",
             "test_en007.Meshes.test_binary_header_starting_with_solid"),
            ("용접 허용 오차 무시(정확히 같을 때만)", "    tol = diag * 1e-6 if weld is None else weld", "    tol = 0.0",
             "test_en007.Meshes.test_weld"),
            ("이웃 칸을 찾지 않음(격자 반올림만)", "        for dx in (-1, 0, 1):  # 칸 경계 양쪽의 가까운 점도 찾도록 이웃 칸까지",
             "        for dx in (0,):  # (결함)", "test_en007.Meshes.test_weld"),
            ("방향 불일치 검사 끔", "    flipped = [e for e, use in edges.items() if len(use) == 2 and use[0][1] == use[1][1]]",
             "    flipped = []", "test_en007.Meshes.test_orientation_and_normals"),
            ("퇴화 삼각형을 위상 분석에 넣음", "            degenerate.append(idx)\n            continue",
             "            degenerate.append(idx)", "test_en007.Meshes.test_degenerate_duplicate_nonfinite"),
            ("고치기가 덩어리 안팎을 보지 않음",
             "        if sh[\"ok\"] is False:  # 포함 깊이에 맞지 않는 덩어리만 통째로 뒤집는다(속 빈 공간은 그대로 둠)",
             "        if False:  # (결함)", "test_en007.Meshes.test_fix"),
            ("빈 메시를 통과시킴", "    if not tris:  # 쓸 수 있는 삼각형이 0개(빈 파일·머리말만 쓴 파일·모두 퇴화)",
             "    if False:  # (결함)", "test_en007.Meshes.test_empty_meshes_fail"),
            ("포함 깊이 무시(모든 덩어리가 바깥을 향해야 한다고 봄)",
             "        sh[\"expected\"] = 1 if depth % 2 == 0 else -1", "        sh[\"expected\"] = 1",
             "test_en007.Meshes.test_shells_and_cavities"),
            ("비다양체 꼭짓점 검사 끔", "        if len(components(len(ts), list(by_edge.values()))) > 1:",
             "        if False:", "test_en007.Meshes.test_corner_touch_and_near_collinear"),
            ("퇴화 기준을 대각선 기준(너무 작음)으로", "    return longest2 == 0 or cr <= longest2 * DEGENERATE_REL",
             "    return longest2 == 0 or cr <= 1e-30", "test_en007.Meshes.test_corner_touch_and_near_collinear"),
            ("--fix가 원본 경로를 막지 않음",
             "            if a.fix.resolve() == a.stl.resolve() or os.path.samefile(a.fix, a.stl):",
             "            if False:", "test_en007.Meshes.test_cli_guards"),
        ]
        for label, old, new, test in mutants:
            mm = t / "결함사본"
            shutil.rmtree(mm, ignore_errors=True)
            mm.mkdir()
            for name in ("test_en007.py", "stlcheck.py", "make_meshes.py"):
                shutil.copy(HERE / name, mm / name)
            src = (HERE / "stlcheck.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (mm / "stlcheck.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=mm)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "stlcheck.FormatError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run([TOOL, str(m["flipped_face.stl"])], captured=True)
        log(f"$ python stlcheck.py <임시>/flipped_face.stl   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})\n{mask(text)}")
        expect(code == 1 and "Traceback" not in text, "중단 없이 결과 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/EN-007/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
