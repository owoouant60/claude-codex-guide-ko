"""AD-007 시험 (MIT — docs/practice/LICENSE). 실행: python -B -m unittest -v test_ad007"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import permcheck as pc

CTX = pc.Ctx("/c/work/app", "/c/Users/demo")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name: str, data) -> str:
        p = self.dir / name
        p.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return str(p)

    def settings(self, **scopes) -> pc.Settings:
        files = {s: self.write(f"{s}.json", {"permissions": perm}) for s, perm in scopes.items()}
        return pc.load_settings(files)

    def decide(self, st: pc.Settings, call: str) -> str:
        return pc.evaluate(call, st, CTX).decision


class Order(Base):
    def test_deny_then_ask_then_allow(self):
        st = self.settings(project={"allow": ["Bash(aws s3 ls)", "Bash(git push *)"], "ask": ["Bash(git push *)"],
                                    "deny": ["Bash(aws *)"]})
        v = pc.evaluate("Bash(aws s3 ls)", st, CTX)
        self.assertEqual((v.decision, v.rule), (pc.DENY, "Bash(aws *)"))  # 넓은 deny가 좁은 allow도 막음(문서의 예)
        self.assertEqual(self.decide(st, "Bash(git push origin main)"), pc.ASK)  # ask가 allow보다 먼저
        st = self.settings(project={"allow": ["Bash(git push *)"]})
        self.assertEqual(self.decide(st, "Bash(git push origin main)"), pc.ALLOW)
        st = self.settings(project={"allow": ["Read(src/**)", "Edit(src/**)"], "deny": ["Read(src/secret.txt)"],
                                    "ask": ["Edit(src/app.py)"]})
        self.assertEqual(self.decide(st, "Read(src/secret.txt)"), pc.DENY)  # 경로 규칙도 deny가 먼저
        self.assertEqual(self.decide(st, "Edit(src/app.py)"), pc.ASK)
        self.assertEqual(self.decide(st, "Read(src/main.py)"), pc.ALLOW)


class Bash(Base):
    def test_wildcards(self):
        table = [("npm run *", "npm run build", True), ("npm run *", "npm run test --watch", True), ("npm run *", "npm run", True),
                 ("npm run *", "npm install", False), ("ls *", "lsof", False), ("ls*", "lsof", True), ("ls:*", "ls -la", True),
                 ("ls *", "ls", True), ("git * main", "git push origin main", True), ("git * main", "git log", False),
                 ("npm run build", "npm run build", True), ("npm run build", "npm run build --prod", False)]
        for spec, cmd, want in table:
            self.assertEqual(pc.bash_match(spec, cmd), want, f"{spec} / {cmd}")

    def test_compound_and_nested(self):
        st = self.settings(project={"allow": ["Bash(safe-cmd *)"], "deny": ["Bash(rm *)"]})
        v = pc.evaluate("Bash(safe-cmd && other-cmd)", st, CTX)
        self.assertEqual(v.decision, pc.ASK)  # 앞 조각만 허용 → 전체는 허용이 아님(문서)
        self.assertIn("other-cmd", v.why)
        self.assertEqual(self.decide(st, "Bash(safe-cmd --check)"), pc.ALLOW)
        for cmd in ("echo hi && rm -rf build", "ls; rm x", "echo $(rm x)", 'echo "$(rm x)"', "echo `rm x`", "(cd a && rm b)",
                    "cat a | rm b", "echo a\nrm b"):
            self.assertEqual(self.decide(st, f"Bash({cmd})"), pc.DENY, cmd)  # 조각 하나라도 deny면 막힘
        self.assertEqual(self.decide(st, 'Bash(echo "a && rm b")'), pc.ALLOW)  # 따옴표 안은 한 조각(echo는 읽기 전용)
        self.assertEqual(pc.split_commands("npm test 2>&1 | head -n 5"), ["npm test 2>&1", "head -n 5"])  # 2>&1은 나누지 않음

    def test_read_only_and_file_targets(self):
        st = self.settings(project={"allow": ["Bash(npm test)"], "deny": ["Read(**/.env)", "Edit(**/.env)"]})
        for cmd in ("cat .env", "head -n 5 config/.env", "tail .env", "sed -n 1p .env", "grep KEY < .env", "FOO=1 cat .env",
                    "echo X=1 > .env", "echo X=1 | tee .env"):
            self.assertEqual(self.decide(st, f"Bash({cmd})"), pc.DENY, cmd)  # Read·Edit deny가 파일 명령·리디렉션에도
        self.assertEqual(self.decide(st, "Bash(cat README.md)"), pc.ALLOW)  # 읽기 전용 기본 명령
        self.assertEqual(self.decide(st, "Bash(ls -la)"), pc.ALLOW)
        self.assertEqual(self.decide(st, "Bash(python app.py)"), pc.ASK)  # 규칙 없음 → 셸 명령은 물음
        self.assertEqual(self.decide(st, "Bash(npm test | head -n 3)"), pc.ALLOW)  # 허용 규칙 + 읽기 전용 명령


class Paths(Base):
    def test_anchors_and_windows(self):
        cases = [("//c/**/.env", "user", "/c/work/app/a/.env", True), ("~/.zshrc", "user", "/c/Users/demo/.zshrc", True),
                 ("/src/**/*.ts", "project", "/c/work/app/src/a/b.ts", True), ("/src/**/*.ts", "user", "/c/work/app/src/a/b.ts", False),
                 ("/src/**/*.ts", "user", "/c/Users/demo/.claude/src/x.ts", True), (".env", "project", "/c/work/app/a/b/.env", True),
                 ("./.env", "project", "/c/work/app/.env", True), ("./.env", "project", "/c/work/app/a/.env", False),
                 ("src/*.py", "project", "/c/work/app/src/a/b.py", False), ("src/**", "project", "/c/work/app/src/a/b.py", True),
                 ("src/*.py", "project", "/c/work/app/src/b.py", True)]
        for spec, scope, target, want in cases:
            self.assertEqual(pc.path_match(pc.Rule("deny", spec, "Read", spec, scope), target, CTX), want, f"{spec} {scope} {target}")
        self.assertEqual(pc.to_posix(r"C:\Users\alice"), "/c/Users/alice")  # 문서의 예
        st = self.settings(user={"deny": ["Read(//c/**/.env)"]})
        self.assertEqual(self.decide(st, r"Read(C:\work\app\config\.env)"), pc.DENY)  # Windows 경로를 /c/… 로 바꿔 맞춤

    def test_defaults_without_rules(self):
        st = self.settings(project={})
        self.assertEqual(self.decide(st, "Read(src/a.py)"), pc.ALLOW)  # 작업 폴더 안 읽기는 묻지 않음
        self.assertEqual(self.decide(st, "Read(//c/other/x.txt)"), pc.ASK)
        self.assertEqual(self.decide(st, "Read(src/../../other.txt)"), pc.ASK)  # ..로 밖에 나가면 작업 폴더 밖
        self.assertEqual(self.decide(st, "Edit(src/a.py)"), pc.ASK)


class Web(Base):
    def test_webfetch_domains(self):
        st = self.settings(project={"allow": ["WebFetch(domain:docs.python.org)", "WebFetch(domain:*.example.com)"]})
        self.assertEqual(self.decide(st, "WebFetch(https://docs.python.org/3/)"), pc.ALLOW)
        self.assertEqual(self.decide(st, "WebFetch(https://DOCS.Python.org/x)"), pc.ALLOW)  # 호스트 이름은 대소문자 무시
        self.assertEqual(self.decide(st, "WebFetch(https://a.b.example.com/)"), pc.ALLOW)  # 하위 도메인 어디든
        self.assertEqual(self.decide(st, "WebFetch(https://example.com/)"), pc.ASK)  # *. 는 맨 도메인 자신이 아님
        self.assertEqual(self.decide(st, "WebFetch(https://evil.invalid/)"), pc.ASK)


class Merge(Base):
    def test_lists_merge_and_precedence(self):
        st = self.settings(user={"allow": ["Bash(npm run *)"], "defaultMode": "acceptEdits"},
                           project={"deny": ["Bash(npm run deploy *)"], "defaultMode": "plan"},
                           local={"allow": ["Bash(make *)"], "defaultMode": "default"})
        self.assertEqual(len(st.rules), 3)  # 목록은 합침(문서)
        v = pc.evaluate("Bash(npm run deploy prod)", st, CTX)
        self.assertEqual((v.decision, v.scope), (pc.DENY, "project"))
        self.assertEqual(self.decide(st, "Bash(npm run build)"), pc.ALLOW)  # 사용자 범위의 allow도 살아 있음
        self.assertEqual(st.default_mode, ("default", "local"))  # 하나만 쓰는 값은 로컬 > 프로젝트 > 사용자
        st = self.settings(user={"defaultMode": "acceptEdits"}, project={"defaultMode": "plan"})
        self.assertEqual(st.default_mode, ("plan", "project"))


class Lint(Base):
    def levels(self, st):
        return {(f.level, f.where.split(" ", 2)[-1] if " " in f.where else f.where) for f in pc.lint_claude(st, CTX)}

    def test_lint_claude(self):
        st = self.settings(project={"allow": ["Bash", "Bash(git * main)", "Bash(ls*)", "Bash(git *)", "Bash(curl https://api.example.com *)",
                                              "Read(/Users/alice/notes.txt)"],
                                    "deny": ["Bash(curl *)"], "defaultMode": "bypassPermissions"})
        found = pc.lint_claude(st, CTX)
        got = {(f.level, f.where) for f in found}
        for level, rule in [(pc.DANGER, "allow Bash"), (pc.WARN, "allow Bash(git * main)"), (pc.WARN, "allow Bash(ls*)"),
                            (pc.WARN, "allow Bash(git *)"), (pc.WARN, "allow Bash(curl https://api.example.com *)"),
                            (pc.NOTE, "deny Bash(curl *)"), (pc.WARN, "allow Read(/Users/alice/notes.txt)")]:
            self.assertIn((level, f"프로젝트 공유 {rule}"), got, rule)
        self.assertIn((pc.DANGER, "프로젝트 공유 defaultMode"), got)
        self.assertTrue(any(f.where.startswith("Read(") and f.level == pc.NOTE for f in found))  # .env deny 없음
        self.assertEqual(pc.exit_code(found), 1)
        st = self.settings(project={"allow": ["Bash(npm run test *)", "Bash(ls *)"], "deny": ["Read(**/.env)", "Bash(x("],
                                    "disableBypassPermissionsMode": "disable", "disableAutoMode": "disable"})
        found = pc.lint_claude(st, CTX)
        self.assertEqual([f.level for f in found], [pc.WARN])  # 깨진 규칙 하나만(.env deny 있음, ls *는 읽기 전용)
        self.assertIn("규칙 형식이 아님", found[0].message)
        self.assertEqual(pc.exit_code(found), 0)
        for mode, level in (("auto", pc.WARN), ("acceptEdits", pc.NOTE), ("dontAsk", pc.NOTE), ("plan", None)):
            st = self.settings(user={"defaultMode": mode})
            got = [f.level for f in pc.lint_claude(st, CTX) if f.where.endswith("defaultMode")]
            self.assertEqual(got, [level] if level else [], mode)  # auto는 분류기가 확인(사람이 아님) - 주의
        notes = [f.message for f in pc.lint_claude(self.settings(project={"deny": ["Read(**/.env)"]}), CTX)]
        self.assertTrue(any("disableAutoMode" in m for m in notes) and any("disableBypassPermissionsMode" in m for m in notes))


class Codex(Base):
    def test_lint_and_matrix(self):
        self.assertEqual([f.level for f in pc.lint_codex({"sandbox_mode": "read-only", "approval_policy": "untrusted"})], [pc.ERROR])
        self.assertIn("untrusted: 이 가이드가 확인한 값이 아님",
                      dict(pc.codex_matrix({"sandbox_mode": "read-only", "approval_policy": "untrusted"}))["작업 폴더 안 쓰기"])
        f = pc.lint_codex({"sandbox_mode": "danger-full-access", "approval_policy": "never"})
        self.assertEqual(f[0].level, pc.DANGER)
        self.assertIn("승인도 묻지 않음", f[0].message)
        f = pc.lint_codex({"sandbox_mode": "workspace-write", "approval_policy": "on-request",
                           "sandbox_workspace_write": {"network_access": True}})
        self.assertEqual([x.level for x in f], [pc.WARN])
        self.assertEqual([x.level for x in pc.lint_codex({"sandbox_mode": "workspace-write", "approval_policy": "on-failure"})], [pc.WARN])
        self.assertEqual(pc.lint_codex({"sandbox_mode": "workspace-write", "approval_policy": "on-request"}), [])
        m = dict(pc.codex_matrix({"sandbox_mode": "workspace-write", "approval_policy": "on-request"}))
        self.assertEqual((m["작업 폴더 안 쓰기"], m["작업 폴더의 .git 쓰기"], m["작업 폴더 밖 쓰기"], m["네트워크"]),
                         ("허용", "승인 요청", "승인 요청", "승인 요청"))  # .git은 쓰기 가능한 곳 안에서도 읽기 전용(문서)
        m = dict(pc.codex_matrix({"sandbox_mode": "workspace-write", "approval_policy": "never",
                                  "sandbox_workspace_write": {"network_access": True}}))
        self.assertEqual((m["네트워크"], m["작업 폴더의 .git 쓰기"]), ("허용", "막힘(묻지 않음)"))
        m = dict(pc.codex_matrix({"sandbox_mode": "read-only", "approval_policy": "on-request"}))
        self.assertEqual((m["작업 폴더 안 읽기"], m["작업 폴더 안 쓰기"]), ("허용", "승인 요청"))
        self.assertTrue(all(v.startswith("허용") for v in dict(pc.codex_matrix({"sandbox_mode": "danger-full-access"})).values()))


class Cli(Base):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pc.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes_json_and_input_errors(self):
        good = self.write("good.json", {"permissions": {"allow": ["Bash(npm run test *)"], "deny": ["Read(**/.env)"]}})
        base = ["claude", "--project", good, "--cwd", r"C:\work\app", "--home", r"C:\Users\demo"]
        code, out, _ = self.run_main(base + ["--call", "Bash(npm run test)", "--call", "Read(.env)", "--json"])
        data = json.loads(out)
        self.assertEqual((code, data["exit_code"]), (0, 0))
        self.assertEqual([v["decision"] for v in data["verdicts"]], [pc.ALLOW, pc.DENY])
        bad = self.write("bad.json", '{"permissions": {"allow": ["Bash(ls)",]}}')
        code, _, err = self.run_main(["claude", "--project", bad, "--cwd", ".", "--home", "."])
        self.assertEqual(code, 2)
        self.assertIn("JSON 형식 오류(1번째 줄", err)
        self.assertEqual(self.run_main(["claude", "--project", str(self.dir / "none.json"), "--cwd", ".", "--home", "."])[0], 2)
        self.assertEqual(self.run_main(["claude", "--cwd", ".", "--home", "."])[0], 2)  # 설정 파일 없음
        self.assertEqual(self.run_main(base + ["--call", "Bash(ls"])[0], 2)  # 도구 호출 형식 오류
        self.assertEqual(self.run_main(["codex", self.write("bad.toml", "sandbox_mode = \n")])[0], 2)
        code, out, _ = self.run_main(["codex", self.write("yolo.toml", 'sandbox_mode = "danger-full-access"\napproval_policy = "never"\n')])
        self.assertEqual(code, 1)
        self.assertIn("작업 폴더 밖 쓰기: 허용(샌드박스 없음)", out)


if __name__ == "__main__":
    unittest.main()
