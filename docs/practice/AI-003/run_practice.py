"""AI-003 실습 실행기: 단위 테스트 → 색인 → 질문(찾음·찾지 못함·놓친 질문) → 평가(나누기·점수 비교) → 흔한 낱말(만든 예)
→ 오래된 색인 → 입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시 폴더는 <임시>, 사용자 폴더는 ~, 줄끝 LF)
AI 모델·네트워크는 쓰지 않는다. 요청문은 파일로만 만든다.
"""
from __future__ import annotations

import datetime as dt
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


def show(args: list[str], note: str = "") -> tuple[int, str]:
    code, text = run(["docqa.py", *args])
    log(f"$ python docqa.py {' '.join(args)}{note}   (종료 코드 {code})\n{text}")
    return code, text


T = "test_ai003."
D = "docqa.py"
MUTANTS = [
    ("한글을 두 글자씩 나누지 않음", '        if kind == "bigram" and HANGUL.fullmatch(w):', "        if False:", T + "Tokens.test_bigram_and_word"),
    ("한 글자 한글을 버림", "            out += [w[i:i + 2] for i in range(len(w) - 1)] if len(w) > 1 else [w]",
     "            out += [w[i:i + 2] for i in range(len(w) - 1)] if len(w) > 1 else []", T + "Tokens.test_bigram_and_word"),
    ("전각 글자를 맞추지 않음(NFKC 없음)", '    return unicodedata.normalize("NFKC", text).casefold()', "    return text.casefold()", T + "Tokens.test_bigram_and_word"),
    ("IDF를 빼고 셈", "    return math.log(1 + (n - d + 0.5) / (d + 0.5))  #", "    return 1.0  #", T + "Index.test_common_words_need_idf"),
    ("조각 길이로 나누지 않음(b=0과 같음)", '    norm = index["k1"] * (1 - index["b"] + index["b"] * chunk["length"] / index["avgdl"])', '    norm = index["k1"]',
     T + "Index.test_bm25_matches_formula"),
    ("같은 낱말이 많을수록 끝없이 더함(포화 없음)", "            score += idf(index, t) * f / (f + norm)  #", "            score += idf(index, t) * f  #",
     T + "Index.test_bm25_matches_formula"),
    ("제목을 조각의 낱말에 넣지 않음", '            tf = Counter(tokens(c["heading"] + "\\n" + c["text"], kind))', '            tf = Counter(tokens(c["text"], kind))',
     T + "Index.test_bm25_matches_formula"),
    ("출처 줄 번호가 하나 어긋남", '"start": body[0][0], "end": body[-1][0]', '"start": body[0][0] - 1, "end": body[-1][0]', T + "Index.test_chunks_and_lines"),
    ("기준 점수를 보지 않고 답함", "            if not top or top[0][0] < args.min_score:", "            if not top:", T + "Ask.test_found_not_found_and_prompt"),
    ("요청문에 '일반 지식으로 채우지 말 것'이 없음", '             "- 일반 지식이나 다른 회사의 관행으로 채우지 마세요.",\n', "", T + "Ask.test_found_not_found_and_prompt"),
    ("색인이 오래됐는지 보지 않음", "            if stale:", "            if False:", T + "Ask.test_stale_index"),
    ("평가에서 기준 점수를 보지 않음", "        found = bool(top) and (min_score is None or first >= min_score)", "        found = bool(top)", T + "Eval.test_sample_questions"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AI-003 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · AI 모델·네트워크 쓰지 않음(요청문은 파일로만)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_ai003"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "8" and " ... skipped" not in text, "단위 테스트 8개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="ai003-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        idx = base / "index.json"
        log("")
        log("## 2. 색인 만들기(가짜 사내 문서 5개)")
        code, text = show(["index", "samples/docs", "--out", str(idx)])
        expect(code == 0 and "파일 5개 · 조각 24개" in text, "문서 5개를 제목 단위 조각 24개로 나눠 색인")

        log("")
        log("## 3. 질문하기")
        prompt = base / "prompt.txt"
        c1, t1 = show(["ask", str(idx), "연차는 며칠 전에 신청해야 하나요?", "--prompt", str(prompt)])
        log("요청문(AI 모델에 보내지 않음):\n" + "\n".join("  " + ln for ln in prompt.read_text(encoding="utf-8").rstrip("\n").split("\n")))
        c2, t2 = show(["ask", str(idx), "회사 주차장은 몇 대까지 되나요?"])
        c3, t3 = show(["ask", str(idx), "환불은 언제까지 받을 수 있어?"], "   (평가에서 놓치는 질문)")
        expect(c1 == 0 and "휴가.md 12~13줄 · 휴가 규정 > 신청 방법" in t1 and c2 == 1 and t2.startswith("문서에서 찾지 못함") and c3 == 0
               and "환불 기한" not in t3, "찾으면 출처와 함께, 없는 내용은 '찾지 못함', 말이 다른 질문은 엉뚱한 조각을 1~3위로 냄")

        log("")
        log("## 4. 평가(질문 12개: 답이 있는 10개 · 없는 2개)")
        code, text = show(["eval", "samples/docs", "samples/questions.csv", "--compare"])
        expect(code == 1 and "두 글자씩 + BM25 + 기준 2.10: 1위 맞힘 8/10 · 3위 안 9/10" in text and "없는 질문에 모른다고 함 2/2" in text
               and "띄어쓰기 낱말 + 맞은 수만: 1위 맞힘 5/10 · 3위 안 6/10" in text and "기준을 그 사이에 둘 것" in text,
               "두 글자씩 나누기가 띄어쓰기 낱말보다 많이 맞힘, 기준 2.10은 점수 틈 안, 환불 질문 하나를 놓쳐 '기준 미달'(종료 코드 1)")

        log("")
        log("## 5. 흔한 낱말에 끌리는 경우(만든 예: 세 글에 '회사'가 여러 번, 한 글에만 '주차')")
        code, text = show(["eval", "samples/common/docs", "samples/common/questions.csv", "--compare", "--k", "1", "--min-score", "0.5"],
                          "   (조각이 넷뿐인 작은 묶음이라 기준을 0.5로)")
        expect("두 글자씩 + 맞은 수만: 1위 맞힘 0/1" in text and "두 글자씩 + BM25: 1위 맞힘 1/1" in text,
               "맞은 수만 세면 '회사'가 가장 많은 글이 이기고, BM25는 흔한 '회사'를 IDF로 낮춰 맞힘")

        log("")
        log("## 6. 문서를 고친 뒤 옛 색인으로 물을 때")
        docs2 = base / "docs"
        shutil.copytree(HERE / "samples" / "docs", docs2)
        run(["docqa.py", "index", str(docs2), "--out", str(base / "index2.json")])
        f = docs2 / "출장.md"
        f.write_text(f.read_text(encoding="utf-8").replace("12만 원", "15만 원"), encoding="utf-8", newline="\n")
        code, text = show(["ask", str(base / "index2.json"), "숙박비 한도"], "   (출장.md의 숙박 한도를 고친 뒤)")
        expect(code == 1 and "색인이 오래됨: 출장.md" in text, "옛 색인의 답(12만 원)을 내지 않고 다시 색인하라고 알림")

        log("")
        log("## 7. 입력 오류(종료 코드 2)")
        empty = base / "empty"
        empty.mkdir()
        (base / "q.csv").write_text("q,a\nx,y\n", encoding="utf-8")
        codes = []
        for args in (["ask", str(base / "없음.json"), "질문"], ["index", str(empty), "--out", str(base / "x.json")],
                     ["eval", "samples/docs", str(base / "q.csv")]):
            c, t = run(["docqa.py", *args])
            codes.append(c)
            log(f"$ python docqa.py {' '.join(args)}   (종료 코드 {c}) -> {t.splitlines()[-1]}")
        expect(codes == [2, 2, 2], "세 가지 모두 종료 코드 2")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        m_dir = base / "결함사본"
        src = (HERE / D).read_text(encoding="utf-8")
        caught = 0
        for label, old_s, new_s, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_ai003.py", m_dir / "test_ai003.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            assert src.count(old_s) == 1, label
            (m_dir / D).write_text(src.replace(old_s, new_s), encoding="utf-8", newline="\n")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "docqa.InputError", "TypeError", "KeyError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["docqa.py", "ask", str(idx), "병가를 쓰려면 진단서가 필요한가요"], captured=True)
        log(f"$ (UTF-8 모드 없이) python docqa.py ask <임시>/index.json \"병가를 쓰려면 진단서가 필요한가요\"   (종료 코드 {code}, {locale.getencoding()}로 읽은 첫 줄)\n{text.splitlines()[0]}")
        expect(code == 0 and "휴가.md" in text and "병가" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AI-003/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
