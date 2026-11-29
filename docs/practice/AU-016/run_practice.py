"""AU-016 실습 실행기: 단위 테스트 → 원본 → 백업·증분 → 검증(손상·없음) → 복원(전체·일부·거절) → 복원 시험 →
위험한 목록 거절 → 백업 중 바뀜·잠김·저장소가 원본 안 → 중간에 죽은 백업 → 보관 정리 → 거울 복사와 비교 →
결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import json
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
import safebackup as sb  # noqa: E402
import scenario  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for t in TMP_MARK:
        s = s.replace(t.replace("\\", "\\\\"), "<임시>").replace(t, "<임시>").replace(t.replace("\\", "/"), "<임시>")
    return s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def tool(*args) -> tuple[int, str]:
    return run([str(HERE / "safebackup.py"), *[str(a) for a in args]])


def show(cmd: str, code: int, text: str) -> None:
    log(f"$ python safebackup.py {cmd}   (종료 코드 {code})" + (f"\n{text}" if text else ""))


def flip(path: Path) -> None:
    data = bytearray(path.read_bytes())
    data[0] ^= 1
    path.write_bytes(bytes(data))


def obj_of(repo: sb.Repo, sid: str, rel: str) -> Path:
    return repo.obj_path(next(f["sha256"] for f in repo.load(sid)["files"] if f["path"] == rel))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# AU-016 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_au016"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "12" and not re.search(r" \.\.\. skipped", text), "단위 테스트 12개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="au016-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        src = scenario.build(base)
        repo_dir = base / "저장소"
        repo = sb.Repo(repo_dir)

        log("")
        log("## 2. 원본 폴더(가짜 내용)")
        for p in sorted(src.rglob("*")):
            rel = p.relative_to(src).as_posix()
            log(f"  {rel}{'/' if p.is_dir() else ''}" + (f"  ({p.stat().st_size:,}바이트)" if p.is_file() else ""))

        log("")
        log("## 3. 백업과 증분 백업")
        code1, t1 = tool("backup", src, repo_dir, "--exclude", "*.tmp")
        show("backup <임시>/원본 <임시>/저장소 --exclude *.tmp", code1, t1)
        (src / "메모.txt").write_text("할 일: 바뀜\n", encoding="utf-8")
        (src / "새 파일.txt").write_text("새로 생김\n", encoding="utf-8")
        (src / "설정" / "app.ini").unlink()
        code2, t2 = tool("backup", src, repo_dir, "--exclude", "*.tmp")
        show("backup … (메모.txt 고침·새 파일 1개·app.ini 지움 뒤)", code2, t2)
        code3, t3 = tool("list", repo_dir)
        show("list <임시>/저장소", code3, t3)
        objs = len(list(repo.objects.glob("*/*")))
        log(f"  보관본(objects) {objs}개 — 같은 내용은 한 번만, 바뀌지 않은 파일은 다시 읽지 않음")
        expect(code1 == code2 == 0 and "새로 저장 5" in t1 and "같은 내용이 이미 있음 1" in t1 and "새로 저장 2" in t2
               and "재사용 4" in t2 and objs == 7,
               "첫 백업은 내용 5개(사본 1개는 같은 내용), 두 번째는 바뀐·새 파일 2개만 새로 저장하고 나머지 4개는 재사용")
        first, second = repo.ids()

        log("")
        log("## 4. 검증 - 저장소의 보관본이 망가지면")
        c0, v0 = tool("verify", repo_dir, "--all")
        show("verify <임시>/저장소 --all", c0, v0)
        flip(obj_of(repo, first, "사진/a.bin"))
        obj_of(repo, first, "보고서/2026-11 결산.txt").rename(base / "치워 둔 보관본")
        c1, v1 = tool("verify", repo_dir, "--all")
        show("verify … (사진/a.bin 보관본 1바이트 바꿈, 결산 보관본 치움)", c1, v1)
        expect(c0 == 0 and c1 == 1 and v1.count("손상(해시 다름)") == 2 and v1.count("보관본 없음") == 4,
               "1바이트 손상과 없어진 보관본을 스냅숏마다 찾아냄(같은 보관본을 쓰는 사본까지)")
        (base / "치워 둔 보관본").rename(obj_of(repo, first, "보고서/2026-11 결산.txt"))
        flip(obj_of(repo, first, "사진/a.bin"))

        log("")
        log("## 5. 복원 - 전체·일부, 그리고 거절")
        full, part = base / "복원-전체", base / "복원-일부"
        cf, tf = tool("restore", repo_dir, first, full)
        show(f"restore <임시>/저장소 {first} <임시>/복원-전체", cf, tf)
        cp, tp = tool("restore", repo_dir, "latest", part, "--only", "보고서/*")
        show("restore <임시>/저장소 latest <임시>/복원-일부 --only 보고서/*", cp, tp)
        cn, tn = tool("restore", repo_dir, "latest", full)
        show("restore <임시>/저장소 latest <임시>/복원-전체   (이미 파일이 있는 폴더)", cn, tn)
        same = (full / "설정" / "app.ini").read_text(encoding="utf-8") == "[app]\nlang = ko\n" and (full / "빈 폴더").is_dir()
        log(f"  지운 app.ini가 첫 스냅숏에서 돌아옴: {same} · 일부 복원 파일: {sorted(p.relative_to(part).as_posix() for p in part.rglob('*') if p.is_file())}")
        flip(obj_of(repo, second, "사진/a.bin"))
        cb, tb = tool("restore", repo_dir, "latest", base / "복원-손상")
        show("restore … latest <임시>/복원-손상   (사진/a.bin 보관본을 1바이트 바꾼 뒤)", cb, tb)
        flip(obj_of(repo, second, "사진/a.bin"))
        expect(cf == 0 and cp == 0 and cn == 2 and cb == 1 and same and not (base / "복원-손상" / "사진" / "a.bin").exists(),
               "전체·일부 복원, 비어 있지 않은 대상은 거절(2), 손상된 보관본은 복원하지 않고 알림(1)")

        log("")
        log("## 6. 복원 시험(restore-test) - 임시 폴더에 복원해 하나씩 대조")
        ct, tt = tool("restore-test", repo_dir, "--source", src)
        show("restore-test <임시>/저장소 --source <임시>/원본", ct, re.sub(r"\(\d+\.\d+초", "(<초>", tt))
        flip(obj_of(repo, second, "메모.txt"))
        cx, tx = tool("restore-test", repo_dir)
        show("restore-test <임시>/저장소   (메모.txt 보관본을 1바이트 바꾼 뒤)", cx, re.sub(r"\(\d+\.\d+초", "(<초>", tx))
        flip(obj_of(repo, second, "메모.txt"))
        expect(ct == 0 and "통과" in tt and "새 파일 1" in tt and cx == 1 and "실패" in tx,
               "복원 시험은 통과하고 지금 원본과의 차이(제외한 cache/run.tmp)를 알려 줌, 보관본이 망가지면 실패(1)")

        log("")
        log("## 7. 위험한 목록 - 복원 대상 밖을 가리키는 경로")
        evil_repo = base / "변조 저장소"
        shutil.copytree(repo_dir, evil_repo)
        mpath = evil_repo / "snapshots" / f"{second}.json"
        m = json.loads(mpath.read_text(encoding="utf-8"))
        results = []
        for evil in ("../밖.txt", "C:/Windows/x.txt", "설정/CON.txt", "a:b.txt"):
            m2 = {**m, "files": [m["files"][0], {**m["files"][0], "path": evil}]}
            mpath.write_text(json.dumps(m2, ensure_ascii=False), encoding="utf-8")
            c, t = tool("restore", evil_repo, second, base / "변조 대상")
            results.append(c)
            log(f"  경로 {evil!r} → 종료 코드 {c} · {t}")
        expect(results == [2, 2, 2, 2] and not (base / "변조 대상").exists() and not (base / "밖.txt").exists(),
               "목록에 대상 밖(..)·절대 경로·예약 이름·':'가 있으면 아무것도 쓰기 전에 거절")

        log("")
        log("## 8. 백업하는 동안 바뀐 파일, 잠긴 파일, 원본 안의 저장소")
        r2 = sb.Repo(base / "저장소2")

        def always(p, attempt):
            if p.name == "새 파일.txt":
                with open(p, "a", encoding="utf-8") as f:
                    f.write("또 덧붙임\n")

        res = r2.backup(src, ["*.tmp"], after_copy=always)
        log(f"  읽는 동안 계속 바뀌는 파일 → 건너뜀: {res['manifest']['skipped']} · 임시 파일 남김 {len(list(r2.tmp.glob('*')))}개")
        locked_ok = None
        if sys.platform == "win32":
            import msvcrt
            with open(src / "사진" / "a.bin", "rb+") as f:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                try:
                    cl, tl = tool("backup", src, base / "저장소3", "--exclude", "*.tmp")
                finally:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            show("backup <임시>/원본 <임시>/저장소3   (사진/a.bin의 첫 바이트를 다른 핸들이 msvcrt.locking으로 잠근 동안)", cl, tl)
            locked_ok = cl == 1 and "읽지 못함(PermissionError)" in tl
        ci, ti = tool("backup", src, src / "백업", "--exclude", "*.tmp")
        show("backup <임시>/원본 <임시>/원본/백업   (저장소가 원본 안)", ci, ti)
        shutil.rmtree(src / "백업")
        expect(res["manifest"]["skipped"] == [{"path": "새 파일.txt", "reason": "백업하는 동안 계속 바뀜"}] and locked_ok is not False
               and ci == 1 and "저장소 자신" in ti,
               "계속 바뀌는 파일·잠긴 파일은 건너뛰고 종료 코드 1로 알림(조용히 빠뜨리지 않음), 원본 안의 저장소는 백업하지 않음")

        log("")
        log("## 9. 중간에 죽은 백업 - 목록(스냅숏)은 맨 마지막에")
        (src / "메모.txt").write_text("할 일: 죽기 전에 바뀜\n", encoding="utf-8")
        child = ("import os, sys; sys.path.insert(0, sys.argv[1]); import safebackup as sb; from pathlib import Path; "
                 "sb.Repo(Path(sys.argv[3])).backup(Path(sys.argv[2]), ['*.tmp'], "
                 "after_copy=lambda p, a: os._exit(9) if p.name == '메모.txt' else None)")
        ck, _ = run(["-c", child, str(HERE), str(src), str(repo_dir)])
        log(f"  백업 도중 프로세스를 강제로 끝냄(os._exit) → 종료 코드 {ck} · 스냅숏 수 {len(repo.ids())} · lock 남음 {(repo_dir / 'lock').exists()}")
        cl2, tl2 = tool("backup", src, repo_dir, "--exclude", "*.tmp")
        show("backup … (바로 다시)", cl2, tl2)
        (repo_dir / "lock").unlink()
        cv, tv = tool("verify", repo_dir, "--all")
        show("verify … (lock을 지운 뒤)", cv, tv)
        cl3, tl3 = tool("backup", src, repo_dir, "--exclude", "*.tmp")
        show("backup … (다시)", cl3, tl3)
        expect(ck == 9 and len(repo.ids()) == 3 and cl2 == 2 and cv == 0 and "쓰다 남은 임시 파일 1개" in tv and cl3 == 0,
               "죽은 백업은 스냅숏을 남기지 않고(목록 없음), 남은 lock이 다음 실행을 막아 알리며, 지운 뒤에는 정상")

        log("")
        log("## 10. 보관 정리 - 최근 2개 + 최근 7일(하루 하나) + 최근 4주(주 하나)")
        clock = scenario.Clock()
        r4 = sb.Repo(base / "저장소4", clock)
        for day in range(20):
            (src / "메모.txt").write_text(f"{day}일째\n", encoding="utf-8")
            for _ in range(2):
                r4.backup(src, ["*.tmp"])
                clock.advance(hours=6)
            clock.advance(hours=12)
        n_before = len(r4.ids())
        cp1, tp1 = tool("prune", r4.root, "--keep-last", 2, "--keep-daily", 7, "--keep-weekly", 4)
        show("prune <임시>/저장소4 --keep-last 2 --keep-daily 7 --keep-weekly 4", cp1, "\n".join(tp1.splitlines()[:1]))
        n_mid = len(r4.ids())
        cp2, tp2 = tool("prune", r4.root, "--keep-last", 2, "--keep-daily", 7, "--keep-weekly", 4, "--yes")
        show("prune … --yes", cp2, tp2.splitlines()[0])
        cv4, tv4 = tool("verify", r4.root, "--all")
        show("verify <임시>/저장소4 --all", cv4, tv4)
        days = sorted({r4.load(s)["created"][:10] for s in r4.ids()})
        log(f"  남은 스냅숏 {len(r4.ids())}개, 날짜: {', '.join(d[5:] for d in days)}")
        expect(n_before == 40 and n_mid == 40 and cp2 == 0 and cv4 == 0 and "어디에도 쓰이지 않는 보관본 0개" in tv4 and len(days) >= 7,
               "--yes 없이는 지우지 않고, 지운 뒤에도 남은 스냅숏은 모두 검증 통과·쓰이지 않는 보관본 0개, 최근 7일 이상으로 되돌릴 수 있음")

        log("")
        log("## 11. 거울 복사(원본에서 지운 파일을 사본에서도 지우는 동기화)와 비교")
        mirror = base / "거울"

        def mirror_sync():
            for p in src.rglob("*"):
                q = mirror / p.relative_to(src)
                if p.is_dir():
                    q.mkdir(parents=True, exist_ok=True)
                else:
                    q.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, q)
            for q in sorted(mirror.rglob("*"), reverse=True):
                if not (src / q.relative_to(mirror)).exists():
                    q.unlink() if q.is_file() else q.rmdir()

        r5 = sb.Repo(base / "저장소5")
        mirror_sync()
        r5.backup(src, ["*.tmp"])
        (src / "보고서" / "2026-11 결산.txt").unlink()  # 실수로 지움
        mirror_sync()
        r5.backup(src, ["*.tmp"])
        in_mirror = (mirror / "보고서" / "2026-11 결산.txt").exists()
        old_sid = r5.ids()[0]
        back = base / "되살림"
        cr, tr = tool("restore", r5.root, old_sid, back, "--only", "보고서/2026-11 결산.txt")
        log(f"  원본에서 '보고서/2026-11 결산.txt'를 지우고 다시 동기화 → 거울 사본에 남음: {in_mirror}")
        show(f"restore <임시>/저장소5 {old_sid} <임시>/되살림 --only 보고서/2026-11 결산.txt", cr, tr)
        flip(mirror / "사진" / "a.bin")
        log("  거울 사본의 사진/a.bin을 1바이트 바꿔도 비교할 기준(해시 목록)이 없어 알 수 없음 — 스냅숏 저장소는 verify가 잡음(4단계)")
        expect(not in_mirror and cr == 0 and (back / "보고서" / "2026-11 결산.txt").exists(),
               "거울 복사는 실수로 지운 파일을 사본에서도 지우지만, 스냅숏은 지난 상태에서 되살릴 수 있음")

        log("")
        log("## 12. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("증분 판단에서 크기·수정 시각을 보지 않음",
             '        if (prev and not rehash and prev["size"] == st.st_size and prev["mtime_ns"] == st.st_mtime_ns',
             "        if (prev and not rehash", "test_au016.Backup.test_incremental_and_old_snapshot_kept"),
            ("읽는 동안 바뀐 파일을 확인하지 않음",
             "            if (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns):", "            if True:",
             "test_au016.Backup.test_changed_during_backup"),
            ("잠긴 파일에서 멈춤(예외를 잡지 않음)",
             '                    except OSError as e:\n                        skipped.append({"path": rel, "reason": f"읽지 못함',
             '                    except ZeroDivisionError as e:\n                        skipped.append({"path": rel, "reason": f"읽지 못함',
             "test_au016.Backup.test_locked_file_skipped_not_crash"),
            ("원본 안의 저장소도 백업", "                    if p.resolve() == repo_res:", "                    if False:",
             "test_au016.Backup.test_repo_inside_source_and_lock"),
            ("잠금 없이 실행", "        with (nullcontext() if dry_run else self.lock()):", "        with nullcontext():",
             "test_au016.Backup.test_repo_inside_source_and_lock"),
            ("빈 폴더를 기록하지 않음", '                if rel_d != "." and not keep and not filenames:', "                if False:",
             "test_au016.Backup.test_first_backup_dedupe_empty_dir_exclude"),
            ("검증에서 해시를 다시 계산하지 않음", '                        cache[sha] = "손상(해시 다름)" if file_sha(obj) != sha else None',
             "                        cache[sha] = None", "test_au016.VerifyRestore.test_verify_detects_corruption_and_missing"),
            ("복원할 때 해시를 확인하지 않음", '            if copy_hash(obj, part) != f["sha256"]:', "            if copy_hash(obj, part) and False:",
             "test_au016.VerifyRestore.test_restore_full_partial_and_refusals"),
            ("비어 있지 않은 대상에도 복원", "        if target.exists() and (not target.is_dir() or any(target.iterdir())):", "        if False:",
             "test_au016.VerifyRestore.test_restore_full_partial_and_refusals"),
            ("목록의 경로 검사 끔", "        if bad:", "        if False:", "test_au016.VerifyRestore.test_unsafe_manifest_refused_before_writing"),
            ("정리에서 최근 며칠 규칙을 무시", "            if d not in days and len(days) < keep_daily:", "            if False:",
             "test_au016.Prune.test_retention_and_garbage"),
            ("--keep-last 0(모두 지우기)을 허용", "        if keep_last < 1:", "        if False:", "test_au016.Prune.test_retention_and_garbage"),
            ("쓰이지 않게 된 보관본을 지우지 않음", "            for name in garbage:", "            for name in []:",
             "test_au016.Prune.test_retention_and_garbage"),
        ]
        src_code = (HERE / "safebackup.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        for label, old, new, test in mutants:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("test_au016.py", "scenario.py"):
                shutil.copy(HERE / name, m_dir / name)
            assert src_code.count(old) == 1, label
            (m_dir / "safebackup.py").write_text(src_code.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "PermissionError", "safebackup.Refused"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 13. 출력 캡처 상태(UTF-8 모드 없이)")
        shutil.rmtree(m_dir, ignore_errors=True)
        code, text = run([str(HERE / "safebackup.py"), "verify", str(repo_dir), "--all"], captured=True)
        log(f"$ (UTF-8 모드 없이) python safebackup.py verify <임시>/저장소 --all   (종료 코드 {code}, {locale.getencoding()}로 읽음)\n{text}")
        expect(code == 0 and "검증: 스냅숏 3개" in text and "\ufffd" not in text, "콘솔 인코딩으로 캡처해도 중단·깨짐 없이 끝까지 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        text = out.getvalue()
        home = str(Path.home())
        dest.write_text(text.replace(home.replace("\\", "\\\\"), "~").replace(home, "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AU-016/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
