"""IN-015 실습 실행기: 단위 테스트 → 예시 사이트와 빌드 → 경로별 응답 헤더 → 다섯 번 방문 비교(127.0.0.1, 가짜 시계) →
JSON → 입력 오류 → 결함 사본 → 출력 캡처(cp949) 확인 (MIT).

    python run_practice.py          # 화면 출력
    python run_practice.py --save   # evidence/run-<날짜>.txt 저장(사용자 폴더는 ~, 임시 폴더는 <임시>, 줄끝 LF)
네트워크는 127.0.0.1(내 PC 안)만 쓰고, 파일은 임시 폴더에만 만든다.
"""
from __future__ import annotations

import datetime as dt
import json
import locale
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
out_lines: list[str] = []
failures: list[str] = []
TMP_MARK: list[str] = []


def mask(s: str) -> str:
    for m in TMP_MARK:
        s = s.replace(m, "<임시>").replace(m.replace("\\", "/"), "<임시>").replace(m.replace("\\", "\\\\"), "<임시>")
    home = str(Path.home())
    s = re.sub(re.escape(home.replace("\\", "\\\\")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home.replace("\\", "/")), "~", s, flags=re.IGNORECASE)
    s = re.sub(re.escape(home), "~", s, flags=re.IGNORECASE)
    name = Path(home).name
    return re.sub(re.escape(name), "<사용자>", s, flags=re.IGNORECASE) if len(name) >= 3 else s


def log(s: str = "") -> None:
    s = mask(s)
    print(s)
    out_lines.append(s)


def expect(ok: bool, label: str) -> None:
    log(f"  - 기대: {label} -> {'OK' if ok else '불일치'}")
    if not ok:
        failures.append(label)


def run(args: list[str], captured: bool = False, cwd: Path = HERE) -> tuple[int, str]:
    env = dict(os.environ)
    if captured:
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        cmd, enc = [sys.executable, "-B", *args], locale.getencoding()
    else:
        cmd, enc = [sys.executable, "-X", "utf8", "-B", *args], "utf-8"
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, env=env, timeout=600)
    return p.returncode, (p.stdout + p.stderr).decode(enc, "replace").replace("\r\n", "\n").rstrip()


