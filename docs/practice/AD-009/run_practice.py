"""AD-009 실습 실행기: 단위 테스트 → 판정 표 → 안전하게 실패하기(+ 막지 못하는 실패 비교) → Codex 설정(--no-ask) →
감사 기록 → 설정 예시 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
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
import hookrun  # noqa: E402
from test_ad009 import DANGEROUS, FAILING_HOOKS, SAFE  # noqa: E402

out = io.StringIO()
failures: list[str] = []
GUARD = [sys.executable, "-B", str(HERE / "guard_bash.py")]


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE, stdin: bytes | None = None,
        env: dict | None = None) -> tuple[int, str]:
    env = dict(os.environ if env is None else env)
    cmd = [sys.executable, "-B", *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", "-B", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, input=stdin, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# AD-009 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_ad009"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "8", "단위 테스트 8개 통과")

    log("")
    log("## 2. 판정 표(guard_bash.py에 PreToolUse 입력 JSON을 직접 넣음)")
    results = []
    asks = ["git reset --hard HEAD~1", "git clean -fd", "Remove-Item -Recurse build"]
    for c in DANGEROUS + SAFE + asks:
        r = hookrun.run_hook(GUARD, hookrun.event(c))
        results.append((c, r["outcome"]))
        log(f"  {r['outcome']:<8} {c}" + (f"  ← {r['why']}" if r["why"] else ""))
    want = {c: "blocked" for c in DANGEROUS} | {c: "allowed" for c in SAFE} | {c: "ask" for c in asks}
    expect(all(want[c] == o for c, o in results),
           f"위험한 명령 {len(DANGEROUS)}개는 막음(검토·재확인에서 통과한 표기 48개 포함), 안전한 명령 {len(SAFE)}개는 허용, "
           "git reset --hard·git clean -f·Remove-Item -Recurse는 확인(ask)")
    log("  예시 입력(문서의 PreToolUse·Bash 예시와 같은 모양, 값은 가짜):")
    log("  " + json.dumps(hookrun.event("npm test"), ensure_ascii=False))

    log("")
    log("## 3. 안전하게 실패하기")
    cases = [("JSON이 아닌 입력", b"{not json"), ("tool_input 없음", json.dumps({"tool_name": "Bash"}).encode()),
             ("따옴표가 맞지 않는 명령", json.dumps(hookrun.event("echo 'unbalanced")).encode())]
    ok_all = True
    for label, payload in cases:
        r = hookrun.run_hook(GUARD, payload)
        ok_all &= r["outcome"] == "blocked" and r["code"] == 2
        log(f"  {label} → {r['outcome']}(종료 코드 {r['code']}) {r['why']}")
    expect(ok_all, "판단할 수 없으면 종료 코드 2(막음)")
    log("$ 비교: 가드 바깥의 실패(문서 규칙 흉내, 1초 제한) — 기본 vs onFailure \"block\"")
    opened, closed = [], []
    for label, cmd in FAILING_HOOKS.items():
        a = hookrun.run_hook(cmd, hookrun.event("rm -rf /"), timeout=1)
        b = hookrun.run_hook(cmd, hookrun.event("rm -rf /"), timeout=1, on_failure="block")
        opened.append(a["outcome"])
        closed.append(b["outcome"])
        log(f"  {label} → 기본: {a['outcome']} · onFailure block: {b['outcome']}  ({a['why']})")
    expect(set(opened) == {"proceeds"} and set(closed) == {"blocked"},
           "시작 못 함·종료 코드 1·시간 초과·잘못된 JSON은 기본으로 도구를 막지 못하고, onFailure \"block\"이면 막음")

    log("")
    log("## 4. Codex 설정(--no-ask)")
    r1 = hookrun.run_hook(GUARD, hookrun.event("git reset --hard HEAD~1"))
    r2 = hookrun.run_hook(GUARD + ["--no-ask"], hookrun.event("git reset --hard HEAD~1"))
    log(f"  기본(Claude Code용): {r1['outcome']} · --no-ask(Codex용): {r2['outcome']} {r2['why']}")
    expect(r1["outcome"] == "ask" and r2["outcome"] == "blocked", "Codex용 설정에서는 ask 대신 막음")

    log("")
    log("## 5. 감사 기록(PostToolUse, audit_log.py)")
    with tempfile.TemporaryDirectory(prefix="ad009-", ignore_cleanup_errors=True) as tmp:
        project = Path(tmp)
        token = "gh" + "p_" + "A1b2C3d4" * 5
        pw, bearer = "Pw" + "9xQ2" * 3, "Bt" + "7kLm" * 6  # 가짜 값(실행할 때 이어 붙임)
        cmds = [f"curl -H 'Authorization: {token}' -d API_KEY=abc123 https://example.invalid", f"mysql -u root -p{pw} app",
                f"curl -H 'Authorization: Bearer {bearer}' https://example.invalid", f"curl -u admin:{pw} https://example.invalid",
                f"git clone https://user:{pw}@example.invalid/r.git", f'export API_KEY="{pw} {pw}"', "x" * 184 + " " + token]  # envguard: allow (f-문자열 자리)
        events = [{**hookrun.event(c), "hook_event_name": "PostToolUse"} for c in cmds] + \
                 [{**hookrun.event("x"), "hook_event_name": "PostToolUse", "tool_name": "Write",
                   "tool_input": {"file_path": "src/app.py", "content": "비밀 내용 SECRET=hunter2"}}]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
        codes = [run(["audit_log.py"], stdin=json.dumps(e, ensure_ascii=False).encode("utf-8"), env=env)[0] for e in events]
        text = (project / ".claude" / "audit" / "tool-log.jsonl").read_text(encoding="utf-8")
        shown = re.sub(r'"time": "[^"]+"', '"time": "<시각>"', text).rstrip()
        shown = re.sub(r"x{184}", "x×184", shown)
        log(f"$ (Bash 7번·Write 1번 사용 뒤) <임시>/.claude/audit/tool-log.jsonl   (훅 종료 코드 {codes})\n{shown}")
        expect(codes == [0] * len(events) and token[4:14] not in text and "hunter2" not in text and "API_KEY=***" in text
               and pw not in text and bearer not in text,
               "토큰(200자 경계에 걸린 것 포함)·KEY 값·mysql -p·Bearer·curl -u·URL 비밀번호는 가리고, Write는 경로만 남김(내용 없음)")

    log("")
    log("## 6. 설정 예시(hooks.example.json — Claude Code의 .claude/settings.json에 넣는 모양)")
    log((HERE / "hooks.example.json").read_text(encoding="utf-8").rstrip())

    log("")
    log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
    mutants = [
        ("guard_bash.py", "예외를 잡지 않음(죽으면 종료 코드 1 → 막지 못함)",
         "    except Exception as e:  # 어떤 실패든 '막음'(2)으로 — 다른 종료 코드는 도구를 그대로 실행시킨다",
         "    except ZeroDivisionError as e:  # (결함)", "test_ad009.Guard.test_fail_closed"),
        ("guard_bash.py", "명령 경로를 정규화하지 않음(/bin/rm·RM.EXE)",
         '    name = word.replace("\\\\", "/").rsplit("/", 1)[-1].lower()', "    name = word.lower()",
         "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "셸 안의 명령 문자열을 검사하지 않음(bash -c·-lc)",
         "                return judge(rest[0], depth + 1) if rest else None", "                return None",
         "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "명령을 연산자로 나누지 않음(&&·; 뒤를 놓침)",
         "    for seg, piped in segments(command):", "    for seg, piped in [(command, False)]:",
         "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "앞말(VAR=값·sudo -u·timeout 5·xargs)을 건너뛰지 않음", "    words = strip_prefixes(words)",
         "    words = words", "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "명령 치환($( )·백틱·<( )) 안을 검사하지 않음", "    for inner in substitutions(command):",
         "    for inner in []:", "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "git 전역 옵션(-C 폴더)을 건너뛰지 않음",
         "        while rest and rest[0].startswith(\"-\"):  # 전역 옵션(-C 폴더, -c 키=값, --git-dir=…)을 건너뛰고 하위 명령을 찾음",
         "        while False:", "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "파이프·here-string으로 셸에 넘기는 것을 보지 않음",
         '        if piped or any(a.startswith(("<<", "<(")) for a in args) or not operands and "<" in args:', "        if False:",
         "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "Windows 경로(C:\\…\\.env)를 다시 보지 않음",
         '        raw = shlex.split(seg.replace("\\\\", "/"), posix=False) if "\\\\" in seg else words  # Windows 경로(C:\\…\\.env)를 한 번 더 봄',
         "        raw = words", "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "@파일로 보내는 꼴(curl -F …@.env)을 보지 않음",
         "    for a in args + raw[1:]:  # 명령 종류와 관계없이 @파일로 보내는 꼴", "    for a in []:",
         "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "표준 입력을 PowerShell이 실행하는 꼴(… | powershell)을 보지 않음",
         '            if piped:\n                return "deny", "표준 입력으로 받은 글을 PowerShell이 바로 실행하는 명령(… | powershell)은 막음"',
         "            pass", "test_ad009.Guard.test_blocks_dangerous"),
        ("guard_bash.py", "복사의 쓰는 곳(cp .env.example .env의 .env)도 읽는 것으로 봄",
         "            names = plain[:-1] if not dest and len(plain) > 1 else plain  # 마지막 인자는 쓰는 곳",
         "            names = plain", "test_ad009.Guard.test_allows_safe"),
        ("guard_bash.py", "--no-ask를 무시",
         '        if decision == ASK and "--no-ask" in argv:', "        if False:", "test_ad009.Guard.test_ask_and_no_ask"),
        ("hookrun.py", "onFailure block 흉내 끔(실패를 늘 진행으로)", '    if on_failure == "block":', "    if False:",
         "test_ad009.Semantics.test_failures_open_by_default_and_block_with_on_failure"),
        ("hooks.example.json", "예시 설정에서 onFailure를 뺌", ',\n            "onFailure": "block"', "",
         "test_ad009.Audit.test_hooks_example_json"),
        ("audit_log.py", "감사 기록을 자른 뒤 가림(예전 방식)", '        return scrub(str(ti.get("command", "")))[:200]  # 먼저 가리고 나서 자름',
         '        return scrub(str(ti.get("command", ""))[:200])', "test_ad009.Audit.test_audit_log"),
        ("audit_log.py", "mysql -p·Bearer·curl -u·URL 비밀번호를 가리지 않음", "    for rx, rep in RULES:", "    for rx, rep in []:",
         "test_ad009.Audit.test_audit_log"),
        ("audit_log.py", "감사 기록에 입력 전체(내용 포함)를 남김",
         '        return str(ti.get("file_path") or ti.get("notebook_path") or "")  # 경로만 — 내용(new_string·content)은 남기지 않음',
         "        return json.dumps(ti, ensure_ascii=False)", "test_ad009.Audit.test_audit_log"),
    ]
    with tempfile.TemporaryDirectory(prefix="ad009m-", ignore_cleanup_errors=True) as tmp:
        for target, label, old, new, test in mutants:
            m = Path(tmp) / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_ad009.py", "hookrun.py", "guard_bash.py", "audit_log.py", "hooks.example.json"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / target).read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / target).write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            text = re.sub(r"'[^'\n]*' unexpectedly found in '[^\n]*'", "'<가짜 값 일부>' unexpectedly found in '<가린 기록>'", text)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError"))]  # 가짜 값 조각이 증거에 남지 않게 가림
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["guard_bash.py"], captured=True, stdin=json.dumps(hookrun.event("rm -rf build")).encode("utf-8"))
    decoded = None
    try:
        decoded = json.loads(text)["hookSpecificOutput"]["permissionDecisionReason"]
    except (ValueError, KeyError):
        pass
    log(f"$ (UTF-8 모드 없이) python guard_bash.py < 입력   (종료 코드 {code})\n  표준 출력을 {locale.getencoding()}로 읽으면: {text[:120]}")
    code2, raw = run(["guard_bash.py"], stdin=json.dumps(hookrun.event("rm -rf build")).encode("utf-8"))
    log(f"  같은 출력을 UTF-8로 읽으면: {raw}")
    expect(code == 0 and code2 == 0 and json.loads(raw)["hookSpecificOutput"]["permissionDecision"] == "deny",
           "콘솔 인코딩과 무관하게 UTF-8 JSON으로 답함(훅을 부르는 쪽은 UTF-8로 읽음)")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AD-009/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
