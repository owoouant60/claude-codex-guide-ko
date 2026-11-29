"""AI-003 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_ai003

AI 모델이나 네트워크는 쓰지 않는다. 색인·질문은 임시 폴더에서만 다룬다.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

import docqa as dq

HERE = Path(__file__).resolve().parent
DOCS, QUESTIONS = HERE / "samples" / "docs", HERE / "samples" / "questions.csv"
COMMON = HERE / "samples" / "common"


def run(*args: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = dq.main(list(args))
    return code, out.getvalue() + err.getvalue()


class Tokens(unittest.TestCase):
    def test_bigram_and_word(self):
        self.assertEqual(dq.tokens("환불은 7일"), ["환불", "불은", "7", "일"])  # 한 글자뿐인 한글은 그 글자 그대로
        self.assertEqual(dq.tokens("환불은 7일", "word"), ["환불은", "7", "일"])
        self.assertEqual(dq.tokens("ＶＰＮ·VPN과 USB-C"), ["vpn", "vpn", "과", "usb", "c"])  # 전각 글자·대소문자를 맞춤(NFKC)
        self.assertTrue(set(dq.tokens("환불")) <= set(dq.tokens("환불은")))  # 조사가 붙어도 겹치는 낱말이 생김
        self.assertFalse(set(dq.tokens("환불", "word")) & set(dq.tokens("환불은", "word")))  # 띄어쓰기 낱말은 안 겹침


class Index(unittest.TestCase):
    def test_chunks_and_lines(self):
        chunks = dq.chunks_of(DOCS / "휴가.md", DOCS)
        got = [(c["heading"], c["start"], c["end"]) for c in chunks]
        self.assertEqual(got, [("휴가 규정", 3, 3), ("연차 휴가", 7, 8), ("신청 방법", 12, 13), ("반차", 17, 18), ("병가", 22, 23)])
        lines = (DOCS / "휴가.md").read_text(encoding="utf-8").split("\n")
        self.assertTrue(lines[11].startswith("연차는 쓰려는 날의 3일 전까지"))  # 12번째 줄(출처 표시가 맞는지)

    def test_bm25_matches_formula(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a.md").write_text("## 주차\n\n주차 등록 주차\n", encoding="utf-8")
            (d / "b.md").write_text("## 식당\n\n식당 메뉴 안내 안내 안내\n", encoding="utf-8")
            idx = dq.build_index(d)
            a = next(c for c in idx["chunks"] if c["file"] == "a.md")
            # 손으로 계산: 조각 a의 낱말(제목 포함) 주차×3·등록×1 → 길이 4, 조각 b는 식당×2·메뉴·안내×3 → 길이 6, 평균 5
            n, avgdl = 2, 5.0
            norm = 1.2 * (1 - 0.75 + 0.75 * 4 / avgdl)
            idf1 = math.log(1 + (n - 1 + 0.5) / (1 + 0.5))
            want = idf1 * 3 / (3 + norm) + idf1 * 1 / (1 + norm)
            self.assertEqual((idx["avgdl"], a["length"]), (avgdl, 4))
            self.assertAlmostEqual(dq.bm25(idx, a, ["주차", "등록"]), want, places=12)

    def test_common_words_need_idf(self):
        idx = dq.build_index(COMMON / "docs")
        q = "회사 주차 위치"
        self.assertEqual(dq.search(idx, q, 1, "tf")[0][1]["file"], "소식.md")  # 맞은 수만 세면 '회사'가 가장 많은 글이 이김
        self.assertEqual(dq.search(idx, q, 1, "bm25")[0][1]["file"], "총무.md")  # BM25는 여러 글에 흔한 '회사'를 IDF로 낮춤


class Ask(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)
        self.docs = self.t / "docs"
        shutil.copytree(DOCS, self.docs)
        self.index = self.t / "index.json"
        self.assertEqual(run("index", str(self.docs), "--out", str(self.index))[0], 0)

    def tearDown(self):
        self._t.cleanup()

    def test_found_not_found_and_prompt(self):
        prompt = self.t / "prompt.txt"
        code, out = run("ask", str(self.index), "연차는 며칠 전에 신청해야 하나요?", "--prompt", str(prompt))
        self.assertEqual(code, 0, out)
        self.assertIn("[1] 점수 2.97 · 휴가.md 12~13줄 · 휴가 규정 > 신청 방법", out)
        p = prompt.read_text(encoding="utf-8")
        for rule in ("<발췌>만 근거로", "\"문서에서 찾지 못했습니다\"라고 답하세요", "일반 지식", "[1]처럼 붙이세요", "<발췌 1> 휴가.md 12~13줄"):
            self.assertIn(rule, p)
        code, out = run("ask", str(self.index), "회사 주차장은 몇 대까지 되나요?")
        self.assertEqual((code, out.startswith("문서에서 찾지 못함 (1위 점수 1.92")), (1, True), out)
        self.assertEqual(run("ask", str(self.index), "회사 주차장은 몇 대까지 되나요?", "--min-score", "1.5")[0], 0)  # 기준을 낮추면 엉뚱한 답

    def test_stale_index(self):
        (self.docs / "출장.md").write_text((self.docs / "출장.md").read_text(encoding="utf-8").replace("12만 원", "15만 원"), encoding="utf-8")
        code, out = run("ask", str(self.index), "숙박비 한도")
        self.assertEqual((code, "색인이 오래됨: 출장.md" in out), (1, True), out)
        (self.docs / "새 문서.md").write_text("## 새\n\n새 글\n", encoding="utf-8")
        run("index", str(self.docs), "--out", str(self.index))
        self.assertEqual(run("ask", str(self.index), "숙박비 한도")[0], 0)
        (self.docs / "새 문서.md").unlink()
        self.assertIn("새 문서.md", run("ask", str(self.index), "숙박비 한도")[1])  # 없어진 파일도 알림


class Eval(unittest.TestCase):
    def test_sample_questions(self):
        idx = dq.build_index(DOCS)
        r = dq.evaluate(idx, dq.read_questions(QUESTIONS), 3, dq.MIN_SCORE)
        self.assertEqual((r["hit1"], r["hitk"], r["answerable"], r["right_none"], r["none_total"]), (8, 9, 10, 2, 2))
        self.assertTrue(r["ans_min"] > dq.MIN_SCORE > r["none_max"])  # 기준이 두 점수 사이
        miss = [d for d in r["details"] if d[2] == "목록에 없음"]
        self.assertEqual([d[0] for d in miss], ["환불은 언제까지 받을 수 있어?"])  # 질문과 문서의 말이 달라 놓침
        r0 = dq.evaluate(idx, dq.read_questions(QUESTIONS), 3, 0.0)
        self.assertEqual(r0["right_none"], 0)  # 기준이 없으면 없는 질문에도 답함
        code, out = run("eval", str(DOCS), str(QUESTIONS), "--compare")
        self.assertEqual((code, "결과: 기준 미달" in out), (1, True))
        self.assertIn("띄어쓰기 낱말 + 맞은 수만: 1위 맞힘 5/10 · 3위 안 6/10", out)
        self.assertIn("두 글자씩 + BM25: 1위 맞힘 8/10 · 3위 안 9/10", out)


class Cli(unittest.TestCase):
    def test_errors(self):
        self.assertEqual(run("--help")[0], 0)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            self.assertIn("색인 파일이 없음", run("ask", str(t / "없음.json"), "질문")[1])
            (t / "bad.json").write_text("{", encoding="utf-8")
            self.assertIn("색인 파일을 읽지 못함", run("ask", str(t / "bad.json"), "질문")[1])
            self.assertIn(".md 파일이 없음", run("index", tmp, "--out", str(t / "i.json"))[1])
            (t / "q.csv").write_text("q,a\nx,y\n", encoding="utf-8")
            self.assertIn("question,expected", run("eval", str(DOCS), str(t / "q.csv"))[1])
            self.assertEqual(run("eval", str(DOCS), str(QUESTIONS), "--k", "0")[0], 2)
            run("index", str(DOCS), "--out", str(t / "i.json"))
            self.assertIn("찾을 낱말이 없음", run("ask", str(t / "i.json"), "?!")[1])
            self.assertEqual(json.loads((t / "i.json").read_text(encoding="utf-8"))["k1"], 1.2)


if __name__ == "__main__":
    unittest.main()
