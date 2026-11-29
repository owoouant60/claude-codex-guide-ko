"""IN-015 성능·캐시 최적화 실습 도구 (MIT — docs/practice/LICENSE).

정적 사이트를 내 PC(127.0.0.1)에서만 내보내는 작은 원 서버(origin)와, RFC 9111의 규칙 일부를 따르는
개인 캐시(private cache)를 Python 표준 라이브러리만으로 만든다. 파일 이름에 내용 해시를 넣는 빌드,
경로별 Cache-Control, ETag·Last-Modified 조건부 요청(304), gzip과 Vary를 한 곳에서 시험한다.

    python cachelab.py sample site                     # 예시 사이트(파일 6개, 수정 시각은 열흘 전)를 만듦
    python cachelab.py build site out                  # 내용 해시를 넣은 이름으로 복사하고 HTML 참조를 고침
    python cachelab.py headers out /index.html [--gzip] # 원 서버가 보낼 응답 헤더(네트워크 없이)
    python cachelab.py demo [--json]                   # 가짜 시계로 다섯 번 방문 — 캐시 없음·정책·정책+gzip 비교
    python cachelab.py serve out [--port 8000]         # 브라우저로 직접 보기(127.0.0.1만, 실습용)

종료 코드: 0 정상 · 2 입력 오류
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import http.server
import json
import os
import posixpath
import re
import shutil
import sys
import threading
from dataclasses import dataclass, field
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".json": "application/json", ".svg": "image/svg+xml", ".txt": "text/plain; charset=utf-8", ".png": "image/png"}
COMPRESSIBLE = ("text/", "application/json", "image/svg+xml")
GZIP_MIN = 256  # 이보다 작은 파일은 압축하지 않음(머리 부분 때문에 오히려 커질 수 있음)
FINGERPRINT = re.compile(r"\.[0-9a-f]{8}\.(css|js)$")
# (경로 규칙, Cache-Control) — 위에서부터 처음 맞는 것. None이면 Cache-Control을 보내지 않음(휴리스틱 캐시 시연용)
RULES = [
    (FINGERPRINT, "public, max-age=31536000, immutable"),  # 이름에 해시가 든 파일: 내용이 바뀌면 이름이 바뀜
    (re.compile(r"(\.html|/)$"), "no-cache"),  # HTML: 저장은 하되 매번 확인
    (re.compile(r"^/api/"), "no-store"),  # 매번 달라지는 자료: 저장하지 않음
    (re.compile(r"^/legacy/"), None),
]
DEFAULT_CC = "public, max-age=300"
REF = re.compile(r'(?:src|href|data-fetch)="([^"#?]+)"')
REF_SINGLE = re.compile(r"(?:src|href|data-fetch)='([^'#?]+)'")  # 작은따옴표 속성 — 고치지 않으므로 멈춤
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)  # https:, mailto:, data:, //cdn… 은 다른 곳


class InputError(Exception):
    pass


class FakeClock:
    """원 서버와 캐시가 함께 쓰는 가짜 시계(초). 시험을 빠르고 늘 같게 만든다."""

    def __init__(self, start: float):
        self.t = float(start)

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def http_date(ts: float) -> str:
    return formatdate(ts, usegmt=True)  # 예: Sun, 06 Nov 1994 08:49:37 GMT


def parse_date(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError, IndexError):
        return None


def parse_cc(value: str | None) -> dict[str, str | bool]:
    out: dict[str, str | bool] = {}
    for part in (value or "").split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        out[k.strip().lower()] = v.strip().strip('"') if _ else True
    return out


def accepts_gzip(value: str | None) -> bool:
    for item in (value or "").split(","):
        name, *params = [x.strip() for x in item.split(";")]
        if name.lower() in ("gzip", "x-gzip"):
            q = next((p.split("=", 1)[1] for p in params if p.lower().startswith("q=")), "1")
            try:
                return float(q) > 0
            except ValueError:
                return False
    return False


def etag_match_weak(a: str, b: str) -> bool:
    """RFC 9110 8.8.3.2 약한 비교: W/ 를 떼고 따옴표 안이 같으면 같음."""
    strip = lambda t: t.strip()[2:] if t.strip().startswith("W/") else t.strip()  # noqa: E731
    return strip(a) == strip(b)


# ---------------------------------------------------------------- 원 서버

@dataclass
class Origin:
    root: Path
    clock: callable
    policy: bool = True  # False면 모든 응답을 no-store로(캐시 없음 비교용)
    gzip_on: bool = True
    requests: int = 0
    bytes_sent: int = 0
    log: list = field(default_factory=list)

    def cache_control(self, path: str) -> str | None:
        if not self.policy:
            return "no-store"
        for rule, cc in RULES:
            if rule.search(path):
                return cc
        return DEFAULT_CC

    def resolve(self, path: str) -> Path | None:
        rel = path.split("?", 1)[0].lstrip("/")
        if rel == "" or path.endswith("/"):
            rel += "index.html"
        target = (self.root / rel).resolve()
        root = self.root.resolve()
        if root != target and root not in target.parents:  # ../ 로 사이트 밖을 읽지 못하게
            return None
        return target if target.is_file() else None

    def handle(self, method: str, path: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        h = {k.lower(): v for k, v in headers.items()}
        self.requests += 1
        now = self.clock()
        base = {"Date": http_date(now)}
        if method not in ("GET", "HEAD"):
            return self._done(405, {**base, "Allow": "GET, HEAD", "Content-Length": "0"}, b"", method, path)
        f = self.resolve(path)
        if f is None:
            return self._done(404, {**base, "Content-Type": "text/plain; charset=utf-8", "Content-Length": "9"},
                              b"not found" if method == "GET" else b"", method, path)
        data = f.read_bytes()
        ctype = TYPES.get(f.suffix.lower(), "application/octet-stream")
        tag = hashlib.sha256(data).hexdigest()[:16]
        lm = min(f.stat().st_mtime, now)  # Last-Modified는 Date보다 늦으면 안 됨(RFC 9110 8.8.2.1)
        out = dict(base)
        compressible = self.gzip_on and ctype.startswith(COMPRESSIBLE)
        body, etag = data, f'"{tag}"'
        if compressible and accepts_gzip(h.get("accept-encoding")) and len(data) >= GZIP_MIN:
            body, etag = gzip.compress(data, compresslevel=6, mtime=0), f'"{tag}-gz"'  # 부호화가 다르면 강한 ETag도 달라야 함
            out["Content-Encoding"] = "gzip"
        if compressible:
            out["Vary"] = "Accept-Encoding"
        out["ETag"] = etag
        out["Last-Modified"] = http_date(lm)
        cc = self.cache_control(path if not path.endswith("/") else path + "index.html")
        if cc:
            out["Cache-Control"] = cc
        inm, ims = h.get("if-none-match"), h.get("if-modified-since")
        not_modified = False
        if inm is not None:  # If-None-Match가 있으면 If-Modified-Since는 보지 않음(RFC 9110 13.1.3)
            not_modified = inm.strip() == "*" or any(etag_match_weak(t, etag) for t in inm.split(","))
        elif ims is not None:
            since = parse_date(ims)
            not_modified = since is not None and int(lm) <= since
        if not_modified:
            keep = {k: out[k] for k in ("Date", "ETag", "Vary", "Cache-Control") if k in out}
            return self._done(304, keep, b"", method, path)  # 304에는 본문이 없음
        out["Content-Type"] = ctype
        out["Content-Length"] = str(len(body))
        return self._done(200, out, body if method == "GET" else b"", method, path)

    def _done(self, status, headers, body, method, path):
        self.bytes_sent += len(body)
        self.log.append((method, path, status, len(body)))
        return status, headers, body


def make_server(origin: Origin, port: int = 0) -> http.server.ThreadingHTTPServer:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self):
            status, headers, body = origin.handle(self.command, self.path, dict(self.headers.items()))
            self.send_response_only(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            if body:
                self.wfile.write(body)

        do_GET = do_HEAD = _serve

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self._serve()

        def log_message(self, *args):  # 화면을 어지럽히지 않음
            pass

    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)


# ---------------------------------------------------------------- 캐시(RFC 9111 일부)

@dataclass
class Stored:
    headers: dict
    body: bytes
    request_time: float
    response_time: float
    vary_values: dict


class Cache:
    def __init__(self, clock, shared: bool = False):
        self.clock, self.shared = clock, shared
        self.entries: dict[str, list[Stored]] = {}

    @staticmethod
    def vary_fields(headers: dict) -> list[str]:
        return [v.strip().lower() for v in headers.get("vary", "").split(",") if v.strip()]

    def lookup(self, url: str, req: dict) -> Stored | None:
        r = {k.lower(): v for k, v in req.items()}
        for st in self.entries.get(url, []):
            fields = self.vary_fields(st.headers)
            if "*" in fields:  # Vary: * 는 늘 맞지 않음(RFC 9111 4.1)
                continue
            if all(r.get(f) == st.vary_values.get(f) for f in fields):
                return st
        return None

    def freshness_lifetime(self, st: Stored) -> tuple[float, str]:
        cc, h = parse_cc(st.headers.get("cache-control")), st.headers
        if self.shared and "s-maxage" in cc:
            return _seconds(cc["s-maxage"]), "s-maxage"
        if "max-age" in cc:
            return _seconds(cc["max-age"]), "max-age"
        date = parse_date(h.get("date"))
        if "expires" in h:
            expires = parse_date(h.get("expires"))
            if expires is None:  # RFC 9111 5.3: 잘못된 날짜(특히 "0")는 이미 지난 시각으로
                return 0.0, "Expires(잘못된 날짜 - 이미 지남)"
            base = date if date is not None else st.response_time  # 4.2.1: Date가 없으면 받은 시각
            return max(0.0, expires - base), "Expires"
        lm = parse_date(h.get("last-modified"))
        if lm is not None and date is not None:
            return max(0.0, 0.1 * (date - lm)), "휴리스틱(Last-Modified 이후 10%)"
        return 0.0, "정보 없음"

    def current_age(self, st: Stored) -> float:
        """RFC 9111 4.2.3의 식 그대로."""
        date_value = parse_date(st.headers.get("date")) or st.response_time
        age_value = _seconds(st.headers.get("age", "0"))
        apparent_age = max(0.0, st.response_time - date_value)
        response_delay = st.response_time - st.request_time
        corrected_age_value = age_value + response_delay
        corrected_initial_age = max(apparent_age, corrected_age_value)
        resident_time = self.clock() - st.response_time
        return corrected_initial_age + resident_time

    def store(self, url: str, req: dict, status: int, headers: dict, body: bytes, t0: float, t1: float) -> bool:
        headers = {k.lower(): v for k, v in headers.items()}  # 헤더 이름은 대소문자를 가리지 않음
        cc = parse_cc(headers.get("cache-control"))
        r = {k.lower(): v for k, v in req.items()}
        vary_now = {f: r.get(f) for f in self.vary_fields(headers)}
        if status != 200 or "no-store" in cc or (self.shared and "private" in cc):
            if "no-store" in cc and url in self.entries:  # 저장 금지 응답이 오면 같은 꼴의 옛 항목도 지움(옛 내용을 다시 쓰지 않게)
                old = self.lookup(url, req)  # 이 요청에 쓰였을 저장 항목
                self.entries[url] = [s for s in self.entries[url] if s is not old]
                if not self.entries[url]:
                    del self.entries[url]
            return False
        st = Stored(headers, body, t0, t1, vary_now)
        keep = [s for s in self.entries.get(url, []) if s.vary_values != st.vary_values]
        self.entries[url] = keep + [st]
        return True

    def get(self, fetch, url: str, req: dict, reload: bool = False) -> tuple[bytes, str, int]:
        """(본문, 판단, 서버 응답 코드 또는 0=서버에 묻지 않음)."""
        st = self.lookup(url, req)
        if st is not None:
            lifetime, how = self.freshness_lifetime(st)
            age = self.current_age(st)
            cc = parse_cc(st.headers.get("cache-control"))
            fresh = lifetime > age
            if fresh and "no-cache" not in cc and (not reload or "immutable" in cc):
                return st.body, f"캐시 그대로(나이 {age:.0f}s < 수명 {lifetime:.0f}s, {how})", 0
            cond = dict(req)
            if "etag" in st.headers:
                cond["If-None-Match"] = st.headers["etag"]
            if "last-modified" in st.headers:
                cond["If-Modified-Since"] = st.headers["last-modified"]
            why = "no-cache" if "no-cache" in cc else ("새로고침" if fresh else f"오래됨: 나이 {age:.0f}s ≥ 수명 {lifetime:.0f}s, {how}")
            t0 = self.clock()
            status, headers, body = fetch(url, cond)
            t1 = self.clock()
            if status == 304:
                for k, v in headers.items():  # 304의 헤더로 저장된 헤더를 새로 고침(RFC 9111 4.3.4)
                    if k.lower() != "content-length":
                        st.headers[k.lower()] = v
                st.request_time, st.response_time = t0, t1
                return st.body, f"재검증 304({why})", 304
            self.store(url, req, status, headers, body, t0, t1)
            return body, f"재검증 {status}(바뀜, {why})", status
        t0 = self.clock()
        status, headers, body = fetch(url, req)
        t1 = self.clock()
        stored = self.store(url, req, status, headers, body, t0, t1)
        return body, f"새로 받음 {status}" + ("" if stored else "(저장 안 함)"), status


def _seconds(v) -> float:
    try:
        return max(0.0, float(int(str(v).strip())))
    except ValueError:
        return 0.0


def decoded(body: bytes, headers: dict) -> bytes:
    return gzip.decompress(body) if headers.get("content-encoding") == "gzip" else body


# ---------------------------------------------------------------- 빌드(내용 해시를 이름에)

def build(src: Path, out: Path) -> dict[str, str]:
    if not src.is_dir():
        raise InputError(f"사이트 폴더가 없음: {src}")
    if out.exists() and any(out.iterdir()):
        raise InputError(f"출력 폴더가 비어 있지 않음: {out.name} - 지우지 않고 멈춤")
    out.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        rel = f.relative_to(src).as_posix()
        dest_rel = rel
        if f.suffix.lower() in (".css", ".js") and not FINGERPRINT.search(rel):
            digest = hashlib.sha256(f.read_bytes()).hexdigest()[:8]
            dest_rel = f"{rel[: -len(f.suffix)]}.{digest}{f.suffix}"
            mapping["/" + rel] = "/" + dest_rel
        d = out / dest_rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, d)
    def exists(abs_path: str) -> bool:
        f = out / abs_path.lstrip("/")
        return f.is_file() or (f.is_dir() and (f / "index.html").is_file())

    for html in out.rglob("*.html"):
        rel_dir = posixpath.dirname("/" + html.relative_to(out).as_posix())
        text = html.read_text(encoding="utf-8")
        single = [r for r in REF_SINGLE.findall(text) if not EXTERNAL.match(r)]
        if single:
            raise InputError(f"{html.name}: 작은따옴표 속성의 참조는 고치지 않음({', '.join(single)}) - 큰따옴표로 바꿀 것")

        def target(ref: str) -> str:  # HTML 위치 기준으로 푼 사이트 안 경로
            return ref if ref.startswith("/") else posixpath.normpath(posixpath.join(rel_dir, ref))

        def fix(m: re.Match) -> str:
            ref = m.group(1)
            if EXTERNAL.match(ref) or target(ref) not in mapping:
                return m.group(0)
            new_abs = mapping[target(ref)]
            new_ref = new_abs if ref.startswith("/") else posixpath.relpath(new_abs, rel_dir)
            if ref.startswith("./") and not new_ref.startswith("."):
                new_ref = "./" + new_ref
            return m.group(0).replace(ref, new_ref)

        new = REF.sub(fix, text)
        local = [r for r in REF.findall(new) if not EXTERNAL.match(r)]
        missing = [r for r in local if not exists(target(r))]
        if missing:
            raise InputError(f"{html.name}이(가) 없는 파일을 가리킴: {', '.join(missing)}")
        if new != text:  # 고친 HTML의 수정 시각 = 원본과 가리키는 파일 중 가장 늦은 시각(빌드할 때마다 같게)
            mtime = max([html.stat().st_mtime] + [(out / target(r).lstrip("/")).stat().st_mtime for r in local
                                                   if (out / target(r).lstrip("/")).is_file()])
            html.write_text(new, encoding="utf-8", newline="")
            os.utime(html, (mtime, mtime))
    return mapping


# ---------------------------------------------------------------- 시연(가짜 시계로 다섯 번 방문)

SITE = {
    "index.html": ('<!doctype html><title>IN-015 예시</title>\n<link rel="stylesheet" href="/style.css">\n'
                   '<img src="/logo.svg" alt="로고">\n<p data-fetch="/api/stock.json">재고</p>\n'
                   '<a href="/legacy/notice.txt">공지</a>\n<script src="/app.js"></script>\n'),
    "style.css": "".join(f".card-{i} {{ margin: 4px; padding: 8px; border: 1px solid #ccc; }}\n" for i in range(60)),
    "app.js": "".join(f"function step{i}(x) {{ return x + {i}; }}\n" for i in range(120)),
    "logo.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">' + '<circle cx="32" cy="32" r="30"/>' * 12 + "</svg>\n",
    "api/stock.json": '{"items": 3}\n',
    "legacy/notice.txt": "점검 안내(예시)\n" * 20,
}
VISITS = [("첫 방문", 0, False), ("1분 뒤 다시", 60, False), ("다음 날", 86400, False),
          ("새 배포 뒤", 600, False), ("새로고침", 30, True)]
MODES = [("캐시 없음", False, False), ("정책", True, False), ("정책+gzip", True, True)]


def write_site(root: Path, mtime: float, app_version: int = 1, app_mtime: float | None = None) -> None:
    for rel, text in SITE.items():
        if rel == "app.js":
            text = text + f"// version {app_version}\n"
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        t = app_mtime if rel == "app.js" and app_mtime is not None else mtime
        os.utime(p, (t, t))


def page_load(cache: Cache, fetch, accept_gzip: bool, reload: bool) -> list[tuple[str, str, int, int]]:
    req = {"Accept-Encoding": "gzip"} if accept_gzip else {}
    rows = []
    sent_before = fetch.origin.bytes_sent
    body, why, status = cache.get(fetch, "/index.html", req, reload)
    rows.append(("/index.html", why, status, fetch.origin.bytes_sent - sent_before))
    used = fetch.last_headers if status == 200 else cache.lookup("/index.html", req).headers  # 캐시에서 쓴 경우는 저장된 헤더
    html = decoded(body, used).decode("utf-8")
    for ref in REF.findall(html):
        sent_before = fetch.origin.bytes_sent
        _, why, status = cache.get(fetch, ref, req, reload)
        rows.append((ref, why, status, fetch.origin.bytes_sent - sent_before))
    return rows


class Fetcher:
    """http.client로 127.0.0.1의 원 서버에 요청한다(같은 연결을 계속 씀)."""

    def __init__(self, origin: Origin, port: int):
        self.origin, self.conn, self.last_headers = origin, http.client.HTTPConnection("127.0.0.1", port, timeout=10), {}

    def __call__(self, url: str, headers: dict) -> tuple[int, dict, bytes]:
        self.conn.request("GET", url, headers=headers)
        r = self.conn.getresponse()
        body = r.read()
        self.last_headers = {k.lower(): v for k, v in r.getheaders()}
        return r.status, dict(self.last_headers), body

    def close(self):
        self.conn.close()


def demo(work: Path, start: float = 1_800_000_000.0) -> dict:
    """세 방식(캐시 없음·정책·정책+gzip)으로 같은 다섯 번 방문을 재현하고 숫자를 돌려준다."""
    results = {}
    for mode, policy, gz in MODES:
        clock = FakeClock(start)
        base = work / mode
        src, out = base / "site", base / "out"
        write_site(src, start - 10 * 86400)  # 열흘 전에 고친 파일로
        build(src, out)
        origin = Origin(out, clock, policy=policy, gzip_on=gz)
        server = make_server(origin)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        fetch = Fetcher(origin, server.server_address[1])
        cache = Cache(clock)
        visits = []
        try:
            for label, wait, reload in VISITS:
                clock.advance(wait)
                if label == "새 배포 뒤":  # app.js만 고쳐 다시 빌드 — 이름이 바뀐 새 파일이 생김
                    shutil.rmtree(out)
                    write_site(src, start - 10 * 86400, app_version=2, app_mtime=clock())
                    build(src, out)
                before_req, before_bytes = origin.requests, origin.bytes_sent
                rows = page_load(cache, fetch, gz, reload)
                visits.append({"visit": label, "requests": origin.requests - before_req, "bytes": origin.bytes_sent - before_bytes,
                               "ok200": sum(r[2] == 200 for r in rows), "not_modified": sum(r[2] == 304 for r in rows),
                               "cache_only": sum(r[2] == 0 for r in rows), "rows": rows})
        finally:
            fetch.close()
            server.shutdown()
            server.server_close()
        results[mode] = {"visits": visits, "requests": sum(v["requests"] for v in visits), "bytes": sum(v["bytes"] for v in visits)}
    return results


def model_seconds(requests: int, nbytes: int, rtt: float = 0.05, bandwidth: float = 1_000_000) -> float:
    """가정한 모델: 요청마다 왕복 50ms(차례로) + 바이트 / 1MB/s. 측정값이 아님."""
    return requests * rtt + nbytes / bandwidth


def print_demo(results: dict) -> None:
    for mode, r in results.items():
        print(f"## {mode}")
        print("  방문         서버 요청  200  304  캐시만  받은 바이트")
        for v in r["visits"]:
            print(f"  {v['visit']:<10} {v['requests']:>6} {v['ok200']:>5} {v['not_modified']:>4} {v['cache_only']:>6} {v['bytes']:>10,}")
        print(f"  합계: 서버 요청 {r['requests']}회 · 받은 바이트 {r['bytes']:,} · 가정한 시간 {model_seconds(r['requests'], r['bytes']):.2f}s")
    detail = results["정책+gzip"]["visits"]
    print("## 정책+gzip의 판단(파일마다)")
    for v in detail:
        print(f"  [{v['visit']}]")
        for ref, why, status, n in v["rows"]:
            print(f"    {ref} -> {why}" + (f" · {n:,}B" if n else ""))
    a, c = results["캐시 없음"], results["정책+gzip"]
    print(f"결과: 서버 요청 {a['requests']} -> {c['requests']}회 · 받은 바이트 {a['bytes']:,} -> {c['bytes']:,} · "
          f"가정한 시간(왕복 50ms·1MB/s) {model_seconds(a['requests'], a['bytes']):.2f}s -> {model_seconds(c['requests'], c['bytes']):.2f}s")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cachelab.py", description="HTTP 캐시 실습")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sm = sub.add_parser("sample")
    sm.add_argument("dir")
    b = sub.add_parser("build")
    b.add_argument("src")
    b.add_argument("out")
    h = sub.add_parser("headers")
    h.add_argument("root")
    h.add_argument("path")
    h.add_argument("--gzip", action="store_true")
    h.add_argument("--if-none-match")
    d = sub.add_parser("demo")
    d.add_argument("--json", action="store_true")
    s = sub.add_parser("serve")
    s.add_argument("root")
    s.add_argument("--port", type=int, default=8000)
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.cmd == "sample":
            import time
            d = Path(args.dir)
            if d.exists() and any(d.iterdir()):
                raise InputError(f"폴더가 비어 있지 않음: {d.name} - 지우지 않고 멈춤")
            write_site(d, time.time() - 10 * 86400)
            print(f"예시 사이트: 파일 {len(SITE)}개 ({', '.join(SITE)})")
            return 0
        if args.cmd == "build":
            mapping = build(Path(args.src), Path(args.out))
            for k, v in mapping.items():
                print(f"{k} -> {v}")
            print(f"빌드: 이름을 바꾼 파일 {len(mapping)}개, HTML 참조를 고침")
            return 0
        if args.cmd == "headers":
            root = Path(args.root)
            if not root.is_dir():
                raise InputError(f"사이트 폴더가 없음: {root}")
            import time
            origin = Origin(root, time.time)
            req = {"Accept-Encoding": "gzip"} if args.gzip else {}
            if args.if_none_match:
                req["If-None-Match"] = args.if_none_match
            status, headers, body = origin.handle("GET", args.path, req)
            print(f"HTTP/1.1 {status}")
            for k, v in headers.items():
                if k not in ("Date", "Last-Modified"):  # 실행할 때마다 바뀌는 값은 뺌
                    print(f"{k}: {v}")
            return 0
        if args.cmd == "demo":
            import tempfile
            with tempfile.TemporaryDirectory(prefix="in015-") as tmp:
                results = demo(Path(tmp))
            if args.json:
                print(json.dumps({m: {"requests": r["requests"], "bytes": r["bytes"],
                                      "visits": [{k: v for k, v in x.items() if k != "rows"} for x in r["visits"]]}
                                  for m, r in results.items()}, ensure_ascii=False, indent=2))
            else:
                print_demo(results)
            return 0
        if args.cmd == "serve":
            root = Path(args.root)
            if not root.is_dir():
                raise InputError(f"사이트 폴더가 없음: {root}")
            import time
            server = make_server(Origin(root, time.time), args.port)
            print(f"http://127.0.0.1:{server.server_address[1]}/ (실습용 — 운영에 쓰지 말 것, Ctrl+C로 끝냄)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0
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
