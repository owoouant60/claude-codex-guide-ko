"""DA-014 SQLite 분석 프로젝트 도구 (MIT — docs/practice/LICENSE). Python 표준 라이브러리(sqlite3)만 쓴다.

CSV 두 개(고객·주문)를 형이 엄격한 표(STRICT)와 제약(CHECK·외래 키)으로 한 트랜잭션에 넣고,
분석 SQL 파일을 읽기 전용으로 돌려 결과를 기대값 파일과 비교하고, 실행 계획으로 인덱스를 쓰는지 본다.

    python sqlitelab.py load 분석.db --data 자료폴더 [--rejects 거절.csv]   # 문제 있는 줄이 있으면 모두 되돌림(--rejects면 빼고 넣음)
    python sqlitelab.py report 분석.db --queries 쿼리폴더 [--expected 기대폴더] [--update]
    python sqlitelab.py plan 분석.db --queries 쿼리폴더                       # '-- expect-search: 표'가 SCAN이면 실패
    python sqlitelab.py demo                                                # SQLite 분석의 함정 8가지를 메모리 DB로 보여 줌

종료 코드: 0 문제 없음 · 1 거절된 줄·기대값과 다름·계획 위반 · 2 입력 오류(아무것도 남기지 않음)
"""
from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

SCHEMA = """
CREATE TABLE customers (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL CONSTRAINT name_length CHECK (length(name) BETWEEN 1 AND 50),
    region  TEXT CONSTRAINT region_known CHECK (region IN ('수도권', '영남', '호남', '충청', '강원', '제주')),
    joined  TEXT NOT NULL CONSTRAINT joined_iso CHECK (joined IS date(joined))
) STRICT;
CREATE TABLE orders (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date  TEXT NOT NULL CONSTRAINT order_date_iso CHECK (order_date IS date(order_date)),
    amount      INTEGER NOT NULL CONSTRAINT amount_nonnegative CHECK (amount >= 0),
    qty         INTEGER NOT NULL CONSTRAINT qty_positive CHECK (qty > 0),
    status      TEXT NOT NULL CONSTRAINT status_known CHECK (status IN ('paid', 'refunded', 'cancelled'))
) STRICT;
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_orders_customer ON orders(customer_id);
"""
TABLES = [("customers", ["id", "name", "region", "joined"]),
          ("orders", ["id", "customer_id", "order_date", "amount", "qty", "status"])]
EXPECT_SEARCH = re.compile(r"--\s*expect-search:\s*(\w+)")
MAX_SHOW = 10


class InputError(Exception):
    pass


def connect(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(db, isolation_level=None)  # 트랜잭션은 BEGIN·COMMIT으로 직접
    con.execute("PRAGMA foreign_keys = ON")  # 외래 키는 기본으로 꺼져 있고, 연결마다 켜야 함(SQLite 문서)
    return con


def connect_ro(db: Path) -> sqlite3.Connection:
    if not db.is_file():
        raise InputError(f"DB가 없음: {db}")
    return sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)  # 분석은 읽기 전용 - 쿼리가 자료를 바꾸지 못함


# ---------------------------------------------------------------- 넣기

def read_csv(path: Path, cols: list[str]) -> list[tuple[int, list[str | None]]]:
    if not path.is_file():
        raise InputError(f"파일이 없음: {path.name}")
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != cols:
            raise InputError(f"{path.name}의 열 이름이 {', '.join(cols)} 가 아님(지금: {', '.join(header or [])})")
        rows = []
        for lineno, row in enumerate(reader, start=2):
            if len(row) != len(cols):
                raise InputError(f"{path.name} {lineno}번째 줄: 칸 수가 {len(row)}개(열은 {len(cols)}개)")
            rows.append((lineno, [v.strip() or None for v in row]))  # 빈 칸은 NULL - 값은 글자 그대로 넘기고 형 검사는 STRICT에 맡김
    return rows


