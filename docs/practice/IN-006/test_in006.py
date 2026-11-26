"""IN-006 실습 시험 (python -m unittest -v test_in006). 임시 폴더의 가상 저장소만 쓴다(사용자 Git 설정은 읽지 않음)."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import envguard as eg
import scenario

HERE = Path(__file__).resolve().parent
TOOL = str(HERE / "envguard.py")


def tool(*args: str, env: dict | None = None) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", "-B", TOOL, *args], capture_output=True, env=env)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")


class Base(unittest.TestCase):
    def setUp(self):
        self.saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.saved)))
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        info = scenario.build(Path(self.tmp.name))
        self.repo, self.t = info["repo"], info["tokens"]

    def write(self, name: str, text: str) -> Path:
        p = self.repo / name
        p.write_text(text, encoding="utf-8")
        return p


class Scan(Base):
    def test_rules_detect_and_mask(self):
        t = self.t
        cfg = self.write("config.py", f'GITHUB_TOKEN = "{t["github"]}"\nPAT = "{t["github_pat"]}"\n'
                                      f'AWS_ACCESS_KEY_ID = "{t["aws_id"]}"\nkey = """{t["pem"]}"""\n'
                                      f'client = Client("{t["anthropic"]}")\nslack("{t["slack"]}")\nstripe("{t["stripe"]}")\n'
                                      f'gitlab("{t["gitlab"]}")\nsession = "{t["jwt"]}"\nblock = """{t["pgp"]}"""\n')
        code, out = tool("scan", str(cfg))
        self.assertEqual(code, 1)
        for rule in ("GitHub 토큰", "GitHub 세분화 토큰", "AWS 액세스 키 ID", "개인 키 머리글", "Anthropic API 키", "Slack 토큰",
                     "Stripe 키", "GitLab 개인 액세스 토큰", "JWT"):
            self.assertIn(rule, out)
        self.assertEqual(out.count("(개인 키 머리글)"), 2)  # PEM·PGP 둘 다, 머리글 글자는 보이지 않음
        for raw, shown in ((t["github"], "ghp_…"), (t["github_pat"], "github_pat_…"), (t["aws_id"], "AKIA…"),
                           (t["anthropic"], "sk-ant-…"), (t["slack"], "xoxb-…"), (t["stripe"], "sk_live_…"),
                           (t["gitlab"], "glpat-…"), (t["jwt"], "eyJ…")):
            self.assertNotIn(raw, out)
            self.assertNotIn(raw[len(shown) - 1:][:6], out)  # 접두어 뒤의 글자는 한 글자도 보이지 않음
            self.assertIn(shown, out)  # 공개된 접두어만

    def test_names_json_defaults_and_hidden_values(self):
        t = self.t
        v, pw = t["api_key"], t["db_password"]
        lines = [f'{{"api_key": "{v}"}}', f"cfg = {{'password': '{v}'}}", f'API_KEY = os.getenv("API_KEY", "{v}")',
                 f"pw = os.environ.get('DB_PASSWORD', '{v}')", f"const k = process.env.API_TOKEN || '{v}'",
                 f"DB_PASS={pw}", f"MYSQL_PWD={v}", f"DATABASE_URL=postgres://app:{t['url_password']}@db:5432/x",
                 f"Authorization: Bearer {t['bearer']}",
                 f'const k = process.env["API_KEY"] || "{v}"', f"const s = process.env['DB_PASSWORD'] ?? '{v}'",
                 f"key = os.environ.get('API_KEY', default='{v}')", f'key = os.getenv("API_KEY") or "{v}"']
        for line in lines:
            with self.subTest(line=line[:20]):
                self.assertEqual(len(eg.find_secrets(line)), 1, line[:20])
        negatives = ['API_KEY = os.getenv("API_KEY")', 'API_KEY = os.getenv("API_KEY", "")', '{"api_key": "<your key>"}',
                     'key = os.getenv("API_KEY") or ""', "key = os.environ.get('API_KEY', default=None)",
                     'const k = process.env["API_KEY"] || "changeme"', 'name = os.getenv("USER_NAME") or "Some_Long_Name_x9"',
                     "postgres://user:password@localhost/db", "Authorization: Bearer $TOKEN", 'author = "Some Person Name"']
        self.assertEqual([eg.find_secrets(n) for n in negatives], [[]] * len(negatives))
        cfg = self.write("settings.json", "\n".join(lines) + "\n")
        code, out = tool("scan", str(cfg))
        self.assertEqual(code, 1)
        self.assertEqual(out.count("(값 숨김 #"), len(lines))
        for raw in (v, pw, t["url_password"], t["bearer"]):
            self.assertNotIn(raw[:4], out)  # 앞 글자도 보이지 않음(실행마다 바뀌는 HMAC 표시만)
        rnd = t["api_key"][:16]
        for tok in ("xw" + "fp-" + rnd, "xo" + "xe." + "xapp-" + rnd):  # Slack 워크플로·회전 앱 토큰(실행할 때 이어 붙임)
            self.assertEqual([r for _, r, _ in eg.find_secrets(f"T = '{tok}'")], ["Slack 토큰"])

    def test_utf16_big_binary_reported(self):
        d = self.repo / "mixed"
        d.mkdir()
        (d / "ps51.env").write_bytes("\ufeff".encode("utf-16-le") + f"API_KEY={self.t['api_key']}\r\n".encode("utf-16-le"))
        (d / "big.js").write_bytes(b"x" * (1024 * 1024 + 1))
        (d / "blob.bin").write_bytes(b"\0\1\2" * 10)
        code, out = tool("scan", str(d))
        self.assertEqual(code, 1)  # UTF-16(BOM)으로 쓴 .env도 읽어서 잡음
        self.assertIn("ps51.env:1", out)
        self.assertIn("2개 건너뜀", out)
        self.assertIn("1 MiB 초과 1", out)
        self.assertIn("바이너리(NUL 포함) 1", out)

    def test_placeholders_and_references_not_flagged(self):
        text = ("API_KEY=<여기에 API 키>\nDB_PASSWORD=changeme\nTOKEN=${TOKEN}\nSECRET_KEY=\n"  # envguard: allow
                "api_key = os.environ[\"API_KEY\"]\npassword = os.getenv('DB_PASSWORD')\n"
                f"DEMO_TOKEN={self.t['api_key']}  # envguard: allow\n")
        self.assertEqual(eg.find_secrets(text), [])
        self.assertEqual(len(eg.find_secrets(f"API_KEY={self.t['api_key']}\n")), 1)
        code, out = tool("check-env", "--example", str(self.repo / ".env.example"), "--env", str(self.repo / ".env"),
                         "--repo", str(self.repo))
        self.assertEqual((code, out.strip()), (0, "문제 없음"))
        self.write(".env.example", f"API_KEY={self.t['api_key']}\nDB_URL=x\nDB_PASSWORD=changeme\n")
        code, out = tool("check-env", "--example", str(self.repo / ".env.example"), "--env", str(self.repo / ".env"),
                         "--repo", str(self.repo))
        self.assertEqual(code, 1)
        self.assertIn("예시 파일은 커밋되므로", out)

    def test_staged_scans_index_not_worktree(self):
        self.write("config.py", f'GITHUB_TOKEN = "{self.t["github"]}"\n')
        scenario.git(self.repo, "add", "config.py")
        self.write("config.py", 'import os\nGITHUB_TOKEN = os.environ["GITHUB_TOKEN"]\n')  # 작업 트리만 고침
        code, out = tool("scan", "--staged", "--repo", str(self.repo))
        self.assertEqual(code, 1, out)  # 커밋될 것은 인덱스의 판
        scenario.git(self.repo, "add", "config.py")
        self.write("config.py", f'GITHUB_TOKEN = "{self.t["github"]}"\n')  # 이번엔 작업 트리에만 토큰
        code, out = tool("scan", "--staged", "--repo", str(self.repo))
        self.assertEqual(code, 0, out)


class Hook(Base):
    def test_pre_commit_blocks_no_verify_bypasses_history_remembers(self):
        self.assertEqual(tool("install-hook", "--repo", str(self.repo))[0], 0)
        head = scenario.git(self.repo, "rev-parse", "HEAD").stdout.strip()
        self.write("config.py", f'GITHUB_TOKEN = "{self.t["github"]}"\n')
        scenario.git(self.repo, "add", "config.py")
        blocked = scenario.git(self.repo, "commit", "-m", "설정", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertEqual(scenario.git(self.repo, "rev-parse", "HEAD").stdout.strip(), head)  # 커밋이 생기지 않음
        bypass = scenario.git(self.repo, "commit", "--no-verify", "-q", "-m", "설정(검사 건너뜀)", check=False)
        self.assertEqual(bypass.returncode, 0)  # 훅은 건너뛸 수 있다
        self.write("config.py", 'import os\nGITHUB_TOKEN = os.environ["GITHUB_TOKEN"]\n')
        scenario.git(self.repo, "commit", "-q", "-am", "토큰 제거")  # 훅 통과
        self.assertEqual(tool("scan", str(self.repo / "config.py"))[0], 0)  # 지금 파일에는 없음
        code, out = tool("scan", "--history", "--repo", str(self.repo))
        self.assertEqual(code, 1)  # 지운 뒤에도 이력에는 남아 있음
        self.assertIn("GitHub 토큰", out)


class InstallHook(Base):
    def test_existing_hook_is_kept(self):
        hooks = self.repo / ".git" / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        other = hooks / "pre-commit"
        other.write_text("#!/bin/sh\n# 팀의 형식 검사 훅\nexit 0\n", encoding="utf-8", newline="\n")
        code, out = tool("install-hook", "--repo", str(self.repo))
        self.assertEqual(code, 2, out)  # 다른 훅은 덮어쓰지 않음
        self.assertIn("팀의 형식 검사 훅", other.read_text(encoding="utf-8"))
        code, out = tool("install-hook", "--repo", str(self.repo), "--force")
        self.assertEqual(code, 0, out)
        self.assertIn("팀의 형식 검사 훅", (hooks / "pre-commit.bak").read_text(encoding="utf-8"))  # 옮겨 둠
        self.assertIn(eg.MARK, other.read_text(encoding="utf-8"))
        self.assertEqual(tool("install-hook", "--repo", str(self.repo))[0], 0)  # 내 훅 위에는 다시 설치 가능


class EnvFiles(Base):
    def check(self) -> tuple[int, str]:
        return tool("check-env", "--example", str(self.repo / ".env.example"), "--env", str(self.repo / ".env"),
                    "--repo", str(self.repo))

    def test_check_env(self):
        self.write(".env", f"API_KEY={self.t['api_key']}\nDB_PASSWORD=\nEXTRA=1\n")  # envguard: allow
        code, out = self.check()
        self.assertEqual(code, 1)
        for part in ("DB_URL가 없음", "DB_PASSWORD 값이 비어 있음", "EXTRA는 .env.example에 없음"):
            self.assertIn(part, out)
        self.write(".env", f"API_KEY={self.t['api_key']}\nDB_URL=x\nDB_PASSWORD=p\n")
        self.write(".gitignore", "__pycache__/\n")
        self.assertIn(".gitignore에 없음", self.check()[1])
        self.write(".gitignore", ".env\n.env.*\n!.env.example\n")
        scenario.git(self.repo, "add", "-f", ".env")
        scenario.git(self.repo, "commit", "-q", "-m", "실수로 .env 커밋")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("이미 Git에 추적되고 있음", out)  # .gitignore가 있어도 추적 중이면 소용없음
        self.assertIn("먼저 값을 폐기·회전하고", out)  # 순서: 회전이 먼저
        scenario.git(self.repo, "rm", "-q", "--cached", ".env")
        self.assertEqual(self.check()[0], 0)

    def test_run_merges_env_and_only_limits(self):
        probe = "import os; print(len(os.environ.get('API_KEY', '')), 'PATH' in os.environ, 'PARENT_TOKEN' in os.environ)"
        env = {**os.environ, "PARENT_TOKEN": "부모의 비밀"}
        code, out = tool("run", "--env", str(self.repo / ".env"), "--", sys.executable, "-c", probe, env=env)
        self.assertEqual((code, out.split()), (0, ["32", "True", "True"]))  # 현재 환경 + .env
        code, out = tool("run", "--env", str(self.repo / ".env"), "--only", "API_KEY", "--", sys.executable, "-c", probe, env=env)
        self.assertEqual((code, out.split()), (0, ["32", "True", "False"]))  # 지정한 키와 시스템 변수만

    def test_parse_env_formats_and_errors(self):
        env = eg.parse_env('export A=1\nB="두 줄\\n값"  # 주석\nC=\'$HOME 그대로\'\n# 주석\nD = 공백 \nP=abc#123\nQ=abc #주석\n')
        self.assertEqual(env, {"A": "1", "B": "두 줄\n값", "C": "$HOME 그대로", "D": "공백", "P": "abc#123", "Q": "abc"})
        bad = self.write(".env.bad", f"API_KEY {self.t['api_key']}\n")
        code, out = tool("run", "--env", str(bad), "--", sys.executable, "-c", "pass")
        self.assertEqual(code, 2)
        self.assertIn("1번째 줄", out)
        self.assertNotIn(self.t["api_key"], out)  # 잘못된 줄의 값도 출력하지 않음


if __name__ == "__main__":
    unittest.main()
