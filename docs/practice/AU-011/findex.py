r"""로컬 파일 인덱스와 검색 (가이드 AU-011 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(sqlite3·os)만 쓴다. SQLite FTS5의 trigram 토크나이저로 한국어도 부분 일치 검색한다.

    python findex.py index <폴더> [--db findex.sqlite] [--ext .txt .md ...] [--max-kb 1024]
    python findex.py search "검색어 ..." [--db findex.sqlite] [--limit 20]
    python findex.py stats [--db findex.sqlite]

설계 근거 (2026-11-26 확인):
- SQLite FTS5 trigram 토크나이저: 토큰이 아니라 '부분 문자열'로 찾는다. 기본은 대소문자 무시.
  단, 3글자(유니코드 문자) 미만 검색어는 전문 검색(MATCH)으로 어떤 행도 찾지 못한다
  -> 이 도구는 2글자 이하 검색어를 LIKE(전체 훑기)로 찾는다(한국어 2음절 단어가 많기 때문).
- FTS5 문자열은 큰따옴표로 감싸면 AND·OR·NOT 같은 연산자로 해석되지 않는다(따옴표는 "" 로 이스케이프).
- MATCH 결과는 ORDER BY rank 로 관련도 순 정렬, snippet()으로 일치 부분 강조.
- Python sqlite3: 값은 문자열로 이어 붙이지 말고 ? 자리표시자로 넘긴다(SQL 주입 방지).
- os.walk(topdown=True)에서 dirnames를 고치면 그 하위 폴더로 내려가지 않는다(가지치기).

종료 코드: 0 정상(검색 결과 0건 포함), 2 인수·입력 오류, 3 실행 오류.
색인 DB에는 문서 본문 사본이 들어간다. 원본만큼 민감한 파일로 다뤄라.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sqlite3
import sys
import time
import traceback
from pathlib import Path

DEFAULT_EXT = [".txt", ".md", ".csv", ".py", ".ps1", ".json", ".html", ".log"]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "$recycle.bin"}
EXIT_OK, EXIT_INPUT, EXIT_RUN = 0, 2, 3
MIN_MATCH_CHARS = 3  # trigram: 3글자 미만은 MATCH로 찾을 수 없음

# docs(FTS5)의 rowid = files.id. 갱신·삭제는 rowid로 한다.
# (처음 버전은 'delete from docs where path = ?'를 썼는데, path가 색인되지 않은 열이라 파일마다 표 전체를 훑어
#  3,000개 첫 색인에 79초가 걸렸다 — rowid로 바꾼 뒤의 시간은 실습 기록 참고)
SCHEMA = """
create table if not exists meta(key text primary key, value text);
create table if not exists files(id integer primary key, path text unique not null, size integer not null,
                                 mtime_ns integer not null, indexed_at text not null);
