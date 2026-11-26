r"""로컬 파일 인덱스와 검색 (가이드 AU-011 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리(sqlite3·os)만 쓴다. SQLite FTS5의 trigram 토크나이저로 한국어도 부분 일치 검색한다.

    python findex.py index <폴더> [--db findex.sqlite] [--ext .txt .md ...] [--max-kb 1024] [--commit-every 500]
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
- os.walk는 기본으로 심볼릭 링크 폴더로 내려가지 않지만, Windows 디렉터리 연결(junction)은 링크로 보지 않아
  내려간다(이 PC에서 확인) -> 링크·연결·루트 밖을 가리키는 재분석 지점은 모두 따라가지 않는다(os.path.isjunction, 3.12+).
- os.walk는 onerror를 주지 않으면 폴더를 읽지 못한 오류를 조용히 무시한다 -> onerror로 받아 '건너뜀' 목록에 남긴다.
- 숨김: 이름이 점(.)으로 시작하는 폴더와 Windows '숨김' 속성(st_file_attributes) 폴더를 건너뛴다.

범위 약속: 색인 폴더 밖의 파일은 읽지 않고, 어떤 파일도 고치지 않는다. 읽지 못한 파일은 건너뛰고 이유를 보여 준다.

필요한 Python: 3.12 이상(디렉터리 연결을 알아보는 os.path.isjunction이 3.12에서 추가됨). 더 낮으면 안내 후 종료 코드 2.

종료 코드: 0 정상(검색 결과 0건 포함), 2 인수·입력 오류(낮은 Python 포함), 3 실행 오류.
색인 DB에는 문서 본문 사본이 들어간다. 원본만큼 민감한 파일로 다뤄라.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sqlite3
import stat
import sys
import time
import traceback
from pathlib import Path

DEFAULT_EXT = [".txt", ".md", ".csv", ".py", ".ps1", ".json", ".html", ".log"]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "$recycle.bin"}
EXIT_OK, EXIT_INPUT, EXIT_RUN = 0, 2, 3
MIN_MATCH_CHARS = 3  # trigram: 3글자 미만은 MATCH로 찾을 수 없음
SHOW_SKIPPED = 10  # 색인 결과에 이유와 함께 보여 줄 '건너뜀' 항목 수
MIN_PYTHON = (3, 12)  # os.path.isjunction(3.12에서 추가) — 없으면 연결을 못 알아봐 폴더 밖으로 나갈 수 있다


def python_problem(version=sys.version_info) -> str | None:
    """이 Python으로 범위 약속을 지킬 수 없으면 안내 문구, 괜찮으면 None."""
    if tuple(version[:2]) < MIN_PYTHON:
        need = ".".join(map(str, MIN_PYTHON))
        return (f"Python {need} 이상이 필요합니다(지금 {version[0]}.{version[1]}). 디렉터리 연결(junction)을 알아보는 "
                f"os.path.isjunction이 {need}에서 추가됐기 때문입니다.")
    return None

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


HIDDEN = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2)
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _escapes(path: str, st: os.stat_result, root: Path) -> bool:
    """따라가면 안 되는 항목인가: 심볼릭 링크, 디렉터리 연결(junction·탑재 지점), 실제 위치가 루트 밖인 재분석 지점.

    os.walk는 심볼릭 링크 폴더로는 내려가지 않지만 디렉터리 연결(junction)로는 내려간다(Windows, 2026-11-26 이 PC에서 확인).
    연결이 루트 안을 가리키더라도 자기 자신을 가리키면 끝없이 돌 수 있어 연결은 모두 따라가지 않는다.
    """
    if stat.S_ISLNK(st.st_mode) or os.path.isjunction(path):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & REPARSE) and not Path(os.path.realpath(path)).is_relative_to(root)


def index_folder(con: sqlite3.Connection, root: Path, exts: set[str], max_bytes: int,
                 commit_every: int = 500, progress=None) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """폴더를 색인한다. (개수 사전, 건너뛴 항목 [(상대 경로, 이유)])를 돌려준다.

    범위 약속: 색인 루트 밖으로 나가지 않는다 — 링크·연결(junction)은 따라가지 않고, 그 밖의 재분석 지점은
    실제 위치가 루트 안일 때만 읽는다. 읽을 수 없는 파일·폴더는 건너뛰고 이유를 남긴다(전체 실행은 계속).
    commit_every개를 반영할 때마다 저장하고 progress(문자열)를 부른다.
    """
    root = root.resolve()
    if not root.is_dir():
        raise InputError(f"폴더가 없습니다: {root}")
    saved = con.execute("select value from meta where key='root'").fetchone()
    if saved and saved[0] != str(root):
        raise InputError("이 DB는 다른 폴더의 색인입니다. 폴더마다 DB를 따로 쓰세요(--db).")
    con.execute("insert or replace into meta values('root', ?)", (str(root),))

    known = {r[0]: (r[1], r[2]) for r in con.execute("select path, size, mtime_ns from files")}
    ids = dict(con.execute("select path, id from files"))
    counts = dict(added=0, updated=0, unchanged=0, removed=0, skipped_big=0, skipped_binary=0,
                  skipped_link=0, skipped_error=0)
    problems: list[tuple[str, str]] = []
    seen: set[str] = set()
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    def rel_of(path) -> str:
        try:
            return Path(path).relative_to(root).as_posix() or "."
        except ValueError:
            return str(path)

    def skip(kind: str, rel: str, why: str) -> None:
        counts[kind] += 1
        problems.append((rel, why))

    def on_walk_error(err: OSError) -> None:  # os.walk는 onerror가 없으면 폴더 읽기 오류를 조용히 무시한다
        skip("skipped_error", rel_of(err.filename) if err.filename else "?",
             f"폴더를 읽지 못함({type(err).__name__}: {err.strerror})")

    checked = changed = 0
    for dirpath, dirnames, filenames in os.walk(root, onerror=on_walk_error):
        keep = []
        for d in sorted(dirnames):
            if d.lower() in SKIP_DIRS or d.startswith("."):
                continue
            full = os.path.join(dirpath, d)
            try:
                st = os.lstat(full)
            except OSError as e:
                skip("skipped_error", rel_of(full), f"폴더 정보를 읽지 못함({type(e).__name__}: {e.strerror})")
                continue
            if _escapes(full, st, root):
                skip("skipped_link", rel_of(full), "링크·연결 폴더라 따라가지 않음")
            elif not getattr(st, "st_file_attributes", 0) & HIDDEN:
                keep.append(d)
        # 가지치기: 의존성·휴지통 폴더, 점(.)으로 시작하는 폴더, Windows 숨김 속성 폴더, 링크·연결 폴더로 내려가지 않는다
        dirnames[:] = keep
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.suffix.lower() not in exts:
                continue
            rel = p.relative_to(root).as_posix()
            checked += 1
            try:
                st = os.lstat(p)  # 링크를 따라가지 않는 정보(일반 파일이면 stat과 같음)
                if _escapes(str(p), st, root):
                    skip("skipped_link", rel, "링크라 따라가지 않음")
                    continue
                if known.get(rel) == (st.st_size, st.st_mtime_ns):
                    seen.add(rel)
                    counts["unchanged"] += 1
                    continue
                if st.st_size > max_bytes:
                    skip("skipped_big", rel, f"크기 {st.st_size:,} bytes > 한도 {max_bytes:,} bytes")
                    continue
                text = read_text(p)
            except OSError as e:
                skip("skipped_error", rel, f"읽지 못함({type(e).__name__}: {e.strerror})")
                if rel in known:
                    seen.add(rel)  # 잠깐 잠긴 파일일 수 있으므로 예전 색인은 지우지 않고 다음 실행에서 다시 본다
                continue
            if text is None:
                skip("skipped_binary", rel, "바이너리이거나 UTF-8·CP949로 해석 불가")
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
            changed += 1
            if changed % commit_every == 0:
                con.commit()  # 나눠 저장: 큰 폴더에서 중간에 끊겨도 여기까지는 남고, 다음 실행은 남은 파일만 읽는다
                if progress:
                    progress(f"진행: {checked}개 확인 · {changed}개 반영(저장됨)")

    for rel in set(known) - seen:
        con.execute("delete from docs where rowid = ?", (ids[rel],))
        con.execute("delete from files where id = ?", (ids[rel],))
        counts["removed"] += 1
    con.execute("insert or replace into meta values('indexed_at', ?)", (now,))
    con.commit()
    return counts, problems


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
    i.add_argument("--commit-every", type=int, default=500, help="이 개수만큼 반영할 때마다 저장하고 진행 상황을 알림")
    s = sub.add_parser("search", help="검색")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=20)
    sub.add_parser("stats", help="색인 현황")
    a = ap.parse_args(argv)
    problem = python_problem()
    if problem:
        print(f"입력 오류: {problem}", file=sys.stderr)
        return EXIT_INPUT
    con = None
    try:
        con = connect(a.db)
        if a.cmd == "index":
            t0 = time.perf_counter()
            exts = {e.lower() if e.startswith(".") else "." + e.lower() for e in a.ext}
            if a.commit_every < 1:
                raise InputError("--commit-every는 1 이상이어야 합니다.")
            c, problems = index_folder(con, a.folder, exts, a.max_kb * 1024, a.commit_every,
                                       progress=lambda s: print(s, file=sys.stderr, flush=True))
            ms = (time.perf_counter() - t0) * 1000
            print(f"색인: 추가 {c['added']} · 갱신 {c['updated']} · 그대로 {c['unchanged']} · 삭제 {c['removed']} · {ms:.0f} ms")
            print(f"건너뜀 {len(problems)}개: 크기 초과 {c['skipped_big']} · 바이너리/해석 불가 {c['skipped_binary']} "
                  f"· 링크·연결 {c['skipped_link']} · 읽기 오류 {c['skipped_error']}")
            for rel, why in problems[:SHOW_SKIPPED]:
                print(f"  건너뜀: {rel}  |  {why}")
            if len(problems) > SHOW_SKIPPED:
                print(f"  … 외 {len(problems) - SHOW_SKIPPED}개")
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
