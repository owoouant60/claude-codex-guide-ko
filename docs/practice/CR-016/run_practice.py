"""CR-016 실습 실행기: 단위 테스트 → 예제 문서 묶음 → 대소문자 함정(Windows) → 전체 감사 → 앵커 규칙 →
코드·참조 링크 → 외부 링크(로컬 서버) → 패치(--diff)와 git apply → 고친 뒤 다시 감사 → 결함 사본 검출 →
출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로와 포트 번호는 가림, 줄끝 LF)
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
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import docaudit  # noqa: E402
import scenario  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []
PORTS: list[int] = []


def mask(s: str) -> str:
    for t in TMP_MARK:
        s = s.replace(t.replace("\\", "\\\\"), "<임시>").replace(t, "<임시>").replace(t.replace("\\", "/"), "<임시>")
    for port in PORTS:
        s = s.replace(f"127.0.0.1:{port}", "127.0.0.1:<포트>")
    return s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out.write(s + "\n")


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


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")


def isolate_git(base: Path) -> None:
    empty = base / "empty.gitconfig"
    empty.write_bytes(b"")
    os.environ.update({"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_AUTHOR_NAME": "실습 작성자", "GIT_AUTHOR_EMAIL": "author@example.invalid",
                       "GIT_COMMITTER_NAME": "실습 작성자", "GIT_COMMITTER_EMAIL": "author@example.invalid"})


def audit(*args: str) -> tuple[int, str]:
    return run([str(HERE / "docaudit.py"), *args])


def counts(text: str) -> tuple[int, int, int]:
    m = re.search(r"오류 (\d+) · 경고 (\d+) · 정보 (\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else (-1, -1, -1)


def edit(path: Path, old: str, new: str) -> None:
    s = path.read_text(encoding="utf-8")
    assert s.count(old) == 1, (path.name, old)
    path.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    gv = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    log(f"# CR-016 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · {gv}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_cr016"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "18", "단위 테스트 18개 통과")

    with tempfile.TemporaryDirectory(prefix="cr016-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        isolate_git(base)
        root = scenario.build(base)
        terms = str(base / "terms.json")

        log("")
        log("## 2. 예제 문서 묶음(일부러 문제를 넣음)")
        for p in sorted(root.rglob("*")):
            if p.is_file():
                log(f"  {p.relative_to(root).as_posix()}  ({p.stat().st_size} 바이트)")
        log(f"  용어 표기 파일 terms.json: {json.dumps(scenario.TERMS, ensure_ascii=False)}")

        log("")
        log("## 3. 대소문자 함정 - Windows에서는 열리는 링크")
        naive = (root / "guide" / "Usage.md").exists()
        real = sorted(os.listdir(root / "guide"))
        git(root, "init", "-q", "-b", "main")
        ic = git(root, "config", "--get", "core.ignoreCase").stdout.strip() or "(설정 없음)"
        log(f"  README.md의 링크: guide/Usage.md · 실제 폴더 내용: {real}")
        log(f"  Path('guide/Usage.md').exists() → {naive}   (이 PC의 NTFS는 대소문자를 가리지 않음)")
        log(f"  git init 직후 core.ignoreCase → {ic}")
        code, text = audit(str(root))
        hit = [ln for ln in text.splitlines() if "case-mismatch" in ln]
        log("$ python docaudit.py docs   (대소문자 줄만)\n" + "\n".join(hit))
        expect(naive and hit and "guide/usage.md" in hit[0],
               "exists()는 True라 순진한 검사는 통과시키지만, docaudit는 실제 이름과 비교해 case-mismatch로 잡음")

        log("")
        log("## 4. 전체 감사(용어 표기 포함, 외부 링크는 요청하지 않음)")
        code, text = audit(str(root), "--terms", terms)
        log(f"$ python docaudit.py docs --terms terms.json   (종료 코드 {code})\n{text}")
        rules = re.findall(r"  (?:오류|경고|정보)  ([a-z-]+)  ", text)
        expect(code == 1 and counts(text) == (7, 9, 1), "오류 7·경고 9·정보 1, 오류가 있으므로 종료 코드 1")
        expect(set(rules) == {"case-mismatch", "backslash-path", "anchor-case", "local-absolute-path", "outside-root",
                              "term-variant", "undefined-reference", "image-no-alt", "missing-file", "duplicate-definition",
                              "unused-definition", "missing-anchor", "unclosed-fence", "orphan"},
               "넣어 둔 문제 14종을 모두 찾음")

        log("")
        log("## 5. 제목 → 앵커(GitHub 규칙)")
        for doc in ("README.md", "guide/설치.md", "guide/faq.md"):
            d, _ = docaudit.read_doc(root / doc, root)
            log(f"  {doc}: " + ", ".join(f"#{a}" for a in d.anchors))
        d, _ = docaudit.read_doc(root / "guide/설치.md", root)
        expect(list(d.anchors) == ["설치", "설치-방법", "설치-방법-1", "python-311-설치-windows"]
               and "설정-바꾸기" in docaudit.read_doc(root / "guide/faq.md", root)[0].anchors,
               "같은 제목은 -1, 문장부호(.+()) 제거, 한글 유지, 밑줄 제목(setext)도 앵커가 됨")

        log("")
        log("## 6. 코드 안의 링크와 참조 링크")
        d, _ = docaudit.read_doc(root / "guide/usage.md", root)
        dests = [(lk.kind, lk.dest) for lk in d.links]
        log("  guide/usage.md에서 찾은 링크: " + ", ".join(f"{k}:{v}" for k, v in dests))
        expect(not any(v in ("missing.md", "nope.md", "nope2.md") for _, v in dests),
               "코드 블록·코드 스팬(백틱 두 겹 포함) 안의 [..](..)는 링크로 세지 않음")
        expect(("ref", "setup guide") in dests and d.defs["설치"].dest == "./설치.md" and "없는파일.md" not in text,
               "[SETUP  GUIDE]는 대소문자·공백을 접어 [setup guide]와 맞고, 같은 이름의 정의는 먼저 나온 것이 쓰임(뒤의 없는 파일은 검사하지 않음)")
        extra = base / "extra"
        (extra / "guide").mkdir(parents=True)
        (extra / "guide" / "설치 안내.md").write_text("# 설치 안내\n", encoding="utf-8")
        (extra / unicodedata.normalize("NFD", "메모.md")).write_text("# 메모\n", encoding="utf-8")
        (extra / "README.md").write_text(
            "# 처음\n\n## 설치 &amp; 실행\n\n> ## 인용 속 제목\n\n- ## 목록 속 제목\n\n"
            "[엔티티](#설치--실행) · [인용](#인용-속-제목) · [목록](#목록-속-제목) · [공백](guide/설치 안내.md) · [메모](메모.md)\n",
            encoding="utf-8", newline="\n")
        code, text = audit(str(extra), "--diff", str(base / "extra.patch"))
        log(f"$ python docaudit.py extra --diff extra.patch   (엔티티·인용·목록 속 제목, 공백 든 주소, NFD로 저장한 이름, 종료 코드 {code})\n{text}")
        log((base / "extra.patch").read_text(encoding="utf-8").rstrip())
        rules = re.findall(r"  (?:오류|경고|정보)  ([a-z-]+)  ", text)
        expect(rules == ["space-in-destination", "missing-file", "orphan", "orphan"] and "정규화(NFC·NFD)만 다름" in text
               and "+[엔티티](#설치--실행) · [인용](#인용-속-제목) · [목록](#목록-속-제목) · [공백](<guide/설치 안내.md>)" in
               (base / "extra.patch").read_text(encoding="utf-8"),
               "&amp; 제목·인용·목록 속 제목의 앵커는 맞다고 보고, 공백 든 주소는 경고와 <…> 패치, NFD 이름은 정규화 차이로 알림"
               "(두 링크가 지금은 링크가 아니라 두 문서는 고아로 보임)")

        log("")
        log("## 7. 외부 링크 - 127.0.0.1의 시험용 서버로만")
        with scenario.Site(slow_seconds=2.0) as site:
            PORTS.append(site.port)
            ext = base / "ext"
            ext.mkdir()
            (ext / "README.md").write_text(scenario.links_doc(site), encoding="utf-8", newline="\n")
            code0, text0 = audit(str(ext))
            log(f"$ python docaudit.py ext   (기본: 요청하지 않음, 종료 코드 {code0})\n{text0}")
            n_before = len(site.log)
            code, text = audit(str(ext), "--external", "--timeout", "1", "--delay", "0.3")
            log(f"$ python docaudit.py ext --external --timeout 1 --delay 0.3   (종료 코드 {code})\n{text}")
            reqs = list(site.log)
        log("  시험 서버가 받은 요청(순서대로): " + ", ".join(f"{m} {p}" for _, m, p, _ in reqs))
        gaps = [b[0] - a[0] for a, b in zip(reqs, reqs[1:])]
        log(f"  같은 호스트 요청 간격: 최소 {min(gaps):.2f}초 · User-Agent: {sorted({u for *_, u in reqs})}")
        expect(code0 == 0 and n_before == 0 and "외부 11개는 확인하지 않음" in text0, "--external이 없으면 네트워크 요청 0건")
        expect(code == 1 and counts(text) == (2, 5, 1), "404는 오류(두 곳), 301·308은 영구 이동 경고, 302는 정보, 403·429·시간 초과는 '확인 못 함' 경고")
        expect([m for _, m, p, _ in reqs if p == "/nohead"] == ["HEAD", "GET"] and sum(p == "/gone" for _, _, p, _ in reqs) == 1,
               "HEAD에 405면 GET으로 다시 묻고, 같은 주소는 한 번만 요청")
        expect(min(gaps) >= 0.25, "같은 호스트에는 --delay(0.3초) 간격을 둠")
        with scenario.Site() as site:
            PORTS.append(site.port)
            ext2 = base / "ext2"
            ext2.mkdir()
            (ext2 / "README.md").write_text(f"[a]({site.url('/limited')}) · [b]({site.url('/ok')}) · [c]({site.url('/gone')})\n",
                                            encoding="utf-8", newline="\n")
            code, text = audit(str(ext2), "--external", "--delay", "0.3", "--max-retry-wait", "5")
            log(f"$ python docaudit.py ext2 --external --max-retry-wait 5   (첫 주소가 429·Retry-After 120, 종료 코드 {code})\n{text}")
            asked = [f"{m} {p}" for _, m, p, _ in site.log]
        log(f"  시험 서버가 받은 요청: {', '.join(asked)}")
        expect(asked == ["HEAD /limited"] and text.count("external-unchecked") == 3,
               "429를 받은 호스트의 남은 주소는 Retry-After(120초)가 --max-retry-wait(5초)를 넘어 묻지 않고 '확인 못 함'으로")

        log("")
        log("## 8. 확실한 고침만 패치로 - git apply로 적용")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "문서 묶음")
        patch = base / "fix.patch"
        code, text = audit(str(root), "--terms", terms, "--diff", str(patch))
        changed = git(root, "status", "--porcelain").stdout.strip()
        log(f"$ python docaudit.py docs --terms terms.json --diff fix.patch   (종료 코드 {code}, 마지막 두 줄)\n"
            + "\n".join(text.splitlines()[-2:]))
        log(f"  감사 직후 git status --porcelain: {changed or '(변경 없음)'}")
        log("$ type fix.patch\n" + patch.read_text(encoding="utf-8").rstrip())
        chk = git(root, "apply", "--check", str(patch))
        app = git(root, "apply", str(patch))
        stat = git(root, "diff", "--stat").stdout.rstrip()
        log(f"$ git apply --check fix.patch → 종료 코드 {chk.returncode} · git apply fix.patch → 종료 코드 {app.returncode}\n{stat}")
        code2, text2 = audit(str(root), "--terms", terms)
        log(f"$ python docaudit.py docs --terms terms.json   (적용 뒤, 마지막 줄)\n{text2.splitlines()[-1]}")
        expect(not changed and chk.returncode == 0 and app.returncode == 0 and counts(text2) == (5, 8, 1),
               "감사는 문서를 고치지 않고, 패치 3곳(대소문자·역슬래시·앵커 대소문자)을 git apply로 적용하면 오류 2·경고 1이 줄어듦")

        log("")
        log("## 9. 나머지를 사람이 고친 뒤 다시 감사")
        edit(root / "notes/unclosed.md", "```\n[펜스가", "````\n[펜스가")
        code, text = audit(str(root), "--terms", terms)
        newly = [ln for ln in text.splitlines() if ln.startswith("notes/unclosed.md")]
        log("(1) notes/unclosed.md의 펜스를 네 개로 닫음 → 숨어 있던 링크가 드러남\n" + "\n".join(newly))
        expect(any("missing-file" in ln and "없음.md" in ln for ln in newly), "펜스를 닫자 그동안 코드로 보이던 깨진 링크가 새로 잡힘")
        edit(root / "notes/unclosed.md", "(없음.md)", "(../README.md)")
        edit(root / "README.md", "[내 메모](file:///C:/work/notes.md) · [바깥 문서](../../outside.md)", "[고아였던 문서](orphan.md)")
        edit(root / "README.md", "Github 표기는 틀린 예입니다.", "표기는 GitHub로 통일합니다.")
        edit(root / "guide/설치.md", " · [세 번째](#설치-방법-2)", "")
        edit(root / "guide/설치.md", "[없는 절](usage.md#설정)", "[예제 절](usage.md#예제-실행)")
        edit(root / "guide/usage.md", " · [없는 참조][없음]", "")
        edit(root / "guide/usage.md", "![](../img/logo.png)", "![로고 그림](../img/logo.png)")
        edit(root / "guide/usage.md", '<img src="../img/banner.png">\n', "")
        edit(root / "guide/usage.md", "claude code로", "Claude Code로")
        edit(root / "guide/usage.md", "[설치]: ./없는파일.md\n[안 쓰는 정의]: ./설치.md\n", "")
        code, text = audit(str(root), "--terms", terms, "--strict")
        log(f"(2) 남은 문제(패치 뒤 오류 5·경고 8·정보 1, 새로 드러난 1건)를 고친 뒤\n$ python docaudit.py docs --terms terms.json --strict   (종료 코드 {code})\n{text}")
        expect(code == 0 and counts(text) == (0, 0, 0), "--strict(경고도 실패)로 종료 코드 0, 오류·경고·정보 0")

        log("")
        log("## 10. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("앵커에서 문장부호를 지우지 않음",
             '    s = "".join(ch for ch in s if ch in "-_ " or unicodedata.category(ch)[0] in "LNM")', "    s = s",
             "test_cr016.Slug.test_github_rules"),
            ("같은 제목에 번호를 붙이지 않음", "        while result in occ:", "        while False:",
             "test_cr016.Slug.test_duplicates_get_numbers"),
            ("펜스 코드 블록을 가리지 않음", "                blank_out(chars, offs[i], offs[j] + len(lines[j]))", "                pass",
             "test_cr016.Masking.test_fences_spans_and_unclosed"),
            ("짧은 펜스로도 닫힘", "{{{len(fence)},}}", "{{3,}}", "test_cr016.Masking.test_fences_spans_and_unclosed"),
            ("코드 스팬을 가리지 않음", "    masked = mask_code_spans(block)", "    masked = block",
             "test_cr016.Files.test_orphan_terms_and_alt"),
            ("참조 이름의 대소문자를 가림", '    return re.sub(r"[ \\t\\r\\n]+", " ", label.strip()).casefold()',
             '    return re.sub(r"[ \\t\\r\\n]+", " ", label.strip())', "test_cr016.Links.test_references"),
            ("나중 정의가 먼저 정의를 덮어씀", "        if key in defs:\n", "        if False:\n", "test_cr016.Links.test_references"),
            ("대소문자를 exists()로 확인", "            if x in entries:", "            if (cur / x).exists():",
             "test_cr016.Files.test_case_backslash_absolute_outside_percent"),
            ("퍼센트 인코딩을 풀지 않음", '        p = urllib.parse.unquote(ESCAPE.sub(r"\\1", path_part)).replace("\\\\", "/")',
             '        p = ESCAPE.sub(r"\\1", path_part).replace("\\\\", "/")', "test_cr016.Files.test_case_backslash_absolute_outside_percent"),
            ("HEAD 405에서 GET으로 다시 묻지 않음", '                if method == "HEAD" and e.code in (405, 501):', "                if False:",
             "test_cr016.External.test_statuses_with_local_server"),
            ("리디렉션을 따라감", "        self.opener = urllib.request.build_opener(NoRedirect())",
             "        self.opener = urllib.request.build_opener()", "test_cr016.External.test_statuses_with_local_server"),
            ("429를 깨진 링크로 봄", "            elif code == 429 or code in (401, 403) or (code or 0) >= 500:",
             "            elif code in (401, 403) or (code or 0) >= 500:", "test_cr016.External.test_statuses_with_local_server"),
            ("빈 대체 텍스트를 넘어감", '            elif lk.kind != "html-img" and not (lk.alt or "").strip():', "            elif False:",
             "test_cr016.Files.test_orphan_terms_and_alt"),
            ("제목의 HTML 엔티티를 풀지 않음", "    s = html.unescape(strip_markup(heading)).strip().lower()  # &amp; 같은 엔티티는 글자로 푼 뒤 판단(CommonMark)",
             "    s = strip_markup(heading).strip().lower()", "test_cr016.Slug.test_github_rules"),
            ("인용·목록 안의 제목을 보지 않음", "        while CONTAINER.match(inner):  # 인용(>)·목록 표시를 벗기고 그 안의 제목도 봄",
             "        while False:", "test_cr016.Slug.test_headings_in_quotes_and_lists"),
            ("공백 든 주소를 알리지 않음", '            if sp and re.search(r"\\S\\s", sp.group(1).strip()):  # 공백이 든 주소(뾰족 괄호 없음) — CommonMark상 링크가 아님',
             "            if False:", "test_cr016.Links.test_space_in_destination"),
            ("429 뒤에도 같은 호스트를 계속 요청",
             "                if e.code == 429 or (e.code == 503 and secs is not None):  # 그 호스트는 Retry-After 동안 묻지 않음(없으면 이번 실행 내내)",
             "                if False:", "test_cr016.External.test_backoff_after_429_and_exclude_host"),
            ("기본으로 외부 링크를 요청함", "            if not self.external:\n                continue\n", "",
             "test_cr016.External.test_no_network_by_default"),
        ]
        src = (HERE / "docaudit.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_cr016.py", "scenario.py"):
                shutil.copy(HERE / name, m_dir / name)
            assert src.count(old) == 1, label
            (m_dir / "docaudit.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 11. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        root2 = scenario.build(base / "again")
        code, text = run([str(HERE / "docaudit.py"), str(root2), "--terms", str(base / "again" / "terms.json")], captured=True)
        log(f"$ (UTF-8 모드 없이) python docaudit.py docs --terms terms.json   (종료 코드 {code}, {locale.getencoding()}로 읽은 마지막 줄)\n"
            f"{text.splitlines()[-1]}")
        expect(code == 1 and counts(text) == (7, 9, 1) and "\ufffd" not in text, "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 같은 결과")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/CR-016/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
