"""EN-005 실습 실행기: 단위 테스트 → 예시 폴더 검사 → 작성자 칸을 비운 사본 → 형식 오류 → JSON → 사내 공유 →
DXF 날짜 값 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
예시 파일(samples/)은 손으로 만든 가짜 파일이다. 내 PC의 다른 파일은 읽거나 고치지 않는다(임시 폴더만 씀).
"""
from __future__ import annotations

import datetime as dt
import json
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
out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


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


# (이름, [(바꿀 원문, 바꾼 글)], 돌릴 시험)
MUTANTS = [
    ("'' 를 ' 로 풀지 않음", [("out.append(\"'\")", "out.append(\"''\")")], "test_en005.Strings.test_decode_examples"),
    ("\\X2\\ 를 2자리씩 읽음", [('width = 4 if raw[i + 2] == "2" else 8', 'width = 2 if raw[i + 2] == "2" else 8')],
     "test_en005.Strings.test_decode_examples"),
    ("\\X4\\ 를 4자리씩 읽음", [('width = 4 if raw[i + 2] == "2" else 8', 'width = 4 if raw[i + 2] == "2" else 4')],
     "test_en005.Strings.test_decode_examples"),
    ("\\S\\ 에 128을 더하지 않음", [("chr(ord(raw[i + 3]) + 128)", "chr(ord(raw[i + 3]))")], "test_en005.Strings.test_decode_examples"),
    ("문자열 안의 ; 에서도 문장을 나눔", [('        elif c == ";" and not in_str:', '        elif c == ";":')],
     "test_en005.Strings.test_comments_and_semicolons_inside_strings"),
    ("문자열 안의 /* 도 주석으로 지움", [("            in_str = True", "            in_str = False")],
     "test_en005.Strings.test_comments_and_semicolons_inside_strings"),
    ("머리 구역 순서를 보지 않음", [('    if names[:3] != ["FILE_DESCRIPTION", "FILE_NAME", "FILE_SCHEMA"]:', "    if False:")],
     "test_en005.Step.test_structure_errors"),
    ("END-ISO-10303-21 을 보지 않음", [('    if "END-ISO-10303-21" not in words:', "    if False:")], "test_en005.Step.test_structure_errors"),
    ("작성자·조직 칸 경고를 뺌", [('            rep.add("경고" if external else "참고", fld, f"{what}(문서)에 값이 있음: {\' / \'.join(vals)}")',
                             "            pass")], "test_en005.Step.test_sharing_and_policy_findings"),
    ("MILLI 접두어를 무시(mm를 m로)", [('SI_PREFIX = {None: "m", "MILLI": "mm",', 'SI_PREFIX = {None: "m", "MILLI": "m",')],
     "test_en005.Step.test_length_units"),
    ("길이 단위가 여럿이어도 경고 안 함", [("    elif len(shown) > 1:", "    elif False:")], "test_en005.Step.test_length_units"),
    ("환산 기준을 후보에서 빼지 않음", [("                base[rid] = units.pop(rid)", "                base[rid] = units[rid]")],
     "test_en005.Step.test_length_units"),
    ("time_stamp 형식을 보지 않음", [('    if not TIME_STAMP.fullmatch(str(stamp or "")):', "    if False:")],
     "test_en005.Step.test_sharing_and_policy_findings"),
    ("이름 칸의 경로를 놓침", [('str(name or "")):', 'str(name or "")) and False:')], "test_en005.Step.test_sharing_and_policy_findings"),
    ("DXF 그룹 코드 앞 공백을 지우지 않음", [("        code = lines[k].strip()", "        code = lines[k]")],
     "test_en005.Dxf.test_pairs_and_structure_errors"),
    ("끝의 0 / EOF 를 보지 않음", [('    if not pairs or pairs[-1][0] != 0 or pairs[-1][1].strip() != "EOF":', "    if not pairs:")],
     "test_en005.Dxf.test_pairs_and_structure_errors"),
    ("바이너리 DXF를 알아보지 못함", [('    if data.startswith(b"AutoCAD Binary DXF"):', "    if False:")],
     "test_en005.Dxf.test_binary_and_encoding"),
    ("$INSUNITS 단위 차이를 놓침", [("        if want and (unit or \"\").lower() != want.lower():", "        if False:")],
     "test_en005.Dxf.test_header_findings_and_julian"),
    ("DXF 경로 값을 놓침", [("        if v and re.search(", "        if False and re.search(")],
     "test_en005.Dxf.test_header_findings_and_julian"),
    ("날짜 값을 정오부터 셈(12시간 어긋남)", [("timedelta(seconds=round((value - days) * 86400))",
                                     "timedelta(seconds=round((value - days) * 86400) + 43200)")],
     "test_en005.Dxf.test_header_findings_and_julian"),
    ("redact가 이미 있는 파일을 덮어씀", [("    if dst.exists():", "    if False:"), ('    with open(dst, "xb") as f:', '    with open(dst, "wb") as f:')],
     "test_en005.Redact.test_redact_makes_copy_and_keeps_the_rest"),
    ("redact가 DATA 구역을 바꾸고 확인도 뺌", [('    if after["data_sha256"] != before["data_sha256"]:', "    if False:"),
                                       ("    out = text[:start] + new + text[end:]", "    out = text[:start] + new + text[end:].replace(\"origin\", \"\")")],
     "test_en005.Redact.test_redact_makes_copy_and_keeps_the_rest"),
    ("DATA의 사람 레코드를 보지 않음(검토 M-1)", [("            if texts:  # 사람·조직·주소 레코드에 글자 값(이름·전화·전자우편 등)이 있음", "            if False:")],
     "test_en005.Step.test_people_records_in_data"),
    ("모델이 쓰는 mm도 환산 기준으로만 봄(검토 L-1)",
     [("            if rid in units and referrers.get(rid, set()) <= conv:  # 환산 값 말고는 가리키는 곳이 없을 때만", "            if rid in units:")],
     "test_en005.Step.test_length_units"),
    ("날짜 값이 inf여도 그대로 바꿈(검토 L-2)", [("    if not math.isfinite(value) or not 1721426 <= value < 5373485:  # 1년 1월 1일 ~ 9999년 12월 31일", "    if False:")],
     "test_en005.Dxf.test_header_findings_and_julian"),
    ("redact가 사본에 남은 사람 레코드를 알리지 않음", [("            return 1 if people else 0", "            return 0")], "test_en005.Cli.test_exit_codes_and_json"),
    ("글자 값 안의 'ADDRESS'로도 레코드를 읽음(검토 참고)",
     [('        if "LENGTH_UNIT" not in names and not names & PEOPLE.keys():',
       '        if "LENGTH_UNIT" not in s.upper() and not any(k in s.upper() for k in ("PERSON", "ORGANIZATION", "ADDRESS")):')],
     "test_en005.Step.test_people_records_in_data"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# EN-005 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 예시 파일은 손으로 만든 가짜(실제 CAD 프로그램 출력 아님)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_en005"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "11" and " ... skipped" not in text, "단위 테스트 11개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 예시 폴더 검사(정책: 길이 단위 mm · STEP 스키마 CONFIG_CONTROL_DESIGN · DXF 최소 판 AC1015)")
    code, text = run(["cadmeta.py", "check", "samples", "--policy", "samples/policy.json"])
    log(f"$ python cadmeta.py check samples --policy samples/policy.json   (종료 코드 {code})\n{text}")
    expect(code == 1 and "결과: 파일 3개 · 형식 오류 0 · 경고 있는 파일 3 · 종료 코드 1" in text, "세 파일 모두 경고가 있어 종료 코드 1")
    expect("경고 author: 사람 이름과 우편 주소를 적는 칸(문서)에 값이 있음: 설계자A / Example-ro 1, Seoul" in text,
           "\\X2\\…\\X0\\ 로 적힌 작성자 이름을 글자로 풀어 경고")
    expect("길이 단위: INCH (#22)" in text and "환산 기준: mm (#20)" in text and "경고 길이 단위: INCH - 정책 단위 mm와 다름" in text,
           "INCH 환산 단위를 찾고, 환산의 기준인 mm는 후보에서 뺌")
    expect("$TDCREATE: 1999-12-31 21:58:35 (만든 때, 현지 시각)" in text and "경고 $INSUNITS: 1 = Inches" in text
           and "경고 $ACADVER: AC1009(R11·R12)" in text, "DXF 판·단위·날짜를 문서의 표대로 읽음")

    with tempfile.TemporaryDirectory(prefix="en005-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 3. 작성자·조직·승인자 칸을 비운 사본(redact)")
        out = base / "bracket_share.step"
        code, text = run(["cadmeta.py", "redact", "samples/bracket_mm.step", str(out)])
        log(f"$ python cadmeta.py redact samples/bracket_mm.step <임시>/bracket_share.step   (종료 코드 {code})\n{text}")
        old = (HERE / "samples" / "bracket_mm.step").read_text(encoding="utf-8").split("\n")
        new = out.read_text(encoding="utf-8").split("\n") if out.exists() else []
        changed = [i + 1 for i, (a, b) in enumerate(zip(old, new)) if a != b]
        log(f"  바뀐 줄: {changed} -> {new[changed[0] - 1] if changed else '-'}")
        expect(code == 1 and changed == [5] and len(old) == len(new) and text.count("경고 DATA 사람·조직") == 3,
               "FILE_NAME 줄(5번째)만 바뀌고, DATA 구역에 남은 사람·조직·주소 레코드 3개를 알림(종료 코드 1)")
        code, text = run(["cadmeta.py", "check", str(out), "--policy", "samples/policy.json"])
        log(f"$ python cadmeta.py check <임시>/bracket_share.step --policy samples/policy.json   (종료 코드 {code})\n"
            + "\n".join(ln for ln in text.splitlines() if ln.startswith(("  경고", "  판정", "결과"))))
        expect(code == 1 and "경고 author" not in text and text.count("경고 DATA 사람·조직") == 3,
               "사본에서 머리 구역 경고는 사라지고, DATA 구역의 사람 레코드 경고는 남음(거짓 '경고 없음'이 아님)")
        code, text = run(["cadmeta.py", "redact", "samples/bracket_mm.step", str(out)])
        log(f"$ (같은 명령 다시)   (종료 코드 {code}) -> {text.splitlines()[-1]}")
        expect(code == 2 and "이미 있는 파일에는 쓰지 않음" in text, "이미 있는 파일은 덮어쓰지 않고 종료 코드 2")

        log("")
        log("## 4. 형식 오류(종료 코드 2)")
        step = (HERE / "samples" / "bracket_mm.step").read_text(encoding="utf-8")
        dxf = (HERE / "samples" / "layout.dxf").read_text(encoding="utf-8")
        lines = step.split("\n")
        bad = {
            "잘린 STEP(끝 문장 없음)": ("cut.step", step.replace("END-ISO-10303-21;\n", "").encode("utf-8")),
            "머리 구역 순서가 바뀐 STEP": ("order.step", "\n".join(lines[:3] + [lines[4], lines[3]] + lines[5:]).encode("utf-8")),
            "바이너리 DXF": ("bin.dxf", b"AutoCAD Binary DXF\r\n\x1a\x00" + b"\x00" * 8),
            "끝의 EOF가 없는 DXF": ("noeof.dxf", dxf.replace("  0\nEOF\n", "").encode("utf-8")),
            "cp949로 저장된 DXF": ("cp949.dxf", "  0\nSECTION\n  2\nHEADER\n  9\n$DWGCODEPAGE\n  3\nANSI_949\n  9\n$PROJECTNAME\n  1\n도면\n"
                                               "  0\nENDSEC\n  0\nEOF\n".encode("cp949")),
        }
        codes = []
        for label, (fname, data) in bad.items():
            (base / fname).write_bytes(data)
            code, text = run(["cadmeta.py", "check", str(base / fname)])
            err = next((ln.strip() for ln in text.splitlines() if "형식 오류:" in ln), text.splitlines()[-1])
            log(f"  {label}: (종료 코드 {code}) {err}")
            codes.append(code)
        expect(codes == [2, 2, 2, 2, 2], "다섯 가지 모두 종료 코드 2")
        code, text = run(["cadmeta.py", "check", str(base / "cp949.dxf"), "--encoding", "cp949"])
        log(f"$ python cadmeta.py check <임시>/cp949.dxf --encoding cp949   (종료 코드 {code}) -> {text.splitlines()[-1]}")
        expect(code == 1 and "형식 오류 0" in text, "--encoding cp949로 다시 읽으면 형식 오류 없음($INSUNITS가 없어 경고)")
        code, text = run(["cadmeta.py", "check", "samples", "--policy", str(base / "nope.json")])
        log(f"$ python cadmeta.py check samples --policy <임시>/nope.json   (종료 코드 {code}) -> {text.splitlines()[-1]}")
        expect(code == 2, "정책 파일이 없으면 종료 코드 2")

        log("")
        log("## 5. JSON(자동 점검용)")
        code, text = run(["cadmeta.py", "check", "samples", "--policy", "samples/policy.json", "--json"])
        data = json.loads(text)
        log(f"$ python cadmeta.py check samples --policy samples/policy.json --json   (종료 코드 {code}) -> "
            + " · ".join(f"{Path(f['path']).name} 경고 {sum(x['level'] == '경고' for x in f['findings'])}" for f in data["files"]))
        expect(data["exit_code"] == code == 1 and [f["kind"] for f in data["files"]] == ["STEP", "DXF", "STEP"], "JSON에 파일마다 종류와 결과")

        log("")
        log("## 6. 사내 공유(--internal): 작성자·경로 경고를 참고로 낮춤")
        code, text = run(["cadmeta.py", "check", "samples/bracket_mm.step", "--policy", "samples/policy.json", "--internal"])
        log(f"$ python cadmeta.py check samples/bracket_mm.step --policy samples/policy.json --internal   (종료 코드 {code})\n"
            + "\n".join(ln for ln in text.splitlines() if "author" in ln or "판정" in ln))
        expect(code == 0 and "참고 author" in text, "사내 공유에서는 작성자 칸이 참고로 바뀌고 종료 코드 0")

        log("")
        log("## 7. DXF 날짜 값(문서의 예: 1999-12-31 21:58:35)")
        code, text = run(["cadmeta.py", "jdate", "2451544.91568287"])
        log(f"$ python cadmeta.py jdate 2451544.91568287   (종료 코드 {code}) -> {text}")
        expect(code == 0 and text == "1999-12-31 21:58:35", "문서의 예와 같은 날짜·시각")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "cadmeta.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_en005.py", m_dir / "test_en005.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            mutated = src
            for old_s, new_s in edits:
                assert mutated.count(old_s) == 1, label
                mutated = mutated.replace(old_s, new_s)
            (m_dir / "cadmeta.py").write_text(mutated, encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "cadmeta.InputError", "ValueError", "KeyError", "TypeError",
                                      "FileExistsError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["cadmeta.py", "check", "samples", "--policy", "samples/policy.json"], captured=True)
    log(f"$ (UTF-8 모드 없이) python cadmeta.py check samples --policy samples/policy.json   (종료 코드 {code}, {locale.getencoding()}로 읽은 작성자 줄)\n"
        + next((ln for ln in text.splitlines() if "author" in ln), ""))
    expect(code == 1 and "설계자A" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/EN-005/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
