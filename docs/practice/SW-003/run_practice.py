"""SW-003 실습 실행기: 단위 테스트 → 따라 하기(임시 폴더) → 오류 처리 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
할 일 파일은 임시 폴더에만 만들고, 날짜는 --today 2026-11-29로 고정한다.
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
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>")
    home = str(Path.home())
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


MUTANTS = [
    ("마감을 보지 않고 번호 순으로만 정렬", '    return sorted(rows, key=lambda it: (it.done, it.due is None, it.due or "", it.id))',
     "    return sorted(rows, key=lambda it: (it.done, it.id))", "test_sw003.Rules.test_order_and_ids"),
    ("마감 없는 일을 앞에 둠", '    return sorted(rows, key=lambda it: (it.done, it.due is None, it.due or "", it.id))',
     '    return sorted(rows, key=lambda it: (it.done, it.due is not None, it.due or "", it.id))', "test_sw003.Rules.test_order_and_ids"),
    ("지운 번호를 다시 씀", "    item = Item(store.next_id, clean_title(title), parse_due(due), False, today.isoformat())",
     "    item = Item(max([i.id for i in store.items], default=0) + 1, clean_title(title), parse_due(due), False, today.isoformat())",
     "test_sw003.Rules.test_order_and_ids"),
    ("--all이어도 끝낸 일을 숨김", "    rows = [it for it in store.items if include_done or not it.done]",
     "    rows = [it for it in store.items if not it.done]", "test_sw003.Rules.test_order_and_ids"),
    ("없는 번호도 조용히 성공", '    raise NotFound(f"{item_id}번 할 일이 없음")', '    return Item(item_id, "", None, False, "")',
     "test_sw003.Rules.test_done_undo_remove_and_not_found"),
    ("되돌리기(undo)가 안 됨", "    it.done = done", "    it.done = True", "test_sw003.Rules.test_done_undo_remove_and_not_found"),
    ("제목의 빈칸을 정리하지 않음", '    t = " ".join(title.split())  # 앞뒤 빈칸을 지우고, 안의 여러 빈칸은 하나로', "    t = title",
     "test_sw003.Rules.test_validation"),
    ("빈 제목을 받아들임", '    if not t:\n        raise TodoError("제목이 비어 있음")', '    if False:\n        raise TodoError("제목이 비어 있음")',
     "test_sw003.Rules.test_validation"),
    ("날짜를 확인하지 않음", "        return dt.date.fromisoformat(text.strip()).isoformat()", "        return text.strip()",
     "test_sw003.Rules.test_validation"),
    ("오늘 마감도 지났다고 봄", "dt.date.fromisoformat(it.due) < today", "dt.date.fromisoformat(it.due) <= today",
     "test_sw003.Rules.test_overdue_mark"),
    ("한글을 \\u 꼴로 바꿔 저장", "f, ensure_ascii=False, indent=2)", "f, ensure_ascii=True, indent=2)", "test_sw003.Files.test_save_and_load"),
    ("깨진 JSON을 빈 목록으로 보고 덮어씀", "    except json.JSONDecodeError as e:\n        raise TodoError(",
     "    except json.JSONDecodeError as e:\n        return Store(1, [])\n        raise TodoError(", "test_sw003.Files.test_broken_file_is_kept"),
    ("형식 번호(version)를 보지 않음", '    if not isinstance(data, dict) or data.get("version") != VERSION:', "    if not isinstance(data, dict):",
     "test_sw003.Files.test_broken_file_is_kept"),
    ("파일에서 읽은 날짜를 확인하지 않음", "        it.due = parse_due(it.due)  # 손으로 고친 파일의 날짜도 확인", "        pass",
     "test_sw003.Files.test_broken_file_is_kept"),
    ("임시 파일 없이 원래 파일에 바로 씀", '    fd, tmp = tempfile.mkstemp(prefix=".todo-", suffix=".tmp", dir=folder)',
     "    fd, tmp = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC), path", "test_sw003.Files.test_failed_save_keeps_old_file"),
    ("실패해도 임시 파일을 남김", "        try:\n            os.remove(tmp)\n        except OSError:\n            pass", "        pass",
     "test_sw003.Files.test_failed_save_keeps_old_file"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# SW-003 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 할 일 파일은 임시 폴더에만 만듦, 날짜는 2026-11-29로 고정")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_sw003"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "8" and " ... skipped" not in text, "단위 테스트 8개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="sw003-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        file = str(base / "todo.json")

        def todo(*args: str) -> tuple[int, str]:
            code, text = run(["todo.py", "--file", file, "--today", "2026-11-29", *args])
            shown = " ".join(f'"{a}"' if " " in a or not a.strip() else a for a in args)
            log(f"$ python todo.py {shown}   (종료 코드 {code})\n{text}")
            return code, text

        log("")
        log("## 2. 따라 하기 - 더하기·목록·끝냄·지움")
        todo("add", "우유 사기", "--due", "2026-12-01")
        todo("add", "보고서 쓰기", "--due", "2026-11-28")
        todo("add", "책 반납")
        _, listed = todo("list")
        todo("done", "2")
        _, all_listed = todo("list", "--all")
        todo("remove", "3")
        _, added = todo("add", "  전화   하기 ")
        _, final = todo("list")
        raw = Path(file).read_text(encoding="utf-8")
        log("저장 파일(todo.json):\n" + raw.rstrip())
        expect(listed.splitlines()[0].endswith("보고서 쓰기 (마감 2026-11-28, 지남)") and listed.splitlines()[-1].endswith("책 반납")
               and all_listed.splitlines()[-1].startswith("[x]") and added == "더함: 4번 전화 하기" and "우유 사기" in raw
               and '"next_id": 5' in raw and final.count("\n") == 1,
               "마감이 이른 순(지난 마감 표시)·마감 없는 일은 뒤, 끝낸 일은 --all에서만, 지운 3번은 다시 쓰지 않고 4번, 한글 그대로 저장")

        log("")
        log("## 3. 잘못된 입력과 깨진 파일")
        c1, _ = todo("add", "회의", "--due", "2026-13-01")
        c2, _ = todo("add", "   ")
        c3, _ = todo("done", "9")
        c4, _ = todo("done", "하나")
        expect((c1, c2, c3, c4) == (2, 2, 1, 2), "잘못된 날짜·빈 제목은 2, 없는 번호는 1, 숫자가 아닌 번호는 2(argparse)")
        Path(file).write_text('{"version": 1, "next_id": 2, "items": [', encoding="utf-8")
        before = hashlib.sha256(Path(file).read_bytes()).hexdigest()
        c5, text = todo("add", "새 일")
        after = hashlib.sha256(Path(file).read_bytes()).hexdigest()
        log(f"깨진 파일의 SHA-256 앞 12자리: 실행 전 {before[:12]} · 실행 뒤 {after[:12]}")
        expect(c5 == 2 and "JSON이 깨짐(1번째 줄" in text and before == after, "깨진 JSON이면 줄·글자 위치를 알리고 종료 코드 2, 파일은 그대로")

        log("")
        log("## 4. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "todo.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, old, new, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_sw003.py", m_dir / "test_sw003.py")
            assert src.count(old) == 1, label
            (m_dir / "todo.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "TypeError", "ValueError", "OSError", "FileNotFoundError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

        log("")
        log("## 5. 출력 캡처 상태(UTF-8 모드 없이)")
        Path(file).unlink()
        run(["todo.py", "--file", file, "--today", "2026-11-29", "add", "우유 사기", "--due", "2026-11-28"])
        code, text = run(["todo.py", "--file", file, "--today", "2026-11-29", "list"], captured=True)
        log(f"$ (UTF-8 모드 없이) python todo.py list   (종료 코드 {code}, {locale.getencoding()}로 읽음)\n{text}")
        expect(code == 0 and "?" not in text and "\ufffd" not in text and "우유 사기 (마감 2026-11-28, 지남)" in text,
               "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/SW-003/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
