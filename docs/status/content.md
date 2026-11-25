# 콘텐츠 담당 현황 (content/round-01)

> 기준일 2026-11-25 · 브랜치 `content/round-01` · 작업 폴더 `worktrees/content/`
> 규칙 원천: `docs/AGENT_CORE.md`, `docs/CONTENT_STANDARD.md`, `prompts/CONTENT_AUTHOR.md`
> 원격 푸시·병합·배포 없음. 모든 가이드는 `in_review`(관리자 승인 전)이며 `approved`·`published`는 0개.

## 1. 요약

| 항목 | 결과 |
|---|---|
| 1라운드 대표 가이드 | 8/8 작성 (`src/content/guides/*.mdx`) |
| 편집 상태 | `in_review` 8 · `draft` 0 · `approved` 0 · `published` 0 (나머지 120개 `planned`) |
| 공통 실습(스크립트·명령) | 8/8 `passed` — 이 PC에서 실제 실행, 증거는 `docs/practice/<ID>/evidence/` |
| Claude Code 절차 | 8/8 `not-run` — 이 PC의 PATH에 `claude` 없음 |
| Codex 절차 | 8/8 `blocked` — Codex CLI 미설치 |
| 도구별 실습 필드 | 8/8 `hands_on_by_tool: { common: passed, claude-code: not-run, codex: blocked }` 기록 (2026-11-25, 각 글 증거 메모와 대조) |
| 출처 확인 | 2026-11-25에 모든 URL을 직접 열어 해당 섹션 확인(글마다 본문 끝 "참고 출처" 표에 문서명·섹션 기록) |
| 빌드·검사 | `npm run check:content` 오류·경고 0, `npm run check:render` 8개 렌더, `npm run build` 통과, `npx astro check` 0 errors·0 warnings (아래 §5) |

커밋: `a842254`(AD-003) · `7d03c94`(IN-002) · `fb67e04`(AU-001) · `bd95300`·`92b539f`(DA-001) · `c637bea`(EN-001) · `148e264`(AI-002) · `0bbb0a9`(SW-001) · `b4fe88e`(CR-003) · `9bf5fcb`(현황 문서). 이후 `feature/step04-pipeline`을 빨리 감기로 받음(`05eba7d`, 개발 `22296f5` 포함) → 그 위에 `hands_on_by_tool` 기록 커밋.

## 2. 가이드별 상태

| ID | 제목 (slug) | 상태 | 출처 URL 수 | Claude Code | Codex | 공통 실습 | CC 절차 | Codex 절차 | 증거 |
|---|---|---|---|---|---|---|---|---|---|
| SW-001 | 개인 포트폴리오 웹사이트 제작 (`portfolio-website`) | in_review | 9 | official | official | passed | not-run | blocked | `docs/practice/SW-001/evidence/` (기록 + 스크린샷 2장) |
| AU-001 | 폴더 파일 일괄 이름 변경과 드라이런 (`batch-rename-dry-run`) | in_review | 7 | official | official | passed | not-run | blocked | `docs/practice/AU-001/evidence/run-2026-11-25.txt` |
| DA-001 | CSV 데이터 품질 점검 (`csv-data-quality-check`) | in_review | 7 | integration | integration | passed | not-run | blocked | `docs/practice/DA-001/evidence/` (기록 + 보고서 예시) |
| AI-002 | 프롬프트 템플릿 라이브러리 (`prompt-template-library`) | in_review | 5 | official | official | passed | not-run | blocked | `docs/practice/AI-002/evidence/run-2026-11-25.txt` |
| EN-001 | 단위 변환·공학 계산 도구 (`unit-conversion-engineering-calc`) | in_review | 6 | integration | integration | passed | not-run | blocked | `docs/practice/EN-001/evidence/run-2026-11-25.txt` |
| IN-002 | Git 기본과 충돌 해결 (`git-basics-merge-conflicts`) | in_review | 9 | official | official | passed | not-run | blocked | `docs/practice/IN-002/evidence/` (통과 기록 + CRLF 실패 기록) |
| AD-003 | CLAUDE.md 프로젝트 지침 설계 (`claude-md-project-instructions`) | in_review | 7 | official | official | passed | not-run | blocked | `docs/practice/AD-003/evidence/run-2026-11-25.txt` |
| CR-003 | 마크다운에서 PDF 보고서 제작 (`markdown-to-pdf-report`) | in_review | 6 | integration | integration | passed | not-run | blocked | `docs/practice/CR-003/evidence/` (기록 + report.pdf/html) |

