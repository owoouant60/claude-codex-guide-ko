"""CR-010 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_cr010

날짜는 --today로 정해 넣어 기다리지 않는다. 기록 파일은 임시 폴더에만 만든다.
"""
from __future__ import annotations

import contextlib
import io
import tempfile
import unicodedata
import unittest
from datetime import date
from pathlib import Path

import quizkit as qk

HERE = Path(__file__).resolve().parent
S = HERE / "samples"
DECK = (S / "http-cache.quiz.md").read_text(encoding="utf-8")
D = date(2026, 11, 29)


def deck():
    return qk.parse_deck(DECK)


class Deck(unittest.TestCase):
    def test_parse(self):
        qs = deck()
        self.assertEqual([q.id for q in qs], ["q-no-cache", "q-304", "q-validators", "q-immutable", "q-vary"])
        self.assertEqual([q.kind for q in qs], ["하나 고르기", "단답", "여럿 고르기", "하나 고르기", "단답"])
        self.assertEqual((qs[1].answers, qs[2].tags), (["304", "304 Not Modified"], ["http", "cache"]))
        for bad in ("## 질문만\n- [x] a", "## [q-a] 하나\n정답: 1\n## [q-a] 둘\n정답: 2", "제목 없음", "## [Q_A] 대문자\n정답: 1"):
            with self.assertRaises(qk.InputError, msg=bad):
                qk.parse_deck(bad)

    def test_check_findings(self):
        text = ("## [a] 둘 다\n- [x] 1\n- [ ] 2\n정답: 1\n해설: x\n## [b] 아무것도\n해설: x\n## [c] 하나뿐\n- [x] 1\n해설: x\n"
                "## [d] 정답 없음\n- [ ] 1\n- [ ] 2\n해설: x\n## [e] 같은 보기\n- [x] 같은 말\n- [ ]  같은  말 \n해설: x\n## [f] 해설 없음\n정답: 1")
        found = {(qid, lv) for lv, qid, _ in qk.check_deck(qk.parse_deck(text))}
        self.assertEqual(found, {("a", "경고"), ("b", "경고"), ("c", "경고"), ("d", "경고"), ("e", "경고"), ("f", "참고")})
        self.assertEqual(qk.check_deck(deck()), [])


class Grade(unittest.TestCase):
    def test_grading(self):
        q = {x.id: x for x in deck()}
        self.assertEqual(qk.grade(q["q-no-cache"], "2"), (4, "정답"))
        self.assertEqual(qk.grade(q["q-no-cache"], "1")[0], 1)
        self.assertEqual(qk.grade(q["q-validators"], "3, 1")[0], 4)
        self.assertEqual(qk.grade(q["q-validators"], "1")[0], 1)  # 일부만 고르면 오답
        self.assertEqual(qk.grade(q["q-304"], "  304   NOT modified ")[0], 4)
        self.assertEqual(qk.grade(q["q-no-cache"], "")[0], 0)
        self.assertEqual(qk.grade(q["q-no-cache"], "둘째"), (1, "보기 번호가 아님: 둘째"))
        word = qk.Question("k", "한글", 1, answers=["캐시"])
        self.assertEqual(qk.grade(word, unicodedata.normalize("NFD", "캐시"))[0], 4)  # 자모가 풀린 한글도 같게


class SM2(unittest.TestCase):
    def test_ef_formula(self):
        for q in range(6):  # 원문의 두 식(전개 전·후)이 같은 값
            self.assertAlmostEqual(qk.new_ef(2.5, q), max(1.3, 2.5 - 0.8 + 0.28 * q - 0.02 * q * q), places=4)
        self.assertEqual(qk.new_ef(2.5, 4), 2.5)  # q=4면 그대로
        self.assertEqual(qk.new_ef(1.35, 0), 1.3)  # 1.3 아래로 내려가지 않음

    def test_intervals_and_lapses(self):
        card, day, seen = {}, D, []
        for g in (5, 5, 5, 4, 3, 2, 4, 4):
            card = qk.schedule(card, g, day)
            seen.append((card["interval"], card["ef"], card["n"]))
            day = date.fromisoformat(card["due"])
        self.assertEqual([i for i, _, _ in seen], [1, 6, 17, 48, 128, 1, 6, 16])  # 16.8 → 17처럼 올림
        self.assertEqual(seen[5][1:], (2.66, 1))  # 3 미만: 처음부터, EF는 그대로
        self.assertEqual(qk.schedule({}, 2, D)["ef"], 2.5)
        with self.assertRaises(qk.InputError):
            qk.schedule({}, 6, D)
        card, day, seen = {}, D, []
        for g in (3, 3, 3, 3, 4, 5, 5, 5):  # 225 × 2.24 = 504는 정수 - 올리지 않음(부동소수 오차로 505가 되면 안 됨, 검토 L-1)
            card = qk.schedule(card, g, day)
            seen.append(card["interval"])
            day = date.fromisoformat(card["due"])
        self.assertEqual((seen, card["ef"]), ([1, 6, 13, 26, 51, 105, 225, 504], 2.24))


