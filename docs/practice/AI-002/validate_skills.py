"""프롬프트 템플릿(스킬) 라이브러리 검증기 (가이드 AI-002 실습 자료).

사용법:
    python validate_skills.py skills            # skills/<이름>/SKILL.md 전부 검사
    python validate_skills.py skills --strict   # WARN도 실패로 처리

검사 기준 (2026-11-25 확인):
- Agent Skills 명세 (https://agentskills.io/specification)  -> ERROR
  * SKILL.md는 YAML frontmatter + Markdown 본문
  * name: 필수, 1~64자, 소문자·숫자·하이픈만, 하이픈으로 시작·끝 금지, 연속 하이픈(--) 금지, 상위 폴더 이름과 같아야 함
  * description: 필수, 1~1024자
- Claude Code 문서 (https://code.claude.com/docs/en/skills)  -> INFO/WARN
  * frontmatter는 파일 첫 줄의 --- 에서 시작해야 읽힌다
  * description + when_to_use 는 목록에서 1,536자에서 잘린다
- 이 라이브러리의 작성 규칙(휴리스틱)                           -> WARN
  * 본문에 '배경·목표·제약·출력 형식·검증' 다섯 절(## 제목)이 모두 있어야 함
  * 명세에 없는 frontmatter 필드는 다른 도구에서 무시될 수 있음
종료 코드: ERROR가 있으면 1 (--strict 이면 WARN도 1), 아니면 0.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
REQUIRED_SECTIONS = ["배경", "목표", "제약", "출력 형식", "검증"]
CLAUDE_LISTING_CAP = 1536


@dataclass
class Finding:
    level: str
    skill: str
    message: str

    def __str__(self) -> str:
        return f"[{self.level}] {self.skill}: {self.message}"


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    """단순 YAML 파서: 'key: value' 한 줄 값과 따옴표 문자열만 지원(이 라이브러리 형식)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        return None, text
    fields: dict[str, str] = {}
    current = None
    for raw in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", raw)
        if m:
            current = m.group(1)
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            fields[current] = v
        elif current and raw.startswith((" ", "\t")):
            fields[current] = (fields[current] + " " + raw.strip()).strip()  # 들여쓴 이어지는 줄
    return fields, "\n".join(lines[end + 1:])


def check_skill(skill_md: Path) -> list[Finding]:
    folder = skill_md.parent.name
    out: list[Finding] = []
    text = skill_md.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    if fm is None:
        return [Finding("ERROR", folder, "frontmatter가 없거나 첫 줄이 '---'가 아닙니다(Claude Code는 첫 줄의 ---만 frontmatter로 읽음).")]

    name = fm.get("name", "")
    if not name:
        out.append(Finding("ERROR", folder, "name이 없습니다(명세상 필수)."))
    else:
        if not (1 <= len(name) <= 64):
            out.append(Finding("ERROR", folder, f"name 길이 {len(name)}자(1~64자)."))
        if not NAME_RE.match(name):
            out.append(Finding("ERROR", folder, f"name '{name}': 소문자·숫자·하이픈만, 하이픈으로 시작·끝·연속 금지."))
        if name != folder:
            out.append(Finding("ERROR", folder, f"name '{name}'이 폴더 이름 '{folder}'과 다릅니다."))

    desc = fm.get("description", "")
    if not desc:
        out.append(Finding("ERROR", folder, "description이 없습니다(명세상 필수)."))
    elif len(desc) > 1024:
        out.append(Finding("ERROR", folder, f"description {len(desc)}자(최대 1024자)."))
    listing = len(desc) + len(fm.get("when_to_use", ""))
    if listing > CLAUDE_LISTING_CAP:
        out.append(Finding("INFO", folder, f"description+when_to_use {listing}자 - Claude Code 목록에서 {CLAUDE_LISTING_CAP}자로 잘림."))

    for k in fm:
        if k not in SPEC_FIELDS:
            out.append(Finding("WARN", folder, f"'{k}'는 Agent Skills 명세 필드가 아닙니다(도구별 확장 - 다른 도구에서는 무시될 수 있음)."))

    headings = {m.group(1).strip() for m in re.finditer(r"^##\s+(.+)$", body, flags=re.M)}
    missing = [s for s in REQUIRED_SECTIONS if s not in headings]
    if missing:
        out.append(Finding("WARN", folder, f"(라이브러리 규칙) 빠진 절: {', '.join(missing)}"))
    if not out:
        out.append(Finding("OK", folder, f"name·description({len(desc)}자)·다섯 절 확인"))
    return out


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="스킬 라이브러리 검증")
    ap.add_argument("root", type=Path, help="skills 폴더 (안에 <이름>/SKILL.md)")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    files = sorted(a.root.glob("*/SKILL.md"))
    if not files:
        print(f"[ERROR] {a.root}: SKILL.md가 없습니다.")
        return 1
    findings = [f for p in files for f in check_skill(p)]
    for f in findings:
        print(f)
    errors = sum(f.level == "ERROR" for f in findings)
    warns = sum(f.level == "WARN" for f in findings)
    print(f"요약: 스킬 {len(files)}개 · ERROR {errors} · WARN {warns}")
    return 1 if errors or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
