"""evalkit.py 단위 테스트 (python -m unittest -v test_evalkit). scikit-learn이 있으면 nDCG 교차 확인도 돈다."""
from __future__ import annotations

import io
import json
import math
import random
import shutil
import tempfile
import unicodedata
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import evalkit as ek
import sample_data

try:
    from sklearn.metrics import ndcg_score
except ImportError:  # scikit-learn은 선택 사항
    ndcg_score = None


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = ek.main(argv)
    return code, out.getvalue() + err.getvalue()


class Metrics(unittest.TestCase):
    def test_hand_calculated_values(self):
        ranked, rel = ["x", "r1", "y"], {"r1", "r2"}
        self.assertEqual(ek.recall_at_k(ranked, rel, 3), 0.5)
        self.assertAlmostEqual(ek.precision_at_k(ranked, rel, 3), 1 / 3)
        self.assertEqual(ek.mrr_at_k(ranked, rel, 3), 0.5)
        self.assertAlmostEqual(ek.ndcg_at_k(ranked, rel, 3), (1 / math.log2(3)) / (1 + 1 / math.log2(3)))

    def test_mrr_uses_first_relevant_and_zero_when_none(self):
        self.assertEqual(ek.mrr_at_k(["r1", "x", "r2"], {"r1", "r2"}, 3), 1.0)
        self.assertEqual(ek.mrr_at_k(["x", "y", "r1"], {"r1"}, 2), 0.0)  # k 밖은 세지 않는다

    def test_perfect_ranking_is_one(self):
        self.assertEqual(ek.ndcg_at_k(["r1", "r2", "x"], {"r1", "r2"}, 3), 1.0)
        self.assertEqual(ek.recall_at_k(["r1"], {"r1"}, 3), 1.0)


@unittest.skipIf(ndcg_score is None, "scikit-learn 없음(선택)")
class SklearnCrossCheck(unittest.TestCase):
    def test_ndcg_matches_sklearn_on_random_rankings(self):
        rng = random.Random(6)
        for _ in range(200):
            docs = [f"d{i}" for i in range(12)]
            rng.shuffle(docs)
            rel = set(rng.sample(docs, rng.randint(1, 4)))
            k = rng.choice([1, 3, 5])
            y_true = [[1 if d in rel else 0 for d in docs]]
            y_score = [[len(docs) - i for i in range(len(docs))]]  # docs 순서 = 순위(동점 없음)
            self.assertAlmostEqual(ek.ndcg_at_k(docs, rel, k), ndcg_score(y_true, y_score, k=k), places=12)


class Tokenize(unittest.TestCase):
    def test_bigrams_bridge_korean_particles(self):
        a, b = set(ek.bigram_tokens("연차휴가를")), set(ek.bigram_tokens("연차휴가는"))
        self.assertTrue({"연차", "차휴", "휴가"} <= a & b)
        self.assertFalse(set(ek.word_tokens("연차휴가를")) & set(ek.word_tokens("연차휴가는")))

    def test_nfkc_handles_fullwidth_and_nfd(self):
        self.assertEqual(ek.word_tokens("ＶＰＮ 접속"), ["vpn", "접속"])
        nfd = unicodedata.normalize("NFD", "연차휴가")
        self.assertEqual(ek.word_tokens(nfd), ["연차휴가"])
        self.assertEqual(ek.word_tokens(nfd, normalize=False), [])  # 자모가 분리된 채로는 한 글자도 못 읽는다

    def test_bm25_properties(self):
        idx = ek.BM25({"a": "사과 사과 배", "b": "배 귤", "c": "배 배 배 귤 포도 포도"}, ek.word_tokens)
        self.assertGreater(idx.idf["배"], 0)  # 모든 문서에 있어도 IDF가 음수가 아니다
        self.assertEqual(idx.search("사과", 3), ["a"])  # 점수 0인 문서는 결과에 없다
        self.assertEqual(idx.search("귤", 3), ["b", "c"])  # 같은 횟수면 짧은 문서가 앞(길이 정규화)
        self.assertEqual(idx.search("배", 3)[0], "c")  # 여러 번 나오면 앞(횟수)
        self.assertEqual(ek.BM25({"y": "배", "x": "배"}, ek.word_tokens).search("배", 2), ["x", "y"])  # 동점은 id 순


