"""CR-011 실습 실행기: 단위 테스트 → 한→영 초안·고친 번역 → 영→한 초안·고친 번역 → JSON 요약 → 입력 오류 →
결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
예시 문서(samples/)는 모두 이 가이드가 만든 것이고, 번역 '초안'의 결함은 일부러 넣은 것이다.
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
TERMS = ["--terms", "samples/terms.csv"]
KO_EN = ["samples/guide.ko.md", "--from", "ko", "--to", "en", *TERMS]
EN_KO = ["--from", "en", "--to", "ko", *TERMS]


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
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


MUTANTS = [
    ("# 뒤에 빈칸이 없어도 제목으로 봄", 'ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \\t]+(.*?))?[ \\t]*#*[ \\t]*$")',
     'ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \\t]*(.*?))?[ \\t]*#*[ \\t]*$")', "test_cr011.Parse.test_blocks"),
    ("더 짧은 펜스로도 코드 블록을 닫음", 'r"{" + str(n) + r",})', 'r"{3,})', "test_cr011.Parse.test_blocks"),
    ("머리글·구분 행 칸 수가 달라도 표로 봄", "            if len(head) == len(cells(lines[i + 1])):  # 머리글 행과 구분 행의 칸 수가 같아야 표(GFM)",
     "            if True:", "test_cr011.Parse.test_blocks"),
    ("머리말(front matter)을 본문으로 봄", '    if lines and lines[0].strip() == "---":  # 머리말(front matter)은 건너뜀', "    if False:",
     "test_cr011.Parse.test_blocks"),
    ("인라인 코드의 같은 길이 백틱 규칙을 모름", 'CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\\1(?!`)", re.S)',
     'CODE_SPAN = re.compile(r"(`)([^`]*)`", re.S)', "test_cr011.Inline.test_spans_links_placeholders_numbers"),
    ("문서 안 #앵커를 링크 주소로 비교함", '            out["anchor" if dest.startswith("#") else "link"][dest] += 1',
     '            out["link"][dest] += 1', "test_cr011.Inline.test_spans_links_placeholders_numbers"),
    ("작은따옴표·괄호 제목의 링크를 모름", r'''r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)")''', r'''r"(?:\s+(?:\"[^\"]*\"))?\s*\)")''',
     "test_cr011.Inline.test_link_forms"),
    ("자동 링크 <…>를 보지 않음", "        for m in AUTOLINK.finditer(rest):", "        for m in []:", "test_cr011.Inline.test_link_forms"),
    ("본문의 맨 URL을 보지 않음", "        for u in bare_urls(rest):", "        for u in []:", "test_cr011.Inline.test_link_forms"),
    ("목록 안 들여쓴 펜스를 모름", "        limit = 3 + (list_indent or 0)", "        limit = 3", "test_cr011.Parse.test_list_fence"),
    ("{{ }}도 자리표시자로 봄", 'PLACEHOLDER = re.compile(r"(?<!\\{)\\{(?:[A-Za-z_]\\w*|\\d+)?(?:![rsa])?(?::[^{}]*)?\\}(?!\\})"',
     'PLACEHOLDER = re.compile(r"\\{(?:[A-Za-z_]\\w*|\\d+|[^{}]*)?(?:![rsa])?(?::[^{}]*)?\\}"',
     "test_cr011.Inline.test_spans_links_placeholders_numbers"),
    ("'100% done'의 '% d'를 자리표시자로 봄", '|%[-#0+]?\\d*(?:\\.\\d+)?[sdif](?![A-Za-z])")', '|%[-#0 +]*\\d*(?:\\.\\d+)?[sdif]")',
     "test_cr011.Inline.test_spans_links_placeholders_numbers"),
    ("한글이 붙은 숫자(10,000줄)를 세지 못함",
     'NUMBER = re.compile(r"(?<![A-Za-z0-9_.])\\d{1,3}(?:,\\d{3})+(?:\\.\\d+)?(?![A-Za-z0-9_])|(?<![A-Za-z0-9_.,])\\d+(?:\\.\\d+)?(?![A-Za-z0-9_])")',
     'NUMBER = re.compile(r"(?<![\\w.])\\d{1,3}(?:,\\d{3})+(?:\\.\\d+)?(?![\\w])|(?<![\\w.,])\\d+(?:\\.\\d+)?(?![\\w])")',
     "test_cr011.Inline.test_spans_links_placeholders_numbers"),
    ("제목 수준을 보지 않고 수만 봄", "    if [b.level for b in sh] != [b.level for b in th]:", "    if len(sh) != len(th):",
     "test_cr011.Structure.test_headings_tables_code"),
    ("코드 블록 내용을 비교하지 않음", "        if a.text == b.text and a.info == b.info:\n            continue", "        if True:\n            continue",
     "test_cr011.Structure.test_headings_tables_code"),
    ("주석 줄만 다른 코드도 오류로 봄", "        if strip_comments(a.text, a.info) == strip_comments(b.text, b.info) and a.info == b.info:",
     "        if False:", "test_cr011.Structure.test_headings_tables_code"),
    ("모르는 언어도 #를 주석으로 봄", "    return None  # 모르는 언어·언어 없음: 주석으로 낮추지 않음", '    return "#"',
     "test_cr011.Structure.test_comment_languages"),
    ("셔뱅·#include 같은 코드 줄도 주석으로 봄", "if not ln.lstrip().startswith(prefix) or CODE_LIKE.match(ln))",
     "if not ln.lstrip().startswith(prefix))", "test_cr011.Structure.test_comment_languages"),
    ("//를 쓰는 언어도 #로 봄", '    if lang in SLASH_LANGS:\n        return "//"', '    if lang in SLASH_LANGS:\n        return "#"',
     "test_cr011.Structure.test_comment_languages"),
    ("표 모양을 비교하지 않음", "    if [b.shape for b in st] != [b.shape for b in tt]:", "    if False:",
     "test_cr011.Structure.test_headings_tables_code"),
    ("자리표시자가 바뀌어도 주의로만 봄", '("ph", ERROR, "자리표시자")', '("ph", WARN, "자리표시자")', "test_cr011.Structure.test_inline_compare"),
    ("영어 번역에 남은 한글을 보지 않음", '        if tgt_lang == "en" and HANGUL.search(text):', "        if False:",
     "test_cr011.Korean.test_pair_and_untranslated"),
    ("한국어 번역에 남은 원문 줄을 보지 않음",
     '        elif tgt_lang == "ko" and s.strip() in src_lines and len(re.findall(r"[A-Za-z]+", text)) >= 3:', "        elif False:",
     "test_cr011.Korean.test_pair_and_untranslated"),
    ("쓰지 말 말을 보지 않음", "        for bad in t.avoid:", "        for bad in []:", "test_cr011.Terms.test_term_dnt_avoid_case"),
    ("영어 용어를 대소문자 구별해 찾음",
     '        return list(re.finditer(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", s, re.IGNORECASE))',
     '        return list(re.finditer(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", s))',
     "test_cr011.Terms.test_term_dnt_avoid_case"),
    ("번역하지 않는 이름의 수를 보지 않음", '        elif t.rule == "dnt" and n_src and len(hits) != n_src:', "        elif False:",
     "test_cr011.Terms.test_term_dnt_avoid_case"),
    ("받침 번호를 28이 아닌 수로 나눔", "        return code % 28", "        return code % 27", "test_cr011.Korean.test_final_index"),
    ("ㄹ 받침 뒤의 '로'를 틀렸다고 봄", "    return t in (0, 8)  # 로: 받침 없음 또는 ㄹ 받침", "    return t == 0", "test_cr011.Korean.test_josa"),
    ("ㄹ 받침 뒤의 '으로'를 맞다고 봄", "        return t not in (0, 8)", "        return t != 0", "test_cr011.Korean.test_josa"),
    ("제목의 첫 등장에도 병기를 요구함",
     '    tbody = "\\n".join(plain(s) for ln, s in tgt.prose if ln not in tgt.heading_lines)  # 병기는 본문에서 처음 나올 때(제목 빼고)',
     "    tbody = ttext", "test_cr011.Cli.test_samples_exit_codes_and_input_errors"),
    ("병기를 보지 않음", '            if not re.match(r"\\s*\\(\\s*" + re.escape(t.en) + r"\\s*\\)", tail, re.IGNORECASE):', "            if False:",
     "test_cr011.Korean.test_pair_and_untranslated"),
    ("UTF-8이 아닌 파일을 깨진 채 읽음", '        text = raw.decode("utf-8-sig").replace("\\r\\n", "\\n")',
     '        text = raw.decode("utf-8-sig", "replace").replace("\\r\\n", "\\n")', "test_cr011.Cli.test_samples_exit_codes_and_input_errors"),
    ("조합형(NFD) 한글을 완성형으로 맞추지 않음", '    return unicodedata.normalize("NFC", text)  # 조합형(NFD) 한글도 완성형으로 맞춤(정규 동등)',
     "    return text", "test_cr011.Cli.test_nfd_text"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# CR-011 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 예시 문서는 samples/의 만든 글만 읽음")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_cr011"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "13" and " ... skipped" not in text, "단위 테스트 13개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 한→영 번역 초안 점검(결함을 일부러 넣은 초안)")
    code, text = run(["l10ncheck.py", "samples/guide.ko.md", "samples/guide.en.draft.md", *KO_EN[1:]])
    log(f"$ python l10ncheck.py samples/guide.ko.md samples/guide.en.draft.md --from ko --to en --terms samples/terms.csv   (종료 코드 {code})\n{text}")
    expect(code == 1 and "결과: 오류 10 · 주의 5 · 참고 3" in text and "쓰지 말 말 'authority mode'" in text
           and "수준이 3번째 제목부터 다름" in text and "'{number}' 원문 0번 → 번역 1번" in text and "3×3 → 2×3" in text
           and "2번째 코드 블록의 내용이 바뀜(주석 줄 빼고)" in text and "capture_output=True, text=True)'" in text
           and "1번째 코드 블록은 주석 줄만 다름" in text,
           "오류 10(구조·코드·링크·자리표시자·쓰지 말 말)·주의 5·참고 3으로 종료 코드 1")

    log("")
    log("## 3. 한→영 고친 번역")
    code, text = run(["l10ncheck.py", "samples/guide.ko.md", "samples/guide.en.md", *KO_EN[1:]])
    log(f"$ python l10ncheck.py samples/guide.ko.md samples/guide.en.md (같은 옵션)   (종료 코드 {code})\n{text}")
    expect(code == 0 and "결과: 오류 0 · 주의 0 · 참고 3" in text, "오류·주의 0(주석 번역 2곳과 앵커는 참고)으로 종료 코드 0")

    log("")
    log("## 4. 영→한 번역 초안과 고친 번역(조사·병기·이름)")
    code, text = run(["l10ncheck.py", "samples/notes.en.md", "samples/notes.ko.draft.md", *EN_KO])
    log(f"$ python l10ncheck.py samples/notes.en.md samples/notes.ko.draft.md --from en --to ko --terms samples/terms.csv   (종료 코드 {code})\n{text}")
    expect(code == 1 and "'작업 폴더을' - 받침에 맞으면 '작업 폴더를'" in text and "'설정 파일를' - 받침에 맞으면 '설정 파일을'" in text
           and "쓰지 말 말 '클로드 코드'" in text and text.count("[주의] 병기") == 2 and "[주의] 번역 안 됨" in text,
           "조사 2·병기 2·번역 안 된 줄 1과 쓰지 말 말 1로 종료 코드 1")
    code, text = run(["l10ncheck.py", "samples/notes.en.md", "samples/notes.ko.md", *EN_KO])
    log(f"$ python l10ncheck.py samples/notes.en.md samples/notes.ko.md (같은 옵션)   (종료 코드 {code})\n{text}")
    expect(code == 0 and "(알릴 것 없음)" in text, "제목의 '샌드박스'는 병기 없이도 괜찮고, 본문의 첫 등장에 병기가 있어 알릴 것 없음")

    log("")
    log("## 5. 초안 점검의 JSON(자동 점검용) 요약")
    code, text = run(["l10ncheck.py", "samples/guide.ko.md", "samples/guide.en.draft.md", *KO_EN[1:], "--json"])
    data = json.loads(text)
    by: dict[str, int] = {}
    for f in data["findings"]:
        by[f"{f['level']}/{f['kind']}"] = by.get(f"{f['level']}/{f['kind']}", 0) + 1
    log(f"$ … --json   (종료 코드 {code}) -> 원문 {data['source']} | 번역 {data['target']}")
    log("  " + " · ".join(f"{k} {v}" for k, v in sorted(by.items())) + f" · exit_code {data['exit_code']}")
    expect(data["exit_code"] == code == 1 and len(data["findings"]) == 18, "알림 18개, JSON의 exit_code와 실제 종료 코드가 같음")

    with tempfile.TemporaryDirectory(prefix="cr011-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 6. 입력 오류 - 비교하기 전에 멈추는가")
        (base / "cp949.md").write_bytes("# 제목\n\n한글 문서\n".encode("cp949"))
        (base / "no-rule.csv").write_text("ko,en\n권한,permission\n", encoding="utf-8")
        (base / "bad-rule.csv").write_text("ko,en,rule\n권한,permission,word\n", encoding="utf-8")
        cases = [("cp949로 저장한 번역", ["samples/notes.en.md", str(base / "cp949.md"), "--from", "en", "--to", "ko"], "UTF-8로 읽지 못함"),
                 ("없는 파일", ["samples/notes.en.md", str(base / "none.md"), "--from", "en", "--to", "ko"], "읽지 못함"),
                 ("용어집 머리글에 rule 없음", ["samples/notes.en.md", "samples/notes.ko.md", "--from", "en", "--to", "ko", "--terms",
                                         str(base / "no-rule.csv")], "머리글에 ko,en,rule"),
                 ("용어집 rule 값 틀림", ["samples/notes.en.md", "samples/notes.ko.md", "--from", "en", "--to", "ko", "--terms",
                                      str(base / "bad-rule.csv")], "2번째 줄"),
                 ("--from과 --to가 같음", ["samples/notes.en.md", "samples/notes.ko.md", "--from", "en", "--to", "en"], "--from과 --to가 같음")]
        for label, args, needle in cases:
            code, text = run(["l10ncheck.py", *args])
            log(f"$ ({label})   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
            expect(code == 2 and needle in text, f"{label}: 종료 코드 2와 '{needle}'")

        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "l10ncheck.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old, new, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_cr011.py", m_dir / "test_cr011.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            assert src.count(old) == 1, label
            (m_dir / "l10ncheck.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError", "KeyError", "IndexError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["l10ncheck.py", "samples/guide.ko.md", "samples/guide.en.draft.md", *KO_EN[1:]], captured=True)
    lines = text.splitlines()
    log(f"$ (UTF-8 모드 없이) 2단계 명령   (종료 코드 {code}, {locale.getencoding()}로 읽은 첫 줄·끝 줄)\n{lines[0]}\n{lines[-1]}")
    expect(code == 1 and "?" not in text.replace("?(", "") and "�" not in text and len(lines) == 21,
           "콘솔 인코딩으로 캡처해도 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/CR-011/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
