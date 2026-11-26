"""AI-006 실습 실행기: 단위 테스트 → 검색 평가(두 검색기, 정규화 끄기) → scikit-learn nDCG 교차 확인
→ 답 채점(시스템 A·B) → 회귀 게이트 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로는 가림, 줄끝 LF)
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evalkit as ek  # noqa: E402

out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE, timeout: int = 600) -> tuple[int, str]:
    """captured=True: UTF-8 모드 없이(시스템 로캘 인코딩) 출력을 파이프로 받는다 — 에이전트 셸·CI와 같은 방식."""
    env = dict(os.environ)
    cmd = [sys.executable, *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def _safe_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    try:
        import sklearn
        sk_ver = sklearn.__version__
    except ImportError:
        sk_ver = None
    log(f"# AI-006 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · scikit-learn {sk_ver or '없음(교차 확인 건너뜀)'}")
    log("")

    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_evalkit"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(line)
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "16", "단위 테스트 16개 통과")
    if sk_ver:
        expect(not re.search(r"\.\.\. skipped|skipped=", text), "scikit-learn 교차 확인 시험도 건너뛰지 않고 실행됨")

    with tempfile.TemporaryDirectory(prefix="ai006-") as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        data = t / "data"
        run(["sample_data.py", str(data)])

        log("")
        log("## 2. 검색 평가 (python evalkit.py evaluate <임시>/data)")
        code, text = run(["evalkit.py", "evaluate", str(data)])
        log(f"$ python evalkit.py evaluate <임시>/data   (종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and re.search(r"word\s+0\.684", text) and re.search(r"bigram\s+0\.947", text),
               "recall@3: 낱말 0.684, 두 글자 조각 0.947")
        expect("(bigram): 1개" in text and "q15" in text, "두 글자 조각도 바꿔 말한 질문(q15)은 놓침")
        for args, label in [(["--retriever", "bigram", "--no-normalize"], "NFKC 정규화를 끄면"),
                            (["--retriever", "bigram", "--k", "1"], "k=1"), (["--retriever", "bigram", "--k", "5"], "k=5")]:
            code, text = run(["evalkit.py", "evaluate", str(data), *args])
            log(f"$ python evalkit.py evaluate <임시>/data {' '.join(args)}   ({label}, 종료 코드 {code})")
            log(mask(text))
            if "--no-normalize" in args:
                expect(re.search(r"bigram\s+0\.895", text) and "q18" in text, "정규화를 끄면 recall@3 0.895, NFD 질문(q18)을 놓침")

        log("")
        log("## 2-2. 보고용(held-out) 평가셋과 평가셋 누수 시연")
        code, text = run(["evalkit.py", "evaluate", str(data), "--set", "holdout", "--retriever", "bigram"])
        log(f"$ python evalkit.py evaluate <임시>/data --set holdout --retriever bigram   (종료 코드 {code})")
        log(mask(text))
        args = ["--set", "both", "--retriever", "bigram", "--synonyms", str(data / "synonyms_from_dev.json")]
        code, text = run(["evalkit.py", "evaluate", str(data), *args])
        log(f"$ python evalkit.py evaluate <임시>/data --set both --retriever bigram --synonyms <임시>/data/synonyms_from_dev.json"
            f"   (개발용 q15 문구를 베낀 나쁜 동의어, 종료 코드 {code})")
        log(mask(text))
        before = {s: ek.evaluate(data, "bigram", 3, qa_set=s)["means"] for s in ("dev", "holdout")}
        syn = ek.load_synonyms(data / "synonyms_from_dev.json")
        after = {s: ek.evaluate(data, "bigram", 3, qa_set=s, synonyms=syn)["means"] for s in ("dev", "holdout")}
        for s in ("dev", "holdout"):
            log(f"  {s}: " + " · ".join(f"{m} {before[s][m]:.3f} -> {after[s][m]:.3f}" for m in ek.METRICS))
        expect(after["dev"]["recall"] > before["dev"]["recall"] and after["holdout"] == before["holdout"],
               "베낀 동의어로 개발용 점수만 오르고 보고용은 그대로")

        log("")
        log("## 3. scikit-learn ndcg_score 교차 확인 (무작위 순위 200개)")
        if sk_ver:
            from sklearn.metrics import ndcg_score
            rng, worst = random.Random(6), 0.0
            for _ in range(200):
                docs = [f"d{i}" for i in range(12)]
                rng.shuffle(docs)
                rel = set(rng.sample(docs, rng.randint(1, 4)))
                k = rng.choice([1, 3, 5])
                mine = ek.ndcg_at_k(docs, rel, k)
                theirs = ndcg_score([[1 if d in rel else 0 for d in docs]], [[12 - i for i in range(12)]], k=k)
                worst = max(worst, abs(mine - theirs))
            log(f"  최대 차이 {worst:.2e}")
            expect(worst < 1e-12, "nDCG가 scikit-learn과 같음")
        else:
            log("  scikit-learn이 없어 건너뜀(선택 사항)")

        log("")
        log("## 4. 답 채점 (python evalkit.py answers <임시>/data answers_a.jsonl answers_b.jsonl)")
        code, text = run(["evalkit.py", "answers", str(data), str(data / "answers_a.jsonl"), str(data / "answers_b.jsonl")])
        log(f"$ python evalkit.py answers <임시>/data <임시>/data/answers_a.jsonl <임시>/data/answers_b.jsonl   (종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "answers_a.jsonl: 20문항 · EM 90.0" in text and "answers_b.jsonl: 20문항 · EM 0.0" in text,
               "A는 EM 90.0, 문장으로 답한 B는 EM 0.0")

        log("")
        log("## 5. 회귀 게이트 (기준 저장 → 통과 → 문서 용어 변경 → 회귀)")
        base = t / "baseline.json"
        for label, prep, want in [("기준 저장", ["--write"], 0), ("바뀐 것 없음", [], 0), ("d07의 '비밀번호'를 '패스워드'로 바꾼 뒤", [], 1)]:
            if want == 1:
                doc = data / "corpus" / "d07-password.md"
                doc.write_bytes(doc.read_text(encoding="utf-8").replace("비밀번호", "패스워드").encode("utf-8"))
            code, text = run(["evalkit.py", "gate", str(data), "--baseline", str(base), *prep])
            log(f"$ python evalkit.py gate <임시>/data --baseline <임시>/baseline.json{' ' + ' '.join(prep) if prep else ''}   ({label}, 종료 코드 {code})")
            log(mask(text))
            expect(code == want, f"{label}: 종료 코드 {want}")
        sample_data_mod = __import__("sample_data")
        sample_data_mod.make_all(data)  # 원래 문서로 되돌림

        log("")
        log("## 6. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("nDCG를 이상적 DCG로 나누지 않기", "    return dcg / ideal\n", "    return dcg\n", "test_evalkit.Metrics.test_perfect_ranking_is_one"),
            ("NFKC 정규화 빼기", '    return (unicodedata.normalize("NFKC", text) if normalize else text).lower()\n',
             "    return text.lower()\n", "test_evalkit.Tokenize.test_nfkc_handles_fullwidth_and_nfd"),
            ("recall을 k로 나누기", "    return len(set(ranked[:k]) & relevant) / len(relevant)\n",
             "    return len(set(ranked[:k]) & relevant) / k\n", "test_evalkit.Metrics.test_hand_calculated_values"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_evalkit.py", "sample_data.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "evalkit.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "evalkit.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln for ln in text.splitlines() if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.')[-1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        shutil.rmtree(t / "결함사본", ignore_errors=True)

        log("")
        log("## 7. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run(["evalkit.py", "evaluate", str(data), "--retriever", "bigram"], captured=True)
        log(f"$ python evalkit.py evaluate <임시>/data --retriever bigram   (출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(mask(text))
        expect(code == 0 and "Traceback" not in text and "recall@3" in text, "중단 없이 결과 출력(콘솔 인코딩에 없는 문자는 ?로)")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AI-006/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