def load(db: Path, data: Path, rejects: Path | None) -> tuple[dict, list]:
    if db.exists():
        raise InputError(f"DB가 이미 있음: {db.name} - 덮어쓰지 않으니 새 이름을 줄 것")
    inputs = [(t, read_csv(data / f"{t}.csv", cols), cols) for t, cols in TABLES]
    con = connect(db)
    counts, problems = {}, []
    ok = False
    try:
        con.execute("BEGIN")  # 표 만들기와 넣기를 한 묶음으로 - 중간에 멈추면 아무것도 남지 않음
        for stmt in [s for s in SCHEMA.split(";") if s.strip()]:
            con.execute(stmt)
        for table, rows, cols in inputs:
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
            counts[table] = 0
            for lineno, values in rows:
                try:
                    con.execute(sql, values)
                    counts[table] += 1
                except sqlite3.IntegrityError as e:  # 제약 위반은 그 문장만 되돌려짐 - 묶음은 계속
                    problems.append((f"{table}.csv", lineno, str(e), values))
        if problems and rejects is None:
            con.execute("ROLLBACK")
        else:
            con.execute("COMMIT")
            ok = True
    finally:
        con.close()
        if not ok:
            db.unlink(missing_ok=True)  # 되돌렸으면 빈 DB 파일도 남기지 않음
    if problems and rejects is not None:
        with open(rejects, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["file", "line", "reason", "values"])
            for name, lineno, reason, values in problems:
                w.writerow([name, lineno, reason, "|".join("" if v is None else v for v in values)])
    return (counts if ok else {}), problems


# ---------------------------------------------------------------- 분석 쿼리

def query_files(qdir: Path) -> list[Path]:
    if not qdir.is_dir():
        raise InputError(f"쿼리 폴더가 없음: {qdir}")
    files = sorted(qdir.glob("*.sql"))
    if not files:
        raise InputError(f"쿼리 폴더에 .sql 파일이 없음: {qdir}")
    return files


def describe(sql: str) -> str:
    for line in sql.splitlines():
        line = line.strip()
        if line.startswith("--") and not EXPECT_SEARCH.match(line):
            return line[2:].strip()
    return ""


def cell(v) -> str:
    return "NULL" if v is None else str(v)


def run_query(con: sqlite3.Connection, path: Path) -> tuple[list[str], list[list[str]]]:
    sql = path.read_text(encoding="utf-8-sig")
    try:
        cur = con.execute(sql)
        rows = cur.fetchall()
    except (sqlite3.Error, sqlite3.Warning) as e:  # 쓰기(읽기 전용이라 거절)·문법 오류·여러 문장
        raise InputError(f"{path.name}: {e.__class__.__name__}: {e}") from None
    if cur.description is None:
        raise InputError(f"{path.name}: 결과가 없는 문장 - 분석 쿼리는 SELECT 하나")
    return [d[0] for d in cur.description], [[cell(v) for v in r] for r in rows]


def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)  # 한글은 두 칸


def table_text(cols: list[str], rows: list[list[str]]) -> str:
    widths = [max(width(c), *(width(r[i]) for r in rows)) if rows else width(c) for i, c in enumerate(cols)]
    pad = lambda v, w: v + " " * (w - width(v))  # noqa: E731
    lines = ["  " + "  ".join(pad(c, w) for c, w in zip(cols, widths)).rstrip()]
    lines += ["  " + "  ".join(pad(v, w) for v, w in zip(r, widths)).rstrip() for r in rows]
    return "\n".join(lines)


