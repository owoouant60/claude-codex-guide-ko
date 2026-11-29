"""AI-010 실습 실행기: 단위 테스트 → 시나리오 7개 → 승인 없이 → 잘못 만든 루프가 받는 '모의 400' → JSON 요약 →
입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
실제 Claude API는 부르지 않는다(모의 모델, 비용 0). 도구는 메모리 안의 가짜 폴더에서만 동작한다.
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
sys.path.insert(0, str(HERE))
import toolloop as tl  # noqa: E402

out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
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


RESULTS_LINE = '        messages.append({"role": "user", "content": run_tool_calls(uses, tools, approve, audit, step)})  # 결과는 한 메시지에'
MUTANTS = [
    ("승인 없이 실행", "        elif tool.needs_approval and not approve(tool, inp):", "        elif False:",
     "test_ai010.Loop.test_never_runs_risky_tools_without_approval"),
    ("결과를 호출마다 따로 메시지로 보냄", RESULTS_LINE,
     '        for r in run_tool_calls(uses, tools, approve, audit, step):\n            messages.append({"role": "user", "content": [r]})',
     "test_ai010.Loop.test_parallel_results_in_one_message_and_approval"),
    ("결과 앞에 글을 넣음", RESULTS_LINE,
     '        messages.append({"role": "user", "content": [txt("결과입니다")] + run_tool_calls(uses, tools, approve, audit, step)})',
     "test_ai010.Loop.test_parallel_results_in_one_message_and_approval"),
    ("응답의 tool_use를 빼고 이어 붙임", '        messages.append({"role": "assistant", "content": content})  # 응답 전체(tool_use 포함)를 그대로 이어 붙임',
     '        messages.append({"role": "assistant", "content": [b for b in content if b.get("type") == "text"] or [txt("")]})',
     "test_ai010.Loop.test_parallel_results_in_one_message_and_approval"),
    ("잘리거나 거절된 응답의 도구도 실행",
     '        if stop in ("max_tokens", "refusal"):  # 잘렸거나 거절된 응답의 도구는 실행하지 않음\n            return Outcome(stop, text, messages, audit)\n'
     '        if stop != "tool_use":', '        if stop not in ("tool_use", "max_tokens", "refusal"):', "test_ai010.Loop.test_stop_reasons_and_max_iterations"),
    ("최대 반복을 넘김", "    for step in range(1, max_iterations + 1):", "    for step in range(1, max_iterations + 10):",
     "test_ai010.Loop.test_stop_reasons_and_max_iterations"),
    ("잘못된 입력도 실행", "        elif errs := validate(tool.input_schema, inp):", "        elif False:",
     "test_ai010.Loop.test_invalid_input_unknown_tool_and_errors"),
    ("오류·거절을 is_error 없이 돌려줌",
     '        results.append({"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": is_error})',
     '        results.append({"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": False})',
     "test_ai010.Loop.test_parallel_results_in_one_message_and_approval"),
    ("도구의 예상 못 한 오류로 루프가 멈춤", "            except Exception as e:  # 도구의 예상 못 한 오류도 루프를 멈추지 않고 모델에 알림",
     "            except ZeroDivisionError as e:", "test_ai010.Loop.test_unexpected_tool_exception_does_not_stop_loop"),
    ("필수 항목을 보지 않음", "            errs.append(f\"필수 항목 '{req}'이(가) 없음\")", "            pass", "test_ai010.Schema.test_validate_subset"),
    ("모르는 항목을 받음", "        errs += [f\"모르는 항목 '{k}'\" for k in value if k not in props]", "        errs += []",
     "test_ai010.Schema.test_validate_subset"),
    ("enum을 보지 않음", '        if "enum" in spec and v not in spec["enum"]:', "        if False:", "test_ai010.Schema.test_validate_subset"),
    ("true·false를 정수로 받음", '(spec.get("type") in ("integer", "number") and isinstance(v, bool))', "False",
     "test_ai010.Schema.test_validate_subset"),
    ("도구 이름 규칙을 보지 않음", "        if not NAME_RE.match(self.name):", "        if False:", "test_ai010.Schema.test_tool_name_rule"),
    ("모의 API가 결과 앞의 글을 놓침", '        if "tool_result" in kinds:', "        if False:", "test_ai010.Protocol.test_check_request_rules"),
    ("모의 API가 결과 사이의 글을 놓침(첫 결과 앞만 봄, 검토 L-2)", '            if "text" in kinds[:last]:  # 첫 결과 앞만이 아니라 마지막 결과 앞까지',
     '            if "text" in kinds[: kinds.index("tool_result") + 1]:', "test_ai010.Protocol.test_check_request_rules"),
    ("모의 API가 연속한 user 차례를 합치지 않음(검토 L-1)", "    messages = merge_turns(messages)", "    pass", "test_ai010.Protocol.test_check_request_rules"),
    ("모의 API가 빠진 결과를 놓침", "        if missing:", "        if False:", "test_ai010.Protocol.test_check_request_rules"),
    ("모의 API가 낯선 id를 놓침", "        if extra:", "        if False:", "test_ai010.Protocol.test_check_request_rules"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AI-010 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 모의 모델(실제 API를 부르지 않음, 비용 0)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_ai010"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "9" and " ... skipped" not in text, "단위 테스트 9개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 시나리오 7개(move_file만 승인, 나머지 승인 도구는 거절)")
    want = {"정리": 0, "입력오류": 0, "모르는도구": 0, "잘린응답": 1, "거절된응답": 1, "끝없는호출": 1, "실행오류": 0}
    texts = {}
    for name, w in want.items():
        args = ["toolloop.py", "demo", name, "--approve", "move_file"] + (["--max-iterations", "3"] if name == "끝없는호출" else [])
        code, text = run(args)
        texts[name] = text
        log(f"$ python {' '.join(args)}   (종료 코드 {code})\n{text}")
        expect(code == w, f"{name}: 종료 코드 {w}")
    expect("move_file" in texts["정리"] and "send_message" in texts["정리"] and "거절: 사용자가 이 호출을 거절함" in texts["정리"]
           and "archive/a.md, archive/b.md, notes/todo.txt · 보낸 메시지 0개" in texts["정리"],
           "병렬로 부른 세 도구 중 승인한 move_file 둘만 실행하고, 거절한 send_message는 보내지 않음")
    expect("drafts/a.md, drafts/b.md, notes/todo.txt" in texts["잘린응답"] and "[1단계]" not in texts["잘린응답"]
           and "[1단계]" not in texts["거절된응답"], "max_tokens·refusal 응답의 delete_file은 실행하지 않음")

    log("")
    log("## 3. 승인 없이(--approve를 주지 않음)")
    code, text = run(["toolloop.py", "demo", "정리"])
    log(f"$ python toolloop.py demo 정리   (종료 코드 {code})\n{text}")
    expect("drafts/a.md, drafts/b.md, notes/todo.txt" in text and text.count("-> 거절") == 3,
           "승인하지 않으면 바꾸는 도구는 하나도 실행되지 않고, 읽기 도구만 실행됨")

    log("")
    log("## 4. 잘못 만든 루프가 받는 '모의 400'(문서의 형식 규칙)")
    use = {"role": "assistant", "content": [tl.tu("1", "list_files", {"folder": "a"}), tl.tu("2", "read_file", {"path": "b"})]}
    r1 = {"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}
    r2 = {"type": "tool_result", "tool_use_id": "toolu_2", "content": "y"}
    cases = [("글을 결과보다 먼저", [{"type": "text", "text": "결과입니다"}, r1, r2]),
             ("결과 사이에 글", [r1, {"type": "text", "text": "중간 글"}, r2]),
             ("결과 하나를 빠뜨림", [r1]),
             ("tool_use 다음에 결과 대신 글만", "계속해")]
    for label, content in cases:
        try:
            tl.check_request([{"role": "user", "content": "q"}, use, {"role": "user", "content": content}])
            log(f"  {label}: 통과(문제)")
            failures.append(label)
        except tl.ProtocolError as e:
            log(f"  {label}: {e}")
    tl.check_request([{"role": "user", "content": "q"}, use, {"role": "user", "content": [r1, r2, {"type": "text", "text": "참고"}]}])
    log("  결과 둘을 한 메시지에, 글은 그 뒤에: 통과")
    tl.check_request([{"role": "user", "content": "q"}, use, {"role": "user", "content": [r1]}, {"role": "user", "content": [r2]}])
    log("  결과를 user 메시지 둘로 나눔: 통과(연속한 user 차례는 합쳐짐 - 오류는 아니지만 모델이 병렬 호출을 덜 하게 됨, 문서)")
    expect(len([f for f in failures if f in [c[0] for c in cases]]) == 0, "형식 규칙을 어긴 네 가지는 모두 '모의 400', 바른 꼴과 나눠 보낸 꼴은 통과")

    log("")
    log("## 5. JSON(자동 점검용) 요약")
    code, text = run(["toolloop.py", "demo", "정리", "--approve", "move_file", "--json"])
    data = json.loads(text)
    log(f"$ python toolloop.py demo 정리 --approve move_file --json   (종료 코드 {code}) -> status {data['status']} · "
        + " · ".join(f"{e['tool']} {e['decision']}" for e in data["audit"]) + f" · 보낸 메시지 {len(data['sent'])}개")
    expect(data["exit_code"] == code == 0 and [e["decision"] for e in data["audit"]] == ["자동 실행(읽기만)", "승인 후 실행", "승인 후 실행", "거절"],
           "감사 기록에 도구마다 결정(자동·승인·거절)이 남음")

    log("")
    log("## 6. 입력 오류")
    code, text = run(["toolloop.py", "demo", "없는시나리오"])
    log(f"$ python toolloop.py demo 없는시나리오   (종료 코드 {code}) -> {text.splitlines()[-1]}")
    expect(code == 2, "모르는 시나리오는 종료 코드 2")

    with tempfile.TemporaryDirectory(prefix="ai010-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "toolloop.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old_s, new_s, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_ai010.py", m_dir / "test_ai010.py")
            assert src.count(old_s) == 1, label
            (m_dir / "toolloop.py").write_text(src.replace(old_s, new_s), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "toolloop.ProtocolError", "KeyError", "TypeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["toolloop.py", "demo", "정리", "--approve", "move_file"], captured=True)
    log(f"$ (UTF-8 모드 없이) python toolloop.py demo 정리 --approve move_file   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
    expect(code == 0 and "�" not in text and "?" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AI-010/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
