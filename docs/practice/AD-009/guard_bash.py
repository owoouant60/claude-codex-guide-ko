r"""PreToolUse 훅: 위험한 Bash 명령을 막는 가드 (가이드 AD-009 실습 자료, MIT — docs/practice/LICENSE).

Claude Code와 Codex 모두 PreToolUse 훅에 JSON(tool_name, tool_input.command …)을 표준 입력으로 준다.
이 스크립트는 명령을 셸 연산자(; && || | 줄바꿈)로 나누고, 각 조각을 shlex로 낱말로 쪼갠 뒤 규칙을 본다.
`bash -c "…"`·`sh -c`·`pwsh -Command`·`cmd /c` 안의 문자열도 다시 검사한다.

    python guard_bash.py            # Claude Code용: 확인이 필요한 명령은 "ask"
    python guard_bash.py --no-ask   # Codex용: Codex는 "ask"를 아직 지원하지 않아(실패로 보고 그대로 진행) "deny"로

판정: 막음 → {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", ...}} + 종료 코드 0
      확인 → permissionDecision "ask" / 허용 → 아무것도 출력하지 않고 종료 코드 0
안전하게 실패: 입력을 읽지 못하거나 명령을 해석하지 못하거나 이 스크립트에 예외가 나면 stderr에 이유를 쓰고 종료 코드 2
(두 도구 모두 PreToolUse의 2는 막음). 종료 코드 1 등 다른 값은 '막지 않는 오류'라 도구가 그대로 실행된다 — 그래서 모든 예외를 잡는다.
이 훅은 실수를 줄이는 장치이지 보안 경계가 아니다(두 도구 문서). 확실히 막을 것은 권한 설정으로.
"""
from __future__ import annotations

import json
import re
import shlex
import sys

MAX_INPUT = 1024 * 1024
SHELLS = {"sh", "bash", "zsh", "dash"}
POWERSHELLS = {"pwsh", "powershell"}
SECRET_FILE = re.compile(r"(?i)(^|[\\/])(\.env(\.[\w.-]+)?|id_rsa|id_ed25519|[^\\/]*\.pem|[^\\/]*\.key)$")  # envguard: allow (정규식 이름일 뿐 비밀 아님)
READERS = {"cat", "type", "head", "tail", "less", "more", "get-content", "gc", "bat", "nl", "od", "xxd", "strings"}
ASK = "ask"


def base(word: str) -> str:
    """'/bin/rm'·'\\rm'·'RM.EXE' → 'rm'"""
    name = word.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def segments(command: str) -> list[str]:
    """셸 연산자로 대충 나눈다(따옴표 안의 연산자는 그대로 둠)."""
    out, cur, quote, i = [], [], None, 0
    while i < len(command):
        ch = command[i]
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif command.startswith(("&&", "||"), i):
            out.append("".join(cur))
            cur, i = [], i + 2
            continue
        elif ch in ";|\n&":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def judge_words(words: list[str], depth: int) -> tuple[str, str] | None:
    while words and base(words[0]) in ("sudo", "env", "nohup", "time", "command", "exec"):
        words = words[1:]  # 앞에 붙는 실행기는 건너뛰고 실제 명령을 본다
    if not words:
        return None
    cmd, args = base(words[0]), words[1:]
    low = [a.lower() for a in args]
    if cmd in SHELLS | {"cmd"} | POWERSHELLS:  # 셸 안의 명령 문자열을 다시 검사
        for k, a in enumerate(low):
            if a in ("-c", "/c", "/k", "-command", "-c:") and k + 1 < len(args):
                return judge(" ".join(args[k + 1:]) if cmd in POWERSHELLS | {"cmd"} else args[k + 1], depth + 1)
        if cmd in POWERSHELLS and any(a in ("-encodedcommand", "-enc", "-e") for a in low):
            return "deny", "인코딩된 PowerShell 명령은 내용을 볼 수 없어 막음"
    if cmd == "eval":
        return judge(" ".join(args), depth + 1)
    if cmd == "rm":
        flags = "".join(a.lstrip("-") for a in args if a.startswith("-") and not a.startswith("--")) + \
            "".join({"--recursive": "r", "--force": "f"}.get(a, "") for a in low)
        if "r" in flags.lower() and "f" in flags:
            return "deny", "재귀 강제 삭제(rm -rf)는 사람이 직접 실행"
    if cmd in ("remove-item", "ri", "del", "rd", "rmdir", "rmdir.exe", "erase"):
        if any(a in ("-recurse", "/s") for a in low) and (cmd in ("rd", "rmdir") or any(a in ("-force", "/q") for a in low)):
            return "deny", "재귀 강제 삭제(Remove-Item -Recurse -Force 등)는 사람이 직접 실행"
    if cmd == "git" and args:
        sub = low[0]
        if sub == "push" and (any(a in ("--force", "-f", "--force-with-lease") or a.startswith("--force") for a in low)
                              or any(a.startswith("+") for a in args[1:])):
            return "deny", "강제 푸시(--force·-f·+refspec)는 사람이 직접 실행"
        if sub == "reset" and "--hard" in low:
            return ASK, "git reset --hard는 커밋하지 않은 변경을 지움 — 확인 필요"
        if sub == "clean" and any(a.startswith("-") and "f" in a for a in low):
            return ASK, "git clean -f는 추적하지 않는 파일을 지움 — 확인 필요"
    if cmd in READERS:
        for a in args:
            if not a.startswith("-") and SECRET_FILE.search(a.strip("'\"")):
                return "deny", f"비밀 파일({a})을 읽는 명령은 막음"
    return None


def judge(command: str, depth: int = 0) -> tuple[str, str] | None:
    """(결정, 이유) 또는 None(허용). 해석할 수 없으면 ValueError."""
    if depth > 3:
        raise ValueError("셸 안의 셸이 너무 깊음")
    if re.search(r"(?i)\b(curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod)\b.*\|\s*(sh|bash|zsh|iex|invoke-expression)\b", command):
        return "deny", "내려받은 내용을 바로 실행(… | sh, … | iex)하는 명령은 막음"
    worst = None
    for seg in segments(command):
        words = shlex.split(seg, posix=True)  # 따옴표가 맞지 않으면 ValueError
        verdict = judge_words(words, depth)
        if verdict and verdict[0] == "deny":
            return verdict
        worst = worst or verdict
    return worst


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError("입력이 1 MiB를 넘음")
        event = json.loads(raw.decode("utf-8"))
        if not isinstance(event, dict) or event.get("tool_name") != "Bash":
            return 0  # 이 훅은 Bash만 본다(matcher로도 거르지만 한 번 더)
        command = event.get("tool_input", {}).get("command")
        if not isinstance(command, str):
            raise ValueError("tool_input.command가 문자열이 아님")
        verdict = judge(command)
        if verdict is None:
            return 0
        decision, reason = verdict
        if decision == ASK and "--no-ask" in argv:
            decision, reason = "deny", reason + "(이 설정은 ask 대신 막음)"
        out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                      "permissionDecisionReason": reason}}
        sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
        return 0
    except Exception as e:  # 어떤 실패든 '막음'(2)으로 — 다른 종료 코드는 도구를 그대로 실행시킨다
        sys.stderr.buffer.write(f"guard_bash: 판단할 수 없어 막음: {type(e).__name__}: {e}\n".encode("utf-8", "backslashreplace"))
        return 2


if __name__ == "__main__":
    sys.exit(main())
