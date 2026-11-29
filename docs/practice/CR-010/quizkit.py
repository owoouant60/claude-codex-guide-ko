"""CR-010 퀴즈와 학습 체크리스트 (MIT — docs/practice/LICENSE).

마크다운으로 적은 퀴즈를 점검·채점하고, SuperMemo SM-2 방식(Wozniak, 1990)으로 다음 복습 날짜를 정하며,
학습 체크리스트의 진행률을 퀴즈 기록과 함께 보여 준다. Python 표준 라이브러리만 쓴다.

    python quizkit.py check 퀴즈.md [--checklist 체크리스트.md]
    python quizkit.py due 퀴즈.md --state 기록.json --today 2026-11-29 [--new 5]
    python quizkit.py review 퀴즈.md --state 기록.json --today 2026-11-29 --answers "q-id=답; q-id2=1,3"
    python quizkit.py progress 체크리스트.md --deck 퀴즈.md --state 기록.json

종료 코드: 0 문제없음 · 1 경고 있음(점검) · 2 입력·형식 오류
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

ID = r"[a-z0-9]+(?:-[a-z0-9]+)*"
HEAD = re.compile(rf"^##\s+\[({ID})\]\s+(.+)$")
CHOICE = re.compile(r"^-\s+\[([ xX])\]\s+(.+)$")
CHECK = re.compile(rf"^-\s+\[([ xX])\]\s+\[({ID})\]\s+(.+)$")
QUIZ_REF = re.compile(rf"퀴즈:\s*({ID}(?:\s*,\s*{ID})*)")
EF_START, EF_MIN = 2.5, 1.3  # SM-2: 처음 E-Factor 2.5, 1.3 아래로 내려가지 않음


class InputError(Exception):
    pass


@dataclass
class Question:
    id: str
    prompt: str
    line: int
    choices: list = field(default_factory=list)  # [(보기, 정답 여부)]
    answers: list = field(default_factory=list)  # 단답 정답(여러 꼴)
    explanation: str = ""
    tags: list = field(default_factory=list)

    @property
    def kind(self) -> str:
        if self.answers:
            return "단답"
        return "여럿 고르기" if sum(c for _, c in self.choices) > 1 else "하나 고르기"

    def digest(self) -> str:
        raw = json.dumps([self.prompt, self.choices, self.answers], ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------- 읽기·점검

def parse_deck(text: str) -> list[Question]:
    qs: list[Question] = []
    seen: dict[str, int] = {}
    for n, raw in enumerate(text.replace("\r\n", "\n").lstrip("﻿").split("\n"), 1):
        line = raw.strip()
        if raw.startswith("## "):
            m = HEAD.match(raw.strip())
            if not m:
                raise InputError(f"{n}번째 줄: 문제 제목은 '## [id] 질문' 꼴(id는 소문자·숫자·하이픈)")
            qid = m.group(1)
            if qid in seen:
                raise InputError(f"{n}번째 줄: id '{qid}'가 {seen[qid]}번째 줄에도 있음")
            seen[qid] = n
            qs.append(Question(qid, m.group(2).strip(), n))
            continue
        if not qs or not line:
            continue
        q = qs[-1]
        if m := CHOICE.match(line):
            q.choices.append((m.group(2).strip(), m.group(1) in "xX"))
        elif line.startswith("정답:"):
            q.answers += [a.strip() for a in line[3:].split("|") if a.strip()]
        elif line.startswith("해설:"):
            q.explanation = line[3:].strip()
        elif line.startswith("태그:"):
            q.tags = [t.strip() for t in line[3:].split(",") if t.strip()]
    if not qs:
        raise InputError("문제가 하나도 없음('## [id] 질문' 꼴의 제목이 필요)")
    return qs


def check_deck(qs: list[Question]) -> list[tuple[str, str, str]]:
    """[(수준, id, 내용)]"""
    out = []
    for q in qs:
        if q.choices and q.answers:
            out.append(("경고", q.id, "보기와 '정답:'이 함께 있음 - 한 가지 꼴만"))
        elif not q.choices and not q.answers:
            out.append(("경고", q.id, "보기도 '정답:'도 없음"))
        if q.choices:
            if len(q.choices) < 2:
                out.append(("경고", q.id, "보기가 하나뿐"))
            if not any(c for _, c in q.choices):
                out.append(("경고", q.id, "[x] 정답 보기가 없음"))
            texts = [normalize(t) for t, _ in q.choices]
            if len(set(texts)) != len(texts):
                out.append(("경고", q.id, "같은 보기가 두 번 있음"))
        if not q.explanation:
            out.append(("참고", q.id, "해설이 없음 - 틀렸을 때 무엇을 다시 볼지 알려 주면 좋음"))
    return out


def parse_checklist(text: str) -> list[dict]:
    items, section = [], ""
    for n, raw in enumerate(text.replace("\r\n", "\n").lstrip("﻿").split("\n"), 1):
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.startswith("- ["):
            m = CHECK.match(line)
            if not m:
                raise InputError(f"{n}번째 줄: 항목은 '- [ ] [id] 내용' 꼴")
            refs = QUIZ_REF.search(m.group(3))
            items.append({"id": m.group(2), "done": m.group(1) in "xX", "section": section, "text": m.group(3).strip(),
                          "quiz": [r.strip() for r in refs.group(1).split(",")] if refs else []})
    ids = [i["id"] for i in items]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise InputError(f"체크리스트 id가 겹침: {', '.join(dup)}")
    return items


# ---------------------------------------------------------------- 채점

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().casefold()


def grade(q: Question, answer: str) -> tuple[int, str]:
    """(SM-2 점수 0~5, 설명). 이 도구의 자동 채점: 정답 4, 오답 1, 빈 답 0(5는 사용자가 직접 줄 수 있음)."""
    a = answer.strip()
    if not a:
        return 0, "답하지 않음"
    if q.answers:
        ok = normalize(a) in {normalize(x) for x in q.answers}
    else:
        try:
            picked = {int(x) for x in re.split(r"[,\s]+", a) if x}
        except ValueError:
            return 1, f"보기 번호가 아님: {a}"
        right = {i for i, (_, c) in enumerate(q.choices, 1) if c}
        ok = picked == right
    return (4, "정답") if ok else (1, "오답")


# ---------------------------------------------------------------- SM-2

def new_ef(ef: float, q: int) -> float:
    """SM-2 5단계: EF':=EF+(0.1-(5-q)*(0.08+(5-q)*0.02)), 1.3보다 작으면 1.3."""
    ef = ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    return max(EF_MIN, round(ef, 4))