### 가이드별 남은 검증 항목

| ID | 남은 검증 |
|---|---|
| SW-001 | 사람이 Tab 키 이동·색 대비 확인 / 밝은 배색 스크린샷 없음 / Edge 헤드리스 최소 창 너비(504px) 현상이 다른 PC·버전에서도 같은지 / 두 도구 요청문 실행 |
| AU-001 | Claude Code PowerShell 도구에서 셸 변경이 `/rewind`로 안 돌아오는지(문서는 Bash 기준) / Codex Windows 샌드박스에서 `-Apply` 실행 / OneDrive·네트워크 드라이브 미시험 / PowerShell 7 미시험 |
| DA-001 | 대용량 파일(수백 MB) 미시험 / `claude -p … --allowedTools "Bash(python csv_quality.py *)"` 패턴 문법 실제 확인 / `codex exec` read-only에서 `--out` 쓰기 차단 여부 |
| AI-002 | 두 도구에서 `/review-checklist-ko`·`$review-checklist-ko` 실제 호출과 자동(암시적) 선택 / Codex 스킬의 인수 치환 규칙(문서에서 못 찾음) |
| EN-001 | 두 도구 요청문으로 단위 추가(atm 등) 시 출처 인용 준수 여부 / atm 계수는 NIST 표에서 아직 확인 안 함 |
| IN-002 | 두 도구로 충돌 해결 요청 실행 / PowerShell 도구용 권한 규칙 형식 / 오래된 Git 버전(`git switch` 없음) 미시험 |
| AD-003 | Claude Code `/init`·`/context all`·`/doctor prompt-audit` / Codex `/init`·지침 요약·`project_doc_fallback_filenames=["CLAUDE.md"]` 실제 동작 / Codex가 `@` 가져오기를 해석하는지 |
| CR-003 | Pandoc 대안 미실행 / Codex 샌드박스 안 브라우저 헤드리스 실행 가능 여부 / 긴 표의 머리글 반복·행 분할 / PDF 포함 글꼴(맑은 고딕·Consolas) 배포 조건 / Edge 헤드리스 간헐 멈춤 원인 |

## 3. 적용한 판정 기준 (관리자 확인 필요)

### 3-1. 도구별 지원 분류(`tool_support`)

- `official`: 결과물이 **도구의 공식 문서에 적힌 기본 기능만으로** 완성되는 경우. 예: CLAUDE.md·AGENTS.md(AD-003), 스킬(AI-002), 파일 작성(SW-001), git 작업(IN-002, Claude Code 개요 문서 "works directly with git"·Codex CLI "run the tools already installed"), Windows PowerShell 명령 실행(AU-001, 두 도구의 Windows 문서).
- `integration`: 핵심 처리를 **별도로 설치하는 런타임·패키지·프로그램**이 하고, 도구는 코드 작성·실행만 맡는 경우. 예: Python 스크립트(DA-001, EN-001), mistune + 브라우저 헤드리스 인쇄(CR-003).
- AD-003의 Codex를 `official`로 둔 근거: Codex의 기본 지침 파일은 AGENTS.md이고, CLAUDE.md는 공식 설정 `project_doc_fallback_filenames`로 읽게 할 수 있음(설정 자체는 문서 확인, CLAUDE.md 적용은 실행 미검증).

### 3-2. 실습 상태(`hands_on_test_status`·`hands_on_by_tool`) 기록

- `hands_on_test_status`는 `docs/CONTENT_STANDARD.md` 정의대로 **공통 실습(도구 없이 직접 실행한 스크립트·명령)** 결과다. 8개 모두 `passed`.
- 도구별 결과는 선택 필드 `hands_on_by_tool`(개발 `22296f5`)에 따로 적었다: 8개 모두 `common: passed`, `claude-code: not-run`, `codex: blocked`. 값은 각 글의 증거 메모 접두어(`[공통 실습 passed]`, `[Claude Code 절차 not-run]`, `[Codex 절차 blocked]`)에서 읽어 대조했고 서로 다른 글은 없었다.
- 화면은 이제 배지를 "공통 실습: 실습 통과 / Claude Code 절차: 실습 미실행 / Codex 절차: 실습 차단"으로 나눠 보여 준다(`check:render --keep`로 8개 페이지 모두 확인 후 임시 산출물 삭제). 예전 단일 배지 때의 과장 우려는 해소되었다.
- 도구 절차를 실제로 실행하면 해당 키를 `passed`/`failed`로 바꾸고, 스키마 규칙대로 `hands_on_test_evidence`에 확인 가능한 증거(파일 경로·https URL)를 추가한다.

