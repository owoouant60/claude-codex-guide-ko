"""AD-008 실습 실행기: 단위 테스트 → 예시 스킬 점검 → 새 뼈대 → 두 도구가 읽는 곳 → 두 사본 비교 → JSON → 입력 오류 →
결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
Claude Code·Codex는 부르지 않는다. 가짜 저장소·홈 폴더는 임시 폴더에만 만든다(내 ~/.claude, ~/.agents는 읽지 않음).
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


T = "test_ad008."
MUTANTS = [
    ("name에 대문자·밑줄을 받음", [('NAME_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")', 'NAME_RE = re.compile(r"[A-Za-z0-9_-]+")')], T + "Lint.test_name_rules"),
    ("name 길이를 128자까지", [("        if not (1 <= len(name) <= 64):", "        if not (1 <= len(name) <= 128):")], T + "Lint.test_name_rules"),
    ("name과 폴더 이름을 비교하지 않음", [("        if name != folder.name:", "        if False:")], T + "Lint.test_name_rules"),
    ("description이 없어도 참고로만", [('skill.add("경고", "description-missing"', 'skill.add("참고", "description-missing"')],
     T + "Lint.test_description_and_fields"),
    ("description 한도를 2048자로", [("        if len(desc) > 1024:", "        if len(desc) > 2048:")], T + "Lint.test_description_and_fields"),
    ("목록 길이에 when_to_use를 빼먹음", [('        listing = len(desc) + len(str(m.get("when_to_use", "")))', "        listing = len(desc)")],
     T + "Lint.test_description_and_fields"),
    ("모르는 필드(오타)를 놓침", [("        if k not in CLAUDE_FIELDS:", "        if False:")], T + "Lint.test_description_and_fields"),
    ("Claude Code 전용 필드를 사양 필드로 봄", [("        elif k not in SPEC_FIELDS:", "        elif False:")], T + "Lint.test_description_and_fields"),
    ("metadata 형식을 보지 않음", [("    if meta is not None and (not isinstance(meta, dict) or not all(isinstance(v, str) for v in meta.values())):",
                               "    if False:")], T + "Lint.test_description_and_fields"),
    ("allowed-tools: Bash 를 놓침", [('        if str(t) in ("Bash", "Bash(*)", "PowerShell", "PowerShell(*)"):', '        if str(t) in ("Bash(*)",):')],
     T + "Lint.test_body_references_and_safety"),
    ("본문 500줄 기준을 5000줄로", [("    if len(lines) > 500:", "    if len(lines) > 5000:")], T + "Lint.test_body_references_and_safety"),
    ("드라이브·홈 경로를 절대 경로로 보지 않음", [('or t.startswith("~"):', "and False:")], T + "Lint.test_body_references_and_safety"),
    ("../ 참조를 놓침", [('        if ".." in parts:', "        if False:")], T + "Lint.test_body_references_and_safety"),
    ("없는 참조 파일을 놓침", [("        if not (folder / t).exists():", "        if False:")], T + "Lint.test_body_references_and_safety"),
    ("따옴표 없는 값의 ': '를 받음(검토 M-1)", [('    if ": " in v or v.endswith(":"):', "    if False:")], T + "Frontmatter.test_values_standard_yaml_rejects"),
    ("YAML 예약 문자로 시작하는 값을 받음(검토 M-1)", [("    if v[0] in YAML_INDICATORS and not (", "    if False and not (")],
     T + "Frontmatter.test_values_standard_yaml_rejects"),
    ("탭이 든 줄을 받음(검토 R-1 N1·N9)", [('        if "\\t" in lines[k]:', "        if False:"),
                                     ('        while j < end and (lines[j].startswith(" ") or not lines[j].strip()):',
                                      '        while j < end and (lines[j].startswith((" ", "\\t")) or not lines[j].strip()):')],
     T + "Frontmatter.test_only_listed_forms"),
    ("콜론 뒤 빈칸을 보지 않음(검토 R-1 N6)", [('        if after[:1] not in ("", " "):', "        if False:")], T + "Frontmatter.test_only_listed_forms"),
    ("작은따옴표 값 뒤에 남은 글을 보지 않음(검토 R-1 N7)", [('        _after_quote(rest, lineno, "작은따옴표', '        (rest, lineno, "작은따옴표')], T + "Frontmatter.test_only_listed_forms"),
    ("큰따옴표 값 뒤에 남은 글을 보지 않음(검토 R-1 N8)", [("        _after_quote(rest, lineno, '큰따옴표", "        (rest, lineno, '큰따옴표")], T + "Frontmatter.test_only_listed_forms"),
    ("'- '로 시작하는 값을 받음(검토 R-1 N10)", [('and len(v) > 1 and v[1] != " ")', "and len(v) > 1)")], T + "Frontmatter.test_only_listed_forms"),
    ("블록 줄의 들여쓰기를 보지 않음(검토 R-1 N4)", [("        if ind < first:", "        if False:")], T + "Frontmatter.test_only_listed_forms"),
    ("숫자·날짜로 읽히는 값을 글자로 받음", [("    if YAML_TYPED.match(v):", "    if False:")], T + "Frontmatter.test_only_listed_forms"),
    ("> 블록의 더 들여쓴 줄을 받음", [('        if style.startswith(">") and ind > first:', "        if False:")], T + "Frontmatter.test_only_listed_forms"),
    ("보이지 않는 글자를 받음", [('        if not lines[k].replace("\\t", " ").isprintable():', "        if False:")],
     T + "Frontmatter.test_only_listed_forms"),
    ("한 단계 map의 들여쓰기 차이를 받음", [("    if len({_indent(ln) for _, ln in items}) > 1:", "    if False:")], T + "Frontmatter.test_only_listed_forms"),
    ("여러 줄 명령 블록(```!)을 알리지 않음(검토 L-1)", [('        if not in_block and t.startswith("```!"):', "        if False:")],
     T + "Lint.test_body_references_and_safety"),
    ("!`명령` 을 알리지 않음", [("    cmds = [c.strip() for ln in lines for c in INJECT.findall(ln)]", "    cmds = []")],
     T + "Lint.test_body_references_and_safety"),
    ("부모 폴더의 .claude/skills 를 읽지 않음", [('for s in skill_dirs(d / ".claude" / "skills")]', 'for s in skill_dirs(cwd / ".claude" / "skills")]')],
     T + "Discover.test_where_each_tool_looks"),
    ("시작 폴더 자신의 스킬을 중첩으로 봄", [("        if nested.parent.parent.resolve() != cwd.resolve():", "        if nested.parent.resolve() != cwd.resolve():")],
     T + "Discover.test_where_each_tool_looks"),
    ("Codex 개인 스킬 폴더를 잘못 앎", [('"USER", s, "시작할 때") for s in skill_dirs(home / ".agents" / "skills")]',
                                    '"USER", s, "시작할 때") for s in skill_dirs(home / ".codex" / "skills")]')], T + "Discover.test_where_each_tool_looks"),
    ("Codex 첫 목록 한도를 보지 않음", [("    if budget > CODEX_DEFAULT_BUDGET:", "    if False:")], T + "Discover.test_where_each_tool_looks"),
    ("두 사본의 차이를 놓침", [("            if diff:", "            if False:")], T + "Sync.test_two_copies"),
    ("new가 이미 있는 스킬을 덮어씀", [("    if folder.exists():", "    if False:"),
                                 ('    (folder / "references").mkdir(parents=True)', '    (folder / "references").mkdir(parents=True, exist_ok=True)'),
                                 ('    (folder / "scripts").mkdir()', '    (folder / "scripts").mkdir(exist_ok=True)')], T + "Cli.test_new_and_exit_codes"),
]


def make_tree(base: Path) -> tuple[Path, Path]:
    repo, home = base / "repo", base / "home"
    good, claude = HERE / "samples" / "good" / "release-notes", HERE / "samples" / "claude-only" / "deploy-check"
    shutil.copytree(good, repo / ".claude" / "skills" / "release-notes")
    shutil.copytree(good, repo / ".agents" / "skills" / "release-notes")
    shutil.copytree(claude, repo / ".claude" / "skills" / "deploy-check")
    shutil.copytree(claude, home / ".claude" / "skills" / "deploy-check")
    shutil.copytree(claude, repo / "apps" / "web" / ".claude" / "skills" / "deploy-check")
    return repo, home


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AD-008 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · Claude Code·Codex는 부르지 않음(규칙만 확인)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_ad008"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "10" and " ... skipped" not in text, "단위 테스트 10개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 예시 스킬 세 개 점검")
    args = ["skillcheck.py", "lint", "samples/good/release-notes", "samples/bad/release_notes", "samples/claude-only/deploy-check"]
    code, text = run(args)
    log(f"$ python {' '.join(args)}   (종료 코드 {code})\n{text}")
    expect(code == 1 and "결과: 스킬 3개 · 경고 있는 스킬 1 · 종료 코드 1" in text and "판정: 경고 9건" in text,
           "좋은 예는 경고 0, 나쁜 예는 경고 9, Claude Code 전용 예는 참고만")

    with tempfile.TemporaryDirectory(prefix="ad008-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 3. 새 스킬 뼈대(사양 필드만)")
        code, text = run(["skillcheck.py", "new", "weekly-report", str(base)])
        log(f"$ python skillcheck.py new weekly-report <임시>   (종료 코드 {code})\n{text}")
        code2, text2 = run(["skillcheck.py", "lint", str(base / "weekly-report")])
        log(f"$ python skillcheck.py lint <임시>/weekly-report   (종료 코드 {code2})\n{text2}")
        code3, text3 = run(["skillcheck.py", "new", "weekly-report", str(base)])
        log(f"$ (같은 이름으로 다시)   (종료 코드 {code3}) -> {text3.splitlines()[-1]}")
        expect(code == 0 and code2 == 0 and code3 == 2, "새 뼈대는 경고 없이 통과, 같은 이름은 덮어쓰지 않음")

        log("")
        log("## 4. 두 도구가 스킬을 읽는 곳(가짜 저장소·홈 폴더)")
        repo, home = make_tree(base)
        for cwd in (repo, repo / "apps" / "web"):
            rel = cwd.relative_to(base).as_posix()
            code, text = run(["skillcheck.py", "discover", "--cwd", str(cwd), "--repo-root", str(repo), "--home", str(home)])
            log(f"$ python skillcheck.py discover --cwd <임시>/{rel} --repo-root <임시>/repo --home <임시>/home   (종료 코드 {code})\n{text}")
        expect("개인 쪽이 쓰임" in text and "apps/web/.claude/skills/deploy-check (시작할 때)" in text,
               "apps/web에서 시작하면 그 폴더의 스킬도 시작할 때 읽고, 같은 이름은 개인 쪽")

        log("")
        log("## 5. 두 도구용 사본 비교(.claude/skills 와 .agents/skills)")
        code, text = run(["skillcheck.py", "sync-check", str(repo)])
        log(f"$ python skillcheck.py sync-check <임시>/repo   (종료 코드 {code})\n{text}")
        (repo / ".agents" / "skills" / "release-notes" / "references" / "style.md").write_text("한쪽만 고침\n", encoding="utf-8")
        code2, text2 = run(["skillcheck.py", "sync-check", str(repo)])
        log(f"$ (.agents 쪽 references/style.md만 고친 뒤 다시)   (종료 코드 {code2})\n{text2}")
        expect(code == 1 and "deploy-check: .claude/skills 에만 있음" in text and code2 == 1 and "두 사본이 다름(references/style.md)" in text2,
               "한쪽에만 있는 스킬과 한쪽만 고친 파일을 찾음")

        log("")
        log("## 6. JSON(자동 점검용)")
        code, text = run(["skillcheck.py", "lint", "samples/bad/release_notes", "--json"])
        data = json.loads(text)
        log(f"$ python skillcheck.py lint samples/bad/release_notes --json   (종료 코드 {code}) -> "
            + ", ".join(f["code"] for f in data["skills"][0]["findings"]))
        expect(data["exit_code"] == code == 1 and len(data["skills"][0]["findings"]) == 9, "JSON에 점검 코드 9개")

        log("")
        log("## 7. 입력 오류(종료 코드 2)")
        (base / "nofront").mkdir()
        (base / "nofront" / "SKILL.md").write_text("제목만 있음\n", encoding="utf-8")
        (base / "open").mkdir()
        (base / "open" / "SKILL.md").write_text("---\nname: open\n", encoding="utf-8")
        (base / "use-when").mkdir()
        (base / "use-when" / "SKILL.md").write_text("---\nname: use-when\ndescription: Deploys the app. Use when: the user says deploy\n"
                                                    "disable-model-invocation: true\n---\n본문\n", encoding="utf-8")
        (base / "its").mkdir()
        (base / "its" / "SKILL.md").write_text("---\nname: its\ndescription: 'It's a deploy helper.'\n---\n본문\n", encoding="utf-8")
        checks = [["lint", str(base / "없음")], ["lint", str(base / "nofront")], ["lint", str(base / "open")], ["lint", str(base / "use-when")], ["lint", str(base / "its")],
                  ["discover", "--cwd", str(base), "--repo-root", str(repo)], ["new", "Weekly_Report", str(base)]]
        codes = []
        for c in checks:
            code, text = run(["skillcheck.py", *c])
            codes.append(code)
            log(f"$ python skillcheck.py {' '.join(c)}   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
        expect(codes == [2] * 7, "일곱 가지 모두 종료 코드 2(따옴표 없는 'Use when:'과 작은따옴표 안의 It's는 표준 YAML이 읽지 못해 멈춤 - 검토 M-1·R-1)")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "skillcheck.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_ad008.py", m_dir / "test_ad008.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            mutated = src
            for old_s, new_s in edits:
                assert mutated.count(old_s) == 1, label
                mutated = mutated.replace(old_s, new_s)
            (m_dir / "skillcheck.py").write_text(mutated, encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in
                    (re.sub(r"^KeyError: '([^']*)'", r"KeyError(\1 없음)", x) for x in text.splitlines())  # 비밀 대입처럼 보이지 않게
                    if ln.startswith(("FAILED", "AssertionError", "skillcheck.InputError", "TypeError", "KeyError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["skillcheck.py", "lint", "samples/bad/release_notes"], captured=True)
    log(f"$ (UTF-8 모드 없이) python skillcheck.py lint samples/bad/release_notes   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
    expect(code == 1 and "경고" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AD-008/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