class OnSampleData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "data"
        self.files = sample_data.make_all(self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_bigram_beats_word_and_paraphrase_still_fails(self):
        word = ek.evaluate(self.dir, "word", 3)
        bigram = ek.evaluate(self.dir, "bigram", 3)
        self.assertAlmostEqual(word["means"]["recall"], 13 / 19)
        self.assertAlmostEqual(bigram["means"]["recall"], 18 / 19)
        missed = [p["id"] for p in bigram["per"] if p["recall"] < 1]
        self.assertEqual(missed, ["q15"])  # 낱말이 겹치지 않는 바꿔 말하기는 둘 다 못 찾는다
        self.assertEqual(len(bigram["no_answer"]), 1)

    def test_normalization_matters(self):
        off = ek.evaluate(self.dir, "bigram", 3, normalize=False)
        missed = sorted(p["id"] for p in off["per"] if p["recall"] < 1)
        self.assertEqual(missed, ["q15", "q18"])  # NFD 질문은 한 글자도 못 읽어 놓친다
        q09 = next(p for p in off["per"] if p["id"] == "q09")  # 전각 ＶＰＮ은 토큰에서 사라지지만
        self.assertEqual(q09["recall"], 1.0)  # '프로그램' 조각 덕분에 우연히 찾는다

    def test_answer_scoring(self):
        self.assertEqual(ek.normalize_answer("The VPN, 접속!"), "vpn 접속")
        s = ek.score_answer("주 3회", ["주 2회"])
        self.assertEqual((s["em"], s["f1_word"]), (0.0, 0.5))
        self.assertEqual(ek.score_answer("모름", [])["em"], 1.0)
        self.assertEqual(ek.score_answer("2대까지 됩니다", [])["em"], 0.0)  # 답이 없는데 지어낸 답
        self.assertEqual(ek.score_answer("연 15일", ["15일", "연 15일"])["em"], 1.0)  # 여러 참고 답 중 최고

    def test_sample_answer_files(self):
        a = ek.score_answers(self.dir, self.files["answers_a"])
        b = ek.score_answers(self.dir, self.files["answers_b"])
        self.assertAlmostEqual(a["means"]["em"], 0.9)
        self.assertEqual(b["means"]["em"], 0.0)  # 내용은 대부분 맞지만 문장이라 완전 일치 0
        self.assertGreater(b["means"]["f1_char"], b["means"]["f1_word"])  # 조사 때문에 낱말 F1이 더 낮다
        wrong_a = next(p for p in a["per"] if p["id"] == "q05")  # A의 틀린 답 '주 3회'
        right_b = next(p for p in b["per"] if p["id"] == "q05")  # B의 맞는 답 '주 2회까지 가능합니다'
        self.assertGreater(wrong_a["f1_word"], right_b["f1_word"])  # 낱말 겹침 지표는 틀린 짧은 답을 더 높게 줄 수 있다

    def test_leak_raises_dev_but_not_holdout(self):
        syn = ek.load_synonyms(self.files["synonyms_from_dev"])  # 개발용 q15 문구를 베낀 나쁜 예
        dev0, dev1 = (ek.evaluate(self.dir, "bigram", 3, qa_set="dev", synonyms=s)["means"] for s in (None, syn))
        ho0, ho1 = (ek.evaluate(self.dir, "bigram", 3, qa_set="holdout", synonyms=s)["means"] for s in (None, syn))
        self.assertAlmostEqual(dev0["recall"], 18 / 19)
        self.assertEqual(dev1["recall"], 1.0)  # 개발용 점수는 만점이 되지만
        self.assertEqual(ho0, ho1)  # 보고용은 하나도 달라지지 않는다
        code, text = run(["evaluate", str(self.dir), "--set", "both", "--retriever", "bigram"])
        self.assertEqual(code, 0)
        self.assertIn("평가셋(개발용 qa_dev.jsonl)", text)
        self.assertIn("평가셋(보고용 qa_holdout.jsonl)", text)

    def test_missing_answer_is_zero_not_no_answer(self):
        rows = self.files["answers_b"].read_text(encoding="utf-8").splitlines()
        cut = Path(self.tmp.name) / "answers_cut.jsonl"
        cut.write_bytes(("\n".join(r for r in rows if '"q17"' not in r) + "\n").encode("utf-8"))
        rep = ek.score_answers(self.dir, cut)
        q17 = next(p for p in rep["per"] if p["id"] == "q17")
        self.assertEqual((q17["em"], rep["missing"]), (0.0, ["q17"]))  # 빠진 줄이 '모름'처럼 만점이 되지 않는다
        self.assertIn("0점으로 채점: q17", run(["answers", str(self.dir), str(cut)])[1])

    def test_punctuation_normalization_covers_ascii_symbols_and_unicode(self):
        self.assertEqual(ek.normalize_answer("$100"), "100")  # 공식 스크립트처럼 ASCII 기호도 지움
        self.assertEqual(ek.normalize_answer("1+1"), "11")
        self.assertEqual(ek.normalize_answer("「주 2회」…"), "주 2회")  # 유니코드 문장부호도 지움(이 도구의 추가)

    def test_gate_detects_regression_after_document_change(self):
        base = Path(self.tmp.name) / "baseline.json"
        self.assertEqual(run(["gate", str(self.dir), "--baseline", str(base), "--write"])[0], 0)
        self.assertEqual(run(["gate", str(self.dir), "--baseline", str(base)])[0], 0)
        doc = self.dir / "corpus" / "d07-password.md"  # 문서 담당이 용어를 바꿈: 비밀번호 -> 패스워드
        doc.write_bytes(doc.read_text(encoding="utf-8").replace("비밀번호", "패스워드").encode("utf-8"))
        code, text = run(["gate", str(self.dir), "--baseline", str(base)])
        self.assertEqual(code, 1)
        self.assertIn("-> 회귀", text)

    def test_input_errors(self):
        bad = Path(self.tmp.name) / "bad"
        shutil.copytree(self.dir, bad)
        cases = [
            ("{not json}\n", "JSON이 아닙니다"),
            (json.dumps({"id": "q1", "question": "x", "relevant": ["없는문서"], "answers": []}) + "\n", "없는 문서 id"),
            ("".join(json.dumps({"id": "q1", "question": "x", "relevant": [], "answers": []}) + "\n" for _ in range(2)), "겹칩니다"),
            (json.dumps({"id": "q1", "question": "x"}) + "\n", "항목이 없습니다"),
        ]
        for text, want in cases:
            (bad / "qa_dev.jsonl").write_bytes(text.encode("utf-8"))
            code, out = run(["evaluate", str(bad)])
            self.assertEqual(code, 2, want)
            self.assertIn(want, out)
        self.assertEqual(run(["evaluate", str(Path(self.tmp.name) / "없음")])[0], 2)
        self.assertEqual(run(["evaluate", str(self.dir), "--k", "0"])[0], 2)
        self.assertEqual(run(["gate", str(self.dir), "--baseline", str(Path(self.tmp.name) / "none.json")])[0], 2)
        extra = Path(self.tmp.name) / "extra.jsonl"
        extra.write_bytes((json.dumps({"id": "q99", "answer": "x"}) + "\n").encode("utf-8"))
        self.assertEqual(run(["answers", str(self.dir), str(extra)])[0], 2)


if __name__ == "__main__":
    unittest.main()