### 3-3. `paid_requirements: true`

- 실습 스크립트는 무료지만, Claude Code는 Pro 이상 또는 Console 계정이 필요(설치 문서 Authenticate), Codex CLI는 요금 안내에서 Plus 이상 항목에 표시(Free·Go는 데스크톱 앱 "subject to rollout")되어 **도구 절차를 따르려면 유료 플랜이 필요**하다고 판단했다. 각 글 "30초 요약"에 "스크립트 실습만은 무료"라고 함께 적었다.

### 3-4. 공통 작성 방식

- 본문은 `CONTENT_STANDARD.md`의 14개 목차를 모두 H2로 둠(30초 요약 … 참고 출처와 변경 이력).
- 복사용 요청문은 [배경]·[목표]·[제약]·[출력 형식]·[검증] 형식, 도구별로 분리.
- 문서에서 확인하지 못한 동작은 "검증 필요"·"확인하지 않음"·"(실행 미검증)"으로 표시. 실행 중 생긴 실패는 숨기지 않고 증거 메모에 남김(IN-002 CRLF, EN-001 대소문자 제안, AI-002 설치 스크립트, SW-001 헤드리스 너비, CR-003 코드 글꼴·멈춤).
- 실습 기록의 사용자 폴더 경로는 `~`·`%TEMP%`로 바꿔 저장(개인 경로 노출 0건, `grep`으로 확인). 연습 Git 저장소는 `Practice User <practice@example.invalid>`.
- Codex 문서(`developers.openai.com/codex/...`)는 `learn.chatgpt.com/docs/...`로 리다이렉트되고, 브라우저 언어 때문에 일부는 ko-KR **AI 번역본**으로 표시되었다. 출처 URL은 영어 원문 경로로 적고 본문 출처 표에 "ko-KR AI 번역본으로 표시됨"을 명시했다. 가능한 곳은 `.md` 원문(영어)으로 다시 읽었다.

## 4. 실습 자료 위치

- `docs/practice/<ID>/` — 글마다 스크립트·표본 데이터·테스트·실행기(`run_practice.*`)와 `evidence/`.
- 공개 폴더(`public/`)에 두지 않았다: `public/`은 편집 상태와 무관하게 `dist`에 복사되어, 승인 전 자료가 배포물에 섞이기 때문.
- 이 저장소 안에서 진짜 지침·스킬로 인식되지 않도록 예시 파일 이름을 바꿔 둠: `AD-003/templates/*.sample.md`, `AI-002/skills/`(`.claude/skills`가 아님).

## 5. 실행한 검사 (2026-11-25, 마지막 커밋 `b4fe88e` 기준)

| 명령 | 결과 |
|---|---|
| `npm install` | 452개 패키지 설치, 취약점 0 |
| `npm run build` (astro build + Pagefind + verify-build) | 통과. `콘텐츠: 8개 {"in_review":8}`, 빌드된 가이드 페이지 0개(공개 문서 없음), "비공개 문서 노출 0건, 비밀 키 패턴 0건" |
| `npx astro check` | 75 files · 0 errors · 0 warnings (힌트 2개는 기존 코드) |
| `npm run lint` | 통과 |
| `npm run test` (vitest) | 4 files · 38 tests passed |
| 렌더 시험(초안 MDX 컴파일 확인) | 8개 모두 렌더 성공(각 페이지 H2 18개). 방법은 §6 개발 요청 3 |
| 가이드별 실행기 `run_practice.* --save` | 8개 모두 `passed` (각 evidence 파일 마지막 줄) |
| `npm run e2e` (Playwright) | 실행 안 함(not-run) — 콘텐츠 변경이 E2E 픽스처(`tests/fixtures/guides`)에 영향 없음 |

글마다 커밋 직전에 렌더 시험 → `npm run build` → `npx astro check`를 돌렸다.

**`hands_on_by_tool` 기록 후 재검사 (2026-11-25, `feature/step04-pipeline` 빨리 감기 `05eba7d` 위)**

