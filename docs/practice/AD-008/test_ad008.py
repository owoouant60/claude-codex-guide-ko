"""AD-008 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_ad008

Claude Code·Codex는 부르지 않는다. 임시 폴더에 가짜 저장소·홈 폴더를 만들어 규칙만 확인한다.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import skillcheck as sc

HERE = Path(__file__).resolve().parent
S = HERE / "samples"


def write_skill(folder: Path, front: str, body: str = "본문\n") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(f"---\n{front}\n---\n{body}", encoding="utf-8")
    return folder


def codes(skill) -> dict[str, str]:
    return {f.code: f.level for f in skill.findings}


class Frontmatter(unittest.TestCase):
    def test_parse_subset(self):
        text = ("---\nname: a-b\ndescription: '쓸 때: ''따옴표'''\nlicense: \"MIT\"\nlong: |\n  첫 줄\n  둘째 줄\nfold: >\n  한\n  줄\n"
                "tools: [Read, Grep]\nlist:\n  - x\n  - y\nmetadata:\n  version: \"1.0\"\n  owner: team\nflag: false\n# 주석\n---\n본문")
        meta, body, start = sc.parse_frontmatter(text)
        self.assertEqual(meta["description"], "쓸 때: '따옴표'")
        self.assertEqual((meta["license"], meta["long"], meta["fold"]), ("MIT", "첫 줄\n둘째 줄\n", "한 줄\n"))  # | > 는 끝 줄바꿈 하나(표준 YAML)
        self.assertEqual((meta["tools"], meta["list"], meta["metadata"], meta["flag"]),
                         (["Read", "Grep"], ["x", "y"], {"version": "1.0", "owner": "team"}, False))
        self.assertEqual((body, start), ("본문", 21))
        for bad in ("name: a\n---\n", "---\nname: a\n", "---\nname: a\nname: b\n---\n", "---\n\tname: a\n---\n",
                    "---\n이름 없음\n---\n", "---\nname: 'a\n---\n", "---\nname: a\n  이어짐\n---\n"):
            with self.assertRaises(sc.InputError, msg=bad):
                sc.parse_frontmatter(bad)

    def test_values_standard_yaml_rejects(self):
        # 검토 M-1: PyYAML·npm yaml이 읽지 못하는 값(Claude Code는 이때 필드 없이 읽음 - 문서)
        for desc in ("Deploys the app. Use when: the user says deploy", "*Important* deploy helper", "`deploy` helper",
                     "@team deploy helper", "Ends with:", "& anchor", "!tag value"):
            with self.assertRaises(sc.InputError, msg=desc) as cx:
                sc.parse_frontmatter(f"---\nname: d\ndescription: {desc}\ndisable-model-invocation: true\n---\n")
            self.assertIn("따옴표로 감쌀 것", str(cx.exception))
        for desc in ("'Deploys the app. Use when: the user says deploy'", '"Use when: deploy"', "10:30 회의 정리", "a:b 꼴의 값"):
            meta, _, _ = sc.parse_frontmatter(f"---\nname: d\ndescription: {desc}\ndisable-model-invocation: true\n---\n")
            self.assertIs(meta["disable-model-invocation"], True, desc)  # 따옴표로 감싸거나 ': '가 없으면 읽힘

    def test_only_listed_forms(self):
        # 검토 R-1: PyYAML·npm yaml이 둘 다 거부하는데 통과하던 꼴 7가지 - 읽을 꼴만 받고 나머지는 형식 오류
        rejected = {
            "N1 둘째 단계 줄의 탭 들여쓰기": "metadata:\n\tversion: '1'",
            "N4 블록 줄이 첫 줄보다 덜 들여써짐": "description: |\n    첫 줄\n  둘째 줄",
            "N6 콜론 뒤 빈칸 없음": "disable-model-invocation:true",
            "N7 작은따옴표 안의 '": "description: 'It's a deploy helper.'",
            "N8 큰따옴표 안의 \"": 'description: "Say "deploy" to use."',
            "N9 콜론 뒤 탭": "description: Use when:\tdeploying",
            "N10 '- '로 시작": "description: - deploy helper",
        }
        for label, line in rejected.items():
            with self.assertRaises(sc.InputError, msg=label) as cx:
                sc.parse_frontmatter(f"---\nname: d\n{line}\n---\n")
            self.assertIn("번째 줄", str(cx.exception), label)
        with self.assertRaises(sc.InputError) as cx:
            sc.parse_frontmatter("---\ndescription: 'It's a deploy helper.'\n---\n")
        self.assertIn("''로 두 번", str(cx.exception))  # 작은따옴표 안의 '는 ''
        # 표준 YAML이 글자가 아닌 값으로 읽는 따옴표 없는 값, 이 도구가 읽지 않는 블록 꼴
        for line in ("metadata:\n  version: 1.0", "metadata:\n  updated: 2026-11-29", "description: yes", "description: ~",
                     "description: >\n  첫 줄\n    더 들여씀", "description: |+\n  줄", "metadata:\n  a: x\n   b: y",
                     "description: 보이지\u200b않는 글자"):
            with self.assertRaises(sc.InputError, msg=line):
                sc.parse_frontmatter(f"---\nname: d\n{line}\n---\n")
        meta, _, _ = sc.parse_frontmatter("---\nname: -good\ndescription: 'It''s a deploy helper. Say \"deploy\".'\n"
                                          "when_to_use: \"Say \\\"deploy\\\" to use.\"\nnote: |\n  첫 줄\n    더 들여씀\n---\n")
        self.assertEqual((meta["name"], meta["description"], meta["when_to_use"], meta["note"]),
                         ("-good", 'It\'s a deploy helper. Say "deploy".', 'Say "deploy" to use.', "첫 줄\n  더 들여씀\n"))


class Lint(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def lint(self, folder, front, body="본문\n"):
        return sc.lint(sc.load_skill(write_skill(self.t / folder, front, body)))

    def test_name_rules(self):
        ok = "description: 정리할 때 쓴다"
        self.assertEqual(self.lint("good-name", "name: good-name\n" + ok).warnings, 0)
        for name in ("Good-Name", "good_name", "-good", "good-", "good--name", "a" * 65):
            self.assertIn("name-chars" if len(name) <= 64 else "name-length", codes(self.lint(name, f"name: {name}\n" + ok)), name)
        self.assertIn("name-dir", codes(self.lint("folder-a", "name: folder-b\n" + ok)))
        self.assertIn("name-missing", codes(self.lint("no-name", ok)))

    def test_description_and_fields(self):
        c = codes(self.lint("d1", "name: d1"))
        self.assertEqual(c.get("description-missing"), "경고")
        self.assertIn("description-length", codes(self.lint("d2", "name: d2\ndescription: " + "가" * 1025)))
        self.assertIn("listing-cap", codes(self.lint("d3", "name: d3\ndescription: " + "가" * 1000 + "\nwhen_to_use: " + "나" * 600)))
        self.assertEqual(codes(self.lint("d4", "name: d4\ndescription: 릴리스 노트 초안"))["description-when"], "참고")
        c = codes(self.lint("f1", "name: f1\ndescription: 쓸 때\ncontext: fork\ndisable-model-invokation: true\ncompatibility: " + "x" * 501
                            + "\nmetadata:\n  reviewed: true"))
        self.assertEqual((c["claude-only"], c["unknown-field"], c["compatibility-length"], c["metadata-type"]), ("참고", "경고", "경고", "경고"))

    def test_body_references_and_safety(self):
        (self.t / "r1" / "references").mkdir(parents=True)
        (self.t / "r1" / "references" / "ok.md").write_text("x", encoding="utf-8")
        (self.t / "r1" / "references" / "deep").mkdir()
        (self.t / "r1" / "references" / "deep" / "x.md").write_text("x", encoding="utf-8")
        body = ("[ok](references/ok.md) [앵커](references/ok.md#a) [웹](https://example.com) [abs](C:/x/y.md) [up](../z.md) "
                "[none](references/none.md) [deep](references/deep/x.md) [home](~/n.md)\n- !`git status`\n$ARGUMENTS\n")
        c = codes(self.lint("r1", "name: r1\ndescription: 쓸 때\nallowed-tools: Bash(git status *) Read", body))
        self.assertEqual({k: v for k, v in c.items() if k.startswith(("ref", "inject", "arg", "allowed"))},
                         {"ref-absolute": "경고", "ref-outside": "경고", "ref-missing": "경고", "ref-deep": "참고", "inject": "참고",
                          "argument-hint": "참고"})
        self.assertIn("allowed-tools-broad", codes(self.lint("r2", "name: r2\ndescription: 쓸 때\nallowed-tools: Read Bash")))
        self.assertIn("allowed-tools-broad", codes(self.lint("r3", "name: r3\ndescription: 쓸 때\nallowed-tools:\n  - Bash")))
        self.assertIn("body-long", codes(self.lint("r4", "name: r4\ndescription: 쓸 때", "줄\n" * 501)))
        block = "- 상태: !`git branch --show-current`\n```!\ngit status --short\n\ngit log -1 --oneline\n```\n```bash\necho 보통 코드\n```\n"
        inject = next(f.message for f in self.lint("r5", "name: r5\ndescription: 쓸 때", block).findings if f.code == "inject")
        self.assertIn("명령 3개: git branch --show-current, git status --short, git log -1 --oneline", inject)  # 검토 L-1: ```! 블록도

    def test_samples(self):
        good = sc.lint(sc.load_skill(S / "good" / "release-notes"))
        bad = sc.lint(sc.load_skill(S / "bad" / "release_notes"))
        claude = sc.lint(sc.load_skill(S / "claude-only" / "deploy-check"))
        self.assertEqual((good.findings, bad.warnings, claude.warnings), ([], 9, 0))


class Discover(unittest.TestCase):
    def test_where_each_tool_looks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            repo, home = t / "repo", t / "home"
            front = "description: 쓸 때"
            write_skill(repo / ".claude" / "skills" / "deploy", "name: deploy\n" + front)
            write_skill(home / ".claude" / "skills" / "deploy", "name: deploy\n" + front)
            write_skill(repo / "apps" / ".claude" / "skills" / "web-only", "name: web-only\n" + front)
            write_skill(repo / "apps" / "web" / ".claude" / "skills" / "deep", "name: deep\n" + front)
            write_skill(t / ".claude" / "skills" / "outside", "name: outside\n" + front)  # 저장소 밖(부모) — 읽지 않음
            write_skill(repo / ".agents" / "skills" / "deploy", "name: deploy\n" + front)
            write_skill(repo / "apps" / ".agents" / "skills" / "deploy", "name: deploy\n" + front)
            write_skill(repo / "apps" / "web" / ".agents" / "skills" / "below", "name: below\n" + front)  # cwd 아래 — Codex는 읽지 않음
            write_skill(home / ".agents" / "skills" / "mine", "name: mine\n" + front)
            r = sc.discover(repo / "apps", repo, home)
            claude = {(n, scope) for n, scope, _, _ in r["claude"]}
            self.assertEqual(claude, {("deploy", "개인"), ("deploy", "프로젝트"), ("web-only", "프로젝트"), ("deep", "중첩")})
            codex = sorted((n, scope) for n, scope, _, _ in r["codex"])
            self.assertEqual(codex, [("deploy", "REPO"), ("deploy", "REPO"), ("mine", "USER")])
            self.assertTrue(any("개인 쪽이 쓰임" in n for n in r["notes"]))
            self.assertTrue(any("Codex: 'deploy' - 2곳" in n for n in r["notes"]))
            self.assertEqual(sc.discover(repo, repo, None)["claude"][0][1], "프로젝트")  # 시작 폴더 자신은 중첩이 아님
            with self.assertRaises(sc.InputError):
                sc.discover(t, repo, home)
            many = repo / ".agents" / "skills"
            for i in range(9):
                write_skill(many / f"s{i}", f"name: s{i}\ndescription: 쓸 때 " + "가" * 1000)
            self.assertTrue(any("기본 한도 8000자" in n for n in sc.discover(repo, repo, None)["notes"]))


class Sync(unittest.TestCase):
    def test_two_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for base in (".claude", ".agents"):
                shutil.copytree(S / "good" / "release-notes", repo / base / "skills" / "release-notes")
            self.assertEqual(sc.sync_check(repo), [])
            (repo / ".agents" / "skills" / "release-notes" / "references" / "style.md").write_text("바뀜", encoding="utf-8")
            shutil.copytree(S / "claude-only" / "deploy-check", repo / ".claude" / "skills" / "deploy-check")
            self.assertEqual(sc.sync_check(repo), ["deploy-check: .claude/skills 에만 있음 - Codex는 이 스킬을 보지 못함",
                                                   "release-notes: 두 사본이 다름(references/style.md)"])


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sc.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_new_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_main("new", "weekly-report", tmp)[0], 0)
            code, out = self.run_main("lint", str(Path(tmp) / "weekly-report"))
            self.assertEqual((code, "판정: 경고 없음" in out), (0, True))  # 새 뼈대는 경고 없이 통과
            self.assertEqual(self.run_main("new", "weekly-report", tmp)[0], 2)  # 덮어쓰지 않음
            self.assertEqual(self.run_main("new", "Weekly_Report", tmp)[0], 2)
            self.assertEqual(self.run_main("lint", str(Path(tmp) / "없음"))[0], 2)
        code, out = self.run_main("lint", str(S / "bad" / "release_notes"), "--json")
        self.assertEqual((code, json.loads(out)["exit_code"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
