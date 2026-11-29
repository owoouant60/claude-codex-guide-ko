"""DA-014 실습 실행기: 단위 테스트 → 넣기(정상) → 넣기(문제 있는 줄: 되돌림·거절 파일) → 분석 보고서와 기대값 → 실행 계획
→ 함정 8가지 → 읽기 전용·입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시 폴더는 <임시>, 사용자 폴더는 ~, 줄끝 LF)
DB는 임시 폴더에만 만든다. 네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import datetime as dt
import locale
import os
import platform
import re
import shutil
import sqlite3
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
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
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


def show(args: list[str], note: str = "") -> tuple[int, str]:
    code, text = run(["sqlitelab.py", *args])
    log(f"$ python sqlitelab.py {' '.join(args)}{note}   (종료 코드 {code})\n{text}")
    return code, text


T = "test_da014."
S, Q = "sqlitelab.py", "queries/"
MUTANTS = [
    ("주문 표를 STRICT 없이 만듦", [(S, ") STRICT;\nCREATE INDEX idx_orders_date", ");\nCREATE INDEX idx_orders_date")], T + "Load.test_bad_rows_roll_back_everything"),
    ("외래 키를 켜지 않음", [(S, '    con.execute("PRAGMA foreign_keys = ON")  #', "    pass  #")], T + "Load.test_bad_rows_roll_back_everything"),
    ("날짜 꼴을 보지 않음", [(S, "CONSTRAINT order_date_iso CHECK (order_date IS date(order_date))", "CONSTRAINT order_date_iso CHECK (1)")],
     T + "Load.test_bad_rows_roll_back_everything"),
    ("빈 칸을 빈 글자로 넣음", [(S, "[v.strip() or None for v in row]", "[v.strip() for v in row]")], T + "Load.test_load_shop"),
    ("문제가 있어도 커밋", [(S, "        if problems and rejects is None:", "        if False:")], T + "Load.test_bad_rows_roll_back_everything"),
    ("되돌린 뒤 빈 DB 파일을 남김", [(S, "            db.unlink(missing_ok=True)  #", "            pass  #")], T + "Load.test_bad_rows_roll_back_everything"),
    ("이미 있는 DB에 넣음", [(S, "    if db.exists():", "    if False:")], T + "Load.test_input_errors"),
    ("분석을 읽기 전용으로 열지 않음", [(S, '"?mode=ro", uri=True)', '"?mode=rw", uri=True)')], T + "Report.test_snapshots_and_read_only"),
    ("기대값과 비교하지 않음", [(S, "                    if want == got:", "                    if True:")], T + "Report.test_snapshots_and_read_only"),
    ("--update 없이도 기대값을 덮어씀", [(S, "                if update:", "                if True:")], T + "Report.test_snapshots_and_read_only"),
    ("SCAN을 위반으로 보지 않음", [(S, "            bad += bool(scans)", "            bad += 0")], T + "Plan.test_expect_search"),
    ("월 평균을 정수 나눗셈으로", [(Q + "01_monthly_revenue.sql", "round(avg(amount), 1) AS avg_order", "sum(amount) / count(*) AS avg_order")],
     T + "Report.test_results_match_python"),
    ("취소·환불도 매출에 셈", [(Q + "01_monthly_revenue.sql", "WHERE status = 'paid'", "WHERE status <> ''")], T + "Report.test_results_match_python"),
    ("누적 합계를 기본 틀(RANGE)로", [(Q + "02_running_total.sql", "ORDER BY order_date, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW",
                                   "ORDER BY order_date")], T + "Report.test_results_match_python"),
    ("비율을 정수 나눗셈으로", [(Q + "03_region_share.sql", "round(100.0 * sum(o.amount)", "round(100 * sum(o.amount)")],
     T + "Report.test_results_match_python"),
    ("3월 조건에 함수를 씌움", [(Q + "04_march_orders.sql", "WHERE order_date >= '2026-03-01' AND order_date < '2026-04-01'",
                             "WHERE substr(order_date, 1, 7) = '2026-03'")], T + "Plan.test_expect_search"),
    ("환불률의 분모를 count(region)으로", [(Q + "05_refund_rate.sql", "/ count(*), 1) AS refund_pct", "/ count(c.region), 1) AS refund_pct")],
     T + "Report.test_results_match_python"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# DA-014 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · SQLite {sqlite3.sqlite_version} · DB는 임시 폴더, 네트워크 없음")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_da014"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "9" and " ... skipped" not in text, "단위 테스트 9개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="da014-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        db = base / "shop.db"
        log("")
        log("## 2. 넣기(정상 자료)")
        code, text = show(["load", str(db), "--data", "samples/shop"])
        expect(code == 0 and "넣음: customers 6줄 · orders 24줄" in text, "고객 6줄·주문 24줄을 한 트랜잭션으로 넣음")

        log("")
        log("## 3. 넣기(문제 있는 줄 7개가 섞인 자료)")
        bad_db = base / "bad.db"
        code, text = show(["load", str(bad_db), "--data", "samples/bad"])
        code2, text2 = show(["load", str(base / "bad2.db"), "--data", "samples/bad", "--rejects", str(base / "rejects.csv")], "   (거절 파일로 빼고 넣기)")
        rej = (base / "rejects.csv").read_text(encoding="utf-8").rstrip("\n")
        log("rejects.csv:\n" + "\n".join("  " + ln for ln in rej.split("\n")))
        expect(code == 2 and not bad_db.exists() and "문제 있는 줄 7개" in text and code2 == 1 and "거절 7줄" in text2 and rej.count("\n") == 7,
               "기본은 모두 되돌리고 DB 파일도 만들지 않음, --rejects면 7줄을 빼고 나머지를 넣음")

        log("")
        log("## 4. 분석 보고서(읽기 전용)와 기대값 파일 비교")
        code, text = show(["report", str(db), "--queries", "queries", "--expected", "expected"])
        expect(code == 0 and text.count("기대값과 같음") == 5, "쿼리 5개 모두 저장소의 기대값과 같음")

        log("")
        log("## 5. 실행 계획(인덱스를 쓰는지)")
        code, text = show(["plan", str(db), "--queries", "queries"])
        q2 = base / "queries-func"
        shutil.copytree(HERE / "queries", q2)
        f = q2 / "04_march_orders.sql"
        f.write_text(f.read_text(encoding="utf-8").replace("WHERE order_date >= '2026-03-01' AND order_date < '2026-04-01'",
                                                           "WHERE substr(order_date, 1, 7) = '2026-03'"), encoding="utf-8")
        code2, text2 = run(["sqlitelab.py", "plan", str(db), "--queries", str(q2)])
        block = text2.split("== 04", 1)[1].split("\n==", 1)[0].split("\n결과", 1)[0]
        part = "== 04" + block + "\n" + text2.splitlines()[-1]
        log(f"$ python sqlitelab.py plan <임시>/shop.db --queries <임시>/queries-func   (04의 조건을 substr(order_date, 1, 7) = '2026-03'로 바꿈, 종료 코드 {code2})\n{part}")
        expect(code == 0 and "SEARCH orders USING INDEX idx_orders_date" in text and code2 == 1 and "위반: orders" in text2,
               "범위 조건은 인덱스로 일부만(SEARCH), 열에 함수를 씌우면 SCAN이라 위반")

        log("")
        log("## 6. SQLite 분석의 함정 8가지(메모리 DB)")
        code, text = show(["demo"])
        expect(code == 0 and "함정 8개 중 8개" in text, "여덟 가지 모두 이 PC의 SQLite에서 보임")

        log("")
        log("## 7. 읽기 전용·입력 오류(종료 코드 2)")
        q3 = base / "queries-write"
        q3.mkdir()
        (q3 / "x.sql").write_text("DELETE FROM orders\n", encoding="utf-8")
        codes = []
        for args, note in ((["report", str(db), "--queries", str(q3)], "   (쿼리 파일이 DELETE)"),
                           (["load", str(db), "--data", "samples/shop"], "   (이미 있는 DB)"),
                           (["report", str(base / "없음.db"), "--queries", "queries"], "")):
            c, t = run(["sqlitelab.py", *args])
            codes.append(c)
            log(f"$ python sqlitelab.py {' '.join(args)}{note}   (종료 코드 {c}) -> {t.splitlines()[-1]}")
        con = sqlite3.connect(db)
        n = con.execute("SELECT count(*) FROM orders").fetchone()[0]
        con.close()
        log(f"주문 줄 수(DELETE 시도 뒤): {n}")
        expect(codes == [2, 2, 2] and n == 24, "세 가지 모두 종료 코드 2, 분석 쿼리는 자료를 지우지 못함")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            for name in ("sqlitelab.py", "test_da014.py"):
                shutil.copy(HERE / name, m_dir / name)
            for folder in ("samples", "queries"):
                shutil.copytree(HERE / folder, m_dir / folder)
            for fname, old_s, new_s in edits:
                src = (m_dir / fname).read_text(encoding="utf-8")
                assert src.count(old_s) == 1, label
                (m_dir / fname).write_text(src.replace(old_s, new_s), encoding="utf-8", newline="\n")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "sqlite3.", "sqlitelab.InputError", "TypeError", "KeyError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["sqlitelab.py", "report", str(db), "--queries", "queries", "--expected", "expected"], captured=True)
        log(f"$ (UTF-8 모드 없이) python sqlitelab.py report <임시>/shop.db --queries queries --expected expected   (종료 코드 {code}, {locale.getencoding()}로 읽은 03 머리 줄과 '(없음)'이 든 줄)\n"
            + "\n".join(ln for ln in text.splitlines() if ln.startswith("== 03") or "(없음)" in ln))
        expect(code == 0 and "(없음)" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/DA-014/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
