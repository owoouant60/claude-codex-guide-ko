"""CR-005 실습 실행기: 단위 테스트 → 템플릿·나쁜 예 점검 → 대비 경계값 표 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(줄끝 LF)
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
import a11ycheck as ac  # noqa: E402

out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    cmd = [sys.executable, *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# CR-005 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_a11ycheck"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "14", "단위 테스트 14개 통과")

    log("")
    log("## 2. 템플릿과 나쁜 예 점검")
    for name, want_code, want in [("template.html", 0, "오류 0개 · 권고 0개"), ("bad_report.html", 1, "오류 5개 · 권고 6개"),
                                  ("edge_cases.html", 1, "오류 5개 · 권고 1개")]:
        code, text = run(["a11ycheck.py", name])
        log(f"$ python a11ycheck.py {name}   (종료 코드 {code})\n{text}")
        expect(code == want_code and want in text, f"{name}: 종료 코드 {want_code}, '{want}'")

    log("")
    log("## 3. 흰 배경에서 회색 글자의 대비(WCAG 2.2 공식)")
    for c in ("#1a1a1a", "#595959", "#767676", "#777777", "#949494", "#999999"):
        r = ac.contrast_ratio(ac.parse_color(c)[0], (255, 255, 255))
        verdict = "보통 글자 통과" if r >= 4.5 else ("큰 글자만 통과" if r >= 3 else "둘 다 미달")
        log(f"  {c}: {r:.2f}:1 -> {verdict}")
    expect(ac.contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0, "검정·흰색 21:1(정의의 끝값)")

    with tempfile.TemporaryDirectory(prefix="cr005-") as tmp:
        t = Path(tmp)
        log("")
        log("## 4. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("대비 공식에서 0.05 빼기", "    return (l1 + 0.05) / (l2 + 0.05)", "    return l1 / max(l2, 1e-9)",
             "test_a11ycheck.Contrast.test_definition_end_points"),
            ("큰 글자 예외 빼기", "            need = 3.0 if large else 4.5", "            need = 4.5",
             "test_a11ycheck.Checks.test_large_text_threshold"),
            ("alt 없는 이미지 검사 빼기", "            if alt is None:", "            if False:",
             "test_a11ycheck.Checks.test_bad_report_findings"),
            ("링크 이름에서 이미지 alt 빼기", "                if alt.strip() and not hidden:", "                if False:",
             "test_a11ycheck.Checks.test_link_name_follows_accname_order"),
            ("물려받은 색 계산 빼기(고치기 전 동작)", "        if f.unknown is None and own_text and (f.fg_set or f.bg_set):",
             "        if f.unknown is None and own_text and f.own_color:", "test_a11ycheck.Checks.test_edge_cases_file"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_a11ycheck.py", "template.html", "bad_report.html", "edge_cases.html"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "a11ycheck.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "a11ycheck.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

    log("")
    log("## 5. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["a11ycheck.py", "bad_report.html"], captured=True)
    log(f"$ python a11ycheck.py bad_report.html   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})\n{text}")
    expect(code == 1 and "Traceback" not in text, "중단 없이 결과 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/CR-005/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
