"""safebackup — 내용 주소(SHA-256) 스냅숏 백업·검증·복원 시험·보관 정리 (가이드 AU-016 실습 자료, MIT — docs/practice/LICENSE).

    python safebackup.py backup <원본> <저장소> [--exclude 패턴]... [--rehash] [--dry-run]
    python safebackup.py list <저장소>
    python safebackup.py verify <저장소> [--snapshot ID | --all]
    python safebackup.py restore <저장소> <ID|latest> <대상 폴더> [--only 패턴]... [--dry-run]
    python safebackup.py restore-test <저장소> [--snapshot ID] [--source <원본>] [--only 패턴]...
    python safebackup.py prune <저장소> --keep-last N [--keep-daily D] [--keep-weekly W] [--yes]

저장소 구조: objects/<앞 2자>/<SHA-256>(파일 내용, 같은 내용은 한 번만) · snapshots/<ID>.json(목록)
· snapshots/<ID>.sha256(목록 자체의 확인 값) · tmp/(쓰는 중) · lock(백업·정리가 진행 중).
- 원본은 읽기만 한다. 파일 내용은 tmp에 다 쓴 뒤 os.replace로 옮기고, 목록(스냅숏)은 맨 마지막에 같은 방식으로 쓴다.
  그래서 중간에 멈춰도 '반쯤 쓴 스냅숏'은 생기지 않는다(목록이 없으면 스냅숏이 아님).
- 목록을 읽을 때마다 확인 값과 맞춰 본다(목록이 망가지면 거절). 확인 값은 서명이 아니라서, 목록과 확인 값을 함께 바꾼 경우는 잡지 못한다.
- 백업과 정리(prune --yes)는 같은 lock을 잡는다. 한쪽이 도는 동안 다른 쪽은 거절한다(진행 중인 백업의 보관본을 지우지 않게).
- 바뀌지 않은 파일(크기·수정 시각이 지난 스냅숏과 같음)은 다시 읽지 않는다. --rehash면 모두 다시 읽는다.
- 읽는 동안 바뀐 파일은 한 번 다시 읽고, 그래도 바뀌면 건너뛰고 알린다. 잠긴 파일·링크도 건너뛰고 알린다(종료 코드 1).
- 복원은 비어 있는 대상 폴더에만 한다. 목록의 경로가 대상 밖(.., 절대 경로, 드라이브)이나 Windows 예약 이름이면,
  또는 같은 경로·대소문자만 다른 경로가 겹치면(Windows에서 서로 덮어씀) 아무것도 쓰기 전에 거절한다.
- 정리(prune)는 --yes가 없으면 계획만 보여 준다. 읽지 못하는 스냅숏이 하나라도 있으면 정리하지 않는다.
종료 코드: 0 문제 없음 · 1 끝냈지만 문제 있음(건너뜀·손상·불일치) · 2 쓰는 법이 틀렸거나, 안전을 위해 거절했거나,
저장소·원본에 닿지 못함(드라이브가 빠짐 등 - 백업을 전혀 하지 못함).
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import uuid
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path

CHUNK = 1024 * 1024
FORMAT = 1
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
LOCK_NOTE = "  알림: lock이 있음 - 백업·정리가 진행 중이면 결과(쓰이지 않는 보관본·임시 파일 수 등)가 달라질 수 있음"


class Refused(Exception):
    """안전을 위해 거절(종료 코드 2)."""


class Changing(Exception):
    """백업하는 동안 파일이 계속 바뀜."""


def is_link(p: Path) -> bool:
    isjunction = getattr(os.path, "isjunction", lambda _: False)
    return os.path.islink(p) or isjunction(p)


def safe_rel(rel: str) -> bool:
    """목록의 경로가 대상 폴더 안의 평범한 상대 경로인가(.., 절대 경로, 드라이브, 역슬래시, ':'(대체 데이터 스트림), 예약 이름 거절)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel or re.match(r"^[A-Za-z]:", rel):
        return False
    for part in rel.split("/"):
        if part in ("", ".", "..") or ":" in part or part.rstrip(" .") != part:
            return False
        if part.split(".")[0].upper() in RESERVED:
            return False
    return True