def schedule(card: dict, q: int, today: date) -> dict:
    """첫 답(그날의 복습)으로 다음 날짜를 정한다. 3 미만이면 처음부터(EF는 그대로), 아니면 EF를 바꾸고 n을 늘림."""
    if not 0 <= q <= 5:
        raise InputError(f"점수는 0~5: {q}")
    ef, n, interval = card.get("ef", EF_START), card.get("n", 0), card.get("interval", 0)
    if q < 3:  # SM-2 6단계: 처음부터 다시, E-Factor는 바꾸지 않음
        n, interval = 1, 1
    else:
        ef = new_ef(ef, q)
        n += 1
        if n == 1:
            interval = 1
        elif n == 2:
            interval = 6
        else:
            interval = math.ceil(Fraction(interval) * Fraction(str(ef)))  # 3단계: 분수면 올림(바뀐 EF로, 정확한 분수로 곱함)
    return {**card, "ef": ef, "n": n, "interval": interval, "due": (today + timedelta(days=interval)).isoformat(),
            "last": today.isoformat(), "history": card.get("history", []) + [[today.isoformat(), q]]}


# ---------------------------------------------------------------- 기록 파일

def load_state(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "cards": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise InputError(f"기록 파일을 읽지 못함({e.__class__.__name__}) - 덮어쓰지 않고 멈춤") from None
    if not isinstance(data, dict) or not isinstance(data.get("cards"), dict):
        raise InputError("기록 파일 꼴이 아님(cards 없음) - 덮어쓰지 않고 멈춤")
    return data


def save_state(path: Path, state: dict) -> None:
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # 다 쓴 뒤에 바꿔 끼움(중간에 멈춰도 옛 기록이 남음)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def due_list(qs: list[Question], state: dict, today: date, new_limit: int) -> tuple[list[str], list[str]]:
    cards = state["cards"]
    overdue = sorted((c["due"], qid) for qid, c in cards.items() if qid in {q.id for q in qs} and c.get("due", "") <= today.isoformat())
    new = [q.id for q in qs if q.id not in cards][:new_limit]
    return [qid for _, qid in overdue], new


def review(qs: list[Question], state: dict, today: date, answers: dict[str, list[str]]) -> list[str]:
    """answers: id → 그날 낸 답들(첫 답이 일정을 정하고, 4 미만이면 같은 날 4 이상이 될 때까지 다시 — 7단계)."""
    by_id = {q.id: q for q in qs}
    lines = []
    for qid, tries in answers.items():
        if qid not in by_id:
            raise InputError(f"퀴즈에 없는 id: {qid}")
        q = by_id[qid]
        card = dict(state["cards"].get(qid, {}))
        note = ""
        if card.get("digest") and card["digest"] != q.digest():
            card["n"], card["interval"] = 0, 0  # 문제가 바뀌면 처음부터(EF는 남김) — 이 도구의 선택
            note = " · 문제가 바뀌어 처음부터"
        if card.get("last") and today.isoformat() < card["last"]:
            raise InputError(f"--today({today})가 {qid}의 마지막 복습({card['last']})보다 이름 - 날짜를 확인")
        if card.get("last") == today.isoformat():
            lines.append(f"{qid}: 오늘 이미 복습함 - 일정은 그대로")
            continue
        score, why = grade(q, tries[0])
        card = schedule(card, score, today)
        card["digest"] = q.digest()
        state["cards"][qid] = card
        drill = [score]
        for again in tries[1:]:
            if drill[-1] >= 4:
                break
            drill.append(grade(q, again)[0])  # 같은 날 다시 풀기는 일정을 바꾸지 않음
        left = "" if drill[-1] >= 4 else " · 오늘 다시 풀 것(4점 미만)"
        redo = f" · 같은 날 다시 {len(drill) - 1}번(점수 {drill[1:]})" if len(drill) > 1 else ""
        lines.append(f"{qid}: {why}({score}점) → 다음 {card['due']}(간격 {card['interval']}일, EF {card['ef']}, n {card['n']}){redo}{left}{note}")
    return lines


def progress(items: list[dict], qs: list[Question], state: dict) -> tuple[list[str], list[str]]:
    known = {q.id for q in qs}
    out, problems = [], []
    sections: dict[str, list] = {}
    for it in items:
        sections.setdefault(it["section"] or "(구역 없음)", []).append(it)
        for r in it["quiz"]:
            if r not in known:
                problems.append(f"{it['id']}: 퀴즈에 없는 id '{r}'")
    for sec, its in sections.items():
        done = sum(i["done"] for i in its)
        out.append(f"{sec}: {done}/{len(its)} 완료({round(100 * done / len(its))}%)")
        for i in its:
            if i["quiz"]:
                learned = [r for r in i["quiz"] if state["cards"].get(r, {}).get("n", 0) >= 2]
                mark = "완료" if i["done"] else "미완료"
                hint = " · 모두 통과 - 완료로 표시해도 됨" if not i["done"] and len(learned) == len(i["quiz"]) else ""
                out.append(f"  {i['id']} ({mark}): 연결 문제 {len(learned)}/{len(i['quiz'])} 두 번째 복습 통과(n≥2){hint}")
    return out, problems


# ---------------------------------------------------------------- 명령

def parse_answers(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for part in text.split(";"):
        if not part.strip():
            continue
        if "=" not in part:
            raise InputError(f"답은 'id=답' 꼴: {part.strip()[:20]}")
        k, v = part.split("=", 1)
        out.setdefault(k.strip(), []).append(v.strip())
    return out


def read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InputError(f"파일이 없음: {path}") from None
    except UnicodeDecodeError:
        raise InputError(f"UTF-8로 읽지 못함: {path}") from None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="quizkit.py", description="퀴즈·복습 일정·체크리스트")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("deck")
    c.add_argument("--checklist")
    for name in ("due", "review"):
        p = sub.add_parser(name)
        p.add_argument("deck")
        p.add_argument("--state", required=True)
        p.add_argument("--today", required=True)
        if name == "due":
            p.add_argument("--new", type=int, default=5)
        else:
            p.add_argument("--answers", required=True)
    g = sub.add_parser("progress")
    g.add_argument("checklist")
    g.add_argument("--deck", required=True)
    g.add_argument("--state", required=True)
    j = sub.add_parser("sm2")
    j.add_argument("grades", help="점수를 쉼표로(예: 5,5,4,2,4)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "sm2":  # 점수 열(하루씩이 아니라 '복습할 때마다')로 일정이 어떻게 바뀌는지
            card, day = {}, date(2026, 1, 1)
            for raw in args.grades.split(","):
                try:
                    grade_ = int(raw)
                except ValueError:
                    raise InputError(f"점수는 0~5의 정수: {raw!r}") from None
                card = schedule(card, grade_, day)
                print(f"점수 {raw}: EF {card['ef']} · n {card['n']} · 간격 {card['interval']}일")
                day = date.fromisoformat(card["due"])
            return 0
        if args.cmd == "check":
            qs = parse_deck(read(args.deck))
            found = check_deck(qs)
            kinds = {}
            for q in qs:
                kinds[q.kind] = kinds.get(q.kind, 0) + 1
            print(f"문제 {len(qs)}개: " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
            for lv, qid, msg in found:
                print(f"  {lv} {qid}: {msg}")
            if args.checklist:
                _, problems = progress(parse_checklist(read(args.checklist)), qs, {"cards": {}})
                for p in problems:
                    print(f"  경고 체크리스트 {p}")
                found += [("경고", "", p) for p in problems]
            warn = sum(1 for lv, *_ in found if lv == "경고")
            print(f"결과: 경고 {warn} · 참고 {len(found) - warn} · 종료 코드 {1 if warn else 0}")
            return 1 if warn else 0
        if args.cmd in ("due", "review"):
            try:
                today = date.fromisoformat(args.today)
            except ValueError:
                raise InputError(f"--today는 YYYY-MM-DD: {args.today}") from None
            qs = parse_deck(read(args.deck))
            state_path = Path(args.state)
            state = load_state(state_path)
            if args.cmd == "due":
                if args.new < 0:
                    raise InputError("--new는 0 이상")
                overdue, new = due_list(qs, state, today, args.new)
                print(f"{today}: 복습할 문제 {len(overdue)}개({', '.join(overdue) or '-'}) · 새 문제 {len(new)}개({', '.join(new) or '-'})")
                gone = sorted(set(state["cards"]) - {q.id for q in qs})
                if gone:
                    print(f"참고: 퀴즈에서 빠진 문제의 기록 {len(gone)}개는 남겨 둠({', '.join(gone)})")
                return 0
            lines = review(qs, state, today, parse_answers(args.answers))
            save_state(state_path, state)
            for ln in lines:
                print(ln)
            print(f"기록 저장: {state_path.name} (문제 {len(state['cards'])}개)")
            return 0
        if args.cmd == "progress":
            qs = parse_deck(read(args.deck))
            lines, problems = progress(parse_checklist(read(args.checklist)), qs, load_state(Path(args.state)))
            for ln in lines:
                print(ln)
            for p in problems:
                print(f"경고 {p}")
            return 1 if problems else 0
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"입력 오류: {e.strerror or e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
