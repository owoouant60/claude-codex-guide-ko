r"""훅을 문서에 적힌 규칙대로 불러 보는 시험용 실행기 (가이드 AD-009 실습 자료, MIT — docs/practice/LICENSE).

Claude Code·Codex를 대신하지 않는다. 두 도구 문서가 적은 PreToolUse 규칙만 흉내 내어, 훅 스크립트가 그 규칙 안에서
기대한 판정을 내는지 시험한다.
- 종료 코드 0: 표준 출력이 JSON 객체 하나면 hookSpecificOutput.permissionDecision을 읽는다(없으면 허용).
- 종료 코드 2: 막음, 이유는 stderr.
- 실패: 시작하지 못함, 0·2가 아닌 종료 코드, 시간 초과, 잘못된 JSON 출력(일반 텍스트 출력은 실패가 아님).
  기본은 막지 않아 도구가 그대로 실행된다. Claude Code의 처리기 필드 "onFailure": "block"이면 종료 코드 2처럼 막는다.

    python hookrun.py "<명령>" [--no-ask] [--timeout 10] [--on-failure block]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def event(command: str, cwd: str = "C:/project") -> dict:
    """Claude Code 문서의 PreToolUse(Bash) 예시와 같은 모양(값은 가짜)."""
    return {"session_id": "abc123", "transcript_path": "C:/Users/me/.claude/projects/x/transcript.jsonl", "cwd": cwd,
            "permission_mode": "default", "hook_event_name": "PreToolUse", "tool_name": "Bash",
            "tool_input": {"command": command, "description": "시험", "timeout": 120000, "run_in_background": False},
            "tool_use_id": "toolu_test"}


def failure(why: str, on_failure: str, code) -> dict:
    if on_failure == "block":
        return {"outcome": "blocked", "why": f"{why} — onFailure \"block\"라 종료 코드 2처럼 막음", "code": code}
    return {"outcome": "proceeds", "why": f"{why} — 막지 않는 실패라 도구가 그대로 실행됨", "code": code}


def run_hook(cmd: list[str], payload, timeout: float = 10.0, on_failure: str = "continue") -> dict:
    data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        p = subprocess.run(cmd, input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return failure(f"시간 초과({timeout:g}초)", on_failure, None)
    except OSError as e:
        return failure(f"시작하지 못함({type(e).__name__})", on_failure, None)
    out, err = p.stdout.decode("utf-8", "replace").strip(), p.stderr.decode("utf-8", "replace").strip()
    if p.returncode == 2:
        return {"outcome": "blocked", "why": err, "code": 2}
    if p.returncode != 0:
        return failure(f"0·2가 아닌 종료 코드({p.returncode})", on_failure, p.returncode)
    if not out:
        return {"outcome": "allowed", "why": "", "code": 0}
    if not out.startswith("{"):
        return {"outcome": "allowed", "why": f"일반 텍스트 출력(실패 아님): {out[:80]}", "code": 0}
    try:
        obj = json.loads(out)
        decision = obj["hookSpecificOutput"]["permissionDecision"]
        reason = obj["hookSpecificOutput"].get("permissionDecisionReason", "")
    except (ValueError, KeyError, TypeError):
        return failure("잘못된 JSON 출력", on_failure, 0)
    return {"outcome": {"deny": "blocked", "ask": "ask", "allow": "allowed"}.get(decision, "allowed"), "why": reason, "code": 0}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="PreToolUse 훅을 문서 규칙대로 불러 보기(훅: guard_bash.py)")
    ap.add_argument("command")
    ap.add_argument("--no-ask", action="store_true", help="guard_bash.py에 --no-ask를 넘김(Codex용 설정)")
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--on-failure", choices=("continue", "block"), default="continue", help="Claude Code 처리기의 onFailure 흉내")
    a = ap.parse_args()
    hook = [sys.executable, "-B", str(HERE / "guard_bash.py"), *(["--no-ask"] if a.no_ask else [])]
    r = run_hook(hook, event(a.command), a.timeout, a.on_failure)
    print(f"{r['outcome']}: {r['why']}" if r["why"] else r["outcome"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
