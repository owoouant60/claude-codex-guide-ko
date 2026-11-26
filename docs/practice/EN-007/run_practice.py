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
    expect(code == 0 and ran is not None and ran.group(1) == "11", "단위 테스트 11개 통과")

    with tempfile.TemporaryDirectory(prefix="en007-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        m = make_meshes.make_all(t)
        mask = lambda s: s.replace(str(t), "<임시>")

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
                "inside_out.stl": "부호 있는 부피가 음수", "bad_normals.stl": "반대인 삼각형 12개",
                "nonmanifold.stl": "비다양체 모서리 1개", "degenerate.stl": "퇴화 삼각형(넓이 0) 1개",
                "duplicate.stl": "중복 삼각형 1개", "nan.stl": "유한하지 않은 좌표", "attr.stl": "속성 바이트 수가 0이 아닌",
                "origin_cube.stl": "양수 팔분공간"}
        for name, needle in want.items():
            code, text = run([TOOL, str(m[name])])
            body = [ln for ln in text.splitlines()[2:]]
            log(f"$ python stlcheck.py <임시>/{name}   (종료 코드 {code})")
            for ln in body:
                log(ln)
            expect(needle in text and code == (0 if name in ("attr.stl", "origin_cube.stl") else 1),
                   f"{name}: '{needle}' · 종료 코드 {0 if name in ('attr.stl', 'origin_cube.stl') else 1}")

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
        for name in ("flipped_face.stl", "inside_out.stl", "bad_normals.stl", "degenerate.stl", "hole.stl", "nonmanifold.stl"):
            fixed = t / f"fixed_{name}"
            code, text = run([TOOL, str(m[name]), "--fix", str(fixed)])
            line = [ln for ln in text.splitlines() if "고친 파일" in ln or "남은 문제:" in ln]
            log(f"$ python stlcheck.py <임시>/{name} --fix <임시>/fixed_{name}")
            for ln in line:
                log(mask(ln))
            rest = sc.analyze(sc.read_stl(fixed.read_bytes())[1])["problems"]
            expect((not rest) == (name not in ("hole.stl", "nonmanifold.stl")),
                   f"{name}: " + ("고친 뒤 문제 없음" if name not in ("hole.stl", "nonmanifold.stl") else "구멍·비다양체는 남음(메우지 않음)"))

        log("")
        log("## 6. 형식 오류(종료 코드 2)")
        (t / "empty.stl").write_bytes(b"")
        for name in ("broken_ascii.stl", "truncated.stl", "empty.stl"):
            code, text = run([TOOL, str(t / name)])
            log(f"$ python stlcheck.py <임시>/{name}   (종료 코드 {code}) → {mask(text)}")
            expect(code == 2, f"{name}: 입력 오류")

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
            ("고치기가 부피 부호를 보지 않음", "        if closed and vol < 0:  # 닫힌 덩어리가 안쪽을 향하면 통째로 뒤집는다",
             "        if False:  # (결함)", "test_en007.Meshes.test_fix"),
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
