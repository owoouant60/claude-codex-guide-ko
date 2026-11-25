r"""CLAUDE.md / AGENTS.md 지침 파일 점검기 (가이드 AD-003 실습 자료).

사용법:
    python check_instructions.py --root <프로젝트 폴더>

검사 기준 (2026-11-25 공식 문서 확인):
- Claude Code (https://code.claude.com/docs/en/memory)
  * CLAUDE.md 파일당 200줄 미만 권장 -> 넘으면 WARN
  * @path 가져오기: 상대 경로는 '가져오는 파일' 기준, 최대 4단계(hop)
  * 코드 스팬(`...`)과 코드 블록 안의 @는 가져오기가 아님
  * 따옴표로 감싼 경로는 가져오지 않음, 공백은 '\ '로 이스케이프
  * .claude/rules/*.md 는 frontmatter의 paths 필드만 읽음
  * CLAUDE.md가 있으면 기본 설정에서 AGENTS.md를 읽지 않음 -> @AGENTS.md 가져오기 권장
- Codex (https://learn.chatgpt.com/docs/agent-configuration/agents-md)
  * 지침 파일 결합 크기 기본 한도 32 KiB (project_doc_max_bytes)

'휴리스틱'으로 표시된 항목(모호한 표현 등)은 공식 규칙이 아니라 이 실습의 권장 사항이다.
종료 코드: ERROR가 1개 이상이면 1, 아니면 0.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

CLAUDE_MAX_LINES = 200          # 공식 권장: target under 200 lines per CLAUDE.md file
IMPORT_MAX_DEPTH = 4            # 공식: maximum depth of four hops
CODEX_DEFAULT_MAX_BYTES = 32 * 1024  # 공식: project_doc_max_bytes 기본 32 KiB

SECRET_PATTERNS = [
    (re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}"), "API 키 형태(sk-...)"),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}"), "GitHub 토큰(ghp_)"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}"), "GitHub fine-grained 토큰"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS 액세스 키 ID 형태"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "개인 키"),
    (re.compile(r"(?i)\b(password|passwd|secret)\s*[:=]\s*\S+"), "비밀번호/비밀값 대입문"),
]

# 휴리스틱: 검증하기 어려운 모호한 지시 (공식 문서의 '구체적으로 쓰라'는 권고를 점검용 단어 목록으로 옮긴 것)
VAGUE_WORDS = ["적절히", "알아서", "깔끔하게", "잘 정리", "properly", "as needed", "clean code"]

IMPORT_RE = re.compile(r"(?:(?<=\s)|^)@((?:\\ |[^\s`])+)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


@dataclass
class Finding:
    level: str  # ERROR | WARN | INFO
    file: str
    line: int
    message: str

    def __str__(self) -> str:
        loc = f"{self.file}:{self.line}" if self.line else self.file
        return f"[{self.level}] {loc} {self.message}"


def rel(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.name  # 프로젝트 밖 파일은 이름만 표시 (개인 경로 노출 방지)


def iter_text_lines(text: str):
    """코드 블록 밖의 줄만 (줄번호, 코드 스팬을 지운 내용)으로 돌려준다."""
    in_fence = False
    for no, line in enumerate(text.splitlines(), start=1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        yield no, INLINE_CODE_RE.sub("", line)


def strip_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            keys = {}
            for raw in lines[1:i]:
                m = re.match(r"^([A-Za-z_][\w-]*)\s*:", raw)
                if m:
                    keys[m.group(1)] = raw
            return keys, "\n".join(lines[i + 1:])
    return {}, text  # 닫는 --- 없음


def find_imports(text: str):
    for no, line in iter_text_lines(text):
        for m in IMPORT_RE.finditer(line):
            token = m.group(1)
            yield no, token


def resolve_import(token: str, base_dir: Path) -> Path:
    path = token.replace("\\ ", " ").rstrip(".,;:)!?")
    if path.startswith("~/"):
        return Path.home() / path[2:]
    p = Path(path)
    return p if p.is_absolute() else base_dir / p


def check_imports(file: Path, root: Path, findings: list[Finding], depth: int = 1, seen: set[Path] | None = None):
    seen = seen or set()
    real = file.resolve()
    if real in seen:
        return
    seen.add(real)
    text = file.read_text(encoding="utf-8", errors="replace")
    for no, token in find_imports(text):
        if token[0] in "\"'":
            findings.append(Finding("WARN", rel(file, root), no, f"따옴표로 감싼 경로는 가져오지 않습니다: @{token}"))
            continue
        target = resolve_import(token, file.parent)
        if not target.exists():
            findings.append(Finding("ERROR", rel(file, root), no, f"가져올 파일이 없습니다: @{token}"))
            continue
        if depth >= IMPORT_MAX_DEPTH:
            findings.append(Finding("WARN", rel(file, root), no, f"가져오기 깊이가 {IMPORT_MAX_DEPTH}단계를 넘습니다: @{token}"))
            continue
        if target.is_file() and target.suffix.lower() in {".md", ""}:
            check_imports(target, root, findings, depth + 1, seen)


def check_common(file: Path, root: Path, findings: list[Finding]):
    text = file.read_text(encoding="utf-8", errors="replace")
    for no, line in enumerate(text.splitlines(), start=1):
        for pat, name in SECRET_PATTERNS:
            if pat.search(line):
                findings.append(Finding("ERROR", rel(file, root), no, f"비밀정보로 보이는 값: {name}"))
    for no, line in iter_text_lines(text):
        for w in VAGUE_WORDS:
            if w in line:
                findings.append(Finding("INFO", rel(file, root), no, f"(휴리스틱) 검증하기 어려운 표현 '{w}' - 확인 가능한 문장으로 바꾸세요"))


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
    ap = argparse.ArgumentParser(description="CLAUDE.md / AGENTS.md 점검")
    ap.add_argument("--root", default=".", help="프로젝트 루트 폴더")
    args = ap.parse_args(argv)
    root = Path(args.root)
    findings: list[Finding] = []

    claude_files = [p for p in [root / "CLAUDE.md", root / ".claude" / "CLAUDE.md", root / "CLAUDE.local.md"] if p.is_file()]
    agents_files = [p for p in [root / "AGENTS.md", root / "AGENTS.override.md"] if p.is_file()]
    rule_files = sorted((root / ".claude" / "rules").rglob("*.md")) if (root / ".claude" / "rules").is_dir() else []

    if not claude_files and not agents_files:
        findings.append(Finding("ERROR", rel(root, root) or ".", 0, "CLAUDE.md와 AGENTS.md가 모두 없습니다."))

    for f in claude_files:
        n = len(f.read_text(encoding="utf-8", errors="replace").splitlines())
        level = "WARN" if n >= CLAUDE_MAX_LINES else "INFO"
        findings.append(Finding(level, rel(f, root), 0, f"{n}줄 (권장: {CLAUDE_MAX_LINES}줄 미만)"))
        check_common(f, root, findings)
        check_imports(f, root, findings)

    for f in agents_files:
        size = f.stat().st_size
        level = "WARN" if size > CODEX_DEFAULT_MAX_BYTES else "INFO"
        findings.append(Finding(level, rel(f, root), 0, f"{size:,} bytes (Codex 기본 한도 {CODEX_DEFAULT_MAX_BYTES:,} bytes)"))
        check_common(f, root, findings)
        text = f.read_text(encoding="utf-8", errors="replace")
        for no, token in find_imports(text):
            findings.append(Finding("INFO", rel(f, root), no,
                                    f"@{token}: Claude Code는 AGENTS.md 안의 @가져오기를 펼치지만, Codex 문서에는 이 문법 설명이 없습니다(검증 필요)."))

    if agents_files and claude_files:
        imports_agents = any(
            tok.replace("\\ ", " ") in ("AGENTS.md", "./AGENTS.md")
            for f in claude_files for _, tok in find_imports(f.read_text(encoding="utf-8", errors="replace"))
        )
        if not imports_agents:
            findings.append(Finding("WARN", "CLAUDE.md", 0,
                                    "CLAUDE.md가 있으면 Claude Code 기본 설정은 AGENTS.md를 읽지 않습니다. "
                                    "두 파일을 따로 두는 것이 의도가 아니라면 CLAUDE.md 첫 줄에 @AGENTS.md를 넣으세요."))

    for f in rule_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        keys, _ = strip_frontmatter(text)
        if keys is None:
            findings.append(Finding("INFO", rel(f, root), 0, "frontmatter 없음 - 매 세션 시작 시 항상 로드되는 규칙"))
        else:
            for k in keys:
                if k != "paths":
                    findings.append(Finding("WARN", rel(f, root), 0, f"'{k}' 필드는 Claude Code가 읽지 않습니다(paths만 읽음)"))
            if "paths" not in keys:
                findings.append(Finding("INFO", rel(f, root), 0, "paths 없음 - 항상 로드되는 규칙"))
        check_common(f, root, findings)

    local = root / "CLAUDE.local.md"
    if local.is_file():
        gi = root / ".gitignore"
        if not gi.is_file() or "CLAUDE.local.md" not in gi.read_text(encoding="utf-8", errors="replace"):
            findings.append(Finding("WARN", "CLAUDE.local.md", 0, ".gitignore에 CLAUDE.local.md가 없습니다(개인 지침이 커밋될 수 있음)"))

    for fd in findings:
        print(fd)
    errors = sum(1 for f in findings if f.level == "ERROR")
    warns = sum(1 for f in findings if f.level == "WARN")
    print(f"요약: ERROR {errors} · WARN {warns} · INFO {sum(1 for f in findings if f.level == 'INFO')}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
