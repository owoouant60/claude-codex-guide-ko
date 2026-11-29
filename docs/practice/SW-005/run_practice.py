"""SW-005 실습 실행기: 단위 테스트 → 28장면 시연(127.0.0.1, 가짜 시계) → 비밀번호 해시 꼴 → 관리자 만들기(환경 변수)와
입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
DB는 임시 폴더에만 만든다. 비밀번호·토큰 값은 기록에 남기지 않는다(해시는 꼴만 보임).
"""
from __future__ import annotations

import datetime as dt
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crudapp as ca  # noqa: E402

out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE, env_extra: dict | None = None) -> tuple[int, str]:
    env = dict(os.environ)
    env.pop("CRUD_ADMIN_PASSWORD", None)
    env.update(env_extra or {})
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=900)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


T = "test_sw005."
MUTANTS = [
    ("scrypt N을 2^10으로 낮춤", "SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 17, 8, 1", "SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 10, 8, 1", T + "Password.test_hash_and_verify"),
    ("솔트를 모두 같게", "    salt = os.urandom(16)", '    salt = b"0" * 16', T + "Password.test_hash_and_verify"),
    ("없는 아이디에 다른 말", "                return False, None", '                raise HTTPError(401, "없는 아이디")', T + "Login.test_generic_failures_and_cookie"),
    ("SQL을 글자 이어 붙이기로", '            row = c.execute("SELECT id, pw, role FROM users WHERE username = ?", (username,)).fetchone()',
     '            row = c.execute(f"SELECT id, pw, role FROM users WHERE username = \'{username}\'").fetchone()', T + "Login.test_generic_failures_and_cookie"),
    ("DB에 토큰을 그대로 저장", '    return hashlib.sha256(token.encode("ascii", "replace")).hexdigest()  # DB에는 토큰 자체를 두지 않음', "    return token",
     T + "Login.test_generic_failures_and_cookie"),
    ("짧은 토큰(4바이트)", "            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)  # 256비트",
     "            token, csrf = secrets.token_urlsafe(4), secrets.token_urlsafe(4)", T + "Login.test_generic_failures_and_cookie"),
    ("HttpOnly를 뺌", '        m["path"], m["httponly"], m["samesite"] = "/", True, "Strict"', '        m["path"], m["httponly"], m["samesite"] = "/", False, "Strict"',
     T + "Login.test_generic_failures_and_cookie"),
    ("SameSite를 None으로", '        m["path"], m["httponly"], m["samesite"] = "/", True, "Strict"', '        m["path"], m["httponly"], m["samesite"] = "/", True, "None"',
     T + "Login.test_generic_failures_and_cookie"),
    ("잠금을 보지 않음", "            if fail and now < fail[1]:", "            if False:", T + "Login.test_lockout"),
    ("잠금 시간을 늘리지 않음(늘 1초)", "            lock = min(MAX_LOCK, 2 ** (count - FREE_TRIES - 1)) if count > FREE_TRIES else 0  # 1·2·4…초",
     "            lock = 1 if count > FREE_TRIES else 0", T + "Login.test_lockout"),
    ("쉬는 시간 제한을 보지 않음", "            if now - row[3] > IDLE or now - row[2] > ABSOLUTE:  # 시간 제한은 서버 쪽에서",
     "            if now - row[2] > ABSOLUTE:", T + "Session.test_timeouts_logout_and_fixation"),
    ("절대 시간 제한을 보지 않음", "            if now - row[3] > IDLE or now - row[2] > ABSOLUTE:  # 시간 제한은 서버 쪽에서",
     "            if now - row[3] > IDLE:", T + "Session.test_timeouts_logout_and_fixation"),
    ("로그인해도 옛 세션을 남김(세션 고정)", "            if old:", "            if False:", T + "Session.test_timeouts_logout_and_fixation"),
    ("로그아웃이 서버 세션을 지우지 않음", '            c.execute("DELETE FROM sessions WHERE token_hash = ?", (user["token_hash"],))  # 서버 쪽에서 세션을 없앰',
     "            pass", T + "Session.test_timeouts_logout_and_fixation"),
    ("CSRF 토큰을 보지 않음", '                if route[3] != "login":', "                if False:", T + "Csrf.test_token_origin_and_fetch_metadata"),
    ("Origin을 보지 않음", "        if origin is not None and allowed and origin not in allowed:", "        if False:",
     T + "Csrf.test_token_origin_and_fetch_metadata"),
    ("Sec-Fetch-Site를 보지 않음", '        if h.get("sec-fetch-site", "").lower() == "cross-site":', "        if False:",
     T + "Csrf.test_token_origin_and_fetch_metadata"),
    ("관리자 전용 경로를 회원에게 엶", '            if route[2] == "admin" and user["role"] != "admin":', "            if False:",
     T + "Authorization.test_roles_and_owners"),
    ("남의 메모도 열어 줌(IDOR)", '        if row is None or (row[1] != user["id"] and not (admin_ok and user["role"] == "admin")):', "        if row is None:",
     T + "Authorization.test_roles_and_owners"),
    ("관리자가 남의 메모를 고침", "        self.own_note(user, p[0], admin_ok=False)", "        self.own_note(user, p[0], admin_ok=True)",
     T + "Authorization.test_roles_and_owners"),
    ("본문 크기를 보지 않음", "        if len(body) > MAX_BODY:", "        if False:", T + "Input.test_body_and_fields"),
    ("셈을 비밀번호 확인 뒤에 더함(검토 M-1)",
     "        if not self.count_attempt(username, now):  # 비밀번호를 보기 전에 셈(동시 요청으로 잠금을 비켜 가지 못하게)\n"
     "            raise HTTPError(401, GENERIC_FAIL)  # 잠겨 있어도 같은 말·같은 코드(계정이 있는지 드러내지 않음)\n"
     "        ok, row = self.check_password(username, password)\n",
     "        ok, row = self.check_password(username, password)\n"
     "        if not self.count_attempt(username, now):\n"
     "            raise HTTPError(401, GENERIC_FAIL)\n", T + "Login.test_concurrent_attempts_are_counted"),
    ("동시 확인 수를 제한하지 않음(검토 참고)", "MAX_HASHING, HASH_WAIT = 2, 10", "MAX_HASHING, HASH_WAIT = 100, 10", T + "Login.test_concurrent_attempts_are_counted"),
    ("비밀번호 최소 8자(검토 L-1)", "PASSWORD_MIN, PASSWORD_MAX = 15, 128", "PASSWORD_MIN, PASSWORD_MAX = 8, 128", T + "Input.test_body_and_fields"),
    ("아주 큰 메모 번호를 그대로 받음(검토 L-2)", '        ("GET", r"/api/notes/(\\d{1,18})", "member", "get_note"),',
     '        ("GET", r"/api/notes/(\\d+)", "member", "get_note"),', T + "Input.test_body_and_fields"),
    ("처리 안 된 예외로 연결이 끊김(검토 L-2)", "        except Exception as e:  # 그 밖의 예외도", "        except ZeroDivisionError as e:  # 그 밖의 예외도",
     T + "Input.test_body_and_fields"),
    ("잘못된 Content-Length를 그대로 정수로(검토 L-2)", '            if not re.fullmatch(r"[0-9]{1,12}", length):', "            if False:",
     T + "Input.test_bad_content_length_on_server"),
    ("localhost 출처를 막음(검토 참고)", '        allowed = {self.origin, self.origin.replace("://127.0.0.1:", "://localhost:")} if self.origin else set()',
     "        allowed = {self.origin} if self.origin else set()", T + "Csrf.test_token_origin_and_fetch_metadata"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# SW-005 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 서버는 127.0.0.1에서만, DB는 임시 폴더")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_sw005"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "10" and " ... skipped" not in text, "단위 테스트 10개 통과(건너뛴 것 없음)")

    log("")
    log("## 2. 28장면 시연(회원 둘·관리자·익명, 127.0.0.1의 실제 서버, 가짜 시계)")
    code, text = run(["crudapp.py", "demo"])
    log(f"$ python crudapp.py demo   (종료 코드 {code})\n{text}")
    expect(code == 0 and "결과: 장면 28개 · 기대와 다름 0개" in text, "28장면 모두 기대한 응답 코드")

    log("")
    log("## 3. 비밀번호 해시의 꼴(기본 설정)")
    h = ca.hash_password("example-password-1")
    parts = h.split("$")
    log(f"  {'$'.join(parts[:4])}$<솔트 {len(parts[4])}자>$<해시 {len(parts[5])}자>  (같은 비밀번호를 다시 해시하면 솔트가 달라 결과도 다름: "
        f"{ca.hash_password('example-password-1') != h})")
    expect(h.startswith("scrypt$131072$8$1$") and len(parts[4]) == 32 and len(parts[5]) == 64, "scrypt N=2^17·r=8·p=1, 솔트 16바이트, 해시 32바이트")

    with tempfile.TemporaryDirectory(prefix="sw005-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 4. 관리자 만들기(비밀번호는 환경 변수로만)와 입력 오류")
        db = str(base / "app.db")
        code, text = run(["crudapp.py", "init", db, "--admin", "admin_kim"])
        log(f"$ python crudapp.py init <임시>/app.db --admin admin_kim   (환경 변수 없음, 종료 코드 {code}) -> {text.splitlines()[-1]}")
        code2, text2 = run(["crudapp.py", "init", db, "--admin", "admin_kim"], env_extra={"CRUD_ADMIN_PASSWORD": "admin practice 1234"})
        log(f"$ (CRUD_ADMIN_PASSWORD를 넣고 다시)   (종료 코드 {code2}) -> {text2.splitlines()[-1]}")
        code3, text3 = run(["crudapp.py", "init", db, "--admin", "admin_kim"], env_extra={"CRUD_ADMIN_PASSWORD": "admin practice 1234"})
        log(f"$ (같은 이름으로 한 번 더)   (종료 코드 {code3}) -> {text3.splitlines()[-1]}")
        code4, text4 = run(["crudapp.py", "serve", str(base / "없음.db")])
        log(f"$ python crudapp.py serve <임시>/없음.db   (종료 코드 {code4}) -> {text4.splitlines()[-1]}")
        expect(code == 2 and code2 == 0 and code3 == 2 and "이미 있는 아이디" in text3 and code4 == 2,
               "환경 변수가 없으면 2, 있으면 0, 같은 아이디는 2, 없는 DB로 서버를 열면 2")

        log("")
        log("## 5. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "crudapp.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old_s, new_s, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_sw005.py", m_dir / "test_sw005.py")
            assert src.count(old_s) == 1, label
            (m_dir / "crudapp.py").write_text(src.replace(old_s, new_s), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in
                    (re.sub(r"[A-Za-z0-9_\-]{24,}", "<토큰·해시 값 가림>", x) for x in text.splitlines())  # 기록에 토큰·해시를 남기지 않음
                    if ln.startswith(("FAILED", "AssertionError", "crudapp.HTTPError", "sqlite3.", "TypeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 6. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["crudapp.py", "demo"], captured=True)
    log(f"$ (UTF-8 모드 없이) python crudapp.py demo   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
    expect(code == 0 and "장면 28개" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/SW-005/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