def read_expected(path: Path) -> list[list[str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return [row for row in csv.reader(f)]


def report(db: Path, qdir: Path, expected: Path | None, update: bool) -> int:
    files = query_files(qdir)
    if update and expected is None:
        raise InputError("--update에는 --expected 폴더가 필요")
    con = connect_ro(db)
    differ = 0
    try:
        for path in files:
            cols, rows = run_query(con, path)
            note = ""
            if expected is not None:
                exp_file = expected / (path.stem + ".csv")
                got = [cols] + rows
                if update:
                    expected.mkdir(parents=True, exist_ok=True)
                    with open(exp_file, "w", encoding="utf-8", newline="") as f:
                        csv.writer(f, lineterminator="\n").writerows(got)
                    note = " · 기대값을 새로 씀"
                elif not exp_file.is_file():
                    note, differ = " · 기대값 파일 없음", differ + 1
                else:
                    want = read_expected(exp_file)
                    if want == got:
                        note = " · 기대값과 같음"
                    else:
                        differ += 1
                        bad = next((i for i in range(max(len(want), len(got))) if i >= len(want) or i >= len(got) or want[i] != got[i]), 0)
                        w = ",".join(want[bad]) if bad < len(want) else "(없음)"
                        g = ",".join(got[bad]) if bad < len(got) else "(없음)"
                        note = f" · 기대값과 다름({bad + 1}번째 줄: 기대 {w} · 실제 {g})"
            print(f"== {path.stem} - {describe(path.read_text(encoding='utf-8-sig'))}  행 {len(rows)}개{note}")
            print(table_text(cols, rows))
    finally:
        con.close()
    print(f"결과: 쿼리 {len(files)}개" + (f" · 기대값과 다름 {differ}개" if expected is not None and not update else ""))
    return 1 if differ else 0


def plan(db: Path, qdir: Path) -> int:
    files = query_files(qdir)
    con = connect_ro(db)
    bad = 0
    try:
        for path in files:
            sql = path.read_text(encoding="utf-8-sig")
            try:
                details = [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql).fetchall()]
            except sqlite3.Error as e:
                raise InputError(f"{path.name}: {e}") from None
            want = EXPECT_SEARCH.findall(sql)
            scans = [t for t in want if any(re.match(rf"SCAN {t}\b", d) for d in details)]  # 출력 꼴은 판마다 바뀔 수 있어 첫 낱말만 봄
            mark = f" · 위반: {', '.join(scans)} 표를 처음부터 끝까지 읽음(SCAN)" if scans else (f" · {', '.join(want)}: SEARCH(인덱스로 일부만)" if want else "")
            bad += bool(scans)
            print(f"== {path.stem}{mark}")
            for d in details:
                print(f"  {d}")
    finally:
        con.close()
    print(f"결과: 쿼리 {len(files)}개 · 계획 위반 {bad}개")
    return 1 if bad else 0


# ---------------------------------------------------------------- 함정 시연

def demo() -> int:
    con = sqlite3.connect(":memory:", isolation_level=None)
    q = lambda sql, *a: con.execute(sql, a).fetchall()  # noqa: E731
    results = []

    def show(n: int, title: str, wrong: str, right: str, ok: bool) -> None:
        results.append(ok)
        print(f"함정 {n} {title}\n  잘못: {wrong}\n  바름: {right}\n  -> {'보임' if ok else '보이지 않음(SQLite 판이 다를 수 있음)'}")

    con.execute("CREATE TABLE loose (amount INTEGER)")
    con.execute("CREATE TABLE strict_t (amount INTEGER) STRICT")
    q("INSERT INTO loose VALUES ('n/a'), ('12000')")
    typ = q("SELECT amount, typeof(amount) FROM loose")
    try:
        q("INSERT INTO strict_t VALUES ('n/a')")
        err = "들어감"
    except sqlite3.IntegrityError as e:
        err = str(e)
    show(1, "형 맞춤: STRICT가 아닌 표의 INTEGER 열", f"'n/a'와 '12000'을 넣으면 {typ}", f"STRICT 표는 거절: {err}",
         typ == [("n/a", "text"), (12000, "integer")] and "cannot store TEXT" in err)

    q("CREATE TABLE amt (v)")
    q("INSERT INTO amt VALUES (10000), (20000), ('n/a')")
    bad_avg, good_avg = q("SELECT avg(v) FROM amt")[0][0], q("SELECT avg(v) FROM amt WHERE typeof(v) IN ('integer', 'real')")[0][0]
    show(2, "avg는 숫자로 보이지 않는 글자를 0으로 셈", f"10000·20000·'n/a'의 avg = {bad_avg}", f"숫자만 avg = {good_avg}",
         bad_avg == 10000.0 and good_avg == 15000.0)

    a = q("SELECT 1 / 3, 100 * 1 / 3, 7 / 2")[0]
    b = q("SELECT 1.0 / 3, round(100.0 * 1 / 3, 1), 7 / 2.0")[0]
    show(3, "정수끼리 나누면 정수", f"1/3 = {a[0]} · 100*1/3 = {a[1]} · 7/2 = {a[2]}", f"1.0/3 = {round(b[0], 4)} · round(100.0*1/3, 1) = {b[1]} · 7/2.0 = {b[2]}",
         a == (0, 33, 3) and b[1] == 33.3 and b[2] == 3.5)

    q("CREATE TABLE cust (id INTEGER, region TEXT)")
    q("INSERT INTO cust VALUES (1, '영남'), (2, NULL), (3, '호남')")
    c = q("SELECT count(*), count(region) FROM cust")[0]
    s = q("SELECT sum(id), total(id) FROM cust WHERE id > 10")[0]
    show(4, "NULL과 집계", f"count(region) = {c[1]}(NULL 빼고) · 빈 묶음의 sum = {s[0]}", f"count(*) = {c[0]} · 빈 묶음의 total = {s[1]}",
         c == (3, 2) and s == (None, 0.0))

    q("CREATE TABLE day (id INTEGER, d TEXT, amount INTEGER)")
    q("INSERT INTO day VALUES (1, '2026-01-05', 10000), (2, '2026-01-05', 20000), (3, '2026-01-06', 5000)")
    rng = [r[0] for r in q("SELECT sum(amount) OVER (ORDER BY d) FROM day ORDER BY d, id")]
    rows = [r[0] for r in q("SELECT sum(amount) OVER (ORDER BY d, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) FROM day ORDER BY d, id")]
    show(5, "창 함수의 기본 틀은 RANGE(같은 값은 한 덩어리)", f"ORDER BY d만: 누적 {rng}", f"ORDER BY d, id ROWS: 누적 {rows}",
         rng == [30000, 30000, 35000] and rows == [10000, 30000, 35000])

    q("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
    q("CREATE TABLE child (id INTEGER, parent_id INTEGER REFERENCES parent(id))")
    off = q("PRAGMA foreign_keys")[0][0]
    q("INSERT INTO child VALUES (1, 99)")
    orphans = q("SELECT count(*) FROM child WHERE parent_id NOT IN (SELECT id FROM parent)")[0][0]
    q("PRAGMA foreign_keys = ON")
    try:
        q("INSERT INTO child VALUES (2, 98)")
        fk = "들어감"
    except sqlite3.IntegrityError as e:
        fk = str(e)
    show(6, "외래 키는 기본으로 꺼짐", f"PRAGMA foreign_keys = {off} → 없는 부모를 가리키는 줄 {orphans}개가 들어감", f"켜면: {fk}",
         off == 0 and orphans == 1 and fk == "FOREIGN KEY constraint failed")

    q("CREATE TABLE txt (v TEXT)")
    q("INSERT INTO txt VALUES ('9'), ('10'), ('100')")
    as_text = [r[0] for r in q("SELECT v FROM txt ORDER BY v")]
    as_num = [r[0] for r in q("SELECT v FROM txt ORDER BY CAST(v AS INTEGER)")]
    show(7, "글자로 저장한 숫자의 정렬", f"ORDER BY v: {as_text}", f"ORDER BY CAST(v AS INTEGER): {as_num}",
         as_text == ["10", "100", "9"] and as_num == ["9", "10", "100"])

    q("CREATE TABLE o (id INTEGER PRIMARY KEY, order_date TEXT)")
    q("CREATE INDEX idx_o_date ON o(order_date)")
    p_func = [r[3] for r in q("EXPLAIN QUERY PLAN SELECT count(*) FROM o WHERE substr(order_date, 1, 7) = '2026-03'")]
    p_range = [r[3] for r in q("EXPLAIN QUERY PLAN SELECT count(*) FROM o WHERE order_date >= '2026-03-01' AND order_date < '2026-04-01'")]
    show(8, "열에 함수를 씌우면 인덱스를 못 씀", f"substr(order_date, 1, 7) = '2026-03': {' / '.join(p_func)}",
         f"order_date 범위 조건: {' / '.join(p_range)}",
         any(d.startswith("SCAN o") for d in p_func) and any(d.startswith("SEARCH o USING") for d in p_range))
    con.close()
    print(f"결과: 함정 {len(results)}개 중 {sum(results)}개를 이 PC의 SQLite {sqlite3.sqlite_version}에서 보임")
    return 0 if all(results) else 1


# ---------------------------------------------------------------- 명령

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="sqlitelab.py", description="SQLite 분석 프로젝트 도구")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("load")
    a.add_argument("db")
    a.add_argument("--data", required=True)
    a.add_argument("--rejects")
    a = sub.add_parser("report")
    a.add_argument("db")
    a.add_argument("--queries", required=True)
    a.add_argument("--expected")
    a.add_argument("--update", action="store_true")
    a = sub.add_parser("plan")
    a.add_argument("db")
    a.add_argument("--queries", required=True)
    sub.add_parser("demo")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "load":
            counts, problems = load(Path(args.db), Path(args.data), Path(args.rejects) if args.rejects else None)
            for name, lineno, reason, values in problems[:MAX_SHOW]:
                print(f"  {name} {lineno}번째 줄: {reason}  ({', '.join('NULL' if v is None else v for v in values)})")
            if len(problems) > MAX_SHOW:
                print(f"  … 그 밖에 {len(problems) - MAX_SHOW}줄")
            if counts:
                print("넣음: " + " · ".join(f"{t} {n}줄" for t, n in counts.items()) + (f" · 거절 {len(problems)}줄({args.rejects})" if problems else ""))
                return 1 if problems else 0
            print(f"넣지 않음: 문제 있는 줄 {len(problems)}개 - 모두 되돌림(DB 파일도 만들지 않음). 빼고 넣으려면 --rejects 파일")
            return 2
        if args.cmd == "report":
            return report(Path(args.db), Path(args.queries), Path(args.expected) if args.expected else None, args.update)
        if args.cmd == "plan":
            return plan(Path(args.db), Path(args.queries))
        return demo()
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
