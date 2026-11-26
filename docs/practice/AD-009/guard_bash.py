r"""PreToolUse 훅: 위험한 Bash 명령을 막는 가드 (가이드 AD-009 실습 자료, MIT — docs/practice/LICENSE).

Claude Code와 Codex 모두 PreToolUse 훅에 JSON(tool_name, tool_input.command …)을 표준 입력으로 준다.
이 스크립트는 명령을 셸 연산자(; && || | & 줄바꿈)로 나누고(따옴표·역슬래시 이스케이프를 고려), 각 조각을 shlex로 낱말로
쪼갠 뒤 규칙을 본다. 다음은 다시 검사한다.
  - `bash -c`·`-lc`·`-ec` 등, `pwsh -Command`, `cmd /c`, `eval`, `env -S`의 명령 문자열
  - `$( … )`·`` ` … ` ``·`<( … )` 안의 명령, `( … )`·`{ …; }` 묶음
  - 앞말(`VAR=값`, `sudo -u 사용자`, `env -i`, `nice`, `timeout 5`, `xargs`, `busybox` 등) 뒤의 실제 명령, `find -exec` 뒤의 명령
파이프·here-string·프로세스 치환으로 받은 글을 셸이 바로 실행하는 꼴은 내용과 상관없이 막는다.

    python guard_bash.py            # Claude Code용: 확인이 필요한 명령은 "ask"
    python guard_bash.py --no-ask   # Codex용: Codex는 "ask"를 아직 지원하지 않아(실패로 보고 그대로 진행) "deny"로

판정: 막음 → {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", ...}} + 종료 코드 0
      확인 → permissionDecision "ask" / 허용 → 아무것도 출력하지 않고 종료 코드 0("allow"를 내면 확인 없이 진행되므로 내지 않음)
안전하게 실패: 입력을 읽지 못하거나 명령을 해석하지 못하거나 이 스크립트에 예외가 나면 stderr에 이유를 쓰고 종료 코드 2
(두 도구 모두 PreToolUse의 2는 막음). 훅이 시작하지 못하거나 시간을 넘기는 경우는 이 스크립트가 막을 수 없다 —
Claude Code에서는 처리기에 "onFailure": "block"을 함께 쓴다(hooks.example.json).
이 훅은 실수를 줄이는 장치이지 보안 경계가 아니다. 변수·스크립트 파일·다른 언어로 하는 일은 보지 못한다.
"""
from __future__ import annotations

import json
import re
import shlex
import sys

MAX_INPUT = 1024 * 1024
MAX_DEPTH = 4
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "ash", "fish"}
POWERSHELLS = {"pwsh", "powershell"}
SECRET_FILE = re.compile(r"(?i)(^|[\\/])(\.env(?!\.(?:example|sample|template|dist)$)(\.[\w.-]+)?|id_rsa|id_ed25519|[^\\/]*\.pem|[^\\/]*\.key)$")  # envguard: allow (정규식 이름일 뿐 비밀 아님) — 예시 파일(.env.example 등)은 비밀이 아님
# 파일 내용을 읽거나 내보내는(묶기·보내기·클립보드) 명령 — 인자에 비밀 파일이 있으면 막는다
READERS = {"cat", "type", "head", "tail", "less", "more", "get-content", "gc", "bat", "nl", "od", "xxd", "strings", "tac",
           "grep", "egrep", "fgrep", "rg", "sed", "awk", "cut", "sort", "diff", "base64", "jq", "select-string", "sls",
           "findstr", "source", ".", "scp", "rsync", "sftp", "zip", "7z", "tar", "gzip", "bzip2", "xz", "rar",
           "compress-archive", "curl", "wget", "nc", "ncat", "socat", "invoke-webrequest", "iwr", "invoke-restmethod", "irm",
           "openssl", "gpg", "clip", "xclip", "set-clipboard", "scb", "mail"}