| 명령 | 결과 |
|---|---|
| `git merge --ff-only feature/step04-pipeline` | 빨리 감기 성공(`9bf5fcb` → `05eba7d`) |
| `npm install` | 성공(exit 0) |
| `npm run check:content` (필드 추가 전 / 후) | 둘 다 문서 8개, 오류 0건·경고 0건 |
| `npm run check:render` | `8개 {"in_review":8}` 모두 렌더. `--keep`으로 한 번 더 돌려 8개 페이지의 배지 문구 확인 후 임시 폴더 삭제 |
| `npm run build` | 통과. 빌드된 가이드 페이지 0개(공개 문서 없음), "비공개 문서 노출 0건, 비밀 키 0건" |
| `npx astro check` | 106 files · 0 errors · 0 warnings · 2 hints |
| `npm run lint`·`npm run test`·`npm run e2e` | 이번 변경(frontmatter 6줄 × 8개)에서는 다시 돌리지 않음 |

## 6. 개발 요청 (콘텐츠 담당은 코드·스키마·설정을 고치지 않음)

1. ~~도구별 실습 상태 필드 추가~~ — **처리됨(개발 `22296f5`)**: 선택 필드 `hands_on_by_tool { common, claude-code, codex }`. 8개 글에 값 기록 완료(§3-2).
2. ~~`.gitignore`에 `__pycache__/` 추가~~ — **처리됨(개발 `22296f5`)**: `__pycache__/`, `*.py[cod]`.
3. ~~초안 MDX 렌더 검사 도구~~ — **처리됨(개발 `22296f5`)**: `npm run check:render`(`scripts/check-render.mjs`, `test:all` 포함). Windows 절대 경로와 콘텐츠 캐시 중복 문제도 함께 해결되었다고 `docs/status/dev.md`에 기록됨. 콘텐츠 담당의 임시 렌더 시험 방식은 더 쓰지 않는다.
4. **가이드 이미지 자산 규칙:** SW-001 스크린샷처럼 실제 캡처를 본문에 넣으려면, 승인 전에는 배포물에 포함되지 않는 위치(예: `src/assets/guides/<ID>/`를 `published`일 때만 참조)와 캡처 기록(경로·시점·도구) 필드가 필요하다. 지금은 파일 경로만 본문에 적었다.
5. **구조화된 출처 필드(선택):** 스키마는 `source_urls`(URL 목록)만 있어 문서명·확인 섹션·확인일은 본문 표에 적었다. `sources: [{url, title, section, checked_at}]` 같은 필드가 있으면 출처 변경 감지(STEP 06)와 연결하기 쉽다.
6. **실습 파일 다운로드:** `docs/practice/<ID>/`의 파일을 가이드 페이지에서 내려받게 할지, 위치를 옮길지 결정 필요(현재 페이지에는 링크 버튼 없음, 경로만 텍스트로 안내).

## 7. 다른 역할에 유용한 발견 (이 PC에서 실제로 겪은 것)

- **Edge 헤드리스 최소 창 너비:** `msedge --headless --window-size=390,844`에서 페이지 `innerWidth`가 504였다(1280을 주면 1250). 390px 스크린샷은 잘린 이미지가 된다. 좁은 화면 확인은 iframe으로 감싸거나 Playwright 같은 기기 에뮬레이션을 써야 한다(E2E·스크린샷 증거를 만드는 개발·검토 담당 참고).
- **`check:render --keep` 표시(사소함, 개발 담당 참고):** `--keep`을 주면 임시 산출물이 실제로 남아 있는데도 마지막 줄이 "렌더 검사 통과: 8개 모두 렌더됨(임시 산출물 삭제)"로 나온다. 바로 앞 줄 "임시 산출물(배포 금지): <경로>"가 맞는 정보다. 콘텐츠 담당은 남은 폴더를 직접 지웠다.
- **Edge 헤드리스 간헐 멈춤:** `--dump-dom`·`--print-to-pdf`가 두 번 각각 90초·120초 동안 끝나지 않았다(남은 프로세스 없음, 원인 미확인). `--timeout=10000`과 재시도로 대응.
- **CRLF와 `git diff --check`:** Windows PowerShell 5.1 `Set-Content`(CRLF)로 쓴 파일은 저장소 설정에 따라 모든 변경 줄이 trailing whitespace로 보고된다.
- **PowerShell 5.1 스크립트 인코딩:** BOM 없는 UTF-8 스크립트는 ANSI 코드 페이지로 읽힌다(Microsoft about_Character_Encoding). 실습 `.ps1`은 모두 ASCII로 작성.
- **PowerShell 5.1 `param()` 기본값의 `$MyInvocation.MyCommand.Path`가 `$null`:** 본문에서 `$PSScriptRoot` 사용.
- **미리보기 도구:** 이 세션의 preview 도구는 상위 폴더(`AI 활용 방법/.claude/launch.json`, 설정 이름 `e2e-site`)를 써서 콘텐츠 작업 폴더의 개발 서버를 띄울 수 없었다. 실수로 한 번 `e2e-site`(포트 4399, `claude-codex-guide/dist-e2e` 제공)를 띄웠다가 즉시 중지했다. 해당 설정 파일은 고치지 않았다.

