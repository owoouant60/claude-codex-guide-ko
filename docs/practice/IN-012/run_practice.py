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
    expect(code == 0 and ran is not None and ran.group(1) == "14", "단위 테스트 14개 통과")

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
        import hashlib
        digest = lambda: hashlib.sha256(db.read_bytes()).hexdigest()
        step("없는 DB 경로", ["status"], 2, ["DB 파일이 없습니다"])
        expect(not db.exists(), "없는 경로에 빈 DB를 만들지 않음")
        step("새 DB 만들며 2까지만", ["up", "--create", "--to", "2"], 0, ["백업: app.sqlite.bak-v0", "완료: DB 버전 2"])
        before = digest()
        step("상태", ["status"], 0, ["DB 버전 2", "적용 대기 2개"])
        step("드라이런", ["up", "--dry-run"], 0, ["아무것도 바꾸지 않음"])
        expect(digest() == before, "status·드라이런 뒤 DB 파일 바이트 그대로(읽기 전용으로 엶)")
        step("나머지", ["up"], 0, ["백업: app.sqlite.bak-v2", "완료: DB 버전 4"])
        step("다시 실행", ["up"], 0, ["적용할 것 없음 (DB 버전 4)"])
        con = sqlite3.connect(db)
        rows = con.execute("select id, name, email from customers order by id").fetchall()
        fk = con.execute("pragma foreign_key_check").fetchall()
        objs = con.execute("select type, name from sqlite_schema where type in ('index','trigger','view') "
                           "and name not like 'sqlite_%' order by name").fetchall()
        con.close()
        log(f"customers: {rows} · foreign_key_check: {fk}")
        log(f"다시 만든 인덱스·트리거·뷰: {objs}")
        expect(len(rows) == 3 and fk == [] and len(objs) == 3, "표를 다시 만든 뒤에도 데이터 3행·외래 키 위반 0·인덱스·트리거·뷰 3개")

        for extra, label, want_code, wants in [
            ("0005_add_audit_broken.sql", "중간에 실패하는 파일", 1, ["실패 -> 되돌림", "NOT NULL", "DB 버전 4에서 멈춤"]),
            ("0005_orphan_order.sql", "외래 키를 어기는 파일", 1, ["외래 키 위반 1건", "DB 버전 4에서 멈춤"]),
            ("0005_self_rollback.sql", "SQLite가 스스로 되돌리는 파일", 1, ["실패 -> 되돌림", "DB 버전 4에서 멈춤"]),
            ("0005_has_commit.sql", "안에 COMMIT이 있는 파일", 2, ["트랜잭션 문(COMMIT)"]),
        ]:
            shutil.copy(HERE / "extra" / extra, mig / "0005_test.sql")
            step(label, ["up", "--no-backup"], want_code, wants)
            (mig / "0005_test.sql").unlink()
        con = sqlite3.connect(db)
        left = con.execute("select name from sqlite_schema where name in ('audit_log','t_unique','t_half','t_after')").fetchall()
        orphan = con.execute("select count(*) from orders where customer_id = 999").fetchone()[0]
        con.close()
        expect(left == [] and orphan == 0, "실패한 파일이 남긴 것 없음(표 0개, 고객 999 주문 0)")

        shutil.copy(mig / "0004_customers_email_required.sql", t / "0004.keep")
        db2, mig2 = t / "forgot.sqlite", t / "forgot-migrations"
        shutil.copytree(HERE / "migrations", mig2)
        shutil.copy(HERE / "extra" / "0004_rebuild_forgot_recreate.sql", mig2 / "0004_customers_email_required.sql")
        code, text = run(["migrate.py", "up", "--create", "--no-backup", "--db", str(db2), "--dir", str(mig2)])
        log(f"$ python migrate.py up --create --no-backup --db <임시>/forgot.sqlite --dir <임시>/forgot-migrations   "
            f"(0004가 다시 만들기를 빠뜨림, 종료 코드 {code})")
        log(mask(text))
        expect(code == 1 and "사라짐: index customers_name, trigger customers_email_lower" in text,
               "다시 만들기를 빠뜨린 0004는 '사라짐'으로 거부하고 되돌림")

        p = mig / "0002_add_phone.sql"
        p.write_bytes(p.read_bytes() + b"-- edited\n")
        step("적용한 파일을 고친 뒤", ["status"], 2, ["0002_add_phone.sql의 내용이 바뀌었습니다"])
        p.write_bytes((HERE / "migrations" / "0002_add_phone.sql").read_bytes())

        wal = t / "app.sqlite-wal"
        wal.write_bytes(b"leftover")
        code, text = run(["migrate.py", "restore", "--db", str(db), "--from", str(t / "app.sqlite.bak-v2")])
        log(f"$ python migrate.py restore --db <임시>/app.sqlite --from <임시>/app.sqlite.bak-v2   (-wal이 남아 있음, 종료 코드 {code})")
        log(mask(text))
        expect(code == 2 and "app.sqlite-wal" in text, "저널이 남은 DB로는 복원을 거부")
        wal.unlink()
        code, text = run(["migrate.py", "restore", "--db", str(db), "--from", str(t / "app.sqlite.bak-v2")])
        log(f"$ python migrate.py restore --db <임시>/app.sqlite --from <임시>/app.sqlite.bak-v2   (종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "DB 버전 2" in text, "백업으로 버전 2 복원")

        log("")
        log("## 3. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("기본(LEGACY) 트랜잭션 제어로 열기", "    return sqlite3.connect(db, autocommit=True)  # 트랜잭션은",
             "    return sqlite3.connect(db)  # 트랜잭션은", "test_migrate.Migrations.test_failed_migration_rolls_back_everything"),
            ("외래 키 점검 빼기", '        bad = con.execute("pragma foreign_key_check").fetchall()', "        bad = []",
             "test_migrate.Migrations.test_foreign_key_violation_rolls_back"),
            ("체크섬 비교 빼기", "        if rec[1] != m.sha256:", "        if False:",
             "test_migrate.Migrations.test_edited_applied_migration_is_refused"),
            ("status에서 기록 표 만들기(고치기 전 동작)", "    if not write:  # 읽기만",
             "    if not write:\n        c = sqlite3.connect(db, autocommit=True); c.execute(TRACK); return c\n    if False:  # 읽기만",
             "test_migrate.ReadOnlyAndGuards.test_status_and_dry_run_do_not_touch_db"),
            ("사라진 인덱스·트리거 검사 빼기", "        if gone:  # 표를 지우면", "        if False:  # 표를 지우면",
             "test_migrate.ReadOnlyAndGuards.test_rebuild_that_forgets_to_recreate_is_refused"),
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
        code, text = run(["migrate.py", "status", "--db", str(db), "--dir", str(mig)], captured=True)
        log(f"$ python migrate.py status --db <임시>/app.sqlite --dir <임시>/migrations   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "Traceback" not in text and "DB 버전 2" in text, "중단 없이 결과 출력")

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