T = "test_in015."
MUTANTS = [
    ("If-None-Match를 강한 비교로", [("    return strip(a) == strip(b)", "    return a.strip() == b.strip()")], T + "Origin.test_conditional_requests"),
    ("If-None-Match: * 를 모름", [('inm.strip() == "*" or ', "")], T + "Origin.test_conditional_requests"),
    ("If-None-Match가 있어도 If-Modified-Since를 봄", [("        elif ims is not None:", "        if ims is not None and not not_modified:")],
     T + "Origin.test_conditional_requests"),
    ("304에 본문을 실음", [('            return self._done(304, keep, b"", method, path)', "            return self._done(304, keep, body, method, path)")],
     T + "Origin.test_conditional_requests"),
    ("304에 ETag를 빼먹음", [('for k in ("Date", "ETag", "Vary", "Cache-Control")', 'for k in ("Date", "Vary", "Cache-Control")')],
     T + "Origin.test_conditional_requests"),
    ("gzip 응답에 같은 ETag", [("""f'"{tag}-gz"'""", """f'"{tag}"'""")], T + "Origin.test_etag_gzip_and_vary"),
    ("Vary: Accept-Encoding을 빼먹음", [('            out["Vary"] = "Accept-Encoding"', "            pass")], T + "Origin.test_etag_gzip_and_vary"),
    ("gzip;q=0 도 압축", [("                return float(q) > 0", "                return True")], T + "Origin.test_etag_gzip_and_vary"),
    ("Last-Modified를 Date보다 늦게 둠", [("        lm = min(f.stat().st_mtime, now)", "        lm = f.stat().st_mtime")],
     T + "Origin.test_cache_control_by_path"),
    ("../ 로 사이트 밖을 읽음", [("        if root != target and root not in target.parents:", "        if False:")], T + "Origin.test_path_safety"),
    ("no-store 응답도 저장", [('if status != 200 or "no-store" in cc or (self.shared and "private" in cc):',
                           'if status != 200 or (self.shared and "private" in cc):')], T + "Cache.test_freshness_and_revalidation"),
    ("no-cache를 신선하면 그냥 씀", [('            if fresh and "no-cache" not in cc and (not reload or "immutable" in cc):',
                                '            if fresh and (not reload or "immutable" in cc):')], T + "Cache.test_freshness_and_revalidation"),
    ("max-age를 보지 않음", [('        if "max-age" in cc:', "        if False:")], T + "Cache.test_freshness_and_revalidation"),
    ("304 뒤에 받은 시각을 새로 고치지 않음", [("                st.request_time, st.response_time = t0, t1", "                pass")],
     T + "Cache.test_freshness_and_revalidation"),
    ("휴리스틱을 10% 대신 100%", [("0.1 * (date - lm)", "1.0 * (date - lm)")], T + "Cache.test_heuristic_and_age_formula"),
    ("Age 헤더를 무시", [("        corrected_initial_age = max(apparent_age, corrected_age_value)", "        corrected_initial_age = apparent_age")],
     T + "Cache.test_heuristic_and_age_formula"),
    ("Vary: * 도 맞는 것으로", [('            if "*" in fields:', "            if False:")], T + "Cache.test_vary_and_reload"),
    ("새로고침 때 immutable도 재검증", [('(not reload or "immutable" in cc)', "(not reload)")], T + "Cache.test_vary_and_reload"),
    ("HTML의 참조를 고치지 않음", [("        new = REF.sub(", "        new = text if True else REF.sub(")], T + "Build.test_fingerprint_and_rewrite"),
    ("잘못된 Expires를 없음으로 봄(검토 L-1)", [('            if expires is None:  # RFC 9111 5.3: 잘못된 날짜(특히 "0")는 이미 지난 시각으로',
                                           "            if False:")], T + "Cache.test_heuristic_and_age_formula"),
    ("Date 없는 Expires에 받은 시각을 쓰지 않음", [("            base = date if date is not None else st.response_time  # 4.2.1: Date가 없으면 받은 시각",
                                              "            base = date if date is not None else 0.0")], T + "Cache.test_heuristic_and_age_formula"),
    ("no-store가 와도 옛 항목을 남김", [('            if "no-store" in cc and url in self.entries:', "            if False:")],
     T + "Cache.test_freshness_and_revalidation"),
    ("상대 경로 참조를 풀지 않음(검토 L-2)", [('            return ref if ref.startswith("/") else posixpath.normpath(posixpath.join(rel_dir, ref))',
                                         "            return ref")], T + "Build.test_fingerprint_and_rewrite"),
    ("작은따옴표 참조를 그냥 둠", [("        if single:", "        if False:")], T + "Build.test_fingerprint_and_rewrite"),
    ("이름의 해시가 내용과 무관", [("            digest = hashlib.sha256(f.read_bytes()).hexdigest()[:8]", '            digest = "0123abcd"')],
     T + "Build.test_fingerprint_and_rewrite"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    today = dt.date.today().isoformat()
    log(f"# IN-015 실습 실행 기록 - {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log(f"환경: {platform.platform()} · Python {platform.python_version()} · 네트워크는 127.0.0.1만, 시간은 가짜 시계")
    log("")
    log("## 1. 단위 테스트")
    code, text = run(["-W", "error::ResourceWarning", "-m", "unittest", "-v", "test_in015"])
    for line in text.splitlines():
        if re.search(r" \.\.\. (ok|FAIL|ERROR|skipped.*)$", line) or line.startswith(("Ran ", "OK", "FAILED")):
            log(re.sub(r"in [\d.]+s", "in <시간>s", line))
    ran = re.search(r"^Ran (\d+) tests?", text, re.M)
    expect(code == 0 and ran is not None and ran.group(1) == "9" and " ... skipped" not in text, "단위 테스트 9개 통과(건너뛴 것 없음)")

    with tempfile.TemporaryDirectory(prefix="in015-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        site, out = base / "site", base / "out"
        log("")
        log("## 2. 예시 사이트와 빌드(이름에 내용 해시)")
        code, text = run(["cachelab.py", "sample", str(site)])
        log(f"$ python cachelab.py sample <임시>/site   (종료 코드 {code})\n{text}")
        code, text = run(["cachelab.py", "build", str(site), str(out)])
        log(f"$ python cachelab.py build <임시>/site <임시>/out   (종료 코드 {code})\n{text}")
        html = (out / "index.html").read_text(encoding="utf-8") if (out / "index.html").exists() else ""
        names = re.findall(r'"(/(?:style|app)\.[0-9a-f]{8}\.(?:css|js))"', html)
        log(f"  index.html이 가리키는 새 이름: {', '.join(names)}")
        expect(code == 0 and len(names) == 2 and '"/app.js"' not in html, "CSS·JS만 이름이 바뀌고 HTML 참조가 새 이름으로 바뀜")

        log("")
        log("## 3. 경로별 응답 헤더(네트워크 없이, 실행마다 바뀌는 Date·Last-Modified는 뺌)")
        style = names[0] if names else "/style.css"
        cases = [["/index.html"], [style], [style, "--gzip"], ["/logo.svg"], ["/api/stock.json"], ["/legacy/notice.txt"]]
        heads = {}
        for c in cases:
            code, text = run(["cachelab.py", "headers", str(out), *c])
            heads[" ".join(c)] = text
            log(f"$ python cachelab.py headers <임시>/out {' '.join(c)}   (종료 코드 {code})\n" + "\n".join("  " + ln for ln in text.splitlines()))
        etag = re.search(r"^ETag: (.+)$", heads[style], re.M)
        code, text = run(["cachelab.py", "headers", str(out), style, "--if-none-match", etag.group(1) if etag else '"x"'])
        log(f"$ python cachelab.py headers <임시>/out {style} --if-none-match <위 ETag>   (종료 코드 {code})\n"
            + "\n".join("  " + ln for ln in text.splitlines()))
        expect("Cache-Control: no-cache" in heads["/index.html"] and "immutable" in heads[style]
               and "Cache-Control: no-store" in heads["/api/stock.json"] and "Cache-Control" not in heads["/legacy/notice.txt"]
               and "Cache-Control: public, max-age=300" in heads["/logo.svg"], "경로마다 정한 Cache-Control(없는 것 포함)")
        expect("Content-Encoding: gzip" in heads[style + " --gzip"] and '-gz"' in heads[style + " --gzip"] and "HTTP/1.1 304" in text
               and "Content-Length" not in text, "gzip은 다른 ETag, 같은 ETag로 물으면 304(본문 없음)")

    log("")
    log("## 4. 다섯 번 방문 비교(127.0.0.1의 원 서버, 가짜 시계)")
    code, text = run(["cachelab.py", "demo"])
    log(f"$ python cachelab.py demo   (종료 코드 {code})\n{text}")
    expect(code == 0 and "합계: 서버 요청 30회" in text and text.count("합계: 서버 요청 20회") == 2, "서버 요청 30회가 정책으로 20회")
    expect("/app.8c4d3a93.js -> 캐시 그대로" in text.split("[새로고침]")[-1] and "/logo.svg -> 재검증 304(새로고침)" in text,
           "새로고침 때 immutable은 묻지 않고, 나머지는 재검증")
    expect("결과: 서버 요청 30 -> 20회" in text, "요약 줄")

    log("")
    log("## 5. JSON(자동 점검용)")
    code, text = run(["cachelab.py", "demo", "--json"])
    data = json.loads(text)
    log(f"$ python cachelab.py demo --json   (종료 코드 {code}) -> "
        + " · ".join(f"{m} 요청 {r['requests']}회 {r['bytes']:,}B" for m, r in data.items()))
    expect(code == 0 and data["정책+gzip"]["bytes"] < data["정책"]["bytes"] < data["캐시 없음"]["bytes"], "받은 바이트: 정책+gzip < 정책 < 캐시 없음")

    with tempfile.TemporaryDirectory(prefix="in015-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        TMP_MARK.append(str(base))
        log("")
        log("## 6. 입력 오류(종료 코드 2)")
        (base / "full").mkdir()
        (base / "full" / "keep.txt").write_text("지우면 안 됨", encoding="utf-8")
        checks = [["build", str(base / "없음"), str(base / "o")], ["sample", str(base / "full")],
                  ["headers", str(base / "없음"), "/index.html"], ["demo", "--모름"]]
        codes = []
        for c in checks:
            code, text = run(["cachelab.py", *c])
            codes.append(code)
            log(f"$ python cachelab.py {' '.join(c)}   (종료 코드 {code}) -> {text.splitlines()[-1] if text else ''}")
        expect(codes == [2, 2, 2, 2] and (base / "full" / "keep.txt").exists(), "넷 모두 종료 코드 2, 비어 있지 않은 폴더는 건드리지 않음")

        log("")
        log("## 7. 결함 사본 - 일부러 틀리게 고치면 시험이 잡는가")
        src = (HERE / "cachelab.py").read_text(encoding="utf-8")
        m_dir = base / "결함사본"
        caught = 0
        for label, edits, test in MUTANTS:
            shutil.rmtree(m_dir, ignore_errors=True)
            m_dir.mkdir()
            shutil.copy(HERE / "test_in015.py", m_dir / "test_in015.py")
            mutated = src
            for old_s, new_s in edits:
                assert mutated.count(old_s) == 1, label
                mutated = mutated.replace(old_s, new_s)
            (m_dir / "cachelab.py").write_text(mutated, encoding="utf-8")
            code, text = run(["-m", "unittest", test], cwd=m_dir)
            last = [ln if len(ln) <= 120 else ln[:120] + " …(생략)" for ln in text.splitlines()
                    if ln.startswith(("FAILED", "AssertionError", "cachelab.InputError", "ValueError", "KeyError", "TypeError", "AttributeError"))]
            log(f"$ python -m unittest {test.split('.', 1)[1]}   (결함 사본: {label}, 종료 코드 {code}) -> {' / '.join(last[-2:])}")
            caught += code != 0
            expect(code != 0, f"결함 사본({label})에서 시험이 실패한다")
        log(f"  결함 사본 {len(MUTANTS)}개 중 {caught}개를 시험이 잡음")
        shutil.rmtree(m_dir, ignore_errors=True)

    log("")
    log("## 8. 출력 캡처 상태(UTF-8 모드 없이)")
    code, text = run(["cachelab.py", "demo"], captured=True)
    log(f"$ (UTF-8 모드 없이) python cachelab.py demo   (종료 코드 {code}, {locale.getencoding()}로 읽은 끝 줄)\n{text.splitlines()[-1]}")
    expect(code == 0 and "캐시 그대로" in text and "�" not in text, "콘솔 인코딩으로 캡처해도 한글이 깨지지 않음")

    log("")
    log(f"결과: {'모든 기대값 일치 (passed)' if not failures else '불일치 ' + str(len(failures)) + '건 (failed): ' + '; '.join(failures)}")
    if "--save" in sys.argv:
        dest = HERE / "evidence" / f"run-{today}.txt"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")
        print(f"저장: docs/practice/IN-015/evidence/{dest.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