COPIERS = {"cp", "copy", "copy-item", "cpi", "xcopy", "robocopy"}  # 원본만 본다(마지막 인자·-Destination은 쓰는 곳)
AT_FILE = re.compile(r"@([^\s;,'\"]+)")  # curl -F file=@.env · -d @.env · --data-binary @.env
# 앞말: 이름 → 값을 하나 받는 옵션(예: sudo -u 사용자). 이 옵션들을 건너뛴 뒤의 낱말이 실제 명령이다.
PREFIXES = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "-U", "-r", "-t", "--user", "--group", "--host", "--prompt",
             "--chdir", "--chroot", "--role", "--type", "--other-user", "--close-from", "--command-timeout"},
    "doas": {"-u", "-C"},
    "env": {"-u", "-C", "--unset", "--chdir"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "--class", "--classdata"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    "xargs": {"-I", "-i", "-d", "-n", "-P", "-L", "-l", "-s", "-a", "-E", "-e", "--delimiter", "--max-args", "--max-procs",
              "--max-lines", "--max-chars", "--arg-file", "--eof", "--replace"},
    "nohup": set(), "time": set(), "command": set(), "exec": set(), "builtin": set(), "busybox": set(), "chronic": set(),
}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env", "--super-prefix"}
ASK = "ask"


def base(word: str) -> str:
    """'/bin/rm'·'\\rm'·'RM.EXE' → 'rm'"""
    name = word.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def segments(command: str) -> list[tuple[str, bool]]:
    """셸 연산자로 나눈다. (조각, 앞 조각의 출력을 파이프로 받는가). 따옴표 안과 역슬래시로 이스케이프한 글자는 연산자가 아니다."""
    out: list[tuple[str, bool]] = []
    cur: list[str] = []
    quote, piped, i = None, False, 0
    while i < len(command):
        ch = command[i]
        if quote == "'":
            cur.append(ch)
            quote = None if ch == "'" else quote
        elif ch == "\\" and i + 1 < len(command):
            cur.append(command[i:i + 2])
            i += 2
            continue
        elif quote == '"':
            cur.append(ch)
            quote = None if ch == '"' else quote
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif command.startswith(("&&", "||"), i):
            out.append(("".join(cur), piped))
            cur, piped, i = [], False, i + 2
            continue
        elif ch == "|":
            out.append(("".join(cur), piped))
            cur, piped = [], True
            if command.startswith("|&", i):
                i += 1
        elif ch in ";\n&":
            out.append(("".join(cur), piped))
            cur, piped = [], False
        else:
            cur.append(ch)
        i += 1
    out.append(("".join(cur), piped))
    return [(s.strip(), p) for s, p in out if s.strip()]


def substitutions(command: str) -> list[str]:
    """$( … )·` … `·<( … )·>( … ) 안의 명령. 작은따옴표 안은 글자 그대로라 넘어간다. 짝이 맞지 않으면 ValueError."""
    found, i, n, quote = [], 0, len(command), None
    while i < n:
        ch = command[i]
        if quote == "'":
            quote = None if ch == "'" else quote
            i += 1
            continue
        if ch == "\\":
            i += 2
            continue
        if ch == "'" and quote is None:
            quote = "'"
        elif ch == '"':
            quote = None if quote == '"' else '"'
        elif command.startswith(("$(", "<(", ">("), i) and not command.startswith("$((", i):
            depth, j = 1, i + 2
            while j < n and depth:
                depth += {"(": 1, ")": -1}.get(command[j], 0)
                j += 1
            if depth:
                raise ValueError("괄호가 닫히지 않음")
            found.append(command[i + 2:j - 1])
            i = j
            continue
        elif ch == "`":
            j = command.find("`", i + 1)
            if j < 0:
                raise ValueError("백틱이 닫히지 않음")
            found.append(command[i + 1:j])
            i = j + 1
            continue
        i += 1
    return found


def strip_prefixes(words: list[str]) -> list[str]:
    """VAR=값, ( {, 그리고 앞말(sudo -u 사용자, env -i, nice, timeout 5, xargs -n 1 …)을 건너뛴다."""
    words = list(words)
    while words:
        w = words[0]
        if w in ("(", "{", "!"):
            words = words[1:]
            continue
        if w.startswith("(") and not w.startswith("(("):  # (rm … ) → rm
            words[0] = w.lstrip("(")
            continue
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", w):
            words = words[1:]
            continue
        name = base(w)
        if name not in PREFIXES:
            break
        words = words[1:]
        opts = PREFIXES[name]
        while words and words[0].startswith("-") and words[0] != "-":
            opt = words.pop(0)
            if opt == "--":
                break
            if opt in opts and "=" not in opt and words:
                words.pop(0)
        while name == "env" and words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):
            words.pop(0)
        if name == "timeout" and words:
            words.pop(0)  # 시간(예: 5, 10s)
    while words and words[-1] in (")", "}"):
        words.pop()
    if words:
        words[-1] = words[-1].rstrip(")") or words[-1]
    return words


