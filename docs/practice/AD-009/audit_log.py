r"""PostToolUse 훅: 도구 사용을 감사 기록(JSON Lines)으로 남김 (가이드 AD-009 실습 자료, MIT — docs/practice/LICENSE).

    python audit_log.py      # 표준 입력: 훅 JSON(tool_name, tool_input, cwd …)

기록: <프로젝트>/.claude/audit/tool-log.jsonl 한 줄 = {시각, 이벤트, 도구, 요약}. 프로젝트 폴더는 CLAUDE_PROJECT_DIR
환경 변수, 없으면 입력의 cwd. Bash는 명령의 비밀 모양을 **먼저 가린 뒤** 앞 200자만 남기고(자른 뒤 가리면 경계에 걸린
토큰 앞부분이 남는다), Edit·Write는 파일 경로만 남기고 내용은 남기지 않는다. 가리는 것: 토큰 모양(공개 접두어만 남김),
이름에 KEY·SECRET·TOKEN·PASSWORD·PASS·PWD가 든 대입(따옴표 값 포함), mysql -p비밀번호·--password=…, Bearer 값,
curl -u 사용자:비밀번호(붙여 쓴 -u사용자:… 포함), 이름에 key·token·secret·auth·cookie·session이 든
머리글(-H 'X-Api-Key: …')의 값, URL 안의 비밀번호.
PostToolUse는 이미 실행된 도구를 되돌리지 못하므로, 이 훅은 무엇이 실패해도 종료 코드 0으로 끝내고 이유만 stderr에 쓴다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

TOKENS = re.compile(r"\b((?:ghp|gho|ghu|ghs|ghr)_|github_pat_|AKIA|ASIA|sk-ant-|xox[bpe]-|xapp-|xwfp-|(?:sk|rk)_(?:live|test)_|glpat-|eyJ)"
                    r"[A-Za-z0-9_.-]{12,}")  # envguard: allow (정규식 이름일 뿐 비밀 아님)
ASSIGN = re.compile(r"""(?i)\b([A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD|PASS|PWD)[A-Z0-9_]*)=("[^"]*"|'[^']*'|\S+)""")
RULES = [
    (re.compile(r"(?i)(\b(?:mysql|mysqldump|mysqladmin|mariadb)\b[^|;&]*?\s-p)(\S+)"), r"\1***"),  # mysql -p비밀번호(붙여 씀)
    (re.compile(r"(?i)(--(?:password|passwd|pass|token|api-key|secret)(?:=|\s+))(\S+)"), r"\1***"),
    (re.compile(r"(?i)(\bbearer\s+)[^\s'\"]+"), r"\1***"),
    (re.compile(r"(?i)((?:^|\s)(?:-u|--user)(?:=|\s+)?['\"]?[^\s:'\"]+):[^\s'\"]+"), r"\1:***"),  # curl -u 사용자:비밀번호 · -u사용자:비밀번호
    (re.compile(r"(?i)((?:-H|--header)(?:=|\s+)?(['\"])[\w-]*(?:key|token|secret|auth|cookie|session)[\w-]*\s*:\s*)(?:(?!\2)[^\n])+"),
     r"\1***"),  # 키 머리글(따옴표 안 — 닫는 따옴표까지)
    (re.compile(r"(?i)((?:-H|--header)(?:=|\s+)?[\w-]*(?:key|token|secret|auth|cookie|session)[\w-]*:)[^\s'\"]+"), r"\1***"),  # 따옴표 없음
    (re.compile(r"(?i)(\b[a-z][a-z0-9+.-]*://[^\s:/@]+):[^\s@/]+@"), r"\1:***@"),  # URL 안의 비밀번호
]


def scrub(text: str) -> str:
    text = TOKENS.sub(lambda m: m.group(1) + "…", text)
    text = ASSIGN.sub(lambda m: f"{m.group(1)}=***", text)
    for rx, rep in RULES:
        text = rx.sub(rep, text)
    return text


def summary(event: dict) -> str:
    tool, ti = event.get("tool_name", ""), event.get("tool_input") or {}
    if tool == "Bash":
        return scrub(str(ti.get("command", "")))[:200]  # 먼저 가리고 나서 자름
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return str(ti.get("file_path") or ti.get("notebook_path") or "")  # 경로만 — 내용(new_string·content)은 남기지 않음
    return ""


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read(1024 * 1024).decode("utf-8"))
        project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
        log = project / ".claude" / "audit" / "tool-log.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        line = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "event": event.get("hook_event_name"), "tool": event.get("tool_name"), "summary": summary(event)}
        with log.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    except Exception as e:  # 기록 실패가 작업을 막지 않게(PostToolUse는 되돌릴 수 없음) — 이유만 알림
        sys.stderr.buffer.write(f"audit_log: 기록하지 못함: {type(e).__name__}\n".encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