create virtual table if not exists docs using fts5(path unindexed, body, tokenize='trigram');
"""


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def connect(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(db)
    try:
        con.executescript(SCHEMA)
    except sqlite3.Error:
        con.close()  # 손상된 DB 등으로 실패해도 파일 잠금을 남기지 않는다(Windows)
        raise
    return con


def read_text(p: Path) -> str | None:
    """텍스트로 읽을 수 있으면 문자열, 바이너리·해석 불가면 None."""
    data = p.read_bytes()
    if b"\x00" in data[:8192]:
        return None
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def index_folder(con: sqlite3.Connection, root: Path, exts: set[str], max_bytes: int) -> dict[str, int]:
    root = root.resolve()
    if not root.is_dir():
        raise InputError(f"폴더가 없습니다: {root}")
    saved = con.execute("select value from meta where key='root'").fetchone()
    if saved and saved[0] != str(root):
        raise InputError("이 DB는 다른 폴더의 색인입니다. 폴더마다 DB를 따로 쓰세요(--db).")
    con.execute("insert or replace into meta values('root', ?)", (str(root),))

    known = {r[0]: (r[1], r[2]) for r in con.execute("select path, size, mtime_ns from files")}
    ids = dict(con.execute("select path, id from files"))
    counts = dict(added=0, updated=0, unchanged=0, removed=0, skipped_big=0, skipped_binary=0)
    seen: set[str] = set()
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    for dirpath, dirnames, filenames in os.walk(root):
        # 가지치기: 숨김·의존성·휴지통 폴더로 내려가지 않는다
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.suffix.lower() not in exts:
                continue
            rel = p.relative_to(root).as_posix()
            st = p.stat()
            if known.get(rel) == (st.st_size, st.st_mtime_ns):
                seen.add(rel)
                counts["unchanged"] += 1
                continue
            text = None
            if st.st_size > max_bytes:
                counts["skipped_big"] += 1
            else:
                text = read_text(p)
                if text is None:
                    counts["skipped_binary"] += 1
            if text is None:
                continue  # seen에 넣지 않음 -> 예전에 색인됐다면 아래에서 지워진다
            seen.add(rel)
            if rel in ids:
                fid = ids[rel]
                con.execute("update files set size = ?, mtime_ns = ?, indexed_at = ? where id = ?", (st.st_size, st.st_mtime_ns, now, fid))
                con.execute("delete from docs where rowid = ?", (fid,))
                counts["updated"] += 1
            else:
                fid = con.execute("insert into files(path, size, mtime_ns, indexed_at) values (?, ?, ?, ?)",
                                  (rel, st.st_size, st.st_mtime_ns, now)).lastrowid
                counts["added"] += 1
            con.execute("insert into docs(rowid, path, body) values (?, ?, ?)", (fid, rel, text))

    for rel in set(known) - seen:
        con.execute("delete from docs where rowid = ?", (ids[rel],))
        con.execute("delete from files where id = ?", (ids[rel],))
        counts["removed"] += 1
    con.execute("insert or replace into meta values('indexed_at', ?)", (now,))
    con.commit()
    return counts


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def parse_terms(query: str) -> list[str]:
    """공백으로 나눈 단어와 "큰따옴표 문구"를 검색어 목록으로."""
    terms = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', query)]
    if not terms:
        raise InputError("검색어가 비어 있습니다.")
    return terms


def search(con: sqlite3.Connection, query: str, limit: int = 20) -> tuple[list[tuple[str, str]], str]:
    terms = parse_terms(query)
    long_terms = [t for t in terms if len(t) >= MIN_MATCH_CHARS]
    short_terms = [t for t in terms if len(t) < MIN_MATCH_CHARS]
    where, params = [], []
    if long_terms:
        # 큰따옴표로 감싸 AND/OR/NOT/괄호 같은 FTS5 문법으로 해석되지 않게 한다
        where.append("docs match ?")
        params.append(" AND ".join('"' + t.replace('"', '""') + '"' for t in long_terms))
    for t in short_terms:
        where.append("body like ? escape '\\'")
        params.append(f"%{_like_escape(t)}%")
    if long_terms:
        sql = (f"select path, snippet(docs, 1, '[', ']', '…', 12) from docs where {' and '.join(where)} "
               "order by rank limit ?")
        mode = "색인(trigram MATCH)" + (" + 전체 훑기(LIKE)" if short_terms else "")
    else:
        sql = f"select path, body from docs where {' and '.join(where)} order by path limit ?"
        mode = "전체 훑기(LIKE, 3글자 미만 검색어)"
    rows = con.execute(sql, (*params, limit)).fetchall()
    if not long_terms:  # LIKE만 쓴 경우 snippet()을 쓸 수 없으므로 직접 앞뒤를 잘라 보여 준다
        rows = [(p, _excerpt(body, short_terms[0])) for p, body in rows]
    return [(p, " ".join(s.split())) for p, s in rows], mode  # 줄바꿈 등은 한 칸으로


def _excerpt(body: str, term: str, width: int = 24) -> str:
    i = body.lower().find(term.lower())
    if i < 0:
        return ""
    s, e = max(0, i - width), min(len(body), i + len(term) + width)
    text = body[s:i] + "[" + body[i:i + len(term)] + "]" + body[i + len(term):e]
    return ("…" if s else "") + " ".join(text.split()) + ("…" if e < len(body) else "")


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="로컬 파일 인덱스와 검색 (SQLite FTS5 trigram)")
    ap.add_argument("--db", type=Path, default=Path("findex.sqlite"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("index", help="폴더 색인(바뀐 파일만 다시 읽음)")
    i.add_argument("folder", type=Path)
    i.add_argument("--ext", nargs="+", default=DEFAULT_EXT)
    i.add_argument("--max-kb", type=int, default=1024)
    s = sub.add_parser("search", help="검색")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=20)
    sub.add_parser("stats", help="색인 현황")
    a = ap.parse_args(argv)
    con = None
    try:
        con = connect(a.db)
        if a.cmd == "index":
            t0 = time.perf_counter()
            exts = {e.lower() if e.startswith(".") else "." + e.lower() for e in a.ext}
            c = index_folder(con, a.folder, exts, a.max_kb * 1024)
            ms = (time.perf_counter() - t0) * 1000
            print(f"색인: 추가 {c['added']} · 갱신 {c['updated']} · 그대로 {c['unchanged']} · 삭제 {c['removed']} "
                  f"· 건너뜀(크기 {c['skipped_big']}, 바이너리/해석 불가 {c['skipped_binary']}) · {ms:.0f} ms")
        elif a.cmd == "search":
            t0 = time.perf_counter()
            rows, mode = search(con, a.query, a.limit)
            ms = (time.perf_counter() - t0) * 1000
            print(f"{len(rows)}건 · 방식: {mode} · {ms:.1f} ms")
            for path, snip in rows:
                print(f"  {path}  |  {snip}")
        else:
            n = con.execute("select count(*) from files").fetchone()[0]
            meta = dict(con.execute("select key, value from meta"))
            print(f"파일 {n}개 · 마지막 색인 {meta.get('indexed_at', '-')} · DB {a.db.stat().st_size:,} bytes")
        return EXIT_OK
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, sqlite3.Error) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN
    except Exception:
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN
    finally:
        # Windows에서는 연결을 닫지 않으면 DB 파일이 잠겨 지우거나 옮길 수 없다(작성 중 테스트에서 WinError 32로 발견)
        if con is not None:
            con.close()


if __name__ == "__main__":
    sys.exit(main())
