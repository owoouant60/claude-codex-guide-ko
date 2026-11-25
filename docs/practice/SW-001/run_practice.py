"""SW-001 실습 실행기: 점검기 → 일부러 망가뜨린 사본 점검 → 로컬 HTTP 확인 → Edge 헤드리스 스크린샷.

    python run_practice.py          # 화면 출력 (스크린샷은 임시 폴더)
    python run_practice.py --save   # evidence/ 에 기록과 스크린샷 저장

로컬 서버는 이 실행기 안에서 127.0.0.1 임의 포트로만 잠깐 띄우고 바로 끈다.
Edge(또는 Chrome)는 임시 사용자 데이터 폴더로 실행해 평소 브라우저 프로필을 건드리지 않는다.
"""
from __future__ import annotations

import datetime as dt
import functools
import http.server
import io
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]
out = io.StringIO()
failures: list[str] = []


def log(s: str = "") -> None:
    print(s)
    out.write(s + "\n")


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout + p.stderr).rstrip()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # 요청 로그는 기록에 넣지 않는다
        pass


def _safe_stdio() -> None:
    """콘솔·파이프 인코딩(예: 한국어 Windows의 cp949)에 없는 문자가 있어도 출력 때문에 중단되지 않게 한다.
    인코딩은 그대로 두고 표시할 수 없는 문자만 ?로 바꾼다(파일로 저장하는 보고서·기록은 UTF-8 그대로)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _safe_stdio()
    save = "--save" in sys.argv
    evidence = HERE / "evidence"
    shots_dir = evidence if save else Path(tempfile.mkdtemp(prefix="sw001-shots-"))
    shots_dir.mkdir(exist_ok=True)
    log(f"# SW-001 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")

    log("## 1. 점검기 (--strict)")
    code, text = run(["check_site.py", "site", "--strict"])
    log(f"$ python check_site.py site --strict   (종료 코드 {code})\n{text}")
    expect(code == 0, "예시 사이트는 ERROR·WARN 없음")

    log("")
    log("## 2. 일부러 망가뜨린 사본 점검")
    with tempfile.TemporaryDirectory(prefix="sw001-broken-") as tmp:
        broken = Path(tmp)
        shutil.copy(SITE / "styles.css", broken / "styles.css")
        html = (SITE / "index.html").read_text(encoding="utf-8")
        html = (html.replace('<html lang="ko">', "<html>")
                    .replace('<meta name="viewport" content="width=device-width, initial-scale=1">', "")
                    .replace('<h3>CSV 품질 점검기</h3>', '<h4>CSV 품질 점검기</h4>')
                    .replace('href="#skills"', 'href="#skill"')
                    .replace("</section>\n\n    <section id=\"skills\"",
                             '  <img src="photo.jpg">\n    </section>\n\n    <section id="skills"', 1))
        (broken / "index.html").write_text(html, encoding="utf-8")
        code, text = run(["check_site.py", str(broken)])
        log(f"$ python check_site.py <망가뜨린 사본>   (종료 코드 {code})\n{text}")
        expect(code == 1, "망가뜨린 사본은 종료 코드 1")
        for frag in ["<html lang>", "viewport", "h2 다음 h4", "#skill", "alt가 없습니다", "photo.jpg"]:
            expect(frag in text, f"'{frag}' 문제를 보고")

    log("")
    log("## 3. 로컬 HTTP 서버로 확인 (127.0.0.1, 임의 포트)")
    serve_dir = Path(tempfile.mkdtemp(prefix="sw001-serve-"))
    shutil.copytree(SITE, serve_dir, dirs_exist_ok=True)
    # 측정용 래퍼: 지정 너비 iframe 안에서 사이트를 열고 가로 넘침(scrollWidth > clientWidth)을 잰다.
    # (이 PC의 Edge 헤드리스는 --window-size 너비가 504px 아래로 내려가지 않아 iframe으로 좁은 화면을 만든다)
    (serve_dir / "_frame.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>body{margin:0;background:#777}"
        "iframe{border:0;display:block}</style></head><body>"
        "<script>const w=+new URLSearchParams(location.search).get('w');const f=document.createElement('iframe');"
        "f.width=w;f.height=844;f.src='index.html';f.title='site';f.onload=()=>{const d=f.contentDocument.documentElement;"
        "const p=document.createElement('pre');p.id='m';p.textContent='width='+w+' scrollWidth='+d.scrollWidth+' clientWidth='+d.clientWidth;"
        "document.body.appendChild(p)};document.body.appendChild(f);</script></body></html>", encoding="utf-8")
    (serve_dir / "_vw.html").write_text(
        "<!doctype html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'></head>"
        "<body><script>document.body.textContent='innerWidth='+innerWidth;</script></body></html>", encoding="utf-8")
    handler = functools.partial(QuietHandler, directory=str(serve_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}/"
    shown = lambda url: url.replace(str(port), "<port>")
    try:
        for path in ["", "styles.css"]:
            with urllib.request.urlopen(base + path, timeout=10) as r:
                body = r.read()
                log(f"GET /{path}  -> {r.status} {r.headers.get('Content-Type')} ({len(body)} bytes)")
                expect(r.status == 200, f"/{path} 200 응답")

        log("")
        log("## 4. Edge 헤드리스: 창 너비 확인, 가로 넘침 측정, 스크린샷")
        browser = next((b for b in BROWSERS if b.exists()), None)
        if not browser:
            log("Edge·Chrome을 찾지 못함 - 건너뜀(not-run)")
        else:
            log(f"브라우저: {browser.name}")

            def headless(*args: str) -> subprocess.CompletedProcess:
                # 이 PC에서 헤드리스 Edge가 가끔 끝나지 않았다(원인 미확인). 시도마다 60초 제한, 최대 3번 시도한다.
                for attempt in range(1, 4):
                    with tempfile.TemporaryDirectory(prefix="sw001-profile-", ignore_cleanup_errors=True) as profile:
                        # --timeout: 페이지가 계속 로딩 중이어도 이 시간(ms) 뒤에는 캡처한다(Chrome Headless CLI 문서)
                        cmd = [str(browser), "--headless", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                               "--timeout=10000", f"--user-data-dir={profile}", *args]
                        try:
                            return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
                        except subprocess.TimeoutExpired:
                            log(f"  (헤드리스 {attempt}번째 시도 60초 시간 초과 - 다시 시도)")
                return subprocess.CompletedProcess(cmd, -1, "", "시간 초과 3회")

            import re as _re
            for w in (390, 1280):
                p = headless(f"--window-size={w},844", "--dump-dom", base + "_vw.html")
                m = _re.search(r"innerWidth=\d+", p.stdout)
                log(f"{browser.name} --headless --window-size={w},844 --dump-dom {shown(base)}_vw.html  -> {m.group(0) if m else '측정값 없음'}"
                    "  (요청한 창 너비와 실제 화면 너비 비교, 관찰 기록)")

            for w in (390, 1280):
                p = headless(f"--window-size={w},844", "--dump-dom", base + f"_frame.html?w={w}")
                m = _re.search(r"width=(\d+) scrollWidth=(\d+) clientWidth=(\d+)", p.stdout)
                log(f"{browser.name} --headless --dump-dom {shown(base)}_frame.html?w={w}  -> {m.group(0) if m else '측정값 없음'}")
                expect(bool(m) and int(m.group(2)) <= int(m.group(3)), f"{w}px 너비에서 가로 넘침 없음(scrollWidth ≤ clientWidth)")

            shots = [("desktop-1280x900", ["--window-size=1280,900"], base),
                     ("mobile-390-in-frame", ["--window-size=600,900"], base + "_frame.html?w=390")]
            for name, extra, url in shots:
                shot = shots_dir / f"screenshot-{name}.png"
                if shot.exists():
                    shot.unlink()
                p = headless(*extra, f"--screenshot={shot}", url)
                ok = shot.exists() and shot.stat().st_size > 1000
                log(f"{browser.name} --headless {' '.join(extra)} --screenshot=<{shot.name}> {shown(url)}"
                    f"  -> 종료 코드 {p.returncode}, {'생성 ' + str(shot.stat().st_size) + ' bytes' if shot.exists() else '파일 없음'}")
                expect(ok, f"{name} 스크린샷 생성")
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(serve_dir, ignore_errors=True)
        log("로컬 서버 종료")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if save:
        dest = evidence / f"run-{dt.date.today().isoformat()}.txt"
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8")
        print(f"저장: {dest.relative_to(HERE.parents[2]).as_posix()}")
    else:
        print(f"스크린샷: {shots_dir}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
