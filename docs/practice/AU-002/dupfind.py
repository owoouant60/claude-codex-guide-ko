"""dupfind - 내용이 같은 중복 파일을 찾고, 남는 사본을 보관 폴더로 옮기는 도구 (가이드 AU-002 실습 자료, MIT — docs/practice/LICENSE).

지우지 않는다. 남는 사본은 보관 폴더로 '옮기기'만 하고, 옮긴 목록(CSV)으로 되돌릴 수 있다. 기본은 계획만 보여 주는 드라이런.

    python dupfind.py scan  폴더                      # 중복 묶음과 아낄 수 있는 용량
    python dupfind.py move  폴더 --to 보관폴더          # 무엇을 옮길지 계획만(드라이런)
    python dupfind.py move  폴더 --to 보관폴더 --apply  # 실제로 옮기고 목록(CSV)을 보관 폴더에 남김
    python dupfind.py undo  보관폴더/dupfind-….csv [--apply]   # 옮긴 것을 되돌림
찾는 순서: 크기가 같은 파일끼리 → 앞부분 64 KiB의 SHA-256 → 전체 SHA-256. 같은 파일을 가리키는 두 이름(하드 링크)은 중복으로 세지 않는다.
건너뛰는 것: 심볼릭 링크, 정션(폴더를 다른 폴더로 잇는 Windows의 연결)·그 밖의 재분석 지점 폴더, 빈 파일(--min-size),
보관 폴더와 --exclude로 준 폴더 이름. 계획을 세울 때와 실제로 옮기는 그 자리에서, 옮길 파일의 실제 위치가 찾을 폴더 안인지,
원본 경로와 옮길 곳(보관 폴더 쪽 경로의 각 단계)에 정션·링크가 없는지 다시 본다.
종료 코드: 0 성공 · 1 옮기기·되돌리기에서 건너뛴 것이 있음 · 2 입력 오류(없는 폴더, 다른 드라이브의 보관 폴더, 목록 형식 오류 등)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import stat
import sys
from dataclasses import dataclass, field

HEAD = 64 * 1024
FIELDS = ["original", "moved_to", "sha256", "size", "status"]


class DupError(Exception):
    """입력이 잘못됨(종료 코드 2)."""


@dataclass
class Entry:
    path: str
    size: int
    mtime_ns: int
    key: tuple[int, int]  # (st_dev, st_ino) - 같으면 같은 파일(하드 링크)


@dataclass
class Group:
    sha256: str
    size: int
    keep: Entry
    extra: list[Entry]
    same_file: list[str] = field(default_factory=list)  # 하드 링크로 이어진 다른 이름(옮기지 않음)


# ---------- 찾기 ----------

def sha256_of(path: str, limit: int | None = None) -> str:
    with open(path, "rb") as f:
        if limit is None:
            return hashlib.file_digest(f, "sha256").hexdigest()
        return hashlib.sha256(f.read(limit)).hexdigest()


def is_hold_folder(path: str) -> bool:
    """이 도구가 쓰던 보관 폴더(옮긴 목록이 든 폴더)는 다시 찾지 않는다 - 보관한 사본을 또 옮기지 않게."""
    try:
        return any(n.startswith("dupfind-") and n.endswith(".csv") for n in os.listdir(path))
    except OSError:
        return False


def link_kind(path: str) -> str | None:
    """따라가면 찾을 폴더 밖으로 나갈 수 있는 것의 종류. Windows의 os.walk(followlinks=False)는 정션 안으로 들어가고
    os.path.islink는 정션에 거짓이라, 정션·재분석 지점(reparse point)을 따로 본다."""
    if os.path.islink(path):
        return "링크"
    isjunction = getattr(os.path, "isjunction", None)  # Python 3.12부터
    if isjunction is not None and isjunction(path):
        return "정션"
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)  # Windows에만 있음(3.12 미만 대비)
    except OSError:
        return None
    if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        return "재분석 지점"
    return None


def inside(top: str, path: str) -> bool:
    """path의 실제 위치(링크·정션을 푼 위치)가 top의 실제 위치 안인가."""
    real_top, real = os.path.normcase(os.path.realpath(top)), os.path.normcase(os.path.realpath(path))
    try:
        return os.path.commonpath([real_top, real]) == real_top
    except ValueError:  # 다른 드라이브
        return False


def path_link(base: str, path: str) -> str | None:
    """base 아래에서 path까지 이미 있는 단계 중 링크·정션·재분석 지점인 첫 단계(없으면 None). base 자신은 보지 않음."""
    cur = base
    for part in os.path.relpath(path, base).split(os.sep):
        if part in ("", "."):
            continue
        cur = os.path.join(cur, part)
        if not os.path.lexists(cur):
            return None  # 아직 없는 단계부터는 makedirs가 새로 만듦
        if link_kind(cur):
            return cur
    return None


def walk(top: str, skip_dirs: list[str], exclude_names: set[str], min_size: int) -> tuple[list[Entry], list[str]]:
    """파일 목록과 건너뛴 이유. 심볼릭 링크·정션·재분석 지점 폴더는 따라가지 않고, 링크 파일도 세지 않는다."""
    files, skipped = [], []
    skip_real = [os.path.normcase(os.path.realpath(d)) for d in skip_dirs]
    for root, dirs, names in os.walk(top, followlinks=False):
        keep_dirs = []
        for d in sorted(dirs):
            full = os.path.join(root, d)
            kind = link_kind(full)
            if d in exclude_names or os.path.normcase(os.path.realpath(full)) in skip_real:
                skipped.append(f"폴더 건너뜀: {full}")
            elif kind:
                skipped.append(f"{kind} 폴더 건너뜀(따라가면 찾을 폴더 밖일 수 있음): {full}")
            elif is_hold_folder(full):
                skipped.append(f"보관 폴더로 보여 건너뜀(옮긴 목록 dupfind-*.csv가 있음): {full}")
            else:
                keep_dirs.append(d)
        dirs[:] = keep_dirs
        for n in sorted(names):
            full = os.path.join(root, n)
            if os.path.islink(full):
                skipped.append(f"링크 건너뜀: {full}")
                continue
            try:
                st = os.stat(full)  # DirEntry.stat()은 Windows에서 st_ino·st_dev가 0이라 os.stat을 씀
            except OSError as e:
                skipped.append(f"읽지 못함: {full} ({e.strerror or e})")
                continue
            if st.st_size < min_size:
                continue  # 빈 파일 등(모두 같은 내용이라 중복으로 보지 않음)
            files.append(Entry(full, st.st_size, st.st_mtime_ns, (st.st_dev, st.st_ino)))
    return files, skipped


def choose_keep(entries: list[Entry], rule: str) -> Entry:
    if rule == "newest":
        return min(entries, key=lambda e: (-e.mtime_ns, len(e.path), e.path))
    if rule == "shortest":
        return min(entries, key=lambda e: (len(e.path), e.mtime_ns, e.path))
    return min(entries, key=lambda e: (e.mtime_ns, len(e.path), e.path))  # oldest: 가장 오래된 것을 남김


def find_groups(files: list[Entry], rule: str = "oldest") -> list[Group]:
    by_size: dict[int, list[Entry]] = {}
    for e in files:
        by_size.setdefault(e.size, []).append(e)
    groups = []
    for size, same_size in sorted(by_size.items(), key=lambda kv: -kv[0]):
        if len(same_size) < 2:
            continue
        by_head: dict[str, list[Entry]] = {}
        for e in same_size:
            by_head.setdefault(sha256_of(e.path, HEAD), []).append(e)
        for head_digest, cands in by_head.items():
            if len(cands) < 2:
                continue
            by_full: dict[str, list[Entry]] = {}
            if size <= HEAD:
                by_full[head_digest] = cands  # 앞부분이 곧 파일 전체라 앞부분 해시가 전체 해시
            else:
                for e in cands:
                    by_full.setdefault(sha256_of(e.path), []).append(e)
            for digest, same in by_full.items():
                real: dict[tuple[int, int], list[Entry]] = {}
                for e in same:
                    k = e.key if e.key[1] else (0, id(e))  # st_ino가 0이면 같은 파일인지 알 수 없어 따로 봄
                    real.setdefault(k, []).append(e)
                if len(real) < 2:
                    continue  # 이름만 여럿인 같은 파일(하드 링크) - 옮겨도 용량이 늘지 않음
                heads = [min(v, key=lambda e: e.path) for v in real.values()]
                keep = choose_keep(heads, rule)
                links = [e.path for v in real.values() for e in v if e not in heads]
                groups.append(Group(digest, size, keep, sorted((e for e in heads if e is not keep), key=lambda e: e.path), links))
    return groups


# ---------- 옮기기·되돌리기 ----------

def plan_moves(top: str, hold: str, groups: list[Group], notes: list[str] | None = None) -> list[tuple[Entry, str, str]]:
    """(옮길 파일, 보관 폴더 안의 새 경로, 기대 해시). 새 경로는 원래 폴더 구조를 그대로 따른다.
    실제 위치가 찾을 폴더 밖인 파일은 옮기지 않는다(찾기에서 정션을 건너뛰는 것에 더한 두 번째 확인)."""
    plan = []
    for g in groups:
        for e in g.extra:
            if not inside(top, e.path):
                if notes is not None:
                    notes.append(f"찾을 폴더 밖의 파일이라 옮기지 않음: {e.path}")
                continue
            rel = os.path.relpath(e.path, top)
            plan.append((e, os.path.join(hold, rel), g.sha256))
    return plan


def existing_ancestor(path: str) -> str:
    p = os.path.abspath(path)
    while not os.path.exists(p) and os.path.dirname(p) != p:
        p = os.path.dirname(p)
    return p


def same_drive(a: str, b: str) -> bool:
    """b가 아직 없으면 가장 가까운 있는 상위 폴더로 본다(드라이런은 아무것도 만들지 않음)."""
    try:
        return os.stat(a).st_dev == os.stat(existing_ancestor(b)).st_dev
    except OSError:
        return False


def apply_moves(plan, manifest: str, top: str | None = None, hold: str | None = None) -> tuple[int, list[str]]:
    """하나씩: 옮기는 그 자리에서 위치(찾을 폴더 안·정션 없음)와 해시를 다시 확인하고, 새 경로에 파일이 있으면 건너뛴다(덮어쓰지 않음).
    옮길 곳도 보관 폴더 쪽 경로의 각 단계에 정션·링크가 없는지 본다. 목록은 한 줄씩 바로 씀."""
    moved, skipped = 0, []
    with open(manifest, "x", encoding="utf-8", newline="") as f:  # 같은 이름의 목록이 있으면 덮어쓰지 않음
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for e, dest, digest in plan:
            status = "moved"
            if not os.path.isfile(e.path):
                status = "skipped: 원래 파일이 없어짐"
            elif top is not None and (not inside(top, e.path) or path_link(top, os.path.dirname(e.path))):
                status = "skipped: 원본 경로에 정션·링크가 생겼거나 실제 위치가 찾을 폴더 밖(찾은 뒤 바뀜)"
            elif hold is not None and path_link(hold, os.path.dirname(dest)):
                status = f"skipped: 옮길 곳에 정션·링크가 있음({path_link(hold, os.path.dirname(dest))}) - 보관 폴더 밖으로 나갈 수 있음"
            elif sha256_of(e.path) != digest:
                status = "skipped: 찾은 뒤 내용이 바뀜"
            elif os.path.lexists(dest):
                status = "skipped: 보관 폴더에 같은 이름이 있음"
            else:
                try:
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    os.rename(e.path, dest)  # 같은 드라이브 안에서 옮김(Windows는 대상이 있으면 FileExistsError)
                except OSError as err:
                    status = f"skipped: 옮기지 못함({err.strerror or err})"
            w.writerow({"original": e.path, "moved_to": dest, "sha256": digest, "size": e.size, "status": status})
            f.flush()
            if status == "moved":
                moved += 1
            else:
                skipped.append(f"{e.path} - {status[9:]}")
    return moved, skipped


def read_manifest(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    except OSError as e:
        raise DupError(f"{path}: 읽지 못함({e.strerror or e})") from None
    except UnicodeDecodeError:
        raise DupError(f"{path}: UTF-8로 읽지 못함") from None
    if not rows or set(FIELDS) - set(rows[0]):
        raise DupError(f"{path}: 옮긴 목록의 머리글({','.join(FIELDS)})이 아님")
    return rows


def undo(rows: list[dict], apply: bool) -> tuple[list[str], list[str]]:
    """옮긴 것만 원래 자리로. 원래 자리에 파일이 다시 생겼거나, 보관한 파일이 바뀌었으면 건너뜀."""
    done, skipped = [], []
    for r in rows:
        if r["status"] != "moved":
            continue
        src, back = r["moved_to"], r["original"]
        if not os.path.isfile(src):
            skipped.append(f"{back} - 보관 폴더에 파일이 없음")
        elif os.path.lexists(back):
            skipped.append(f"{back} - 원래 자리에 파일이 있음(덮어쓰지 않음)")
        elif sha256_of(src) != r["sha256"]:
            skipped.append(f"{back} - 보관한 뒤 내용이 바뀜")
        else:
            if apply:
                os.makedirs(os.path.dirname(back), exist_ok=True)
                os.rename(src, back)
            done.append(back)
    return done, skipped


# ---------- 출력 ----------

def human(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


def render_groups(groups: list[Group], top: str) -> str:
    if not groups:
        return "중복 파일이 없습니다."
    lines = []
    for k, g in enumerate(groups, 1):
        lines.append(f"묶음 {k}: {human(g.size)} · SHA-256 {g.sha256[:12]}… · {1 + len(g.extra)}개")
        lines.append(f"  남김  {os.path.relpath(g.keep.path, top)}")
        for e in g.extra:
            lines.append(f"  사본  {os.path.relpath(e.path, top)}")
        for p in g.same_file:
            lines.append(f"  (같은 파일의 다른 이름 - 옮기지 않음) {os.path.relpath(p, top)}")
    saved = sum(g.size * len(g.extra) for g in groups)
    lines.append(f"합계: 묶음 {len(groups)}개 · 남는 사본 {sum(len(g.extra) for g in groups)}개 · 아낄 수 있는 용량 {human(saved)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="중복 파일 찾기와 보관 폴더로 옮기기(지우지 않음)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scan", "move"):
        p = sub.add_parser(name)
        p.add_argument("folder")
        p.add_argument("--min-size", type=int, default=1, help="이보다 작은 파일은 보지 않음(기본 1바이트 - 빈 파일 빼기)")
        p.add_argument("--exclude", action="append", default=[], help="건너뛸 폴더 이름(여러 번)")
        p.add_argument("--keep", choices=["oldest", "newest", "shortest"], default="oldest", help="묶음에서 남길 파일")
        p.add_argument("--json", action="store_true")
        if name == "move":
            p.add_argument("--to", required=True, help="보관 폴더(같은 드라이브)")
            p.add_argument("--apply", action="store_true", help="실제로 옮김(없으면 계획만)")
    u = sub.add_parser("undo")
    u.add_argument("manifest")
    u.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "undo":
            done, skipped = undo(read_manifest(a.manifest), a.apply)
            for p in done:
                print(f"{'되돌림' if a.apply else '되돌릴 것'}: {p}")
            for s in skipped:
                print(f"건너뜀: {s}")
            print(f"결과: {'되돌림' if a.apply else '되돌릴 것(드라이런 - --apply로 실행)'} {len(done)}개 · 건너뜀 {len(skipped)}개")
            return 1 if skipped else 0
        top = os.path.abspath(a.folder)
        if not os.path.isdir(top):
            raise DupError(f"폴더가 없음: {a.folder}")
        hold = os.path.abspath(a.to) if a.cmd == "move" else None
        if hold and os.path.normcase(hold) == os.path.normcase(top):
            raise DupError("보관 폴더가 찾을 폴더와 같음")
        if link_kind(top):
            print(f"참고: 찾을 폴더가 {link_kind(top)} - 실제 위치 {os.path.realpath(top)}를 찾음")
        files, skipped = walk(top, [hold] if hold else [], set(a.exclude), max(1, a.min_size))
        groups = find_groups(files, a.keep)
        if a.json and a.cmd == "scan":
            print(json.dumps({"files": len(files), "groups": [{"sha256": g.sha256, "size": g.size, "keep": g.keep.path,
                                                               "extra": [e.path for e in g.extra], "same_file": g.same_file}
                                                              for g in groups],
                              "reclaimable": sum(g.size * len(g.extra) for g in groups), "skipped": skipped},
                             ensure_ascii=False, indent=1))
            return 0
        print(f"살펴본 파일 {len(files)}개" + (f" · 건너뜀 {len(skipped)}개" if skipped else ""))
        for s in skipped:
            print(f"  {s}")
        print(render_groups(groups, top))
        if a.cmd == "scan":
            return 0
        notes: list[str] = []
        plan = plan_moves(top, hold, groups, notes)
        for n in notes:
            print(f"건너뜀: {n}")
        if not plan:
            return 1 if notes else 0
        if not same_drive(top, hold):
            raise DupError("보관 폴더가 다른 드라이브에 있음 - 같은 드라이브에 두기(옮기기만 하고 복사·지우기는 하지 않음)")
        if not a.apply:
            for e, dest, _ in plan:
                print(f"옮길 것: {os.path.relpath(e.path, top)} → {dest}")
            print(f"결과: 옮길 것 {len(plan)}개(드라이런 - --apply로 실행, 아무것도 옮기거나 만들지 않았음)")
            return 0
        os.makedirs(hold, exist_ok=True)
        manifest = os.path.join(hold, f"dupfind-{dt.datetime.now():%Y%m%d-%H%M%S}.csv")
        moved, bad = apply_moves(plan, manifest, top, hold)
        for s in bad:
            print(f"건너뜀: {s}")
        print(f"결과: 옮김 {moved}개 · 건너뜀 {len(bad)}개 · 옮긴 목록 {manifest}")
        return 1 if bad else 0
    except DupError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    except FileExistsError as e:
        print(f"입력 오류: 옮긴 목록 파일이 이미 있음({e.filename}) - 잠시 뒤 다시 실행", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