class Review(unittest.TestCase):
    def test_review_rules(self):
        qs, state = deck(), {"cards": {}}
        lines = qk.review(qs, state, D, {"q-immutable": ["1", "1", "2", "1"], "q-304": ["304"]})
        card = state["cards"]["q-immutable"]
        self.assertEqual((card["n"], card["interval"], card["history"]), (1, 1, [["2026-11-29", 1]]))  # 같은 날 다시 풀기는 일정에 안 들어감
        self.assertIn("같은 날 다시 2번(점수 [1, 4])", lines[0])
        self.assertEqual(qk.review(qs, state, D, {"q-304": ["304"]}), ["q-304: 오늘 이미 복습함 - 일정은 그대로"])
        with self.assertRaises(qk.InputError):
            qk.review(qs, state, D, {"q-none": ["1"]})
        with self.assertRaises(qk.InputError):  # 마지막 복습보다 이른 날짜는 받지 않음
            qk.review(qs, state, date(2026, 11, 28), {"q-304": ["304"]})
        nxt = date(2026, 11, 30)
        qk.review(qs, state, nxt, {"q-304": ["304"]})
        self.assertEqual(state["cards"]["q-304"]["n"], 2)
        changed = qk.parse_deck(DECK.replace("## [q-304] 바뀌지 않았다는 뜻의", "## [q-304] 바뀌지 않음을 뜻하는"))
        lines = qk.review(changed, state, date(2026, 12, 6), {"q-304": ["304"]})
        self.assertIn("문제가 바뀌어 처음부터", lines[0])
        self.assertEqual(state["cards"]["q-304"]["n"], 1)

    def test_due_list(self):
        qs = deck()
        state = {"cards": {"q-304": {"due": "2026-11-28"}, "q-no-cache": {"due": "2026-11-27"}, "q-vary": {"due": "2026-12-01"},
                           "q-old": {"due": "2026-11-01"}}}
        overdue, new = qk.due_list(qs, state, D, 1)
        self.assertEqual((overdue, new), (["q-no-cache", "q-304"], ["q-validators"]))  # 늦은 것부터, 새 문제는 한도까지

    def test_state_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            qk.save_state(p, {"version": 1, "cards": {"a": {"n": 1}}})
            before = p.read_bytes()
            with self.assertRaises(TypeError):
                qk.save_state(p, {"version": 1, "cards": {"a": object()}})  # 쓰다가 실패해도
            self.assertEqual(p.read_bytes(), before)  # 옛 기록은 그대로
            self.assertEqual(sorted(x.name for x in Path(tmp).iterdir()), ["state.json"])  # 임시 파일도 남지 않음
            p.write_text("{깨짐", encoding="utf-8")
            with self.assertRaises(qk.InputError):
                qk.load_state(p)
            p.write_text('{"version": 1}', encoding="utf-8")
            with self.assertRaises(qk.InputError):
                qk.load_state(p)


class Checklist(unittest.TestCase):
    def test_progress(self):
        items = qk.parse_checklist((S / "checklist.md").read_text(encoding="utf-8"))
        self.assertEqual([(i["id"], i["done"], i["quiz"]) for i in items][1], ("c-cache-control", False, ["q-no-cache", "q-immutable"]))
        state = {"cards": {"q-no-cache": {"n": 2}, "q-immutable": {"n": 3}, "q-304": {"n": 1}}}
        lines, problems = qk.progress(items, deck(), state)
        self.assertIn("1주차: 응답 헤더 읽기: 1/2 완료(50%)", lines)
        self.assertTrue(any("c-cache-control" in ln and "모두 통과" in ln for ln in lines))
        self.assertTrue(any("c-conditional" in ln and "0/2" in ln and "모두 통과" not in ln for ln in lines))  # q-304는 n 1이라 아직
        self.assertEqual(problems, [])
        bad = qk.parse_checklist("## x\n- [ ] [c-a] 할 일 (퀴즈: q-none)")
        self.assertEqual(qk.progress(bad, deck(), {"cards": {}})[1], ["c-a: 퀴즈에 없는 id 'q-none'"])
        for text in ("- [ ] [c-a] 하나\n- [x] [c-a] 둘", "- [ ] id 없음"):
            with self.assertRaises(qk.InputError):
                qk.parse_checklist(text)


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = qk.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_commands(self):
        self.assertEqual(self.run_main("check", str(S / "http-cache.quiz.md"), "--checklist", str(S / "checklist.md"))[0], 0)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "bad.md").write_text("## [a] 정답 없음\n- [ ] 1\n- [ ] 2", encoding="utf-8")
            self.assertEqual(self.run_main("check", str(t / "bad.md"))[0], 1)
            st = str(t / "s.json")
            deckp = str(S / "http-cache.quiz.md")
            code, out = self.run_main("review", deckp, "--state", st, "--today", "2026-11-29", "--answers", "q-304=304")
            self.assertEqual((code, "기록 저장: s.json (문제 1개)" in out), (0, True))
            self.assertEqual(self.run_main("due", deckp, "--state", st, "--today", "2026-11-30")[1].split(" · ")[0],
                             "2026-11-30: 복습할 문제 1개(q-304)")
            self.assertEqual(self.run_main("due", deckp, "--state", st, "--today", "11/30")[0], 2)
            self.assertEqual(self.run_main("due", deckp, "--state", st, "--today", "2026-11-30", "--new", "-1")[0], 2)
            self.assertEqual(self.run_main("sm2", "5,x")[0], 2)
            self.assertEqual(self.run_main("review", deckp, "--state", st, "--today", "2026-11-30", "--answers", "q-304")[0], 2)
            (t / "s.json").write_text("{깨짐", encoding="utf-8")
            self.assertEqual(self.run_main("review", deckp, "--state", st, "--today", "2026-11-30", "--answers", "q-304=304")[0], 2)
            self.assertEqual((t / "s.json").read_text(encoding="utf-8"), "{깨짐")  # 깨진 기록은 덮어쓰지 않음


if __name__ == "__main__":
    unittest.main()
