r"""훅을 문서에 적힌 규칙대로 불러 보는 시험용 실행기 (가이드 AD-009 실습 자료, MIT — docs/practice/LICENSE).

Claude Code·Codex를 대신하지 않는다. 두 도구 문서가 적은 PreToolUse 규칙만 흉내 내어, 훅 스크립트가 그 규칙 안에서
기대한 판정을 내는지 시험한다.
- 종료 코드 0: 표준 출력이 JSON 객체 하나면 hookSpecificOutput.permissionDecision을 읽는다(없으면 허용).
- 종료 코드 2: 막음, 이유는 stderr.
- 그 밖의 종료 코드: 막지 않는 오류 — 도구는 그대로 실행된다.
- 시간 초과: (Claude Code 문서) PreToolUse 훅이 시간을 넘기면 onFailure가 "block"이 아닌 한 막지 않는다.

    python hookrun.py "<명령>" [--hook "python guard_bash.py"] [--timeout 10]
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


def run_hook(cmd: list[str], payload, timeout: float = 10.0) -> dict:
    data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        p = subprocess.run(cmd, input=data, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"outcome": "proceeds", "why": f"시간 초과({timeout:g}초) — onFailure가 block이 아니면 막지 않음", "code": None}
    out, err = p.stdout.decode("utf-8", "replace").strip(), p.stderr.decode("utf-8", "replace").strip()
    if p.returncode == 2:
        return {"outcome": "blocked", "why": err, "code": 2}
    if p.returncode != 0:
        return {"outcome": "proceeds", "why": f"막지 않는 오류(종료 코드 {p.returncode}) — 도구가 그대로 실행됨: {err[-120:]}",
                "code": p.returncode}
    if not out:
        return {"outcome": "allowed", "why": "", "code": 0}
    try:
        obj = json.loads(out)
        decision = obj["hookSpecificOutput"]["permissionDecision"]
        reason = obj["hookSpecificOutput"].get("permissionDecisionReason", "")
    except (ValueError, KeyError, TypeError):
        return {"outcome": "allowed", "why": f"JSON이 아닌 출력(일반 텍스트로 취급): {out[:80]}", "code": 0}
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
    a = ap.parse_args()
    hook = [sys.executable, "-B", str(HERE / "guard_bash.py"), *(["--no-ask"] if a.no_ask else [])]
    r = run_hook(hook, event(a.command), a.timeout)
    print(f"{r['outcome']}: {r['why']}" if r["why"] else r["outcome"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
