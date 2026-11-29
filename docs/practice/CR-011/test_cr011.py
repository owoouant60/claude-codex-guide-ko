"""CR-011 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_cr011"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import l10ncheck as lc

HERE = Path(__file__).resolve().parent
TERMS = [lc.Term("권한 모드", "permission mode", "pair", ["authority mode"]), lc.Term("샌드박스", "sandbox", "pair", []),
         lc.Term("작업 폴더", "working directory", "term", []), lc.Term("설정 파일", "settings file", "term", []),
         lc.Term("Claude Code", "Claude Code", "dnt", ["클로드 코드"])]


def kinds(findings):
    return {(f.level, f.kind) for f in findings}


def check(src, tgt, s="ko", t="en", terms=()):
    return lc.compare(lc.parse(src), lc.parse(tgt), s, t, list(terms))


class Parse(unittest.TestCase):
    def test_blocks(self):
        text = "\n".join(["---", "title: x", "---", "# 제목", "#해시태그", "####### 일곱", "## 닫는 # ##", "", "본문", "이어짐", "",
                          "- 항목", "1. 번호", "", "| a | b |", "|---|:-:|", "| 1 | 2 |", "", "| x | y |", "|---|", "| 1 | 2 |", "",
                          "````md", "```", "안의 펜스", "````", "", "~~~", "물결", "~~~", "", "```a`b", "펜스 아님"])
        d = lc.parse(text)
        got = [(b.kind, b.level or b.shape or b.info) for b in d.blocks]
        self.assertEqual(got[:3], [("heading", 1), ("para", (0, 0)), ("heading", 2)])  # #해시태그·일곱 개는 제목 아님, 닫는 # 허용
        self.assertEqual(d.blocks[2].text, "닫는 #")
        self.assertIn(("table", (1, 2)), got)  # 머리글·구분 행 칸 수가 같은 표
        self.assertEqual(sum(k == "table" for k, _ in got), 1)  # 칸 수가 다르면 표가 아님(GFM)
        codes = [b for b in d.blocks if b.kind == "code"]
        self.assertEqual([c.text for c in codes], ["```\n안의 펜스", "물결"])  # 더 짧은 펜스는 닫지 못함, ~~~도 펜스
        self.assertEqual(codes[0].info, "md")
        self.assertEqual(sum(k == "item" for k, _ in got), 2)
        self.assertNotIn("title: x", [s for _, s in d.prose])  # 머리말은 건너뜀


    def test_list_fence(self):
        src = "10. 실행\n\n    ```bash\n    run --fast\n    ```\n\n끝\n\n    ```\n    목록 밖 4칸은 펜스 아님\n    ```\n"
        d = lc.parse(src)
        codes = [b for b in d.blocks if b.kind == "code"]
        self.assertEqual([(c.text, c.info) for c in codes], [("run --fast", "bash")])  # 목록 안 들여쓴 펜스는 코드 블록
        f = check(src, src.replace("--fast", "--slow"))
        self.assertTrue(any(x.level == lc.ERROR and x.kind == "코드" for x in f))


class Inline(unittest.TestCase):
    def test_link_forms(self):
        d = lc.parse("[a](https://a.example/x 'T') [b](https://b.example/x (T)) [c](<https://c.example/a b>) "
                     "[d](https://d.example/wiki/A_(B)) <https://e.example/x> see https://f.example/y. and www.g.example/z, "
                     "(https://h.example/p) [r](docs/guide.md 'Title') ![p](img/a.png (T))")
        self.assertEqual(sorted(lc.collect(d)["link"]), ["docs/guide.md", "https://a.example/x", "https://b.example/x", "https://c.example/a b",
                                                         "https://d.example/wiki/A_(B)", "https://e.example/x", "https://f.example/y",
                                                         "https://h.example/p", "img/a.png", "www.g.example/z"])  # 상대 경로도
        for src, tgt in (("[안내](https://a.example/docs 'T')", "[guide](https://evil.example/docs 'T')"),
                         ("<https://a.example/docs>", "<https://evil.example/docs>"),
                         ("주소는 https://a.example/docs 입니다.", "The address is https://evil.example/docs.")):
            self.assertTrue(any(x.level == lc.ERROR and x.kind == "링크·그림 주소" for x in check(src + "\n", tgt + "\n")), src)


    def test_spans_links_placeholders_numbers(self):
        self.assertEqual(lc.code_spans("`a` 와 ``b ` c`` 그리고 ` d `"), ["a", "b ` c", "d"])
        d = lc.parse("[문서](https://x.example/a \"제목\") ![그림](img/a.png) [위](#위) {count}·{0}·{{글자}}·%s·%(name)s 100% done 10,000줄 3단계")
        got = lc.collect(d)
        self.assertEqual(set(got["link"]), {"https://x.example/a", "img/a.png"})
        self.assertEqual(set(got["anchor"]), {"#위"})  # 문서 안 앵커는 따로
        self.assertEqual(set(got["ph"]), {"{count}", "{0}", "%s", "%(name)s"})  # {{ }}는 글자, 100% done은 낱말
        self.assertEqual(set(got["num"]), {"100", "10000", "3"})  # 한글이 붙은 숫자도 셈


class Structure(unittest.TestCase):
    SRC = "# 가\n\n## 나\n\n### 다\n\n- 하나\n- 둘\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\n```py\n# 주석\nx = 1\n```\n"

    def test_headings_tables_code(self):
        self.assertEqual(check(self.SRC, self.SRC.replace("하나", "one").replace("둘", "two").replace("가", "A").replace("나", "B")
                               .replace("다", "C")), [])
        f = check(self.SRC, self.SRC.replace("### 다", "## 다"))
        self.assertIn((lc.ERROR, "구조"), kinds(f))
        self.assertIn("3번째 제목부터", f[0].message)
        f = check(self.SRC, self.SRC.replace("| 3 | 4 |\n", ""))
        self.assertTrue(any(x.level == lc.ERROR and "2×2 → 1×2" in x.message for x in f))
        f = check(self.SRC, self.SRC.replace("x = 1", "x = 2"))
        self.assertTrue(any(x.level == lc.ERROR and x.kind == "코드" and "'x = 1' → 번역 'x = 2'" in x.message for x in f))
        f = check(self.SRC, self.SRC.replace("# 주석", "# comment"))
        self.assertEqual([(x.level, x.kind) for x in f if x.kind == "코드"], [(lc.NOTE, "코드")])  # 주석 줄만 다르면 참고
        f = check(self.SRC, self.SRC.replace("- 둘\n", ""))
        self.assertIn((lc.WARN, "구조"), kinds(f))

    def test_comment_languages(self):
        def kinds_of(lang, old, new):
            src = f"```{lang}\n{old}\nrun()\n```\n"
            return [(x.level, x.kind) for x in check(src, src.replace(old, new)) if x.kind == "코드"]
        self.assertEqual(kinds_of("c", "#include <stdio.h>", "#include <stdlib.h>"), [(lc.ERROR, "코드")])  # 전처리 지시문은 코드
        self.assertEqual(kinds_of("css", "#main { color: red; }", "#menu { color: red; }"), [(lc.ERROR, "코드")])  # CSS의 #id는 코드
        self.assertEqual(kinds_of("rust", "#[derive(Debug)]", "#[derive(Clone)]"), [(lc.ERROR, "코드")])  # Rust 속성은 코드
        self.assertEqual(kinds_of("bash", "#!/bin/bash", "#!/bin/sh"), [(lc.ERROR, "코드")])  # 셔뱅은 코드
        self.assertEqual(kinds_of("", "# 설명", "# note"), [(lc.ERROR, "코드")])  # 언어를 모르면 주석으로 단정하지 않음
        self.assertEqual(kinds_of("js", "// 설명", "// note"), [(lc.NOTE, "코드")])  # 언어가 //를 쓰면 주석
        self.assertEqual(kinds_of("python", "# 설명", "# note"), [(lc.NOTE, "코드")])
        self.assertEqual(kinds_of("js", "# 설명", "# note"), [(lc.ERROR, "코드")])  # js에서 #는 주석 기호가 아님

    def test_inline_compare(self):
        src = "글 `run --x` [문서](https://a.example/doc) 파일 {count}개, 10,000줄 [위](#가)\n"
        f = check(src, "text `run --x` [docs](https://a.example/doc/) {n} files, 1,000 lines [up](#a)\n")
        got = {(x.level, x.kind) for x in f}
        self.assertTrue({(lc.ERROR, "링크·그림 주소"), (lc.ERROR, "자리표시자"), (lc.WARN, "숫자"), (lc.NOTE, "앵커")} <= got)
        self.assertNotIn((lc.ERROR, "인라인 코드"), got)
        f = check(src, "text `run --y` [docs](https://a.example/doc) {count} files, 10,000 lines [up](#a)\n")
        self.assertEqual([(x.level, x.kind) for x in f if x.level != lc.NOTE], [(lc.ERROR, "인라인 코드"), (lc.ERROR, "인라인 코드")])


class Terms(unittest.TestCase):
    def test_term_dnt_avoid_case(self):
        src = "Claude Code의 권한 모드(permission mode)와 작업 폴더를 봅니다. Claude Code를 씁니다.\n"
        f = check(src, "Check the authority mode of Claude code and the folder. Use Claude Code.\n", terms=TERMS)
        got = [(x.level, x.kind, x.message) for x in f]
        self.assertTrue(any(l == lc.ERROR and "authority mode" in m for l, _, m in got))  # 쓰지 말 말
        self.assertTrue(any(l == lc.WARN and "'working directory'가 번역에 없음" in m for l, _, m in got))
        self.assertTrue(any(l == lc.NOTE and k == "대소문자" for l, k, _ in got))  # 같은 대소문자로(Google 문체 안내)
        f = check(src, "Check the permission mode of Claude Code in the working directory.\n", terms=TERMS)
        self.assertTrue(any(x.kind == "용어" and "원문 2번 → 번역 1번" in x.message for x in f))  # 번역하지 않는 이름 수


class Korean(unittest.TestCase):
    def test_final_index(self):
        self.assertEqual([lc.final_index(c) for c in "드경달가"], [0, 21, 8, 0])  # TIndex = (글자 - AC00) mod 28, 8 = ㄹ
        self.assertIsNone(lc.final_index("A"))

    def test_josa(self):
        def josa(text):
            return [x.message for x in lc.check_josa(lc.parse(text), TERMS)]
        self.assertEqual(josa("작업 폴더를 열고 설정 파일을 읽고 설정 파일로 옮기고 샌드박스는 켜고 권한 모드가 plan이다. 경로로 간다."), [])
        bad = josa("작업 폴더을 열고 설정 파일를 읽고 설정 파일으로 옮기고 샌드박스은 켜고 권한 모드으로 둔다.")
        self.assertEqual(len(bad), 5)
        self.assertIn("'설정 파일를' - 받침에 맞으면 '설정 파일을'", bad)
        self.assertIn("'설정 파일으로' - 받침에 맞으면 '설정 파일로'", bad)  # ㄹ 받침 뒤에는 로
        self.assertEqual(josa("Claude Code를 쓴다. 평가 경로를 본다."), [])  # 용어집의 한국어 용어 뒤만 봄

    def test_pair_and_untranslated(self):
        src = "# Sandbox\n\nUse the sandbox and the permission mode.\n\nKeep this English line as is.\n"
        f = check(src, "# 샌드박스\n\n샌드박스와 권한 모드(permission mode)를 씁니다.\n\nKeep this English line as is.\n", "en", "ko", TERMS)
        msgs = [(x.kind, x.line) for x in f]
        self.assertIn(("병기", 3), msgs)  # 제목이 아니라 본문의 첫 등장(3번째 줄)
        self.assertNotIn("권한 모드", " ".join(x.message for x in f if x.kind == "병기"))
        self.assertIn(("번역 안 됨", 5), msgs)
        f = check("A line.\n", "번역에 한글이 남은 줄입니다 `코드` OK\n")
        self.assertTrue(any(x.kind == "번역 안 됨" for x in f))
        self.assertEqual([x for x in check("A `코드` line.\n", "A `코드` line.\n") if x.kind == "번역 안 됨"], [])  # 코드 안 한글은 괜찮음


class Cli(unittest.TestCase):
    def test_nfd_text(self):
        import unicodedata
        s = HERE / "samples"
        with tempfile.TemporaryDirectory() as tmp:
            nfd = Path(tmp) / "notes.ko.nfd.md"
            nfd.write_text(unicodedata.normalize("NFD", (s / "notes.ko.draft.md").read_text(encoding="utf-8")), encoding="utf-8")
            code, out, _ = self.run_main([str(s / "notes.en.md"), str(nfd), "--from", "en", "--to", "ko", "--terms", str(s / "terms.csv")])
            self.assertEqual(code, 1)
            self.assertIn("'작업 폴더을' - 받침에 맞으면 '작업 폴더를'", out)  # 조합형(NFD)으로 저장해도 완성형과 같게 점검
            en = Path(tmp) / "en.md"
            en.write_text(unicodedata.normalize("NFD", "A line with 한글 left.\n"), encoding="utf-8")
            (Path(tmp) / "ko.md").write_text("한 줄.\n", encoding="utf-8")
            code, out, _ = self.run_main([str(Path(tmp) / "ko.md"), str(en), "--from", "ko", "--to", "en"])
            self.assertIn("번역 안 됨", out)

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lc.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_samples_exit_codes_and_input_errors(self):
        s = HERE / "samples"
        terms = ["--terms", str(s / "terms.csv")]
        code, out, _ = self.run_main([str(s / "guide.ko.md"), str(s / "guide.en.draft.md"), "--from", "ko", "--to", "en", *terms, "--json"])
        data = json.loads(out)
        self.assertEqual((code, data["exit_code"]), (1, 1))
        self.assertEqual(sum(f["level"] == lc.ERROR for f in data["findings"]), 10)
        self.assertEqual(self.run_main([str(s / "guide.ko.md"), str(s / "guide.en.md"), "--from", "ko", "--to", "en", *terms])[0], 0)
        code, out, _ = self.run_main([str(s / "notes.en.md"), str(s / "notes.ko.draft.md"), "--from", "en", "--to", "ko", *terms])
        self.assertEqual(code, 1)
        self.assertIn("'작업 폴더을' - 받침에 맞으면 '작업 폴더를'", out)
        code, out, _ = self.run_main([str(s / "notes.en.md"), str(s / "notes.ko.md"), "--from", "en", "--to", "ko", *terms])
        self.assertEqual((code, "(알릴 것 없음)" in out), (0, True))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "cp949.md").write_bytes("한글 문서".encode("cp949"))
            (t / "bad.csv").write_text("ko,en\n권한,permission\n", encoding="utf-8")
            (t / "bad-rule.csv").write_text("ko,en,rule\n권한,permission,word\n", encoding="utf-8")
            base = [str(s / "notes.en.md")]
            code, _, err = self.run_main(base + [str(t / "cp949.md"), "--from", "en", "--to", "ko"])
            self.assertEqual(code, 2)
            self.assertIn("UTF-8로 읽지 못함", err)
            self.assertEqual(self.run_main(base + [str(t / "none.md"), "--from", "en", "--to", "ko"])[0], 2)
            self.assertEqual(self.run_main(base + [str(s / "notes.ko.md"), "--from", "en", "--to", "ko", "--terms", str(t / "bad.csv")])[0], 2)
            code, _, err = self.run_main(base + [str(s / "notes.ko.md"), "--from", "en", "--to", "ko", "--terms", str(t / "bad-rule.csv")])
            self.assertEqual(code, 2)
            self.assertIn("2번째 줄", err)
            self.assertEqual(self.run_main(base + [str(s / "notes.ko.md"), "--from", "en", "--to", "en"])[0], 2)


if __name__ == "__main__":
    unittest.main()
