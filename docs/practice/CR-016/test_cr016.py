"""CR-016 docaudit 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_cr016"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import time
import unittest
from pathlib import Path

import docaudit as da
import scenario


def audit_files(case: unittest.TestCase, files: dict[str, str | bytes], **kw) -> tuple[da.Auditor, list[da.Issue]]:
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    root = Path(tmp.name)
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_text(body, encoding="utf-8", newline="\n")
    a = da.Auditor(root, **kw)
    return a, a.run()


def rules(issues, file=None) -> list[str]:
    return [i.rule for i in issues if file is None or i.file == file]


class Slug(unittest.TestCase):
    def test_github_rules(self):
        cases = {
            "설치 방법": "설치-방법",
            "Python 3.11+ 설치 (Windows)": "python-311-설치-windows",
            "  Quick Start  ": "quick-start",
            "`docaudit` *사용법*": "docaudit-사용법",
            "[링크 글](x.md) 포함": "링크-글-포함",
            "설치 & 실행": "설치--실행",
            "snake_case 이름": "snake_case-이름",
            "C# 입문!": "c-입문",
            "설치 &amp; 실행": "설치--실행",
            "&lt;b&gt; 태그": "b-태그",
            "&#35;1 항목": "1-항목",
        }
        for heading, want in cases.items():
            self.assertEqual(da.slug(heading), want, heading)

    def test_headings_in_quotes_and_lists(self):
        text = "> ## 인용 제목\n- ## 목록 제목\n> - ## 둘 다\n1. # 번호 목록\n- 목록일 뿐\n> 인용일 뿐\n"
        self.assertEqual([h for _, h in da.headings(text)], ["인용 제목", "목록 제목", "둘 다", "번호 목록"])
        _, issues = audit_files(self, {"README.md": text + "[a](#인용-제목) [b](#목록-제목) [c](#둘-다) [d](#번호-목록) [e](#목록일-뿐)\n"})
        self.assertEqual([(i.rule, i.message.split(" ")[0]) for i in issues], [("missing-anchor", "#목록일-뿐")])

    def test_duplicates_get_numbers(self):
        heads = [(1, "설치"), (3, "설치"), (5, "설치"), (7, "설치 1")]
        self.assertEqual(da.anchors_for(heads), {"설치": 1, "설치-1": 3, "설치-2": 5, "설치-1-1": 7})


class Masking(unittest.TestCase):
    def test_fences_spans_and_unclosed(self):
        text = ("````md\n```\n[안](a.md)\n```\n````\n"   # 네 개짜리 펜스는 세 개짜리로 닫히지 않음
                "~~~\n[물결](b.md)\n~~~\n"
                "`[스팬](c.md)` `` a ` [두 겹](d.md) `` [밖](e.md)\n"
                "<!-- [주석](f.md) -->\n"
                "```\n[닫히지 않음](g.md)\n")
        block, unclosed = da.mask_blocks(text)
        masked = da.mask_code_spans(block)
        links, _, _ = da.find_links(text, masked)
        self.assertEqual([lk.dest for lk in links], ["e.md"])
        self.assertEqual(unclosed, [11])
        self.assertEqual(len(masked), len(text))
        self.assertEqual(masked.count("\n"), text.count("\n"))

    def test_front_matter_and_setext(self):
        text = "---\ntitle: '[x](fm.md)'\n---\n제목 하나\n=====\n\n- 목록\n---\n\n둘째 제목\n---\n"
        block, _ = da.mask_blocks(text)
        self.assertEqual(da.headings(block), [(4, "제목 하나"), (10, "둘째 제목")])
        self.assertEqual(da.find_links(text, block)[0], [])


class Links(unittest.TestCase):
    def test_inline_forms(self):
        text = ('[a](x.md "제목") [b](<공백 있는 이름.md>) [c](wiki/Foo_(bar).md) \\[d](no.md) '
                '[![그림](i.png)](big.png) [e]( y.md ) [빈]() [f](z.md\n"여러 줄 제목")')
        links, _, _ = da.find_links(text, text)
        got = [(lk.kind, lk.dest) for lk in links]
        self.assertEqual(got, [("inline", "x.md"), ("inline", "공백 있는 이름.md"), ("inline", "wiki/Foo_(bar).md"),
                               ("inline", "big.png"), ("image", "i.png"), ("inline", "y.md"), ("inline", ""),
                               ("inline", "z.md")])
        for lk in links:
            self.assertEqual(text[lk.pos:lk.pos + len(lk.dest)], lk.dest)

    def test_references(self):
        text = ("[가][Setup  Guide] [나][] [다] [라][없음] [체크] [마][]\n\n"
                "[setup guide]: first.md\n[SETUP GUIDE]: second.md\n[나]: <나 문서.md>\n[다]: 다.md '제목'\n[안 씀]: u.md\n")
        links, defs, dups = da.find_links(text, text)
        refs = [(lk.kind, lk.dest) for lk in links if lk.kind == "ref"]
        self.assertEqual(refs, [("ref", "setup guide"), ("ref", "나"), ("ref", "다"), ("ref", "없음"), ("ref", "마")])
        self.assertEqual(defs["setup guide"].dest, "first.md")
        self.assertEqual(defs["나"].dest, "나 문서.md")
        self.assertEqual([k for k, _ in dups], ["setup guide"])
        _, issues = audit_files(self, {"README.md": text, "first.md": "# 1\n", "나 문서.md": "# 나\n", "다.md": "# 다\n",
                                 "u.md": "# u\n", "second.md": "# 2\n"})
        got = sorted(rules(issues, "README.md"))
        self.assertEqual(got, ["duplicate-definition", "undefined-reference", "undefined-reference", "unused-definition"])

    def test_space_in_destination(self):
        files = {"README.md": ("[1](guide/설치 안내.md) [2](guide/설치 안내.md \"제목\") [3](없는 파일.md) [4](<guide/설치 안내.md>) "
                               "`[5](코드 안 공백.md)` [6](a.md) (괄호 속 글)\n"),
                 "guide/설치 안내.md": "# 설치\n", "a.md": "# a\n"}
        a, issues = audit_files(self, files)
        got = [(i.rule, i.suggestion) for i in issues if i.file == "README.md"]
        self.assertEqual(got, [("space-in-destination", "<guide/설치 안내.md>"), ("space-in-destination", "<guide/설치 안내.md>"),
                               ("space-in-destination", "<없는 파일.md>")])
        text, n = a.patch()
        self.assertEqual(n, 2)  # 파일이 있는 두 곳만 패치에 넣음
        self.assertIn("[1](<guide/설치 안내.md>)", text)

    def test_autolink_html_bare(self):
        text = ('<https://a.example/x> <mail@example.com> <a href="b.md">b</a> <img src="c.png" alt="c"> '
                'https://bare.example/path). [d](https://d.example/) `https://code.example/`')
        links, _, _ = da.find_links(text, da.mask_code_spans(text))
        got = [(lk.kind, lk.dest) for lk in links]
        self.assertEqual(got, [("autolink", "https://a.example/x"), ("html", "b.md"), ("html-img", "c.png"),
                               ("bare", "https://bare.example/path"), ("inline", "https://d.example/")])


class Files(unittest.TestCase):
    def test_case_backslash_absolute_outside_percent(self):
        files = {"README.md": ("[1](Guide/Intro.md) [2](guide\\intro.md) [3](C:\\Users\\x\\a.md) [4](file:///tmp/a.md) "
                               "[5](../out.md) [6](my%20doc.md) [7](<my doc.md>) [8](/guide/intro.md) [9](guide/intor.md) "
                               "[10](guide/) [11](guide/intro.md?plain=1)\n"),
                 "guide/intro.md": "# 소개\n", "my doc.md": "# 공백\n"}
        _, issues = audit_files(self, files)
        got = [(i.rule, i.suggestion) for i in issues if i.file == "README.md"]
        self.assertEqual(got, [("case-mismatch", "guide/intro.md"), ("backslash-path", "guide/intro.md"),
                               ("local-absolute-path", None), ("local-absolute-path", None), ("outside-root", None),
                               ("missing-file", "guide/intro.md (확인 필요)")])

    def test_anchors_cross_file(self):
        enc = "%EC%84%A4%EC%B9%98"  # '설치'
        files = {"README.md": (f"# 처음\n[a](doc.md#설치) [b](doc.md#{enc}) [c](doc.md#설치-1) [d](doc.md#Install) "
                               "[e](doc.md#없음) [f](#처음) [g](doc.md#직접-단-앵커) [h](code.py#L3) [i](#)\n"),
                 "doc.md": "# 설치\n\n## 설치\n\n## Install\n\n<a id=\"직접-단-앵커\"></a>\n",
                 "code.py": "print(1)\n"}
        _, issues = audit_files(self, files)
        got = [(i.rule, i.suggestion) for i in issues if i.file == "README.md"]
        self.assertEqual(got, [("anchor-case", "doc.md#install"), ("missing-anchor", None), ("fragment-unchecked", None)])

    def test_orphan_terms_and_alt(self):
        files = {"README.md": "# 처음\n[가이드](guide.md) Github와 `Github` 그리고 [Github](https://github.com/x) ![](a.png)\n",
                 "guide.md": "# 가이드\nclaude code는 Claude Code로. ClaudeCode는 틀림. [자기 자신](guide.md)\n",
                 "lonely.md": "# 혼자\n[자기](lonely.md)\n", "a.png": b"x", "docs/index.md": "# 색인\n"}
        _, issues = audit_files(self, files, terms=scenario.TERMS)
        self.assertEqual(rules(issues, "lonely.md"), ["orphan"])
        self.assertNotIn("orphan", rules(issues, "docs/index.md"))
        self.assertEqual([i.message.split("'")[1] for i in issues if i.rule == "term-variant"], ["Github", "Github", "claude code", "ClaudeCode"])
        self.assertIn("image-no-alt", rules(issues, "README.md"))

    def test_unicode_normalization_hint(self):
        import unicodedata
        nfd = unicodedata.normalize("NFD", "설치.md")
        _, issues = audit_files(self, {"README.md": "[a](설치.md)\n", nfd: "# 설치\n"})
        miss = [i for i in issues if i.rule == "missing-file"]
        self.assertEqual(len(miss), 1)
        self.assertIn("정규화(NFC·NFD)만 다름", miss[0].message)

    def test_bom_and_non_utf8(self):
        files = {"README.md": "\ufeff# 처음\n[b](b.md)\n".encode("utf-8"), "b.md": "# 비\n".encode("cp949")}
        a, issues = audit_files(self, files)
        self.assertEqual([(i.file, i.rule) for i in issues], [("b.md", "read-error")])
        self.assertEqual(a.docs["README.md"].anchors, {"처음": 1})


class External(unittest.TestCase):
    def test_statuses_with_local_server(self):
        with scenario.Site(slow_seconds=1.5) as site:
            files = {"README.md": scenario.links_doc(site)}
            t0 = time.monotonic()
            a, issues = audit_files(self, files, external=True, timeout=0.5, delay=0.2)
            elapsed = time.monotonic() - t0
            log = list(site.log)
        got = {i.message.split(" ")[0].rsplit(str(site.port), 1)[1]: (i.level, i.rule) for i in issues}
        self.assertEqual(got, {"/moved": ("warning", "external-moved"), "/perm308": ("warning", "external-moved"),
                               "/temp": ("info", "external-redirect"), "/gone": ("error", "external-broken"),
                               "/limited": ("warning", "external-unchecked"), "/private": ("warning", "external-unchecked"),
                               "/slow": ("warning", "external-unchecked")})
        moved = next(i for i in issues if "/moved" in i.message)
        self.assertEqual(moved.suggestion, site.url("/ok"))
        self.assertIn("Retry-After 120", next(i.message for i in issues if "/limited" in i.message))
        self.assertEqual(sum(1 for i in issues if "/gone" in i.message), 2)  # 두 곳에 썼지만 요청은 한 번
        self.assertEqual([m for _, m, p, _ in log if p == "/gone"], ["HEAD"])
        self.assertEqual([m for _, m, p, _ in log if p == "/nohead"], ["HEAD", "GET"])
        self.assertEqual({ua for *_, ua in log}, {da.UA})
        gaps = [b[0] - a_[0] for a_, b in zip(log, log[1:])]
        self.assertGreaterEqual(min(gaps), 0.15)  # 같은 호스트는 delay(0.2초)만큼 띄움(서버 쪽 시각이라 조금 여유)
        self.assertLess(elapsed, 10)

    def test_backoff_after_429_and_exclude_host(self):
        with scenario.Site() as site:
            doc = f"[a]({site.url('/limited')}) [b]({site.url('/ok')}) [c]({site.url('/gone')})\n"
            _, issues = audit_files(self, {"README.md": doc}, external=True, delay=0, max_retry_wait=5)
            asked = [p for _, _, p, _ in site.log]
        self.assertEqual(asked, ["/limited"])  # Retry-After 120초 > 5초 → 같은 호스트의 나머지는 묻지 않음
        self.assertEqual([i.rule for i in issues], ["external-unchecked"] * 3)
        self.assertIn("묻지 않음", issues[1].message)
        with scenario.Site() as site:
            doc = f"[a]({site.url('/limited-1')}) [b]({site.url('/ok')})\n"
            _, issues = audit_files(self, {"README.md": doc}, external=True, delay=0, max_retry_wait=5)
            log = list(site.log)
        self.assertEqual([p for _, _, p, _ in log], ["/limited-1", "/ok"])
        self.assertGreaterEqual(log[1][0] - log[0][0], 0.9)  # Retry-After 1초를 기다린 뒤 다음 주소
        self.assertEqual([i.rule for i in issues], ["external-unchecked"])
        with scenario.Site() as site:
            _, issues = audit_files(self, {"README.md": f"[a]({site.url('/ok')})\n"}, external=True, exclude_hosts=["127.0.0.1"])
            self.assertEqual(site.log, [])
        self.assertEqual([i.rule for i in issues], ["external-skipped"])

    def test_no_network_by_default(self):
        with scenario.Site() as site:
            _, issues = audit_files(self, {"README.md": scenario.links_doc(site)})
            self.assertEqual(site.log, [])
        self.assertEqual(issues, [])


class Cli(unittest.TestCase):
    def run_cli(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = da.main(list(args))
        return code, out.getvalue()

    def test_exit_codes_json_and_diff(self):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t)
            root = scenario.build(base)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            code, text = self.run_cli(str(root), "--terms", str(base / "terms.json"), "--diff", str(base / "fix.patch"))
            self.assertEqual(code, 1)
            self.assertIn("오류 7 · 경고 9 · 정보 1", text)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            patch = (base / "fix.patch").read_text(encoding="utf-8")
            self.assertIn("+[설치 안내](guide/설치.md)와 [사용법](guide/usage.md)", patch)
            self.assertIn("(#quick-start)", patch)
            code, text = self.run_cli(str(root), "--json")
            data = json.loads(text)
            self.assertEqual(data["summary"]["error"], 7)
            self.assertTrue(all("\\" not in i["file"] and ":" not in i["file"] for i in data["issues"]))
            code, text = self.run_cli(str(root), "--terms", str(base / "terms.json"), "--ignore-rule", "orphan",
                                      "--ignore-rule", "case-mismatch", "--diff", str(base / "fix2.patch"))
            self.assertIn("오류 6 · 경고 8 · 정보 1", text)
            self.assertIn("패치: 2곳", text)  # 뺀 규칙(case-mismatch)의 고침은 패치에도 넣지 않음
            self.assertNotIn("guide/usage.md)", (base / "fix2.patch").read_text(encoding="utf-8"))
            (root / "only-warn").mkdir()
            (root / "only-warn" / "README.md").write_text("# 처음\n![](x.png)\n", encoding="utf-8")
            (root / "only-warn" / "x.png").write_bytes(b"x")
            self.assertEqual(self.run_cli(str(root / "only-warn"))[0], 0)
            self.assertEqual(self.run_cli(str(root / "only-warn"), "--strict")[0], 1)
            self.assertEqual(self.run_cli(str(base / "없는 폴더"))[0], 2)
            (base / "bad.json").write_text('{"GitHub": "Github"}', encoding="utf-8")
            self.assertEqual(self.run_cli(str(root), "--terms", str(base / "bad.json"))[0], 2)


if __name__ == "__main__":
    unittest.main()
