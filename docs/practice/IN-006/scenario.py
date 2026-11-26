"""IN-006 실습용 가상 프로젝트 만들기 (MIT — docs/practice/LICENSE).

토큰·키 모양의 값은 저장소에 문자열로 두지 않고, 실행할 때 시드를 고정한 난수로 만든다(저장소 자체가 비밀 검사에 걸리지 않게).
만든 값은 어디에서도 쓸 수 없는 가짜다. Git은 사용자 설정을 읽지 않게 격리한다(빈 전역 설정, 시스템 설정 끔, 가상의 작성자).
"""
from __future__ import annotations

import os
import random
import string
import subprocess
from pathlib import Path


def fake_tokens(seed: int = 7) -> dict[str, str]:
    rng = random.Random(seed)
    alnum = string.ascii_letters + string.digits
    return {
        "github": "gh" + "p_" + "".join(rng.choices(alnum, k=36)),
        "github_pat": "github" + "_pat_" + "".join(rng.choices(alnum + "_", k=40)),
        "aws_id": "AK" + "IA" + "".join(rng.choices(string.ascii_uppercase + string.digits, k=16)),
        "api_key": "".join(rng.choices(alnum, k=32)),
        "db_password": "".join(rng.choices(alnum + "!@#%", k=20)),
        "pem": "-----BEGIN " + "PRIVATE KEY-----",
        "pgp": "-----BEGIN " + "PGP PRIVATE " + "KEY BLOCK-----",
        "anthropic": "sk-" + "ant-" + "api03-" + "".join(rng.choices(alnum, k=40)),
        "slack": "xo" + "xb-" + "".join(rng.choices(string.digits, k=12)) + "-" + "".join(rng.choices(alnum, k=24)),
        "stripe": "sk_" + "live_" + "".join(rng.choices(alnum, k=24)),
        "gitlab": "gl" + "pat-" + "".join(rng.choices(alnum, k=20)),
        "jwt": "ey" + "J" + "".join(rng.choices(alnum, k=20)) + ".ey" + "J" + "".join(rng.choices(alnum, k=20)) + "."
               + "".join(rng.choices(alnum, k=24)),
        "url_password": "".join(rng.choices(alnum, k=14)),
        "bearer": "".join(rng.choices(alnum, k=30)),
    }


def isolate_git(folder: Path) -> dict[str, str]:
    empty = folder / "empty.gitconfig"
    empty.write_bytes(b"")
    env = {"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "GIT_AUTHOR_NAME": "실습 작성자", "GIT_AUTHOR_EMAIL": "author@example.invalid",
           "GIT_COMMITTER_NAME": "실습 작성자", "GIT_COMMITTER_EMAIL": "author@example.invalid"}
    os.environ.update(env)
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def build(base: Path) -> dict:
    """base/repo: 커밋 1개(앱 코드·.gitignore·.env.example)와 아직 커밋하지 않은 .env."""
    isolate_git(base)
    t = fake_tokens()
    repo = base / "repo"
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    (repo / "app.py").write_text(
        "import os\n\nAPI_KEY = os.environ[\"API_KEY\"]  # 환경 변수에서 읽음\n"
        "DB_URL = os.getenv(\"DB_URL\", \"sqlite:///local.db\")\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".env\n.env.*\n!.env.example\n__pycache__/\n", encoding="utf-8")
    (repo / ".env.example").write_text(
        "# 이 파일은 커밋한다 — 이름만 적고 값은 자리표시자\nAPI_KEY=<여기에 API 키>\nDB_URL=sqlite:///local.db\n"
        "DB_PASSWORD=changeme\n", encoding="utf-8")
    (repo / ".env").write_text(
        f"# 이 파일은 커밋하지 않는다\nAPI_KEY={t['api_key']}\nDB_URL=sqlite:///local.db\nDB_PASSWORD=\"{t['db_password']}\"\n",
        encoding="utf-8")
    git(repo, "add", "app.py", ".gitignore", ".env.example")
    git(repo, "commit", "-q", "-m", "앱 뼈대와 .env.example")
    return {"repo": repo, "tokens": t}
