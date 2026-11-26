"""CR-016 실습용 문서 묶음과 시험용 로컬 웹 서버 (MIT — docs/practice/LICENSE).

문서 묶음에는 일부러 넣은 문제가 있다(주석 '←'). 웹 서버는 127.0.0.1에서만 열고, 실습이 끝나면 닫는다.
http.server는 운영용이 아니다(Python 문서) — 여기서는 상태 코드 흉내에만 쓴다.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PNG = bytes.fromhex("89504e470d0a1a0a")  # PNG 서명만 있는 가짜 그림

TERMS = {"GitHub": ["Github"], "Claude Code": ["claude code", "ClaudeCode"]}


def docs() -> dict[str, str | bytes]:
    enc = urllib.parse.quote("빠른-시작")
    return {
        "README.md": f"""# 문서 모음

[설치 안내](guide/설치.md)와 [사용법](guide/Usage.md)을 먼저 읽으세요.
자주 묻는 질문은 [FAQ](guide\\faq.md)에, 메모는 [메모 모음](notes/unclosed.md)에 있습니다.
[빠른 시작](#빠른-시작)으로 바로 가도 됩니다. [영문 절](#Quick-Start)은 대소문자가 틀린 예입니다.
[내 메모](file:///C:/work/notes.md) · [바깥 문서](../../outside.md)
[공백 이름 1](<my notes.md>) · [공백 이름 2](my%20notes.md) · [문서 사이트](https://example.invalid/docs)

## 빠른 시작

GitHub에서 저장소를 받습니다. Github 표기는 틀린 예입니다.

## Quick Start

See [설치](guide/설치.md#설치-방법).
""",
        "guide/설치.md": f"""# 설치

## 설치 방법

Windows에서는 설치 파일을 받습니다.

## 설치 방법

macOS에서는 Homebrew를 씁니다.

## Python 3.11+ 설치 (Windows)

- [첫 번째 설치 방법](#설치-방법) · [두 번째](#설치-방법-1) · [세 번째](#설치-방법-2)
- [파이썬 절](#python-311-설치-windows)
- [처음으로](../README.md#빠른-시작) · [인코딩한 앵커](../README.md#{enc})
- [사용법 예제](usage.md#예제-실행) · [없는 절](usage.md#설정)
""",
        "guide/usage.md": """# 사용법

## 예제 실행

```bash
echo "[코드 블록 안의 링크](missing.md)"
```

`[코드 스팬 안](nope.md)`는 링크가 아닙니다. `` `[두 겹](nope2.md)` ``도 마찬가지입니다.

[설치 문서][설치] · [다시 보기][SETUP  GUIDE] · [없는 참조][없음] · [로고 그림][logo] · [체크리스트 표시]

![](../img/logo.png)
![로고](../img/logo.png)
<img src="../img/banner.png">
<img src="../img/logo.png" alt="">

claude code로 고치게 할 수 있습니다.

[설치]: ./설치.md
[setup guide]: 설치.md#설치-방법
[설치]: ./없는파일.md
[안 쓰는 정의]: ./설치.md
[logo]: ../img/logo.png
""",
        "guide/faq.md": """# 자주 묻는 질문

설정 바꾸기
----------

[설치](설치.md) · [처음](../README.md) · [이 절](#설정-바꾸기)
""",
        "notes/unclosed.md": """# 메모

````text
여기는 코드
```
[펜스가 닫히지 않아 검사되지 않는 링크](없음.md)
""",
        "orphan.md": "# 고아 문서\n\n아무도 링크하지 않습니다.\n",
        "my notes.md": "# 공백이 든 이름\n\n[처음](README.md)\n",
        "img/logo.png": PNG,
    }


def build(base: Path) -> Path:
    root = base / "docs"
    for rel, body in docs().items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(body, bytes):
            p.write_bytes(body)
        else:
            p.write_text(body, encoding="utf-8", newline="\n")
    (base / "terms.json").write_text(json.dumps(TERMS, ensure_ascii=False, indent=1), encoding="utf-8")
    return root


ROUTES = {  # 경로 → (HEAD 상태, GET 상태, 머리글)
    "/ok": (200, 200, {}),
    "/moved": (301, 301, {"Location": "/ok"}),
    "/perm308": (308, 308, {"Location": "/new-home"}),
    "/temp": (302, 302, {"Location": "/ok"}),
    "/gone": (404, 404, {}),
    "/nohead": (405, 200, {"Allow": "GET"}),
    "/limited": (429, 429, {"Retry-After": "120"}),
    "/limited-1": (429, 429, {"Retry-After": "1"}),
    "/private": (403, 403, {}),
}


class Site:
    """상태 코드를 흉내 내는 로컬 서버. 받은 요청(시각·방법·경로·User-Agent)을 기록한다."""

    def __init__(self, slow_seconds: float = 2.0):
        self.log: list[tuple[float, str, str, str]] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def handle_one(self, method: str) -> None:
                site.log.append((time.monotonic(), method, self.path, self.headers.get("User-Agent", "")))
                if self.path == "/slow":
                    time.sleep(slow_seconds)
                head, get, hdr = ROUTES.get(self.path, (404, 404, {}))
                self.send_response(head if method == "HEAD" else get)
                for k, v in hdr.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_HEAD(self):  # noqa: N802
                self.handle_one("HEAD")

            def do_GET(self):  # noqa: N802
                self.handle_one("GET")

            def log_message(self, *args):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request, client_address):
                pass  # 시간 초과로 끊긴 연결에 늦게 쓰는 오류는 무시

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "Site":
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"


def links_doc(site: Site) -> str:
    rows = ["# 외부 링크 모음", ""]
    for path in ("/ok", "/moved", "/perm308", "/temp", "/gone", "/nohead", "/private", "/slow", "/limited"):  # 429는 맨 뒤(그 뒤 같은 호스트는 묻지 않음)
        rows.append(f"- [{path}]({site.url(path)})")
    rows += ["", f"같은 주소를 또 씀: <{site.url('/gone')}> · 맨 주소 {site.url('/ok')}.", ""]
    return "\n".join(rows)


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
        print("사용법: python scenario.py <새 폴더>   (없는 폴더를 주면 그 안에 docs\와 terms.json을 만듦)")
        sys.exit(2)
    made = build(Path(sys.argv[1]))
    print(f"만듦: {made} 와 {Path(sys.argv[1]) / 'terms.json'}")
