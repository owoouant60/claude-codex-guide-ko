"""AU-002 실습 실행기: 단위 테스트 → 예시 폴더(임시) → 찾기 → 드라이런 → 옮기기 → 다시 찾기 → 되돌리기 → 입력 오류 →
결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
예시 파일은 임시 폴더에만 만들고 끝나면 지운다. 내 실제 파일은 읽지도 옮기지도 않는다.
"""
from __future__ import annotations

import datetime as dt
import hashlib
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
out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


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


def snapshot(root: Path, skip: str | None = None) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and (skip is None or skip not in p.parts)}


MUTANTS = [
    ("크기만 같으면 같은 파일로 봄", "            by_head.setdefault(sha256_of(e.path, HEAD), []).append(e)",
     '            by_head.setdefault("같음", []).append(e)', "test_au002.Find.test_groups_by_content"),
    ("앞부분 64 KiB만 보고 같다고 봄", "                    by_full.setdefault(sha256_of(e.path), []).append(e)",
     "                    by_full.setdefault(head_digest, []).append(e)", "test_au002.Find.test_groups_by_content"),
    ("빈 파일도 중복으로 봄", "            if st.st_size < min_size:", "            if False:", "test_au002.Find.test_groups_by_content"),
    ("하드 링크를 중복으로 셈", "                    k = e.key if e.key[1] else (0, id(e))  # st_ino가 0이면 같은 파일인지 알 수 없어 따로 봄",
     "                    k = (0, id(e))", "test_au002.Find.test_hard_link_is_same_file"),
    ("오래된 것을 남기는 규칙이 거꾸로", "    return min(entries, key=lambda e: (e.mtime_ns, len(e.path), e.path))  # oldest: 가장 오래된 것을 남김",
     "    return max(entries, key=lambda e: (e.mtime_ns, len(e.path), e.path))", "test_au002.Find.test_keep_rules"),
    ("newest 규칙을 무시", '    if rule == "newest":', "    if False:", "test_au002.Find.test_keep_rules"),
    ("심볼릭 링크도 셈", '            if os.path.islink(full):\n                skipped.append(f"링크 건너뜀: {full}")',
     '            if False:\n                skipped.append(f"링크 건너뜀: {full}")', "test_au002.Find.test_skips_links_hold_and_excluded"),
    ("보관 폴더를 다시 찾음", "            elif is_hold_folder(full):", "            elif False:", "test_au002.Find.test_skips_links_hold_and_excluded"),
    ("드라이런도 실제로 옮김", "        if not a.apply:\n            for e, dest, _ in plan:", "        if False:\n            for e, dest, _ in plan:",
     "test_au002.Move.test_dry_run_changes_nothing"),
    ("드라이런이 보관 폴더를 만듦", "        if not same_drive(top, hold):",
     "        os.makedirs(hold, exist_ok=True)\n        if not same_drive(top, hold):", "test_au002.Move.test_dry_run_changes_nothing"),
    ("옮기기 직전 내용을 다시 보지 않음", "            elif sha256_of(e.path) != digest:", "            elif False:",
     "test_au002.Move.test_changed_or_taken_destination_is_skipped"),
    ("보관 폴더의 같은 이름을 확인하지 않음", "            elif os.path.lexists(dest):", "            elif False:",
     "test_au002.Move.test_changed_or_taken_destination_is_skipped"),
    ("옮긴 목록에 적지 않음",
     '            w.writerow({"original": e.path, "moved_to": dest, "sha256": digest, "size": e.size, "status": status})', "            pass",
     "test_au002.Undo.test_undo_restores_and_conflicts"),
    ("되돌릴 때 원래 자리를 확인하지 않음", "        elif os.path.lexists(back):", "        elif False:", "test_au002.Undo.test_undo_restores_and_conflicts"),
    ("되돌릴 때 내용을 확인하지 않음", '        elif sha256_of(src) != r["sha256"]:', "        elif False:", "test_au002.Undo.test_undo_restores_and_conflicts"),
    ("되돌리기 드라이런도 실제로 옮김", "            if apply:\n                os.makedirs(os.path.dirname(back), exist_ok=True)",
     "            if True:\n                os.makedirs(os.path.dirname(back), exist_ok=True)", "test_au002.Undo.test_undo_restores_and_conflicts"),
    ("다른 드라이브인지 보지 않음", "        if not same_drive(top, hold):", "        if False:", "test_au002.Cli.test_exit_codes_json_and_errors"),
    ("옮긴 목록의 머리글을 확인하지 않음", "    if not rows or set(FIELDS) - set(rows[0]):", "    if not rows:", "test_au002.Cli.test_exit_codes_json_and_errors"),
    ("정션을 따라감(검토 M-1)", "            elif kind:", "            elif False:", "test_au002.Find.test_junction_is_not_followed"),
    ("3.12 미만에서 재분석 지점을 못 봄", '    if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):', "    if False:",
     "test_au002.Find.test_junction_is_not_followed"),
    ("옮기기 전 찾을 폴더 안인지 다시 보지 않음", "            if not inside(top, e.path):", "            if False:", "test_au002.Move.test_outside_file_is_not_moved"),
    ("옮기는 자리에서 원본 위치를 다시 보지 않음(재확인 R-1)",
     "            elif top is not None and (not inside(top, e.path) or path_link(top, os.path.dirname(e.path))):", "            elif False:",
     "test_au002.Move.test_junction_appearing_after_plan"),
    ("옮길 곳(보관 폴더 안)의 정션을 따라감(재확인 R-1)", "            elif hold is not None and path_link(hold, os.path.dirname(dest)):",
     "            elif False:", "test_au002.Move.test_junction_inside_hold_folder"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# AU-002 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 예시 파일은 임시 폴더에만 만듦")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_au002"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "13" and " ... skipped" not in text, "단위 테스트 13개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="au002-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        top, hold = base / "자료", base / "보관"
        log("")
        log("## 2. 예시 폴더 만들기(임시 폴더)")
        photo = b"JPEG" + bytes(range(256)) * 400  # 약 100 KiB
        files = {"사진/IMG_0001.jpg": photo, "사진 복사본/IMG_0001 (1).jpg": photo, "카톡 받은 파일/IMG_0001.jpg": photo,
                 "사진/IMG_0002.jpg": photo[:-1] + b"!", "문서/보고서.txt": "분기 보고서\n".encode(),
                 "문서/보고서 - 복사본.txt": "분기 보고서\n".encode(), "문서/회의록.txt": "회의 기록입니다\n".encode(),
                 "빈 파일1.txt": b"", "빈 파일2.txt": b""}
        old, new = 1_700_000_000_000_000_000, 1_760_000_000_000_000_000
        for rel, data in files.items():
            p = top / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            t = old if rel.startswith(("사진/", "문서/보고서.txt")) else new
            os.utime(p, ns=(t, t))
        os.link(top / "문서" / "회의록.txt", top / "문서" / "회의록-바로가기아님.txt")  # 같은 파일의 다른 이름(하드 링크)
        for p in sorted(top.rglob("*")):
            if p.is_file():
                log(f"  {p.relative_to(top)}  {p.stat().st_size} B")
        log("  (회의록-바로가기아님.txt는 회의록.txt의 하드 링크 - 같은 파일)")
        original = snapshot(top)

        log("")
        log("## 3. 찾기(scan)")
        code, text = run(["dupfind.py", "scan", str(top)])
        log(f"$ python dupfind.py scan 자료   (종료 코드 {code})\n{text}")
        expect(code == 0 and "묶음 1: 100.0 KiB" in text and "3개" in text and "묶음 2: 17 B" in text and "IMG_0002" not in text
               and "회의록" not in text and "빈 파일" not in text and "아낄 수 있는 용량 200.0 KiB" in text,
               "같은 사진 3장(1장 남김)·같은 보고서 2개를 찾고, 다른 사진·하드 링크·빈 파일은 중복으로 보지 않음")

        log("")
        log("## 4. 드라이런(move, --apply 없이)")
        code, text = run(["dupfind.py", "move", str(top), "--to", str(hold)])
        log(f"$ python dupfind.py move 자료 --to 보관   (종료 코드 {code})\n{text}")
        expect(code == 0 and "옮길 것 3개" in text and snapshot(top) == original and not hold.exists(),
               "옮길 계획 3개만 보이고, 파일은 그대로이며 보관 폴더도 만들지 않음")

        log("")
        log("## 5. 옮기기(--apply)와 다시 찾기")
        code, text = run(["dupfind.py", "move", str(top), "--to", str(hold), "--apply"])
        log(f"$ python dupfind.py move 자료 --to 보관 --apply   (종료 코드 {code})\n{text}")
        manifest = next(hold.glob("dupfind-*.csv"))
        log("옮긴 목록(" + manifest.name.split("-")[0] + "-<시각>.csv):\n" + manifest.read_text(encoding="utf-8").rstrip())
        kept = snapshot(top)
        expect(code == 0 and len(kept) == len(original) - 3 and "사진\\IMG_0001.jpg" in kept and (hold / "사진 복사본" / "IMG_0001 (1).jpg").is_file(),
               "사본 3개를 보관 폴더의 같은 구조로 옮기고, 가장 오래된 원본은 남김")
        code, text = run(["dupfind.py", "scan", str(top)])
        log(f"$ python dupfind.py scan 자료   (종료 코드 {code})\n{text}")
        expect("중복 파일이 없습니다." in text, "옮긴 뒤에는 중복이 없음")
        code, text = run(["dupfind.py", "scan", str(base)])
        log(f"$ python dupfind.py scan <임시>(보관 폴더까지 든 상위 폴더)   (종료 코드 {code})\n{text}")
        expect("보관 폴더로 보여 건너뜀" in text and "중복 파일이 없습니다." in text, "옮긴 목록이 든 보관 폴더는 다시 찾지 않음")

        log("")
        log("## 6. 되돌리기(undo)")
        code, text = run(["dupfind.py", "undo", str(manifest)])
        log(f"$ python dupfind.py undo 보관/dupfind-<시각>.csv   (종료 코드 {code})\n{text}")
        expect(code == 0 and "되돌릴 것(드라이런" in text and snapshot(top) == kept, "되돌리기도 드라이런이 기본")
        code, text = run(["dupfind.py", "undo", str(manifest), "--apply"])
        log(f"$ python dupfind.py undo 보관/dupfind-<시각>.csv --apply   (종료 코드 {code})\n{text}")
        expect(code == 0 and snapshot(top) == original, "되돌린 뒤 자료 폴더의 모든 파일(이름·SHA-256)이 처음과 같음")

        log("")
        log("## 7. 입력 오류")
        for label, args, needle in [("없는 폴더", ["scan", str(base / "없음")], "폴더가 없음"),
                                    ("보관 폴더 = 찾을 폴더", ["move", str(top), "--to", str(top)], "같음"),
                                    ("옮긴 목록이 아닌 CSV", ["undo", str(HERE / "dupfind.py")], "머리글")]:
            code, text = run(["dupfind.py", *args])
            log(f"$ ({label})   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
            expect(code == 2 and needle in text, f"{label}: 종료 코드 2")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "dupfind.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old_s, new_s, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_au002.py", m_dir / "test_au002.py")
            assert src.count(old_s) == 1, label
            (m_dir / "dupfind.py").write_text(src.replace(old_s, new_s), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError", "KeyError", "FileExistsError", "OSError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["dupfind.py", "scan", str(top)], captured=True)
        lines = text.splitlines()
        log(f"$ (UTF-8 모드 없이) python dupfind.py scan 자료   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{lines[-1]}")
        expect(code == 0 and "�" not in text and "?" not in text.replace("…", "") and "합계: 묶음 2개" in text,
               "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

        log("")
        log("## 10. 정션을 따라가지 않음(검토 M-1의 재현)")
        jt = base / "정션시험"
        (jt / "자료").mkdir(parents=True)
        (jt / "바깥").mkdir()
        (jt / "자료" / "사진.jpg").write_bytes(b"P" * 5000)
        (jt / "바깥" / "원본.jpg").write_bytes(b"P" * 5000)
        os.utime(jt / "바깥" / "원본.jpg", ns=(old, old))  # 같은 내용, 더 오래됨
        mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(jt / "자료" / "연결"), str(jt / "바깥")], capture_output=True)
        log(f"$ mklink /J 자료\\연결 바깥   (종료 코드 {mk.returncode}) - 관리자 권한 없이 만든 정션")
        before = snapshot(jt / "바깥")
        for args in (["scan", str(jt / "자료")], ["move", str(jt / "자료"), "--to", str(jt / "보관"), "--keep", "newest"],
                     ["move", str(jt / "자료"), "--to", str(jt / "보관"), "--keep", "newest", "--apply"]):
            code, text = run(["dupfind.py", *args])
            shown = " ".join(a if not a.startswith(str(jt)) else a.replace(str(jt) + os.sep, "") for a in args)
            log(f"$ python dupfind.py {shown}   (종료 코드 {code})\n{text}")
        expect(mk.returncode == 0 and "정션 폴더 건너뜀" in text and "중복 파일이 없습니다." in text, "정션 너머는 찾지 않음")
        expect(snapshot(jt / "바깥") == before and not (jt / "보관").exists(), "바깥\\원본.jpg가 그대로이고 보관 폴더도 생기지 않음")
        log("")
        log("## 11. 보관 폴더 안에 미리 있는 정션(재확인 R-1의 재현)")
        ht = base / "보관정션시험"
        (ht / "자료" / "하위").mkdir(parents=True)
        (ht / "보관").mkdir()
        (ht / "바깥2").mkdir()
        (ht / "자료" / "a.jpg").write_bytes(b"R" * 3000)
        (ht / "자료" / "하위" / "b.jpg").write_bytes(b"R" * 3000)
        os.utime(ht / "자료" / "a.jpg", ns=(old, old))
        os.utime(ht / "자료" / "하위" / "b.jpg", ns=(new, new))
        mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(ht / "보관" / "하위"), str(ht / "바깥2")], capture_output=True)
        log(f"$ mklink /J 보관\\하위 바깥2   (종료 코드 {mk.returncode})")
        code, text = run(["dupfind.py", "move", str(ht / "자료"), "--to", str(ht / "보관"), "--apply"])
        log(f"$ python dupfind.py move 자료 --to 보관 --apply   (종료 코드 {code})\n" + "\n".join(ln for ln in text.splitlines() if ln.startswith(("건너뜀", "결과"))))
        expect(mk.returncode == 0 and code == 1 and "옮길 곳에 정션·링크가 있음" in text and not any((ht / "바깥2").iterdir())
               and (ht / "자료" / "하위" / "b.jpg").is_file(), "사본을 정션 너머(바깥2)로 옮기지 않고 건너뜀(종료 코드 1)")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AU-002/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