def matches(patterns, rel: str) -> bool:
    return any(fnmatch.fnmatchcase(rel, pat) or fnmatch.fnmatchcase(rel.rsplit("/", 1)[-1], pat)
               or rel.startswith(pat.rstrip("/") + "/") for pat in patterns)


def copy_hash(src: Path, dst: Path) -> str:
    """src를 dst로 복사하며 SHA-256을 계산한다(한 번만 읽음). dst는 디스크에 내려쓴 뒤 닫는다."""
    h = hashlib.sha256()
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while chunk := fin.read(CHUNK):
            h.update(chunk)
            fout.write(chunk)
        fout.flush()
        os.fsync(fout.fileno())
    return h.hexdigest()


def file_sha(p: Path) -> str:
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Repo:
    def __init__(self, root: Path, clock=None):
        self.root = Path(root)
        self.clock = clock or (lambda: dt.datetime.now(dt.timezone.utc).replace(microsecond=0))
        self.objects, self.snaps, self.tmp = self.root / "objects", self.root / "snapshots", self.root / "tmp"

    def obj_path(self, sha: str) -> Path:
        return self.objects / sha[:2] / sha

    def ids(self) -> list[str]:
        return sorted(p.stem for p in self.snaps.glob("*.json")) if self.snaps.is_dir() else []

    def load(self, sid: str) -> dict:
        try:
            raw = (self.snaps / f"{sid}.json").read_bytes()
            try:
                want = (self.snaps / f"{sid}.sha256").read_text(encoding="ascii").split()[0]
            except (OSError, IndexError, UnicodeDecodeError):
                raise ValueError("목록의 확인 값 파일(.sha256)이 없거나 읽을 수 없음") from None
            if hashlib.sha256(raw).hexdigest() != want:
                raise ValueError("목록의 확인 값이 다름 - 목록이 망가졌거나 바뀜")
            m = json.loads(raw.decode("utf-8"))
            if m.get("format") != FORMAT or not isinstance(m.get("files"), list):
                raise ValueError("형식")
            for f in m["files"]:
                if not (isinstance(f, dict) and isinstance(f.get("path"), str) and re.fullmatch(r"[0-9a-f]{64}", str(f.get("sha256")))
                        and isinstance(f.get("size"), int) and isinstance(f.get("mtime_ns"), int)):
                    raise ValueError("항목")
            return m
        except (OSError, ValueError) as e:
            raise Refused(f"스냅숏 {sid}을(를) 읽지 못함({type(e).__name__}: {e})") from None

    def resolve_id(self, sid: str | None) -> str:
        ids = self.ids()
        if not ids:
            raise Refused("스냅숏이 없음")
        if sid in (None, "latest"):
            return ids[-1]
        if sid not in ids:
            raise Refused(f"없는 스냅숏: {sid}")
        return sid

    @contextmanager
    def lock(self):
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / "lock"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise Refused("다른 백업·정리가 진행 중이거나, 지난 실행이 남긴 잠금 파일(lock)이 있음 — 진행 중인 것이 없으면 lock을 지운 뒤 다시") from None
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)

    def locked(self) -> bool:
        return (self.root / "lock").exists()

    def write_manifest(self, sid: str, manifest: dict) -> None:
        """확인 값(.sha256)을 먼저, 목록(.json)을 맨 마지막에 옮긴다 - 목록이 있으면 확인 값도 있음."""
        data = json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8")
        for name, body in ((f"{sid}.sha256", (hashlib.sha256(data).hexdigest() + "\n").encode("ascii")), (f"{sid}.json", data)):
            part = self.tmp / f"{name}.part"
            with open(part, "wb") as f:
                f.write(body)
                f.flush()
                os.fsync(f.fileno())
            os.replace(part, self.snaps / name)

    # ---------- 백업 ----------
    def store(self, p: Path, rel: str, prev: dict | None, rehash: bool, dry_run: bool, after_copy) -> tuple[dict, str]:
        st = os.stat(p)
        if (prev and not rehash and prev["size"] == st.st_size and prev["mtime_ns"] == st.st_mtime_ns
                and (dry_run or self.obj_path(prev["sha256"]).is_file())):
            return {"path": rel, "sha256": prev["sha256"], "size": st.st_size, "mtime_ns": st.st_mtime_ns}, "unchanged"
        if dry_run:  # 쓰지 않고 셈 — 같은 실행 안의 같은 내용도 '이미 있음'으로
            sha = file_sha(p)
            how = "same-content" if sha in self._seen or self.obj_path(sha).is_file() else "would-store"
            self._seen.add(sha)
            return {"path": rel, "sha256": sha, "size": st.st_size, "mtime_ns": st.st_mtime_ns}, how
        for attempt in (1, 2):
            before = os.stat(p)
            tmp = self.tmp / f"{uuid.uuid4().hex}.part"
            try:
                sha = copy_hash(p, tmp)
                if after_copy:
                    after_copy(p, attempt)
                after = os.stat(p)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            if (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns):
                break
            tmp.unlink()  # 읽는 동안 바뀜 — 한 번 더
        else:
            raise Changing
        obj = self.obj_path(sha)
        if obj.is_file():
            tmp.unlink()
            how = "same-content"
        else:
            obj.parent.mkdir(parents=True, exist_ok=True)
            os.replace(tmp, obj)
            how = "new"
        return {"path": rel, "sha256": sha, "size": before.st_size, "mtime_ns": before.st_mtime_ns}, how

    def backup(self, src: Path, excludes=(), rehash: bool = False, dry_run: bool = False, after_copy=None) -> dict:
        src = Path(src)
        if not src.is_dir():
            raise Refused(f"원본 폴더가 없음: {src}")
        src_res, repo_res = src.resolve(), self.root.resolve()
        if repo_res == src_res or repo_res in src_res.parents:
            raise Refused("원본이 저장소이거나 저장소 안에 있음")  # 저장소가 원본 안에 있는 경우는 그 폴더만 건너뜀(아래)
        prev_ids = self.ids()
        prev = {f["path"]: f for f in self.load(prev_ids[-1])["files"]} if prev_ids else {}
        files, dirs, skipped, stats = [], [], [], Counter()
        self._seen: set[str] = set()
        with (nullcontext() if dry_run else self.lock()):
            if not dry_run:
                for d in (self.objects, self.snaps, self.tmp):
                    d.mkdir(parents=True, exist_ok=True)
            for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
                d = Path(dirpath)
                rel_d = d.relative_to(src).as_posix()
                keep = []
                for name in sorted(dirnames):
                    p, rel = d / name, (d / name).relative_to(src).as_posix()
                    if p.resolve() == repo_res:
                        skipped.append({"path": rel, "reason": "저장소 자신(원본 안에 있음) — 건너뜀"})
                    elif matches(excludes, rel):
                        stats["excluded"] += 1
                    elif is_link(p):
                        skipped.append({"path": rel, "reason": "링크·정션(따라가지 않음)"})
                    else:
                        keep.append(name)
                dirnames[:] = keep
                if rel_d != "." and not keep and not filenames:
                    dirs.append(rel_d)
                for name in sorted(filenames):
                    p, rel = d / name, (d / name).relative_to(src).as_posix()
                    if matches(excludes, rel):
                        stats["excluded"] += 1
                        continue
                    if is_link(p):
                        skipped.append({"path": rel, "reason": "링크(따라가지 않음)"})
                        continue
                    try:
                        entry, how = self.store(p, rel, prev.get(rel), rehash, dry_run, after_copy)
                    except Changing:
                        skipped.append({"path": rel, "reason": "백업하는 동안 계속 바뀜"})
                        continue
                    except OSError as e:
                        skipped.append({"path": rel, "reason": f"읽지 못함({type(e).__name__})"})
                        continue
                    files.append(entry)
                    stats[how] += 1
            created = self.clock()
            sid = created.strftime("%Y%m%dT%H%M%SZ")
            n = 2
            while (self.snaps / f"{sid}.json").exists():
                sid = f"{created.strftime('%Y%m%dT%H%M%SZ')}-{n}"
                n += 1
            manifest = {"format": FORMAT, "id": sid, "created": created.isoformat(), "source": str(src_res),
                        "files": files, "dirs": dirs, "skipped": skipped}
            if not dry_run:
                self.write_manifest(sid, manifest)  # 목록은 맨 마지막에 한 번에
        return {"manifest": manifest, "stats": stats}

    # ---------- 검증 ----------
    def verify(self, sids: list[str]) -> dict:
        problems, cache, refs = [], {}, set()
        for sid in sids:
            for f in self.load(sid)["files"]:
                sha = f["sha256"]
                refs.add(sha)
                if sha not in cache:
                    obj = self.obj_path(sha)
                    if not obj.is_file():
                        cache[sha] = "보관본 없음"
                    elif obj.stat().st_size != f["size"]:
                        cache[sha] = "크기 다름"
                    else:
                        cache[sha] = "손상(해시 다름)" if file_sha(obj) != sha else None
                if cache[sha]:
                    problems.append({"snapshot": sid, "path": f["path"], "problem": cache[sha]})
        all_objs = {p.name for p in self.objects.glob("*/*")} if self.objects.is_dir() else set()
        leftovers = sorted(p.name for p in self.tmp.glob("*")) if self.tmp.is_dir() else []
        return {"checked": len(cache), "problems": problems, "orphans": len(all_objs - refs), "leftovers": leftovers,
                "locked": self.locked()}

    # ---------- 복원 ----------
    def restore(self, sid: str, target: Path, only=(), dry_run: bool = False) -> dict:
        m = self.load(sid)
        entries = [f for f in m["files"] if not only or matches(only, f["path"])]
        dirs = [d for d in m.get("dirs", []) if not only or matches(only, d)]
        bad = [f["path"] for f in entries if not safe_rel(f["path"])] + [d for d in dirs if not safe_rel(d)]
        if bad:
            raise Refused(f"목록에 대상 폴더 밖을 가리키거나 쓸 수 없는 경로가 있어 복원하지 않음: {bad[:3]}")
        folded = Counter(p.casefold() for p in [f["path"] for f in entries] + dirs)
        clash = sorted(p for p in [f["path"] for f in entries] + dirs if folded[p.casefold()] > 1)
        if clash:  # Windows는 대소문자를 가리지 않아 뒤의 것이 앞의 것을 덮어씀
            raise Refused(f"목록에 같은 경로나 대소문자만 다른 경로가 겹쳐 복원하지 않음: {clash[:4]}")
        target = Path(target)
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise Refused(f"대상 폴더가 비어 있지 않음 — 덮어쓰지 않음: {target}")
        if dry_run:
            return {"restored": [], "planned": [f["path"] for f in entries], "problems": []}
        target.mkdir(parents=True, exist_ok=True)
        restored, problems = [], []
        for f in entries:
            dest = target.joinpath(*f["path"].split("/"))
            obj = self.obj_path(f["sha256"])
            if not obj.is_file():
                problems.append({"path": f["path"], "problem": "보관본 없음"})
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            part = dest.with_name(dest.name + ".restoring")
            if copy_hash(obj, part) != f["sha256"]:
                part.unlink()
                problems.append({"path": f["path"], "problem": "손상(해시 다름) — 복원하지 않음"})
                continue
            os.replace(part, dest)
            os.utime(dest, ns=(f["mtime_ns"], f["mtime_ns"]))
            restored.append(f["path"])
        for d in dirs:
            target.joinpath(*d.split("/")).mkdir(parents=True, exist_ok=True)
        return {"restored": restored, "planned": [f["path"] for f in entries], "problems": problems}

    def restore_test(self, sid: str, source: Path | None = None, only=()) -> dict:
        """임시 폴더에 복원해 목록과 하나씩 맞춰 본다(원본·저장소는 건드리지 않음). source를 주면 지금 원본과 무엇이 다른지도 센다."""
        t0 = time.monotonic()
        m = self.load(sid)
        with tempfile.TemporaryDirectory(prefix="restore-test-", ignore_cleanup_errors=True) as tmp:
            target = Path(tmp) / "r"
            res = self.restore(sid, target, only)
            mismatch = []
            for f in m["files"]:
                if f["path"] not in res["restored"]:
                    continue
                p = target.joinpath(*f["path"].split("/"))
                if p.stat().st_size != f["size"] or file_sha(p) != f["sha256"]:
                    mismatch.append(f["path"])
        diff = None
        if source is not None:
            now = {}
            for dirpath, _, filenames in os.walk(source):
                for name in filenames:
                    q = Path(dirpath) / name
                    now[q.relative_to(source).as_posix()] = q
            snap = {f["path"]: f for f in m["files"]}
            changed = sorted(r for r in snap.keys() & now.keys()
                             if (now[r].stat().st_size, now[r].stat().st_mtime_ns) != (snap[r]["size"], snap[r]["mtime_ns"]))
            diff = {"changed": changed, "new": sorted(now.keys() - snap.keys()), "gone": sorted(snap.keys() - now.keys())}
        return {"snapshot": sid, "restored": len(res["restored"]), "planned": len(res["planned"]), "problems": res["problems"],
                "mismatch": mismatch, "diff": diff, "seconds": round(time.monotonic() - t0, 2), "locked": self.locked()}

    # ---------- 보관 정리 ----------
    def prune(self, keep_last: int, keep_daily: int = 0, keep_weekly: int = 0, yes: bool = False) -> dict:
        if keep_last < 1:
            raise Refused("--keep-last는 1 이상(스냅숏을 모두 지우는 정리는 하지 않음)")
        # 지울 때는 백업과 같은 lock을 잡는다: 진행 중인 백업이 막 넣은 보관본(아직 어느 목록에도 없음)과 tmp를 지우지 않게
        with (self.lock() if yes else nullcontext()):
            res = self._prune(keep_last, keep_daily, keep_weekly, yes)
        res["locked"] = (not yes) and self.locked()
        return res

    def _prune(self, keep_last: int, keep_daily: int, keep_weekly: int, yes: bool) -> dict:
        ids = self.ids()
        metas = {sid: self.load(sid) for sid in ids}  # 하나라도 읽지 못하면 Refused — 그 목록이 가리키는 내용을 지울 수 있으므로
        created = {sid: dt.datetime.fromisoformat(m["created"]) for sid, m in metas.items()}
        newest = sorted(ids, key=lambda s: (created[s], s), reverse=True)
        keep = set(newest[:keep_last])
        days, weeks = [], []
        for sid in newest:
            d = created[sid].date()
            if d not in days and len(days) < keep_daily:
                days.append(d)
                keep.add(sid)
            w = created[sid].isocalendar()[:2]
            if w not in weeks and len(weeks) < keep_weekly:
                weeks.append(w)
                keep.add(sid)
        remove = [sid for sid in ids if sid not in keep]
        refs = {f["sha256"] for sid in keep for f in metas[sid]["files"]}
        objs = {p.name: p for p in self.objects.glob("*/*")} if self.objects.is_dir() else {}
        garbage = sorted(name for name in objs if name not in refs)
        if yes:
            for sid in remove:
                (self.snaps / f"{sid}.json").unlink()
                (self.snaps / f"{sid}.sha256").unlink(missing_ok=True)
            for p in self.snaps.glob("*.sha256") if self.snaps.is_dir() else []:
                if not p.with_suffix(".json").exists():  # 목록을 쓰기 전에 멈춘 백업이 남긴 확인 값
                    p.unlink()
            for name in garbage:
                objs[name].unlink()
            for p in self.tmp.glob("*") if self.tmp.is_dir() else []:
                p.unlink()
        return {"keep": sorted(keep), "remove": remove, "garbage": len(garbage), "applied": yes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="내용 주소 스냅숏 백업·검증·복원 시험·보관 정리")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("source")
    b.add_argument("repo")
    b.add_argument("--exclude", action="append", default=[])
    b.add_argument("--rehash", action="store_true")
    b.add_argument("--dry-run", action="store_true")
    sub.add_parser("list").add_argument("repo")
    v = sub.add_parser("verify")
    v.add_argument("repo")
    v.add_argument("--snapshot")
    v.add_argument("--all", action="store_true")
    r = sub.add_parser("restore")
    r.add_argument("repo")
    r.add_argument("snapshot")
    r.add_argument("target")
    r.add_argument("--only", action="append", default=[])
    r.add_argument("--dry-run", action="store_true")
    t = sub.add_parser("restore-test")
    t.add_argument("repo")
    t.add_argument("--snapshot")
    t.add_argument("--source")
    t.add_argument("--only", action="append", default=[])
    p = sub.add_parser("prune")
    p.add_argument("repo")
    p.add_argument("--keep-last", type=int, required=True)
    p.add_argument("--keep-daily", type=int, default=0)
    p.add_argument("--keep-weekly", type=int, default=0)
    p.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    repo = Repo(Path(a.repo))
    try:
        if a.cmd == "backup":
            res = repo.backup(Path(a.source), a.exclude, a.rehash, a.dry_run)
            m, st = res["manifest"], res["stats"]
            head = "드라이런(쓰지 않음)" if a.dry_run else f"스냅숏 {m['id']}"
            print(f"{head}: 파일 {len(m['files'])}개 — 새로 저장 {st['new'] + st['would-store']} · 바뀌지 않아 재사용 {st['unchanged']}"
                  f" · 같은 내용이 이미 있음 {st['same-content']} · 제외 {st['excluded']} · 건너뜀 {len(m['skipped'])}")
            for s in m["skipped"]:
                print(f"  건너뜀  {s['path']}  {s['reason']}")
            return 1 if m["skipped"] else 0
        if a.cmd == "list":
            for sid in repo.ids():
                m = repo.load(sid)
                print(f"{sid}  파일 {len(m['files'])}개  {sum(f['size'] for f in m['files']):,}바이트  건너뜀 {len(m['skipped'])}")
            return 0
        if a.cmd == "verify":
            sids = repo.ids() if a.all else [repo.resolve_id(a.snapshot)]
            res = repo.verify(sids)
            for pr in res["problems"]:
                print(f"  문제  {pr['snapshot']}  {pr['path']}  {pr['problem']}")
            print(f"검증: 스냅숏 {len(sids)}개 · 보관본 {res['checked']}개 확인 · 문제 {len(res['problems'])}건 · 어디에도 쓰이지 않는 보관본 {res['orphans']}개"
                  + (f" · 쓰다 남은 임시 파일 {len(res['leftovers'])}개" if res["leftovers"] else ""))
            if res["locked"]:
                print(LOCK_NOTE)
            return 1 if res["problems"] else 0
        if a.cmd == "restore":
            res = repo.restore(repo.resolve_id(a.snapshot), Path(a.target), a.only, a.dry_run)
            for pr in res["problems"]:
                print(f"  문제  {pr['path']}  {pr['problem']}")
            print(f"복원{'(드라이런)' if a.dry_run else ''}: {len(res['restored'] if not a.dry_run else res['planned'])}개 / 대상 {len(res['planned'])}개 · 문제 {len(res['problems'])}건")
            return 1 if res["problems"] else 0
        if a.cmd == "restore-test":
            res = repo.restore_test(repo.resolve_id(a.snapshot), Path(a.source) if a.source else None, a.only)
            for pr in res["problems"]:
                print(f"  문제  {pr['path']}  {pr['problem']}")
            for path in res["mismatch"]:
                print(f"  불일치  {path}")
            ok = not res["problems"] and not res["mismatch"]
            print(f"복원 시험 {res['snapshot']}: {res['restored']}/{res['planned']}개 복원·대조 — {'통과' if ok else '실패'} ({res['seconds']}초, 임시 폴더는 지움)")
            if res["diff"] is not None:
                d = res["diff"]
                print(f"  지금 원본과 비교: 바뀜 {len(d['changed'])} · 새 파일 {len(d['new'])} · 없어짐 {len(d['gone'])}")
            if res["locked"]:
                print(LOCK_NOTE)
            return 0 if ok else 1
        if a.cmd == "prune":
            res = repo.prune(a.keep_last, a.keep_daily, a.keep_weekly, a.yes)
            print(f"정리{'' if res['applied'] else ' 계획(--yes 없이는 지우지 않음)'}: 남김 {len(res['keep'])}개 · 지움 {len(res['remove'])}개"
                  f" · 쓰이지 않게 되는 보관본 {res['garbage']}개")
            for sid in res["remove"]:
                print(f"  지움  {sid}")
            if res["locked"]:
                print(LOCK_NOTE)
            return 0
    except Refused as e:
        print(f"거절: {e}", file=sys.stderr)
        return 2
    except OSError as e:  # 저장소 드라이브가 빠졌거나 경로가 틀림 - '끝냈지만 문제 있음(1)'과 구분
        where = f": {e.filename}" if getattr(e, "filename", None) else ""
        print(f"멈춤: 저장소·원본·대상에 닿지 못함({type(e).__name__}{where}) - 드라이브가 연결돼 있는지, 경로가 맞는지 확인", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main())
