"""AU-010 이메일 초안 생성·승인 워크플로 (MIT — docs/practice/LICENSE).

템플릿과 받는 사람 목록(CSV)으로 받는 사람마다 이메일 초안(.eml)을 만들고, 사람이 내용을 보고 승인한 초안만
내 PC 안의 시험 SMTP 서버(127.0.0.1)나 보낼 편지함 폴더로 '보낸다'. 실제 메일 서버로는 보내지 않는다. 표준 라이브러리만 쓴다.

    python maildraft.py draft 작업폴더 --author 이름 [--redo]        # 초안 만들기(template.txt·recipients.csv·policy.json)
    python maildraft.py review 작업폴더                              # 초안 파일과 상태 보기(승인 뒤 바뀐 초안 표시)
    python maildraft.py approve 작업폴더 --by 이름 (--all | 번호...) [--changed-ok]  # 지금 내용(해시)에 승인 기록
    python maildraft.py send 작업폴더 (--outbox | --smtp 127.0.0.1:포트) [--limit N]   # 승인된 초안만, 한 번만
    python maildraft.py resolve 작업폴더 번호 --by 이름 (--sent | --not-sent)   # 보냈는지 모르는 초안을 확인한 뒤 정리

종료 코드: 0 모두 끝남 · 1 건너뛴 초안·거절·확인 필요가 있음 · 2 입력 오류
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import smtplib
import sys
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from email import policy as email_policy
from email.headerregistry import Address
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate, make_msgid
from pathlib import Path
from string import Template

ADDR_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")  # 이 도구가 받는 주소 꼴(보수적으로 좁게)
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
STATE = "state.json"
LOCK = ".maildraft.lock"  # 이 작업 폴더를 바꾸는 실행은 한 번에 하나(검토 M-2)
# 이 도구가 만드는 초안의 머리글 - 이 밖의 머리글(Reply-To·Cc·Bcc 등)이 있으면 승인·보내기를 막음(검토 M-1)
DRAFT_HEADERS = ("from", "to", "subject", "message-id", "mime-version", "content-type", "content-transfer-encoding")
MAX_FIELD = 200
STATUS_KO = {"draft": "승인 전", "approved": "승인됨", "sending": "보내는 중(모름)", "sent": "보냄", "refused": "거절됨"}


class InputError(Exception):
    pass


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def is_local(host: str) -> bool:
    return host.strip("[]").lower() in LOOPBACK


def check_text(value: str, what: str) -> str:
    if any(ch in value for ch in "\r\n") or not value.isprintable():
        raise InputError(f"{what}: 줄바꿈이나 보이지 않는 글자가 있음 - 머리글에 다른 줄을 끼워 넣을 수 있어 받지 않음")
    if len(value) > MAX_FIELD:
        raise InputError(f"{what}: {MAX_FIELD}자를 넘음")
    return value


def check_address(addr: str, allowed: set[str], what: str) -> str:
    m = ADDR_RE.fullmatch(addr)
    if not m:
        raise InputError(f"{what}: 주소 꼴이 아님({addr!r}) - 주소 하나만, 이름@도메인 꼴로")
    if allowed and m.group(1).lower() not in allowed:
        raise InputError(f"{what}: 허용하지 않은 도메인({m.group(1)}) - policy.json의 allowed_domains에 없음")
    return addr


# ---------------------------------------------------------------- 파일 읽기

def load_policy(work: Path) -> dict:
    p = work / "policy.json"
    if not p.is_file():
        raise InputError("policy.json이 없음")
    try:
        pol = json.loads(p.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise InputError(f"policy.json을 읽지 못함: {e}") from None
    frm = pol.get("from")
    if not isinstance(frm, dict) or not isinstance(frm.get("address"), str):
        raise InputError("policy.json의 from은 {\"name\": …, \"address\": …} 꼴이어야 함")
    domains = pol.get("allowed_domains")
    if not isinstance(domains, list) or not domains or not all(isinstance(d, str) for d in domains):
        raise InputError("policy.json의 allowed_domains는 도메인 글자의 목록이어야 함(비우지 않음)")
    pol["allowed"] = {d.lower() for d in domains}
    check_address(frm["address"], set(), "policy.json from.address")
    check_text(str(frm.get("name", "")), "policy.json from.name")
    pol.setdefault("max_recipients", 50)
    pol.setdefault("second_approver", True)
    if not isinstance(pol["max_recipients"], int) or pol["max_recipients"] < 1:
        raise InputError("policy.json의 max_recipients는 1 이상의 정수")
    return pol


def load_template(work: Path) -> tuple[Template, Template]:
    p = work / "template.txt"
    if not p.is_file():
        raise InputError("template.txt가 없음")
    lines = p.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    if not lines[0].startswith("Subject: ") or len(lines) < 3 or lines[1] != "":
        raise InputError("template.txt는 첫 줄 'Subject: 제목', 둘째 줄 빈 줄, 그 아래 본문 꼴이어야 함")
    subj, body = Template(lines[0][len("Subject: "):]), Template("\n".join(lines[2:]).rstrip("\n") + "\n")
    for t, what in ((subj, "제목"), (body, "본문")):
        if not t.is_valid():
            raise InputError(f"template.txt {what}에 잘못된 $ 자리가 있음 - 글자 $는 $$로 적을 것")
    return subj, body


def load_recipients(work: Path, names: list[str], pol: dict) -> tuple[list[dict], list[str]]:
    p = work / "recipients.csv"
    if not p.is_file():
        raise InputError("recipients.csv가 없음")
    with open(p, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        rows = list(reader)
    for need in ["name", "email"] + names:
        if need not in cols:
            raise InputError(f"recipients.csv에 '{need}' 열이 없음(템플릿이 ${need}를 씀)" if need in names else f"recipients.csv에 '{need}' 열이 없음")
    if not rows:
        raise InputError("recipients.csv에 받는 사람이 없음")
    if len(rows) > pol["max_recipients"]:
        raise InputError(f"받는 사람 {len(rows)}명 - policy.json의 max_recipients({pol['max_recipients']})를 넘음")
    seen: dict[str, int] = {}
    for i, row in enumerate(rows, start=2):  # 1번째 줄은 열 이름
        if None in row or any(v is None for v in row.values()):
            raise InputError(f"recipients.csv {i}번째 줄: 칸 수가 열 이름과 다름")
        for k, v in row.items():
            row[k] = check_text(v.strip(), f"recipients.csv {i}번째 줄 {k}")
        for need in ["name", "email"] + names:
            if not row[need]:
                raise InputError(f"recipients.csv {i}번째 줄: '{need}'가 비어 있음")
        check_address(row["email"], pol["allowed"], f"recipients.csv {i}번째 줄 email")
        key = row["email"].lower()
        if key in seen:
            raise InputError(f"recipients.csv {i}번째 줄: {row['email']}가 {seen[key]}번째 줄과 겹침")
        seen[key] = i
    unused = [c for c in cols if c not in ["name", "email"] + names]
    return rows, unused


def load_state(work: Path) -> dict:
    p = work / STATE
    if not p.is_file():
        raise InputError(f"{STATE}가 없음 - 먼저 draft")
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(work: Path, state: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=work, prefix="state.", suffix=".tmp")  # 실행마다 다른 임시 이름(검토 M-2)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(state, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, work / STATE)  # 쓰다가 멈춰도 이전 상태 파일이 남게


@contextmanager
def work_lock(work: Path):
    """작업 폴더를 바꾸는 명령(draft·approve·send·resolve)은 한 번에 하나만. 잠금 파일을 '없을 때만 만들기'로 잡는다."""
    lock = work / LOCK
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise InputError(f"다른 실행이 이 작업 폴더를 쓰는 중({LOCK}) - 끝난 뒤 다시 할 것. 다른 실행이 없는데 남아 있다면"
                         " 비정상 종료로 남은 것이니 확인한 뒤 그 파일을 지울 것") from None
    try:
        os.write(fd, f"{os.getpid()} {now()}\n".encode("ascii", "replace"))
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def name_key(name: str) -> str:
    """사람 이름 비교용: NFKC·대소문자 없애기·빈칸과 구분 글자(하이픈·밑줄·점 등) 지우기(검토 L-1)."""
    s = unicodedata.normalize("NFKC", name).casefold()
    return "".join(ch for ch in s if not (ch.isspace() or unicodedata.category(ch) in ("Pd", "Pc", "Po")))


def load_draft(work: Path, d: dict) -> tuple[bytes, EmailMessage]:
    p = work / d["file"]
    if not p.is_file():
        raise InputError(f"{d['n']:03d}: 초안 파일이 없음({d['file']})")
    raw = p.read_bytes()
    return raw, BytesParser(policy=email_policy.SMTP).parsebytes(raw)


def draft_problems(msg: EmailMessage, d: dict, pol: dict) -> list[str]:
    """이 도구가 만든 꼴(허용 목록)과 다른 점. 하나라도 있으면 승인·보내기를 하지 않는다(검토 M-1)."""
    probs = []
    names = [k.lower() for k in msg.keys()]
    for k in sorted(set(names)):
        if k not in DRAFT_HEADERS:
            probs.append(f"허용하지 않은 머리글 {k}")
        elif names.count(k) > 1:
            probs.append(f"머리글 {k}가 {names.count(k)}번")
    if msg.is_multipart() or msg.get_content_type() != "text/plain":
        probs.append(f"본문이 text/plain 한 부분이 아님({msg.get_content_type()}) - 첨부·HTML은 다루지 않음")
    frm = [a for h in (msg.get_all("From") or []) for a in h.addresses]
    want = pol["from"]
    if len(frm) != 1 or frm[0].addr_spec.lower() != want["address"].lower() or frm[0].display_name != want.get("name", ""):
        probs.append(f"보내는 사람이 policy.json의 from과 다름({', '.join(str(a) for a in frm) or '없음'})")
    addrs = [a for h in (msg.get_all("To") or []) for a in h.addresses]
    if len(addrs) != 1 or addrs[0].addr_spec.lower() != d["to"].lower():
        probs.append(f"받는 사람이 초안을 만들 때({d['to']})와 다름({', '.join(a.addr_spec for a in addrs) or '없음'})")
    else:
        try:
            check_address(addrs[0].addr_spec, pol["allowed"], "To")
        except InputError as e:
            probs.append(str(e))
    if str(msg.get("Message-ID", "")) != d["message_id"]:
        probs.append("Message-ID가 만들 때와 다름")
    return probs


def read_draft(work: Path, d: dict, pol: dict) -> tuple[bytes, EmailMessage]:
    raw, msg = load_draft(work, d)
    probs = draft_problems(msg, d, pol)
    if probs:
        raise InputError(f"{d['n']:03d}: " + " · ".join(probs) + " - draft --redo로 다시 만들 것")
    return raw, msg


def shown(value: str) -> str:
    return "".join(ch if ch.isprintable() else "?" for ch in str(value))


def describe(msg: EmailMessage) -> list[str]:
    """승인 해시에 들어가는 것을 빠짐없이: 모든 머리글, 부분마다 종류·파일 이름·크기·해시, text/plain 한 부분이면 본문 전체."""
    lines = [f"      머리글 {k}: {shown(v)}" for k, v in msg.items()]
    if msg.is_multipart():
        for i, part in enumerate(msg.walk()):
            if part.is_multipart():
                continue
            data = part.get_payload(decode=True) or b""
            lines.append(f"      부분 {i}: {part.get_content_type()} · 파일 이름 {shown(part.get_filename() or '없음')}"
                         f" · {len(data)}바이트 · 해시 {hashlib.sha256(data).hexdigest()[:12]}")
    elif msg.get_content_maintype() == "text":
        lines += [f"      | {shown(line)}" for line in msg.get_content().splitlines()]
    else:
        lines.append(f"      본문: {msg.get_content_type()} · {len(msg.get_payload(decode=True) or b'')}바이트")
    return lines


# ---------------------------------------------------------------- 명령

def cmd_draft(work: Path, author: str, redo: bool) -> int:
    check_text(author, "--author")
    pol = load_policy(work)
    subj, body = load_template(work)
    names = sorted(set(subj.get_identifiers()) | set(body.get_identifiers()))
    rows, unused = load_recipients(work, names, pol)
    old = None
    if (work / STATE).exists():
        if not redo:
            raise InputError(f"이미 초안이 있음({STATE}) - 다시 만들려면 --redo(승인 기록은 모두 사라짐)")
        old = load_state(work)
        busy = [d for d in old["drafts"] if d["status"] in ("sending", "sent")]
        if busy:
            raise InputError(f"이미 보냈거나 보내는 중인 초안이 {len(busy)}개 있어 다시 만들지 않음 - 새 작업 폴더를 쓸 것")
    frm = pol["from"]
    domain = frm["address"].split("@", 1)[1]
    messages = []
    for i, row in enumerate(rows, start=1):
        msg = EmailMessage(policy=email_policy.SMTP)
        msg["From"] = Address(frm.get("name", ""), addr_spec=frm["address"])
        msg["To"] = Address(row["name"], addr_spec=row["email"])
        msg["Subject"] = subj.substitute(row)
        msg["Message-ID"] = make_msgid(domain=domain)  # 기본값은 이 PC 이름이라, 보내는 주소의 도메인을 씀
        msg.set_content(body.substitute(row))
        messages.append((i, row, msg))
    drafts = work / "drafts"
    if old:
        for d in old["drafts"]:
            (work / d["file"]).unlink(missing_ok=True)
    drafts.mkdir(exist_ok=True)
    state = {"version": 1, "author": author, "created": now(), "drafts": []}
    for i, row, msg in messages:
        f = drafts / f"{i:03d}.eml"
        f.write_bytes(msg.as_bytes())
        state["drafts"].append({"n": i, "file": f"drafts/{i:03d}.eml", "to": row["email"], "subject": str(msg["Subject"]),
                                "message_id": str(msg["Message-ID"]), "sha256": sha256_file(f), "status": "draft",
                                "approvals": [], "sent_at": None, "result": None})
    save_state(work, state)
    print(f"초안 {len(messages)}개: drafts/001.eml ~ drafts/{len(messages):03d}.eml · 만든 사람 {author} · 상태 '승인 전'")
    print(f"템플릿 자리: {', '.join('$' + n for n in names) or '없음'}" + (f" · 쓰지 않은 열: {', '.join(unused)}" if unused else ""))
    return 0


def last_hash(d: dict) -> str | None:
    return d["approvals"][-1]["sha256"] if d["approvals"] else None


def cmd_review(work: Path) -> int:
    pol, state = load_policy(work), load_state(work)
    need = 0
    for d in state["drafts"]:
        try:
            raw, msg = load_draft(work, d)
        except InputError as e:
            print(f"{d['n']:03d} [{STATUS_KO[d['status']]}] 확인 필요: {e}")
            need += 1
            continue
        cur = hashlib.sha256(raw).hexdigest()
        mark = [f"확인 필요: {p}" for p in draft_problems(msg, d, pol)]
        if mark:
            need += 1
        if d["status"] == "approved" and cur != last_hash(d):
            mark.append("승인 뒤 바뀜 - 다시 승인 필요")
            need += 1
        elif d["status"] == "draft" and cur != d["sha256"]:
            mark.append("만든 뒤 바뀜 - 바뀐 곳을 읽은 뒤 approve --changed-ok")
        if d["status"] == "sending":
            mark.append("보냈는지 모름 - 받는 쪽 기록을 확인한 뒤 resolve")
            need += 1
        who = ", ".join(a["by"] for a in d["approvals"])
        print(f"{d['n']:03d} [{STATUS_KO[d['status']]}{' · 승인 ' + who if who else ''}] 해시 {cur[:12]}" + (f" · {' · '.join(mark)}" if mark else ""))
        for line in describe(msg):  # 승인은 파일 전체(해시)에 묶이므로 머리글·부분·본문을 모두 보여 줌(검토 M-1)
            print(line)
    print(f"결과: 초안 {len(state['drafts'])}개 · 확인 필요 {need}개")
    return 1 if need else 0


def pick(state: dict, nums: list[int], all_: bool) -> list[dict]:
    if all_ == bool(nums):
        raise InputError("--all 이나 번호 중 하나만 줄 것")
    by_n = {d["n"]: d for d in state["drafts"]}
    bad = [n for n in nums if n not in by_n]
    if bad:
        raise InputError(f"없는 번호: {', '.join(map(str, bad))}")
    return list(by_n.values()) if all_ else [by_n[n] for n in nums]


def cmd_approve(work: Path, by: str, nums: list[int], all_: bool, changed_ok: bool = False) -> int:
    check_text(by, "--by")
    if not name_key(by):
        raise InputError("--by가 비어 있음")
    pol, state = load_policy(work), load_state(work)
    if pol["second_approver"] and name_key(by) == name_key(state["author"]):  # 빈칸·대소문자·하이픈만 다른 이름도 같은 사람
        raise InputError(f"초안을 만든 사람({state['author']})은 승인할 수 없음 - 다른 사람이 볼 것(policy.json second_approver)")
    skipped = 0
    for d in pick(state, nums, all_):
        if d["status"] in ("sending", "sent", "refused"):
            print(f"{d['n']:03d}: {STATUS_KO[d['status']]} - 승인하지 않음")
            skipped += 1
            continue
        raw, _ = read_draft(work, d, pol)
        cur = hashlib.sha256(raw).hexdigest()
        if cur != d["sha256"] and not changed_ok:
            raise InputError(f"{d['n']:03d}: 만든 뒤 바뀐 초안 - review로 바뀐 곳을 읽은 뒤 --changed-ok를 줄 것")
        d["approvals"].append({"by": by, "sha256": cur, "at": now()})
        d["status"] = "approved"
        print(f"승인: {d['n']:03d} (해시 {cur[:12]}) - {by}")
    save_state(work, state)
    return 1 if skipped else 0


def cmd_send(work: Path, outbox: bool, smtp_addr: str | None, limit: int | None) -> int:
    pol, state = load_policy(work), load_state(work)  # 잠금 안에서 읽음 - 동시에 돌린 다른 send와 겹치지 않음
    if outbox == bool(smtp_addr):
        raise InputError("--outbox 나 --smtp 중 하나만 줄 것")
    if limit is not None and limit < 1:
        raise InputError("--limit은 1 이상")
    host = port = None
    if smtp_addr:
        host, _, p = smtp_addr.rpartition(":")
        if not host or not p.isdigit():
            raise InputError("--smtp는 호스트:포트 꼴(예: 127.0.0.1:8025)")
        if not is_local(host):
            raise InputError(f"--smtp {host}: 이 실습 도구는 내 PC 안의 시험 서버(127.0.0.1·localhost)로만 보냄")
        port = int(p)
    count = {"보냄": 0, "거절": 0, "모름": 0, "이미 보냄": 0, "승인 안 됨": 0, "승인 뒤 바뀜": 0, "한도로 남김": 0}
    todo = []
    for d in state["drafts"]:
        if d["status"] == "sent":
            count["이미 보냄"] += 1
        elif d["status"] == "sending":
            count["모름"] += 1
            print(f"{d['n']:03d}: 보냈는지 모름 - 다시 보내지 않음(받는 쪽 기록을 확인한 뒤 resolve)")
        elif d["status"] == "refused":
            count["거절"] += 1
        elif d["status"] == "draft":
            count["승인 안 됨"] += 1
            print(f"{d['n']:03d}: 승인 안 됨 - 건너뜀")
        else:
            try:
                raw, msg = load_draft(work, d)
            except InputError as e:
                count["확인 필요"] = count.get("확인 필요", 0) + 1
                print(f"확인 필요 - 보내지 않음: {e}")
                continue
            if hashlib.sha256(raw).hexdigest() != last_hash(d):  # 보낼 바이트 그대로를 승인 해시와 비교
                d["status"] = "draft"
                count["승인 뒤 바뀜"] += 1
                print(f"{d['n']:03d}: 승인 뒤 내용이 바뀜 - 보내지 않고 '승인 전'으로 되돌림(review 후 다시 승인)")
                continue
            probs = draft_problems(msg, d, pol)
            if probs:
                count["확인 필요"] = count.get("확인 필요", 0) + 1
                print(f"{d['n']:03d}: 확인 필요 - 보내지 않음: {' · '.join(probs)}")
                continue
            if limit is not None and len(todo) >= limit:
                count["한도로 남김"] += 1
                continue
            todo.append((d, msg))
    save_state(work, state)
    conn = None
    if todo and smtp_addr:
        try:
            conn = smtplib.SMTP(host, port, timeout=10)
        except OSError as e:
            print(f"시험 서버에 연결하지 못함({host}:{port}): {e.__class__.__name__} - 아무것도 보내지 않음")
            todo = []
            count["연결 못 함"] = 1
    try:
        for d, msg in todo:  # 확인한 그 바이트로 만든 메시지를 보냄(다시 읽지 않음)
            del msg["Date"]
            msg["Date"] = formatdate(localtime=True)  # RFC 5322: 보내려고 내놓은 때 - 초안이 아니라 보낼 때 붙임
            d["status"] = "sending"
            save_state(work, state)  # 보내기 전에 '보내는 중'을 남겨, 중간에 끊겨도 다시 보내지 않게
            try:
                if conn is None:
                    out = work / "outbox"
                    out.mkdir(exist_ok=True)
                    with open(out / f"{d['n']:03d}.eml", "xb") as f:
                        f.write(msg.as_bytes())
                    result = "보낼 편지함에 씀"
                else:
                    refused = conn.send_message(msg)
                    if refused:  # 받는 사람 일부만 거절(이 도구는 한 명이라 생기지 않지만 문서의 규칙대로 확인)
                        raise smtplib.SMTPRecipientsRefused(refused)
                    result = "250 받음"
            except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError) as e:
                d["status"], d["result"] = "refused", f"{e.__class__.__name__}: {e}"
                count["거절"] += 1
                print(f"{d['n']:03d}: 서버가 거절함 - {d['to']} ({e.__class__.__name__})")
            except (smtplib.SMTPServerDisconnected, OSError) as e:
                d["result"] = f"{e.__class__.__name__}: 응답을 받지 못함"
                count["모름"] += 1
                print(f"{d['n']:03d}: 보내는 중 연결이 끊김 - 보냈는지 모름('보내는 중'으로 남김)")
                save_state(work, state)
                conn = None
                break
            else:
                d["status"], d["sent_at"], d["result"] = "sent", now(), result
                count["보냄"] += 1
                print(f"{d['n']:03d}: 보냄 - {d['to']} ({result})")
            save_state(work, state)
    finally:
        if conn is not None:
            try:
                conn.quit()
            except (smtplib.SMTPException, OSError):
                pass
    print("결과: " + " · ".join(f"{k} {v}" for k, v in count.items() if v or k in ("보냄", "거절", "모름")))
    done = all(d["status"] == "sent" for d in state["drafts"])
    return 0 if done else 1


def cmd_resolve(work: Path, n: int, by: str, sent: bool) -> int:
    check_text(by, "--by")
    state = load_state(work)
    (d,) = pick(state, [n], False)
    if d["status"] != "sending":
        raise InputError(f"{n:03d}: '{STATUS_KO[d['status']]}' - resolve는 '보내는 중(모름)'인 초안만")
    if sent:
        d["status"], d["sent_at"], d["result"] = "sent", now(), f"받는 쪽에서 도착을 확인함 - {by}"
    else:
        d["status"], d["result"] = "approved", f"도착하지 않았음을 확인함 - {by}, 다음 send에서 보냄"
    save_state(work, state)
    print(f"{n:03d}: {STATUS_KO[d['status']]} ({d['result']})")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="maildraft.py", description="이메일 초안 생성·승인 워크플로(실습용)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("draft")
    a.add_argument("work")
    a.add_argument("--author", required=True)
    a.add_argument("--redo", action="store_true")
    a = sub.add_parser("review")
    a.add_argument("work")
    a = sub.add_parser("approve")
    a.add_argument("work")
    a.add_argument("nums", nargs="*", type=int)
    a.add_argument("--by", required=True)
    a.add_argument("--all", action="store_true")
    a.add_argument("--changed-ok", action="store_true")
    a = sub.add_parser("send")
    a.add_argument("work")
    a.add_argument("--outbox", action="store_true")
    a.add_argument("--smtp")
    a.add_argument("--limit", type=int)
    a = sub.add_parser("resolve")
    a.add_argument("work")
    a.add_argument("n", type=int)
    a.add_argument("--by", required=True)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--sent", action="store_true")
    g.add_argument("--not-sent", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    work = Path(args.work)
    try:
        if not work.is_dir():
            raise InputError(f"작업 폴더가 없음: {work}")
        if args.cmd == "review":
            return cmd_review(work)  # 읽기만 해서 잠그지 않음
        with work_lock(work):
            if args.cmd == "draft":
                return cmd_draft(work, args.author, args.redo)
            if args.cmd == "approve":
                return cmd_approve(work, args.by, args.nums, args.all, args.changed_ok)
            if args.cmd == "send":
                return cmd_send(work, args.outbox, args.smtp, args.limit)
            return cmd_resolve(work, args.n, args.by, args.sent)
    except InputError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
