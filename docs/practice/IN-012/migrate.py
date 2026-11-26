r"""SQLite 스키마 마이그레이션 도구 (가이드 IN-012 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(sqlite3·hashlib)만 쓴다. 필요한 Python: 3.12 이상(Connection.autocommit 속성).

    python migrate.py status --db app.sqlite --dir migrations
    python migrate.py up --db app.sqlite --dir migrations [--to N] [--dry-run] [--no-backup] [--create]
    python migrate.py restore --db app.sqlite --from app.sqlite.bak-v2

마이그레이션 파일: <dir>/NNNN_설명.sql (번호는 1부터 빠짐없이). 한 파일 = 한 트랜잭션.
파일 안에 트랜잭션 문(BEGIN·COMMIT·END·ROLLBACK·SAVEPOINT·RELEASE)을 쓰지 않는다 — 도구가 연다(있으면 입력 오류).

읽기만 하는 명령: status와 up --dry-run은 DB를 읽기 전용(SQLite URI mode=ro)으로 열어 파일을 바꾸지 않는다.
없는 --db 경로는 입력 오류다(새 DB는 up --create로만 만든다). 적용 기록 표는 첫 마이그레이션의 트랜잭션 안에서 만든다.

동작:
- 지금 버전 = PRAGMA user_version(SQLite는 이 값을 쓰지 않고 응용 프로그램에 맡긴다 — SQLite pragma 문서).
- 적용 기록 schema_migrations(version, name, sha256, applied_at). 이미 적용한 파일의 내용이 바뀌면(sha256 불일치) 멈춘다.
- 적용 전 백업: Connection.backup()으로 <db>.bak-v<지금 버전>.
- 파일마다: PRAGMA foreign_keys=OFF → BEGIN → 파일 실행 → PRAGMA foreign_key_check → 인덱스·트리거·뷰가 소리 없이
  사라지지 않았는지 확인 → 기록·user_version 갱신 → COMMIT (SQLite ALTER TABLE 문서 8절의 1·2·10·11·12단계는 도구가,
  3·4~9단계는 마이그레이션 파일이 맡는다). 오류·위반·사라진 객체가 있으면 ROLLBACK 하고 멈춘다.
  SQLite가 오류 때 트랜잭션을 스스로 되돌린 경우(예: INSERT OR ROLLBACK)에는 다시 ROLLBACK 하지 않는다.
- restore: 백업 파일을 Connection.backup()으로 원본 쪽에 되돌린다. 원본 옆에 -wal·-shm·-journal 파일이 있으면 거부한다
  (SQLite 'How To Corrupt' 문서 1.3·1.4절: 저널은 DB 파일과 짝을 이뤄야 한다).
- Python sqlite3의 기본 트랜잭션 제어(LEGACY)에서는 열린 트랜잭션이 있을 때 executescript()가 먼저 COMMIT 한다(sqlite3 문서)
  -> BEGIN 뒤에 파일을 실행하면 그 앞부분이 이미 확정돼 되돌릴 수 없다. 이 도구는 autocommit=True(3.12+)로 열어
  트랜잭션을 직접 제어한다.

종료 코드: 0 정상, 1 마이그레이션 실패(그 파일은 되돌림), 2 입력 오류(파일 이름·번호, 파일 안 트랜잭션 문, 내용이 바뀐 적용 파일,
DB가 파일보다 앞섬, 없는 DB 경로, 저널이 남은 DB로 복원, 낮은 Python), 3 실행 오류.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import re
import sqlite3
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path

EXIT_OK, EXIT_FAILED, EXIT_INPUT, EXIT_RUN = 0, 1, 2, 3
NAME = re.compile(r"^(\d{4})_([0-9a-z_]+)\.sql$")
TRACK = """create table if not exists schema_migrations(
  version integer primary key, name text not null, sha256 text not null, applied_at text not null)"""


class InputError(Exception):
    pass


class MigrationFailed(Exception):
    pass


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


@dataclass
class Migration:
    version: int
    name: str
    path: Path
    sha256: str
    sql: str


TX_WORDS = {"begin", "commit", "end", "rollback", "savepoint", "release"}


def statements(sql: str) -> list[str]:
    """sqlite3.complete_statement로 문장 단위로 나눈다(트리거 본문의 BEGIN...END; 안의 ;는 나누지 않음)."""
    out, buf = [], ""
    for ch in sql:
        buf += ch
        if ch == ";" and sqlite3.complete_statement(buf):
            out.append(buf.strip())
            buf = ""
    if buf.strip():
        out.append(buf.strip())
    return out


def first_word(stmt: str) -> str:
    s = re.sub(r"(--[^\n]*\n?)|(/\*.*?\*/)", " ", stmt, flags=re.S).strip().lower()
    return re.split(r"[\s;(]", s, maxsplit=1)[0] if s else ""


def load_migrations(folder: Path) -> list[Migration]:
    if not folder.is_dir():
        raise InputError(f"마이그레이션 폴더가 없습니다: {folder}")
    found: list[Migration] = []
    for p in sorted(folder.glob("*.sql")):
        m = NAME.match(p.name)
        if not m:
            raise InputError(f"파일 이름이 'NNNN_설명.sql'(소문자·숫자·_) 형식이 아닙니다: {p.name}")
        data = p.read_bytes()
        sql = data.decode("utf-8-sig")
        bad = [first_word(s) for s in statements(sql) if first_word(s) in TX_WORDS]
        if bad:
            raise InputError(f"{p.name}에 트랜잭션 문({', '.join(sorted(set(bad))).upper()})이 있습니다. 도구가 파일마다 트랜잭션을 "
                             "열고 닫으므로 파일에는 쓰지 마세요(COMMIT이 있으면 그 앞부분이 확정돼 되돌릴 수 없음).")
        found.append(Migration(int(m.group(1)), m.group(2), p, hashlib.sha256(data).hexdigest(), sql))
    versions = [x.version for x in found]
    if versions != list(range(1, len(found) + 1)):
        raise InputError(f"번호는 0001부터 빠짐·겹침 없이 이어져야 합니다(실제: {versions}).")
    return found


def connect(db: Path, write: bool, create: bool = False) -> sqlite3.Connection:
    if not db.exists() and not (write and create):
        raise InputError(f"DB 파일이 없습니다: {db} (새 DB를 만들려면 up --create)")
    if not write:  # 읽기만: 파일을 만들거나 바꾸지 않는다
        return sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, autocommit=True)
    return sqlite3.connect(db, autocommit=True)  # 트랜잭션은 이 도구가 직접 연다(3.12+)


def has_track(con: sqlite3.Connection) -> bool:
    return con.execute("select 1 from sqlite_schema where type='table' and name='schema_migrations'").fetchone() is not None


def schema_objects(con: sqlite3.Connection) -> set[tuple[str, str]]:
    return set(con.execute("select type, name from sqlite_schema where type in ('index','trigger','view') "
                           "and name not like 'sqlite_autoindex_%'"))


def current_version(con: sqlite3.Connection) -> int:
    return con.execute("pragma user_version").fetchone()[0]


def applied(con: sqlite3.Connection) -> dict[int, tuple[str, str]]:
    if not has_track(con):
        return {}
    return {v: (n, h) for v, n, h in con.execute("select version, name, sha256 from schema_migrations")}


def verify(con: sqlite3.Connection, migs: list[Migration]) -> int:
    ver, done = current_version(con), applied(con)
    if ver > len(migs):
        raise InputError(f"DB 버전 {ver}이 마이그레이션 파일 수 {len(migs)}보다 큽니다(파일을 지웠거나 다른 DB).")
    for m in migs[:ver]:
        rec = done.get(m.version)
        if rec is None:
            raise InputError(f"버전 {m.version}이 적용 기록에 없습니다(user_version과 기록이 어긋남).")
        if rec[1] != m.sha256:
            raise InputError(f"이미 적용한 {m.path.name}의 내용이 바뀌었습니다(sha256 불일치). 적용한 파일은 고치지 말고 새 번호로 추가하세요.")
    return ver


def apply_one(con: sqlite3.Connection, m: Migration) -> None:
    con.execute("pragma foreign_keys=off")  # 트랜잭션 안에서는 효과가 없으므로 BEGIN 전에
    before = schema_objects(con)
    con.execute("begin")
    try:
        con.execute(TRACK)  # 기록 표는 첫 적용의 트랜잭션 안에서 만든다(실패하면 함께 사라짐)
        con.executescript(m.sql)  # autocommit=True라 열린 트랜잭션을 먼저 COMMIT 하지 않는다
        bad = con.execute("pragma foreign_key_check").fetchall()
        if bad:
            raise MigrationFailed(f"외래 키 위반 {len(bad)}건(예: 표 {bad[0][0]} rowid {bad[0][1]} -> {bad[0][2]})")
        low = " ".join(m.sql.lower().split())
        gone = sorted(f"{k} {n}" for k, n in before - schema_objects(con)
                      if f"drop {k} {n.lower()}" not in low and f"drop {k} if exists {n.lower()}" not in low)
        if gone:  # 표를 지우면 딸린 인덱스·트리거도 함께 지워진다 -> 8절 8단계(다시 만들기)를 빠뜨린 경우
            raise MigrationFailed(f"인덱스·트리거·뷰가 다시 만들어지지 않고 사라짐: {', '.join(gone)} "
                                  "(의도한 삭제라면 파일에 'drop <종류> <이름>'을 직접 쓰세요)")
        con.execute("insert into schema_migrations values (?, ?, ?, ?)",
                    (m.version, m.name, m.sha256, dt.datetime.now().astimezone().isoformat(timespec="seconds")))
        con.execute(f"pragma user_version = {m.version}")
        con.execute("commit")
    except (sqlite3.Error, MigrationFailed) as e:
        if con.in_transaction:  # SQLite가 오류 때 스스로 되돌린 경우(INSERT OR ROLLBACK 등)에는 이미 트랜잭션이 없다
            con.execute("rollback")
        raise MigrationFailed(f"{m.path.name}: {e}") from None
    finally:
        con.execute("pragma foreign_keys=on")


def backup(con: sqlite3.Connection, db: Path, ver: int) -> Path:
    dest = db.with_name(f"{db.name}.bak-v{ver}")
    with sqlite3.connect(dest) as b:
        con.backup(b)
    b.close()
    return dest


def cmd_status(con: sqlite3.Connection, migs: list[Migration]) -> int:
    ver = verify(con, migs)
    note = "" if has_track(con) else " · 적용 기록 없음(이 도구로 적용한 적 없음)"
    print(f"DB 버전 {ver} · 파일 {len(migs)}개 · 적용 대기 {len(migs) - ver}개{note}")
    for m in migs:
        print(f"  {'적용됨' if m.version <= ver else '대기  '} {m.path.name}  sha256 {m.sha256[:12]}")
    return EXIT_OK


def cmd_up(con: sqlite3.Connection, db: Path, migs: list[Migration], to: int | None, dry: bool, do_backup: bool) -> int:
    ver = verify(con, migs)
    target = len(migs) if to is None else to
    if not ver <= target <= len(migs):
        raise InputError(f"--to는 지금 버전 {ver} 이상, {len(migs)} 이하여야 합니다(되돌리기는 백업으로).")
    todo = migs[ver:target]
    if not todo:
        print(f"적용할 것 없음 (DB 버전 {ver})")
        return EXIT_OK
    if dry:
        print(f"드라이런: DB 버전 {ver} -> {target}, 적용할 파일 {len(todo)}개(아무것도 바꾸지 않음)")
        for m in todo:
            print(f"  {m.path.name}  sha256 {m.sha256[:12]}")
        return EXIT_OK
    if do_backup:
        print(f"백업: {backup(con, db, ver).name}")
    for m in todo:
        try:
            apply_one(con, m)
        except MigrationFailed as e:
            print(f"실패 -> 되돌림: {e}")
            print(f"DB 버전 {current_version(con)}에서 멈춤(이 파일의 변경은 하나도 남지 않음)")
            return EXIT_FAILED
        print(f"적용: {m.path.name} -> 버전 {m.version}")
    print(f"완료: DB 버전 {current_version(con)}")
    return EXIT_OK


def restore(db: Path, src: Path) -> int:
    if not src.is_file():
        raise InputError(f"백업 파일이 없습니다: {src}")
    left = [x.name for x in (db.with_name(db.name + s) for s in ("-wal", "-shm", "-journal")) if x.exists()]
    if left:
        raise InputError(f"{', '.join(left)}이(가) 남아 있습니다. 앱을 정상 종료해 저널을 정리한 뒤 복원하세요"
                         "(저널은 원래 DB와 짝이라, 다른 DB 파일에 적용되면 손상될 수 있음).")
    with sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True) as s, sqlite3.connect(db) as d:
        s.backup(d)
    s.close()
    d.close()
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        ver = current_version(con)
    finally:
        con.close()
    print(f"복원: {src.name} -> {db.name} (Connection.backup 사용) · DB 버전 {ver}")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="SQLite 스키마 마이그레이션 (버전·체크섬·백업·파일별 트랜잭션)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "up"):
        s = sub.add_parser(name)
        s.add_argument("--db", type=Path, required=True)
        s.add_argument("--dir", type=Path, required=True)
        if name == "up":
            s.add_argument("--to", type=int)
            s.add_argument("--dry-run", action="store_true")
            s.add_argument("--no-backup", action="store_true")
            s.add_argument("--create", action="store_true", help="DB 파일이 없으면 새로 만든다")
    r = sub.add_parser("restore")
    r.add_argument("--db", type=Path, required=True)
    r.add_argument("--from", dest="src", type=Path, required=True)
    a = ap.parse_args(argv)
    if sys.version_info < (3, 12):
        print("입력 오류: Python 3.12 이상이 필요합니다(sqlite3 Connection.autocommit 속성이 3.12에서 추가됨).", file=sys.stderr)
        return EXIT_INPUT
    con = None
    try:
        if a.cmd == "restore":
            return restore(a.db, a.src)
        migs = load_migrations(a.dir)
        write = a.cmd == "up" and not a.dry_run
        con = connect(a.db, write, getattr(a, "create", False))
        if a.cmd == "status":
            return cmd_status(con, migs)
        return cmd_up(con, a.db, migs, a.to, a.dry_run, not a.no_backup)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, sqlite3.Error, UnicodeDecodeError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN
    except Exception:
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN
    finally:
        if con is not None:
            con.close()  # Windows에서 연결을 닫지 않으면 DB 파일이 잠긴다(AU-011에서 겪은 문제)


if __name__ == "__main__":
    sys.exit(main())
