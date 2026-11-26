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
        self.assertGreaterEqual(ac.contrast_ratio(ac.parse_color("#767676"), white), 4.5)
        self.assertLess(ac.contrast_ratio(ac.parse_color("#777777"), white), 4.5)

    def test_color_parsing(self):
        self.assertEqual(ac.parse_color("#abc"), (170, 187, 204))
        self.assertEqual(ac.parse_color("rgb(1, 2, 3)"), (1, 2, 3))
        self.assertIsNone(ac.parse_color("rgb(300, 0, 0)"))
        self.assertIsNone(ac.parse_color("var(--x)"))  # 읽지 못하는 값은 건너뜀


class Checks(unittest.TestCase):
    def test_template_has_no_issues(self):
        code, text = run([str(HERE / "template.html")])
        self.assertEqual(code, 0)
        self.assertIn("template.html: 오류 0개 · 권고 0개", text)

    def test_bad_report_findings(self):
        code, text = run([str(HERE / "bad_report.html")])
        self.assertEqual(code, 1)
        self.assertIn("오류 5개 · 권고 4개", text)
        errors = [line for line in text.splitlines() if "[오류]" in line]
        self.assertEqual(sorted(line.split("WCAG ")[1].split(" ")[0] for line in errors),
                         ["1.1.1", "1.4.3", "2.4.2", "2.4.4", "3.1.1"])
        self.assertNotIn("<p> 글자 대비 3.03", text)  # 24px 회색은 큰 글자 기준(3:1)으로 통과

    def test_large_text_threshold(self):
        ok = issues_of(PAGE.format('<p style="color:#949494; font-size:24px">큰 글자</p>'))
        bad = issues_of(PAGE.format('<p style="color:#949494; font-size:23px">거의 큰 글자</p>'))
        bold = issues_of(PAGE.format('<p style="color:#949494; font-size:19px; font-weight:bold">굵은 14pt 이상</p>'))
        self.assertEqual([i.sc for i in ok], [])
        self.assertEqual([i.sc for i in bad], ["1.4.3"])
        self.assertEqual([i.sc for i in bold], [])

    def test_background_is_inherited(self):
        found = issues_of(PAGE.format('<div style="background-color:#222222"><p style="color:#333333">어두운 배경에 어두운 글</p></div>'))
        self.assertEqual([i.sc for i in found], ["1.4.3"])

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
