"""a11ycheck.py 단위 테스트 (python -m unittest -v test_a11ycheck)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import a11ycheck as ac

HERE = Path(__file__).resolve().parent


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = ac.main(argv)
    return code, out.getvalue() + err.getvalue()


def issues_of(html: str):
    c = ac.Checker()
    c.feed(html)
    c.close()
    return c.issues


PAGE = '<!doctype html><html lang="ko"><head><title>t</title></head><body><h1>제목</h1>{}</body></html>'


class Contrast(unittest.TestCase):
    def test_definition_end_points(self):
        self.assertEqual(ac.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0)  # (1 + 0.05)/(0 + 0.05)
        self.assertEqual(ac.contrast_ratio((120, 120, 120), (120, 120, 120)), 1.0)

    def test_boundary_grays_against_white(self):
        white = (255, 255, 255)
        self.assertGreaterEqual(ac.contrast_ratio(ac.parse_color("#767676")[0], white), 4.5)
        self.assertLess(ac.contrast_ratio(ac.parse_color("#777777")[0], white), 4.5)

    def test_color_parsing(self):
        self.assertEqual(ac.parse_color("#abc"), ((170, 187, 204), 1.0))
        self.assertEqual(ac.parse_color("rgb(1, 2, 3)"), ((1, 2, 3), 1.0))
        self.assertEqual(ac.parse_color("rgba(0, 0, 0, 0.3)"), ((0, 0, 0), 0.3))
        self.assertEqual(ac.parse_color("rgb(0 0 0 / 50%)"), ((0, 0, 0), 0.5))
        self.assertEqual([round(c) for c in ac.parse_color("hsl(0, 0%, 60%)")[0]], [153, 153, 153])
        self.assertEqual(ac.parse_color("transparent")[1], 0.0)
        self.assertIsNone(ac.parse_color("rgb(300, 0, 0)"))
        self.assertIsNone(ac.parse_color("var(--x)"))
        self.assertIsNone(ac.parse_color("lightgray"))  # 읽지 못하는 이름 색 -> '확인 불가'로 알림


class Checks(unittest.TestCase):
    def test_template_has_no_issues(self):
        code, text = run([str(HERE / "template.html")])
        self.assertEqual(code, 0)
        self.assertIn("template.html: 오류 0개 · 권고 0개", text)

    def test_bad_report_findings(self):
        code, text = run([str(HERE / "bad_report.html")])
        self.assertEqual(code, 1)
        self.assertIn("오류 5개 · 권고 6개", text)
        errors = [line for line in text.splitlines() if "[오류]" in line]
        self.assertEqual(sorted(line.split("WCAG ")[1].split(" ")[0] for line in errors),
                         ["1.1.1", "1.4.3", "2.4.2", "2.4.4", "3.1.1"])
        self.assertNotIn("<p> 글자 대비 3.03", text)  # 24px 회색은 큰 글자 기준(3:1)으로 통과

    def test_large_text_threshold(self):
        ok = issues_of(PAGE.format('<p style="color:#949494; font-size:24px">큰 글자</p>'))
        bad = issues_of(PAGE.format('<p style="color:#949494; font-size:23px">거의 큰 글자</p>'))
        bold = issues_of(PAGE.format('<p style="color:#949494; font-size:19px; font-weight:bold">굵은 14pt 이상</p>'))
        err = lambda xs: [i.sc for i in xs if i.level == "오류"]  # 권고(배경 미지정)는 따로 시험
        self.assertEqual(err(ok), [])
        self.assertEqual(err(bad), ["1.4.3"])
        self.assertEqual(err(bold), [])

    def test_background_is_inherited(self):
        found = issues_of(PAGE.format('<div style="background-color:#222222"><p style="color:#333333">어두운 배경에 어두운 글</p></div>'))
        self.assertEqual([i.sc for i in found], ["1.4.3"])

    def test_no_silent_pass_for_common_color_cases(self):
        cases = {
            '<div style="background-color:#222222"><p>배경만 지정</p></div>': ("오류", "기본 글자색(검정)"),
            '<p style="color:lightgray">이름 색</p>': ("권고", "읽지 못해"),
            '<p style="color:rgba(0, 0, 0, 0.3); background-color:#ffffff">투명 글자</p>': ("오류", "알파 합성"),
            '<p style="color:hsl(0, 0%, 60%); background-color:#ffffff">hsl 회색</p>': ("오류", "2.85:1"),
            '<p style="background-color:#ffffcc">배경만 지정한 밝은 상자</p>': ("권고", "배경색만 지정되고 글자색이 없음"),
        }
        for html, (level, want) in cases.items():
            found = issues_of(PAGE.format(html))
            self.assertTrue(any(i.level == level and want in i.message for i in found), (html, [(i.level, i.message) for i in found]))

    def test_edge_cases_file(self):
        code, text = run([str(HERE / "edge_cases.html")])
        self.assertEqual(code, 1)
        self.assertIn("오류 5개 · 권고 1개", text)
        self.assertIn("9행 · WCAG 1.4.3 · <p> 글자 대비 1.09:1", text)  # body 글자색을 물려받은 문단이 어두운 배너 위
        self.assertIn("물려받은 색", text)
        self.assertIn("카누리어", text)
        self.assertNotIn("13행", text)  # 로고 링크(이미지 alt)는 이름이 있음
        self.assertNotIn("14행", text)  # aria-labelledby 링크도 이름이 있음

    def test_link_name_follows_accname_order(self):
        ok = issues_of(PAGE.format('<a href="/"><img src="l.png" alt="첫 화면으로"></a>'
                                   '<span id="t">11월 보고서 내려받기</span><a href="/r" aria-labelledby="t"><img src="d.png" alt=""></a>'))
        self.assertEqual([i.sc for i in ok], [])  # 이미지 alt(H30)·aria-labelledby로 이름이 있음
        hidden = issues_of(PAGE.format('<a href="/s"><span aria-hidden="true">★</span></a>'))
        self.assertEqual([(i.level, i.sc) for i in hidden], [("오류", "2.4.4")])  # aria-hidden 안의 글은 이름이 아님
        missing = issues_of(PAGE.format('<a href="/m" aria-labelledby="none">보고서 받기</a>'))
        self.assertEqual([(i.level, i.sc) for i in missing], [("권고", "2.4.4")])  # id를 못 찾으면 알리고 내용으로 대신

    def test_language_codes(self):
        kr = issues_of('<html lang="kr"><title>t</title><body><h1>한국어 문서입니다</h1></body></html>')
        self.assertTrue(any(i.level == "오류" and "카누리어" in i.message for i in kr))
        bad = issues_of('<html lang="ko_KR"><title>t</title><body><h1>제목</h1></body></html>')
        self.assertTrue(any(i.level == "오류" and "형식" in i.message for i in bad))
        self.assertEqual(issues_of('<html lang="ko-KR"><title>t</title><body><h1>제목</h1></body></html>'), [])
        kor = issues_of('<html lang="kor"><title>t</title><body><h1>English text</h1></body></html>')
        self.assertEqual([(i.level, i.sc) for i in kor], [("권고", "3.1.1")])

    def test_links(self):
        found = issues_of(PAGE.format('<a href="/x">더 보기</a> <a href="/y" aria-label="11월 보고서 내려받기"><img src="d.png" alt=""></a>'
                                      ' <a href="/z"><img src="e.png" alt=""></a>'))
        self.assertEqual([(i.level, i.sc) for i in found], [("권고", "2.4.4"), ("오류", "2.4.4")])

    def test_headings_and_missing_basics(self):
        found = issues_of('<html><body><h2>시작</h2><h4>건너뜀</h4></body></html>')
        scs = sorted(i.sc for i in found)
        self.assertEqual(scs, ["1.3.1", "1.3.1", "2.4.2", "3.1.1"])

    def test_input_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "cp949.html"
            p.write_bytes("<html lang='ko'><title>한글</title></html>".encode("cp949"))
            self.assertEqual(run([str(p)])[0], 2)
            self.assertEqual(run([str(Path(tmp) / "없음.html")])[0], 2)


if __name__ == "__main__":
    unittest.main()
