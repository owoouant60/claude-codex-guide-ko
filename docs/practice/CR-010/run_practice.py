"""CR-010 실습 실행기: 단위 테스트 → 퀴즈·체크리스트 점검 → SM-2 점수 열 → 사흘 동안의 복습(가짜 날짜) → 진행률 →
입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
기록 파일은 임시 폴더에만 만든다. 날짜는 --today로 정해 넣는다(실제 날짜와 무관).
"""
from __future__ import annotations

import datetime as dt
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
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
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


T = "test_cr010."
MUTANTS = [
    ("EF 식의 부호를 틀림", [("    ef = ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))", "    ef = ef + (0.1 - (5 - q) * (0.08 - (5 - q) * 0.02))")],
     T + "SM2.test_ef_formula"),
    ("EF 하한 1.3을 뺌", [("    return max(EF_MIN, round(ef, 4))", "    return round(ef, 4)")], T + "SM2.test_ef_formula"),
    ("3 미만에서도 EF를 바꿈", [("        n, interval = 1, 1", "        ef, n, interval = new_ef(ef, q), 1, 1")], T + "SM2.test_intervals_and_lapses"),
    ("처음부터 다시의 기준을 2 미만으로", [("    if q < 3:", "    if q < 2:")], T + "SM2.test_intervals_and_lapses"),
    ("두 번째 간격 6일을 3일로", [("            interval = 6", "            interval = 3")], T + "SM2.test_intervals_and_lapses"),
    ("간격 곱에 부동소수 오차가 남음(검토 L-1)", [("            interval = math.ceil(Fraction(interval) * Fraction(str(ef)))", "            interval = math.ceil(interval * ef)")],
     T + "SM2.test_intervals_and_lapses"),
    ("마지막 복습보다 이른 날짜를 받음", [('        if card.get("last") and today.isoformat() < card["last"]:', "        if False:")], T + "Review.test_review_rules"),
    ("간격을 올림 대신 버림", [("            interval = math.ceil(Fraction(interval) * Fraction(str(ef)))", "            interval = int(Fraction(interval) * Fraction(str(ef)))")],
     T + "SM2.test_intervals_and_lapses"),
    ("같은 날 다시 풀기로 일정을 바꿈", [("            drill.append(grade(q, again)[0])",
                                   "            drill.append(grade(q, again)[0]); card = schedule(card, drill[-1], today); state[\"cards\"][qid] = card")],
     T + "Review.test_review_rules"),
    ("하루에 두 번 일정을 바꿈", [('        if card.get("last") == today.isoformat():', "        if False:")], T + "Review.test_review_rules"),
    ("바뀐 문제를 처음부터 하지 않음", [('        if card.get("digest") and card["digest"] != q.digest():', "        if False:")],
     T + "Review.test_review_rules"),
    ("답을 정규화하지 않음", [('    return re.sub(r"\\s+", " ", unicodedata.normalize("NFC", s)).strip().casefold()', "    return s.strip()")],
     T + "Grade.test_grading"),
    ("일부만 고른 답도 정답", [("        ok = picked == right", "        ok = bool(picked) and picked <= right")], T + "Grade.test_grading"),
    ("빈 답을 1점으로", [('        return 0, "답하지 않음"', '        return 1, "답하지 않음"')], T + "Grade.test_grading"),
    ("정답 보기 없음을 놓침", [("            if not any(c for _, c in q.choices):", "            if False:")], T + "Deck.test_check_findings"),
    ("같은 보기를 놓침", [("            if len(set(texts)) != len(texts):", "            if False:")], T + "Deck.test_check_findings"),
    ("같은 id를 받음", [("            if qid in seen:", "            if False:")], T + "Deck.test_parse"),
    ("기록을 제자리에 바로 씀", [('    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent or ".")',
                              "    fd, tmp = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC), str(path)"),
                             ("        os.replace(tmp, path)", "        pass")], T + "Review.test_state_file"),
    ("깨진 기록을 새 기록으로 덮어씀", [('        raise InputError(f"기록 파일을 읽지 못함({e.__class__.__name__}) - 덮어쓰지 않고 멈춤") from None',
                                  '        return {"version": 1, "cards": {}}')], T + "Cli.test_commands"),
    ("아직 날짜가 안 된 문제도 복습 목록에", [('if qid in {q.id for q in qs} and c.get("due", "") <= today.isoformat())', "if qid in {q.id for q in qs})")],
     T + "Review.test_due_list"),
    ("새 문제 한도를 무시", [("[:new_limit]", "")], T + "Review.test_due_list"),
    ("체크리스트의 없는 퀴즈 id를 놓침", [("            if r not in known:", "            if False:")], T + "Checklist.test_progress"),
    ("두 번째 복습 기준을 첫 복습으로", [('state["cards"].get(r, {}).get("n", 0) >= 2', 'state["cards"].get(r, {}).get("n", 0) >= 1')],
     T + "Checklist.test_progress"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# CR-010 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 날짜는 --today로 정해 넣음(가짜 날짜)")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_cr010"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "10" and " ... skipped" not in text, "단위 테스트 10개 통과(건너뛴 것 없음)")

    deck, chk = "samples/http-cache.quiz.md", "samples/checklist.md"
    log("")
    log("## 2. 퀴즈·체크리스트 점검")
    code, text = run(["quizkit.py", "check", deck, "--checklist", chk])
    log(f"$ python quizkit.py check {deck} --checklist {chk}   (종료 코드 {code})\n{text}")
    expect(code == 0 and "문제 5개: 하나 고르기 2, 단답 2, 여럿 고르기 1" in text, "예시 퀴즈 5문제는 경고 없음")

    log("")
    log("## 3. SM-2 점수 열(복습할 때마다 점수 5,5,5,4,3,2,4,4)")
    code, text = run(["quizkit.py", "sm2", "5,5,5,4,3,2,4,4"])
    log(f"$ python quizkit.py sm2 5,5,5,4,3,2,4,4   (종료 코드 {code})\n{text}")
    expect("점수 5: EF 2.8 · n 3 · 간격 17일" in text and "점수 2: EF 2.66 · n 1 · 간격 1일" in text,
           "6×2.8=16.8은 17일로 올림, 2점이면 처음부터(EF는 그대로)")

    with tempfile.TemporaryDirectory(prefix="cr010-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        st = str(base / "기록.json")
        log("")
        log("## 4. 사흘 동안의 복습(기록은 <임시>/기록.json)")
        days = [("2026-11-29", "q-no-cache=2; q-304=304 not modified; q-validators=3,1; q-immutable=1; q-immutable=2"),
                ("2026-11-30", "q-no-cache=2; q-304=304; q-validators=1; q-validators=1,3; q-immutable=2; q-vary=vary"),
                ("2026-12-06", "q-no-cache=2; q-304=304; q-immutable=2")]
        texts = []
        for day, answers in days:
            code, text = run(["quizkit.py", "due", deck, "--state", st, "--today", day, "--new", "4"])
            log(f"$ python quizkit.py due {deck} --state <임시>/기록.json --today {day} --new 4   (종료 코드 {code})\n{text}")
            code, text = run(["quizkit.py", "review", deck, "--state", st, "--today", day, "--answers", answers])
            texts.append(text)
            log(f'$ python quizkit.py review {deck} --state <임시>/기록.json --today {day} --answers "{answers}"   (종료 코드 {code})\n{text}')
        expect("q-immutable: 오답(1점) → 다음 2026-11-30(간격 1일, EF 2.5, n 1) · 같은 날 다시 1번(점수 [4])" in texts[0],
               "틀린 문제는 같은 날 다시 풀어 4점이 될 때까지, 일정은 첫 답으로")
        expect("q-validators: 오답(1점) → 다음 2026-12-01(간격 1일, EF 2.5, n 1)" in texts[1] and "q-no-cache: 정답(4점) → 다음 2026-12-06(간격 6일" in texts[1],
               "다음 날 맞힌 문제는 6일 뒤, 틀린 문제는 다시 1일 뒤")
        expect("q-no-cache: 정답(4점) → 다음 2026-12-21(간격 15일, EF 2.5, n 3)" in texts[2], "세 번째는 6×2.5=15일")

        log("")
        log("## 5. 체크리스트 진행률(퀴즈 기록과 함께)")
        code, text = run(["quizkit.py", "progress", chk, "--deck", deck, "--state", st])
        log(f"$ python quizkit.py progress {chk} --deck {deck} --state <임시>/기록.json   (종료 코드 {code})\n{text}")
        expect(code == 0 and "c-cache-control (미완료): 연결 문제 2/2 두 번째 복습 통과(n≥2) · 모두 통과 - 완료로 표시해도 됨" in text,
               "연결 문제를 모두 통과한 항목은 완료로 표시해도 된다고 알림")

        log("")
        log("## 6. 입력 오류(종료 코드 2)")
        (base / "bad.md").write_text("## 질문만 있고 id 없음\n정답: 1\n", encoding="utf-8")
        (base / "broken.json").write_text("{깨짐", encoding="utf-8")
        checks = [["check", str(base / "bad.md")], ["due", deck, "--state", st, "--today", "11/30"],
                  ["review", deck, "--state", st, "--today", "2026-12-07", "--answers", "q-없음=1"],
                  ["review", deck, "--state", str(base / "broken.json"), "--today", "2026-12-07", "--answers", "q-304=304"]]
        codes = []
        for c in checks:
            code, text = run(["quizkit.py", *c])
            codes.append(code)
            log(f"$ python quizkit.py {' '.join(c)}   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
        kept = (base / "broken.json").read_text(encoding="utf-8") == "{깨짐"
        expect(codes == [2, 2, 2, 2] and kept, "넷 모두 종료 코드 2, 깨진 기록 파일은 덮어쓰지 않음")

        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "quizkit.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_cr010.py", m_dir / "test_cr010.py")
            shutil.copytree(HERE / "samples", m_dir / "samples")
            mutated = src
            for old_s, new_s in edits:
                assert mutated.count(old_s) == 1, label
                mutated = mutated.replace(old_s, new_s)
            (m_dir / "quizkit.py").write_text(mutated, encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "quizkit.InputError", "TypeError", "ValueError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["quizkit.py", "sm2", "5,4,2"], captured=True)
    log(f"$ (UTF-8 모드 없이) python quizkit.py sm2 5,4,2   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
    expect(code == 0 and "간격" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/CR-010/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
