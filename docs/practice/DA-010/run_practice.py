"""DA-010 실습 실행기: 단위 테스트 → 기준 모델과 비교(유방암 진단 데이터) → 관심 클래스 선택 → 정확도 역설(불균형) →
특성 선택 누수 → 한 번 나누기의 흔들림 → 정렬된 파일과 층화 → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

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

import numpy as np
import sklearn
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import baseline as bl  # noqa: E402
import make_data  # noqa: E402

out = io.StringIO()
failures: list[str] = []
TOOL = str(HERE / "baseline.py")


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    cmd = [sys.executable, "-B", *args]
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        enc = locale.getencoding()
    else:
        cmd = [sys.executable, "-X", "utf8", "-B", *args]
        enc = "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=1800)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def honest_pipe(k: int | None = None) -> Pipeline:
    steps = [("select", SelectKBest(f_classif, k=k))] if k else []
    return Pipeline(steps + [("scale", StandardScaler()), ("model", LogisticRegression(max_iter=5000))])


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# DA-010 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · scikit-learn {sklearn.__version__} · "
        f"NumPy {np.__version__}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_da010"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "7", "단위 테스트 7개 통과")

    with tempfile.TemporaryDirectory(prefix="da010-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        mask = lambda s: s.replace(str(t), "<임시>")
        imb = make_data.imbalanced_noise(t / "imbalanced_noise.csv")
        leak = make_data.leak_noise(t / "leak_noise.csv")
        srt = make_data.breast_cancer_sorted(t / "breast_cancer_sorted.csv")

        log("")
        log("## 2. 기준 모델과 비교 - 유방암 진단 데이터(scikit-learn 내장, 569행)")
        code, text = run([TOOL, "--dataset", "breast_cancer", "--positive", "malignant", "--json", str(t / "bc.json")])
        log(f"$ python baseline.py --dataset breast_cancer --positive malignant --json <임시>/bc.json   (종료 코드 {code})")
        log(text)
        res = json.loads((t / "bc.json").read_text(encoding="utf-8"))
        expect(code == 0 and res["passed"] and res["permutation"]["p"] == 1 / 101,
               "통과(종료 코드 0), 순열 100회 중 원래 점수 이상 0회 → p = 1/101")
        expect(abs(res["permutation"]["score"] - res["summary"][bl.MODEL]["balanced_accuracy"][0]) < 1e-12,
               "순열 검정의 원래 점수 = 표의 모델 평균(같은 겹)")
        expect(abs(res["summary"]["기준: most_frequent"]["accuracy"][0] - 357 / 569) < 0.01,
               "늘 benign이라고 답하는 기준의 정확도 ≈ 357/569 = 0.627")

        log("")
        log("## 3. 관심 클래스(positive)를 무엇으로 보는가(같은 데이터, --positive benign)")
        code, text = run([TOOL, "--dataset", "breast_cancer", "--positive", "benign", "--permutations", "50"])
        log(f"$ python baseline.py --dataset breast_cancer --positive benign --permutations 50   (종료 코드 {code})")
        log("\n".join(text.splitlines()[:5]))
        expect("관심 클래스(positive) 'benign' 357개(62.7%)" in text
               and re.search(r"most_frequent \| 0\.627 ± [\d.]+ \| 0\.500 ± [\d.]+ \| 0\.77\d", text) is not None,
               "관심 클래스를 benign으로 바꾸면 늘 benign이라고 답하는 기준의 f1이 0 → 0.77대로 바뀐다")

        log("")
        log("## 4. 정확도 역설 - 관심 클래스 5%, 특성과 대상이 무관한 데이터")
        for extra in (["--metric", "accuracy"], []):
            code, text = run([TOOL, "--csv", str(imb), "--target", "label", "--positive", "yes", "--permutations", "100", *extra])
            shown = " ".join(["python baseline.py --csv <임시>/imbalanced_noise.csv --target label --positive yes "
                              "--permutations 100", *extra])
            log(f"$ {shown}   (종료 코드 {code})")
            log(mask(text))
            expect(code == 1, f"통과 못 함(종료 코드 1){' — 정확도 0.95여도 늘 no라고 답하는 기준과 같음' if extra else ''}")

        log("")
        log("## 5. 특성 선택 누수 - 200행 × 난수 특성 2,000개, 대상도 무작위")
        code, text = run([TOOL, "--csv", str(leak), "--target", "label", "--positive", "b", "--select-k", "25",
                          "--permutations", "100"])
        log(f"$ python baseline.py --csv <임시>/leak_noise.csv --target label --positive b --select-k 25 --permutations 100   (종료 코드 {code})")
        log(mask(text))
        f, labels = bl.load(None, leak, "label")
        X, y = bl.prepare(f, labels, "b", 5)
        cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=0)
        leaky = cross_val_score(honest_pipe(), SelectKBest(f_classif, k=25).fit_transform(X, y), y, cv=cv,
                                scoring="balanced_accuracy")
        honest = cross_val_score(honest_pipe(25), X, y, cv=cv, scoring="balanced_accuracy")
        log("$ 비교(같은 겹): 전체 데이터로 특성 25개를 먼저 고른 뒤 교차 검증(누수) vs Pipeline 안에서 겹마다 고름")
        log(f"  누수: balanced_accuracy {leaky.mean():.3f} ± {leaky.std():.3f}")
        log(f"  Pipeline 안: balanced_accuracy {honest.mean():.3f} ± {honest.std():.3f}")
        expect(code == 1 and leaky.mean() > 0.7 and honest.mean() < 0.6,
               "누수하면 정답 없는 데이터에서도 0.7을 넘고, Pipeline 안에서는 우연 수준 — 도구는 통과 못 함")

        log("")
        log("## 6. 한 번 나누기(학습 80%·시험 20%)의 흔들림 - 분할 시드 20개")
        Xb, yb = bl.prepare(*bl.load("breast_cancer", None, None), "malignant", 5)
        for label, (XX, yy, k) in {"유방암 진단": (Xb, yb, None), "난수 데이터(정답 없음)": (X, y, 25)}.items():
            scores = []
            for s in range(20):
                a, b_, ya, yb_ = train_test_split(XX, yy, test_size=0.2, stratify=yy, random_state=s)
                scores.append(balanced_accuracy_score(yb_, honest_pipe(k).fit(a, ya).predict(b_)))
            log(f"  {label}: balanced_accuracy 최소 {min(scores):.3f} · 최대 {max(scores):.3f} · 평균 {np.mean(scores):.3f}")
            if label.startswith("난수"):
                noise_max = max(scores)
        expect(noise_max > 0.6, "정답 없는 데이터도 운 좋은 한 번의 분할에서는 0.6을 넘는다(그래서 반복 교차 검증·순열 검정)")

        log("")
        log("## 7. 같은 클래스가 이어진 파일 - 섞지 않는 KFold와 층화 반복 교차 검증")
        fs, ls = bl.load(None, srt, "diagnosis")
        Xs, ys = bl.prepare(fs, ls, "malignant", 5)
        naive = [float(ys[te].mean()) for _, te in bl.naive_cv(5).split(Xs, ys)]
        log(f"  KFold(n_splits=5) 기본값(섞지 않음): 겹별 시험 데이터의 관심 클래스(malignant) 비율 {', '.join(f'{r:.1%}' for r in naive)}")
        strat = [float(ys[te].mean()) for _, te in RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=0).split(Xs, ys)]
        log(f"  도구(RepeatedStratifiedKFold): 15겹 관심 클래스 비율 {min(strat):.1%}~{max(strat):.1%}")
        expect(min(naive) == 0.0 and max(naive) == 1.0 and 0.35 < min(strat) and max(strat) < 0.40,
               "섞지 않으면 한 클래스만 든 겹이 생기고, 층화하면 겹마다 37% 안팎")

        log("")
        log("## 8. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("특성 선택을 전체 데이터로 먼저(누수)",
             '        steps.append(("select", SelectKBest(f_classif, k=select_k)))  # 겹마다 학습 데이터로만 고른다',
             "        X = SelectKBest(f_classif, k=select_k).fit_transform(X, y)  # (결함) 전체 데이터로 미리 고름",
             "test_da010.Baseline.test_feature_selection_inside_folds"),
            ("섞지 않는 KFold",
             "    cv = RepeatedStratifiedKFold(n_splits=folds, n_repeats=repeats, random_state=seed)",
             "    cv = naive_cv(folds)", "test_da010.Baseline.test_folds_are_stratified_on_sorted_data"),
            ("관심 클래스 반대로",
             "    y = (labels == positive).astype(int).to_numpy()", "    y = (labels != positive).astype(int).to_numpy()",
             "test_da010.Baseline.test_positive_class_is_mapped_to_1"),
            ("가장 강한 기준 대신 무작위 추측(uniform)과 비교",
             "    best = max(baselines, key=lambda n: summary[n][metric][0])", '    best = "기준: uniform"',
             "test_da010.Baseline.test_imbalanced_accuracy_paradox"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_da010.py", "baseline.py", "make_data.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "baseline.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "baseline.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "ValueError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 9. 출력 캡처 상태(UTF-8 모드 없이)")
        code, text = run([TOOL, "--dataset", "breast_cancer", "--positive", "malignant", "--permutations", "50"], captured=True)
        log(f"$ python baseline.py --dataset breast_cancer --positive malignant --permutations 50   "
            f"(출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
        log(text)
        expect(code == 0 and "Traceback" not in text and "판정: 통과" in text, "중단 없이 결과 출력")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/DA-010/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