## 8. 관리자 검토 체크리스트

### 전체

- [ ] §3-1 지원 분류 기준(official / integration)에 동의하는가?
- [ ] §3-2 실습 상태 기록: `hands_on_test_status`(공통 실습 `passed`)와 `hands_on_by_tool`(`common: passed`, `claude-code: not-run`, `codex: blocked`)이 8개 글의 증거 파일·메모와 맞는가? 화면의 세 배지(공통 실습 / Claude Code 절차 / Codex 절차) 표시가 적절한가?
- [ ] §3-3 `paid_requirements: true` 해석(도구 이용료 포함)에 동의하는가?
- [ ] 실습 자료 위치(`docs/practice/<ID>/`)와 증거 파일(스크린샷·PDF 포함) 커밋을 허용하는가?
- [ ] 저장소 라이선스 미정 — 실습 스크립트·예시의 재배포 조건 결정
- [ ] 본문 끝 "참고 출처" 표에서 글마다 최소 1개 출처를 직접 열어 핵심 사실을 확인했는가? (`CONTENT_STANDARD.md` 공개 최소 기준)
- [ ] Claude Code·Codex 절차가 미실행(not-run/blocked)인 상태로 공개할지, 도구 환경에서 실행 후 공개할지 결정

### 글별 확인 포인트

- [ ] **SW-001:** 스크린샷 2장(`docs/practice/SW-001/evidence/*.png`)이 본문 설명과 맞는가 · 예시 인물·주소가 가짜임이 분명한가 · 다크 배색만 찍힌 점 수용 여부
- [ ] **AU-001:** "acceptEdits는 mv·cp를 묻지 않고 실행" 등 권한 설명이 Claude Code 권한 모드 문서와 맞는가 · 대소문자 변경 관찰(이 PC에선 바로 성공) 서술이 과장 없는가
- [ ] **DA-001:** pandas 3.0.6 관찰 4가지(기본 ParserError, 부족 필드 무경고, 열 이름 공백 유지, 줄 번호 기준 차이)가 실행 기록과 일치하는가 · 개인정보 주의 문구 충분한가
- [ ] **AI-002:** 두 도구의 스킬 위치·호출 방식 표가 문서와 맞는가 · Codex Custom Prompts deprecated 표기 확인
- [ ] **EN-001:** NIST 계수 표(정확/반올림 구분)가 B.8 원문과 맞는가 · "안전 판단에 단독 사용 금지" 문구 충분한가
- [ ] **IN-002:** 충돌 표시 해설(zdiff3)과 `git merge --abort` 경고가 git-merge 문서와 맞는가 · CRLF 실패 기록을 공개 본문에 남길지
- [ ] **AD-003:** CLAUDE.md 로드 순서·200줄 권장·AGENTS.md 처리 규칙이 memory 문서와 맞는가 · 이 저장소 자체 점검 결과(WARN 1건: CLAUDE.md가 AGENTS.md를 가져오지 않음)를 의도된 구성으로 볼지
- [ ] **CR-003:** Edge에 Chrome 헤드리스 플래그를 쓴 근거 수준(Chrome 문서 + 로컬 실행, Microsoft 문서 미확인) 수용 여부 · PDF 글꼴 배포 조건 확인 필요

## 9. 다음 작업 (제안)

1. 관리자 체크리스트 결과에 따라 문구·상태 수정.
2. Claude Code CLI·Codex CLI가 있는 환경에서 글마다 "도구 절차" 실행 → 증거 추가와 `hands_on_by_tool` 갱신(그 전까지 not-run/blocked 유지).
3. ~~개발 요청 1·3 반영 후 렌더 검사를 공식 스크립트로 교체~~ — 완료(`npm run check:render` 사용).
4. 실제 8개 문서로 검색 품질 재측정(ROLES.md §4-4, 개발 담당 평가 스크립트) — 공개 상태가 아니어서 현재 검색 인덱스에는 0개.
5. 2라운드(분야별 3개) 주제 선정.
