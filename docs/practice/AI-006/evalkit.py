r"""검색·답변 품질 평가셋 도구 (가이드 AI-006 실습 자료, MIT — docs/practice/LICENSE).

Python 표준 라이브러리만 쓴다. 데이터 폴더에는 corpus/*.md(문서)와 평가셋 두 개가 있어야 한다.
  qa_dev.jsonl      개발용: 실패를 보고 시스템을 고치는 데 쓴다.
  qa_holdout.jsonl  보고용(held-out): 바꾸기 전에 정해 두고, 개선을 보고할 때 한 번만 본다. 내용을 보고 고치지 않는다.

    python evalkit.py evaluate <데이터 폴더> [--set dev|holdout|both] [--retriever word|bigram|both] [--k 3]
                                            [--no-normalize] [--synonyms 동의어.json]
    python evalkit.py answers <데이터 폴더> <답 파일.jsonl> [--set dev]
    python evalkit.py gate <데이터 폴더> --baseline baseline.json [--set dev] [--retriever bigram] [--k 3] [--tolerance 0.02] [--write]

평가셋 한 줄: {"id": "q01", "question": "...", "relevant": ["문서 id", ...], "answers": ["참고 답", ...]}
  relevant가 빈 목록이면 '답이 없는 질문'이다. 검색 지표에서는 빼고 따로 센다.
답 파일 한 줄: {"id": "q01", "answer": "..."}

설계 근거 (2026-11-26 확인):
- 검색 지표: precision@k(상위 k개 중 관련 문서 비율), MRR(첫 관련 문서 순위의 역수) — Elasticsearch Ranking evaluation API 문서.
  nDCG@k — scikit-learn ndcg_score 문서(로그 할인 뒤 이상적인 순서의 DCG로 나눔). 이 도구는 관련 있음 1·없음 0을 쓴다.
  상위 k개에 관련 문서가 없으면 MRR은 0으로 둔다(이 도구의 규칙).
- 검색기: BM25(k1=1.2, b=0.75 — SQLite FTS5 bm25() 문서와 같은 상수).
  IDF는 음수가 되지 않는 log(1 + (N - n + 0.5)/(n + 0.5))를 쓴다(이 도구의 선택).
- 답 채점: SQuAD v1.1 공식 평가 스크립트(Hugging Face evaluate에 있는 compute_score.py)의 방식 —
  정규화(소문자, 문장부호·영어 관사·여분 공백 제거) 뒤 완전 일치(EM), 낱말 겹침 F1. 여러 참고 답 중 가장 높은 값.
  공식 스크립트는 ASCII 문장부호·기호(string.punctuation: $ + < = > 등 포함)를 지운다. 이 도구는 그것에 더해
  유니코드 문장부호(P 범주: 「」 … 등)도 지운다(한국어 답에 쓰이는 문장부호 때문 — 이 도구의 추가).
  답 파일에 빠진 문항은 0점이다(답을 거절하려면 "모름" 같은 답을 명시해야 한다).
  한국어는 조사가 낱말에 붙어 낱말 F1이 0이 되기 쉬워 글자 단위 F1도 함께 낸다(이 도구의 추가).
- 문자열 정규화: unicodedata.normalize("NFKC") — 전각 문자(ＶＰＮ)와 자모가 분리된 한글(NFD)을 맞춘다.

종료 코드: 0 정상, 1 회귀(gate에서 기준보다 떨어짐), 2 입력 오류, 3 실행 오류.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import string
import sys
import traceback
import unicodedata
from collections import Counter
from pathlib import Path

EXIT_OK, EXIT_REGRESSION, EXIT_INPUT, EXIT_RUN = 0, 1, 2, 3
METRICS = ("recall", "precision", "mrr", "ndcg")
NO_ANSWER = {"", "모름", "답 없음", "알 수 없음", "unknown"}  # 답이 없는 질문에 맞는 답으로 인정하는 표현
TOKEN = re.compile(r"[0-9a-z가-힣]+")  # 정규화 뒤의 숫자·영문 소문자·완성형 한글
HANGUL = re.compile(r"[가-힣]")


class InputError(Exception):
    pass


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------- 토큰화와 검색 ----------

def prepare(text: str, normalize: bool = True) -> str:
    return (unicodedata.normalize("NFKC", text) if normalize else text).lower()


def word_tokens(text: str, normalize: bool = True) -> list[str]:
    return TOKEN.findall(prepare(text, normalize))


def bigram_tokens(text: str, normalize: bool = True) -> list[str]:
    """낱말 + 한글 낱말의 두 글자 조각. '연차휴가를'과 '연차휴가는'이 '연차'·'차휴'·'휴가'를 함께 갖게 된다."""
    out = []
    for w in word_tokens(text, normalize):
        out.append(w)
        if len(w) >= 2 and HANGUL.search(w):
            out.extend(w[i:i + 2] for i in range(len(w) - 1))
    return out


TOKENIZERS = {"word": word_tokens, "bigram": bigram_tokens}
SETS = {"dev": "qa_dev.jsonl", "holdout": "qa_holdout.jsonl"}
ASCII_PUNCT = set(string.punctuation)


class BM25:
    def __init__(self, docs: dict[str, str], tokenizer, normalize: bool = True, k1: float = 1.2, b: float = 0.75):
        self.tokenizer, self.normalize, self.k1, self.b = tokenizer, normalize, k1, b
        self.tf = {d: Counter(tokenizer(t, normalize)) for d, t in docs.items()}
        self.len = {d: sum(c.values()) for d, c in self.tf.items()}
        self.avg = sum(self.len.values()) / len(self.len) if self.len else 0.0
        df = Counter(t for c in self.tf.values() for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_terms: set[str], doc: str) -> float:
        c, dl, s = self.tf[doc], self.len[doc], 0.0
        for t in query_terms:
            f = c.get(t, 0)
            if f:
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
        return s

    def search(self, query: str, k: int, synonyms: dict[str, list[str]] | None = None) -> list[str]:
        if synonyms:  # 질문에 열쇠 문구가 있으면 동의어를 덧붙인다(질의 확장)
            q = prepare(query, self.normalize)
            query += "".join(" " + " ".join(v) for key, v in synonyms.items() if prepare(key, self.normalize) in q)
        terms = set(self.tokenizer(query, self.normalize))
        scored = [(self.score(terms, d), d) for d in self.tf]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(key=lambda x: (-x[0], x[1]))  # 점수가 같으면 문서 id 순(결과가 실행마다 같도록)
        return [d for _, d in scored[:k]]


# ---------- 검색 지표 ----------

def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant)


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / k


def mrr_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    for i, d in enumerate(ranked[:k], start=1):
        if d in relevant:
            return 1 / i  # '첫' 관련 문서
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    dcg = sum(1 / math.log2(i + 1) for i, d in enumerate(ranked[:k], start=1) if d in relevant)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return dcg / ideal


METRIC_FN = {"recall": recall_at_k, "precision": precision_at_k, "mrr": mrr_at_k, "ndcg": ndcg_at_k}


# ---------- 입력 ----------

def load_corpus(folder: Path) -> dict[str, str]:
    corpus = folder / "corpus"
    if not corpus.is_dir():
        raise InputError(f"문서 폴더가 없습니다: {corpus}")
    docs = {p.stem: p.read_text(encoding="utf-8-sig") for p in sorted(corpus.glob("*.md"))}
    if not docs:
        raise InputError(f"문서(*.md)가 없습니다: {corpus}")
    return docs


def load_jsonl(path: Path, need: tuple[str, ...]) -> list[dict]:
    if not path.is_file():
        raise InputError(f"파일이 없습니다: {path}")
    rows = []
    for no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{path.name} {no}행: JSON이 아닙니다({e.msg}).") from None
        missing = [k for k in need if k not in row]
        if missing:
            raise InputError(f"{path.name} {no}행: {', '.join(missing)} 항목이 없습니다.")
        rows.append(row)
    ids = [r["id"] for r in rows]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise InputError(f"{path.name}: id가 겹칩니다: {', '.join(dup)}")
    return rows


def load_qa(folder: Path, docs: dict[str, str] | None, qa_set: str = "dev") -> list[dict]:
    name = SETS[qa_set]
    qa = load_jsonl(folder / name, ("id", "question", "relevant", "answers"))
    unknown = sorted({d for q in qa for d in q["relevant"] if docs is not None and d not in docs})
    if unknown:
        raise InputError(f"{name}의 relevant에 없는 문서 id: {', '.join(unknown)}")
    return qa


def load_synonyms(path: Path | None) -> dict[str, list[str]] | None:
    if path is None:
        return None
    if not path.is_file():
        raise InputError(f"동의어 파일이 없습니다: {path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not all(isinstance(v, list) for v in data.values()):
        raise InputError('동의어 파일은 {"문구": ["동의어", ...]} 형식이어야 합니다.')
    return data


# ---------- 검색 평가 ----------

def evaluate(folder: Path, retriever: str, k: int, normalize: bool = True, qa_set: str = "dev",
             synonyms: dict[str, list[str]] | None = None) -> dict:
    if k < 1:
        raise InputError("--k는 1 이상이어야 합니다.")
    docs = load_corpus(folder)
    qa = load_qa(folder, docs, qa_set)
    index = BM25(docs, TOKENIZERS[retriever], normalize)
    per, no_answer = [], []
    for q in qa:
        ranked = index.search(q["question"], k, synonyms)
        if not q["relevant"]:
            no_answer.append({"id": q["id"], "ranked": ranked})
            continue
        rel = set(q["relevant"])
        per.append({"id": q["id"], "question": q["question"], "relevant": q["relevant"], "ranked": ranked,
                    **{m: METRIC_FN[m](ranked, rel, k) for m in METRICS}})
    means = {m: sum(p[m] for p in per) / len(per) for m in METRICS} if per else {m: 0.0 for m in METRICS}
    return {"retriever": retriever + ("+syn" if synonyms else ""), "set": qa_set, "k": k, "docs": len(docs),
            "questions": len(qa), "per": per, "no_answer": no_answer, "means": means}


def print_eval(reports: list[dict]) -> None:
    r0 = reports[0]
    k = r0["k"]
    label = {"dev": "개발용", "holdout": "보고용"}[r0["set"]]
    print(f"평가셋({label} {SETS[r0['set']]}): {r0['questions']}문항(검색 지표 대상 {len(r0['per'])} · 답이 없는 질문 {len(r0['no_answer'])}) "
          f"· 문서 {r0['docs']}개 · k={k}")
    print(f"  {'검색기':<8}" + "".join(f"{h:>13}" for h in (f"recall@{k}", f"precision@{k}", f"MRR@{k}", f"nDCG@{k}")))
    for r in reports:
        print(f"  {r['retriever']:<8}" + "".join(f"{r['means'][m]:>13.3f}" for m in METRICS))
    for r in reports:
        missed = [p for p in r["per"] if p["recall"] < 1]
        print(f"관련 문서를 다 찾지 못한 질문 ({r['retriever']}): {len(missed)}개")
        for p in missed:
            got = ", ".join(p["ranked"]) or "(없음)"
            print(f"  {p['id']} {p['question']!r} 정답 {', '.join(p['relevant'])} | 받은 문서 {got}")
        for n in r["no_answer"]:
            got = ", ".join(n["ranked"]) or "(없음)"
            print(f"  답이 없는 질문 {n['id']}: 받은 문서 {got}"
                  + (" - 이 문서로 답을 만들면 지어낸 답이 될 수 있음" if n["ranked"] else ""))


# ---------- 답 채점 ----------

def normalize_answer(s: str) -> str:
    """SQuAD v1.1 방식(소문자, ASCII 문장부호·기호·영어 관사·여분 공백 제거)에 NFKC와 유니코드 문장부호 제거를 더한 정규화."""
    s = unicodedata.normalize("NFKC", s).lower()
    s = "".join(ch for ch in s if ch not in ASCII_PUNCT and not unicodedata.category(ch).startswith("P"))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def _f1(pred: list[str], gold: list[str]) -> float:
    same = sum((Counter(pred) & Counter(gold)).values())
    if same == 0:
        return 0.0
    p, r = same / len(pred), same / len(gold)
    return 2 * p * r / (p + r)


def score_answer(pred: str, golds: list[str]) -> dict[str, float]:
    """완전 일치, 낱말 F1, 글자 F1(공백 제외). 참고 답이 여러 개면 각각 가장 높은 값. 참고 답이 없으면 '답 없음' 판정."""
    p = normalize_answer(pred)
    if not golds:
        ok = float(p in NO_ANSWER)
        return {"em": ok, "f1_word": ok, "f1_char": ok}
    best = {"em": 0.0, "f1_word": 0.0, "f1_char": 0.0}
    for g in map(normalize_answer, golds):
        best["em"] = max(best["em"], float(p == g))
        best["f1_word"] = max(best["f1_word"], _f1(p.split(), g.split()))
        best["f1_char"] = max(best["f1_char"], _f1(list(p.replace(" ", "")), list(g.replace(" ", ""))))
    return best


def score_answers(folder: Path, answers_path: Path, qa_set: str = "dev") -> dict:
    qa = load_qa(folder, None, qa_set)
    preds = {r["id"]: str(r["answer"]) for r in load_jsonl(answers_path, ("id", "answer"))}
    extra = sorted(set(preds) - {q["id"] for q in qa})
    if extra:
        raise InputError(f"평가셋에 없는 id의 답: {', '.join(extra)}")
    per, missing = [], []
    for q in qa:
        if q["id"] not in preds:  # 빠진 답은 0점: 파이프라인 오류와 의도한 '답 거절'을 섞지 않는다
            missing.append(q["id"])
            s = {"em": 0.0, "f1_word": 0.0, "f1_char": 0.0}
        else:
            s = score_answer(preds[q["id"]], q["answers"])
        per.append({"id": q["id"], "pred": preds.get(q["id"], ""), "golds": q["answers"], **s})
    means = {m: sum(p[m] for p in per) / len(per) for m in ("em", "f1_word", "f1_char")}
    return {"per": per, "means": means, "missing": missing}


def print_answers(name: str, rep: dict) -> None:
    m = rep["means"]
    print(f"{name}: {len(rep['per'])}문항 · EM {m['em'] * 100:.1f} · 낱말 F1 {m['f1_word'] * 100:.1f} · 글자 F1 {m['f1_char'] * 100:.1f}"
          + (f" · 답 누락 {len(rep['missing'])}개(0점으로 채점: {', '.join(rep['missing'])})" if rep["missing"] else ""))
    for p in rep["per"]:
        if p["em"] < 1:
            gold = " / ".join(p["golds"]) or "(답 없음)"
            print(f"  {p['id']} EM 0 · 낱말 F1 {p['f1_word']:.2f} · 글자 F1 {p['f1_char']:.2f} | 답 {p['pred']!r} | 참고 {gold}")


# ---------- 회귀 게이트 ----------

def gate(folder: Path, baseline: Path, retriever: str, k: int, tolerance: float, write: bool, qa_set: str = "dev") -> int:
    rep = evaluate(folder, retriever, k, qa_set=qa_set)
    now = {m: round(v, 4) for m, v in rep["means"].items()}
    key = f"{qa_set}:{retriever}@{k}"
    if write:
        data = json.loads(baseline.read_text(encoding="utf-8")) if baseline.is_file() else {}
        data[key] = now
        baseline.write_bytes((json.dumps(data, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        print(f"기준 저장: {baseline.name} [{key}] " + " · ".join(f"{m} {v:.3f}" for m, v in now.items()))
        return EXIT_OK
    if not baseline.is_file():
        raise InputError(f"기준 파일이 없습니다: {baseline} (먼저 --write로 만드세요)")
    data = json.loads(baseline.read_text(encoding="utf-8"))
    if key not in data:
        raise InputError(f"기준 파일에 {key} 항목이 없습니다(있는 것: {', '.join(data) or '없음'}).")
    worse = []
    for m in METRICS:
        base = data[key][m]
        flag = now[m] < base - tolerance
        worse += [m] if flag else []
        print(f"  {m:<9} 기준 {base:.3f} · 지금 {now[m]:.3f} · 차이 {now[m] - base:+.3f}" + (" -> 회귀" if flag else ""))
    if worse:
        print(f"회귀: {', '.join(worse)}가 기준보다 {tolerance:g} 넘게 떨어졌습니다(종료 코드 1).")
        return EXIT_REGRESSION
    print(f"통과: 모든 지표가 기준 - {tolerance:g} 이상입니다.")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    _safe_stdio()
    ap = argparse.ArgumentParser(description="검색·답변 품질 평가셋 (BM25 검색, recall·precision·MRR·nDCG, EM·F1, 회귀 게이트)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate", help="검색 품질 평가")
    e.add_argument("data", type=Path)
    e.add_argument("--retriever", choices=["word", "bigram", "both"], default="both")
    e.add_argument("--k", type=int, default=3)
    e.add_argument("--no-normalize", action="store_true", help="NFKC 정규화를 끈다(비교 실험용)")
    e.add_argument("--set", choices=["dev", "holdout", "both"], default="dev", help="평가셋(개발용·보고용)")
    e.add_argument("--synonyms", type=Path, default=None, help='질의 확장용 동의어 JSON {"문구": ["동의어"]}')
    a = sub.add_parser("answers", help="답 채점(EM·F1)")
    a.add_argument("data", type=Path)
    a.add_argument("answers", type=Path, nargs="+")
    a.add_argument("--set", choices=["dev", "holdout"], default="dev")
    g = sub.add_parser("gate", help="기준 대비 회귀 검사")
    g.add_argument("data", type=Path)
    g.add_argument("--baseline", type=Path, required=True)
    g.add_argument("--retriever", choices=["word", "bigram"], default="bigram")
    g.add_argument("--k", type=int, default=3)
    g.add_argument("--tolerance", type=float, default=0.02)
    g.add_argument("--write", action="store_true", help="지금 값을 기준으로 저장")
    g.add_argument("--set", choices=["dev", "holdout"], default="dev")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "evaluate":
            names = ["word", "bigram"] if args.retriever == "both" else [args.retriever]
            sets = ["dev", "holdout"] if args.set == "both" else [args.set]
            syn = load_synonyms(args.synonyms)
            for s in sets:
                print_eval([evaluate(args.data, n, args.k, not args.no_normalize, s, syn) for n in names])
            return EXIT_OK
        if args.cmd == "answers":
            for path in args.answers:
                print_answers(path.name, score_answers(args.data, path, args.set))
            return EXIT_OK
        if args.tolerance < 0:
            raise InputError("--tolerance는 0 이상이어야 합니다.")
        return gate(args.data, args.baseline, args.retriever, args.k, args.tolerance, args.write, args.set)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return EXIT_INPUT
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"실행 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_RUN
    except Exception:
        traceback.print_exc()
        print("실행 오류: 예상하지 못한 예외(위 추적 참고)", file=sys.stderr)
        return EXIT_RUN


if __name__ == "__main__":
    sys.exit(main())
