r"""허락된 범위의 웹페이지를 예의 있게 수집하는 도구 (가이드 AU-007 실습 자료, MIT — docs/practice/LICENSE).

robots.txt(RFC 9309)를 먼저 확인하고, 요청 간격을 지키고, 429·503 응답의 Retry-After를 따르고,
ETag(If-None-Match)로 바뀌지 않은 페이지는 304로 건너뛴다. 같은 사이트(scheme·host·port)의
시작 경로 아래만 따라가고, 리다이렉트도 robots.txt를 확인한 뒤에만 따라간다.

    python collect.py <시작 URL> --user-agent "notice-collector/1.0" [--from 관리자@example.com]
        [--delay 1.0] [--max-pages 50] [--state state.json] [--out notices.csv]
    python collect.py <시작 URL> --user-agent ... --robots-only [--check URL ...]

종료 코드: 0 완료, 1 재시도 한도까지 받지 못한 페이지가 있음, 2 입력 오류,
3 수집하지 않음(robots.txt가 시작 URL을 막음 · robots.txt를 확인할 수 없음 · 이 Python의 robotparser 자기 점검 실패).

robots.txt는 접근 권한이 아니다(RFC 9309 §1). 사이트 이용 약관·저작권·개인정보 규정은 따로 확인한다.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import email.utils
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import deque
from html.parser import HTMLParser
from pathlib import Path

MAX_ROBOTS = 500 * 1024  # RFC 9309 §2.5: 파싱 한도는 500 KiB 이상이어야 한다 → 딱 500 KiB까지 읽는다
MAX_PAGE = 2 * 1024 * 1024
TOKEN = re.compile(r"[A-Za-z_-]+")  # RFC 9309 §2.2.1: 제품 토큰은 영문자·밑줄·하이픈
REDIRECTS = (301, 302, 303, 307, 308)
STAT_KEYS = ("새로 받음", "변경 없음", "리다이렉트", "없음", "robots 금지", "범위 밖", "실패")

# 이 Python의 urllib.robotparser가 RFC 9309 규칙대로 판정하는지 시작할 때마다 확인한다(판마다 다를 수 있음).
SELF_TEST = """\
User-agent: SelfTestBot
Allow: /a/b/
Disallow: /a/
Disallow: /x/y
Allow: /x/
Allow: /tie
Disallow: /tie
Disallow: /*.pdf$
Disallow: /*?sort=

User-agent: blockall
Disallow: /
"""
SELF_TEST_PARTIAL = """\
User-agent: collector
Allow: /

User-agent: *
Disallow: /
"""
SELF_EXPECT = [  # (robots.txt, 제품 토큰, 경로, 허용?, 근거)
    (SELF_TEST, "selftestbot", "/a/b/c", True, "더 긴(구체적인) Allow가 이김 §2.2.2"),
    (SELF_TEST, "selftestbot", "/a/c", False, "Disallow: /a/"),
    (SELF_TEST, "SELFTESTBOT", "/x/y/z", False, "더 긴 Disallow가 이김, 그룹 이름은 대소문자 무시 §2.2.1"),
    (SELF_TEST, "selftestbot", "/x/z", True, "Allow: /x/"),
    (SELF_TEST, "selftestbot", "/tie", True, "길이가 같으면 Allow §2.2.2"),
    (SELF_TEST, "selftestbot", "/f.pdf", False, "$ = 패턴 끝 §2.2.3"),
    (SELF_TEST, "selftestbot", "/f.pdf?v=1", True, "$ 뒤에 더 있으면 일치 안 함"),
    (SELF_TEST, "selftestbot", "/list?sort=date", False, "* = 0개 이상의 아무 문자 §2.2.3"),
    (SELF_TEST, "blockall", "/robots.txt", True, "/robots.txt는 늘 허용 §2.2.2"),
    (SELF_TEST, "otherbot", "/a/c", True, "맞는 그룹도 * 그룹도 없으면 규칙 없음 §2.2.1"),
    (SELF_TEST_PARTIAL, "notice-collector", "/x", False, "이름 일부만 겹치는 그룹(collector)은 맞는 그룹이 아님 → * 그룹 §2.2.1"),
    (SELF_TEST_PARTIAL, "collector", "/x", True, "이름이 같은 그룹"),
]


def select_group_lines(lines: list[str], token: str) -> list[str]:
    """제품 토큰과 이름이 (대소문자 무시로) 같은 그룹만 남기고, 다른 그룹의 이름은 맞을 수 없는 이름으로 바꾼다.

    이 PC의 Python 3.14.7 urllib.robotparser는 이름이 정확히 같은 그룹이 없으면 이름의 일부가 겹치는 그룹
    (예: notice-collector에 대한 collector)을 * 그룹보다 먼저 쓴다(소스의 _find_entry). RFC 9309 §2.2.1에는
    부분 일치 규칙이 없으므로, parse()에 넘기기 전에 도구가 그룹을 직접 고른다. 그룹 이름에 '/판'이 붙어
    있으면 '/' 앞만 비교한다.
    """
    other = token.lower() + "-other-group"  # 제품 토큰보다 길어서 부분 문자열로도 맞을 수 없다
    out = []
    for line in lines:
        key, sep, value = line.partition(":")
        if sep and key.strip().lower() == "user-agent":
            name = value.split("#", 1)[0].strip()
            if name != "*" and name.split("/")[0].strip().lower() != token.lower():
                line = f"User-agent: {other}"
        out.append(line)
    return out


def robots_selfcheck() -> list[str]:
    bad = []
    for text, token, path, want, why in SELF_EXPECT:
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(select_group_lines(text.splitlines(), token))
        if rp.can_fetch(token, "http://selftest.invalid" + path) != want:
            bad.append(f"{token} {path}: 기대 {'허용' if want else '금지'} ({why})")
    return bad


def parse_retry_after(value: str | None, now: dt.datetime | None = None) -> float | None:
    """Retry-After 값(초 또는 HTTP 날짜)을 기다릴 초로 바꾼다. 읽을 수 없으면 None."""
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(int(value))
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if when.tzinfo is None:  # 시간대가 -0000이면 시간대 없는 값이 나온다 → UTC로 본다
        when = when.replace(tzinfo=dt.timezone.utc)
    return max(0.0, (when - (now or dt.datetime.now(dt.timezone.utc))).total_seconds())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """3xx를 자동으로 따라가지 않고 응답으로 돌려받는다(대상 URL의 robots.txt 판정을 먼저 하려고)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()  # convert_charrefs=True(기본): &amp; 같은 문자 참조를 바꿔 준다
        self.links: list[str] = []
        self.title = ""
        self.date: str | None = None
        self._in_h1 = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "h1":
            self._in_h1 = True
        elif tag == "time" and a.get("datetime") and self.date is None:
            self.date = a["datetime"]

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_h1 = False

    def handle_data(self, data):
        if self._in_h1:
            self.title += data


class Collector:
    def __init__(self, start: str, user_agent: str, sender: str | None = None, delay: float = 1.0,
                 max_pages: int = 50, retries: int = 2, max_retry_wait: float = 30.0, timeout: float = 10.0,
                 sleep=time.sleep, clock=time.monotonic, log=print) -> None:
        parts = urllib.parse.urlsplit(start)
        self.start = urllib.parse.urldefrag(start)[0]
        self.origin = f"{parts.scheme}://{parts.netloc}"
        self.origin_key = (parts.scheme, parts.netloc.lower())
        self.prefix = parts.path[: parts.path.rfind("/") + 1] or "/"
        self.ua, self.token, self.sender = user_agent, user_agent.split("/")[0], sender
        self.delay, self.max_pages, self.retries = delay, max_pages, retries
        self.max_retry_wait, self.timeout = max_retry_wait, timeout
        self.sleep, self.clock, self.log = sleep, clock, log
        self.opener = urllib.request.build_opener(NoRedirect)
        self.rp = urllib.robotparser.RobotFileParser()
        self.robots_mode = "unread"
        self.last: float | None = None
        self.requests = 0

    # --- HTTP ---------------------------------------------------------------------------------
    def wait_turn(self) -> None:
        if self.last is not None:
            remaining = self.delay - (self.clock() - self.last)
            if remaining > 0:
                self.sleep(remaining)

    def get(self, url: str, extra: dict | None = None, limit: int = MAX_PAGE):
        self.wait_turn()
        headers = {"User-Agent": self.ua, **({"From": self.sender} if self.sender else {}), **(extra or {})}
        try:
            try:
                with self.opener.open(urllib.request.Request(url, headers=headers), timeout=self.timeout) as r:
                    return r.status, r.headers, r.read(limit + 1)
            except urllib.error.HTTPError as e:  # 2xx가 아닌 응답(304·3xx·4xx·5xx)
                with e:
                    try:
                        body = e.read(limit + 1)
                    except (AttributeError, OSError, ValueError):
                        body = b""
                return e.code, e.headers, body
        finally:  # 응답을 다 받은 시각부터 간격을 잰다
            self.last = self.clock()
            self.requests += 1

    # --- robots.txt ---------------------------------------------------------------------------
    def load_robots(self) -> str:
        """robots.txt를 읽고 'ok' · 'allow-all' · 'deny-all' · 'undefined:<사유>' 중 하나를 돌려준다."""
        url = self.origin + "/robots.txt"
        for _ in range(6):  # RFC 9309 §2.3.1.2: 리다이렉트를 적어도 5번 연속 따라간다
            try:
                code, headers, body = self.get(url, limit=MAX_ROBOTS)
            except (urllib.error.URLError, OSError) as e:  # 연결 거부·시간 초과 등
                self.robots_mode = f"undefined:{type(e).__name__}"
                return self.robots_mode
            if code in REDIRECTS and headers.get("Location"):
                url = urllib.parse.urljoin(url, headers["Location"])
                continue
            break
        else:
            self.robots_mode = "undefined:리다이렉트 5회 초과"
            return self.robots_mode
        if 200 <= code < 300:
            text = body[:MAX_ROBOTS].decode("utf-8", "replace")
            if len(body) > MAX_ROBOTS:  # 한도에서 잘린 마지막 줄은 버린다
                text = text.rsplit("\n", 1)[0]
            self.rp.parse(select_group_lines(text.splitlines(), self.token))
            self.robots_mode = "ok"
        elif code in (401, 403):  # RFC는 4xx 전체를 '사용할 수 없음'(접근 가능)으로 보지만, 보수적으로 전부 금지
            self.robots_mode = "deny-all"
        elif 400 <= code < 500:  # RFC 9309 §2.3.1.3: 사용할 수 없음 → 아무 자원이나 접근 가능
            self.robots_mode = "allow-all"
        else:  # RFC 9309 §2.3.1.4: 서버 오류 → 전부 금지로 본다
            self.robots_mode = f"undefined:HTTP {code}"
        return self.robots_mode

    def allowed(self, url: str) -> bool:
        if self.robots_mode == "allow-all":
            return True
        if self.robots_mode != "ok":
            return False
        return self.rp.can_fetch(self.token, url)

    def robots_delay(self) -> tuple[float, int | None, float | None]:
        """(실제 요청 간격, Crawl-delay, Request-rate 초/회) — 둘 다 RFC 9309에는 없는 확장 필드."""
        cd = self.rp.crawl_delay(self.token) if self.robots_mode == "ok" else None
        rr = self.rp.request_rate(self.token) if self.robots_mode == "ok" else None
        per = rr.seconds / rr.requests if rr and rr.requests else None
        return max(self.delay, cd or 0, per or 0), cd, per

    # --- 수집 ---------------------------------------------------------------------------------
    def show(self, url: str) -> str:
        p = urllib.parse.urlsplit(url)
        same = (p.scheme, p.netloc.lower()) == self.origin_key
        return (p.path + (f"?{p.query}" if p.query else "")) if same else url

    def classify(self, url: str) -> str:
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or (p.scheme, p.netloc.lower()) != self.origin_key \
                or not p.path.startswith(self.prefix):
            return "범위 밖"
        return "ok" if self.allowed(url) else "robots 금지"

    def fetch(self, url: str, cached: dict | None):
        extra = {"If-None-Match": cached["etag"]} if cached and cached.get("etag") else {}
        for attempt in range(self.retries + 1):
            code, headers, body = self.get(url, extra)
            if code in (429, 503) and attempt < self.retries:
                wait = parse_retry_after(headers.get("Retry-After"))
                why = f"Retry-After {headers.get('Retry-After')}"
                if wait is None:
                    wait, why = self.delay * 2 ** (attempt + 1), "Retry-After 없음 → 지수 백오프"
                if wait > self.max_retry_wait:
                    self.log(f"  {code} {self.show(url)}: {why} → {wait:g}초는 한도 {self.max_retry_wait:g}초 초과, 포기")
                    return code, headers, body
                self.log(f"  {code} {self.show(url)}: {why} → {wait:g}초 뒤 다시 시도 ({attempt + 1}/{self.retries})")
                self.sleep(wait)
                continue
            return code, headers, body
        return code, headers, body

    def crawl(self, state: dict) -> tuple[dict, list[dict]]:
        pages = state.setdefault("pages", {})
        stats = dict.fromkeys(STAT_KEYS, 0)
        rows: list[dict] = []
        queue, seen = deque([self.start]), {self.start}

        def consider(link: str, base: str, quiet: bool = False) -> str:
            url = urllib.parse.urldefrag(urllib.parse.urljoin(base, link))[0]
            kind = self.classify(url)
            if url not in seen:
                seen.add(url)
                if kind == "ok":
                    queue.append(url)
                else:
                    stats[kind] += 1
                    if not quiet:
                        self.log(f"    건너뜀({kind}) {self.show(url)}")
            return kind

        processed = 0
        while queue:
            if processed >= self.max_pages:
                self.log(f"  --max-pages {self.max_pages}에 도달: 남은 {len(queue)}개는 받지 않음")
                break
            url = queue.popleft()
            processed += 1
            cached = pages.get(url)
            try:
                code, headers, body = self.fetch(url, cached)
            except (urllib.error.URLError, OSError) as e:
                stats["실패"] += 1
                self.log(f"  실패 {self.show(url)}: {type(e).__name__}")
                continue
            if code == 200:
                charset = headers.get_content_charset() or "utf-8"
                parser = PageParser()
                parser.feed(body[:MAX_PAGE].decode(charset, "replace"))
                parser.close()
                info = {"etag": headers.get("ETag"), "title": parser.title.strip(), "date": parser.date,
                        "links": parser.links}
                pages[url] = info
                stats["새로 받음"] += 1
                status = "새로 받음"
            elif code == 304 and cached:
                info, status = cached, "변경 없음"
                stats["변경 없음"] += 1
            elif code in REDIRECTS and headers.get("Location"):
                target = urllib.parse.urldefrag(urllib.parse.urljoin(url, headers["Location"]))[0]
                kind = consider(target, url, quiet=True)
                stats["리다이렉트"] += 1
                self.log(f"  {code} {self.show(url)} → {self.show(target)} ({'따라감' if kind == 'ok' else kind + ', 요청하지 않음'})")
                continue
            elif code in (404, 410):
                pages.pop(url, None)
                stats["없음"] += 1
                self.log(f"  {code} {self.show(url)} (없음)")
                continue
            else:
                stats["실패"] += 1
                self.log(f"  {code} {self.show(url)} (받지 못함)")
                continue
            self.log(f"  {code} {self.show(url)}" + (f"  {info['title']}" if info.get("date") else ""))
            if info.get("date"):
                rows.append({"url": url, "title": info["title"], "date": info["date"], "status": status})
            for link in info["links"]:
                consider(link, url)
        return stats, rows


def load_state(path: Path | None) -> dict:
    if path is None or not path.exists():
        return {"version": 1, "pages": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("pages"), dict):
        raise ValueError(f"상태 파일 형식이 아님: {path}")
    return data


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)  # 쓰다가 멈춰도 이전 상태 파일이 남게


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["url", "title", "date", "status"])
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="robots.txt·요청 간격·Retry-After·ETag를 지키는 수집기")
    ap.add_argument("start")
    ap.add_argument("--user-agent", required=True, help='예: "notice-collector/1.0" (앞부분이 robots.txt 그룹 이름)')
    ap.add_argument("--from", dest="sender", help="연락처(From 헤더). 사람 이름·개인 메일 대신 운영용 주소")
    ap.add_argument("--delay", type=float, default=1.0, help="요청 사이 최소 간격(초). robots.txt의 Crawl-delay가 더 크면 그것")
    ap.add_argument("--max-pages", type=int, default=50)
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--max-retry-wait", type=float, default=30.0)
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--state", type=Path, help="ETag와 추출 결과를 저장할 JSON(다음 실행에서 304로 건너뜀)")
    ap.add_argument("--out", type=Path, help="결과 CSV(UTF-8)")
    ap.add_argument("--robots-only", action="store_true", help="robots.txt만 읽고 판정만 출력")
    ap.add_argument("--check", action="append", default=[], help="--robots-only에서 판정할 URL(여러 번)")
    a = ap.parse_args(argv)
    try:
        p = urllib.parse.urlsplit(a.start)
        if p.scheme not in ("http", "https") or not p.netloc:
            raise ValueError("시작 URL은 http(s)://로 시작해야 함")
        if not TOKEN.fullmatch(a.user_agent.split("/")[0]):
            raise ValueError("--user-agent의 '/' 앞 이름은 영문자·밑줄·하이픈만(RFC 9309 §2.2.1)")
        if a.delay < 0 or a.max_pages < 1 or a.retries < 0 or a.max_retry_wait < 0 or a.timeout <= 0:
            raise ValueError("--delay·--retries·--max-retry-wait는 0 이상, --max-pages는 1 이상, --timeout은 0 초과")
        state = load_state(a.state)
    except (ValueError, OSError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    bad = robots_selfcheck()
    if bad:
        print("이 Python의 urllib.robotparser 판정이 RFC 9309 예상과 다름 — 수집하지 않음:\n  " + "\n  ".join(bad))
        return 3
    c = Collector(a.start, a.user_agent, a.sender, a.delay, a.max_pages, a.retries, a.max_retry_wait, a.timeout)
    mode = c.load_robots()
    if mode.startswith("undefined"):
        print(f"robots.txt: {mode} → 확인할 수 없어 수집하지 않음(RFC 9309 §2.3.1.4: 서버·네트워크 오류면 전부 금지로 봄)")
        return 3
    c.delay, cd, per = c.robots_delay()
    label = {"ok": "규칙 적용", "allow-all": "없음(4xx) → 전부 허용", "deny-all": "401·403 → 전부 금지(보수적)"}[mode]
    print(f"robots.txt: {label} · 그룹 이름 {c.token} · 요청 간격 {c.delay:g}초 "
          f"(--delay {a.delay:g}, Crawl-delay {cd if cd is not None else '없음'}, Request-rate {f'{per:g}초/회' if per else '없음'})")
    if a.robots_only:
        for u in [a.start, *a.check]:
            print(f"  {'허용' if c.allowed(u) else '금지'}  {c.show(u)}")
        return 0
    if not c.allowed(c.start):
        print(f"시작 URL이 robots.txt에서 금지됨 → 수집하지 않음: {c.show(c.start)}")
        return 3
    stats, rows = c.crawl(state)
    if a.state:
        save_state(a.state, state)
    if a.out:
        write_csv(a.out, rows)
    print("수집 결과: " + " · ".join(f"{k} {v}" for k, v in stats.items()) + f" · 요청 {c.requests}회(robots.txt 포함)")
    return 1 if stats["실패"] else 0


if __name__ == "__main__":
    sys.exit(main())
