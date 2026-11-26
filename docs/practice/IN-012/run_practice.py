"""IN-012 실습 실행기: 단위 테스트 → 마이그레이션 시연(상태·드라이런·단계 적용·실패 되돌림·외래 키·바뀐 파일)
→ 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    cmd = [sys.executable, *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# IN-012 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · SQLite {sqlite3.sqlite_version}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_migrate"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(line)
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "8", "단위 테스트 8개 통과")

    with tempfile.TemporaryDirectory(prefix="in012-") as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        mig, db = t / "migrations", t / "app.sqlite"
        shutil.copytree(HERE / "migrations", mig)

        def step(label, args, want_code, wants):
            code, text = run(["migrate.py", *args, "--db", str(db), "--dir", str(mig)])
            log(f"$ python migrate.py {' '.join(args)} --db <임시>/app.sqlite --dir <임시>/migrations   ({label}, 종료 코드 {code})")
            log(mask(text))
            expect(code == want_code and all(w in text for w in wants), f"{label}: 종료 코드 {want_code}, {' · '.join(wants)}")

        log("")
        log("## 2. 마이그레이션 시연")
        step("처음 상태", ["status"], 0, ["DB 버전 0", "적용 대기 4개"])
        step("드라이런", ["up", "--dry-run"], 0, ["아무것도 바꾸지 않음"])
        step("2까지만", ["up", "--to", "2"], 0, ["백업: app.sqlite.bak-v0", "완료: DB 버전 2"])
        step("나머지", ["up"], 0, ["백업: app.sqlite.bak-v2", "완료: DB 버전 4"])
        step("다시 실행", ["up"], 0, ["적용할 것 없음 (DB 버전 4)"])
        con = sqlite3.connect(db)
        rows = con.execute("select id, name, email from customers order by id").fetchall()
        fk = con.execute("pragma foreign_key_check").fetchall()
        con.close()
        log(f"customers: {rows} · foreign_key_check: {fk}")
        expect(len(rows) == 3 and fk == [], "표를 다시 만든 뒤에도 데이터 3행·외래 키 위반 0")

        for extra, label, wants in [("0005_add_audit_broken.sql", "중간에 실패하는 파일", ["실패 -> 되돌림", "NOT NULL", "DB 버전 4에서 멈춤"]),
                                    ("0005_orphan_order.sql", "외래 키를 어기는 파일", ["외래 키 위반 1건", "DB 버전 4에서 멈춤"])]:
            shutil.copy(HERE / "extra" / extra, mig / "0005_test.sql")
            step(label, ["up", "--no-backup"], 1, wants)
            (mig / "0005_test.sql").unlink()
        con = sqlite3.connect(db)
        left = con.execute("select name from sqlite_master where name = 'audit_log'").fetchall()
        orphan = con.execute("select count(*) from orders where customer_id = 999").fetchone()[0]
        con.close()
        expect(left == [] and orphan == 0, "실패한 파일이 남긴 것 없음(audit_log 표 없음, 고객 999 주문 0)")

        p = mig / "0002_add_phone.sql"
        p.write_bytes(p.read_bytes() + b"-- edited\n")
        step("적용한 파일을 고친 뒤", ["status"], 2, ["0002_add_phone.sql의 내용이 바뀌었습니다"])

        log("")
        log("## 3. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("기본(LEGACY) 트랜잭션 제어로 열기", "    con = sqlite3.connect(db, autocommit=True)", "    con = sqlite3.connect(db)",
             "test_migrate.Migrations.test_failed_migration_rolls_back_everything"),
            ("외래 키 점검 빼기", '        bad = con.execute("pragma foreign_key_check").fetchall()', "        bad = []",
             "test_migrate.Migrations.test_foreign_key_violation_rolls_back"),
            ("체크섬 비교 빼기", "        if rec[1] != m.sha256:", "        if False:",
             "test_migrate.Migrations.test_edited_applied_migration_is_refused"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            shutil.copy(HERE / "test_migrate.py", m)
            shutil.copytree(HERE / "migrations", m / "migrations")
            shutil.copytree(HERE / "extra", m / "extra")
            src = (HERE / "migrate.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "migrate.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 4. 출력 캡처 상태(UTF-8 모드 없이)")
        p.write_bytes((HERE / "migrations" / "0002_add_phone.sql").read_bytes())  # 고친 파일 되돌림
        code, text = run(["migrate.py", "status", "--db", str(db), "--dir", str(mig)], captured=True)
        log(f"$ python migrate.py status --db <임시>/app.sqlite --dir <임시>/migrations   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "Traceback" not in text and "DB 버전 4" in text, "중단 없이 결과 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/IN-012/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
