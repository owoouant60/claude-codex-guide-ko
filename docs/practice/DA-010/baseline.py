r"""분류 모델 베이스라인 점검 도구 (가이드 DA-010 실습 자료, MIT — docs/practice/LICENSE).

같은 교차 검증(층화·반복·시드 고정)에서 기준 모델(DummyClassifier 3종)과 간단한 모델(표준화 + 로지스틱 회귀,
선택하면 특성 선택까지)을 비교하고, 순열 검정으로 '우연보다 나은가'를 확인한다. 전처리·특성 선택은 모두
Pipeline 안에 넣어 겹마다 학습 데이터로만 학습한다(누수 방지).

    python baseline.py --dataset breast_cancer --positive malignant
    python baseline.py --csv data.csv --target label --positive yes [--select-k 25] [--metric balanced_accuracy]
        [--margin 0.05] [--alpha 0.05] [--permutations 100] [--folds 5] [--repeats 3] [--seed 0] [--json out.json]

순열 검정도 표와 같은 겹(층화 5겹 × 3회 반복)에서 잰다 — '원래 점수'는 표의 모델 평균과 같다.
종료 코드: 0 통과(가장 강한 기준보다 --margin 이상 높고 순열 검정 p < --alpha), 1 통과 못 함, 2 입력 오류
(숫자가 아니거나 결측·무한대가 있는 특성, 이진이 아닌 대상, 순열 횟수가 적어 p < --alpha가 될 수 없는 설정 등).
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.datasets import load_breast_cancer
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import UndefinedMetricWarning
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, make_scorer
from sklearn.model_selection import KFold, RepeatedStratifiedKFold, cross_validate, permutation_test_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

METRICS = ("accuracy", "balanced_accuracy", "f1", "roc_auc", "average_precision")
BASELINES = ("most_frequent", "stratified", "uniform")
MODEL = "로지스틱 회귀"


def scorers() -> dict:
    # 관심 클래스(positive)를 1로 바꿔 두었으므로 f1·roc_auc·average_precision은 pos_label=1(기본값)로 그 클래스를 본다.
    # f1은 관심 클래스를 하나도 예측하지 않는 기준 모델에서 경고 대신 0을 쓰도록 zero_division=0.
    return {"accuracy": "accuracy", "balanced_accuracy": "balanced_accuracy",
            "f1": make_scorer(f1_score, zero_division=0), "roc_auc": "roc_auc", "average_precision": "average_precision"}


def naive_cv(folds: int) -> KFold:
    """비교용(쓰지 말 것): 섞지도 층화하지도 않는 KFold — 정렬된 데이터에서 한 클래스만 든 겹이 생긴다."""
    return KFold(n_splits=folds)


def load(dataset: str | None, csv: Path | None, target: str | None) -> tuple[pd.DataFrame, pd.Series]:
    if dataset:
        if dataset != "breast_cancer":
            raise ValueError("--dataset은 breast_cancer만 지원")
        d = load_breast_cancer(as_frame=True)
        return d.data, pd.Series(np.asarray(d.target_names)[d.target], name="diagnosis")  # 0 → malignant, 1 → benign
    if csv is None or not target:
        raise ValueError("--dataset 또는 --csv와 --target이 필요")
    df = pd.read_csv(csv)
    if target not in df.columns:
        raise ValueError(f"대상 열 '{target}'이 없음 (열: {', '.join(map(str, df.columns[:8]))}…)")
    return df.drop(columns=[target]), df[target]


def prepare(features: pd.DataFrame, labels: pd.Series, positive: str, folds: int) -> tuple[np.ndarray, np.ndarray]:
    non_numeric = [c for c in features.columns if not pd.api.types.is_numeric_dtype(features[c])]
    if non_numeric:
        raise ValueError(f"숫자가 아닌 특성 {len(non_numeric)}개({', '.join(map(str, non_numeric[:3]))}) — 이 도구는 숫자 특성만 다룸")
    missing = int(features.isna().sum().sum()) + int(labels.isna().sum())
    if missing:
        raise ValueError(f"결측값 {missing}개 — 먼저 결측을 점검·처리할 것(DA-001)")
    X = features.to_numpy(dtype=float)
    infinite = int((~np.isfinite(X)).sum())
    if infinite:  # pandas는 inf를 실수 무한대로 읽고 isna()는 결측으로 보지 않는다
        raise ValueError(f"무한대 값 {infinite}개 — 이 도구는 유한한 숫자 특성만 다룸")
    classes = sorted(labels.astype(str).unique())
    if len(classes) != 2:
        raise ValueError(f"이진 분류만 지원: 클래스 {len(classes)}개({', '.join(classes[:5])})")
    if positive not in classes:
        raise ValueError(f"--positive '{positive}'가 대상 값({', '.join(classes)})에 없음")
    labels = labels.astype(str)
    y = (labels == positive).astype(int).to_numpy()  # 관심 클래스 = 1 (f1·roc_auc·average_precision의 pos_label 기본값이 1)
    if min(np.bincount(y)) < folds:
        raise ValueError(f"적은 쪽 클래스가 {min(np.bincount(y))}개 — 겹 수({folds})보다 많아야 함")
    return X, y


def evaluate(X: np.ndarray, y: np.ndarray, *, select_k: int | None = None, metric: str = "balanced_accuracy",
             folds: int = 5, repeats: int = 3, seed: int = 0, permutations: int = 100,
             margin: float = 0.05, alpha: float = 0.05) -> dict:
    steps = []
    if select_k:
        steps.append(("select", SelectKBest(f_classif, k=select_k)))  # 겹마다 학습 데이터로만 고른다
    model = Pipeline(steps + [("scale", StandardScaler()), ("model", LogisticRegression(max_iter=5000))])
    cv = RepeatedStratifiedKFold(n_splits=folds, n_repeats=repeats, random_state=seed)
    candidates = {f"기준: {s}": DummyClassifier(strategy=s, random_state=seed) for s in BASELINES} | {MODEL: model}
    results = {}
    with warnings.catch_warnings():
        # 정밀도를 정의할 수 없다는 경고만 숨긴다(기준 모델이 관심 클래스를 하나도 예측하지 않을 때). 수렴 경고 등은 그대로 보인다
        warnings.simplefilter("ignore", category=UndefinedMetricWarning)
        for name, est in candidates.items():
            r = cross_validate(est, X, y, cv=cv, scoring=scorers(), error_score=np.nan)
            results[name] = {m: r[f"test_{m}"].tolist() for m in METRICS}
    fold_pos = [float(y[test].mean()) for _, test in cv.split(X, y)]
    summary = {name: {m: (float(np.mean(v)), float(np.std(v))) for m, v in r.items()} for name, r in results.items()}
    baselines = [n for n in summary if n != MODEL]
    best = max(baselines, key=lambda n: summary[n][metric][0])
    diff = summary[MODEL][metric][0] - summary[best][metric][0]
    # 표와 같은 겹에서 잰다 → 원래 점수 = 표의 모델 평균. 학습 횟수는 (순열 + 1) × 겹 수(기본 101 × 15)
    score, perm, p = permutation_test_score(model, X, y, cv=cv, n_permutations=permutations,
                                            scoring=scorers()[metric], random_state=seed)
    passed = bool(diff >= margin and p < alpha)
    return {"n": int(len(y)), "features": int(X.shape[1]), "positives": int(y.sum()), "metric": metric,
            "folds": folds, "repeats": repeats, "seed": seed, "fold_positive_rate": [min(fold_pos), max(fold_pos)],
            "scores": results, "summary": summary, "best_baseline": best, "diff": float(diff),
            "permutation": {"score": float(score), "mean": float(np.mean(perm)), "p": float(p), "n": permutations},
            "margin": margin, "alpha": alpha, "passed": passed}


def report(res: dict, title: str, positive: str) -> str:
    rate = res["positives"] / res["n"]
    lo, hi = res["fold_positive_rate"]
    lines = [f"데이터: {title} · 행 {res['n']:,} · 특성 {res['features']:,} · 관심 클래스(positive) '{positive}' {res['positives']:,}개({rate:.1%})",
             f"검증: 층화 {res['folds']}겹 × {res['repeats']}회 반복(시드 {res['seed']}) — 겹마다 시험 데이터의 관심 클래스 비율 {lo:.1%}~{hi:.1%}",
             "| 모델 | " + " | ".join(METRICS) + " |", "|---|" + "---|" * len(METRICS)]
    for name, s in res["summary"].items():
        lines.append(f"| {name} | " + " | ".join(f"{s[m][0]:.3f} ± {s[m][1]:.3f}" for m in METRICS) + " |")
    m, best, perm = res["metric"], res["best_baseline"], res["permutation"]
    lines.append(f"가장 강한 기준({m}): {best} {res['summary'][best][m][0]:.3f} → 모델과의 차이 {res['diff']:+.3f} (기준선 --margin {res['margin']:g})")
    lines.append(f"순열 검정({m}, 표와 같은 겹): 원래 점수 {perm['score']:.3f} · 대상을 섞은 {perm['n']}회 평균 {perm['mean']:.3f} · p = {perm['p']:.4f} (--alpha {res['alpha']:g})")
    if res["passed"]:
        lines.append("판정: 통과 — 가장 강한 기준보다 margin 이상 높고, 우연(대상을 섞은 경우)보다 낫다")
    else:
        why = []
        if res["diff"] < res["margin"]:
            why.append(f"기준과의 차이 {res['diff']:+.3f} < {res['margin']:g}")
        if perm["p"] >= res["alpha"]:
            why.append(f"p = {perm['p']:.4f} ≥ {res['alpha']:g}")
        lines.append("판정: 통과 못 함 — " + ", ".join(why))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="분류 모델을 기준 모델(DummyClassifier)과 같은 교차 검증에서 비교")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--dataset", help="내장 예제: breast_cancer")
    src.add_argument("--csv", type=Path)
    ap.add_argument("--target", help="--csv의 대상 열 이름")
    ap.add_argument("--positive", required=True, help="관심 있는 쪽(positive) 클래스 값 — 1로 바꿔 f1·roc_auc·average_precision의 기준으로 씀")
    ap.add_argument("--select-k", type=int, help="F 검정으로 고를 특성 수(Pipeline 안에서 겹마다)")
    ap.add_argument("--metric", default="balanced_accuracy", choices=METRICS, help="판정에 쓰는 지표")
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--permutations", type=int, default=100, help="순열 검정 횟수(가장 작은 p = 1/(횟수 + 1))")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", type=Path, help="겹별 점수와 판정을 JSON으로 저장")
    a = ap.parse_args(argv)
    try:
        if a.folds < 2 or a.repeats < 1 or a.permutations < 1 or (a.select_k is not None and a.select_k < 1):
            raise ValueError("--folds는 2 이상, --repeats·--permutations·--select-k는 1 이상")
        if 1 / (a.permutations + 1) >= a.alpha:
            raise ValueError(f"--permutations {a.permutations}이면 가장 작은 p가 {1 / (a.permutations + 1):.4f} ≥ --alpha {a.alpha:g} — 어떤 모델도 통과할 수 없음")
        features, labels = load(a.dataset, a.csv, a.target)
        X, y = prepare(features, labels, a.positive, a.folds)
        if a.select_k and a.select_k > X.shape[1]:
            raise ValueError(f"--select-k {a.select_k} > 특성 수 {X.shape[1]}")
    except (ValueError, OSError, pd.errors.ParserError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    res = evaluate(X, y, select_k=a.select_k, metric=a.metric, folds=a.folds, repeats=a.repeats, seed=a.seed,
                   permutations=a.permutations, margin=a.margin, alpha=a.alpha)
    print(report(res, a.dataset or a.csv.name, a.positive))
    if a.json:
        a.json.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
