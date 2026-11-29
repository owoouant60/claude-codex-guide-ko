"""todo - 시험(테스트)과 함께 만드는 명령줄 할 일 관리 앱 (가이드 SW-003 실습 자료, MIT — docs/practice/LICENSE).

할 일은 JSON 파일 하나(기본 todo.json)에 저장한다. 한글은 그대로 읽히게 저장한다(ensure_ascii=False).
저장은 같은 폴더의 임시 파일에 다 쓴 뒤 os.replace로 바꿔 넣는다 - 쓰다가 멈춰도 원래 파일은 그대로 남는다.

    python todo.py add "우유 사기" --due 2026-12-01
    python todo.py list            # 끝내지 않은 일만(마감이 이른 순, 마감 없는 일은 뒤)
    python todo.py list --all      # 끝낸 일까지
    python todo.py done 1 / undo 1 / remove 1
종료 코드: 0 성공 · 1 그런 번호가 없음 · 2 입력·파일 오류(잘못된 날짜, 빈 제목, 깨진 JSON 등)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from dataclasses import asdict, dataclass

VERSION = 1
MAX_TITLE = 200


class TodoError(Exception):
    """입력이나 파일이 잘못됨(종료 코드 2)."""


class NotFound(Exception):
    """그런 번호의 할 일이 없음(종료 코드 1)."""


@dataclass
class Item:
    id: int
    title: str
    due: str | None
    done: bool
    created: str


@dataclass
class Store:
    next_id: int
    items: list[Item]


# ---------- 규칙(파일과 상관없는 부분) ----------

def clean_title(title: str) -> str:
    t = " ".join(title.split())  # 앞뒤 빈칸을 지우고, 안의 여러 빈칸은 하나로
    if not t:
        raise TodoError("제목이 비어 있음")
    if len(t) > MAX_TITLE:
        raise TodoError(f"제목이 너무 김({len(t)}자 - {MAX_TITLE}자까지)")
    return t


def parse_due(text: str | None) -> str | None:
    if text is None:
        return None
    try:
        return dt.date.fromisoformat(text.strip()).isoformat()
    except ValueError:
        raise TodoError(f"날짜를 알아보지 못함: {text!r} - 2026-12-01 꼴로 적기") from None


def add(store: Store, title: str, due: str | None, today: dt.date) -> Item:
    item = Item(store.next_id, clean_title(title), parse_due(due), False, today.isoformat())
    store.items.append(item)
    store.next_id += 1  # 지운 번호는 다시 쓰지 않는다
    return item


def find(store: Store, item_id: int) -> Item:
    for it in store.items:
        if it.id == item_id:
            return it
    raise NotFound(f"{item_id}번 할 일이 없음")


def set_done(store: Store, item_id: int, done: bool) -> Item:
    it = find(store, item_id)
    it.done = done
    return it


def remove(store: Store, item_id: int) -> Item:
    it = find(store, item_id)
    store.items.remove(it)
    return it


def ordered(store: Store, include_done: bool) -> list[Item]:
    """끝내지 않은 일 먼저, 그 안에서 마감이 이른 순(마감 없는 일은 뒤), 같으면 번호 순."""
    rows = [it for it in store.items if include_done or not it.done]
    return sorted(rows, key=lambda it: (it.done, it.due is None, it.due or "", it.id))


def is_overdue(it: Item, today: dt.date) -> bool:
    return not it.done and it.due is not None and dt.date.fromisoformat(it.due) < today


def render(rows: list[Item], today: dt.date) -> str:
    if not rows:
        return "할 일이 없습니다."
    lines = []
    for it in rows:
        mark = "[x]" if it.done else "[ ]"
        due = f" (마감 {it.due}{', 지남' if is_overdue(it, today) else ''})" if it.due else ""
        lines.append(f"{mark} {it.id:>3}  {it.title}{due}")
    return "\n".join(lines)


# ---------- 파일 ----------

def load(path: str) -> Store:
    """파일이 없으면 빈 목록. 깨졌으면 TodoError(그리고 파일은 건드리지 않는다)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return Store(1, [])
    except json.JSONDecodeError as e:
        raise TodoError(f"{path}: JSON이 깨짐({e.lineno}번째 줄 {e.colno}번째 글자) - 파일을 고치거나 다른 이름으로 옮긴 뒤 다시 실행") from None
    except UnicodeDecodeError:
        raise TodoError(f"{path}: UTF-8로 읽지 못함") from None
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise TodoError(f"{path}: 이 프로그램이 아는 형식(version {VERSION})이 아님")
    try:
        items = [Item(int(d["id"]), str(d["title"]), d.get("due"), bool(d["done"]), str(d["created"])) for d in data["items"]]
        store = Store(int(data["next_id"]), items)
    except (KeyError, TypeError, ValueError):
        raise TodoError(f"{path}: 항목의 형식이 맞지 않음") from None
    for it in store.items:
        it.due = parse_due(it.due)  # 손으로 고친 파일의 날짜도 확인
    return store


def save(store: Store, path: str) -> None:
    """같은 폴더의 임시 파일에 다 쓴 뒤 os.replace로 바꿔 넣는다. 중간에 실패하면 임시 파일을 지우고 원래 파일은 그대로."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".todo-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"version": VERSION, "next_id": store.next_id, "items": [asdict(it) for it in store.items]},
                      f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ---------- 명령줄 ----------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="할 일 관리(JSON 파일 하나에 저장)")
    ap.add_argument("--file", default="todo.json", help="저장 파일(기본 todo.json)")
    ap.add_argument("--today", help="오늘 날짜를 정해 둠(시험용, 2026-12-01 꼴)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="할 일 더하기")
    a.add_argument("title")
    a.add_argument("--due", help="마감 날짜(2026-12-01 꼴)")
    ls = sub.add_parser("list", help="목록 보기")
    ls.add_argument("--all", action="store_true", help="끝낸 일까지")
    for name, text in (("done", "끝냄"), ("undo", "끝내지 않음으로 되돌림"), ("remove", "지움")):
        p = sub.add_parser(name, help=text)
        p.add_argument("id", type=int)
    args = ap.parse_args(argv)
    try:
        today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    except ValueError:
        print(f"입력 오류: --today 날짜를 알아보지 못함: {args.today!r}", file=sys.stderr)
        return 2
    try:
        store = load(args.file)
        if args.cmd == "list":
            print(render(ordered(store, args.all), today))
            return 0
        if args.cmd == "add":
            it = add(store, args.title, args.due, today)
            msg = f"더함: {it.id}번 {it.title}" + (f" (마감 {it.due})" if it.due else "")
        elif args.cmd in ("done", "undo"):
            it = set_done(store, args.id, args.cmd == "done")
            msg = f"{'끝냄' if it.done else '되돌림'}: {it.id}번 {it.title}"
        else:
            it = remove(store, args.id)
            msg = f"지움: {it.id}번 {it.title}"
        save(store, args.file)
        print(msg)
        return 0
    except NotFound as e:
        print(f"없음: {e}", file=sys.stderr)
        return 1
    except TodoError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
