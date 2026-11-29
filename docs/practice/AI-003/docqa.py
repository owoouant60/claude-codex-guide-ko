"""AI-003 문서 검색형 Q&A 도구 (MIT — docs/practice/LICENSE). Python 표준 라이브러리만 쓴다.

내 PC의 Markdown 문서를 제목 단위 조각으로 나눠 색인하고, 질문과 맞는 조각을 BM25 점수로 찾아 출처(파일·줄·제목)와 함께 보여 준다.
맞는 조각이 없으면 '문서에서 찾지 못함'이라고 답한다. AI 모델에 넘길 요청문(발췌만 근거로, 모르면 모른다고, 출처 표시)을 만들 수 있지만 보내지는 않는다.

    python docqa.py index 문서폴더 --out 색인.json [--tokenizer bigram|word]
    python docqa.py ask 색인.json "질문" [--k 3] [--min-score 2.1] [--prompt 요청문.txt]
    python docqa.py eval 문서폴더 질문.csv [--k 3] [--min-score 2.1] [--compare]   # 맞힌 비율·모른다고 한 비율·점수 틈

종료 코드: 0 정상(ask는 찾음, eval은 기준 통과) · 1 찾지 못함·기준 미달·색인이 오래됨 · 2 입력 오류
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

K1, B = 1.2, 0.75  # Lucene BM25Similarity의 기본값
MIN_SCORE = 2.1  # 이 예시 문서·질문으로 정한 '찾았다'고 볼 1위 점수 - 문서 묶음이 바뀌면 eval로 다시 정해야 함
MAX_CHUNK = 600  # 조각 하나의 최대 글자 수(넘으면 빈 줄에서 나눔)
HANGUL = re.compile(r"[가-힣]+")
WORD = re.compile(r"[가-힣]+|[a-z0-9]+")
NOT_FOUND = "문서에서 찾지 못함"


class InputError(Exception):
    pass


# ---------------------------------------------------------------- 낱말 나누기

def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()  # 전각 ＶＰＮ → vpn, 대소문자 없앰


def tokens(text: str, kind: str = "bigram") -> list[str]:
    """bigram: 한글은 붙은 두 글자씩(조사가 붙어도 맞게), 한 글자뿐이면 그 글자, 영문·숫자는 낱말. word: 띄어쓴 덩어리 그대로."""
    out = []
    for m in WORD.finditer(normalize(text)):
        w = m.group()
        if kind == "bigram" and HANGUL.fullmatch(w):
            out += [w[i:i + 2] for i in range(len(w) - 1)] if len(w) > 1 else [w]
        else:
            out.append(w)
    return out


# ---------------------------------------------------------------- 조각 나누기와 색인

def chunks_of(path: Path, root: Path) -> list[dict]:
    """'#'·'##' 제목마다 조각 하나. 제목 아래 글이 MAX_CHUNK를 넘으면 빈 줄에서 나눔. 줄 번호는 1부터."""
    lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    out, title, heading, buf = [], "", "", []

    def flush() -> None:
        groups, cur = [], []
        for n, ln in buf:
            if not ln.strip() and sum(len(t) for _, t in cur) > MAX_CHUNK:
                groups.append(cur)
                cur = []
            else:
                cur.append((n, ln))
        groups.append(cur)
        for g in groups:
            body = [(n, t) for n, t in g if t.strip()]
            if body:
                out.append({"file": path.relative_to(root).as_posix(), "heading": heading or title or path.stem, "title": title,
                            "start": body[0][0], "end": body[-1][0], "text": "\n".join(t for _, t in body)})
        buf.clear()

    for i, ln in enumerate(lines, start=1):
        m = re.match(r"(#{1,2})\s+(.*)", ln)
        if m:
            flush()
            if m.group(1) == "#":
                title, heading = m.group(2).strip(), ""
            else:
                heading = m.group(2).strip()
        else:
            buf.append((i, ln))
    flush()
    return out


def build_index(docs: Path, kind: str = "bigram") -> dict:
    if not docs.is_dir():
        raise InputError(f"문서 폴더가 없음: {docs}")
    files = sorted(docs.rglob("*.md"))
    if not files:
        raise InputError(f"문서 폴더에 .md 파일이 없음: {docs}")
    chunks, df = [], Counter()
    sources = {}
    for f in files:
        try:
            raw = f.read_bytes()
            raw.decode("utf-8")
        except UnicodeDecodeError:
            raise InputError(f"UTF-8로 읽지 못함: {f.name}") from None
        sources[f.relative_to(docs).as_posix()] = hashlib.sha256(raw).hexdigest()
        for c in chunks_of(f, docs):
            tf = Counter(tokens(c["heading"] + "\n" + c["text"], kind))  # 제목도 조각의 낱말로 셈
            c["tf"], c["length"] = dict(tf), sum(tf.values())
            df.update(tf.keys())
            chunks.append(c)
    avgdl = sum(c["length"] for c in chunks) / len(chunks)  # Lucene: sumTotalTermFreq / docCount
    return {"version": 1, "tokenizer": kind, "k1": K1, "b": B, "docs": str(docs.resolve()), "sources": sources,
            "n": len(chunks), "avgdl": avgdl, "df": dict(df), "chunks": chunks}


def stale_files(index: dict) -> list[str]:
    root = Path(index["docs"])
    now = {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(root.rglob("*.md"))} if root.is_dir() else {}
    return sorted(k for k in set(now) | set(index["sources"]) if now.get(k) != index["sources"].get(k))


# ---------------------------------------------------------------- 점수

def idf(index: dict, term: str) -> float:
    n, d = index["n"], index["df"].get(term, 0)
    return math.log(1 + (n - d + 0.5) / (d + 0.5))  # Lucene BM25Similarity.idf


def bm25(index: dict, chunk: dict, terms: list[str]) -> float:
    norm = index["k1"] * (1 - index["b"] + index["b"] * chunk["length"] / index["avgdl"])
    score = 0.0
    for t in terms:
        f = chunk["tf"].get(t, 0)
        if f:
            score += idf(index, t) * f / (f + norm)  # Lucene: tf = freq / (freq + k1 * (1 - b + b * dl / avgdl))
    return score


def tf_only(index: dict, chunk: dict, terms: list[str]) -> float:
    return float(sum(chunk["tf"].get(t, 0) for t in terms))  # 비교용: 맞은 낱말 수만 셈(IDF·길이 보정 없음)


def search(index: dict, question: str, k: int = 3, rank: str = "bm25") -> list[tuple[float, dict]]:
    terms = sorted(set(tokens(question, index["tokenizer"])))
    if not terms:
        raise InputError("질문에 찾을 낱말이 없음")
    scorer = bm25 if rank == "bm25" else tf_only
    scored = sorted(((scorer(index, c, terms), c) for c in index["chunks"]), key=lambda x: (-x[0], x[1]["file"], x[1]["start"]))
    return [(s, c) for s, c in scored[:k] if s > 0]


def cite(c: dict) -> str:
    lines = f"{c['start']}줄" if c["start"] == c["end"] else f"{c['start']}~{c['end']}줄"
    where = f"{c['title']} > {c['heading']}" if c["title"] and c["title"] != c["heading"] else c["heading"]
    return f"{c['file']} {lines} · {where}"


def prompt_text(question: str, top: list[tuple[float, dict]]) -> str:
    """AI 모델에 넘길 요청문(보내지 않음). Claude 문서의 환각 줄이기: 모르면 모른다고, 주어진 문서만, 출처 표시."""
    parts = ["아래 <발췌>만 근거로 <질문>에 답하세요.",
             "- 발췌에 없는 내용은 짐작하지 말고 \"문서에서 찾지 못했습니다\"라고 답하세요.",
             "- 일반 지식이나 다른 회사의 관행으로 채우지 마세요.",
             "- 답의 문장마다 근거가 된 발췌 번호를 [1]처럼 붙이세요.", ""]
    for i, (_, c) in enumerate(top, start=1):
        parts += [f"<발췌 {i}> {cite(c)}", c["text"], f"</발췌 {i}>", ""]
    parts += ["<질문>", question, "</질문>"]
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------- 평가

def read_questions(path: Path) -> list[tuple[str, str]]:
    if not path.is_file():
        raise InputError(f"질문 파일이 없음: {path}")
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["question", "expected"]:
            raise InputError("질문 파일의 열은 question,expected")
        rows = [(r["question"].strip(), r["expected"].strip()) for r in reader]
    if not rows:
        raise InputError("질문이 없음")
    return rows


def evaluate(index: dict, questions: list[tuple[str, str]], k: int, min_score: float | None, rank: str = "bm25") -> dict:
    """min_score가 None이면 순위만 본다(비교용). 있으면 1위 점수가 기준 미만일 때 '찾지 못함'으로 본다."""
    hit1 = hitk = rr = right_none = answerable = 0
    details, ans_scores, none_scores = [], [], []
    for q, want in questions:
        top = search(index, q, k, rank)
        first = top[0][0] if top else 0.0
        found = bool(top) and (min_score is None or first >= min_score)
        ids = [f"{c['file']}#{c['heading']}" for _, c in top]
        if want == "없음":
            none_scores.append(first)
            right_none += not found
            mark = "맞음(모른다고 함)" if not found else f"틀림(없는데 {ids[0]}를 답함)"
        else:
            answerable += 1
            ans_scores.append(first)
            pos = ids.index(want) + 1 if found and want in ids else 0
            hit1 += pos == 1
            hitk += pos > 0
            rr += 1 / pos if pos else 0
            mark = f"{pos}위" if pos else ("찾지 못함" if not found else "목록에 없음")
        details.append((q, want, mark, first))
    return {"answerable": answerable, "hit1": hit1, "hitk": hitk, "mrr": rr / answerable if answerable else 0.0,
            "none_total": len(questions) - answerable, "right_none": right_none, "details": details,
            "ans_min": min(ans_scores, default=0.0), "none_max": max(none_scores, default=0.0)}


def report(name: str, r: dict, k: int, with_none: bool = True) -> str:
    line = f"{name}: 1위 맞힘 {r['hit1']}/{r['answerable']} · {k}위 안 {r['hitk']}/{r['answerable']} · MRR {r['mrr']:.2f}"
    return line + (f" · 없는 질문에 모른다고 함 {r['right_none']}/{r['none_total']}" if with_none else "")


# ---------------------------------------------------------------- 명령

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="docqa.py", description="문서 검색형 Q&A(출처와 함께, 모르면 모른다고)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("index")
    a.add_argument("docs")
    a.add_argument("--out", required=True)
    a.add_argument("--tokenizer", choices=["bigram", "word"], default="bigram")
    a = sub.add_parser("ask")
    a.add_argument("index")
    a.add_argument("question")
    a.add_argument("--k", type=int, default=3)
    a.add_argument("--min-score", type=float, default=MIN_SCORE)
    a.add_argument("--prompt")
    a = sub.add_parser("eval")
    a.add_argument("docs")
    a.add_argument("questions")
    a.add_argument("--k", type=int, default=3)
    a.add_argument("--min-score", type=float, default=MIN_SCORE)
    a.add_argument("--compare", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if getattr(args, "k", 1) < 1 or getattr(args, "min_score", 0) < 0:
            raise InputError("--k는 1 이상, --min-score는 0 이상")
        if args.cmd == "index":
            index = build_index(Path(args.docs), args.tokenizer)
            Path(args.out).write_text(json.dumps(index, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            print(f"색인: 파일 {len(index['sources'])}개 · 조각 {index['n']}개 · 낱말 종류 {len(index['df'])}개 · 나누기 {index['tokenizer']}")
            return 0
        if args.cmd == "ask":
            p = Path(args.index)
            if not p.is_file():
                raise InputError(f"색인 파일이 없음: {p} - 먼저 index")
            try:
                index = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                raise InputError(f"색인 파일을 읽지 못함: {p.name}") from None
            stale = stale_files(index)
            if stale:
                print(f"색인이 오래됨: {', '.join(stale)} - 색인한 뒤에 바뀌었거나 생겼거나 없어진 파일, 다시 index 할 것")
                return 1
            top = search(index, args.question, args.k)
            if not top or top[0][0] < args.min_score:
                print(f"{NOT_FOUND} (1위 점수 {top[0][0] if top else 0:.2f} - 기준 {args.min_score:.2f} 미만)")
                if top:
                    print(f"  가장 가까웠던 조각: {cite(top[0][1])}")
                return 1
            for i, (s, c) in enumerate(top, start=1):
                print(f"[{i}] 점수 {s:.2f} · {cite(c)}")
                for ln in c["text"].splitlines():
                    if ln.strip():
                        print(f"    {ln.strip()}")
            print(f"(1위 점수 {top[0][0]:.2f} - 기준 {args.min_score:.2f} 이상)")
            if args.prompt:
                Path(args.prompt).write_text(prompt_text(args.question, top), encoding="utf-8", newline="\n")
                print(f"요청문을 씀: {args.prompt} (AI 모델에 보내지는 않음)")
            return 0
        questions = read_questions(Path(args.questions))
        if args.compare:
            print("순위만 비교(기준 없이):")
            for kind, rank in (("word", "tf"), ("word", "bm25"), ("bigram", "tf"), ("bigram", "bm25")):
                r = evaluate(build_index(Path(args.docs), kind), questions, args.k, None, rank)
                print("  " + report(f"{'띄어쓰기 낱말' if kind == 'word' else '두 글자씩'} + {'맞은 수만' if rank == 'tf' else 'BM25'}", r, args.k, False))
        main_r = evaluate(build_index(Path(args.docs), "bigram"), questions, args.k, args.min_score)
        print(report(f"두 글자씩 + BM25 + 기준 {args.min_score:.2f}", main_r, args.k))
        if main_r["none_total"] == 0:
            print("점수 틈: 답이 없는 질문이 없어 기준을 정할 수 없음 - 평가셋에 답이 없는 질문도 넣을 것")
        else:
            print(f"점수 틈: 답이 있는 질문의 가장 낮은 1위 점수 {main_r['ans_min']:.2f} · 답이 없는 질문의 가장 높은 1위 점수 {main_r['none_max']:.2f}"
                  + (" - 기준을 그 사이에 둘 것" if main_r["ans_min"] > main_r["none_max"] else " - 겹쳐서 기준 하나로 가를 수 없음"))
        print("질문별:")
        for q, want, mark, first in main_r["details"]:
            print(f"  {mark:<12} 1위 점수 {first:5.2f} · {q} → 정답 {want}")
        ok = main_r["hitk"] == main_r["answerable"] and main_r["right_none"] == main_r["none_total"]
        print(f"결과: {'기준 통과' if ok else '기준 미달'}(답이 있는 질문은 모두 {args.k}위 안, 없는 질문은 모두 모른다고)")
        return 0 if ok else 1
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