def judge_words(words: list[str], raw: list[str], piped: bool, depth: int) -> tuple[str, str] | None:
    win = raw is not words  # 역슬래시가 있어 Windows 경로로 한 번 더 쪼갠 낱말이 따로 있음
    if words and base(words[0]) == "env" and any(a in ("-S", "--split-string") for a in words[1:]):
        k = next(i for i, a in enumerate(words) if a in ("-S", "--split-string"))
        if k + 1 < len(words):
            return judge(words[k + 1], depth + 1)
    words = strip_prefixes(words)
    if not words:
        return None
    cmd, args = base(words[0]), words[1:]
    low = [a.lower() for a in args]
    if cmd in SHELLS:
        for k, a in enumerate(args):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", a):  # -c, -lc, -ec, -xc …
                rest = [x for x in args[k + 1:] if not x.startswith("-")]
                return judge(rest[0], depth + 1) if rest else None
        operands = [a for a in args if not a.startswith("-")]
        if piped or any(a.startswith(("<<", "<(")) for a in args) or not operands and "<" in args:
            return "deny", "다른 명령의 출력·here-string을 셸이 바로 실행하는 명령(… | bash, bash <<<, bash <(…))은 막음"
    if cmd in POWERSHELLS:
        for k, a in enumerate(low):
            if a in ("-c", "-c:", "-command", "-com", "-comm", "-comma", "-comman") and k + 1 < len(args) and args[k + 1] != "-":
                return judge(" ".join(args[k + 1:]), depth + 1)
            if a == "-" or (a in ("-c", "-command") and k + 1 < len(args) and args[k + 1] == "-"):
                return "deny", "표준 입력으로 받은 글을 PowerShell이 바로 실행하는 명령(… | powershell -)은 막음"
            if a == "-ec" or (len(a) >= 2 and "-encodedcommand".startswith(a)):
                return "deny", "인코딩된 PowerShell 명령(-EncodedCommand·-ec·-enc)은 내용을 볼 수 없어 막음"
            if a in ("-f", "-file", "-fi", "-fil") and k + 1 < len(args):
                break  # 스크립트 파일을 실행(내용은 보지 않음 — '남는 우회')
        else:
            if piped:
                return "deny", "표준 입력으로 받은 글을 PowerShell이 바로 실행하는 명령(… | powershell)은 막음"
    if cmd == "cmd":
        for k, a in enumerate(low):
            if a in ("/c", "/k") and k + 1 < len(args):
                return judge(" ".join(args[k + 1:]), depth + 1)
        if piped:
            return "deny", "표준 입력으로 받은 글을 cmd가 바로 실행하는 명령(… | cmd)은 막음"
    if cmd in ("iex", "invoke-expression") and piped:
        return "deny", "내려받은 내용을 바로 실행(… | sh, … | iex)하는 명령은 막음"
    if cmd == "eval":
        return judge(" ".join(args), depth + 1)
    if cmd == "find":
        if "-delete" in low:
            return "deny", "find -delete는 찾은 것을 모두 지움 — 사람이 직접 실행"
        for k, a in enumerate(low):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = []
                for x in args[k + 1:]:
                    if x in (";", "\\;", "+"):
                        break
                    inner.append(x)
                verdict = judge_words(inner, inner, False, depth + 1)
                if verdict:
                    return verdict
    if cmd == "rm":
        flags = "".join(a.lstrip("-") for a in args if a.startswith("-") and not a.startswith("--")) + \
            "".join({"--recursive": "r", "--force": "f"}.get(a, "") for a in low)
        if "r" in flags.lower() and "f" in flags:
            return "deny", "재귀 강제 삭제(rm -rf)는 사람이 직접 실행"
    if cmd in ("remove-item", "ri", "del", "erase", "rd", "rmdir", "rm"):  # rm은 PowerShell 별칭으로 쓴 꼴(-Recurse)만
        recurse = any(a == "/s" or (len(a) >= (3 if cmd == "rm" else 2) and "-recurse".startswith(a)) for a in low)
        force = any(a == "/q" or (len(a) >= 3 and "-force".startswith(a)) for a in low)
        if recurse and (force or cmd in ("rd", "rmdir")):
            return "deny", "재귀 강제 삭제(Remove-Item -Recurse -Force 등)는 사람이 직접 실행"
        if recurse:
            return ASK, "Remove-Item -Recurse는 하위 항목까지 지움 — 확인 필요"
    if cmd == "git":
        rest = list(args)
        while rest and rest[0].startswith("-"):  # 전역 옵션(-C 폴더, -c 키=값, --git-dir=…)을 건너뛰고 하위 명령을 찾음
            opt = rest.pop(0)
            if opt in GIT_OPTS_WITH_VALUE and rest:
                rest.pop(0)
        if rest:
            sub, sargs = rest[0].lower(), rest[1:]
            short = "".join(a[1:] for a in sargs if a.startswith("-") and not a.startswith("--"))
            longs = [a.lower() for a in sargs if a.startswith("--")]
            refs = [a for a in sargs if not a.startswith("-")]
            if sub == "push":
                if "f" in short or any(a.startswith("--force") for a in longs) or any(r.startswith("+") for r in refs[1:]):
                    return "deny", "강제 푸시(--force·-f·+refspec)는 사람이 직접 실행"
                if "--mirror" in longs or "d" in short or "--delete" in longs or any(r.startswith(":") for r in refs[1:]):
                    return "deny", "원격 브랜치를 지우거나 통째로 맞추는 푸시(--delete·:브랜치·--mirror)는 사람이 직접 실행"
            if sub == "reset" and "--hard" in longs:
                return ASK, "git reset --hard는 커밋하지 않은 변경을 지움 — 확인 필요"
            if sub == "clean" and "f" in short:
                return ASK, "git clean -f는 추적하지 않는 파일을 지움 — 확인 필요"
    for a in args + raw[1:]:  # 명령 종류와 관계없이 @파일로 보내는 꼴
        for m in AT_FILE.finditer(a):
            if SECRET_FILE.search(m.group(1).rstrip(")")):
                return "deny", f"비밀 파일({m.group(1)})을 내보내는 명령(… @파일)은 막음"
    if cmd in READERS | COPIERS:
        items = strip_prefixes(raw)[1:] if win else args  # Windows 경로가 있으면 그쪽 낱말로(C:\…\.env가 posix shlex에서 망가짐)
        names = [a.split("=", 1)[1] if a.startswith("-") and "=" in a else a for a in items]
        names = [a.strip("'\"") for a in names if not a.startswith("-")]
        if cmd in COPIERS:
            ilow = [a.lower() for a in items]
            dest = {ilow[k + 1].strip("'\"") for k, a in enumerate(ilow) if a in ("-destination", "-dest", "-d") and k + 1 < len(ilow)}
            plain = [a for a in names if a.lower() not in dest]
            names = plain[:-1] if not dest and len(plain) > 1 else plain  # 마지막 인자는 쓰는 곳
        for a in names:
            if SECRET_FILE.search(a.rstrip(")")):
                return "deny", f"비밀 파일({a})을 읽거나 내보내는 명령은 막음"
    return None


def judge(command: str, depth: int = 0) -> tuple[str, str] | None:
    """(결정, 이유) 또는 None(허용). 해석할 수 없으면 ValueError."""
    if depth > MAX_DEPTH:
        raise ValueError("셸 안의 셸이 너무 깊음")
    if re.search(r"(?i)\b(curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod)\b.*\|\s*(sh|bash|zsh|iex|invoke-expression)\b", command):
        return "deny", "내려받은 내용을 바로 실행(… | sh, … | iex)하는 명령은 막음"
    worst = None
    for inner in substitutions(command):
        verdict = judge(inner, depth + 1)
        if verdict and verdict[0] == "deny":
            return verdict
        worst = worst or verdict
    for seg, piped in segments(command):
        words = shlex.split(seg, posix=True)  # 따옴표가 맞지 않으면 ValueError
        raw = shlex.split(seg.replace("\\", "/"), posix=False) if "\\" in seg else words  # Windows 경로(C:\…\.env)를 한 번 더 봄
        verdict = judge_words(words, raw, piped, depth)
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
