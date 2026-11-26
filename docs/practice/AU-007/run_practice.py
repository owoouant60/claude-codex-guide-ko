"""AU-007 실습 실행기: 단위 테스트 → robots.txt 규칙 판정 → robots.txt 응답 상태별 처리 → 첫 수집(간격·Retry-After·
리다이렉트) → 두 번째 수집(ETag·304) → 결함 사본 검출 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(임시·사용자 폴더 경로·포트는 가림, 줄끝 LF)

가상 사이트는 이 프로세스 안에서 127.0.0.1의 빈 포트로 열고, 외부 네트워크는 쓰지 않는다.
"""
from __future__ import annotations

import datetime as dt
import io
import locale
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import urllib.robotparser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import collect  # noqa: E402
import testsite  # noqa: E402

out = io.StringIO()
failures: list[str] = []
UA = "notice-collector/1.0"
COLLECT = str(HERE / "collect.py")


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
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    log(f"# AU-007 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()}")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-m", "unittest", "-v", "test_au007"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "9", "단위 테스트 9개 통과")

    with tempfile.TemporaryDirectory(prefix="au007-", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        with testsite.TestSite() as site:
            mask = lambda s: s.replace(site.base, "<사이트>").replace(str(t), "<임시>")
            log("")
            log("## 2. robots.txt 규칙과 판정")
            log("$ 가상 사이트의 /robots.txt")
            log(mask(testsite.ROBOTS.format(base=site.base)).rstrip())
            bad = collect.robots_selfcheck()
            log(f"$ 자기 점검(이 Python의 urllib.robotparser가 RFC 9309 사례 {len(collect.SELF_EXPECT)}개를 기대대로 판정하는가): "
                + ("모두 일치" if not bad else "; ".join(bad)))
            expect(not bad, "자기 점검 통과")
            checks = ["/notices/drafts/7", "/notices/drafts/public-8", "/notices/?sort=date", "/notices/?page=2",
                      "/notices/attach/rules.pdf", "/notices/attach/rules.pdf?v=2", "/Notices/drafts/7", "/robots.txt"]
            want = {"notice-collector/1.0": "허용 금지 허용 금지 허용 금지 허용 허용 허용",
                    "slow-bot/2.0": "허용 허용 허용 허용 허용 허용 허용 허용 허용",
                    "greedy-bot/1.0": "금지 금지 금지 금지 금지 금지 금지 금지 허용"}
            for ua, expected in want.items():
                code, text = run([COLLECT, site.base + "/notices/", "--user-agent", ua, "--delay", "0", "--robots-only",
                                  *sum((["--check", site.base + c] for c in checks), [])])
                log(f"$ python collect.py <사이트>/notices/ --user-agent \"{ua}\" --robots-only --check ...   (종료 코드 {code})")
                log(mask(text))
                got = " ".join(ln.split()[0] for ln in text.splitlines()[1:])
                expect(code == 0 and got == expected, f"{ua}: 판정 {expected}")
            site.log.clear()
            log("$ 이름 일부만 겹치는 그룹이 있는 robots.txt(가상 사이트 'partial' 모드)")
            log(testsite.PARTIAL_ROBOTS.rstrip())
            bare = urllib.robotparser.RobotFileParser()
            bare.parse(testsite.PARTIAL_ROBOTS.splitlines())
            tool = urllib.robotparser.RobotFileParser()
            tool.parse(collect.select_group_lines(testsite.PARTIAL_ROBOTS.splitlines(), "notice-collector"))
            u = "http://example.invalid/notices/drafts/7"
            b_ok, b_cd = bare.can_fetch("notice-collector", u), bare.crawl_delay("notice-collector")
            t_ok, t_cd = tool.can_fetch("notice-collector", u), tool.crawl_delay("notice-collector")
            log(f"  parse()만: can_fetch('notice-collector', /notices/drafts/7) = {b_ok}, crawl_delay = {b_cd}"
                "  (이 Python은 이름 일부가 겹치는 collector 그룹을 씀)")
            log(f"  도구(select_group_lines 뒤 parse): can_fetch = {t_ok}, crawl_delay = {t_cd}  (* 그룹을 따름)")
            expect(t_ok is False and t_cd is None, "도구는 이름이 같은 그룹이 없으면 * 그룹을 따른다")

            log("")
            log("## 3. robots.txt 응답 상태별 처리")
            for robots, want_code, want_word in [("404", 0, "전부 허용"), ("403", 0, "전부 금지"), ("503", 3, "HTTP 503")]:
                with testsite.TestSite(robots=robots) as s2:
                    code, text = run([COLLECT, s2.base + "/notices/", "--user-agent", UA, "--delay", "0", "--robots-only",
                                      "--check", s2.base + "/notices/1"])
                log(f"$ (robots.txt가 {robots}) python collect.py <사이트>/notices/ --robots-only --check <사이트>/notices/1   (종료 코드 {code})")
                log(text.replace(s2.base, "<사이트>"))
                expect(code == want_code and want_word in text, f"robots.txt {robots}: 종료 코드 {want_code}, '{want_word}'")
            port = free_port()
            code, text = run([COLLECT, f"http://127.0.0.1:{port}/notices/", "--user-agent", UA, "--timeout", "3"])
            log(f"$ (아무 서버도 없는 포트) python collect.py http://127.0.0.1:<빈 포트>/notices/ --user-agent \"{UA}\"   (종료 코드 {code})")
            log(text)
            expect(code == 3, "연결 거부: 종료 코드 3(수집하지 않음)")
            log("$ 비교: 표준 라이브러리 RobotFileParser.read()를 그대로 쓰면")
            rp = urllib.robotparser.RobotFileParser(f"http://127.0.0.1:{port}/robots.txt")
            try:
                rp.read()
                log("  연결 거부 → 예외 없음")
                raised = False
            except urllib.error.URLError as e:
                log(f"  연결 거부 → 예외 {type(e).__name__} (잡지 않으면 프로그램이 멈춤)")
                raised = True
            for robots in ("404", "403", "503"):
                with testsite.TestSite(robots=robots) as s2:
                    rp = urllib.robotparser.RobotFileParser(s2.base + "/robots.txt")
                    rp.read()
                    log(f"  robots.txt {robots} → can_fetch('*', /notices/1) = {rp.can_fetch('*', s2.base + '/notices/1')}"
                        + (f" · 요청 User-Agent: {s2.log[0].user_agent}" if robots == "404" else ""))
                    default_ua = s2.log[0].user_agent if robots == "404" else default_ua
            expect(raised and default_ua.startswith("Python-urllib/"),
                   "read()는 연결 거부에 예외를 내고, 기본 User-Agent는 Python-urllib/<판>")

            log("")
            log("## 4. 첫 수집(요청 간격 0.3초, Retry-After, 리다이렉트, 범위)")
            state, csv1 = t / "state.json", t / "notices.csv"
            code, text = run([COLLECT, site.base + "/notices/", "--user-agent", UA, "--from", "ops@example.com",
                              "--delay", "0.3", "--state", str(state), "--out", str(csv1)])
            log(f"$ python collect.py <사이트>/notices/ --user-agent \"{UA}\" --from ops@example.com --delay 0.3 "
                f"--state <임시>/state.json --out <임시>/notices.csv   (종료 코드 {code})")
            log(mask(text))
            hits = list(site.log)
            log("$ 서버가 받은 요청(첫 요청부터 걸린 시간 · 상태 · 경로)")
            for h in hits:
                log(f"  {h.t - hits[0].t:5.2f}s {h.status} {h.path}")
            gaps = [b.t - a.t for a, b in zip(hits, hits[1:])]
            paths = [h.path for h in hits]
            log(f"  요청 사이 가장 짧은 간격 {min(gaps):.2f}초 · 429 응답 {sum(h.status == 429 for h in hits)}건 · "
                f"User-Agent {sorted({h.user_agent for h in hits})} · From {sorted({str(h.sender) for h in hits})}")
            expect(code == 0 and "새로 받음 8 · 변경 없음 0 · 리다이렉트 1 · 없음 1 · robots 금지 3 · 범위 밖 2 · 실패 0" in text,
                   "수집 결과 새로 받음 8 · 리다이렉트 1 · 없음 1 · robots 금지 3 · 범위 밖 2 · 실패 0")
            expect(min(gaps) >= 0.27 and 429 not in [h.status for h in hits], "간격 0.3초를 지켜 429 없음")
            expect(not any(p in paths for p in ("/notices/drafts/7", "/notices/?sort=date", "/notices/attach/rules.pdf",
                                               "/admin/")), "robots 금지·범위 밖 경로는 한 번도 요청하지 않음")
            log("$ <임시>/notices.csv")
            log(mask(csv1.read_text(encoding="utf-8")).rstrip())

            log("")
            log("## 5. 두 번째 수집(공지 2만 바뀜 → 나머지는 If-None-Match로 304)")
            site.log.clear()
            site.update_notice("2", "휴무일 변경(수정)")
            code, text = run([COLLECT, site.base + "/notices/", "--user-agent", UA, "--delay", "0.3",
                              "--state", str(state), "--out", str(csv1)])
            log(f"$ python collect.py <사이트>/notices/ --user-agent \"{UA}\" --delay 0.3 --state <임시>/state.json "
                f"--out <임시>/notices.csv   (종료 코드 {code})")
            log(mask(text))
            hits2 = list(site.log)
            log(f"  서버 쪽: 304 {sum(h.status == 304 for h in hits2)}건 · 200 {sum(h.status == 200 for h in hits2)}건"
                f"(robots.txt 포함) · If-None-Match를 보낸 요청 {sum(h.if_none_match is not None for h in hits2)}건")
            expect(code == 0 and "새로 받음 1 · 변경 없음 7" in text and sum(h.status == 304 for h in hits2) == 7,
                   "두 번째 수집: 새로 받음 1(공지 2) · 변경 없음 7")

        log("")
        log("## 6. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        mutants = [
            ("robots.txt 무시", "        return self.rp.can_fetch(self.token, url)", "        return True",
             "test_au007.Crawl.test_disallowed_never_requested"),
            ("요청 간격 무시", "            if remaining > 0:\n", "            if False:\n",
             "test_au007.Crawl.test_polite_gap_and_retry_after"),
            ("조건부 요청(If-None-Match) 안 보냄",
             '        extra = {"If-None-Match": cached["etag"]} if cached and cached.get("etag") else {}',
             "        extra = {}", "test_au007.Crawl.test_second_run_uses_304"),
            ("robots.txt 5xx를 전부 허용으로", '            self.robots_mode = f"undefined:HTTP {code}"',
             '            self.robots_mode = "allow-all"', "test_au007.RobotsStatus.test_status_codes"),
            ("그룹 직접 고르기 끔(parse에 그대로 넘김)",
             "            self.rp.parse(select_group_lines(text.splitlines(), self.token))",
             "            self.rp.parse(text.splitlines())", "test_au007.RobotsStatus.test_partial_name_group_not_used"),
        ]
        for label, old, new, test in mutants:
            m = t / "결함사본"
            shutil.rmtree(m, ignore_errors=True)
            m.mkdir()
            for name in ("test_au007.py", "testsite.py", "collect.py"):
                shutil.copy(HERE / name, m / name)
            src = (HERE / "collect.py").read_text(encoding="utf-8")
            assert src.count(old) == 1, label
            (m / "collect.py").write_text(src.replace(old, new), encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")

        log("")
        log("## 7. 출력 캡처 상태(UTF-8 모드 없이)")
        with testsite.TestSite() as site:
            code, text = run([COLLECT, site.base + "/notices/", "--user-agent", UA, "--delay", "0.3",
                              "--out", str(t / "cap.csv")], captured=True)
            log(f"$ python collect.py <사이트>/notices/ --user-agent \"{UA}\" --delay 0.3 --out <임시>/cap.csv   "
                f"(출력 캡처, 인코딩 {locale.getencoding()}, 종료 코드 {code})")
            log(text.replace(site.base, "<사이트>"))
            saved = (t / "cap.csv").read_text(encoding="utf-8")
            expect(code == 0 and "Traceback" not in text and "📢 신규 서비스 오픈" in saved,
                   "중단 없이 결과 출력, CSV에는 원래 문자(📢) 그대로")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{dt.date.today().isoformat()}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(out.getvalue().replace(str(Path.home()), "~"), encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/AU-007/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
