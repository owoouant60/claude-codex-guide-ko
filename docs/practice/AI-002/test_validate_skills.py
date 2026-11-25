"""validate_skills.py 단위 테스트 (python -m unittest -v test_validate_skills)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import validate_skills as vs

HERE = Path(__file__).resolve().parent
GOOD_BODY = "\n".join(f"## {s}\n내용" for s in vs.REQUIRED_SECTIONS)


def make(root: Path, folder: str, frontmatter: str, body: str = GOOD_BODY) -> Path:
    d = root / folder
    d.mkdir(parents=True)
    p = d / "SKILL.md"
    p.write_text(frontmatter + "\n" + body + "\n", encoding="utf-8")
    return p


def levels(findings):
    return [(f.level, f.message) for f in findings]


class Library(unittest.TestCase):
    def test_bundled_library_is_clean(self):
        self.assertEqual(vs.main([str(HERE / "skills"), "--strict"]), 0)


class NameRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def assertError(self, folder, fm, fragment):
        f = vs.check_skill(make(self.root, folder, fm))
        self.assertTrue(any(x.level == "ERROR" and fragment in x.message for x in f), levels(f))

    def test_uppercase(self):
        self.assertError("PDF-Tools", "---\nname: PDF-Tools\ndescription: x\n---", "소문자")

    def test_consecutive_hyphen(self):
        self.assertError("pdf--tools", "---\nname: pdf--tools\ndescription: x\n---", "연속")

    def test_leading_hyphen(self):
        self.assertError("-pdf", "---\nname: -pdf\ndescription: x\n---", "시작")

    def test_folder_mismatch(self):
        self.assertError("pdf-tools", "---\nname: pdf-helper\ndescription: x\n---", "폴더 이름")

    def test_too_long_name(self):
        n = "a" * 65
        self.assertError(n, f"---\nname: {n}\ndescription: x\n---", "길이")

    def test_missing_description(self):
        self.assertError("no-desc", "---\nname: no-desc\n---", "description이 없습니다")

    def test_description_too_long(self):
        self.assertError("long-desc", "---\nname: long-desc\ndescription: " + "가" * 1025 + "\n---", "최대 1024자")

    def test_frontmatter_not_on_first_line(self):
        self.assertError("late-fm", "\n---\nname: late-fm\ndescription: x\n---", "첫 줄")


class LibraryRules(unittest.TestCase):
    def test_missing_sections_and_extension_field(self):
        with tempfile.TemporaryDirectory() as d:
            p = make(Path(d), "half", "---\nname: half\ndescription: x\ndisable-model-invocation: true\n---", "## 배경\n## 목표")
            f = vs.check_skill(p)
            self.assertTrue(any(x.level == "WARN" and "제약" in x.message for x in f), levels(f))
            self.assertTrue(any(x.level == "WARN" and "disable-model-invocation" in x.message for x in f), levels(f))
            self.assertFalse(any(x.level == "ERROR" for x in f), levels(f))


if __name__ == "__main__":
    unittest.main()
