# 콘텐츠 담당 현황 (content/round-01)

> 기준일 2026-11-25 · 브랜치 `content/round-01` · 작업 폴더 `worktrees/content/`
> 규칙 원천: `docs/AGENT_CORE.md`, `docs/CONTENT_STANDARD.md`, `prompts/CONTENT_AUTHOR.md`
> 원격 푸시·병합·배포 없음. 모든 가이드는 `in_review`(관리자 승인 전)이며 `approved`·`published`는 0개.

## 1. 요약

| 항목 | 결과 |
|---|---|
| 1라운드 대표 가이드 | 8/8 작성 (`src/content/guides/*.mdx`) |
| 편집 상태 | **`published` 8/8** (관리자 승인 2026-11-26 — 6개는 1차 검토 권고, DA-001·EN-001은 검토 재확인 후. 공개 빌드 대상·미리보기 noindex) · `in_review` 0 (나머지 120개 `planned`) |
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
| SW-001 | 개인 포트폴리오 웹사이트 제작 (`portfolio-website`) | published | 9 | official | official | passed | not-run | blocked | `docs/practice/SW-001/evidence/` (기록 + 스크린샷 2장) |
| AU-001 | 폴더 파일 일괄 이름 변경과 드라이런 (`batch-rename-dry-run`) | published | 7 | official | official | passed | not-run | blocked | `docs/practice/AU-001/evidence/run-2026-11-25.txt` |
| DA-001 | CSV 데이터 품질 점검 (`csv-data-quality-check`) | published | 7 | integration | integration | passed | not-run | blocked | `docs/practice/DA-001/evidence/` (기록 + 보고서 예시) |
| AI-002 | 프롬프트 템플릿 라이브러리 (`prompt-template-library`) | published | 5 | official | official | passed | not-run | blocked | `docs/practice/AI-002/evidence/run-2026-11-25.txt` |
| EN-001 | 단위 변환·공학 계산 도구 (`unit-conversion-engineering-calc`) | published | 6 | integration | integration | passed | not-run | blocked | `docs/practice/EN-001/evidence/run-2026-11-25.txt` |
| IN-002 | Git 기본과 충돌 해결 (`git-basics-merge-conflicts`) | published | 9 | official | integration (11-25 변경) | passed | not-run | blocked | `docs/practice/IN-002/evidence/` (통과 기록 + CRLF 실패 기록) |
| AD-003 | CLAUDE.md 프로젝트 지침 설계 (`claude-md-project-instructions`) | published | 7 | official | official | passed | not-run | blocked | `docs/practice/AD-003/evidence/run-2026-11-25.txt` |
| CR-003 | 마크다운에서 PDF 보고서 제작 (`markdown-to-pdf-report`) | published | 6 | integration | integration | passed | not-run | blocked | `docs/practice/CR-003/evidence/` (기록 + report.pdf/html) |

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

- `official`: 결과물이 **도구의 공식 문서에 적힌 기본 기능만으로** 완성되는 경우. 예: CLAUDE.md·AGENTS.md(AD-003), 스킬(AI-002), 파일 작성(SW-001), git 작업의 Claude Code(IN-002, 개요 문서 "works directly with git"), Windows PowerShell 명령 실행(AU-001, 두 도구의 Windows 문서).
- `integration`: 핵심 처리를 **별도로 설치하는 런타임·패키지·프로그램**이 하고, 도구는 코드 작성·실행만 맡는 경우. 예: Python 스크립트(DA-001, EN-001), mistune + 브라우저 헤드리스 인쇄(CR-003), git 작업의 Codex(IN-002 — CLI 문서는 "run the tools already installed"와 Git 체크포인트 권장만 있고 Git 작업을 기능으로 설명하지 않음. 검토 C-4에 따라 2026-11-25 `official`→`integration`으로 맞춤).
- AD-003의 Codex를 `official`로 둔 근거: Codex의 기본 지침 파일은 AGENTS.md이고, CLAUDE.md는 공식 설정 `project_doc_fallback_filenames`로 읽게 할 수 있음(설정 자체는 문서 확인, CLAUDE.md 적용은 실행 미검증).

### 3-2. 실습 상태(`hands_on_test_status`·`hands_on_by_tool`) 기록

- `hands_on_test_status`는 `docs/CONTENT_STANDARD.md` 정의대로 **공통 실습(도구 없이 직접 실행한 스크립트·명령)** 결과다. 8개 모두 `passed`.
- 도구별 결과는 선택 필드 `hands_on_by_tool`(개발 `22296f5`)에 따로 적었다: 8개 모두 `common: passed`, `claude-code: not-run`, `codex: blocked`. 값은 각 글의 증거 메모 접두어(`[공통 실습 passed]`, `[Claude Code 절차 not-run]`, `[Codex 절차 blocked]`)에서 읽어 대조했고 서로 다른 글은 없었다.
- 화면은 이제 배지를 "공통 실습: 실습 통과 / Claude Code 절차: 실습 미실행 / Codex 절차: 실습 차단"으로 나눠 보여 준다(`check:render --keep`로 8개 페이지 모두 확인 후 임시 산출물 삭제). 예전 단일 배지 때의 과장 우려는 해소되었다.
- 도구 절차를 실제로 실행하면 해당 키를 `passed`/`failed`로 바꾸고, 스키마 규칙대로 `hands_on_test_evidence`에 확인 가능한 증거(파일 경로·https URL)를 추가한다.

### 3-3. `paid_requirements` — **관리자 결정(2026-11-26): 8개 모두 `false`(무료 표기)**

- 기준: 글의 실습 스크립트·명령은 무료(이 PC의 Python·PowerShell·Git·Edge 등). 화면의 '무료' 필터(`/guides/?paid=free`)가 이 값을 쓰므로 8개 모두 '무료'에 나온다.
- 각 글 30초 요약에 **비용(무료 범위)** 줄을 넣었다: 그 글에서 무료로 되는 범위 1문장 + 도구 이용 조건 1문장(Claude Code는 Pro·Max·Ultra·Team·Enterprise 또는 Console 계정 필요, 무료 claude.ai 플랜 미포함 / Codex CLI는 요금 안내의 Plus($20/월) 이상 항목, Free·Go는 데스크톱 앱 "subject to rollout" — 2026-11-25 확인한 Claude Code Advanced setup·Codex Pricing 문서). 이 두 출처가 없던 글에는 `source_urls`와 본문 출처 표에 추가했다.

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
8. **쉬운 말 쓰기 검사(2026-11-29, 선택 — 총괄 판단, 7번은 아래 날짜 검사 요청):** `docs/CONTENT_STANDARD.md` '쉬운 말 쓰기'를 돕는 경고. ① 규칙을 정한 뒤 새로 만든 글의 30초 요약 첫 항목이 '한 줄로:'인지 ② 선행 지식 항목이 용어 사전 이름·가이드 제목과 맞는지(사전 형식 확정 뒤). 자세한 목록은 아래 '용어 사전 1차 목록'.
9. **용어 자동 설명의 잘못 잡기(2026-11-29, 용어 사전 60개를 쓰며 확인):** 한글은 낱말 경계가 없어 글자 일치만으로 잡으면 다른 낱말 속에서도 잡힌다. ① '로그'는 '프로그램'·'로그인' 안에 들어 있다(공개 글 23개에 '프로그램'이 나옴) — 앞 글자가 한글이면 잡지 않는 규칙 제안(뒤의 조사 '로그를'은 허용) ② '셸'은 '파워셸'(PowerShell의 별칭) 안에도 있다 — 긴 표기를 먼저 맞추기 ③ 'API'와 'API 키', 'JSON'과 'JSON-RPC', 'Model Context Protocol' 속 'context'처럼 겹치는 표기는 긴 쪽 우선 ④ '예외'는 '일부 예외만'처럼 일상 뜻으로도 쓰인다(뜻 구분은 자동으로 못 하므로, 첫 등장이 일상 뜻인 글은 사람이 확인) ⑤ 항목 사이 표기 겹침·관련 가이드 실재 검사가 아직 `check:content`에 없어, 이번 60개는 콘텐츠 담당이 따로 스크립트로 확인했다(겹침 0).
10. **선행 지식과 본문 '전제'의 맞춤 검사(2026-11-29, 3라운드 검토 공통 지적):** frontmatter `prerequisites`의 항목 하나가 30초 요약 '- **전제:**' 줄에서 빠진 글이 넷(EN-005·IN-015·AD-008·CR-010 — 검토 반영으로 고침) 있었다. `check:content`가 항목마다 ① 괄호 앞 핵심어(예: '해시', 'Python') 또는 ② 항목에 든 가이드 ID(예: EN-007)가 '전제' 줄에 있는지 보고, 없으면 **경고**(오류 아님)를 내 주면 좋다. 콘텐츠 담당이 이 규칙을 스크립트로 흉내 내 보니 공개 글 27개에서도 한 개 이상 걸렸다 — 대부분 '전제' 줄이 항목을 풀어 쓴 경우라(예: 'Git 기본' ↔ 'Git으로 커밋해 본 적'), 처음에는 새 글(in_review)에만 경고하거나, 문자열 비교 대신 '항목에 든 가이드 ID와 용어 사전 표기만' 보는 약한 규칙이 알맞아 보인다. 규칙이 정해지면 공개 글은 콘텐츠 담당이 맞춘다.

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

- [ ] §3-1 지원 분류 기준(official / integration)에 동의하는가? — 검토 C-4에 따라 IN-002의 Codex를 `integration`으로 바꿨다. "Git은 개발 기본 도구로 본다"를 기준에 추가하기로 하면 `official`로 되돌린다.
- [ ] §3-2 실습 상태 기록: `hands_on_test_status`(공통 실습 `passed`)와 `hands_on_by_tool`(`common: passed`, `claude-code: not-run`, `codex: blocked`)이 8개 글의 증거 파일·메모와 맞는가? 화면의 세 배지(공통 실습 / Claude Code 절차 / Codex 절차) 표시가 적절한가?
- [x] §3-3 비용 표기 — **결정(2026-11-26): `paid_requirements: false`, 무료 범위 안내** → 8개 반영 완료(§11)
- [ ] 실습 자료 위치(`docs/practice/<ID>/`)와 증거 파일(스크린샷·PDF 포함) 커밋을 허용하는가?
- [x] 라이선스 — **결정(2026-11-26): 가이드 글 CC BY 4.0, 실습 자료(`docs/practice/**`) MIT.** `docs/CONTENT_LICENSE.md`, `docs/practice/LICENSE` 추가, 8개 `license_notes`·본문 반영(§12). 사이트 자체 소스 코드 라이선스는 이 결정 범위 밖
- [x] 출처 직접 확인 기록 — **결정(2026-11-26): 관리자 본인의 직접 확인 대신 검토 담당의 출처 대조(`docs/reviews/2026-11-25-round01.md` §3)를 근거로 삼음**. 승인 글 변경 이력에 이 근거를 적음
- [x] 도구 절차 미실행 상태 공개 — **결정(2026-11-26): `claude-code: not-run`, `codex: blocked` 그대로 공개**. 본문 '실행 결과 검증' 표와 화면 배지(공통 실습 통과 / Claude Code 절차 미실행 / Codex 절차 차단)가 이 상태를 보여 주는 것을 렌더 산출물로 확인(§11)
- [x] 승인 — **결정(2026-11-26): 검토 권고를 따름.** SW-001·AU-001·AI-002·IN-002·AD-003·CR-003 → `approved`(`approved_by: '관리자'`, `approved_at: 2026-11-26`). DA-001·EN-001은 검토 재확인(2026-11-26, '승인 가능') 후 승인되어 `published`(§13). `published`는 라이선스 결정 후 총괄 지시로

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

## 10. 검토 반영 (2026-11-25, 보고서 `docs/reviews/2026-11-25-round01.md`, 검토 브랜치 `82293ce`)

브랜치 따라잡기: `git merge --ff-only feature/step02-prototype` 빨리 감기 성공(→ `f3eb393`). 보고서 요약: 치명·높음 0, 중간 2(DA-001·EN-001), 낮음 8.

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| DA-001 M-1 (출력 캡처 시 중단, 종료 코드 1이 데이터 오류와 구분 안 됨) | **고침** | `csv_quality.py`: 출력의 `—` 제거, `_safe_stdio()`(인코딩은 그대로, 표시 못 하는 문자는 `?`), 종료 코드 0 정상·1 데이터 ERROR·2 인수 오류·3 실행 오류(파일 없음·스키마 JSON 오류·내부 예외). 단위 테스트 4개 추가(15개). 본문 성공 기준·환경 안내·자동화 안내·검증 표·흔한 오류 정정 | 실행기 4-2단계: cp949 캡처에서 문제 데이터 종료 코드 1·요약 줄 정상, 없는 파일 종료 코드 3 |
| EN-001 M-1 (lbf 응력 명령 캡처 시 중단, 안내가 원인을 잘못 짚음) | **고침** | `unitcalc.py`: `—` 제거, `_safe_stdio()`, 숫자 아닌 값도 입력 오류 2, 내부 예외 3. 단위 테스트 2개 추가(19개). 본문 환경 안내(깨짐 → 중단·원인 `—`)·성공 기준·검증 표·흔한 오류 정정 | 실행기 2-2단계: cp949 캡처에서 lbf 응력 종료 코드 0, 숫자 아닌 값 종료 코드 2 |
| C-1 (Python 실행기 6개가 캡처 시 첫 줄에서 중단) | **고침** | 실행기 6개와 출력하는 도구 8개(`check_instructions`·`validate_skills`·`csv_quality`·`make_samples`·`unitcalc`·`check_site`·`check_pdf`·`build_pdf`)에 `_safe_stdio()` 추가, 출력 문자열의 `—`를 `-`로. 6개 글 증거 메모에 재실행 기록 추가 | `PYTHONUTF8`·`PYTHONIOENCODING` 없이 `cmd /c "python run_practice.py --save > 파일 2>&1"`(로캘 cp949)로 6개 모두 passed, 증거 갱신 |
| SW-001 L-1 ("문제 6종" → 5종) | **고침** | 증거 메모·검증 표를 "5종(기대값 6개)"으로 | 렌더 검사 |
| AU-001 L-1 (`acceptEdits`의 `rm`) | **고침** | 권한 모드 문서 재확인(2026-11-25): 작업 폴더 안 `mkdir·touch·rm·rmdir·mv·cp·sed` 자동 승인(Bash 명령 기준) → 본문·차이 표·출처 표 보강 | 출처 재확인 |
| AI-002 L-1 (Custom Prompts 자리표시자) | **고침** | 차이 표를 "`$1`~`$9`, `$ARGUMENTS`, 이름 자리표시자 `$FILE` 등(`KEY=value`), `$$`"로 | 출처(작성 시 읽은 `.md` 원문)와 대조 |
| IN-002 L-1 (CRLF 함정 조건) | **고침** | 환경 구성에 "연습 저장소에만 `merge.conflictStyle zdiff3`, `core.autocrlf false`", 흔한 오류 진단에 "`core.autocrlf` false·`.gitattributes` 정규화 없음 조건, 기본값 true에서는 안 나타남(검토 재현)", 증거 메모에 조건 표기 | 렌더 검사 |
| AD-003 L-1 (Codex 확인 명령 섞임) | **고침** | 문서 명령 그대로 3줄(요약, `--cd subdir` + "Show which…", `--cd services/payments` + "List the instruction sources…")로 정정, 읽기 전용 권장은 "문서 예시에 없는 조합, 실행 미검증"으로 표시 | 출처(작성 시 읽은 원문)와 대조 |
| AD-003 L-2 (일반화 2곳) | **고침** | "작업 폴더 또는 그 위 폴더에 CLAUDE.md·.claude/CLAUDE.md·CLAUDE.local.md가 있으면", "시작 시 로드되는 CLAUDE.md는 4 MiB 초과 시 건너뜀(하위 폴더·경로별 규칙은 더 작은 파일당 한도)" — 검토가 적은 "넘으면 앞부분만"은 작성자가 원문에서 직접 확인하지 못해 넣지 않음 | 출처 대조 |
| CR-003 L-1 (xeCJK 조건) | **고침** | Pandoc 매뉴얼 재확인: `CJKmainfont` 지정 시 xelatex→xeCJK, lualatex→luatexja | 출처 재확인 |
| CR-003 미확인 (mistune 문서 판 번호) | **보류(사실 확인됨)** | 작성 시 연 페이지 제목이 "How to Use Mistune - Mistune 3.4.0 documentation"이었음. `applicability` 문구 유지 | — |
| C-4 (IN-002 Codex 분류 일관성) | **고침** | Codex `official` → `integration`(§3-1 기준과 일치). 관리자가 "Git=기본 도구" 기준을 정하면 되돌릴 수 있게 §8에 적음 | check:content·렌더 |
| C-2 (`paid_requirements` 해석) | **보류(관리자 결정)** | §8 체크리스트에 보고서 근거·선택지 기록 | — |
| C-3 (도구 절차 미실행 공개 여부) | **보류(관리자 결정)** | §8 체크리스트에 보고서 근거 기록 | — |
| 참고: EN-001 atm 계수 | **보류** | 검토 담당이 NIST B.8에서 1.013 25 E+05(정확)를 확인했으나 작성자는 직접 확인하지 않아 본문의 "확인하지 않음" 문구 유지 | — |
| 참고: 글 사이 반복 문단(§7) | **보류** | 결함 아님. 공통 안내 페이지로 모으는 것은 다음 라운드 제안 | — |

**작성자가 추가로 찾아 고친 것:** DA-001 "흔한 오류" 표의 `﻿order_id` 예시에 실제 BOM 문자(U+FEFF, 보이지 않음)가 들어가 화면에 "`order_id`처럼 보임"으로만 표시되던 결함 → 글자 그대로 `﻿order_id`가 보이게 수정. SW-001 실행기의 Edge 헤드리스 호출에 시간 초과 재시도(시도당 60초, 3회) 추가 — 재실행 중 스크린샷 단계가 한 번 90초 멈췄음(인코딩과 무관, §7의 간헐 멈춤).

**참고 관찰:** 이 작성 세션의 셸은 기본으로 `PYTHONIOENCODING=utf-8:surrogateescape`를 설정하고 있었다. 작성 당시 실행기가 `PYTHONUTF8=1`과 이 변수 아래에서 돌아 cp949 문제가 드러나지 않았던 이유다. 재검증은 두 변수를 모두 지운 상태에서 했다.

**검사 (2026-11-25, 검토 반영 후):** `npm run check:content` 오류 0·경고 0, `npm run check:render` 8개 렌더, `npm run build` 통과(공개 문서 0개, 비공개 노출 0건), `npx astro check` 106 files · 0 errors · 0 warnings. 반영 중 SW-001 변경 이력 문장의 작은따옴표가 YAML을 깨뜨려 `check:content`가 빌드를 막은 것을 확인하고 고쳤다. `npm run lint`·`npm run test`·`npm run e2e`는 이번 변경(가이드·실습 스크립트만)에서 다시 돌리지 않았다.

## 11. 관리자 1라운드 결정 반영 (2026-11-26, 결정 원문 `docs/STATUS.md` 승인 기록 '1라운드 관리자 결정')

| 결정 | 반영 |
|---|---|
| ① 비용: 무료 표기 + 무료 범위 안내 | 8개 `paid_requirements: false`. 30초 요약의 '전제'에서 비용 문구를 빼고 **비용(무료 범위)** 줄 추가. 요금 조건 출처(Claude Code Advanced setup, Codex Pricing — 2026-11-25 확인)가 없던 7개 글에 출처 추가(AD-003은 이미 있음) |
| ② 도구 절차 상태 그대로 공개 | 바꿀 것 없음. `hands_on_by_tool { common: passed, claude-code: not-run, codex: blocked }`·본문 검증 표 유지. 렌더 산출물에서 IN-002(승인)·DA-001(검토 중) 배지 확인 |
| ③ 라이선스 | 결정 대기 — `license_notes` 변경 없음 |
| ④ 승인 | 6개 `approved`, `approved_by: '관리자'`, `approved_at: 2026-11-26`, 변경 이력에 승인 근거(검토 보고서) 기록. DA-001·EN-001 `in_review` 유지. `published` 없음 |

공통: `content_updated_at: 2026-11-26`(본문 수정), 변경 이력 '관리자 결정 반영' 1줄. 따라잡기: `git merge --ff-only feature/step02-prototype` → `2bd0cc8`.

**검사 (2026-11-26 01시 KST 실행):**

| 명령 | 결과 |
|---|---|
| `node scripts/check-content.mjs` (기본, 기준일 = 오늘 UTC 2026-11-25) | **오류 8건 → 빌드 차단**: `content_updated_at 2026-11-26`이 기준일보다 미래(`date-in-future`). 실행 시각이 KST 11-26 01시 = UTC 11-25 16시였기 때문 |
| `node scripts/check-content.mjs --today 2026-11-26` | 오류 0·경고 0 |
| `npm run check:render` | 8개 렌더 `{"approved":6,"in_review":2}` |
| `npm run build`와 같은 단계(`check-content --today 2026-11-26` → `astro build` → `build-search-index` → `write-deploy-files` → `verify-build --allow-local-site`) | 통과. 빌드된 가이드 페이지 0개(published 없음), 비공개 노출 0건 |
| `npx astro check` | 109 files · 0 errors · 0 warnings |

**주의 — `npm run build`는 KST 09:00(UTC 날짜가 11-26으로 바뀜) 전까지 위 날짜 검사로 실패한다.** 날짜를 UTC에 맞춰 11-25로 적으면 결정 기록(11-26)과 어긋나므로 실제 날짜를 유지했다. **개발 요청 7:** 날짜 검사의 기준일을 UTC 대신 프로젝트 시간대(Asia/Seoul) 또는 '오늘 + 1일 허용'으로 바꾸기 — 한국 시간 00~09시에 작업하면 같은 문제가 반복된다.

## 12. 라이선스 결정 반영과 공개 전환 (2026-11-26, 기록 `docs/STATUS.md` 통합 `0390a56`)

| 항목 | 반영 |
|---|---|
| 실습 자료 라이선스 | `docs/practice/LICENSE` — MIT 전문, `Copyright (c) 2026 Claude Code × Codex 활용 가이드 운영자`(실명·이메일 없음) |
| 글 라이선스 안내 | `docs/CONTENT_LICENSE.md` — CC BY 4.0 이름·공식 링크, 허락 범위와 조건 요약(공식 요약 페이지 2026-11-26 확인), 출처 표기 예시 2개, "인용한 외부 문서 내용은 각 문서의 라이선스를 따름", 실습 결과물에 들어간 글꼴은 대상 아님. 콘텐츠 로더가 읽지 않도록 `src/content/guides/` 밖에 둠 |
| 8개 글 | `license_notes`의 '미정' 줄 → "글: CC BY 4.0 · 실습 자료(docs/practice/<ID>/): MIT · 인용 외부 문서는 각 라이선스". 본문 '안전·개인정보·라이선스' 절의 '미정' 문장 교체, '참고 출처와 변경 이력' 절 끝(변경 이력 줄 앞)에 라이선스 한 줄. 변경 이력 '라이선스 결정 반영' |
| 공개 전환 | SW-001·AU-001·AI-002·IN-002·AD-003·CR-003 `approved` → **`published`**(`approved_by: '관리자'`, `approved_at: 2026-11-26` 유지), 변경 이력 '공개 빌드 대상(미리보기 배포, noindex)'. DA-001·EN-001 `in_review` 유지 |

브랜치: 통합 `0390a56`(문서 기록만)은 이 브랜치와 갈라져 있어 받지 않았다(총괄 안내대로).

**검사 (2026-11-26 01:19 KST):**

| 명령 | 결과 |
|---|---|
| `node scripts/check-content.mjs` (기본, 기준일 UTC 2026-11-25) | 오류 8건 → 빌드 차단 — §11과 같은 `content_updated_at 2026-11-26` 미래 날짜 판정(KST 09:00 전) |
| `node scripts/check-content.mjs --today 2026-11-26` | 오류 0 · 경고 0 |
| `npm run check:render` | 8개 렌더 `{"published":6,"in_review":2}` |
| `npm run build`와 같은 단계(`check-content --today 2026-11-26` → `astro build` → `build-search-index` → `write-deploy-files` → `verify-build --allow-local-site`) | 통과. **가이드 페이지 6개, 검색 인덱스 페이지 6개**, 사이트맵 주소 21개, noindex 페이지 12개, 색인 정책 "공개 전(모든 페이지 noindex)", 비공개 문서 노출 0건, 비밀 키 0건, dist 파일 88개. `dist/guides/`에 6개 slug만 있음(DA-001·EN-001 없음) |
| `npx astro check` | 109 files · 0 errors · 0 warnings |

`npm run build` 자체는 KST 09:00 이후(또는 개발 요청 7 반영 후) 다시 돌려 통과를 확인해야 한다.

## 13. DA-001·EN-001 승인·공개 전환 (2026-11-26)

- 근거: 검토 재확인 `docs/reviews/2026-11-25-round01.md` '재확인(2026-11-26)'(검토 `1390148`) — DA-001·EN-001 M-1 '해결', 두 글 '승인 가능', 새 결함 없음. 관리자 결정 ④(검토 권고를 따른다) 적용 기록: 통합 `docs/STATUS.md`(`9ad1034`).
- 브랜치: `git merge --no-edit feature/step02-prototype`(통합 `7d3cc11`) → 병합 커밋 `4c3413b`, 충돌 없음(문서·검토 보고서만 변경).
- 반영: 두 글 `editorial_status: 'published'`, `approved_by: '관리자'`, `approved_at: 2026-11-26`, 변경 이력 '관리자 승인 - 근거: 검토 재확인(2026-11-26 …)'·'공개 빌드 대상(미리보기 배포, noindex)'. 날짜는 바꾸지 않음.
- 결과: **8/8 `published`**.

**검사 (2026-11-26 01:57 KST):**

| 명령 | 결과 |
|---|---|
| `npm run check:content` (기본, 기준일 UTC 2026-11-25) | 오류 8건 → 빌드 차단(`content_updated_at 2026-11-26` 미래 날짜 판정, §11·§12와 같은 원인) |
| `node scripts/check-content.mjs --today 2026-11-26` | 오류 0 · 경고 0 |
| `npm run check:render` | `{"published":8}` 8개 모두 렌더 |
| `npm run build` | **날짜 검사에서 차단**(위와 같은 8건). 개발 담당이 한국 시간 기준으로 고치는 중(총괄 안내) — 날짜는 바꾸지 않고 기록만 함 |
| `npm run build`와 같은 단계(`check-content --today 2026-11-26` → `astro build` → `build-search-index` → `write-deploy-files` → `verify-build --allow-local-site`) | 통과. **가이드 페이지 8개, 검색 인덱스 페이지 8개**, 사이트맵 주소 23개, noindex 페이지 12개, 색인 정책 "공개 전(모든 페이지 noindex)", 비공개 노출 0건, 비밀 키 0건, dist 파일 93개 |
| `npx astro check` | 109 files · 0 errors · 0 warnings |

## 14. 2라운드 진행 (브랜치 `content/round-02`, 2026-11-26 시작)

- 배정: 총괄(사용자 지시 2026-11-26) — 남은 120개를 한 건씩 작성·공개. 분야 순서 SW → AU → DA → AI → EN → IN → AD → CR, 2라운드는 분야별 3건·난이도 혼합, 이 PC 무료 환경에서 실습 검증 가능한 주제 우선.
- 브랜치: 통합 `feature/step02-prototype` `984dae8`(1라운드 `99300a0`까지 포함 확인)에서 `content/round-02` 생성, `npm install` 정상.
- 개발 요청 7(날짜 기준 시간대)은 해결됨: `check:content`가 "기준일 2026-11-26 (Asia/Seoul)"로 표시.

| 순번 | ID | 제목 | 난이도 | 상태 | 공통 실습 | Claude Code | Codex | 출처 URL | 증거 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | SW-006 | REST API 설계·구현·테스트 (`rest-api-design-test`) | 중급 | **published** | passed | not-run | blocked | 12 | `docs/practice/SW-006/evidence/run-2026-11-26.txt` |
| 2 | AU-011 | 로컬 파일 인덱스와 검색 (`local-file-index-search`) | 고급 | **published** | passed | not-run | blocked | 9 | `docs/practice/AU-011/evidence/run-2026-11-26.txt` |
| 3 | DA-015 | A/B 실험 해석 기초 (`ab-test-interpretation`) | 전문가 | **published** | passed | not-run | blocked | 12 | `docs/practice/DA-015/evidence/run-2026-11-26.txt` |
| 4 | AI-006 | 검색·답변 품질 평가셋 (`retrieval-answer-eval-set`) | 중급 | **published** | passed | not-run | blocked | 12 | `docs/practice/AI-006/evidence/run-2026-11-26.txt` |
| 5 | EN-004 | 실험 센서 로그 분석 (`sensor-log-analysis`) | 입문 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 9 | `docs/practice/EN-004/evidence/run-2026-11-26.txt` |
| 6 | IN-012 | DB 스키마·마이그레이션 (`sqlite-schema-migrations`) | 고급 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 8 | `docs/practice/IN-012/evidence/run-2026-11-26.txt` |
| 7 | AD-013 | Git worktree 병렬 작업 (`git-worktree-parallel-agents`) | 전문가 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 8 | `docs/practice/AD-013/evidence/run-2026-11-26.txt` |
| 8 | CR-005 | 접근성 높은 문서 템플릿 (`accessible-document-template`) | 중급 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 7 | `docs/practice/CR-005/evidence/run-2026-11-26.txt` |
| 9 | SW-015 | 버그 재현·자동 테스트 작성 (`bug-reproduction-bisect-tests`) | 전문가 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 9 | `docs/practice/SW-015/evidence/run-2026-11-26.txt` |
| 10 | AU-007 | 허용된 웹페이지의 데이터 수집 (`polite-web-collection-robots`) | 중급 | **published**(통합 `ffd9f5c`) | passed | not-run | blocked | 14 | `docs/practice/AU-007/evidence/run-2026-11-26.txt` |
| 11 | DA-010 | 분류 모델 베이스라인 구축 (`classification-baseline-dummy-cv`) | 고급 | **published**(통합 `12822e7`) | passed | not-run | blocked | 10 | `docs/practice/DA-010/evidence/run-2026-11-26.txt` |
| 12 | AI-012 | MCP 서버 기초 구현 (`mcp-server-stdio-basics`) | 고급 | **published**(통합 `12822e7`) | passed | not-run | blocked | 16 | `docs/practice/AI-012/evidence/run-2026-11-26.txt` |
| 13 | EN-007 | STL 메시 유효성 검사 (`stl-mesh-validity-check`) | 중급 | **published**(통합 `12822e7`) | passed | not-run | blocked | 9 | `docs/practice/EN-007/evidence/run-2026-11-26.txt` |
| 14 | IN-006 | 환경 변수와 비밀정보 관리 (`env-vars-secrets-management`) | 중급 | **published**(통합 `12822e7`) | passed | not-run | blocked | 15 | `docs/practice/IN-006/evidence/run-2026-11-26.txt` |
| 15 | AD-009 | Claude Code Hooks 활용 (`claude-code-hooks-guard-audit`) | 고급 | **published**(통합 `12822e7`) | passed | not-run | blocked | 7 | `docs/practice/AD-009/evidence/run-2026-11-26.txt` |
| 16 | CR-016 | 문서 링크·일관성 자동 감사 (`docs-link-consistency-audit`) | 전문가 | **published**(통합 `12822e7`) | passed | not-run | blocked | 17 | `docs/practice/CR-016/evidence/run-2026-11-26.txt` |
| 17 | SW-010 | 전자상거래 데모(결제 모의) (`ecommerce-mock-payment-idempotency`) | 고급 | **published**(통합 `fa215ed`까지 받아 옴) | passed | not-run | blocked | 12 | `docs/practice/SW-010/evidence/run-2026-11-26.txt` |
| 18 | AU-016 | 안전한 자동 백업·복원 검사 (`safe-backup-restore-verification`) | 전문가 | **published**(통합 `fa215ed`까지 받아 옴) | passed | not-run | blocked | 13 | `docs/practice/AU-016/evidence/run-2026-11-29.txt` |
| 19 | DA-005 | 공정 품질 관리도 분석 (`control-chart-spc-weco`) | 중급 | **published**(통합 `fa215ed`까지 받아 옴) | passed | not-run | blocked | 9 | `docs/practice/DA-005/evidence/run-2026-11-29.txt` |
| 20 | AI-014 | LLM API 예산·요청 제한 (`llm-api-budget-rate-limit`) | 전문가 | **published**(통합 `fa215ed`까지 받아 옴) | passed | not-run | blocked | 8 | `docs/practice/AI-014/evidence/run-2026-11-29.txt` |
| 21 | EN-009 | FEA 해석 결과 후처리 (`fea-results-postprocessing-gci`) | 고급 | **published**(통합 `fa215ed`까지 받아 옴) | passed | not-run | blocked | 7 | `docs/practice/EN-009/evidence/run-2026-11-29.txt` |
| 22 | IN-001 | Windows 개발 환경 초기 구성 (`windows-dev-environment-check`) | 입문 | in_review | passed | not-run | blocked | 12 | `docs/practice/IN-001/evidence/run-2026-11-29.txt` |
| 23 | AD-007 | 권한·샌드박스·승인 정책 (`permission-sandbox-approval-check`) | 중급 | in_review | passed | not-run | blocked | 5 | `docs/practice/AD-007/evidence/run-2026-11-29.txt` |
| 24 | CR-011 | 한국어·영어 기술 문서 현지화 (`ko-en-doc-localization-check`) | 고급 | in_review | passed | not-run | blocked | 13 | `docs/practice/CR-011/evidence/run-2026-11-29.txt` |

### SW-006 기록

- 선정 이유: 1라운드 SW-001이 입문이라 중급으로 섞음. Node.js 26 내장 모듈(`node:http`, `node:test`, 전역 `fetch`)만으로 이 PC에서 끝까지 검증 가능, 외부 패키지·계정 불필요.
- 출처(2026-11-26 직접 확인 12개): Node v26.13.1 Test runner·Globals·Net, RFC 9110·5789·7396·9457, OpenAPI 3.1.1, Claude Code permission-modes·setup, Codex agent-approvals-security·pricing.
- 실습: `node run_practice.mjs --save` → 테스트 17개 통과(실패 0), 시연 8개 요청(201·422·200·415·200·405+Allow·204·404), **의도적 결함 사본**(405의 Allow 헤더 제거)에서 테스트 1개 실패로 검출. `npx eslint docs/practice/SW-006` 오류 0.
- 설계 판단: 오류는 RFC 9457 problem+json, 404·405·415 등은 `about:blank`(title = 상태 문구), 필드별 `errors`가 붙는 검증 오류만 `/problems/validation-error` 유형(서버가 그 주소에 HTML 설명 제공). PATCH는 RFC 5789에 맞춰 `application/merge-patch+json`(RFC 7396)만 받음.
- 도구 지원 분류: 두 도구 `integration`(서버·테스트 실행은 별도 설치한 Node.js — 1라운드 §3-1 기준과 같음).
- 확인 못 한 것: Claude Code 절차(not-run, CLI 없음) / Codex 절차(blocked, 미설치) / **Codex 샌드박스가 127.0.0.1 루프백 연결을 허용하는지**(검증 필요로 본문 표시) / `--allowedTools "Bash(node --test)"` 패턴 적용 예는 실행 안 함 / 응답 본문의 JSON Schema 검사는 외부 패키지가 필요해 다루지 않음.
- 검사: `npm run check:content` 오류 0·경고 0(문서 9개) · `npm run check:render` 9개 렌더 · `npm run build` 통과(공개 8개만 빌드, SW-006은 in_review라 제외) · `npx astro check` 149 files 0 errors · `npm run lint` 통과.

### AU-011 기록

- 선정 이유: SW-006(중급)·1라운드 AU-001(입문)과 난이도를 섞어 **고급**. Python 표준 라이브러리 `sqlite3`(SQLite 3.50.4, FTS5 trigram 포함)만으로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 7개): SQLite FTS5(trigram·unicode61·문자열 규칙·rank·snippet), Python 3.14 sqlite3(자리표시자)·os(walk 가지치기·st_mtime_ns), Claude Code permission-modes·setup, Codex agent-approvals-security·pricing.
- 핵심 발견(실행으로 확인): FTS5 기본 토크나이저는 `예산`으로 "예산안을"을 못 찾음, trigram도 **3글자 미만은 MATCH 불가**(문서 문구와 일치) → 2글자 이하 검색어는 LIKE 전체 훑기로 보완하는 설계.
- 실습: `python run_practice.py --save` → 단위 테스트 8개 통과, 표본 시연 7단계, 3,000개 파일(첫 색인 29.9초, 변경 없는 재색인 0.6초, 3글자 검색 평균 3.1 ms·2글자 25.6 ms — 이 PC 참고 수치), 출력 캡처(cp949) 중단 없음.
- 작성 중 발견·수정: ① SQLite 연결 미종료로 Windows에서 DB 파일 잠김(WinError 32, 실패 경로 포함) ② 색인되지 않는 `path` 열로 FTS 행 삭제 → 3,000개 첫 색인 79초, `rowid`로 바꿔 29.9초. 따옴표 없는 검색어의 FTS5 오류 3종(`fts5: syntax error near ""`, `no such column: body`, `unterminated string`)도 재현해 본문에 실음. PowerShell 5.1 확인 명령은 실제 실행으로 따옴표 문제를 확인해 고침.
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: Claude Code 절차(not-run) / Codex 절차(blocked) / **Codex 샌드박스에서 작업 폴더 밖 문서 폴더 읽기 허용 여부**(검증 필요) / FTS5·trigram이 없는 Python 환경의 오류 문구 / 2글자 검색용 bigram 색인(미구현) / 예약 작업 등록(시스템 설정 변경이라 미실행).
- 검사: `npm run check:content` 오류 0·경고 0(문서 10개) · `npm run check:render` 10개 렌더 · `npm run build` 통과(공개 8개만 빌드) · `npx astro check` 149 files 0 errors · `npm run lint` 통과.

### SW-006 검토 반영 (보고서 `docs/reviews/2026-11-26-round02-SW-006.md`, 검토 `a40ad23` — '승인 가능', 낮음 4)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| L-1 PATCH 415에 `Accept-Patch` 없음 | **고침** | RFC 5789 재확인("Such a response SHOULD include an Accept-Patch response header"). PATCH 415에 `Accept-Patch: application/merge-patch+json`, 테스트에 헤더 검사 추가, `openapi.json` PATCH 415에 헤더 문서화, 결함 사본 대상에 추가(2종), 본문 근거 행·흔한 오류 표·체크리스트 반영 | 테스트 통과, 결함 사본(Accept-Patch 제거)에서 `ℹ fail 1` |
| L-2 문제 유형 상대 URI | **고침(본문)** | RFC 9457 재확인(상대 URI는 혼란 가능, 절대 URI RECOMMENDED). '문제 유형 설계'에 "로컬 실습이라 상대 URI, 실제 서비스는 `https://<도메인>/problems/validation-error`" 추가. 코드는 그대로 | 렌더 |
| L-3 완성 결과물 일부 생략 | **고침** | 시연 출력 전체(9개 요청, 본문 줄 포함)를 증거 파일에서 그대로 옮김 — "시각 값만 `…`로 줄임"으로 명시 | 증거와 대조(스크립트로 옮김) |
| L-4 HEAD 미지원·성공 기준 6 | **고침(구현)** | RFC 9110 9.1(GET·HEAD 지원 MUST)·9.3.2(HEAD 본문 금지) 재확인. GET 경로에서 HEAD를 받아 같은 헤더(`Content-Length` 포함)만 보냄, `Allow`를 `GET, HEAD, POST`·`GET, HEAD, PATCH, DELETE`로. HEAD 테스트 추가, `openapi.json`에 head 작업 2개(계약 시험 7개 작업). 성공 기준 6을 "작업마다 문서 예시 요청이 문서에 적힌 상태 코드 중 하나로 응답(모든 경우를 검사하지는 않음)"으로 정정. `OPTIONS`는 다루지 않음을 '하지 못하는 것'에 명시 | HEAD 테스트 통과, 시연에서 `HEAD` 200 `content-length: 156`·본문 없음 |

- 재실행: `node run_practice.mjs --save` → 테스트 18개 통과(실패 0), 시연 9개 요청, 결함 사본 2종 모두 검출 → `docs/practice/SW-006/evidence/run-2026-11-26.txt` 갱신(개인 경로 0건). `npx eslint docs/practice/SW-006` 오류 0.
- 검사: `npm run check:content` 0·0, `npm run check:render` 10개, `npm run build` 통과(공개 8개), `npx astro check` 0 errors, `npm run lint` 통과. 상태는 `in_review` 유지.

### AU-011 검토 반영 (보고서 `docs/reviews/2026-11-26-round02-AU-011.md`, 검토 `c7dbd1b` — '수정 후 승인', 중간 2·낮음 3)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| M-1 디렉터리 연결(junction)을 따라가 폴더 밖 파일 색인 | **고침** | 이 PC에서 `os.walk`가 심볼릭 링크와 달리 연결로는 내려감을 재확인. 폴더마다 `os.lstat`으로 심볼릭 링크·연결(`os.path.isjunction`)이면 가지치기(안쪽을 가리켜도 고리 때문에 따라가지 않음), 그 밖의 재분석 지점은 `realpath`가 루트 안일 때만. 파일도 `lstat`으로 링크면 건너뜀. '건너뜀(링크·연결 N)'과 경로 표시 | 시험 `test_junctions_are_not_followed`(밖을 가리키는 연결 + 자기 자신 연결 → 밖 내용 0건, 파일 5개 1번씩). 결함 사본(링크 검사 제거)에서 실패 `0 != 2`. 시연 출력에 `docs/바로가기 \| 링크·연결 폴더라 따라가지 않음`, `search 외부비밀토큰` 0건 |
| M-2 파일 하나의 읽기 오류로 전체 실패 | **고침** | 파일마다 `OSError`를 잡아 건너뛰고 상대 경로·이유를 남김, 폴더 읽기 오류는 `os.walk(onerror=…)`로 받음. 끝에 '건너뜀 N개'(크기·바이너리·링크·읽기 오류 내역)와 처음 10개 목록, 종료 코드 0. 이미 색인된 파일이 읽기 오류면 예전 색인 유지(본문 성공 기준 7에 명시) | 시험 `test_locked_file_is_skipped_and_reported`(`msvcrt.locking` 잠금 → 종료 코드 0·'건너뜀 3개'·경로와 `PermissionError`, 풀리면 1개만 추가, 갱신 중 잠기면 예전 색인 유지). 결함 사본(처리 제거)에서 실패 |
| L-1 '숨김'이 점 폴더만 | **고침(코드+본문)** | Windows 숨김 속성(`st_file_attributes & FILE_ATTRIBUTE_HIDDEN`) 폴더도 제외. 본문은 "점(.)으로 시작하는 폴더·Windows 숨김 속성 폴더"로 구분해 적음 | 시험 `test_hidden_attribute_folder_is_skipped`(`attrib +h`) |
| L-2 단일 트랜잭션·진행 표시 없음 | **고침(코드+본문)** | `--commit-every`(기본 500)마다 저장·진행 알림(표준 오류). 본문 '고급'에 끊긴 직후는 일부만 색인된 상태이고 삭제 반영은 마지막에 한다는 점, 다시 실행하면 남은 파일만 읽는다는 점을 적음 | 시험 `test_interrupted_index_keeps_committed_part`(두 번째 저장 직후 끊김 → 4개 남음 → 다시 실행 1개 추가). 3,000개 실행에서 진행 알림 6줄 |
| L-3 성능 수치 편차 | **고침(본문+실행기)** | 실행기가 첫 색인 3회(새 DB)·재색인 3회·검색 5회를 범위·중앙값으로 기록. 본문 표에 이번 값과 이전 값(작성 29.9초·검토 36.6초/47.2 ms)을 함께 적음. **새로 확인:** 파일을 만든 직후 첫 색인 11.8초, 같은 파일로 새 DB 색인 1.2초, SQLite 없이 새 파일을 읽기만 해도 처음 11.0초·다시 0.5초 → 이 PC에서는 '새 파일 첫 접근 비용'이 첫 색인 시간의 대부분(원인은 확인 안 함, 본문에 그대로 적음) | 증거 파일 4단계 |

- 본문 안전 약속: '안전' 절을 "지정한 폴더 안의 파일을 읽기만 하고 고치지 않음, 링크·연결은 따라가지 않음(디렉터리 연결로 시험), 하드 링크는 구별 못 함, 파일·폴더 심볼릭 링크는 권한 문제로 시험 못 함"으로 바꿈. 30초 요약·성공 기준(6·7·8 추가, 1·5 수정)·작업 흐름·원리('폴더 범위', '읽기 오류')·중급·흔한 오류 표 2행·실행 결과 검증 표·출처 표(os 항목 보강, os.path·mklink 추가 → 출처 9개) 갱신. changelog·증거 메모 추가.
- 실행기 결함도 고침: 하위 프로세스 출력의 `\r\n`이 증거 파일에서 `\r\r\n`이 되던 문제(이전 커밋에도 있었음) → 줄끝 정리 후 LF로 저장.
- 재실행: `python run_practice.py --save` → 단위 테스트 13개 통과(건너뜀 0), 시연(연결·잠긴 파일 포함) 기대값 일치, 결함 사본 2종 검출, 3,000개 반복 측정, cp949 캡처 중단 없음 → `docs/practice/AU-011/evidence/run-2026-11-26.txt` 갱신(개인 경로 0건, CR 0).
- 확인 못 한 것: 파일·폴더 심볼릭 링크(`os.symlink`가 WinError 1314, 권한 없음 — not-run) / 하드 링크(구별 불가, 한계로 본문 명시) / 260자 넘는 경로·네트워크 드라이브·수만 개 파일 / 첫 접근 비용의 원인.
- 검사: `npm run check:content` 0·0(문서 10개), `npm run check:render` 10개, `npm run build` 통과(공개 8개), `npx astro check` 0 errors, `npm run lint` 통과. 상태는 `in_review` 유지.

### SW-006 승인·공개 전환 (2026-11-26)

- 근거: 사용자 승인 "고친 뒤 공개"(2026-11-26, 총괄 전달) · 검토 재확인 `docs/reviews/2026-11-26-round02-SW-006.md` '재확인' 절(review/step02 `78864e8`, `16eb793` 대상) — 낮음 4건 해결, 새 결함 없음, 최종 권고 '승인 가능'. `16eb793` 이후 SW-006 글·실습 자료 변경 없음(`git diff 16eb793 HEAD` 확인).
- 반영: `editorial_status: 'published'`, `approved_by: '관리자'`, `approved_at: 2026-11-26`, 변경 이력 '관리자 승인(…) - 근거: 검토 재확인(…)'·'공개 빌드 대상(미리보기 배포, noindex)', 본문 끝 변경 이력 줄을 '관리자 승인·공개'로 갱신. 날짜는 바꾸지 않음. 1라운드(§13)와 같은 방식.
- 커밋: SW-006 파일과 이 기록만 담은 별도 커밋. AU-011 검토 반영은 그 앞의 `09de378`(in_review, 공개 빌드에 안 들어감).
- 검사: `npm run check:content` 0·0(문서 10개) · `npm run check:render` 10개(`{"published":9,"in_review":1}`) · `npm run build` 통과 — 가이드 페이지 9개·검색 인덱스 9개, `dist/guides/rest-api-design-test/` 생성, AU-011 페이지 없음, 비공개 노출 0건 · `npx astro check` 0 errors · `npm run lint` 통과.
- 결과: 공개 **9개**(1라운드 8 + SW-006), 검토 중 1개(AU-011).

### 1라운드 8개 본문 변경 이력 덧붙임 (`6f11bfd`, 2026-11-26)

- 지시: 총괄(2026-11-26) — 기존 줄 '2026-11-25 1라운드 초안 작성(검토 대기, 관리자 승인 전).'은 그날 기준으로 맞는 이력이므로 지우거나 고치지 않고, 그 뒤 이력을 덧붙임.
- 반영: 8개 글 본문 끝 줄에 "2026-11-25 검토(`docs/reviews/2026-11-25-round01.md`) 지적 반영. 2026-11-26 관리자 결정 반영(무료 표기와 무료로 되는 범위 안내), 검토 보고서를 근거로 관리자 승인, 라이선스 반영(글 CC BY 4.0, 실습 자료 MIT), 공개."를 이어 적음. DA-001·EN-001은 "검토 재확인('승인 가능') 뒤 관리자 승인"으로 구분(각 글의 frontmatter changelog와 일치). frontmatter changelog에 같은 내용 1건씩 추가, 본문 내용 변경 없음.
- 커밋: 8개 파일만(`src/content/guides/{SW-001,AU-001,DA-001,AI-002,EN-001,IN-002,AD-003,CR-003}.mdx`). 검사: `check:content` 0·0, `check:render` 10개, `build` 가이드 9개.

### DA-015 기록

- 선정 이유: 2라운드 SW-006(중급)·AU-011(고급)과 섞어 **전문가**(백로그 DA-015 'A/B 실험 해석 기초', 계획 난이도 전문가). Python 표준 라이브러리만으로 끝까지 검증 가능하고, 이 PC의 scipy 1.18.1로 교차 확인 가능.
- 출처(2026-11-26 직접 확인 12개): NIST/SEMATECH e-Handbook 7.3.3(합동 비율 z 검정, 작은 표본은 Fisher 정확 검정 — 신뢰구간·표본 크기 공식은 이 절에 없음), Python 3.14 statistics(`NormalDist`)·math(`erfc`)·random(재현성 보장 범위, `binomialvariate` 3.12), SciPy v1.18.0 `chi2_contingency`(기본 Yates 보정)·`chisquare`, Fabijan 외 KDD 2019(SRM 정의·영향, 판정 기준값은 초록에 없음), Johari 외 arXiv 1512.04922(제목은 'Always Valid Inference' — 'Peeking at A/B Tests'(KDD 2017)와 다른 글이라 실제 제목으로 인용), Claude Code permission-modes·setup, Codex agent-approvals-security·pricing.
- 실습: `python run_practice.py --save` → 단위 테스트 17개 통과(scipy 교차 확인 3개 포함, 건너뜀 0), 표본 데이터 4종(정상 0·기록 결함 4·작은 표본 0·배정 누수 4), 표본 크기(14,751·3,841명), 시뮬레이션(A/A 거짓 양성률 1번 5.5% → 20번 24.8%, 검정력 79.5%, 신뢰구간 포함률 94.9%), scipy와 p값 일치(Yates 기본값은 0.0064991로 다름), 결함 사본 3종(단측 p값·SRM 끄기·중복 미합침) 모두 검출, cp949 캡처 중단 없음.
- 설계 판단: 검정은 합동 비율(NIST), 구간은 그룹별 분산(Wald — 출처 공식이 없어 시뮬레이션 포함률로 확인), p값은 `erfc`(`1 − cdf`는 z≈8.3에서 0.0), SRM 기준 0.001은 이 가이드의 기본값으로 명시, 신뢰 점검 실패는 종료 코드 4로 해석 중단, 표본 데이터는 재현성이 보장되는 `random()`만 사용.
- 작성 중 발견·수정: 시뮬레이션 출력의 "그중 …"이 실제로는 전체 대비 비율이라 표현 정정, 그룹 이름 뒤 조사 문제("B가") 정정, 본문의 "z≈26에서 0.0"을 실측(8.3)으로 정정, `--expected-ratio`를 본문에 적었는데 시험이 없어 90:10 시험 추가.
- 눈여겨볼 결과: `small.csv`(진짜 B 12% > A 10%, 그룹당 약 300명, 시드 7은 결과를 보기 전에 정함)가 반대 방향으로 유의(-5.95%p, p=0.025). 같은 규모 시뮬레이션의 검정력 12.6%, 방향이 반대인 유의 판정 0.4% — 드문 경우임을 본문에 그대로 적음.
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: Claude Code 절차(not-run) / Codex 절차(blocked) / **Codex 샌드박스의 임시 폴더 쓰기 허용 여부**(검증 필요) / scipy 설치 명령(이미 설치돼 실행 안 함) / scipy 없는 환경에서 교차 확인 시험이 건너뛰어지는지(코드상 `skipIf`, 실행 안 함) / 연속형 지표·세 그룹 이상·순차 검정(범위 밖).
- 검사: `npm run check:content` 오류 0·경고 0(문서 11개) · `npm run check:render` 11개(`{"published":9,"in_review":2}`) · `npm run build` 통과(공개 9개, DA-015는 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### AU-011 재확인 반영 (`761fd82`, 보고서 재확인 절 review/step02 `ed8f8d0` — 최종 '승인 가능', 새 낮음 1)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| R-1 필요한 Python 버전(3.12 이상) 미기재 | **고침(본문+코드)** | `external_dependencies`·`applicability`·30초 요약 '전제'·'Windows 환경 구성'에 "Python 3.12 이상(디렉터리 연결을 알아보는 `os.path.isjunction`이 3.12에서 추가)"과 이유를 적음. `findex.py`는 시작할 때 3.12 미만이면 `입력 오류: Python 3.12 이상이 필요합니다(지금 3.x)…`, 종료 코드 2로 DB를 만들기 전에 멈춤. 흔한 오류 표에 1행 | 단위 테스트 `test_old_python_is_refused_with_reason`(필요 버전을 높여 지금 Python을 '낮은 버전'으로 흉내 → 종료 코드 2, DB 파일 없음). 이 PC에 3.11이 없어 실제 낮은 버전 실행은 못 함 |
| (스스로 찾음) 실행기의 f-string 안 역슬래시 | **고침** | `run_practice.py`의 `f"{re.sub(r' · [\d.]+ ms', …)}"`는 3.12부터 허용되는 문법이라 3.11에서 구문 오류 → 밖으로 뺌. `findex.py`·`test_findex.py`·`sample_corpus.py`에는 같은 문법 없음(스크립트로 확인) | 실행기 재실행 |

- 재실행: `python run_practice.py --save` → 단위 테스트 **14개** 통과(건너뜀 0), 나머지 기대값 일치 → 증거 갱신. 이번 실행은 PC가 느려 첫 색인 24.9초·같은 파일 새 DB 2.8~3.0초·읽기만 18.2→0.7초. 본문 성능 표·문장을 증거 값으로 다시 맞추고, 검토 재실행 수치(첫 색인 2.1~19.4초 등)도 함께 적음.
- 검사: `check:content` 0·0(문서 11개), `check:render` 11개, `build` 가이드 9개. 상태 `in_review` 유지. 커밋은 AU-011 파일만.

### AI-006 기록

- 선정 이유: 2라운드 SW 중급·AU 고급·DA 전문가와 섞어 **중급**(백로그 AI-006 '검색·답변 품질 평가셋'). LLM API 없이 이 PC에서 끝까지 검증할 수 있음(가상 답 파일로 채점), scikit-learn 1.9.1로 교차 확인 가능.
- 출처(2026-11-26 직접 확인 12개): Anthropic 'Define success criteria and build evaluations'(예외적인 경우 포함, 자동 채점), Elasticsearch Ranking evaluation API(P@k·R@k·MRR·DCG), scikit-learn 1.9.1 `ndcg_score`, SQLite FTS5 5.1.1 `bm25()`(k1·b — IDF 식은 그림이라 미확인), Hugging Face evaluate `squad/compute_score.py`(SQuAD v1.1 공식 평가 스크립트), SQuAD arXiv 초록, Python unicodedata·locale(`getencoding` 3.11), Claude Code·Codex 문서 4개. **접속 실패:** IR 교과서(nlp.stanford.edu, 연결 거부), TREC-8 QA 보고서 PDF(글자 추출 불가) → 위 문서로 대체.
- 실습: `python run_practice.py --save` → 단위 테스트 13개 통과(건너뜀 0), recall@3 낱말 0.684·두 글자 조각 0.947(정규화 끄면 0.895), q15(바꿔 말하기)는 두 검색기 모두 놓침, nDCG가 scikit-learn과 일치(무작위 200개, 최대 차이 2.2e-16), 답 채점 A EM 90.0·B EM 0.0(낱말 F1 37.4, 글자 F1 48.7), 회귀 게이트(문서 d07 '비밀번호→패스워드' 뒤 recall·MRR·nDCG −0.053 → 종료 코드 1), 결함 사본 3종 검출, cp949 캡처 중단 없음.
- 눈여겨볼 결과: 낱말 겹침 F1이 **틀린 짧은 답**(A q05 '주 3회', 0.50)을 **맞는 긴 답**(B q05, 0.33)보다 높게 줌 → 본문에 지표 한계로 적음. 정규화를 꺼도 전각 ＶＰＮ 질문(q09)은 '프로그램' 조각으로 우연히 찾음 → 그대로 적음.
- 작성 중 발견·수정: 시험의 틀린 가정 3개(q09 놓침 예상, BM25 짧은 문서 우선, '연차휴가' 변경이 회귀를 낼 것)를 실행으로 바로잡음.
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: Claude Code 절차(not-run) / Codex 절차(blocked) / **Codex 샌드박스의 임시 폴더 쓰기 허용 여부**(검증 필요) / Python 3.11 이하 실행 / scikit-learn 없는 환경에서 교차 확인 시험이 건너뛰어지는지(코드상 `skipIf`) / 임베딩 검색·LLM 채점(범위 밖).
- 검사: `npm run check:content` 오류 0·경고 0(문서 12개) · `npm run check:render` 12개(`{"published":9,"in_review":3}`) · `npm run build` 통과(공개 9개, AI-006은 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### DA-015 검토 반영 (`412fc8f`, 보고서 `docs/reviews/2026-11-26-round02-DA-015.md`, review/step02 `ef89b95` — '승인 가능', 낮음 5)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| L-1 "시드 7은 결과를 보기 전에 정한 값" | **고침(본문+실행기)** | 저장소로 확인할 수 없는 주장이라 "드문 경우를 보여 주는 예"로 읽게 바꾸고, 작성 순서는 확인 불가라고 명시. 실행기가 시드 1~3,000 전수 조사 | 반대 방향 유의 7개(0.23%): 7, 20, 212, 772, 957, 1366, 1792 — 검토 결과와 같음 |
| L-2 체크리스트의 신뢰구간 "최소·최대" | **고침** | "데이터와 잘 맞는 범위, 되풀이하면 95%의 경우 진짜 차이를 담음(하한·상한 보장 아님), 아래 끝의 사업상 의미는 따로 판단" | 렌더 |
| L-3 시뮬레이션 몬테카를로 오차 | **고침(코드+본문)** | `simulate`가 95% 오차(±)를 함께 출력(`mc_error`), 실행기를 20,000회로. 대표 수치 10번 엿보기 17.2% → 18.8% ±0.5%p(2,000회면 17.2% ±1.7%p도 함께 보임) | 시험 추가. **새로 보인 것:** Wald 구간 포함률 94.6% ±0.3%p로 95%보다 조금 낮음 → 본문에 그대로 |
| L-4 검정·구간 판정 경계 사례 | **고침(코드+본문)** | 판정이 엇갈리면 '주의' 출력, 어느 쪽으로도 단정하지 않는 해석 | 검토 재현 사례(25:75, A 80/1,000·B 300/3,000)를 시험으로 |
| L-5 Codex 요금 문장 | **고침(DA-015만)** | 요금 안내 원문 확인(2026-11-26): 맨 위 "Free, Go, Plus, Pro, Business, Edu, or Enterprise plan"에 Codex 포함, Free·Go 항목은 데스크톱 앱만, CLI는 Plus 항목("on the web, in the CLI, in the IDE extension, and on iOS")부터, API 키는 API 요금 → 그대로 적음 | — |

- 재실행: 단위 테스트 19개 통과, 기대값 모두 일치(passed). 총괄이 diff 대조·재실행 확인(2026-11-26, passed). 상태 `in_review`.
- **남은 공통 문제:** 예전 Codex 요금 문장("Codex CLI는 요금 안내에서 Plus($20/월) 이상 항목")이 SW-006·AU-011(공개·검토 중)과 1라운드 공개 글에 남아 있음. 한꺼번에 고칠지 총괄 결정 필요.

### AI-006 검토 반영 (`1356ae4`, 보고서 `docs/reviews/2026-11-26-round02-AI-006.md`, review/step02 `69ca1ca` — '수정 후 승인', 중간 1·낮음 3)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| M-1 평가셋 누수 | **고침(코드+데이터+본문)** | 평가셋을 `qa_dev.jsonl`(개발용 20)·`qa_holdout.jsonl`(보고용 9, 검색 결과를 보기 전에 작성하고 이후 바꾸지 않음)로 분리, `evaluate/answers/gate --set`. `--synonyms`와 일부러 만든 나쁜 예 `synonyms_from_dev.json`(q15 문구 그대로)으로 누수 시연. 요청문을 "평가 문항 문구를 규칙으로 옮기지 않음, 개발용·보고용 결과를 따로, 보고용은 마지막에 한 번"으로 바꾸고, "점수를 평가셋에 맞추면 개선이 아니다"와 보고용 게이트 운영 규칙을 적음 | 개발용 recall 0.947→1.000·MRR 0.921→0.974, 보고용은 recall 1.000·MRR 0.792 그대로. 보고용은 원래 recall 1.000이라 '나빠지지 않음'만 보인다는 한계도 본문에 적음 |
| L-1 정규화 범위 | **고침(코드+설명)** | 공식 스크립트의 `string.punctuation`(ASCII 문장부호·기호)과 유니코드 문장부호(P 범주)를 함께 지움, 설명도 실제대로 | 시험: `$100`→`100`, `1+1`→`11`, `「주 2회」…`→`주 2회`. 표본 점수는 그대로(A EM 90.0, B EM 0.0) |
| L-2 빠진 답이 정답으로 채점 | **고침** | 답 파일에 없는 문항은 0점, 출력에 "0점으로 채점: q17" | 시험(q17 줄 삭제 → EM 0) |
| L-3 Codex 요금 문장 | **고침(AI-006만)** | DA-015 L-5와 같은 문장 | — |

- 재실행: 단위 테스트 16개 통과(건너뜀 0), 기대값 모두 일치(passed). `check:content` 0·0, `check:render` 12개, `build` 공개 9개. 상태 `in_review`.

### EN-004 기록

- 선정 이유: 2라운드 SW 중급·AU 고급·DA 전문가·AI 중급과 섞어 **입문**(백로그 EN-004 '실험 센서 로그 분석'). 하드웨어 없이 만들어 낸 로그로 이 PC에서 끝까지 검증 가능, 표준 라이브러리만.
- 출처(2026-11-26 직접 확인 9개): NIST/SEMATECH e-Handbook 1.3.5.17(수정 Z 점수 0.6745·MAD, Iglewicz·Hoaglin 3.5), Python 3.14 datetime(`fromisoformat` 3.11 확장, 시간대 섞임 `TypeError`)·statistics·locale, SciPy v1.18.0 `median_abs_deviation`(scale=1.0, "normal"), Claude Code·Codex 문서 4개. Codex 요금 문장은 DA-015 L-5와 같은 새 문장.
- 실습: `python run_practice.py --save` → 단위 테스트 8개 통과(건너뜀 0), 넣은 문제(거꾸로 1·중복 2·빠진 구간 1곳 5개·포화 4·튀는 값 3) 모두 찾고 넣지 않은 것은 안 잡음, `--strict` 종료 코드 1, 창 크기 비교(11→14개, 21→4개, 31·61→3개), 결함 사본 3종(0.6745 빼기·포화 끄기·기준 간격 평균) 검출, cp949 캡처 중단 없음.
- 작성 중 발견·수정: 처음 기본 창 11에서 헛경보 11개 → 창을 비교해 기본값 31로. 이 값은 실습 표본으로 고른 것이라 본문에 "내 데이터에서는 다시 확인"과 판정 기준을 한 데이터에 맞추는 위험을 적음(AI-006 평가셋 누수와 같은 원리).
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: 실제 센서·보드(하드웨어 없음, not-run) / Claude Code 절차(not-run) / Codex 절차(blocked) / Codex 샌드박스의 임시 폴더 쓰기(검증 필요) / Python 3.10 이하 / 큰 창에서 튀는 값을 놓치는 경우(시험 안 함).
- 검사: `npm run check:content` 오류 0·경고 0(문서 13개) · `npm run check:render` 13개 · `npm run build` 통과(공개 9개, EN-004는 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### AU-011·DA-015 승인·공개 전환 (2026-11-26)

- 근거: 사용자 승인 "둘 다 공개"(2026-11-26, 총괄 전달).
  - AU-011: 검토 재확인 review/step02 `ed8f8d0` '승인 가능' + R-1 반영 `761fd82`(총괄 확인).
  - DA-015: 검토 review/step02 `ef89b95` '승인 가능' + 낮음 5건 반영 `412fc8f`(총괄이 diff 대조·재실행 passed).
  - 두 글 모두 그 커밋 이후 글·실습 자료 변경 없음(`git diff` 확인).
- 반영: `editorial_status: 'published'`, `approved_by: '관리자'`, `approved_at: 2026-11-26`, 변경 이력 '관리자 승인(…) - 근거: …'·'공개 빌드 대상(미리보기 배포, noindex)', 본문 끝 변경 이력 줄은 기존 문장을 두고 '관리자 승인·공개'를 덧붙임(검토 대기 표시만 뗌). 날짜는 바꾸지 않음.
- 커밋: 두 글과 이 기록만. AI-006(`1356ae4`)·EN-004(`0130e8b`)는 그 앞 커밋이며 in_review라 공개 빌드에 안 들어감.
- 참고: AU-011 본문의 Codex 요금 문장은 아직 예전 문장(DA-015 L-5 이전 형식) — 공통 정정은 총괄 결정 대기.

### IN-012 기록

- 선정 이유: 2라운드 중급·고급·전문가·중급·입문 다음이라 **고급**(백로그 IN-012 'DB 스키마·마이그레이션'). Python 표준 라이브러리와 내장 SQLite 3.50.4만으로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 8개): SQLite ALTER TABLE(ADD COLUMN 제약, 8절 다시 만들기 절차와 순서 경고)·PRAGMA(user_version)·Transaction, Python 3.14 sqlite3(executescript의 LEGACY 암묵 COMMIT, isolation_level, autocommit 3.12, backup), Claude Code·Codex 문서 4개. **문서에서 못 찾은 것:** 스키마 변경을 되돌릴 수 있다는 명시 문장, RENAME/DROP COLUMN 도입 버전 → 앞의 것은 실행으로 확인, 뒤의 것은 본문에 쓰지 않음.
- 실습: `python run_practice.py --save` → 단위 테스트 8개 통과, 시연(상태·드라이런·--to 2·나머지·다시 실행·중간 실패 되돌림·외래 키 위반 되돌림·적용한 파일 변경 거부) 기대값 일치, 결함 사본 3종 검출, cp949 캡처 중단 없음.
- 눈여겨볼 결과: 연결을 기본(LEGACY)으로 연 결함 사본을 직접 돌리니, 실패한 파일의 `audit_log` 표와 1행이 남고 버전은 4 그대로, ROLLBACK은 `cannot rollback - no transaction is active`(종료 코드 3) → 본문 '함정'과 흔한 오류 표에 그대로. `PRAGMA foreign_keys`는 트랜잭션 안에서 바꿔도 그대로(실행 확인), 행이 있는 표에 기본값 없는 NOT NULL 열 추가는 `Cannot add a NOT NULL column with default value NULL`, 빈 표는 오류 없음(실행 확인).
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: Python 3.11 이하 안내(낮은 버전 없음, not-run) / Claude Code 절차(not-run) / Codex 절차(blocked) / Codex 샌드박스의 임시 폴더 쓰기(검증 필요) / 큰 표 다시 만들기 시간·동시 적용 잠금·다른 DB(범위 밖).
- 검사: `npm run check:content` 오류 0·경고 0(문서 14개) · `npm run check:render` 14개 · `npm run build` 통과(공개 11개, IN-012는 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### EN-004 검토 반영 (`89e32f1`, 보고서 `docs/reviews/2026-11-26-round02-EN-004.md`, review/step02 `0ff375c` — '수정 후 승인', 중간 1·낮음 1)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| M-1 두 점 선형 보정의 전제 | **고침(코드+본문)** | "그 범위에서 센서가 직선일 때만 맞음", 휘는 센서는 제조사 표·식(Steinhart-Hart 등)이나 여러 점 보정 안내, 검토의 NTC 계산 예(+21.8°C)는 '검토 보고서의 계산'으로 표시. 확인 방법으로 `--check 원시값:기준값`·`--check-tol` 추가(보정에 쓰지 않은 기준점 차이, 초과면 문제로 셈), 체크리스트·흔한 오류 표 | 시험 2개 추가(10개): 실습 센서 50°C 점 +0.02°C 통과, 가상의 휘는 센서 −16.71°C 초과·`--strict` 종료 코드 1 |
| L-1 끓는 물 기준점의 기압 | **고침(본문)** | 끓는점은 표준 대기압일 때 100°C, 기압이 낮으면 낮아짐, 얼음물은 얼음·물이 함께, 가능하면 기준 온도계 | — |

- 원문으로 확인하지 못한 것: 서미스터 식의 제조사 원문(TDK 응용 노트 PDF는 받았지만 글자 추출 불가, Vishay·TDK 제품 페이지 404, MKS 노트 인증서 오류), 기압별 끓는점 자료(USGS 404, Britannica 403) → 식·수치는 본문에 싣지 않고 그 사실을 적음.
- 재실행: 단위 테스트 10개 통과, 기대값 모두 일치(passed). `check:content` 0·0, `check:render` 14개. 상태 `in_review`.
- AI-006 재확인(review/step02 `8769bf8`·`27b7345`) '승인 가능' — 새 낮음 1건(보고용 평가셋이 이미 만점이라 누수 시연의 대비가 약함)은 선택 사항이라 **그대로 둠**(본문에 그 한계를 이미 적어 둠).

### AD-013 기록

- 선정 이유: 2라운드 중급·고급·전문가·중급·입문·고급 다음이라 **전문가**(백로그 AD-013 'Git worktree 병렬 작업'). Claude Code·Codex CLI 없이도 Git 2.56.0으로 worktree 규칙과 병합 사전 점검을 이 PC에서 검증 가능.
- 출처(2026-11-26 직접 확인 8개): git-worktree(2.56.0 판: --force, REFS 공유 규칙, remove·prune·lock, worktreeConfig), git-merge-tree(2.52.0 판: --write-tree는 작업 트리·인덱스를 건드리지 않음, 충돌 시 종료 코드 1, 출력 형식), Claude Code worktrees·common-workflows(`claude --worktree`, 환경 준비, `.worktreeinclude`, `-p`는 정리 안 함), Codex Worktrees(`$CODEX_HOME/worktrees`, detached HEAD, 한 브랜치 한 곳), Codex 보안·요금, Claude Code 설정.
- 도구 지원 분류: 두 도구 `official`(Claude Code는 `--worktree`, Codex는 데스크톱 앱이 worktree를 관리한다고 문서가 설명). 실습 자체는 Git·Python.
- 실습: `python run_practice.py --save` → 단위 테스트 7개 통과, 같은 브랜치 두 번 거부(`already used by worktree`), stash 공유, `wtplan.py`가 각각은 충돌 없는 세 브랜치 중 task-a·task-b의 둘씩 충돌을 미리 찾음(점검 전후 참조·status 같음), 충돌 없는 것부터 병합 뒤 task-b 재점검 충돌, remove 거부·prune, 결함 사본 2종 검출, cp949 캡처 중단 없음. 실습은 사용자 Git 설정을 읽지 않게 격리(`GIT_CONFIG_GLOBAL` 빈 파일, `GIT_CONFIG_NOSYSTEM=1`).
- 확인 못 한 것: `claude --worktree`(not-run) / Codex 앱의 worktree(blocked, 검증 필요) / `merge-tree --write-tree`가 들어온 Git 버전(문서에 없음) / 서브모듈·큰 저장소.
- 검사: `npm run check:content` 오류 0·경고 0(문서 15개) · `npm run check:render` 15개 · `npm run build` 통과(공개 11개, AD-013은 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### AI-006 승인·공개 전환 (2026-11-26)

- 근거: 사용자 승인 "승인하고 공개"(2026-11-26, 총괄 전달) · 검토 재확인 review/step02 `8769bf8`·`27b7345` '승인 가능'. `1356ae4` 이후 AI-006 글·실습 자료 변경 없음(`git diff` 확인).
- 재확인의 선택 낮음 1건(보고용 평가셋이 이미 만점이라 누수 시연의 대비가 약함)은 총괄 지시대로 손대지 않음(고쳐 둔 변경 없음).
- 반영: `editorial_status: 'published'`, `approved_by: '관리자'`, `approved_at: 2026-11-26`, 변경 이력 '관리자 승인(…) - 근거: …'·'공개 빌드 대상(미리보기 배포, noindex)', 본문 끝 변경 이력 줄에 '관리자 승인·공개'를 덧붙임(검토 대기 표시만 뗌). 날짜는 바꾸지 않음.
- 커밋: AI-006 파일과 이 기록만. 그 앞의 IN-012(`92cc7d8`)·EN-004 수정(`89e32f1`)·AD-013(`9c76482`)은 in_review라 공개 빌드에 안 들어감.

### IN-012 검토 반영 (`0c7a0b8`, 보고서 `docs/reviews/2026-11-26-round02-IN-012.md`, review/step02 `989b6f8` — '수정 후 승인', 중간 2·낮음 3)

| 항목 | 처리 | 내용 | 확인 |
|---|---|---|---|
| M-1 읽기 명령이 DB를 바꿈·없는 경로에 새 DB | **고침** | `status`·`up --dry-run`은 `file:…?mode=ro`(uri=True)로 열기, 없는 `--db`는 입력 오류(새 DB는 `up --create`), 기록 표는 첫 적용 트랜잭션 안에서 | 시험: 관리한 적 없는 DB의 파일 해시 그대로·기록 표 없음, 읽기 전용 연결의 쓰기는 `readonly` 오류, 없는 경로는 파일을 만들지 않음. 실행기에서도 status·드라이런 뒤 해시 같음 |
| M-2 표 다시 만들기 3·8·9단계 누락 | **고침(본문+예제+코드)** | ALTER TABLE 8절 원문(3·8·9단계)을 다시 확인해 본문을 12단계로, `0001`에 인덱스·트리거·뷰를 넣고 `0004`가 다시 만듦, 도구가 파일 실행 전후로 사라진 인덱스·트리거·뷰(직접 `drop`하지 않은 것)를 찾아 거부·되돌림 | 시험: 다시 만든 뒤 3개 존재·트리거 동작, 8·9단계를 뺀 `0004`는 "사라짐: index customers_name, trigger customers_email_lower"로 거부 |
| L-1 파일 안 COMMIT | **고침** | 문장 단위(`sqlite3.complete_statement`)로 나눠 첫 낱말이 BEGIN·COMMIT·END·ROLLBACK·SAVEPOINT·RELEASE면 입력 오류(트리거 본문 제외) | 시험·시연(종료 코드 2) |
| L-2 SQLite 자체 되돌림 | **고침** | `in_transaction`일 때만 ROLLBACK, 실패(1)로 보고 | 시험·시연(`INSERT OR ROLLBACK`, 종료 코드 1) |
| L-3 백업 복원과 저널 | **고침(코드+본문)** | `restore --from`: `-wal`·`-shm`·`-journal`이 남아 있으면 거부, `Connection.backup()`으로 복원. 'How To Corrupt' 문서 1.2·1.3·1.4절 원문 확인 후 본문에 | 시험·시연(저널 남으면 종료 코드 2, 복원 뒤 버전 2) |

- 결함 사본 5종(LEGACY·외래 키 점검·체크섬·status에서 기록 표 만들기(고치기 전 동작)·사라진 객체 검사) 모두 검출. 처음 넣은 '읽기 전용으로 열지 않기' 사본은 기록 표 생성을 이미 옮긴 뒤라 시험을 통과해 버려(이중 안전장치라 결함이 드러나지 않음) 고치기 전 동작을 되살리는 사본으로 바꿈.
- 재실행: 단위 테스트 14개 통과(passed). `check:content` 0·0, `check:render` 15개. 상태 `in_review`.

### CR-005 기록 (2라운드 첫 순환 마지막)

- 선정 이유: 2라운드 중급·고급·전문가·중급·입문·고급·전문가 다음이라 **중급**(백로그 CR-005 '접근성 높은 문서 템플릿'). 표준 라이브러리만으로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 7개): WCAG 2.2(W3C 권고안 2024-12-12: 성공 기준 1.1.1·1.3.1·1.4.3·2.4.2·2.4.4·3.1.1, 대비·상대 휘도(0.04045, 2021년 5월 전 0.03928)·큰 글자 정의), Python html.parser·locale, Claude Code·Codex 문서 4개.
- 실습: `python run_practice.py --save` → 단위 테스트 10개 통과, 템플릿 오류 0·권고 0, 나쁜 예 오류 5·권고 4, 회색 대비 표(#767676 4.54 통과·#777777 4.48 미달), 결함 사본 3종 검출(alt 검사 빼기 사본은 failure가 아니라 error로 실패 — 시험이 잡은 것은 같음), cp949 캡처 중단 없음.
- 설계 판단: 기계적으로 판단할 수 있는 것만 '오류'(lang·title·alt 속성·대비·빈 링크), 맥락이 필요한 것은 '권고'(제목 단계·"여기" 링크·th 없는 표·파일 이름 alt). 인라인 style만 읽고 `<style>`·외부 CSS·CJK 큰 글자 환산은 하지 않음을 본문에 명시.
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: 화면 낭독기로 실제 듣기(not-run) / Claude Code 절차(not-run) / Codex 절차(blocked) / HTML에서 만든 PDF의 접근성(범위 밖).
- 검사: `npm run check:content` 오류 0·경고 0(문서 16개) · `npm run check:render` 16개 · `npm run build` 통과(공개 12개, CR-005는 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.
- **2라운드 첫 순환 완료:** SW-006·AU-011·DA-015·AI-006·EN-004·IN-012·AD-013·CR-005 8건(공개 4: SW-006·AU-011·DA-015·AI-006, 검토 중 4: EN-004·IN-012·AD-013·CR-005).

### 검토 반영·재확인 기록 (2026-11-26, 2라운드 첫 순환 뒤)

| 글 | 커밋 | 검토 | 처리 요약 | 상태 |
|---|---|---|---|---|
| EN-004 | `89e32f1` | review/step02 `0ff375c` 수정 후 승인 → 재확인 `b0d84a9` **승인 가능** | 두 점 보정의 선형 조건·`--check` 기준점 확인·끓는점 기압 조건 | in_review(승인 대기) |
| IN-012 | `0c7a0b8` | review/step02 `989b6f8` 수정 후 승인 → 재확인 `137a197` **승인 가능** | 읽기 전용 status·드라이런, 12단계와 인덱스·트리거·뷰, 트랜잭션 문 거부, 자체 되돌림, restore | in_review(승인 대기) |
| AD-013 | `2ebcf2c` | review/step02 `cd83aec` 수정 후 승인(중간 2·낮음 1) → 재확인 **승인 가능**(총괄 전달, 2026-11-26) | remove가 무시된 파일을 지움(재현)·`status --ignored`, detached 커밋은 지운 뒤 reflog에 없고 `fsck --lost-found`로만 되살림(재현)·브랜치 먼저, 잠긴 worktree는 unlock 뒤 remove(재현), `wtplan.py --cleanup` 추가, 시험 11개 | in_review(승인 대기) |
| CR-005 | `c70e791` | review/step02 `03f81f9` 수정 후 승인(중간 2·낮음 1) → 재확인 **승인 가능**(총괄 전달, 2026-11-26) | 물려받은 색 계산·한쪽만 지정 권고(대비 정의 주석 4)·읽지 못한 색 '확인 불가'·rgba/hsl·알파 합성, 링크 이름(이미지 alt H30·aria-labelledby·aria-hidden, accname 1.2 초안 순서), lang 형식·본문 한글인데 ko 아님(kr = 카누리어, IANA), `edge_cases.html`, 시험 14개 | in_review(승인 대기) |
| SW-015 | `c0a8bd6` | review/step02 `73158ec` **승인 가능**(낮음 1) → L-1 반영 | 판정 스크립트의 불러오기 단계 예외는 종류를 가리지 않고 125, 재현 단계 예외만 1. 시험에 NameError(125)·재현 중 예외(1), 결함 사본 '일부 예외만 125' 추가(3종 검출), 증거 재생성으로 바뀐 커밋 해시를 본문에 반영 | in_review |
| AU-007 | `e895ee5` | review/step02 `27a3a30` **승인 가능**(낮음 1) → L-1 반영 | 3.14.7 robotparser가 이름 일부만 겹치는 그룹을 * 보다 먼저 씀(재현: collector 그룹·Crawl-delay 9 사용) → `select_group_lines`로 이름이 같은 그룹만 남김. 자기 점검 12개·시험 9개·결함 사본 5종 | in_review |
| DA-010 | `1b8f932` | review/step02 `5e635e8` **승인 가능**(낮음 3) → 반영 | L-1 순열 검정도 표와 같은 겹(5겹 × 3회, 원래 점수 = 표의 평균, 기본 순열 100회), L-2 무한대 특성은 입력 오류(2), L-3 NumPy·SciPy의 Python 3.12 요건·SciPy 판·판 고정 설치 명령. 참고 중 순열 횟수 부족 차단·UndefinedMetricWarning만 숨김·± 뜻·ID 열 안내도 반영 | in_review |
| AI-012 | `f551c5d` | review/step02 `ed92ff4` **수정 후 승인**(중간 1·낮음 2) → 반영 | M-1 처리하지 못한 예외에서 서버가 죽음(읽을 수 없는 메모·서로게이트·깊은 중첩) → 도구 실패는 isError, CallToolRequest 형식 오류·모르는 도구 -32602, 예상 못 한 예외 -32603, 깊은 중첩 -32700, 서버는 계속(시험 3개·결함 사본 2개). L-1 8.3 짧은 이름·대체 데이터 스트림·하드 링크 차단(시험·결함 사본 3개). L-2 보안 MUST 4개·Streamable HTTP 규칙 안내. 본문에 도구 오류와 프로토콜 오류 구분을 명세(server/tools 오류 처리·schema) 근거로 정리 | in_review |
| AI-012 | `b0d431e` | 재확인 review/step02 `b6f7224` **승인 가능**(새 낮음 1) → R-1 반영 | 4,300자리를 넘는 정수가 든 줄(파이썬 정수 문자열 변환 한도의 ValueError)에서 서버가 죽음 → 읽기 단계에서 ValueError 전체를 -32700으로, 시험 2줄·결함 사본 1개(12종) | in_review |
| EN-007 | `692e520` | review/step02 `d6c9dd3` **수정 후 승인**(중간 2·낮음 3) → 반영 | M-1 빈 메시 실패, M-2 덩어리별 포함 깊이(반직선 홀짝)로 안팎 판정·수정(속 빈 정육면체 7000 유지), L-1 원본·기존 파일 보호(--force), L-2 --weld 검사·쓰기 실패 종료 코드 2, L-3 endsolid 뒤 내용 입력 오류·비다양체 꼭짓점·32비트 퇴화 기준. 메시 7종·시험 4개·결함 사본 5개 추가(11종) | in_review |
| IN-006 | `fc4f33d` | review/step02 `aa528a9`·`314360f` **수정 후 승인**(중간 2·낮음 5) → 반영 | M-1 JSON·딕셔너리 따옴표 이름·getenv·environ.get·process.env 기본값·Anthropic 접두어, M-2 값의 글자를 보이지 않음(공개 접두어만, 그 밖은 실행마다 새 키의 HMAC 표시), L-1 Slack·Stripe·GitLab·JWT·PGP·_PASS·PWD·URL 비밀번호·Bearer, L-2 UTF-16(BOM)·건너뛴 파일 알림, L-3 다른 pre-commit 훅 보호(--force면 .bak), L-4 공백 다음 #만 주석, L-5 먼저 폐기·회전 순서. 시험 10개·결함 사본 11종·실행기 8·9단계 추가, 재실행 passed. 공식 문서에서 접두어를 확인하지 못한 OpenAI·npm·PyPI·Google은 '하지 못하는 것' 표에 적음 | in_review |
| AI-012 | `b0d431e` | 총괄이 실습을 다시 돌려 확인(passed) | R-1 반영 확인 | in_review |
| EN-007 | `692e520` | 재확인 review/step02 `0f32886` **승인 가능**(총괄 전달) | — | in_review |
| IN-006 | `2eccdf3` | 재확인 review/step02 `3fa3570` **승인 가능**(새 낮음 1) → R-1 반영 | 기본값 표기 `process.env["X"]`(대괄호)·`default=`·`or` 탐지와 시험 4줄·오탐 시험 4줄, 실행기 8단계 15줄. 참고 반영: Slack `xwfp-`·`xoxe.xapp-`(원문 확인), GitLab은 개인 액세스 토큰 접두어만 바꿀 수 있음(원문 확인) | in_review |
| AD-009 | `55085ce` | review/step02 `13cef4d` **수정 후 승인**(중간 2·낮음 3) → 반영 | M-1 검토의 우회 후보 32개 중 통과하던 31개를 모두 시험에 넣어 막음(`Remove-Item -Recurse`는 ask) — 앞말·`bash -lc`·파이프와 here-string으로 셸에 넘기기·명령 치환·`find -delete`·`git -C`·`-uf`·`:브랜치`·`--mirror`·Windows 경로, 남는 우회를 본문에 명시. M-2 예시 설정에 `onFailure: "block"`, 실행기가 실패 4종을 흉내(원문: 실패 종류·기본 진행·v2.1.295 이상). L-1 가린 뒤 자름·비밀번호 표기. L-2 Codex 예시 git 루트 경로(원문 예시). L-3 best-effort는 `if` 필터 문장, Codex 'useful guardrail, not a complete enforcement boundary' 원문 인용. 위험 59·안전 26·ask 3, 결함 사본 15종 | in_review |
| CR-016 | `6655e08` | review/step02 `64ad886` **승인 가능**(낮음 3) → 반영 | L-1 제목의 HTML 엔티티를 풀고 인용·목록 속 `#` 제목도 앵커로, L-2 뾰족 괄호 없이 공백이 든 주소를 `space-in-destination`으로 경고(파일이 있으면 `<…>` 패치), L-3 429(·Retry-After 있는 503) 뒤 같은 호스트는 Retry-After만큼 쉬거나(`--max-retry-wait`, 기본 30초) 남은 주소를 건너뜀·`--exclude-host`·robots.txt 방침 본문에. 참고 반영: NFC·NFD 정규화만 다른 이름 알림. 시험 18개·결함 사본 18종 | in_review |
| AD-009 | `167ce5b` | 재확인 review/step02 `97eb0bd` **승인 가능**(새 낮음 2) → R-1·R-2 반영 | R-1 비밀 파일 보내기·묶기(명령과 관계없이 `@.env`, `curl -T`·`wget --post-file`·`zip`·`tar`·`scp`·`Compress-Archive`)와 `… | powershell`(`-`)·`pwsh -Command -`·`… | cmd` 막음(시험 14개). R-2 감사 기록의 붙여 쓴 `curl -u`·키 머리글 값 가림(Bearer가 닫는 따옴표를 먹던 것도 고침). 참고 반영: 예시 파일(`.env.example` 등)은 비밀로 보지 않고 복사는 원본만 봐서 IN-006의 `cp .env.example .env` 허용, Codex 예시에 `commandWindows`. 위험 73·안전 36·ask 3, 결함 사본 18종 | in_review |
| SW-010 | `5b18461` | review/step02 `8b456f7` **승인 가능**(낮음 3) → 반영 | L-1 결제된 주문은 금액 다른 성공으로 바뀌지 않음(열린 주문만 `needs_review`), L-2 음수·숫자 아닌 `Content-Length` 400·64 KB 초과 413·서명 `t`·`v1` 형식 검사(ASCII 아닌 값 500 → 400)·nosniff, L-3 `add_product` 형 검사와 `CHECK(typeof(price) = 'integer')`. 참고 반영: 멱등 키·주문 번호 범위, 화면 이스케이프, 재고 부족 저장 선택, 콘솔 기호 문장. 시험 14개·결함 사본 18종, 증거를 `run-2026-11-29.txt`로 교체 | in_review |
| AU-016 | `1386898` | review/step02 `3180862` **수정 후 승인**(중간 1·낮음 3) → 반영 | M-1 `prune --yes`가 백업과 같은 `lock`을 잡아 진행 중이면 거절(백업 도중 정리 시험·결함 사본, 실습 10-1단계), verify·restore-test·계획은 lock이 있으면 알림. L-1 목록마다 `<ID>.sha256` 확인 값(쓰기 순서: 확인 값 → 목록), load가 대조, 같은 경로·대소문자만 다른 경로 겹침은 복원 거절. L-2 저장소·원본에 닿지 못하면 종료 코드 2('멈춤'), 예약 예시를 `$env:LOCALAPPDATA` 아래로·스크립트 폴더 권한(이 PC `C:\` 상속 icacls로 확인)·`/it`·`schtasks /run`(문서 다시 확인, 놓친 실행은 문서에서 못 찾음 → 검증 필요). L-3 안전 절 문장을 CPG 2.0 3.O 권장 조치(복원 전 무결성 확인, 쓰기 전 침해 흔적·손상 점검)로. 시험 14개·결함 사본 17종 | in_review |
| DA-005 | `e6cb87d` | review/step02 `3b6da21` **수정 후 승인**(중간 1·낮음 3) → 반영 | M-1 MR 상한·R 한계 밖도 신호로 세어 결과 줄(`신호 I n점 · MR m개`)·종료 코드에 넣고 '변동부터 볼 것' 알림(퍼짐만 커진 자료 시험·결함 사본, 실습 9-1단계). L-1 기준 구간 sigma 추정 0은 입력 오류(2). L-2 X̄-R 규격은 측정값 하나하나로(125개 중 50개). L-3 NIST 6.3.2.2의 'Phase 2 시작에는 이렇게'는 글 순서상 s/c4 방식(원문 다시 확인)으로 고침. 참고 반영: 콘솔 기호 MR-bar·R-bar·X-bar(cp949 `?` 없음을 실행기가 확인), 4단계 중심선 설명. 시험 14개·결함 사본 15종 | in_review |
| AU-016 | `1386898` | 재확인 **승인 가능**(총괄 전달, 2026-11-29) | — | in_review |
| DA-005 | `e6cb87d` | 재확인 **승인 가능**(총괄 전달, 2026-11-29) | — | in_review |
| AI-014 | `8093c82` | review/step02 `628f79a` **수정 후 승인**(중간 1·낮음 3) → 반영 | M-1 회로 차단기: `check()`가 시험 권한을 알려 주고, 시험을 맡은 요청이 보내지 못하고 끝나면(예산 거절·크기 초과·예외) `release_probe()`로 돌려줌(상태 전이 시험·결함 사본 2, 실습 10단계). L-1 동시 실행 자리를 먼저 잡고 그 안에서 간격(느린 응답 시험·결함 사본, 실습 4-1단계). L-2 응답 `usage.cache_creation`(5분·1시간)으로 나눠 셈 — 프롬프트 캐싱 문서 원문 확인('cache_creation_input_tokens는 그 값들의 합'), 출처 추가. L-3 30초 요약 '한 줄로'·용어 풀이·전제·선행 지식 표기. 참고 반영: 시간 초과 시도의 비용을 '하지 못하는 것'에. 시험 19개·결함 사본 22종. 실시간 HTTP 단계의 최소 간격은 실행마다 0.23~0.25초로 흔들려 기준을 0.15초로 둠 | in_review |
| EN-009 | `52d990f` | review/step02 `dd15075` **수정 후 승인**(중간 1·낮음 3) → 반영 | M-1 위치 열 단위가 없으면 멈추고 `--x-unit`으로 정함(시험·결함 사본, 실습 8단계). L-1 `--order`는 0보다 커야 함. L-2 `qoi`·`study`에 `--ident`. L-3 30초 요약 '한 줄로'·용어 풀이·전제·선행 지식 표기. 참고 반영: 같은 이름 열 거절, UTF-8로 못 읽으면 'CSV UTF-8' 안내(검토의 '한국어 엑셀 CSV는 cp949'는 원문으로 확인하지 못해 도구 문장에 넣지 않음), 이론 차수 없이 낸 수렴에는 여유를 내지 않음, 등가 응력 내보내기 설정 주의(이 가이드의 판단). 시험 11개·결함 사본 25종 | in_review |

- AD-013 실습 첫 실행은 저장 전 실패(임시 폴더 정리 중 Windows 파일 잠금으로 추정, 확인 안 함) → `ignore_cleanup_errors=True`로 바꾸고 다시 실행해 passed.
- 운영 방식 변경 안내(총괄, 2026-11-26): 관리자 워크플로가 운영에 올라가면 published 전환은 사용자가 `/admin/`에서 승인하고 총괄이 `publish:apply`로 맞춘다. **콘텐츠 담당은 in_review까지만 올린다.**
- 관리자 워크플로 운영 시작(총괄 전달, 2026-11-26, 버전 c5820f31). 이후 콘텐츠 담당 커밋은 모두 in_review까지.
- SW-015·AU-007 검토 반영은 총괄 지시대로 각각 그 글 파일만 담은 별도 커밋(`c0a8bd6`·`e895ee5`), 이 기록은 DA-010 커밋에 함께 넣음.

### SW-015 기록 (2라운드 두 번째 순환 첫 글)

- 선정 이유: SW 분야 2라운드 두 번째 글이라 SW-006(중급)·SW-001(입문)과 다른 **전문가**(백로그 SW-015 '버그 재현·자동 테스트 작성'). Git 2.56.0과 Python 표준 라이브러리만으로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 9개): git-bisect(2.56.0 판: bisect run 종료 코드 0·1~127(125 제외)·125 건너뜀·그 밖 중단, reset·log·replay, 스크립트는 저장소 밖), Python unittest(expectedFailure·subTest)·Built-in round(짝수 반올림, round(2.675, 2))·random(재현성)·locale, Claude Code·Codex 문서 4개.
- 실습: `python run_practice.py --save` → 단위 테스트 6개 통과, 판정 스크립트 v1.0 0·WIP 125·HEAD 1, `git bisect run`이 3단계로 "나누기 단순화"를 첫 나쁜 커밋으로 찾고 작업 트리 깨끗, 속성 시험이 (17611, 37) → 가장 작은 반례 (1, 2)=[0, 0]으로 축소, 고친 뒤 회귀 시험 2개·속성 시험·판정 통과, 결함 사본 2종 검출, cp949 캡처 중단 없음.
- 작성 중 발견·수정: 처음 축소기는 반으로만 줄여 (2201, 2)에서 멈춤(홀수를 반으로 줄이면 짝수가 되어 반례가 사라짐) → 후보를 넓혀 (1, 2). 이번 bisect는 WIP 커밋을 들르지 않아 125는 단독 실행으로만 확인(건너뛴 커밋이 경계에 걸린 경우는 시험 안 함). 시드 2·3 결과는 작성 중 확인이고 증거 파일에는 시드 1만.
- 도구 지원 분류: 두 도구 `integration`(Git·Python 실행).
- 확인 못 한 것: Claude Code 절차(not-run) / Codex 절차(blocked, 저장소 밖 쓰기 승인 검증 필요) / 건너뛴 커밋이 경계인 bisect / pathspec으로 좁히는 bisect.
- 검사: `npm run check:content` 오류 0·경고 0(문서 17개) · `npm run check:render` 17개 · `npm run build` 통과(공개 12개, SW-015는 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.

### AU-007 기록 (2라운드 두 번째 순환 둘째 글)

- 선정 이유: AU 분야 2라운드 두 번째 글이라 AU-011(고급)·AU-001(입문)과 다른 **중급**(백로그 AU-007 '허용된 웹페이지의 데이터 수집'). 실제 인터넷 사이트 없이 127.0.0.1의 가상 사이트(Python `http.server`)로 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 14개): RFC 9309(§1 접근 권한 아님, §2.2.1~§2.2.4, §2.3.1.2~§2.3.1.4, §2.4 24시간, §2.5 500 KiB, §3), Python urllib.robotparser(문서는 최장 일치·상태 코드 처리를 설명하지 않음 → 이 PC 3.14.7 소스로 확인), RFC 9110(§8.8.3 ETag, §13.2.2 304, §10.1.2 From), RFC 6585 §4(429), MDN Retry-After·From, Python urllib.request·html.parser·email.utils·http.server, Claude Code 권한·설정 문서, Codex 보안·요금 문서.
- 원문을 끝까지 열지 못한 것: RFC 9110은 페이지가 커서 §10.2.3(Retry-After)·§15.6.4(503)가 요약으로만 와 MDN으로 대신 확인(본문 출처 표에 명시). Codex `allow_local_binding`(로컬 주소 차단)은 페이지 뒷부분 요약에서만 확인 → 본문 **검증 필요**.
- 실습: `python run_practice.py --save` → 단위 테스트 8개 통과, robotparser 자기 점검(RFC 사례 10개) 일치, 사용자 에이전트 3종 판정 일치, robots.txt 404(전부 허용)·403(전부 금지, 보수적 선택)·503·연결 거부(둘 다 종료 코드 3, 본문 페이지 요청 0), 첫 수집(새로 받음 8·리다이렉트 1·없음 1·robots 금지 3·범위 밖 2·실패 0, 서버 기록으로 금지 경로 요청 0건·최소 간격 0.30초·429 0건·503은 Retry-After 1초 뒤 재시도), 두 번째 수집(304 7건·새로 받음 1), 결함 사본 4종(robots 무시·간격 무시·If-None-Match 안 보냄·5xx를 전부 허용) 검출, cp949 캡처 중단 없음.
- 작성 중 확인: 표준 `RobotFileParser.read()`는 연결 거부에 `URLError`를 내고 User-Agent가 Python 기본값으로 나감 → 도구는 robots.txt를 직접 받아 `parse()`에 넘김. 리다이렉트 자동 추적을 끄고 대상 판정 뒤에만 따라감(`/notices/old-7` → 금지 경로).
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: 실제 인터넷 사이트 수집(not-run, 의도적으로 하지 않음) / 실제 응답의 HTTP 날짜형 Retry-After(해석만 단위 테스트) / 다른 Python 판의 robotparser 판정(자기 점검으로 막음) / Claude Code 절차(not-run) / Codex 절차(blocked, 샌드박스의 127.0.0.1 허용 여부 검증 필요).
- 검사: `npm run check:content` 오류 0·경고 0(문서 18개) · `npm run check:render` 18개 · `npm run build` 통과(공개 12개, AU-007은 in_review라 제외) · `npx astro check` 0 errors · `npm run lint` 통과.
- 처음 `check:content`에서 증거 문장의 `Python-urllib/3.14`가 파일 경로로 읽혀 `ref-missing-file` 오류 → 문장을 "Python 기본값(Python-urllib, 판 3.14)"으로 바꿔 통과(검사 규칙은 그대로).
- 재확인 반영: AD-013·CR-005 재확인 '승인 가능'(총괄 전달) — 위 '검토 반영·재확인 기록' 표 갱신. published 전환은 하지 않음(관리자 워크플로 대기).

### DA-010 기록 (2라운드 두 번째 순환 셋째 글)

- 선정 이유: DA 분야 2라운드 두 번째 글이라 DA-015(전문가)·DA-001(입문)과 다른 **고급**(백로그 DA-010 '분류 모델 베이스라인 구축'). scikit-learn 내장 데이터와 난수 데이터만으로 이 PC에서 끝까지 검증 가능(인터넷·내려받기 없음).
- 출처(2026-11-26 직접 확인 10개): scikit-learn 1.9.1 문서(DummyClassifier, Metrics and scoring, Cross-validation, Common pitfalls, Toy datasets, SelectKBest), Claude Code·Codex 문서 4개. 문서 페이지가 길어 요약으로만 열린 부분(DummyClassifier 전략·기본값, balanced accuracy 정의, pos_label 기본값, StratifiedKFold shuffle 기본값, permutation_test_score p 값 식)은 **설치된 1.9.1 docstring**으로 원문 확인. 교차 검증 문서 §3.1.3의 시간 순서·섞기 내용은 요약으로만 확인 → 본문 **검증 필요**. 내장 데이터의 숫자 매핑(0 = malignant)은 문서에 없어 이 PC에서 `target_names`·개수로 확인.
- 실습: `python run_practice.py --save` → 단위 테스트 7개 통과, 유방암 진단(로지스틱 회귀 balanced_accuracy 0.971 vs 가장 강한 기준 0.537, 순열 200회 p = 1/201) 통과, 관심 클래스를 benign으로 바꾸면 기준 f1 0 → 0.771, 관심 클래스 5% 난수(정확도 0.950 = 늘 no인 기준) 통과 못 함, 특성 선택 누수 0.760 vs Pipeline 안 0.522(도구 통과 못 함, p = 0.2376), 한 번 나누기 시드 20개(난수 데이터 최대 0.687), 섞지 않은 KFold의 겹별 malignant 0%·0%·0%·86.8%·100% vs 층화 36.8~37.7%, 결함 사본 4종(누수·섞지 않는 KFold·관심 클래스 반대·무작위 추측과 비교) 검출, cp949 캡처 중단 없음.
- 작성 중 발견·수정: positive class를 '양성 클래스'로 옮기면 이 데이터에서 의학 용어 '양성(benign)'과 정반대 뜻이 됨 → 도구 출력·시험·실행기·본문을 '관심 클래스(positive)'로 바꾸고 실습 재실행. 처음 `check:content`에서 분야 값 `data-analysis`가 백로그(`data`)와 달라 오류 → `data`로 고침.
- 도구 지원 분류: 두 도구 `integration`(Python·scikit-learn 실행).
- 확인 못 한 것: 시간 순서·그룹 구조 데이터의 분할(다루지 않음) / 라이브러리 설치 과정(이 PC에 이미 설치) / 유방암 진단 데이터 자체의 이용 조건 / Claude Code 절차(not-run) / Codex 절차(blocked).
- 검사: `npm run check:content` 오류 0·경고 0(문서 19개) · `npm run check:render` 19개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과.

### AI-012 기록 (2라운드 두 번째 순환 넷째 글)

- 선정 이유: AI 분야 2라운드 두 번째 글이라 AI-006(중급)·AI-002(입문)와 다른 **고급**(백로그 AI-012 'MCP 서버 기초 구현'). Python 표준 라이브러리만으로 서버·시험용 클라이언트를 만들어 이 PC에서 끝까지 검증 가능. 두 도구 문서가 MCP 연결을 기능으로 설명해 tool_support는 둘 다 `official`.
- 출처(2026-11-26 직접 확인 16개): MCP 명세 2026-07-28(changelog·basic/index·Versioning and Compatibility·stdio·server/discover·server/tools·schema), 2025-11-25(lifecycle·transports·ping·server/tools), JSON-RPC 2.0, Claude Code MCP 문서, Codex MCP 문서, 비용 문장 근거 2개.
- 출처 확인 중 발견: 최신 개정 2026-07-28이 initialize 핸드셰이크와 ping을 없앰(요청마다 `_meta`, `server/discover` 필수, 결과마다 `resultType`) → 두 개정을 함께 받는 서버와 stdio 하위 호환 규칙(`server/discover`로 떠보기)을 따르는 클라이언트로 설계. Claude Code 문서는 v2 런타임이 2026-07-28을 더한다고 적음, Codex 문서에서는 개정 표기를 찾지 못함.
- 요약으로만 확인한 것(본문에 표시): Claude Code의 범위·`.mcp.json`·출력 한도, Codex의 `[mcp_servers.<이름>]`·`codex mcp add`·시간 제한(본문 **검증 필요**).
- 실습: `python run_practice.py --save` → 단위 테스트 9개 통과, 2026-07-28 세션(discover → tools/list → tools/call, resultType complete), 2025-11-25만 아는 서버에서 server/discover -32601 → initialize로 돌아감·ping, 오류 응답 8가지(-32602·-32022·-32601·-32700·-32600과 isError 구분), 메모 폴더 밖 읽기 7가지 거부(디렉터리 연결 포함)·비밀 내용 0번 나감, stdout은 MCP 메시지만·stderr 기록·입력을 닫으면 0.01초 만에 종료, 결함 사본 6종 검출, UTF-8 모드 없이(cp949)도 stdout·stderr UTF-8.
- 작성 중 발견·수정: ① stderr 기록을 콘솔 인코딩으로 써서 UTF-8로 읽으면 한국어가 깨짐(규칙은 UTF-8 문자열) → 바이트로 UTF-8, 결함 사본 추가 ② 입문 명령의 PowerShell 5.1 `Set-Content -Encoding utf8`이 BOM(EF BB BF)을 붙이는 것을 이 PC에서 확인 → 서버가 `utf-8-sig`로 읽고 시험 추가 ③ 시험의 ResourceWarning(파이프 미닫힘) → 클라이언트 close가 읽기 스레드를 기다린 뒤 파이프를 닫음.
- 확인 못 한 것: Claude Code 연결(not-run, CLI 없음) / Codex 연결(blocked, CLI 미설치) / 2026-07-28의 subscriptions/listen·input_required·HTTP 전송 / 공식 SDK.
- 검사: `npm run check:content` 오류 0·경고 0(문서 20개) · `npm run check:render` 20개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과.

### EN-007 기록 (2라운드 두 번째 순환 다섯째 글)

- 선정 이유: EN 분야 2라운드 두 번째 글이라 EN-004(입문)·EN-001(입문)과 다른 **중급**(백로그 EN-007 'STL 메시 유효성 검사'). 하드웨어·유료 프로그램 없이 코드로 만든 메시로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 9개): 미국 의회도서관 STL 형식 문서 3개(2025-02-27 갱신 — 바이너리 배치·오른손 규칙·꼭짓점-꼭짓점 규칙·색 확장, 원래 명세는 사본 없음), Burns 'The StL Format'(원래 명세 내용 재수록 — 양수 팔분공간·축척 정보 없음·ASCII 세부 규칙·속성 바이트 0), Python struct, 두 도구 문서 4개. 바이너리 헤더가 'solid'로 시작하는 함정은 출처에 없어 실습으로 재현했다고 본문에 표시.
- 실습: `python run_practice.py --save` → 단위 테스트 11개 통과, 정상 3종(ASCII·바이너리·solid 헤더 바이너리), 함정 11종 판정, 용접(32비트 간격 1.91e-6 계산, 기본 허용 오차는 닫힘·0이면 열린 모서리 4), 고치기 6종(4종 문제 0, 구멍·비다양체 남음), 형식 오류 3종 종료 코드 2, 구 19,800개 0.9초·부피 비율 0.9991, 결함 사본 6종 검출, cp949 캡처 중단 없음.
- 작성 중 발견·수정: ① ASCII 6자리 출력이 0.0000004 어긋남을 지워 용접 시험이 아무것도 확인하지 못함 → 바이너리·32비트 간격 2칸으로 ② 격자 반올림만 하면 칸 경계 양쪽 점이 갈라짐 → 이웃 칸까지 찾는 용접 ③ 고정 허용 오차 1e-6이 좌표 30 근처 32비트 간격보다 작음 → 대각선 × 1e-6.
- 도구 지원 분류: 두 도구 `integration`(Python 실행).
- 확인 못 한 것: 실제 CAD·슬라이서에서 내보낸 STL(not-run) / 자기 교차 검사(구현 안 함) / 수백만 삼각형 성능 / 양수 팔분공간 규칙을 지금 프로그램들이 따르는지 / Claude Code 절차(not-run) / Codex 절차(blocked).
- 검사: `npm run check:content` 오류 0·경고 0(문서 21개) · `npm run check:render` 21개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과.

### IN-006 기록 (2라운드 두 번째 순환 여섯째 글)

- 선정 이유: IN 분야 2라운드 두 번째 글이라 IN-012(고급)·IN-002(입문)와 다른 **중급**(백로그 IN-006 '환경 변수와 비밀정보 관리'). Git과 Python 표준 라이브러리로 임시 가상 저장소에서 끝까지 검증 가능하고, AI 에이전트와 일할 때 비밀 노출 범위를 다룸.
- 출처(2026-11-26 직접 확인 15개): Git gitignore(2.55.0)·check-ignore(2.52.0)·githooks(2.54.0), GitHub 토큰 형식·민감 데이터 제거·푸시 보호, AWS IAM 식별자, OWASP 비밀 관리(회전 원문, 환경 변수 노출·유출 대응은 요약만 → 본문 표시), Twelve-Factor Config, Python os·subprocess, Claude Code 권한(Read 거부 규칙과 Bash·간접 읽기 범위), Codex 설정 참조(shell_environment_policy, ignore_default_excludes 기본 true → 자동 제외 목록은 문서에 없어 **검증 필요**), 비용 문장 근거 2개.
- 실습: `python run_practice.py --save` → 단위 테스트 7개 통과, check-ignore(.env·.env.local 무시, .env.example 되살림), check-env 문제 없음, 작업 트리 5건·인덱스 3건 검사(값 가림), 훅이 커밋 막음·--no-verify 통과·지운 뒤에도 이력 검사에 남음, 이미 커밋한 .env를 check-env가 잡고 git rm --cached 뒤에도 이력에 값, 자식 환경(기본·--only·env 통째 교체 시 PATH가 사라져 git FileNotFoundError), 결함 사본 5종 검출, cp949 캡처 중단 없음.
- 작성 중 발견·수정: ① 결함 사본(값 가리지 않음)의 실패 메시지가 가짜 토큰 원문·사용자 경로를 증거에 남김 → 실행기가 모든 기록을 한 번 더 가리고, 증거 파일을 도구로 다시 검사해 0건 ② 실습 폴더 자체 검사에서 시험 코드 f-문자열이 걸림 → {로 시작하는 값은 참조, .env 내용 문자열 두 줄은 envguard: allow ③ 5단계에서 설치한 훅이 6단계의 '실수 커밋'을 막아 재현이 안 됨 → 막히는 것을 보인 뒤 --no-verify로 실수를 흉내 ④ subprocess 문서의 SystemRoot 주의와 달리 이 PC의 Python은 SystemRoot 없이도 떴음 → 본문은 PATH가 사라지는 문제로 재현.
- 토큰 모양 문자열은 저장소에 두지 않고 실행할 때 생성(저장소·증거·본문을 envguard로 검사해 0건).
- 도구 지원 분류: 두 도구 `integration`(Git·Python 실행).
- 확인 못 한 것: GitHub 푸시 보호·실제 키 폐기·회전(not-run) / 전용 비밀 검사 도구 / OWASP 뒷부분 원문 / Claude Code 절차(not-run) / Codex 절차·shell_environment_policy 동작(blocked).
- 검사: `npm run check:content` 오류 0·경고 0(문서 22개) · `npm run check:render` 22개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과.

### AD-009 기록 (2라운드 두 번째 순환 일곱째 글)

- 선정 이유: AD 분야 2라운드 두 번째 글이라 AD-013(전문가)·AD-003(입문)과 다른 **고급**(백로그 AD-009 'Claude Code Hooks 활용'). 훅 스크립트는 문서의 입력 JSON을 넣어 이 PC에서 검증 가능. Claude Code·Codex 문서 모두 훅을 기능으로 설명해 tool_support는 둘 다 `official`.
- 출처(2026-11-26 직접 확인 7개): Claude Code Hooks 참조·가이드·권한, Codex Hooks·설정 참조, 비용 문장 근거 2개. Claude Code Hooks 참조의 PostToolUse 결정 절은 요약으로만 확인(본문 표시). Codex 훅의 다른 종료 코드·시간 초과 동작과 Windows 셸은 문서에서 찾지 못함 → 본문 표시.
- 실습: `python run_practice.py --save` → 단위 테스트 8개 통과, 판정 표(위험 25 막음·안전 10 허용·ask 2), 판단할 수 없는 입력 3종 종료 코드 2, 비교로 종료 코드 1·시간 초과 훅은 도구를 막지 못함(문서 규칙 흉내), Codex용 --no-ask, 감사 기록(토큰·KEY 가림, Write는 경로만), 결함 사본 6종 검출, UTF-8 모드 없이 UTF-8 JSON. 실습 폴더·본문을 IN-006 envguard로 검사해 0건.
- 작성 중 발견·수정: ① 손 시험에서 Git Bash가 /bin/rm 같은 인자를 Windows 경로로 바꿈(MSYS 경로 변환) → 시험은 Python에서 JSON 입력으로만 판정 ② Windows PowerShell 5.1이 인자 속 큰따옴표를 전달하지 않아 입문 예시가 깨짐 → 작은따옴표로 바꾸고 이 PC에서 다섯 줄 결과 확인 ③ envguard가 정규식 이름(TOKENS·SECRET_FILE)을 비밀 대입으로 잡음 → envguard: allow 표시.
- 도구 지원 분류: 두 도구 `official`(훅 기능).
- 확인 못 한 것: Claude Code·Codex 실제 연결(not-run·blocked) / onFailure 세부 / Codex의 Windows 셸·상대 경로 동작 / 변수·스크립트 파일 속 명령 우회(하지 못하는 것에 표시).
- 검사: `npm run check:content` 오류 0·경고 0(문서 23개) · `npm run check:render` 23개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과.
- 총괄 지시(2026-11-26): 사용자의 /admin/ 승인 대기 글이 쌓여, 이 글 뒤로는 새 글을 쓰지 않고 총괄의 다음 연락을 기다림. → 같은 날 6개 승인·공개로 대기 해제(아래).

### 6개 승인·공개 전환과 대기 해제 (총괄 전달, 2026-11-26)

- 사용자가 `/admin/`에서 EN-004·IN-012·AD-013·CR-005·SW-015·AU-007을 승인, 공개 배포 버전 `f0e46891`.
- 총괄이 `publish:apply`로 각 파일의 세 줄을 바꿔 통합 `ffd9f5c`에 커밋. 공개 글 18개.
- 이 브랜치의 여섯 파일은 아직 in_review 그대로(통합에서만 바뀜). 여섯 파일을 고칠 일이 생기면 통합 `ffd9f5c`를 먼저 받아 와 충돌을 피함.
- 대기 해제: 두 번째 순환을 CR부터 이어 감(CR → SW → …).
- IN-006 검토 반영은 총괄 지시대로 IN-006 파일만 담은 별도 커밋(`fc4f33d`), 이 기록은 따로 커밋.

### CR-016 기록 (2라운드 두 번째 순환 여덟째 글)

- 선정 이유: CR 분야 2라운드 두 번째 글이라 CR-005(중급)·CR-003(입문)과 다른 **전문가**(백로그 CR-016 '문서 링크·일관성 자동 감사'). Python 표준 라이브러리와 Git, 127.0.0.1 시험 서버로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 17개): GitHub 작성 문법(절 링크 앵커 규칙·상대 링크·그림·대체 텍스트), CommonMark 0.31.2(닫는 펜스·코드 스팬 이스케이프·참조 이름 접기·먼저 나온 정의·`<…>` 주소·자동 링크 — 닫히지 않은 펜스(4.5)와 코드 스팬 우선순위(6.1)는 요약으로만 → 본문 표시), markdownlint MD051, git-config `core.ignoreCase`(2.56.1), Microsoft 파일 이름 규칙(대소문자, 백슬래시 — 슬래시 허용 문장은 찾지 못함), RFC 9110(HEAD·301·308·405와 Allow), RFC 6585(429·Retry-After), Python urllib.parse·urllib.request·http.server·difflib·str.casefold, lychee README(`--offline`), Claude Code 권한 모드, Codex 보안(기본 네트워크 없음), 비용 문장 근거 2개.
- 실습: `python run_practice.py --save` → 단위 테스트 14개 통과(ResourceWarning을 오류로), 대소문자 함정(이 PC에서 `exists()` True, `git init` 직후 `core.ignoreCase=true`, docaudit는 case-mismatch), 예제 묶음 감사 오류 7·경고 9·정보 1(넣어 둔 문제 14종), 앵커 규칙, 코드 안 링크 제외·참조 이름 접기, 시험 서버로 외부 링크(기본 요청 0건, 상태별 판정, HEAD 405 → GET, 같은 주소 한 번, `--delay 0.3`에 측정 최소 0.28초), 패치 3곳 `git apply`, 펜스를 닫자 숨은 링크 발견 → 다 고친 뒤 `--strict` 0, 결함 사본 14종 검출, cp949 캡처 같은 결과.
- 작성 중 발견·수정: ① 이 저장소 `docs` 폴더(문서 37개)에 써 보니 오류 0·경고 37이 모두 고아 문서(문서끼리 백틱 경로로 가리킴) → `--ignore-rule` 추가, 뺀 규칙의 고침은 패치에도 넣지 않음(시험 추가) ② 시험 서버의 HTTPError 응답을 닫지 않아 ResourceWarning → 닫고 시험은 `-W error::ResourceWarning` ③ 시험의 요청 간격 하한을 서버 쪽 시각으로 재다 흔들림 → `--delay 0.2`·하한 0.15초로 여유 ④ GitHub 문서가 밑줄(`_`) 처리를 적지 않아 이 도구는 밑줄을 남기고 본문에 **검증 필요** 표시.
- 도구 지원 분류: 두 도구 `integration`(Python 스크립트 실행).
- 확인 못 한 것: GitHub에 올린 실제 렌더링(not-run) / 다른 렌더러의 앵커 규칙 / CRLF 파일의 패치 적용 / lychee·markdownlint 실행 / Claude Code 절차(not-run) / Codex 절차·샌드박스에서의 `--external`(blocked).
- 검사: `npm run check:content` 오류 0·경고 0(문서 24개) · `npm run check:render` 24개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과 · 실습 폴더·본문 envguard 0건.

### 두 번째 순환 마무리와 검토 반영 (2026-11-26)

- 총괄 전달: CR-016(`702e6d5`)을 검토 담당에게 넘김 — 2라운드 두 번째 순환 8개(SW-015·AU-007·DA-010·AI-012·EN-007·IN-006·AD-009·CR-016) 끝.
- IN-006 R-1(`2eccdf3`)·AD-009(`55085ce`)는 총괄 지시대로 각각 그 글 파일만 담은 별도 커밋, 이 기록은 따로 커밋.
- AD-009 작성 중 발견: ① 가드를 다시 쓰며 `{`만 있는 낱말에서 앞말 건너뛰기가 끝나지 않는 버그(무한 반복)를 손 시험에서 발견해 고침 ② 감사 기록의 200자 경계 시험이 토큰 앞에 글자를 붙이면 낱말 경계가 없어 엉뚱하게 실패 → 실제 명령처럼 공백을 둠 ③ 결함 사본의 실패 메시지에 가짜 값 조각이 남음 → 실행기가 그 줄을 가림(증거에서 0건) ④ 시험·실행기의 f-문자열 URL(`{pw}` 자리)이 envguard에 걸림 → `envguard: allow` 표시.
- 검사(두 반영 모두): 실습 재실행 passed · `npm run check:content` 오류 0·경고 0 · `npm run check:render` 24개 · `npm run build` 통과 · `npx astro check` 0 errors · `npm run lint` 통과 · envguard 0건.
- CR-016 검토 반영(`6655e08`)도 CR-016 파일만 담은 별도 커밋. 실습 재실행 passed, `check:content`·`check:render`·build·astro check·lint 통과.
  - 작성 중 발견: 시험 문서에서 공백 든 주소가 링크가 아니게 되자 대상 문서가 고아로 보임 — 판정은 맞으므로 기대값을 고침. 외부 링크 시험의 429 주소를 목록 맨 뒤로 옮김(뒤의 같은 호스트 주소를 묻지 않게 되었으므로).
- AD-009 재확인 반영(`167ce5b`)도 AD-009 파일만 담은 별도 커밋(총괄: 승인 뒤에 고치면 다시 승인이 필요해 지금 반영). 실습 재실행 passed, `check:content`·`check:render`·build·astro check·lint 통과.
  - 작성 중 발견: ① `for … else`에 넣은 PowerShell 판정이 `-EncodedCommand` 검사를 가려 손 시험에서 3건이 빠짐 → 순서를 고침 ② 복사의 원본·쓰는 곳을 가를 때 두 가지로 쪼갠 낱말을 섞어 `cp .env.example .env`가 계속 막힘 → Windows 경로가 있을 때만 그쪽 낱말을 씀 ③ 감사 기록에서 `Bearer` 규칙이 닫는 따옴표까지 먹어 뒤의 주소가 함께 가려짐(비밀이 새지는 않음) → 따옴표 앞에서 멈춤.
- 다음: 2라운드 세 번째 순환(SW부터, 분야별 세 번째 글).

### SW-010 기록 (2라운드 세 번째 순환 첫 글)

- 선정 이유: SW-006(중급)·SW-015(전문가)·SW-001(입문)과 다른 **고급**(백로그 SW-010). Python 표준 라이브러리·모의 결제로 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-26 직접 확인 12개): Stripe 멱등 요청·웹훅, IETF Idempotency-Key 초안 09, SQLite 트랜잭션, Python sqlite3·hmac·decimal·wsgiref, Claude Code 권한 모드, Codex 보안, 비용 문장 근거 2개.
- 실습: 단위 테스트 12개, 멱등 키(재시도·422·400·409), 재고 5개에 20명 동시(순진한 방식 20건 판매 vs 5건), 웹훅 서명·시각·중복·순서·금액, 만료, HTTP, 결함 사본 13종 검출, cp949 캡처 — passed.
- 작성 중 발견: 데모의 빼기 기호(U+2212)가 cp949 캡처에서 ?로 바뀜 → ASCII 하이픈.
- 검사: check:content 오류 0·경고 0(문서 25개) · check:render 25개.

### 6개 승인·공개 전환 (총괄 전달, 2026-11-29)

- 사용자가 `/admin/`에서 DA-010·AI-012·EN-007·IN-006·AD-009·CR-016을 승인, 공개 배포 버전 `191068be`.
- 총괄이 통합 `12822e7`에서 그 6개 파일의 세 줄을 바꿈. 공개 글 24개(8개 분야 모두 3/16).
- 이 브랜치의 여섯 파일은 아직 in_review 그대로(통합에서만 바뀜). 고칠 일이 생기면 통합 `12822e7`을 먼저 받아 옴.
- SW-010 검토 반영(`5b18461`)은 SW-010 파일만 담은 별도 커밋. 날짜가 바뀌어 실습을 2026-11-29에 다시 돌렸고, 증거 파일을 `run-2026-11-29.txt`로 바꿈(본문의 참조·`content_updated_at`도 함께). 출처 확인일은 2026-11-26 그대로.
- 검사: 실습 passed · `npm run check:content` 오류 0·경고 0 · `npm run check:render` 25개 · `npx astro check` 0 errors · build·lint 통과 · envguard 0건.
- 다음: 세 번째 순환 AU(AU-011 고급·AU-007 중급과 다른 난이도).

### AU-016 기록 (2라운드 세 번째 순환 둘째 글)

- 선정 이유: AU-011(고급)·AU-007(중급)·AU-001(입문)과 다른 **전문가**(백로그 AU-016 '안전한 자동 백업·복원 검사'). Python 표준 라이브러리와 이 PC의 임시 폴더로 끝까지 검증 가능.
- 출처(2026-11-29 직접 확인 13개): CISA 사업 자료 백업(전체·일부 복원 시험, 최소 7일, 오프라인 사본, 3-2-1)·CPG 2.0(오프라인 보관, 적어도 1년에 한 번 시험), Python os(replace의 원자성은 POSIX 요구 사항 — Windows 문장은 찾지 못해 **검증 필요**)·shutil(메타데이터 한계)·hashlib·msvcrt(다른 핸들의 동작은 문서에 없음 → 이 PC 관찰로만), Microsoft schtasks·robocopy(/mir = /e + /purge)·경로 길이, Claude Code 권한 모드, Codex 보안, 비용 문장 근거 2개(Plus 가격은 11-26 확인).
- 실습: 단위 테스트 12개(건너뜀 없음), 증분(새로 저장 5 → 2), 1바이트 손상·없어진 보관본 검증, 전체·일부 복원과 거절, 복원 시험, 위험한 목록 거절, 계속 바뀜·잠김(msvcrt.locking → PermissionError)·원본 안 저장소, 강제 종료 시 스냅숏 없음·lock 남음, 보관 정리(40 → 10개), 거울 복사 비교, 결함 사본 13종, cp949 캡처 — passed.
- 작성 중 발견·수정: ① 드라이런이 같은 실행 안의 같은 내용을 따로 세어 6개로 보임(실제 5개) → 고치고 시험 ② 실행기가 시험 이름의 skipped를 건너뛴 시험으로 읽음 → unittest의 "... skipped" 상태로 확인 ③ 소스·저장소 관계 검사 식이 엉켜 있던 것을 정리(원본이 저장소이거나 저장소 안이면 거절, 저장소가 원본 안이면 그 폴더만 건너뜀).
- 작업 스케줄러 등록은 하지 않음(not-run, 시스템 설정 변경). 도구 지원: 두 도구 `integration`.
- 검사: check:content 오류 0·경고 0(문서 26개) · check:render 26개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### DA-005 기록 (2라운드 세 번째 순환 셋째 글)

- 선정 이유: DA-010(고급)·DA-015(전문가)·DA-001(입문)과 다른 **중급**(백로그 DA-005 '공정 품질 관리도 분석'). Python 표준 라이브러리와 시드를 고정한 가짜 자료로 끝까지 검증 가능.
- 출처(2026-11-29 직접 확인 9개): NIST/SEMATECH e-Handbook 6.3.1(3σ·0.0027)·6.3.2(WECO 규칙, 오경보 371 → 91.75, 관리 한계 대 규격 한계, 표본 25개)·6.3.2.1(A2·D3·D4 표 n=2~5, ARL 371)·6.3.2.2(MR, x̄ ± 3·MR̄/1.128), Python statistics, Claude Code 권한 모드, Codex 보안, 비용 문장 근거 2개. MR 관리도 상한 3.267·MR̄는 상수표의 n=2 D4를 적용한 것(본문 표시), `all` 규칙 묶음의 오경보 간격은 문서에 없어 재지 않음.
- 실습: 단위 테스트 11개, I-MR(1.5σ 옮겨 간 뒤 둘째 점에서 신호·모든 점 규격 안), σ 추정 비교, 기준 구간 비교(26점 → 2점), 평균 런 길이 흉내(371.7·90.1 대 NIST 371·91.75), X̄-R(n=5), 입력 검증, 결함 사본 12종, cp949 캡처 — passed. 그림 `evidence/imr-2026-11-29.svg` 저장.
- 작성 중 발견·수정: ① 시험 두 곳의 기대값을 잘못 계산(MR̄의 이어지는 차, [0.5]*8+[3.5]는 규칙 3이 아님) — 도구가 맞았고 시험을 고침 ② cp949 캡처에서 긴 줄표(—)가 ?로 바뀜 → 도구가 콘솔에 쓰는 글은 ASCII 하이픈으로.
- 도구 지원: 두 도구 `integration`.
- 검사: check:content 오류 0·경고 0(문서 27개) · check:render 27개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### AI-014 기록 (2라운드 세 번째 순환 넷째 글)

- 선정 이유: AI-006(중급)·AI-012(고급)·AI-002(입문)와 다른 **전문가**(백로그 AI-014 'LLM API 예산·요청 제한'). 실제 API를 부르지 않고 Python 표준 라이브러리와 127.0.0.1 모의 서버로 끝까지 검증 가능(비용 0).
- 출처(2026-11-29 직접 확인 8개): Claude API Rate limits(토큰 버킷, 60 RPM이 초당 1번처럼, 캐시 인식 ITPM, OTPM과 max_tokens, 급증 제한 ramp_limit_exceeded와 대응, 월 상한 Start $500·Build $1,000·Scale $200,000, 상한 429는 retry-after 없음·enforced_spend_limit_reached·다음 달 1일 00:00 UTC까지, 직접 정한 한도 400, 머리글)·Errors(상태 코드, SDK 재시도 기본 두 번·max_retries 0이면 끔·x-should-retry·408·409·429·5xx·0.5~8초, SDK 없이 쓸 때의 안내, 스트림 안 오류, request-id)·Pricing(Opus 5.5·Sonnet 5.5·Haiku 5.5, Haiku 10만 토큰 경계에 캐시 읽기·쓰기 포함)·Token counting(추정치), Claude Code 권한 모드, Codex 보안, 비용 문장 근거 2개(Plus 가격은 11-26 확인).
- 실습: 단위 테스트 16개, 가격 계산, HTTP 모의 서버 몰아 보내기(429 12개) 대 Guard(0개), 캐시 읽기 환급, 출력 예약 맞춤, 남은 양 머리글, 재시도 판단 8가지, 급증 제한, 지출 한도 429·400 멈춤과 장부 막힘, 회로 차단기, 최악 비용 예약·깨진 장부 거절, 기록에 프롬프트 없음, 결함 사본 18종, cp949 캡처 — passed. 대부분 가짜 시계로 돌림(HTTP 부분만 실제 시간 약 4초).
- 작성 중 발견·수정: ① '요청 간격 없이 몰아 보냄' 결함 사본을 처음 시험이 못 잡음 — 남은 양 머리글을 따르는 기능이 결함을 가림 → 머리글 없는 상황(동시 요청)을 따로 시험 ② cp949 캡처 단계가 가짜 시계로 12월로 넘어간 장부를 다시 써서 기대와 어긋남 → 막힌 상태의 사본을 따로 둠 ③ envguard가 토큰 개수 필드 이름(max_tokens 등)을 비밀 같은 대입으로 잡음 → 두 줄에 허용 표시.
- 한계(본문 표시): 실제 API로 확인 안 함(not-run, 비용·키 필요), 모의 서버의 버킷 크기는 실제와 같다고 볼 수 없음, 장부는 한 프로세스용, 스트리밍 없음. 실제 SDK 연결은 요청문으로만 제시(SDK 함수 이름은 본문에 쓰지 않음).
- 도구 지원: 두 도구 `integration`.
- 검사: check:content 오류 0·경고 0(문서 28개) · check:render 28개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### EN-009 기록 (2라운드 세 번째 순환 다섯째 글)

- 선정 이유: EN-004(입문)·EN-007(중급)·EN-001(입문)과 다른 **고급**(백로그 EN-009 'FEA 해석 결과 후처리'). 상용 FEA 없이 직접 만든 1차원 막대 해석기(손 계산 있음)와 Python 표준 라이브러리로 끝까지 검증 가능. EN-011·EN-012(하드웨어)·EN-013(ROS2)은 이 PC에서 실행할 수 없어 고르지 않음.
- 출처(2026-11-29 직접 확인 7개): NASA Glenn NPARC Alliance 'Examining Spatial (Grid) Convergence'(격자 1이 가장 촘촘, 일정한 r의 세 해로 p, 예 p 1.786170·외삽·GCI12 0.103083%·GCI23 0.356249%·점근 비 1.002019, Fs 3.0·1.25, r ≥ 1.1 — 식 대부분이 그림이라 예제 글로 확인), NIST SP 811 부록 B.8(in·ft 정확값, psi·ksi 반올림값), Python csv(newline='', DictReader restkey·restval), Claude Code 권한 모드, Codex 보안, 비용 문장 근거 2개(Plus 가격은 11-26 확인).
- 실습: 단위 테스트 10개, NASA 예 다시 계산, 막대 해석(요소 10·20·40개)과 손 계산, 끝 변위 p 1.9971·최대 응력 p 0.9475와 참값이 GCI 띠 안, 여유 1.233배, 점근 비 = f1/f2와 이론 차수 비교, 가짜 발산·진동, in·psi 환산, 입력 검증, 간격 비, 결함 사본 20종, cp949 캡처 — passed.
- 작성 중 발견·수정: ① 시험 기대값(점근 범위 밖 예)이 틀려 따져 보니, 같은 세 값에서 p를 구하면 점근 비가 늘 f1/f2와 같음(이 가이드의 유도, 본문 표시) → 이론 차수와 견주는 `--expected-order`를 더하고 시험·결함 사본 추가 ② NASA 쪽의 점근 비 1.002019는 반올림한 중간값으로 계산한 것(전체 정밀도로는 1.002024 = f1/f2) — 본문에 적음 ③ envguard가 번호 열 변수 이름(key)을 비밀 같은 대입으로 잡음 → 이름을 바꿈.
- 한계(본문 표시): 상용 FEA 결과 파일로는 확인 안 함(not-run), 등가 응력 계산 없음, 일정한 r만, 발산 예는 지어낸 숫자, 판정 허용값(점근 비 0.1·차수 0.3)과 여유 식은 이 가이드가 정한 값.
- 도구 지원: 두 도구 `integration`.
- 검사: check:content 오류 0·경고 0(문서 29개) · check:render 29개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### AU-016·DA-005 검토 반영 (총괄 전달 2026-11-29, AI-014·EN-009 커밋 뒤 처리)

- 각 글 파일만 담은 별도 커밋: AU-016 `1386898`, DA-005 `e6cb87d`. 이 기록은 별도 커밋.
- 출처 다시 확인(2026-11-29): Microsoft schtasks create(`/ru` 기본 권한, `/it`)·schtasks run, CISA CPG 2.0 3.O(복원 전 무결성 확인, 침해 흔적·손상 점검 — 악성 코드 검사 문장은 찾지 못함), NIST 6.3.2.2(s/c4 식 바로 뒤의 Phase 2 문장).
- 작성 중 발견: DA-005 새 시험의 기대값(MR 10개)이 틀림 — 기준 끝(500.375)에서 498.5로 가는 이동 범위 1.875는 상한 안이라 9개가 맞음(도구가 맞고 시험을 고침).
- AU-016 증거를 다시 저장해 스냅숏 ID(실행 시각)가 바뀌어, 본문 결과 블록도 새 줄로 맞춤(블록 11줄 모두 증거와 같음을 스크립트로 확인). DA-005 그림(SVG)은 바뀌지 않음.
- 검사: 두 글 모두 실습 passed · check:content 오류 0·경고 0(문서 29개) · check:render 29개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### 용어 사전 1차 목록 (2026-11-29, 총괄 배정 — plain은 사전 형식 확정 뒤 작성)

- 모은 범위: 공개된 25개 글(1라운드 8개, 2라운드 첫 순환 8개·두 번째 순환 8개, SW-010)의 선행 지식과 본문(frontmatter 제외). '쓰인 글 수'는 그 용어(또는 '찾을 말'의 하나)가 본문에 한 번이라도 나온 글 수를 스크립트로 센 값이라, 다른 뜻으로 쓰인 경우도 섞여 있을 수 있다.
- 고른 기준: 여러 글에 나오는 말, 선행 지식에 쓰인 말, 총괄 예시(터미널·PowerShell·경로·환경 변수·Git·커밋·브랜치·API·HTTP 상태 코드·JSON·정규식·테스트·의존성·패키지 관리자·가상 환경·패스키). 한 글에서만 쓰는 말(worktree·robots.txt·STL·NFC 등)은 그 글이 풀이하는 것으로 두고 뺐다.
- '비고'의 문서 이름은 plain을 쓸 때 확인할 **출처 후보**다. 아직 원문을 열어 확인하지 않았다(확인 전에는 출처로 쓰지 않음).
- 가상 환경·패스키는 공개 글 본문에 아직 나오지 않지만 총괄 예시라 넣었다.
- 두 뜻이 있는 용어(저장소·헤더·인덱스·토큰)는 사전 항목에서 뜻을 나눠 쓴다.

| 번호 | 묶음 | 사전 표기 | 원어 | 쓰인 글 수(25개 중) | 예 | 선행 지식에 쓰인 글 | 비고 |
|---|---|---|---|---|---|---|---|
| 1 | 컴퓨터와 명령 | 터미널 | terminal, shell | 15 | AU-001, DA-001, IN-002, AD-003 등 | AD-009 | 셸 포함 |
| 2 | 컴퓨터와 명령 | 명령줄 | command line, CLI | 25 | SW-001, AU-001, DA-001, AI-002 등 | AU-007, AI-012, IN-006 | - |
| 3 | 컴퓨터와 명령 | PowerShell | PowerShell | 9 | AU-001, AI-002, IN-002, AD-003 등 | AU-001, AI-002, IN-002, AD-003, CR-003 | - |
| 4 | 컴퓨터와 명령 | 경로 | path | 21 | SW-001, AU-001, AI-002, EN-001 등 | AU-011 | 절대·상대 경로 포함 |
| 5 | 컴퓨터와 명령 | 환경 변수 | environment variable | 5 | AD-003, AI-012, IN-006, AD-009 등 | IN-006 | PATH 포함 — Microsoft 문서 |
| 6 | 컴퓨터와 명령 | 종료 코드 | exit code | 20 | SW-001, DA-001, AI-002, EN-001 등 | AD-009 | - |
| 7 | 컴퓨터와 명령 | 표준 출력·표준 오류 | stdout·stderr | 3 | DA-001, AI-012, AD-009 | - | - |
| 8 | 컴퓨터와 명령 | 인코딩 | encoding | 19 | AU-001, DA-001, EN-001, AU-011 등 | - | UTF-8·cp949·BOM — 미묘(Python·Microsoft 문서) |
| 9 | 컴퓨터와 명령 | 실행 정책 | execution policy | 4 | AU-001, AI-002, IN-002, AD-003 | - | Microsoft 문서(about_Execution_Policies)로 뜻 확인 |
| 10 | 컴퓨터와 명령 | 로그 | log | 20 | AU-001, DA-001, EN-001, IN-002 등 | - | - |
| 11 | Git | Git | Git | 9 | AU-001, IN-002, AD-003, CR-003 등 | IN-002, AD-003, AD-013, SW-015, IN-006, CR-016 | - |
| 12 | Git | 저장소 | repository | 25 | SW-001, AU-001, DA-001, AI-002 등 | - | Git 저장소·백업 저장소 두 뜻 — 구분 |
| 13 | Git | 커밋 | commit | 13 | SW-001, DA-001, AI-002, IN-002 등 | AD-013, SW-015, IN-006 | - |
| 14 | Git | 브랜치 | branch | 6 | AI-002, IN-002, AD-013, SW-015 등 | AD-013, SW-015 | - |
| 15 | Git | 병합 | merge | 3 | AI-002, IN-002, AD-013 | AD-013 | - |
| 16 | Git | 충돌 | merge conflict | 7 | AU-001, IN-002, AD-003, SW-006 등 | - | - |
| 17 | Git | 스테이징 | staging area | 2 | IN-002, IN-006 | IN-006 | Git 문서(index) |
| 18 | Git | diff | diff | 21 | AI-002, EN-001, IN-002, AD-003 등 | CR-016 | - |
| 19 | Git | .gitignore | .gitignore | 4 | AD-003, AD-013, IN-006, AD-009 | - | - |
| 20 | Git | 원격 저장소 | remote, push | 5 | IN-002, AD-013, AI-012, IN-006 등 | - | - |
| 21 | 프로그래밍 | Python | Python | 22 | SW-001, DA-001, AI-002, EN-001 등 | DA-001, AI-002, EN-001, AD-003, CR-003, AU-011, DA-015, AI-006, EN-004, IN-012, AD-013, CR-005, SW-015, AU-007, DA-010, AI-012, EN-007, IN-006, AD-009, CR-016, SW-010 | - |
| 22 | 프로그래밍 | 표준 라이브러리 | standard library | 18 | DA-001, EN-001, AD-003, AU-011 등 | - | - |
| 23 | 프로그래밍 | 라이브러리 | library, package | 22 | DA-001, AI-002, EN-001, AD-003 등 | - | 모듈·패키지 포함 |
| 24 | 프로그래밍 | 패키지 관리자 | package manager | 9 | IN-002, AD-003, CR-003, SW-006 등 | - | - |
| 25 | 프로그래밍 | 의존성 | dependency | 3 | AD-003, AU-011, AD-013 | - | - |
| 26 | 프로그래밍 | 가상 환경 | virtual environment | 0 | - | - | Python venv 문서 |
| 27 | 프로그래밍 | 예외 | exception | 10 | DA-001, EN-001, AU-011, AI-006 등 | AU-007, AI-012, AD-009, SW-010 | - |
| 28 | 프로그래밍 | 정규식 | regular expression | 3 | AU-001, DA-001, AD-009 | AU-001, CR-016 | - |
| 29 | 프로그래밍 | 테스트 | test, unit test | 22 | DA-001, AI-002, EN-001, IN-002 등 | SW-015, SW-010 | 단위 테스트 포함 |
| 30 | 프로그래밍 | 결함 사본 | mutant(mutation testing) | 17 | SW-006, AU-011, DA-015, AI-006 등 | - | 이 사이트의 번역어 — 뜻 정의 필요 |
| 31 | 프로그래밍 | 드라이런 | dry run | 3 | AU-001, AI-002, IN-012 | - | - |
| 32 | 데이터 형식 | JSON | JSON | 8 | DA-001, SW-006, AI-006, AI-012 등 | AI-006, AI-012 | RFC 8259 |
| 33 | 데이터 형식 | CSV | CSV | 7 | AU-001, DA-001, EN-001, DA-015 등 | DA-001, EN-004, DA-010 | RFC 4180 |
| 34 | 데이터 형식 | 마크다운 | Markdown | 4 | DA-001, CR-003, CR-005, CR-016 | AI-002, AD-003, CR-003, CR-016 | 표기 통일(마크다운/Markdown) |
| 35 | 데이터 형식 | HTML | HTML | 8 | SW-001, AD-003, CR-003, SW-006 등 | SW-001, CR-005 | CSS 포함 |
| 36 | 데이터 형식 | 해시 | hash, SHA-256 | 8 | AU-001, AI-002, IN-002, IN-012 등 | - | 미묘(암호 해시 vs 체크섬) — Python hashlib·NIST |
| 37 | 웹 | API | API | 17 | AD-003, SW-006, DA-015, AI-006 등 | SW-010 | - |
| 38 | 웹 | API 키 | API key | 16 | AD-003, DA-015, AI-006, EN-004 등 | - | - |
| 39 | 웹 | HTTP | HTTP | 5 | SW-006, AU-007, AI-012, CR-016 등 | SW-006, AU-007, CR-016, SW-010 | 요청·응답·메서드 — RFC 9110 |
| 40 | 웹 | HTTP 상태 코드 | HTTP status code | 4 | SW-006, AU-007, CR-016, SW-010 | SW-006, AU-007, CR-016, SW-010 | RFC 9110 |
| 41 | 웹 | 헤더 | header | 14 | SW-001, DA-001, CR-003, SW-006 등 | DA-001 | HTTP 헤더·CSV 머리글 두 뜻 |
| 42 | 웹 | localhost | localhost, port | 6 | SW-001, SW-006, AU-007, AI-012 등 | - | 포트 포함 |
| 43 | 웹 | 서버 | server, client | 7 | SW-001, SW-006, AU-007, AI-012 등 | - | - |
| 44 | 데이터베이스 | 데이터베이스 | database, SQLite | 5 | SW-006, AU-011, AI-006, IN-012 등 | - | - |
| 45 | 데이터베이스 | SQL | SQL | 2 | AU-011, IN-012 | AU-011, IN-012, SW-010 | - |
| 46 | 데이터베이스 | 스키마 | schema | 4 | DA-001, SW-006, IN-012, AI-012 | - | - |
| 47 | 데이터베이스 | 트랜잭션 | transaction | 3 | AU-011, IN-012, SW-010 | IN-012, SW-010 | 미묘 — SQLite 문서 |
| 48 | 데이터베이스 | 인덱스 | index | 3 | IN-012, AD-013, IN-006 | - | DB 인덱스·검색 색인 두 뜻 |
| 49 | AI 도구 | 에이전트 | agent | 18 | SW-001, AU-001, DA-001, AI-002 등 | - | Claude Code·Codex 문서 |
| 50 | AI 도구 | 프롬프트 | prompt | 25 | SW-001, AU-001, DA-001, AI-002 등 | - | - |
| 51 | AI 도구 | 토큰 | token | 6 | AU-011, AI-006, AU-007, AI-012 등 | - | LLM 토큰·인증 토큰 두 뜻 — 구분, Claude 문서 |
| 52 | AI 도구 | 컨텍스트 | context window | 2 | AI-002, AD-003 | - | Claude 문서 |
| 53 | AI 도구 | MCP | Model Context Protocol | 1 | AI-012 | - | MCP 사양 |
| 54 | AI 도구 | 샌드박스 | sandbox | 25 | SW-001, AU-001, DA-001, AI-002 등 | - | Codex 문서 |
| 55 | AI 도구 | 권한 모드 | permission mode | 20 | SW-001, AU-001, DA-001, AI-002 등 | - | Claude Code 문서 |
| 56 | AI 도구 | 훅 | hook | 5 | AD-003, IN-006, AD-009, CR-016 등 | - | Claude Code 문서 |
| 57 | 보안·공개 | 비밀정보 | secret, .env | 5 | AI-002, AD-003, AD-013, IN-006 등 | AD-009, SW-010 | - |
| 58 | 보안·공개 | 패스키 | passkey | 0 | - | - | 미묘 — FIDO Alliance·W3C WebAuthn |
| 59 | 보안·공개 | 라이선스 | license, open source | 25 | SW-001, AU-001, DA-001, AI-002 등 | - | CC BY·MIT 포함 |
| 60 | 보안·공개 | 접근성 | accessibility | 3 | SW-001, CR-005, CR-016 | CR-016 | W3C WCAG |

**선행 지식 표기 정리 제안(공개 글 보완 묶음 때 함께, 쉬운 말 쓰기 규칙 3):**

| 지금 표기(글) | 제안 표기 |
|---|---|
| 'PowerShell 기본 명령'(AU-001·IN-002) | 'PowerShell(기본 명령)' |
| 'PowerShell에서 Python 실행'(AI-002·AD-003·CR-003), '명령줄에서 Python 실행'(AU-007·AI-012) | 'Python(명령줄에서 실행)'으로 통일 |
| 'Python 기초 문법'·'Python 기초'·'Python 기초(…)' | 'Python(기초)'·'Python(클래스·예외)'처럼 괄호로 범위 |
| '정규식(regular expression) 기초'(AU-001) | '정규식(기초)' |
| 'Git 기본'·'Git 기본(브랜치·커밋·병합, IN-002)' 등 | 'Git(커밋·브랜치)' + 'Git 기본과 충돌 해결(IN-002)' |
| '마크다운 문법'·'Markdown 문법(…)' | '마크다운(문법)'으로 표기 통일 |
| 'HTTP 메서드·상태 코드 기초'·'HTTP 요청·응답과 상태 코드 개념'·'HTTP 상태 코드 개념' | 'HTTP(요청·응답·메서드)' + 'HTTP 상태 코드' |
| 'JSON 형식'·'JSON과 JSON-RPC 요청·응답 개념' | 'JSON' (+ 'JSON-RPC'는 AI-012 본문 풀이) |
| 'CSV 파일 구조(헤더·행·구분자)'·'CSV가 무엇인지 아는 정도' | 'CSV' |
| '파일·폴더 경로 개념'(AU-011) | '경로' |
| '셸 명령과 종료 코드 개념'(AD-009) | '터미널' + '종료 코드' |
| '명령줄에서 환경 변수를 써 본 경험'(IN-006) | '환경 변수' |
| '비밀정보 관리(IN-006, 있으면 좋음)'(AD-009·SW-010) | '환경 변수와 비밀정보 관리(IN-006, 있으면 좋음)' — 가이드 제목 그대로 |
| 'CSV 데이터 점검(DA-001)'(DA-010) | 'CSV 데이터 품질 점검(DA-001)' |
| '명령줄에서 Python 실행(AU-001)'(AU-007) | 'Python(명령줄에서 실행)' — AU-001의 제목('폴더 파일 일괄 이름 변경과 드라이런')과 이어지지 않으므로 ID를 빼거나 제목으로 |

**개발 요청 후보(검사 자동화, 총괄 판단 — §6 개발 요청 8에도 적음):** ① 새 글의 30초 요약 첫 항목이 '한 줄로:'인지 `check:content`가 경고 ② 선행 지식 항목 중 사전 용어·가이드 제목과 맞지 않는 것을 경고(사전 형식 확정 뒤).

### 용어 사전 60개 작성 (총괄 배정 2026-11-29, 통합 2b86070을 받아 온 뒤)

- 통합 `2b86070`(개발 `09ec673` 형식 + 콘텐츠 `4fe6e1b`)을 content/round-02로 빨리 감기(fast-forward)로 받아 옴.
- 커밋: 1/3 `089153d`(컴퓨터와 명령·Git 20) · 2/3 `013f6cf`(프로그래밍·데이터 형식·웹 20) · 3/3 `6e0af7f`(웹·데이터베이스·AI 도구·보안 20). 파일은 `src/content/glossary/<id>.md`.
- 형식: CONTENT_STANDARD 부록 A. plain은 1~3문장·250자 안, 전문 용어를 다른 전문 용어로 풀지 않으려 했고, 비유는 '찾아보기'(인덱스)·'지문'(해시)·'울타리'(샌드박스)처럼 뜻이 틀어지지 않는 것만 씀.
- aliases: 공개 글 본문에서 실제로 쓰는 표기(원어·약어 포함). 일상 낱말과 겹쳐 엉뚱한 곳에 붙을 표기는 뺌(예: 충돌 → 대표 표기를 '병합 충돌'로, '가지'·'풀'·'차이'·'합치기'는 별칭에서 뺌, '.env'와 겹치는 'env' 뺌, 'path'는 'PATH'(환경 변수)와 겹쳐 뺌, 'COMMIT'은 커밋과 겹쳐 트랜잭션에서 뺌).
- 두 뜻 용어: 저장소(Git·백업), 헤더(HTTP·CSV 첫 줄), 인덱스(DB·검색), 토큰(AI 모델·인증), 스키마(DB·설정 파일)는 plain에 두 뜻을 함께 적음.
- 출처(sources)는 정의가 미묘한 기술 용어에만, 원문을 열어 확인한 것만 붙임(2026-11-29): Microsoft about_Environment_Variables(운영 체제와 프로그램이 쓰는 데이터, PATH = 실행 파일을 찾는 폴더 목록)·about_Execution_Policies('보안 경계가 아니라 다층 방어', 안전장치 — 처음 쓴 '보안 장치가 아님'을 원문에 맞춰 고침)·about_Character_Encoding, RFC 8259·4180·9110·6585, Python venv·hashlib·sqlite3, Pro Git 'What is Git?'(세 상태와 스테이징 영역)·git-merge·git-diff·gitignore, CommonMark 0.31.2, SQLite 트랜잭션, Claude Code overview·permission-modes·hooks, Claude 용어집(토큰·컨텍스트 창), MCP 사양, Codex 보안(기본 네트워크 꺼짐·쓰기는 작업 폴더 안), FIDO Alliance 패스키, WCAG 2.2. 일상어 풀이(로그·드라이런 등)에는 출처를 두지 않음.
- 확인하지 못한 것: 패스키 페이지는 앞부분만 원문으로 읽음('사이트·앱 계정에 묶인 자격 증명', '피싱에 강함'은 원문 확인, '사이트마다 다른 열쇠' 같은 표현은 쓰지 않음).
- 검사: 묶음마다 check:content 통과, astro sync가 용어 스키마를 검사함을 일부러 틀린 항목으로 확인(지움), 마지막에 astro check 0 errors·build·lint·glossary 단위 시험 4개·envguard 0건. 항목 사이 표기 겹침·관련 가이드 실재는 직접 짠 검사로 0건.
- 다음: 새 글(IN 세 번째 등)부터 쉬운 말 쓰기 규칙 적용. 자동 설명의 잘못 잡기는 §6 개발 요청 9.

### AI-014·EN-009 검토 반영 (총괄 전달 2026-11-29)

- 각 글 파일만 담은 별도 커밋: AI-014 `8093c82`, EN-009 `52d990f`. 이 기록은 별도 커밋. 두 글 모두 실습 재실행 passed, check:content·check:render·astro check·build·lint·envguard 통과, 결과 블록이 증거 파일 줄과 같음을 스크립트로 확인.
- 쉬운 말 쓰기 규칙(CONTENT_STANDARD)을 두 글에 적용: 30초 요약 첫 항목 '한 줄로:', 처음 나오는 전문 용어 괄호 풀이, '전제'에 frontmatter 선행 지식, 선행 지식 표기를 용어 사전 이름(예: 'HTTP 상태 코드', 'CSV', 'Python(…)')에 맞춤.
- 작성 중 발견: ① 셸 heredoc이 Python 문자열의 '\n'을 실제 줄바꿈으로 바꿔 실행기 결함 사본 문자열이 깨짐 → 편집 도구로 고침(앞으로 역슬래시가 든 고치기는 편집 도구로) ② EN-009 `_read`를 나누며 결함 사본 문자열의 들여쓰기도 함께 고침 ③ AI-014 mockapi의 새 캐시 쓰기 필드가 envguard에 잡혀 허용 표시.
- 다음: IN 세 번째 글(쉬운 말 쓰기 규칙 적용).

### 용어 사전 검토 반영 (review/step02 `a65a8e3` '수정 후 반영' — 47개 그대로, 13개 고침, 총괄 전달 2026-11-29)

- 커밋 `1765229`(용어 파일만): 보고서 §2-1 권고대로 13개를 고치고, '훅'이 EN-009의 '훅의 법칙'에 걸리는 문제는 공학 항목 `hookes-law`('훅의 법칙', 별칭 Hooke's law)를 더해 가장 긴 일치가 이쪽을 고르게 함(항목 61개).
  - 틀린 설명: `localhost`(127.0.0.1에만 열 때의 조건과 모든 주소로 열 때의 차이), `context-window`(대표 표기 '컨텍스트' = 참고하는 글, 담을 수 있는 양 = 컨텍스트 창).
  - 별칭 빼기·바꾸기: `terminal`(console·콘솔), `environment-variable`(PATH — plain의 PATH 풀이는 둠), `agent`(agent), `library`(library), `index`(index), `test`('시험' → '단위 시험').
  - 빠진 뜻·눈높이: `index`(Git의 인덱스), `path`(웹 주소의 경로), `encoding`(plain을 줄이고 BOM은 본문으로 — cp949는 출처에 없어 '이 사이트 실습에서 겪은 일'로 밝힘), `api-key`(API로 풀지 않음), `powershell`(PowerShell 7은 따로 설치·pwsh).
- 남은 것(제외 필드 `exclude`가 개발에서 통합되면 넣음): `exception`의 일상어 첫 등장(AD-013 '예외는', CR-005 '큰 글자 예외'), `log`의 '로그 할인'(AI-006, 로그 함수). `hook`도 제외 필드가 생기면 '훅의 법칙'을 넣는 쪽을 함께 검토.
- 자동 설명 조건(보고서 §5 — 한글은 어절 첫머리·조사만, 가장 긴 일치 먼저, 영문 약어는 대문자 그대로, 제외 표기)은 §6 개발 요청 9와 같은 내용이라 개발 담당 몫으로 둠.
- 검사: 61개 표기 겹침 0·관련 가이드 실재(직접 검사), check:content 오류 0·경고 0, astro check 0 errors, build 통과, glossary 단위 시험 4개, envguard 0건.

### IN-001 기록 (2라운드 세 번째 순환 여섯째 글, 쉬운 말 쓰기 규칙을 처음부터 적용)

- 선정 이유: IN-002(입문, 1라운드)·IN-006(중급)·IN-012(고급)과 겹치지 않는 주제 중, 비전공자 지원 결정(2026-11-29)에 가장 맞는 **입문** IN-001 'Windows 개발 환경 초기 구성'. 설치·설정 변경 없이 이 PC를 읽기만 해서 끝까지 검증 가능.
- 출처(2026-11-29 직접 확인 12개): Microsoft about_Execution_Policies(어느 범위에도 없으면 Restricted — Windows 클라이언트 기본, RemoteSigned, `-Scope CurrentUser` 예, `-List`)·about_Environment_Variables(PATH), Python 'Using Python on Windows'(Python install manager 권장, `py`)·os UTF-8 Mode(3.15부터 기본, `-X utf8=0`·`PYTHONUTF8=0`), WinGet(App Installer에 포함, 첫 로그인 전에는 안 됨), Pro Git 첫 설정·git-scm Windows 설치(`winget install --id Git.Git -e --source winget`), Microsoft 최대 경로 길이, Claude Code 설치(Windows 10 1809+, Git for Windows 권장·필수 아님, 설치 명령, 관리자 필요 없음), Claude Code 권한 모드, Codex 보안, 요금(비용 문장).
  - 확인하지 못한 것: Python 문서의 'python이 Store를 연다' 문제 해결 줄은 요약으로만 봄(본문에 인용하지 않음), 실행 정책 문서에 'Default' 항목 설명이 둘로 읽히는 곳이 있어 '어느 범위에도 없으면 Restricted' 문장만 씀, 환경 변수 편집 화면 경로는 확인하지 않음(본문 표시).
- 실습: 단위 테스트 8개(실제 PC 읽기 포함), 이 PC 점검 13항목(준비됨 10·주의 1·참고 2, 종료 코드 1 — PATH 겹침 8·없는 폴더 5, Claude Code가 연 Git Bash 창의 PATH), JSON, 가짜 처음 산 PC(종료 코드 2), 실제로 부른 명령 9개가 모두 읽기, 개인정보 가리기, 결함 사본 12종, cp949 캡처 — passed.
- 작성 중 발견·수정: ① 이 PC의 `python`은 WindowsApps 폴더에 있지만 정상(새 Python install manager의 별칭으로 보임) → 경로가 아니라 버전이 실제로 나오는지로 판단 ② 사용자 폴더 가리기를 두 곳에서 해 결함 사본이 살아남음 → 한 곳으로 모음 ③ 실행기의 '부른 명령 수' 기준이 틀림(없는 프로그램은 부르지 않음) → 고침.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(표준 라이브러리·실행 정책·터미널·Git·인코딩·winget·PATH·CLI·커밋·권한 모드·에이전트·샌드박스·종료 코드·JSON·레지스트리), 선행 지식은 용어 사전 표기(터미널·PowerShell·경로).
- 도구 지원: 두 도구 `integration`. 설치·설정 변경 명령은 not-run(문서 명령을 옮겨 적기만).
- 검사: check:content 오류 0·경고 0(문서 30개) · check:render 30개 · astro check 0 errors · build·lint 통과 · envguard 0건.

### 재확인 낮음 3건 반영 (총괄 전달 2026-11-29 — AI-014 c4b29cb·EN-009 cad1efd '승인 가능', 용어 1f0556b '반영 가능')

- AI-014 `9336fb6`(그 글 파일만): R-1 30초 요약의 '다시 엽니다'가 성공 기준의 '열림(= 보내지 않음)'과 반대로 읽히던 것을 '서버가 답하면 다시 보냅니다'로, 성공 기준 8에 '열림 = 보내지 않음, 닫힘 = 보냄'.
- 용어 사전 `4ae1a12`(용어 파일만): R-1 `hookes-law` plain을 권고 문장으로('조금 늘이거나 줄이면 … 가한 힘에 비례', '너무 크게 늘이면 맞지 않음'), 출처 OpenStax University Physics 12.3 원문 확인(낮은 응력에서만 비례, 비례 상수 = 탄성 계수 — 책의 라이선스는 CC BY-NC-SA라 문장은 옮기지 않고 링크만). EN-009 선행 지식 연결용 `fea` 항목 추가(62개).
- EN-009 `8ef9dda`(그 글 파일만): R-1 선행 지식을 '훅의 법칙(응력·변형률)'·'FEA(격자·요소, 돌려 본 경험)'로, 본문 '전제'도 같게, '직선 보간'에 풀이.
- 세 건 모두 코드·증거는 바뀌지 않음. AI-014·EN-009 실습 재실행 passed, check:content 오류 0·경고 0, check:render 30개. 상태 in_review.

### IN-001 검토 반영 (review/step02 `4b59576` '승인 가능', 낮음 4건 정정 — 총괄 전달 2026-11-29)

- 커밋 `1121039`(IN-001 파일만: 실습 4개 파일·증거·글).
- L-1 읽기만의 빈틈: Python install manager에 런타임이 하나도 없으면 `python`·`py --version`만으로 설치가 시작될 수 있었음.
  - 출처 확인: Python 문서 4.1.2의 "When no runtimes are installed, any launch command will try to install…", 4.1.8의 `automatic_install`(`PYTHON_MANAGER_AUTOMATIC_INSTALL`, 기본 true).
  - 값의 형식은 문서에 없어 install manager 소스(`src/manage/config.py`의 `config_bool`)를 읽음. t·y·1로 시작하는 문자열만 참이므로 'false'를 씀.
  - 고침: `python`·`py`를 부를 때 이 값을 false로 넘김. 시험 2곳(가짜 Probe가 받은 값, 바깥 값이 true여도 실제 하위 프로세스가 false를 받는지)과 결함 사본 2종을 더함. 실행기 5단계에 부른 명령마다 덧붙인 값을 적음.
  - 남는 한계(본문에 밝힘): 설정 파일에서 이 값을 직접 정해 두면 환경 변수를 쓰지 않음(문서). 런타임이 없는 PC에서 실제로 시험하지는 않음.
- L-2 창마다 다른 PATH:
  - `MSYSTEM`이 있으면 PATH 줄에 'Git Bash 창의 값' 안내를 붙임.
  - 고치는 법은 '새 PowerShell 창에서 다시 점검해 같은 줄이 보일 때만 한 줄씩 지움'으로 바꿈.
  - 증거는 Claude Code가 연 PowerShell 창(MSYSTEM 없음)에서 다시 받음: 폴더 23·겹침 3·없는 폴더 2로, 검토의 PowerShell 창 값과 같음. 처음 기록(Git Bash 창)의 33·8·5는 본문에 비교로 남김.
- L-3 가리기의 빈틈:
  - 새로 가리는 것: `C:\Users` 밖의 내 사용자 이름(3자 이상이면 어디에 있든, 짧으면 경로 한 칸일 때만), 슬래시(`/`) 경로, 이름에 빈칸이 있는 사용자 폴더, 회사 OneDrive 이름(`<조직>`).
  - `C:\Users` 밖에 있는 다른 사람 이름은 가리지 않는 한계로 남기고, 본문 요약·성공 기준·안전 절의 약속을 그만큼 좁힘.
  - 결함 사본 3종을 더함. 실행기 6단계에 가짜 Git Bash 창(사용자 demouser)과 여러 꼴의 경로를 더함.
  - 결함 사본의 시험 메시지는 이 PC의 사용자 폴더·이름만 가리게 함. 넓은 가리기를 쓰면 가짜 이름까지 가려져 '같은 값 != 같은 값'처럼 보였기 때문.
- L-4 비전공자 점검:
  - 자동 설명이 다른 뜻에 걸리던 두 곳을 고침: '설정 저장소' → 'Windows의 설정을 모아 둔 곳', 'Windows 클라이언트' → 'PC용 Windows'.
  - 풀이를 붙임: Node.js·npm·스크립트(.ps1)·Store를 여는 바로 가기·Restricted(원문 "Permits individual commands, but doesn't allow scripts." 확인).
- 참고 반영: git-scm 원문 "The `Git.Git` package in winget is not maintained by the Git for Windows project…"를 확인하고 설치 안내에 한 줄을 더함. 'Python 문서의 권장 방법'은 '안내'로 고침(문서에 '권장'이라는 낱말이 없음).
- 실습: 단위 테스트 11개, 결함 사본 18종 모두 검출, cp949 캡처 — passed.
- 검사: check:content 오류 0·경고 0, check:render 30개, astro check 0 errors, lint, envguard 0건. 상태 in_review.

### 통합 받아 오기와 용어 사전 exclude (총괄 전달 2026-11-29)

- 통합 `fa215ed`(AI-014·EN-009 published, 용어 사전 화면·자동 설명)를 이 브랜치로 받아 옴(병합 커밋 `8f224fe` — 이 브랜치에 IN-001 수정이 먼저 있어 빨리 감기가 안 됨). 겹친 파일 없음.
- §14 표: SW-010·AU-016·DA-005·AI-014·EN-009 상태를 실제 MDX(published)와 맞춤. IN-001 행의 출처 URL 수를 12로 되돌림(`cbee899`에서 결함 사본 수 18로 잘못 적음).
- 용어 사전 `b5fcfea`(용어 파일만): 통합된 `exclude` 필드로, 빌드 결과에서 첫 등장이 다른 뜻에 붙던 곳 13개 표기를 뺌.
  - exception: CR-005 '큰 글자 예외', AD-013 '예외는 `refs/bisect`'·표의 '예외 refs'.
  - log: AI-006 '로그 할인'·'log(1 + …)'.
  - path: EN-001의 계산하는 길 4곳.
  - header: SW-001 웹 페이지 머리글 2곳.
  - token: AU-007 robots.txt의 제품 토큰 2곳.
  - 가이드 MDX는 바꾸지 않음(승인 판 그대로). 다시 빌드해 여섯 글의 첫 등장이 맞는 뜻이거나 없음을 확인.
  - 자동 설명은 글자 조각(코드 앞뒤로 나뉨) 하나 안에서만 맞음. 그래서 AD-013은 '공유됩니다. 예외는'처럼 앞말을 붙여 적음.
  - §6 개발 요청 9의 '예외 일상어'·'로그 할인'·'SI 경로'는 이것으로 해결. '센서 로그'(EN-001·EN-004·EN-009)는 기록이라는 뜻이 맞아 그대로 둠.

### AD-007 기록 (2라운드 세 번째 순환 일곱째 글, 쉬운 말 쓰기 규칙 적용)

- 선정 이유: AD-003(입문)·AD-009(고급)·AD-013(전문가)에 없는 **중급**. 권한·샌드박스·승인 정책은 두 도구에 내장된 기능이라 `official`. 설정 파일을 읽기만 해서 이 PC에서 끝까지 검증 가능.
- 출처(2026-11-29 직접 확인 5개): Claude Code permissions·settings·permission-modes, Codex Agent approvals & security, 요금(비용 문장).
  - permissions 원문: 순서(deny → ask → allow), 별표·빈칸·`:*`·가운데 별표 경고, 복합 명령 구분자와 하위 셸, 깨지기 쉬운 인자 규칙, 보안 경계가 아님, 읽기 전용 명령 목록(바꿀 수 없음), 경로 꼴(`//`·`~/`·`/`·상대, `*`·`**`, Windows `/c/…`), 파일 명령·리디렉션 deny와 한계, WebFetch 도메인, 승인 표, 권한 모드 표.
  - settings 원문: 파일 세 가지, 우선순위, 목록은 합침, 신뢰 전 allow.
  - Codex 원문: 샌드박스 세 가지, `on-request`·`never`, 은퇴한 `untrusted`, 네트워크 기본 꺼짐과 `network_access`, 작업 공간과 `.git`·`.agents`·`.codex`·`.aws` 보호, `--yolo`.
  - 확인하지 못한 것(본문에 밝힘):
    - Claude Code: 규칙이 하나도 맞지 않을 때의 문장(승인 표로 대신함), `./.env`가 아래 폴더까지 닿는지, 경로의 대소문자.
    - settings-reference: 키 설명은 요약으로만 봄(인용하지 않음).
    - Codex: 설정 참조의 `writable_roots`·프로필·`on-failure`(요약만 봄 — 다루지 않거나 '확인한 값이 아님'으로 알림), `never`에서 샌드박스 밖 동작이 막힌다는 문장(이 가이드의 해석으로 밝힘).
- 실습:
  - 단위 테스트 11개.
  - 처음 설정 위험 1·주의 5·참고 2(종료 코드 1)와 도구 호출 15개 판정, 고친 설정 위험·주의 0(종료 코드 0)과 판정이 바뀐 호출 5개.
  - JSON, Codex 설정 5개, 입력 오류 4종, 결함 사본 28종 모두 검출, cp949 캡처 — passed.
  - 예시 설정은 가상 경로(`C:\work\app`, `C:\Users\demo`)만 쓰고, 이 PC의 Claude Code·Codex 설정은 읽지 않음.
- 작성 중 발견: ① 큰따옴표 안의 `$(…)`도 실행되므로 조각으로 꺼냄 ② `Bash(curl https://api.example.com/*)`의 별표가 빈칸을 넘어, 다른 주소와 `-d @.env`를 붙인 명령까지 허용됨(문서의 '깨지기 쉬움'을 재현, 이 도구의 판정) ③ 셸 heredoc의 역슬래시 문제로 예시 파일은 편집 도구로 만든 스크립트로 씀.
- 쉬운 말 쓰기:
  - 30초 요약 '한 줄로'.
  - 처음 나오는 용어 풀이: 권한 규칙·도구 호출·샌드박스·승인 정책·CLI·에이전트·명령 치환·리디렉션·도메인·TOML·하위 명령·프로토콜·gitignore·종료 코드.
  - 선행 지식은 용어 사전 표기(권한 모드·JSON·경로·샌드박스)와 가이드 제목(AD-003).
  - 자동 설명 흉내로 첫 등장 24곳이 맞는 뜻인지 확인.
- 도구 지원: 두 도구 `official`. Claude Code 판정 비교 not-run(CLI 없음), Codex blocked(미설치).
- 검사: check:content 오류 0·경고 0 · check:render 31개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: CR 세 번째 글(CR-005 중급·CR-016 전문가와 다른 입문이나 고급).

### AD-007 검토 반영 (review/step02 `abadcff` '승인 가능', 낮음 3건 — 총괄 전달 2026-11-29)

- 커밋 `cd2d80f`(AD-007 파일만). 용어 exclude 재확인(`9a9af89`)은 '반영 가능'(총괄 전달)이라 고칠 것 없음.
- L-1 권한 모드 `auto`:
  - 본문의 권한 모드 문단과 '하지 못하는 것'에 `auto`(평소에는 묻지 않고, 셸 명령·네트워크 요청 전에 백그라운드 분류기가 확인)와 `permissions.disableAutoMode`를 넣음.
  - `permcheck.py`가 기본 모드 `auto`는 주의, `acceptEdits`·`dontAsk`는 참고, `disableAutoMode` 없음은 참고로 알림.
  - 시험에 모드 4가지와 disable 두 가지를 더하고, 결함 사본 1종을 더함(29종). 고친 예시 설정에 `disableAutoMode: disable`.
  - 처음 설정 결과가 참고 2 → 3으로 바뀜(본문·증거 맞춤).
- L-2: Codex의 'Auto'를 샌드박스 이름처럼 적은 것을 '`workspace-write` + `on-request` 묶음(preset)'으로 바로잡고, `never`와 섞으면 같지 않다고 적음.
- L-3: 30초 요약의 보안 경계(피해 갈 수 없게 막는 벽)·Bash(Claude Code가 명령을 실행하는 셸)·`.git`(Git이 기록을 넣어 두는 숨은 폴더)·curl(웹 주소로 자료를 주고받는 명령)에 풀이.
- 실습 재실행 passed(결함 사본 29종 검출), check:content 오류 0·경고 0, check:render 31개, astro check 0 errors, lint, envguard 0건. 상태 in_review.

### CR-011 기록 (2라운드 세 번째 순환 여덟째·마지막 글, 쉬운 말 쓰기 규칙 적용)

- 선정 이유: CR-003(입문)·CR-005(중급)·CR-016(전문가)에 없는 **고급**. 이 사이트의 '한국어 및 원문 기술 용어 병기' 원칙과 이어지고, 이 PC에서 끝까지 검증 가능. 도구 지원은 CR-005와 같이 `integration`(번역은 도구, 점검은 Python 스크립트).
- 출처(2026-11-29 직접 확인 12개):
  - CommonMark 0.31.2: 4.5 펜스(백틱 펜스의 정보 문자열에 백틱 불가 포함), 4.2 ATX 제목, 6.1 인라인 코드, 6.3 링크.
  - GFM 4.10 표(칸 수가 다르면 표가 아님), Unicode 16.0 3.12.2(TIndex), 우리말샘 조사 7개(을·를·은·는·가·으로·로).
  - Google 개발자 문서 번역 안내, Python Format String Syntax·printf 형식(str 절), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 우리말샘의 이·과·와 풀이(첫 쪽에서 찾지 못함 - 조사 점검에서 뺌), 표준국어대사전 항목 본문(목록만 열림 - 우리말샘으로 대신함).
- 실습:
  - 단위 테스트 9개.
  - 한→영 초안 오류 10·주의 5·참고 3(종료 코드 1), 고친 번역 오류·주의 0.
  - 영→한 초안 오류 1·주의 6(조사 2·병기 2·이름·번역 안 됨), 고친 번역 알릴 것 없음.
  - JSON, 입력 오류 5종, 결함 사본 25종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① 조사를 아무 낱말 뒤에서나 보면 '경로'·'평가'를 잘못 잡음 → 용어집의 한국어 용어 뒤에서만 ② 주석 번역과 코드 변경이 섞이면 처음 다른 줄이 주석 → 주석 줄을 빼고 보임 ③ `100% done`·`10,000줄`·끝까지 안 닫힌 펜스를 시험으로 확인하며 정규식·시험 기대값을 바로잡음.
- 쉬운 말 쓰기:
  - 30초 요약 '한 줄로'.
  - 처음 나오는 용어 풀이: 제목 구조·인라인 코드·자리표시자·병기·받침·CLI·에이전트·체언·종료 코드·결함 사본·정보 문자열.
  - 선행 지식은 용어 사전 표기(마크다운·CSV·인코딩)와 가이드 제목(CR-016).
  - 자동 설명 흉내로 첫 등장 22곳이 맞는 뜻인지 확인.
- 검사: check:content 오류 0·경고 0 · check:render 32개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 2라운드 세 번째 순환(분야별 세 번째 글 8개: SW-010·AU-016·DA-005·AI-014·EN-009·IN-001·AD-007·CR-011)을 모두 in_review 이상으로 올림.

## 15. 3라운드 진행 (브랜치 `content/round-02` 그대로, 2026-11-29 시작)

- 배정: 총괄(2026-11-29) — PLAN_STEP01 §6에 따라 분야별 3개씩 3번 순환, 순서 SW → AU → DA → AI → EN → IN → AD → CR.
  - 각 분야의 남은 주제 중 이 PC의 무료 환경에서 실습 검증이 가능한 것, 난이도 섞기, 쉬운 말 쓰기 규칙 적용.
  - 새 글의 전문 용어가 용어 사전에 없으면 아래 '용어 사전 추가 후보'에 적어 두고, 나중에 묶어서 추가.
- 1건씩 in_review로 올려 보고. 검토 수정 요청이 오면 먼저 처리.

| 순번 | ID | 제목 | 난이도 | 상태 | 공통 실습 | Claude Code | Codex | 출처 URL | 증거 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | SW-003 | 테스트를 포함한 할 일 관리 앱 (`todo-app-with-tests`) | 입문 | in_review | passed | not-run | blocked | 10 | `docs/practice/SW-003/evidence/run-2026-11-29.txt` |
| 2 | AU-002 | 중복 파일 탐색 및 백업 (`duplicate-files-hold-and-undo`) | 입문 | in_review | passed | not-run | blocked | 8 | `docs/practice/AU-002/evidence/run-2026-11-29.txt` |
| 3 | DA-002 | 기초 기술통계 자동화 (`descriptive-statistics-report`) | 입문 | in_review | passed | not-run | blocked | 8 | `docs/practice/DA-002/evidence/run-2026-11-29.txt` |
| 4 | AI-010 | 도구 호출과 승인 단계 (`tool-calls-with-approval`) | 고급 | in_review | passed | not-run | blocked | 8 | `docs/practice/AI-010/evidence/run-2026-11-29.txt` |
| 5 | EN-005 | CAD 파일 메타데이터 검사 (`cad-file-metadata-check`) | 중급 | in_review | passed | not-run | blocked | 15 | `docs/practice/EN-005/evidence/run-2026-11-29.txt` |
| 6 | IN-015 | 성능·캐시 최적화 (`http-cache-performance`) | 전문가 | in_review | passed | not-run | blocked | 9 | `docs/practice/IN-015/evidence/run-2026-11-29.txt` |
| 7 | AD-008 | 반복 워크플로 Skills 설계 (`reusable-skills-design-check`) | 중급 | in_review | passed | not-run | blocked | 6 | `docs/practice/AD-008/evidence/run-2026-11-29.txt` |
| 8 | CR-010 | 퀴즈와 학습 체크리스트 (`quiz-spaced-repetition-checklist`) | 고급 | in_review | passed | not-run | blocked | 4 | `docs/practice/CR-010/evidence/run-2026-11-29.txt` |
| 9 | SW-005 | 로그인·권한이 있는 CRUD 데모 (`login-permission-crud-demo`) | 중급 | in_review | passed | not-run | blocked | 14 | `docs/practice/SW-005/evidence/run-2026-11-29.txt` |
| 10 | AU-010 | 이메일 초안 생성·승인 워크플로 (`email-draft-approval-workflow`) | 고급 | in_review | passed | not-run | blocked | 10 | `docs/practice/AU-010/evidence/run-2026-11-29.txt` |
| 11 | DA-014 | SQLite 분석 프로젝트 (`sqlite-analysis-project`) | 전문가 | in_review | passed | not-run | blocked | 12 | `docs/practice/DA-014/evidence/run-2026-11-29.txt` |
| 12 | AI-003 | 문서 검색형 Q&A 구현 (`document-search-qa`) | 입문 | in_review | passed | not-run | blocked | 7 | `docs/practice/AI-003/evidence/run-2026-11-29.txt` |

### 용어 사전 추가 후보 (새 글에 나왔지만 사전에 없는 말 — 나중에 묶어서 추가)

| 표기(후보) | 별칭 후보 | 처음 쓴 글 | 본문의 풀이 | 메모 |
|---|---|---|---|---|
| 테스트 픽스처 | test fixture, 픽스처 | SW-003 | 시험을 하려고 준비하는 것과 끝난 뒤 정리하는 일 | Python unittest 문서의 정의 |
| 원자적 교체 | atomic replace, 원자적 | SW-003 | 중간 상태 없이 한 번에 바뀌는 | os.replace(POSIX 요구 사항이라고만 밝힘 — Windows는 문서에 없음) |
| 임시 파일 | temporary file, tempfile | SW-003 | (풀이 없이 씀) | tempfile.mkstemp·TemporaryDirectory |
| 인자 | argument, 명령줄 인자 | SW-003 | 명령 뒤에 붙인 값 | argparse |
| 메서드 | method | SW-003 | 클래스 안에 든 함수 | 다른 가이드에도 많이 나옴 |
| ISO 8601 | 국제 표준 날짜 표기 | SW-003 | 국제 표준 날짜 표기 | date.fromisoformat |
| POSIX | 포직스 | SW-003 | 유닉스 계열 운영 체제의 표준 | |
| BOM | byte order mark, UTF-8 BOM | SW-003(검토 반영) | 옛 메모장이 파일 맨 앞에 붙이는 UTF-8 표시 | utf-8-sig |
| 제어 문자 | control character, 제어 글자 | SW-003(검토 반영) | 화면 색을 바꾸는 등 눈에 안 보이는 글자 | ESC 등 |
| fsync | 디스크까지 내려쓰기 | SW-003(검토 반영) | (풀이: 디스크에 강제로 씀) | os.fsync, Windows는 _commit() |
| 펜스 | code fence, 코드 펜스 | CR-011(검토 반영) | 코드 블록을 여닫는 ``` 줄 | CommonMark 4.5 |
| 정규화 | normalization, NFC, NFD | CR-011(검토 반영) | NFD는 낱자로 나눈 꼴, NFC는 다시 합친 꼴 | unicodedata.normalize |
| 자동 링크 | autolink | CR-011(검토 반영) | (풀이 없이 씀) | CommonMark 6.5·GFM |
| 하드 링크 | hard link | AU-002 | 같은 파일에 이름을 두 개 붙인 것 | os.link, st_ino |
| 심볼릭 링크 | symbolic link, symlink, 바로 가기 링크 | AU-002 | 다른 파일을 가리키는 바로 가기 파일 | os.walk followlinks |
| 보관 폴더 | quarantine, 격리 폴더 | AU-002 | (지우지 않고 옮겨 두는 폴더) | 이 가이드의 말 — 사전에 넣을지 검토 |
| 평균 | mean, 산술 평균 | DA-002 | 모두 더해 개수로 나눈 값 | 극단값에 끌림(Python 문서) |
| 중앙값 | median | DA-002 | 크기 순으로 세웠을 때 가운데 값 | 짝수 개면 가운데 두 값의 평균 |
| 표준편차 | standard deviation, stdev | DA-002 | 값들이 평균에서 보통 얼마나 떨어져 있는지 | 표본(n−1)·모집단 구분 |
| 사분위수 | quartile, Q1, Q3 | DA-002 | 크기 순으로 4등분하는 점 | 계산 방법(inclusive·exclusive)에 따라 다름 |
| 사분범위 | IQR, interquartile range | DA-002 | Q3에서 Q1을 뺀 값 | NIST 1.3.5.6 |
| 이상값 | outlier, 이상치 | DA-002 | 다른 값들과 동떨어진 값 | NIST 7.1.6 울타리 |
| LLM | large language model, 대규모 언어 모델 | AI-010 | 글을 읽고 써 주는 대규모 언어 모델 | 본문에서 직접 풀이함 |
| 도구 호출 | tool use, function calling, 함수 호출 | AI-010 | 모델이 정해 둔 도구를 불러 달라고 요청하고, 내 프로그램이 실행해 결과를 돌려주는 방식 | Claude 문서 'Tool use' |
| stop_reason | 멈춤 이유 | AI-010 | 응답이 왜 끝났는지 알려 주는 값(end_turn·tool_use·max_tokens·refusal 등) | Claude 문서 'Handling stop reasons' |
| JSON Schema | 입력 스키마, input_schema | AI-010 | JSON 값의 모양(항목·형식·필수 여부)을 적는 규칙 | 기존 '스키마' 항목의 별칭으로 둘지 검토 |
| 승인 단계 | approval, human in the loop | AI-010 | 위험한 일을 실행하기 전에 사람에게 묻는 단계 | 기존 '권한 모드'와 관계 정리 필요 |
| 병렬 도구 호출 | parallel tool use | AI-010 | 한 응답에서 도구 여러 개를 함께 부르는 것 | 결과는 다음 메시지에 모두 함께 |
| 모의 모델 | mock model, 가짜 모델 | AI-010 | 실제 API 대신 정해 둔 응답을 돌려주는 시험용 객체 | 이 가이드의 말 — 사전에 넣을지 검토 |
| CAD | computer-aided design | EN-005 | 컴퓨터로 도면·3D 모델을 그리는 일, 또는 그 프로그램 | search_aliases에만 있음 |
| STEP | ISO 10303-21, Part 21, STP | EN-005 | CAD 프로그램끼리 3D 모델을 주고받는 표준 교환 형식 | 본문에서 직접 풀이함 |
| DXF | Drawing Interchange Format | EN-005 | AutoCAD 도면을 글자(또는 바이너리)로 적는 교환 형식 | 본문에서 직접 풀이함 |
| 메타데이터 | metadata | EN-005 | 내용 자체가 아니라 내용에 대한 정보(작성자·날짜·단위 등) | 여러 분야에서 쓸 수 있음 |
| 그룹 코드 | group code | EN-005 | DXF에서 다음 줄 값의 종류를 알리는 정수 | DXF 전용 — 사전에 넣을지 검토 |
| 줄리안 날짜 | Julian date | EN-005 | 날짜를 하나의 일련번호로 세는 방식 | DXF 날짜 값 — Autodesk 문서의 예 기준 |
| 캐시 | cache | IN-015 | 받은 응답을 저장해 두었다가 다시 쓰는 곳 | 브라우저(개인)·CDN(공유) 구분 |
| 원 서버 | origin server | IN-015 | 파일을 실제로 가진 서버 | 본문에서 직접 풀이함 |
| 조건부 요청 | conditional request, If-None-Match, If-Modified-Since | IN-015 | '바뀌었으면 보내 달라'고 묻는 요청 | 바뀌지 않았으면 304 |
| ETag | entity tag, 검사값 | IN-015 | 응답 내용의 이름표(바뀌면 달라짐) | 강한·약한 비교 |
| 신선도 | freshness, max-age | IN-015 | 캐시한 응답을 묻지 않고 써도 되는 기간 | RFC 9111 4.2 |
| 압축 | gzip, Content-Encoding | IN-015 | 보내기 전에 줄여서 바이트를 아끼는 것 | Vary: Accept-Encoding과 함께 |
| 스킬 | Skill, SKILL.md, Agent Skills | AD-008 | 반복하는 작업 절차를 적어 두고 AI 도구가 필요할 때 읽게 하는 폴더 | Claude Code·Codex 공통 |
| frontmatter | 머리 설정, YAML frontmatter | AD-008 | 파일 맨 위 --- 사이에 적는 설정 | 본문에서 직접 풀이함 |
| 점진적 공개 | progressive disclosure | AD-008 | 처음에는 이름·설명만 읽고, 쓸 때 본문을 읽는 방식 | Agent Skills 사양 |
| 문맥 | context, 문맥 창 | AD-008 | AI 모델이 한 번에 보고 있는 글의 양 | 기존 context-window 항목과 관계 정리 |
| 간격 반복 | spaced repetition | CR-010 | 기억이 흐려질 즈음 다시 보도록 복습 간격을 점점 늘리는 학습법 | 본문에서 직접 풀이함 |
| SM-2 | SuperMemo 2 | CR-010 | Wozniak(1990)의 간격 반복 계산법 | 원문 sm2.htm |
| E-Factor | 쉬움 정도, easiness factor | CR-010 | 문제마다 쉬운 정도를 나타내는 수(처음 2.5, 최소 1.3) | 본문에서 직접 풀이함 |
| 세션 | session, 세션 토큰, 세션 ID | SW-005 | 로그인한 뒤 서버가 '이 사람이 누구인지' 기억하는 상태와 그 열쇠 값 | OWASP Session Management |
| 쿠키 | cookie, Set-Cookie, HttpOnly, SameSite, Secure | SW-005 | 서버가 브라우저에 맡겨 두고 다음 요청마다 돌려받는 작은 값 | Python http.cookies |
| 인증·권한 | authentication, authorization, 인가 | SW-005 | 인증은 '누구인가'를 확인하는 것, 권한은 '무엇을 해도 되는가'를 정하는 것 | OWASP 두 문서 — 한 항목으로 둘지 둘로 나눌지 검토 |
| CSRF | cross-site request forgery, 교차 사이트 요청 위조 | SW-005 | 다른 사이트가 내 브라우저로 몰래 요청을 보내는 공격 | 본문에서 직접 풀이함 |
| XSS | cross-site scripting | SW-005 | 남의 페이지에 스크립트를 심는 공격 | 이 글은 다루지 않음(풀이만) |
| IDOR | insecure direct object reference | SW-005 | 번호만 바꿔 남의 것을 여는 공격 | OWASP Authorization |
| 솔트 | salt | SW-005 | 비밀번호마다 다른 임의 값(해시에 섞음) | 기존 '해시' 항목과 관계 정리 |
| 비밀번호 해시 | password hashing, scrypt, Argon2id, PBKDF2 | SW-005 | 일부러 느리고 메모리를 많이 쓰게 만든 비밀번호용 해시 | OWASP Password Storage |
| 다중 인증 | MFA, multi-factor authentication, 2단계 인증 | SW-005 | 비밀번호 말고 다른 확인을 하나 더 받는 것 | 이 글에는 구현 없음 |
| 자리표시자 | placeholder, SQL 인젝션, SQL 끼워 넣기 | SW-005 | 값이 들어갈 자리만 표시하는 ?(값을 SQL 문장에 이어 붙이지 않음) | Python sqlite3 |
| 출처 | origin, Origin 머리글 | SW-005 | 요청을 시작한 사이트의 주소(방식·호스트·포트) | 일반어 '출처(참고 문서)'와 겹쳐 exclude 필요 |
| 이메일 머리글 | email header, To, Cc, Bcc, Subject | AU-010 | 메일 맨 위의 '이름: 값' 줄(받는 사람·제목 등) | 기존 '머리글'(HTTP 쪽 풀이)과 관계 정리 |
| SMTP | Simple Mail Transfer Protocol, smtplib | AU-010 | 메일을 서버로 넘기는 약속 | RFC 5321 |
| Message-ID | 메시지 ID | AU-010 | 메일마다 붙는 고유한 이름표 | RFC 5322 3.6.4 — 고친 판은 새 ID |
| RFC | Request for Comments | AU-010 | 인터넷 표준 문서 | 다른 글(IN-015 등)에도 많이 나옴 |
| base64 | Base64 | AU-010 | 글자를 영문·숫자로 바꿔 적는 방식 | 메일 본문·첨부에 씀 |
| 승인 | approval, 사람 승인, human in the loop | AU-010 | 사람이 내용을 보고 '보내도 됨'을 기록하는 단계 | AI-010 후보 '승인 단계'와 합칠지 검토 |
| 중복 실행 방지 | idempotency, 한 번만 | AU-010 | 같은 일을 다시 돌려도 결과가 한 번만 일어나게 하는 것 | SW-010(결제 모의)과 함께 정리 |
| STRICT 표 | STRICT table | DA-014 | 열의 형을 엄격히 지키는 SQLite 표 | SQLite 3.37.0부터 |
| 제약 | constraint, CHECK, NOT NULL, UNIQUE | DA-014 | 표에 들어갈 값의 규칙 | 이름 붙인 CHECK가 오류 문구에 나옴 |
| 외래 키 | foreign key, REFERENCES | DA-014 | 다른 표에 있는 값만 가리키게 하는 제약 | SQLite는 기본으로 꺼짐 |
| 형 맞춤 | type affinity | DA-014 | 열의 형이 '이 형으로 바꿔 보라'는 바람일 뿐인 SQLite의 규칙 | 본문에서 직접 풀이함 |
| NULL | 널, 빈 값 | DA-014 | 값이 없음을 뜻하는 표시 | 집계·비교에서 따로 다뤄짐 |
| 쿼리 | query, SELECT 문 | DA-014 | 데이터베이스에 묻는 SQL 문장 | 기존 'SQL' 항목의 별칭으로 둘지 검토 |
| 창 함수 | window function, OVER, ROWS, RANGE | DA-014 | 앞뒤 줄을 보며 계산하는 함수(누적 합계 등) | 기본 틀 RANGE |
| 실행 계획 | query plan, EXPLAIN QUERY PLAN, SCAN, SEARCH | DA-014 | 데이터베이스가 질문을 어떻게 풀지 적은 것 | 출력 꼴은 판마다 바뀔 수 있음 |
| 기대값 파일 | snapshot, expected output | DA-014 | 바른 결과를 저장해 두고 새 결과와 비교하는 파일 | 처음부터 틀리면 틀린 것을 지킴 |
| BM25 | Okapi BM25 | AI-003 | 흔한 낱말은 가볍게, 드문 낱말은 무겁게 세는 검색 점수 | Lucene 기본 k1 1.2·b 0.75 |
| IDF | inverse document frequency | AI-003 | 드문 낱말일수록 큰 값 | BM25의 한 부분 |
| 두 글자씩 나누기 | bigram, n-gram, CJK bigram | AI-003 | 한글을 붙은 두 글자씩 잘라 조사가 붙어도 겹치게 하는 방법 | 형태소 분석과 다름 |
| RAG | retrieval-augmented generation, 문서 기반 답변 | AI-003 | 찾은 글을 AI에 함께 넘겨 답하게 하는 방식 | 이 글은 앞단 검색만 |
| 환각 | hallucination | AI-003 | AI가 사실이 아니거나 주어진 글과 맞지 않는 내용을 지어내는 것 | Claude 문서 'Reduce hallucinations' |
| 임베딩 | embedding | AI-003 | 글을 뜻이 비슷하면 가까운 숫자 묶음으로 바꾼 것 | AI-005에서 다룰 예정 |
| MRR | mean reciprocal rank | AI-003 | 정답이 몇 위였는지의 역수를 평균한 값 | 평가 지표 |

### SW-003 기록 (3라운드 첫 순환 첫 글)

- 선정 이유: SW는 입문(SW-001)·중급(SW-006)·고급(SW-010)·전문가(SW-015)가 하나씩 있음. 비전공자 지원 결정에 맞춰 **입문** SW-003을 먼저 고름(다음 순환은 SW-005 중급·SW-014 전문가 예정). Python 표준 라이브러리만으로 이 PC에서 끝까지 검증 가능.
- 도구 지원: SW-001과 같이 두 도구 `official`(코드 작성·시험 실행은 두 도구의 기본 기능).
- 출처(2026-11-29 직접 확인 10개):
  - Python unittest(픽스처·케이스·스위트·러너, test로 시작, discover와 test*.py, setUp·tearDown·addCleanup, assertRaises), json(ensure_ascii, JSONDecodeError의 lineno·colno).
  - os.replace(조용히 바꿈, 다른 파일 시스템 실패, 원자적은 POSIX 요구 사항 — 브라우저로 원문 확인), tempfile(mkstemp·TemporaryDirectory), datetime(fromisoformat, 3.11 변경).
  - argparse(잘못된 인자 → 종료 코드 2), sys.exit(0 성공·0 아님 비정상), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: date.fromisoformat이 잘못된 값에 ValueError를 낸다는 문장(문서에 없음 — 시험으로 확인했다고 본문에 밝힘), os.replace의 Windows 동작.
- 실습: 단위 테스트 8개, 따라 하기, 잘못된 입력 4종(종료 코드 2·2·1·2), 깨진 JSON(종료 코드 2, SHA-256 그대로), 결함 사본 16종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① '지운 번호를 다시 씀' 결함은 마지막 번호를 지울 때만 드러나 시험을 고침 ② 손으로 고친 파일의 잘못된 날짜가 목록에서 멈추게 해 읽을 때 확인 ③ 셸 heredoc의 역슬래시 문제를 피해 편집 도구로 씀.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(명령줄·JSON·SHA-256·종료 코드·원자적·테스트 픽스처·메서드·핸들·POSIX·ISO 8601·인자·에이전트·CLI), 선행 지식은 용어 사전 표기(터미널·Python·JSON). 자동 설명 흉내로 첫 등장 22곳이 맞는 뜻인지 확인.
- 검사: check:content 오류 0·경고 0 · check:render 33개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 AU.

### CR-011 검토 반영 (review/step02 `f0fcafa` '수정 후 승인', 중간 1·낮음 4 — 총괄 전달 2026-11-29, 3라운드 AU보다 먼저)

- 커밋 `d55da9c`(CR-011 파일만). §14 표 24행의 출처 URL 수 12 → 13(Python unicodedata 추가).
- M-1 `#`로 시작하는 코드 줄이 '주석만 다름'으로 통과하던 문제:
  - 주석 기호를 코드 블록의 언어 이름으로 정함. `#` 언어는 python·bash·sh·powershell·yaml·toml·ruby·r 등, `//` 언어는 js·ts·java·c·cpp·cs·go·rust·swift·kotlin 등.
  - 언어를 모르거나 없으면 주석으로 낮추지 않음(CSS의 `#id` 변경도 오류).
  - `#!`·`#include`·`#define`·`#pragma`·`#if`·`#region`·`#[`는 언제나 코드로 봄.
  - 시험 8가지(C·CSS·Rust·셔뱅·언어 없음·js 주석·python 주석·js의 #)와 결함 사본 3종을 더함.
- L-1 링크 꼴: 원문을 브라우저로 확인했다.
  - CommonMark 6.3: 주소는 `<…>`나 짝 맞는 괄호, 제목은 따옴표 등. 6.5: 자동 링크는 `<`·`>` 안의 절대 URI와 전자우편.
  - GFM 확장 자동 링크: `www.`·`http(s)://`, 알아보는 자리, 끝 문장부호 `?!.,:*_~` 제외.
  - 고침: 작은따옴표·괄호 제목, `<…>` 주소, 짝 맞는 괄호 주소, 자동 링크, 맨 주소를 셈. 결함 사본 3종을 더함.
  - 작성 중 발견: 처음 시험은 맨 주소 규칙이 대신 잡아 '제목 꼴 모름' 결함 사본이 살아남음 → 상대 경로 링크(`docs/guide.md 'Title'`)를 시험에 더해 잡게 함.
  - 남는 한계(본문에 밝힘): 참조 꼴과 그 정의, 전자우편 자동 링크, 맨 주소의 도메인 검사.
- L-2: 목록 항목 글이 시작하는 칸만큼 더 들여쓴 펜스를 코드 블록으로 읽고, 여는 펜스만큼 들여쓰기를 빼고 비교. 시험과 결함 사본 1종.
- L-3: 읽을 때 `unicodedata.normalize("NFC")`(Python 문서 확인)로 맞춤. NFD 번역에서도 조사·번역 안 됨이 NFC와 같게 나오는 시험과 결함 사본 1종.
- L-4: Unicode·GFM·펜스 풀이.
- 단위 테스트 13개, 결함 사본 33종 모두 검출, 실습 passed, check:content 오류 0·경고 0, check:render 33개, astro check 0 errors, lint, envguard 0건. 상태 in_review.
- 용어 사전 추가 후보(§15): 펜스, 정규화(NFC·NFD), 자동 링크 — 다음에 묶어서 추가할 때 함께 검토.

### SW-003 검토 반영 (review/step02 `c1668c9` '승인 가능', 낮음 3건 — 총괄 전달 2026-11-29)

- 커밋 `2f4581e`(SW-003 파일만).
- L-1 손으로 고친 파일의 칸마다 확인:
  - `id`는 1 이상의 정수이고 서로 다르며, `next_id`는 가장 큰 `id`보다 커야 함.
  - `done`은 true·false만 받음(글자 "false"는 거절 — `bool("false")`가 참이라 끝낸 일로 숨겨지던 것).
  - `due`는 글자나 null(숫자면 추적이 나던 것), 빈 제목 거절. 어긋나면 종료 코드 2, 파일은 그대로.
  - 시험 6가지와 결함 사본 4종을 더함. 실행기 3단계에서 'next_id 1인데 1번이 있음'을 재현.
- L-2 저장·읽기 실패:
  - `main`이 `OSError`를 잡아 '저장하지 못함 … 원래 파일은 그대로'(종료 코드 2), `load`는 권한 오류를 '읽지 못함'(2)으로 알림.
  - 실행기에서 이 PC의 읽기 전용 파일(Windows 읽기 전용 속성)로 재현: 추적 없음, 종료 코드 2, 임시 파일 없음.
  - 시험(바꿔 넣기 실패·읽기 실패 흉내)과 결함 사본 2종을 더함.
- L-3: `\uXXXX`(글자를 번호로 바꿔 적은 꼴)·ASCII(영문·숫자·기본 기호만 담은 오래된 글자 표) 풀이.
- 참고(§5) 반영:
  - BOM 건너뜀(`utf-8-sig`), 제목의 제어 글자(ESC 등) 뺌.
  - 바꿔 넣기 전 `f.flush()`·`os.fsync`(Python os.fsync 원문 확인 — Windows는 `_commit()`). 전원을 끊는 시험은 못 했다고 본문에 밝힘.
  - 고급 확장에 SW-006·SW-015로 가는 한 줄.
  - 각각 결함 사본 1종씩을 더함.
- 실행기: 시험 결과 속 이스케이프된 사용자 폴더 경로(`C:\\Users\\…`)도 `~`로 가리게 고침(사용자 이름은 이미 가려져 있었음).
- 단위 테스트 11개, 결함 사본 25종 모두 검출, 실습 passed, check:content 오류 0·경고 0, check:render 33개, astro check 0 errors, lint, envguard 0건. 상태 in_review.
- 용어 사전 추가 후보(§15)에 더할 말: BOM, 제어 문자, fsync(디스크까지 내려쓰기).

### AU-002 기록 (3라운드 첫 순환 둘째 글)

- 선정 이유: AU는 입문(AU-001)·중급(AU-007)·고급(AU-011)·전문가(AU-016)가 하나씩 있음. 비전공자 지원에 맞춰 **입문** AU-002를 먼저 고름(다음 순환은 AU-010 고급·AU-014 전문가 예정). Python 표준 라이브러리로 이 PC의 NTFS에서 끝까지 검증 가능(하드 링크 포함).
- 도구 지원: AU-016과 같이 두 도구 `integration`(중복 찾기 기능이 내장된 것이 아니라 Python 스크립트를 실행).
- 출처(2026-11-29 직접 확인 8개): Python hashlib(file_digest·바이너리 모드·3.11), os(scandir·DirEntry — Windows에서 DirEntry.stat의 st_ino·st_dev·st_nlink는 0, walk followlinks, stat_result st_ino·st_dev·st_nlink·st_mtime_ns·FAT32 2초, rename — Windows는 대상이 있으면 FileExistsError, 다른 파일 시스템은 실패할 수 있음), os.path.samefile, shutil.move(대상이 있으면 os.rename에 따라 덮어쓸 수 있음 → 쓰지 않음), csv(newline=''), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: OneDrive 같은 동기화 폴더에서의 동작(본문 '하지 못하는 것'에 밝힘), 심볼릭 링크 실제 생성(Windows에서 권한이 필요해 시험은 os.path.islink를 흉내).
- 실습: 단위 테스트 9개, 예시 파일 10개(같은 사진 3장·같은 보고서 2개·크기만 같은 사진·하드 링크·빈 파일)로 찾기(묶음 2·200.0 KiB)·드라이런(파일·폴더 그대로)·옮기기 3개·다시 찾기·되돌리기(SHA-256이 처음과 같음), 입력 오류 3종, 결함 사본 18종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① 드라이런이 보관 폴더를 미리 만들고 있었음 → --apply일 때만 만들고 드라이브 확인은 가장 가까운 상위 폴더로 ② 찾을 폴더 안의 보관 폴더를 다시 찾아 사본을 또 셈 → 옮긴 목록이 든 폴더는 건너뜀 ③ 시험에서 '보고서 - 복사본.txt'의 ' - '가 메시지 구분자와 겹쳐 rsplit으로 고침 ④ 기대값의 바이트 수(17 B)를 실제 출력으로 바로잡음.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(SHA-256·드라이런·CSV·하드 링크·심볼릭 링크·CLI·에이전트·종료 코드·결함 사본·file index), 선행 지식은 용어 사전 표기(터미널·경로·해시)와 가이드 제목(AU-001). 자동 설명이 '파일 인덱스'를 사전 '인덱스'(다른 뜻)에 붙여 'file index'로 적음.
- 검사: check:content 오류 0·경고 0 · check:render 34개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 DA.

### DA-002 기록 (3라운드 첫 순환 셋째 글)

- 선정 이유: DA는 입문(DA-001)·중급(DA-005)·고급(DA-010)·전문가(DA-015)가 하나씩 있음. 비전공자 지원에 맞춰 **입문** DA-002를 먼저 고름(다음 순환은 DA-007 중급·DA-014 전문가 예정). Python 표준 라이브러리(statistics)로 이 PC에서 끝까지 검증 가능.
- 도구 지원: DA-001과 같이 두 도구 `integration`(통계 기능이 내장된 것이 아니라 Python 스크립트를 실행).
- 출처(2026-11-29 직접 확인 8개): Python statistics(mean의 이상값 민감, median 짝수, stdev·pstdev, variance 베셀 보정, quantiles 방법과 10분위수 예, StatisticsError), csv(newline=''), NIST e-Handbook 7.1.6(울타리 1.5·3×IQ, 약한·극단)·1.3.5.1(평균·중앙값, 꼬리에 극단값이면 중앙값)·1.3.5.6(표준편차 N−1, IQR), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: NIST e-Handbook의 이용 조건(공공 저작물이라는 문장을 찾지 못해 링크만 걸고 문장은 옮기지 않음), 엑셀 사분위수 함수와의 대응(본문에 밝힘).
- 실습: 단위 테스트 7개, 예시 자료(가상 지점 3곳 × 10일) 보고서(종료 코드 1, 극단 이상값 2, 평균 150.4·중앙값 123), 사분위수 방법 비교(Q1 96·94.5), 고친 자료 종료 코드 0·마크다운, 입력 오류 4종, 결함 사본 17종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① 울타리 경계 시험이 값을 더하면 사분위수가 바뀌어 되지 않음 → 울타리 위에 값이 있는 자료를 찾아 시험 ② 보고서 문장의 조사가 열 이름에 따라 틀림('매출(원)는') → 조사가 필요 없는 문장으로 ③ envguard가 변수 이름 key를 비밀 대입으로 봄 → gname으로 바꿈 ④ 셸 명령 치환 안에서 CR 세기가 잘못 나와 Python으로 다시 셈(모두 LF).
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(평균·중앙값·표준편차·사분위수·이상값·IQR·베셀 보정·CLI·에이전트·마크다운·BOM), 선행 지식은 용어 사전 표기(CSV·터미널)와 가이드 제목(DA-001). 자동 설명 흉내로 첫 등장 20곳이 맞는 뜻인지 확인.
- 검사: check:content 오류 0·경고 0 · check:render 35개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 AI.

### AI-010 기록 (3라운드 첫 순환 넷째 글)

- 선정 이유: AI는 입문(AI-002)·중급(AI-006)·고급(AI-012)·전문가(AI-014)가 하나씩 있음. 이번 순환에 입문이 연달아 나와(AU-002·DA-002) 총괄 요청대로 **고급** AI-010을 고름. 실제 API 없이 모의 모델로 형식 규칙까지 이 PC에서 끝까지 검증 가능.
- 도구 지원: 두 도구 `integration`(루프가 내장 기능이 아니라 Python 스크립트를 쓰고 실행).
- 출처(2026-11-29 직접 확인 8개): Claude 도구 사용 문서 overview(클라이언트·서버 도구, stop_reason tool_use, strict)·define tools(name 정규식, description, input_schema)·handle tool calls(tool_use·tool_result 필드, 결과는 바로 다음에·글보다 먼저 — 어기면 400, 빠진 결과의 오류 문장, is_error와 재시도 한도)·parallel tool use(결과를 다음 user 메시지에 모두 함께, 나눠 보내면 병렬 호출이 줄어듦, disable_parallel_tool_use), stop reason 문서(종류와 뜻, 잘린 tool_use는 더 큰 max_tokens로 다시, refusal은 HTTP 200), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 결과 순서가 tool_use 순서와 같아야 하는지(문서에서 규칙을 찾지 못해 '이 도구의 선택'으로 밝힘), strict: true의 실제 동작(API를 부르지 않음), SDK의 도구 실행 기능(소개만 하고 실행하지 않음).
- 실습: 단위 테스트 9개, 시나리오 7개 종료 코드(0·0·0·1·1·1·0), 승인 없이 바꾸는 도구 0개 실행, 잘못 만든 루프 세 가지 모의 400·바른 꼴 통과, JSON 감사 기록, 모르는 시나리오 종료 코드 2, 결함 사본 17종 모두 검출, cp949 캡처 — passed. 실제 Claude API는 부르지 않음(not-run, 본문에 밝힘).
- 작성 중 발견: 모의 API가 tool_use가 있는 assistant 메시지 다음만 검사해 '응답의 tool_use를 빼고 이어 붙임' 결함 사본이 살아남음 → tool_result마다 바로 앞 assistant 메시지의 tool_use에 대한 답인지 검사
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(LLM·JSON·CLI·JSON Schema·max_tokens·결함 사본·종료 코드·에이전트), 선행 지식은 용어 사전 표기(API·JSON·Python)와 가이드 제목(AI-012). 본문의 가이드 언급에 제목을 붙임(AD-007·AD-009·IN-006). 자동 설명 흉내로 첫 등장 23곳 확인('클라이언트'는 '서버' 항목의 별칭으로 연결되며 풀이에 클라이언트 설명이 있어 그대로 둠).
- 검사: check:content 오류 0·경고 0 · check:render 36개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 EN.

### EN-005 기록 (3라운드 첫 순환 다섯째 글)

- 선정 이유: EN은 입문(EN-001·EN-004)·중급(EN-007)·고급(EN-009)이 있음. 이번 순환의 앞 글이 입문·입문·고급이라 **중급** EN-005를 고름. 하드웨어·유료 프로그램 없이 Python 표준 라이브러리와 손으로 만든 예시 파일로 이 PC에서 끝까지 검증 가능(EN-010 MATLAB·EN-011 Arduino·EN-012 Raspberry Pi·EN-013 ROS2는 이 PC에서 검증할 수 없어 제외). 다음 순환은 EN-014 전문가·EN-002 입문 예정.
- 도구 지원: 두 도구 `integration`(CAD 기능이 내장된 것이 아니라 Python 스크립트를 쓰고 실행).
- 출처(2026-11-29 직접 확인 15개): ISO 10303-21 제3판 작업 그룹 문서(WG11 N304, 2015-07-30, STEP Tools 사본 — 6.2·8.1·8.2.2~8.2.4·6.4.3·5.6·6.4.5·12.2.5.3·머리말), STEP Tools EXPRESS 문서 5쪽(si_unit·si_prefix·si_unit_name·length_unit·conversion_based_unit, step_merged_ap_schema), Autodesk AutoCAD 2024 DXF Reference 6쪽(General DXF File Structure·About Group Codes·HEADER Section Group Codes·Special Handling of Date/Time Variables·Writing a DXF File·About Binary DXF Files — 브라우저로 열어 확인, 자바스크립트로 그리는 쪽이라 web-fetch로는 빈 쪽), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 발행된 ISO 표준 본문(유료 — 작업 문서로 확인했다고 본문에 밝힘), 스키마 이름과 AP 번호의 대응, 모델 전체의 단위를 묶는 인스턴스, DXF 파일의 글자 인코딩 규칙, HEADER 표에 없는 변수($LASTSAVEDBY는 표에 없어 다루지 않음), measure_with_unit의 값 위치(환산 값은 읽지 않고 가리키는 단위만 봄).
  - 라이선스: ISO 작업 문서는 ISO 저작권, Autodesk 문서는 CC BY-NC-SA 3.0(별도 표시 없는 부분) — 문장을 옮기지 않고 사실만 요약·링크.
- 실습: 단위 테스트 10개, 예시 폴더(STEP 2·DXF 1) 검사 종료 코드 1, 작성자 칸만 비운 사본(5번째 줄만 바뀜·DATA 해시 같음·덮어쓰기 거부), 형식 오류 5종 종료 코드 2, cp949 DXF는 --encoding으로 읽음, JSON, --internal, 문서의 날짜 예(2451544.91568287 = 1999-12-31 21:58:35) 재현, 결함 사본 22종 모두 검출, cp949 캡처 — passed. 예시 파일은 손으로 만든 가짜라 실제 CAD 출력은 not-run(본문에 밝힘).
- 설계에서 정한 것: ① 인치 환산 단위는 mm를 기준으로 정의되므로, LENGTH_UNIT을 모두 후보로 보면 늘 '단위가 여럿' 경고가 남 → 환산 값이 가리키는 단위는 '환산 기준'으로 따로 둠(시험·결함 사본) ② 사본 만들기가 원본의 위치를 그대로 쓰도록 주석을 같은 길이의 공백으로 바꿈(시험).
- 작성 중 있었던 일: 처음에는 $LASTSAVEDBY(마지막 저장자)도 검사하려 했으나 Autodesk HEADER 표에 없어 다루지 않음. 셸 heredoc 안에서 정규식의 탭·줄바꿈 표기(역슬래시 t·n)가 실제 탭·줄바꿈으로 바뀌어 코드가 깨짐 → Python 스크립트 파일로 고침.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(STEP·스키마·DXF·해시·CLI·복합 인스턴스·그룹 코드·줄리안 날짜·종료 코드·에이전트), 선행 지식은 용어 사전 표기(Python)와 가이드 제목(EN-007). 자동 설명 흉내로 첫 등장 23곳 확인(header 항목은 '머리 구역'과 맞물리지 않음).
- 검사: check:content 오류 0·경고 0 · check:render 37개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 IN.

### IN-015 기록 (3라운드 첫 순환 여섯째 글)

- 선정 이유: IN은 입문(IN-001·IN-002)·중급(IN-006)·고급(IN-012)이 있고 전문가가 없어 **전문가** IN-015를 고름. 127.0.0.1의 표준 라이브러리 서버와 가짜 시계로 이 PC에서 끝까지 검증 가능(IN-007·008 Docker, IN-009 Cloudflare 배포는 이 PC·무료 범위에서 검증할 수 없어 제외). 다음 순환은 IN-004·IN-011 등에서 고를 예정.
- 도구 지원: 두 도구 `integration`(캐시 기능이 내장된 것이 아니라 Python 스크립트를 쓰고 실행).
- 출처(2026-11-29 직접 확인 9개): RFC 9111(3·4.1·4.2·4.2.1~4.2.4·4.3.1·4.3.3·4.3.4·5.1·5.2.2·5.3), RFC 9110(8.8.1·8.8.2.1·8.8.3·8.8.3.2·8.8.3.3·13.1.2·13.1.3·13.2.2·15.4.5·12.5.5·8.4·6.6.1·5.6.7), RFC 8246(2), Python 3.14 http.server(운영 경고·ThreadingHTTPServer·protocol_version)·gzip(compress의 mtime 기본값 0 — 3.14에서 바뀜)·email.utils(formatdate usegmt·parsedate_to_datetime), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 실제 브라우저의 휴리스틱·새로고침 동작, CDN(공유 캐시) 동작, Codex 샌드박스에서 127.0.0.1 연결이 되는지. RFC 9110에 'Accept-Encoding으로 고르면 Vary를 보내야 한다'는 별도 문장은 없음(일반 규칙과 예만 있음 — 본문은 예와 일반 규칙으로만 씀). no-cache를 '저장은 되지만 확인 필요'로 적은 문장은 RFC에 없어, 본문은 '확인 전에는 쓰면 안 됨, 저장을 막는 뜻은 아님'으로 씀.
- 실습: 단위 테스트 9개, 예시 사이트 빌드(CSS·JS 이름에 해시), 경로별 응답 헤더 6가지와 같은 ETag의 304, 127.0.0.1 원 서버로 다섯 번 방문(캐시 없음 30회·47,920B → 정책 20회·14,483B → 정책+gzip 20회·2,145B, 가정한 시간 1.55s → 1.00s — 측정값 아님), JSON, 입력 오류 4종, 결함 사본 20종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① 캐시가 헤더 이름을 소문자로만 찾아 원 서버 응답을 그대로 넘기면 Cache-Control·Vary를 못 읽음(시험이 잡음) → 저장할 때 소문자로 ② 처음에는 SVG에도 해시 이름을 붙여 기본 규칙(max-age=300)이 한 번도 쓰이지 않음 → CSS·JS만 해시 이름으로 바꿔 짧은 max-age의 재검증 비용도 보이게 함 ③ 새 배포 때 바뀐 파일의 수정 시각을 그대로 두면 Last-Modified가 바뀌지 않음 → 바뀐 파일은 배포 시각, 고친 HTML은 가리키는 파일 중 가장 늦은 시각 ④ Git Bash에서 /index.html 인자가 Windows 경로로 바뀌어 404(사이트 밖 경로를 막는 검사가 동작) → 본문에 PowerShell에서 실행하라고 적음 ⑤ 분야 이름을 infrastructure로 적어 check:content가 막음 → infra.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(원 서버·개인 캐시·immutable·휴리스틱·결함 사본·에이전트 등), 선행 지식은 용어 사전 표기(HTTP·HTTP 상태 코드·헤더·Python·해시). 자동 설명 흉내로 첫 등장 28곳 확인('예외'가 '제외'의 뜻으로 잡혀 문장을 바꿈).
- 검사: check:content 오류 0·경고 0 · check:render 38개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 AD.

### AD-008 기록 (3라운드 첫 순환 일곱째 글)

- 선정 이유: AD는 입문(AD-003)·중급(AD-007)·고급(AD-009)·전문가(AD-013)가 하나씩 있음. 이번 순환에 입문이 많아 **중급** AD-008을 고름. 두 CLI 없이도 문서의 규칙(이름·설명·필드·읽는 곳)을 점검 도구로 흉내 내어 이 PC에서 끝까지 검증 가능. 다음 순환은 AD-004 입문·AD-014 전문가 예정.
- 도구 지원: 두 도구 `official`(두 공식 문서가 스킬을 지원) — 다만 실제 스킬 실행은 not-run·blocked이고, 공통 실습은 점검 도구.
- 출처(2026-11-29 직접 확인 6개): Claude Code Skills 문서(위치 표·같은 이름·중첩·frontmatter 표·문자열 치환·!명령·부르는 방식 표·allowed-tools·500줄·Agent Skills 표준), ChatGPT Learn Build skills(영어 원문 ?site_locale=en을 브라우저로 직접 확인 — 기본 주소는 AI 번역 한국어 쪽으로 넘어감, web-fetch는 일부만 요약으로 받아 다시 확인함), Agent Skills 사양(이름·설명·선택 필드·점진적 공개·폴더·참조 깊이·skills-ref validate), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: Claude Code의 이름 글자 규칙과 길이(읽은 범위에 없음 — 사양을 따름), 시작 폴더와 부모 폴더에 같은 이름이 있을 때 Claude Code의 선택, Codex가 Claude Code 전용 필드를 어떻게 다루는지, 사양 문서의 라이선스(표시 없음), skills-ref validate 실행(설치하지 않음), Windows 심볼릭 링크로 한 벌만 두는 방법.
- 실습: 단위 테스트 8개, 예시 스킬 3개(경고 0·9·0), 새 뼈대 경고 0·덮어쓰기 거부, 가짜 저장소의 읽는 곳(시작 폴더 둘), 두 사본 비교, JSON, 입력 오류 5종, 결함 사본 21종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① discover가 시작 폴더 자신의 .claude/skills를 중첩으로 분류(부모 폴더 비교를 한 단계 잘못함 — 손으로 돌려 보다 발견) → 고치고 시험·결함 사본 ② 보고 문장에서 따옴표 친 이름 뒤 조사가 틀림('Release_Notes'은) → 조사가 필요 없는 꼴로 ③ 결함 사본 출력의 KeyError: '…' 줄을 envguard가 비밀 대입으로 봄 → 실행기가 KeyError(… 없음) 꼴로 적게 함 ④ heredoc 안의 \n이 실제 줄바꿈으로 바뀌어 시험 수정이 실패 → Edit 도구로 고침.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(frontmatter·Agent Skills 사양·CLI·에이전트·문맥·점진적 공개·종료 코드·결함 사본), 선행 지식은 용어 사전 표기(마크다운·Python)와 가이드 제목(AD-003·AD-007). 자동 설명 흉내로 첫 등장 25곳 확인.
- 검사: check:content 오류 0·경고 0 · check:render 39개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 첫 순환 CR(이 순환의 마지막).

### CR-010 기록 (3라운드 첫 순환 여덟째 글 — 순환 끝)

- 선정 이유: CR은 입문(CR-003)·중급(CR-005)·고급(CR-011)·전문가(CR-016)가 하나씩 있음. 이번 순환이 입문 셋·중급 둘·고급 하나·전문가 하나여서 **고급** CR-010을 골라 맞춤. 원문(SM-2)과 표준 라이브러리만으로 이 PC에서 끝까지 검증 가능. 다음 순환은 CR-004 입문·CR-014 전문가 예정.
- 도구 지원: 두 도구 `integration`(퀴즈·복습 기능이 내장된 것이 아니라 Python 스크립트를 쓰고 실행).
- 출처(2026-11-29 직접 확인 4개): SuperMemo 2: Algorithm(P. A. Wozniak, 1990 석사 논문을 1998년 웹에 옮김 — 1~7단계, 간격과 올림, 점수 0~5, E-Factor 식 두 꼴과 q=4, 하한 1.3, 3점 미만·4점 미만, 글 앞부분의 1.1~2.5), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 원문의 이용 조건(표시 없음 — 식과 규칙만 요약·링크), 간격을 바뀐 EF로 계산할지(원문이 분명히 적지 않음 — 바뀐 값으로, 본문에 밝힘), 같은 날 다시 푼 답이 일정에 주는 영향(원문에 없음 — 일정은 첫 답으로, 본문에 밝힘), 다른 플래시카드 프로그램의 가져오기 형식.
  - 원문 안의 차이: 앞부분 'E-Factor 1.1~2.5' ↔ 알고리즘 '1.3 아래로 내려가지 않음' — 알고리즘 단계를 따름(evidence 항목에 적음).
- 실습: 단위 테스트 10개, 예시 퀴즈 5문제·체크리스트 점검, SM-2 점수 열(1·6·17·48·128·1·6·16일), 가짜 날짜 사흘 복습(같은 날 다시, 1·6·15일), 체크리스트 진행률, 입력 오류 4종(깨진 기록은 그대로), 결함 사본 21종 모두 검출, cp949 캡처 — passed.
- 작성 중 발견: ① 진행률 기준을 처음에 '두 번 이상 연달아 맞힘'으로 적었으나, 틀린 답도 n=1(새로 외운 것으로 봄)이 되어 맞지 않는 말이었음 → '두 번째 복습 통과(n≥2)'로 고침 ② 시험 기대값을 잘못 적음(q-304는 n 1이라 아직 0/2) → 시험을 고침 ③ 표 안의 인라인 코드 속 세로 막대(\|)가 렌더에서 어떻게 보일지 확인할 수 없어(in_review 쪽은 dist에 없음) 말로 바꿈.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(간격 반복·E-Factor·CLI·JSON·에이전트·종료 코드·결함 사본), 선행 지식은 용어 사전 표기(마크다운·JSON·Python)와 가이드 제목(IN-015). 자동 설명 흉내로 첫 등장 24곳 확인.
- 검사: check:content 오류 0·경고 0 · check:render 40개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 다음: 3라운드 두 번째 순환 SW(SW-005 중급 예정).

### 3라운드 검토 반영: AU-002 · DA-002

- **AU-002 `acb9564`** (review/step02 `b3b6be7`, 수정 후 승인 → 재확인 대기, in_review 유지)
  - M-1(중간): Windows의 os.walk(followlinks=False)가 정션 안으로 들어가고 os.path.islink가 정션에 거짓이라, 찾을 폴더 안 정션 너머(밖)의 파일을 보관 폴더로 옮기던 문제.
    - 고침: 폴더마다 link_kind()로 링크·정션(os.path.isjunction)·재분석 지점(isjunction이 없으면 os.lstat의 FILE_ATTRIBUTE_REPARSE_POINT)을 보고 건너뜀. 옮기기 직전 plan_moves에서 실제 위치(realpath)가 찾을 폴더 안인지 다시 확인(두 겹).
    - 시험 2개(mklink /J로 만든 정션 — 관리자 권한 없이, 3.12 미만 대비 재분석 지점 확인, 찾을 폴더 밖 파일), 결함 사본 3종(정션을 따라감, 재분석 지점을 못 봄, 옮기기 전 재확인 없음).
    - 실습 10단계에서 검토자 재현(자료\연결 → 바깥, 바깥\원본.jpg가 옮겨짐)이 막힘: '정션 폴더 건너뜀', '중복 파일이 없습니다', 바깥 파일 해시 그대로, 보관 폴더 생기지 않음.
  - L-1: KiB(키비바이트, 1 KiB = 1,024바이트)·정션·재분석 지점 풀이, 핵심 교훈에 '고른 폴더 밖으로 나가지 않기', 흔한 오류에 '정션 폴더 건너뜀' 줄.
  - 참고 반영: OneDrive 등 온라인 전용 파일이 찾기의 SHA-256 계산 때문에 내려받힐 수 있음 → '하지 못하는 것'에 주의, evidence·검증 표에 not-run으로 적음(확인하지 못함). --exclude 대소문자 참고는 이번에 고치지 않음.
  - 실습 재실행 passed: 시험 11개(건너뛴 것 없음), 결함 사본 21종 모두 검출, check:content·check:render·astro check·build·lint·envguard 통과.
- **DA-002 `e340541`** (review/step02 `ddba6ff`, 승인 가능 → 재확인 대기, in_review 유지)
  - L-1: '숫자가 하나라도 있으면 숫자 열' → 빈칸이 아닌 값의 절반 이상이 숫자이고 앞에 0이 붙은 정수(01234)가 없을 때만 숫자 열. --text 열,열로 글자 열을 정할 수 있고, 글자 열로 본 까닭을 보고서에 적음. 본문 '하지 못하는 것'에 앞에 0이 없는 숫자 코드 열의 한계와 피하는 법(--text·--columns).
  - L-2: 보고서 숫자 fmt를 소수 둘째 자리까지 반올림(끝의 0은 지움, 지수 표기 없음, 0.01 미만은 유효 숫자 3자리)으로. 9999.6 → 9,999.6, 1234.5 → 1,234.5, 0.00001234 → 0.0000123. 예시 보고서 값도 바뀜(평균 150.4 → 150.45 등 — 본문·결과 블록을 증거와 맞춤).
  - L-3: 표본·모집단(표본은 전체 가운데 일부를 모은 자료, 모집단은 알고 싶은 전체), NIST(미국 국립표준기술연구소의 통계 안내서) 풀이.
  - 참고 반영: 밑줄 숫자(1_000)는 숫자로 보지 않음.
  - 시험 9개(코드 열 판정·보고서 숫자 표기 추가), 결함 사본 23종(6종 추가), 실습 9단계에서 검토자 재현(상품·우편번호·사번 열, 9999.6·1234.5·0.00001234) 확인. check 전부 통과.
- 작성 중 있었던 일: DA-002 9단계의 기대 평균을 손으로 잘못 셈(7,744.57) → 실제 (9999.6×2 + 1234.5)/3 = 7,077.9로 고침(도구는 맞았음).

### 3라운드 검토 반영(둘째 묶음): EN-005 · AD-008 · AI-010 · IN-015 · CR-010

- **EN-005 `05a3702`** (review/step02 `6d80390`, 수정 후 승인 → 재확인 대기, in_review 유지)
  - M-1: STEP DATA 구역의 PERSON·ORGANIZATION·ADDRESS(PERSONAL_ADDRESS·ORGANIZATIONAL_ADDRESS 등) 레코드를 보지 않아, 작성자 칸만 비운 사본이 '경고 없음'(종료 코드 0)으로 나옴 → 이 레코드의 글자 값을 경고(--internal이면 참고), redact는 사본에 남은 레코드를 알리고 종료 코드 1. 예시 파일 bracket_mm.step에 가짜 사람·조직·주소 레코드(example.com) 추가. 출처: STEP Tools EXPRESS person·organization·address·personal_address·organizational_address·global_unit_assigned_context(직접 확인, source_urls 5개 추가).
  - L-1: 모델이 쓰는 mm(GLOBAL_UNIT_ASSIGNED_CONTEXT가 가리킴)를 환산 기준으로만 봐 INCH 하나로 보고함 → 환산 값 말고 다른 문장도 가리키면 후보에 남겨 '여럿' 경고.
  - L-2: DXF 날짜 inf·1e400·너무 큰 수에서 처리되지 않은 예외(종료 코드 1) → '날짜로 읽지 못함'(참고), jdate는 종료 코드 2.
  - L-3: 전제에 EN-007, 16진수·엔터티·EXPRESS 풀이. N304 표기: '작업 그룹 문서'·'발행된 표준 본문이 아님' → 'WG11이 N304로 배포한 제3판 본문(문서 스스로 국제 표준 본문이라고 적음), ISO 발행본과 편집상 다를 수 있음'으로 바로잡음. 이 기록의 EN-005 항목('발행된 ISO 표준 본문(유료 — 작업 문서로 확인했다고 본문에 밝힘)')도 같은 뜻으로 읽어 주세요.
  - 참고 반영: 정책 단위 대소문자 무시(DXF), \P…\ 지시는 '하지 못하는 것'에 적음.
  - 시험 11개·결함 사본 26종, 실습 재실행 passed.
- **AD-008 `2b87a40`** (review/step02 `7f10e15`, 수정 후 승인 → 재확인 대기)
  - M-1: 따옴표 없는 값에 ': '가 있거나 ':'로 끝나거나 YAML 예약 문자(백틱·@·*·&·!·%·#·{·}·|·>·,·?)로 시작하면 표준 YAML이 읽지 못하는데 통과시킴 → 형식 오류(종료 코드 2)와 '따옴표로 감쌀 것'. 본문에 Claude Code 문서의 'YAML이 읽히지 않으면 필드 없이 읽힘'과 그 결과(disable-model-invocation 등이 빠질 수 있음)를 적음. 실습 7단계에 'Use when:' 스킬(종료 코드 2) 추가.
  - L-1: 여러 줄 명령 블록(```!)도 먼저 실행되는 명령으로 알림. L-2: 전제에 Python, 턴·YAML·map 풀이.
  - 참고 반영: Codex 출처 주소를 ?site_locale=en으로, 중급 실습을 임시 폴더에서, Claude Code의 이름 규칙 문장 바로잡음. 이름 대소문자 비교·claude.ai 업로드는 이번에 고치지 않음.
  - 시험 9개·결함 사본 24종, 실습 재실행 passed.
- **AI-010 `871a624`** (review/step02 `b506648`, 승인 가능 → 재확인 대기)
  - L-1: '결과를 user 메시지 여러 개로 나누면 400'은 문서 근거 없음 → Messages API 참조(직접 확인: 연속한 user·assistant 차례는 하나로 합쳐짐)대로 모의 API가 먼저 합침. 본문은 '오류는 아닐 수 있으나 병렬 호출이 줄어듦(병렬 도구 문서)'으로. source_urls에 Messages API 참조 추가.
  - L-2: 모의 API가 첫 결과 앞의 글만 보던 것 → 마지막 결과 앞까지(결과 사이의 글도 400). L-3: 400·user·assistant 차례 풀이.
  - 참고 반영: --max-iterations 1 이상, 그 밖의 stop_reason도 종료 코드 1, '모델의 글은 정해 둔 것 — 결과 줄로 판단', 증거 명령에 -B. 승인 화면의 보이지 않는 서식 문자·빈 content·같은 id 두 번은 이번에 다루지 않음.
  - 결함 사본 19종, 실습 재실행 passed.
- **IN-015 `8ab3ab0`** (review/step02 `9ae1a84`, 승인 가능 → 재확인 대기)
  - L-1: 잘못된 Expires(0·-1·abc)를 휴리스틱으로 하루 신선하게 둠 → RFC 9111 5.3(직접 확인: 잘못된 날짜, 특히 0은 이미 만료)대로 0초, Date가 없으면 받은 시각(4.2.1).
  - L-2: 빌드가 상대 경로 참조를 고치지도 검사하지도 않음 → HTML 위치 기준으로 풀어 고치고 없는 파일을 막음, 작은따옴표 속성은 멈춤, https: 등은 그대로, href="/"는 index.html 확인.
  - L-3: immutable의 HTTPS 조건(RFC 8246 3절, 직접 확인)을 본문에, http://로 브라우저 확인할 때의 차이도 적음. L-4: 전제에 해시·dict·예외, 신선도·나이 풀이.
  - 참고 반영: no-store 응답이 오면 이 요청의 옛 항목을 지움, 'POST는 405, PUT·DELETE·OPTIONS는 501'(이 PC에서 확인). CSS url()·JS import는 '하지 못하는 것'에.
  - 결함 사본 25종, 실습 재실행 passed.
- **CR-010 `ed7f4fe`** (review/step02 `d591d0b`, 승인 가능 → 재확인 대기)
  - L-1: 부동소수 오차로 딱 정수인 곱이 하루 길어짐(225 × 2.24 = 504일인데 505일) → Fraction으로 곱한 뒤 올림, 점수 열 3,3,3,3,4,5,5,5 시험(… 225 → 504)·결함 사본.
  - L-2: 전제에 IN-015·dict·datetime, id 풀이. 참고 반영: 마지막 복습보다 이른 --today는 멈춤, --new 0 이상, sm2의 잘못된 점수는 종료 코드 2, E-Factor 위쪽 끝(2.5 넘음)과 바뀐 EF의 예(5,5,5,5 → 50일 대 옛 EF 48일), 요약의 '(원문 6단계 …)'.
  - 결함 사본 23종, 실습 재실행 passed.
- 공통: 네 글(EN-005·IN-015·AD-008·CR-010)의 본문 '전제'를 frontmatter prerequisites와 맞춤. 같은 문제를 찾는 검사는 §6 개발 요청 10.
- 검사(다섯 글 모두): check:content 오류 0·경고 0 · check:render 40개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 작성 중 있었던 일: ① EN-005 실행기의 옛 결함 사본 한 줄이 바뀐 코드와 맞지 않아(단위 비교에 lower 추가) 실행기가 멈춤 → 고쳐 다시 실행 ② AI-010 결함 사본 두 줄을 실행기의 꼴과 다르게 적음 → 바로잡음 ③ IN-015의 no-store 시험이 Vary 값 비교에 걸려 실패 → '이 요청에 쓰였을 항목'을 지우는 쪽으로 고침(설계가 더 정확함).

### 3라운드 재확인 반영: AU-002 · DA-002

- **AU-002 `a17ecd6`** (재확인 review/step02 `fe1d066` — 승인 가능, 새 낮음 R-1 반영, in_review 유지)
  - R-1: '옮기기 직전 한 번 더 확인'이 실제로는 계획을 세울 때만 있었음. 재현 ① 계획 뒤 폴더가 정션으로 바뀌면 바깥 파일을 옮김 ② 보관 폴더 안에 미리 있는 정션으로 사본이 넘어감(종료 코드 0).
    - 고침: apply_moves가 os.rename 바로 앞에서 원본의 실제 위치(찾을 폴더 안)·원본 경로의 각 단계·옮길 곳(보관 폴더 쪽 경로의 각 단계)에 링크·정션·재분석 지점이 없는지 다시 보고, 있으면 건너뜀(종료 코드 1). 찾을 폴더 자체가 정션이면 실제 위치를 알림(참고 반영).
    - 시험 2개(두 재현)·결함 사본 2종·실습 11단계(보관 폴더 안의 정션, mklink /J). 본문 성공 기준·작업 흐름 문장을 실제 동작과 맞춤.
  - 재실행 passed: 시험 13개, 결함 사본 23종.
- **DA-002 `c94a347`** (재확인 review/step02 `7428692` — 승인 가능, 새 낮음 R-1·R-2 반영, in_review 유지)
  - R-1: NaN·#N/A·없음 같은 표시가 절반을 넘거나 수량 열에 05 하나만 있어도 숫자 열이 조용히 글자 열로 바뀜(종료 코드 0) → 숫자가 있는데 판정으로 글자 열이 된 열은 '주의'(앞 0 값은 줄 번호와 함께)와 종료 코드 1. --text로 직접 정한 열과 --by 열은 예외. JSON에도 converted·note.
  - R-2: 0.01~1 사이 값이 소수 둘째 자리라 비율 자료가 구별 안 됨 → 1 미만은 유효 숫자 3자리(0.015·0.0099·0.00365), 지수 표기 없음.
  - 시험 조건(결측 표시가 많은 열·05 하나·--text 지정, 1 미만 값 표기)·결함 사본 2종, 실습 9단계에 nan.csv·rate.csv·--text 지정 실행 추가. 재실행 passed: 시험 9개, 결함 사본 25종.
- 검사(두 글): check:content 오류 0·경고 0 · check:render 40개 · astro check 0 errors · build·lint 통과 · envguard 0건.
- 작성 중 있었던 일: DA-002 실행기의 옛 결함 사본 줄 하나가 바뀐 종료 코드 줄과 맞지 않아 실행기가 멈춤 → 고쳐 다시 실행. 보고 문장에서 '--text 상품로'처럼 조사가 틀려 조사가 필요 없는 문장으로 바꿈.
- 다음: 3라운드 두 번째 순환 SW.

### SW-005 기록 (3라운드 두 번째 순환 첫 글)

- 선정 이유: SW는 입문(SW-001·SW-003)·중급(SW-006)·고급(SW-010)·전문가(SW-015)가 있음. 두 번째 순환을 **중급**으로 시작하고, 사용자 데이터·권한을 서버에서 다루는 주제(CLAUDE.md '권한 제어' 원칙)를 표준 라이브러리만으로 이 PC에서 끝까지 검증할 수 있어 SW-005를 고름.
- 도구 지원: 두 도구 `integration`(로그인·권한 기능이 내장된 것이 아니라 Python 서버 코드를 쓰고 시험을 돌림).
- 출처(2026-11-29 직접 확인 14개): OWASP Cheat Sheet 다섯 — Password Storage(Argon2id 먼저, scrypt N=2^17·r=8·p=1, PBKDF2 600,000회, 고유한 솔트), Session Management(64비트 이상·직접 만들면 128비트 이상, HttpOnly·Secure 꼭 필요, SameSite=Strict(권장)·Lax 직접 적기, __Host-, 권한이 바뀌면 새 세션, 쉬는 시간 15~30분·절대 4~8시간, 서버 쪽 무효화), CSRF Prevention(세션·요청마다 토큰, 머리글이 숨은 칸보다 안전, 쿠키로 보내지 않기, SameSite는 대부분의 배포에서 대신 못 함, Sec-Fetch-Site가 주된 신호·Origin 확인으로 되돌아가기 꼭 필요), Authorization(기본은 거부, 모든 요청, 클라이언트 확인에 기대지 않기, IDOR), Authentication(같은 일반 문구, 응답 코드로도 샘, 셈은 계정에, 1초에서 두 배로 늘리는 잠금의 예, MFA) · Python 3.14.10 문서 여섯(hashlib scrypt 솔트 약 16바이트·maxmem 32 MiB, secrets 32바이트(2015년 기준)·기본 길이는 바뀔 수 있음, hmac.compare_digest, sqlite3 자리표시자, http.cookies samesite(3.8), http.server 운영 사용 경고) · 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 실제 브라우저의 쿠키 처리(SameSite·Secure·__Host-)와 HTTPS(시험은 쿠키를 직접 다룸), Codex 샌드박스에서 127.0.0.1 연결, 관리자 비밀번호를 Read-Host로 직접 입력하는 줄(가짜 값으로 바꾸기만 확인).
  - OWASP Cheat Sheet Series는 CC BY-SA 4.0 — 문장을 옮기지 않고 권고를 우리말로 요약·링크(license_notes에 적음).
- 실습: 단위 테스트 8개, 127.0.0.1 실제 서버로 28장면 시연(모두 기대대로), 비밀번호 해시 꼴, 관리자 만들기는 환경 변수로만·입력 오류, 결함 사본 21종 모두 검출, cp949 캡처 — passed. 토큰·해시 값은 기록에서 가리고 꼴만 남김.
- 이 도구가 정한 것(본문에 밝힘): 잠금 숫자(셋째까지 그냥, 넷째부터 1·2·4…초, 최대 15분 — OWASP는 숫자를 정하지 않음), 남의 메모는 404, 관리자는 남의 메모를 읽고 지우기만, 비밀번호 8자 이상, 시연·시험은 scrypt N을 줄여 빠르게(저장 기본값은 2^17).
- 작성 중 발견: ① 실패 횟수를 저장한 트랜잭션 안에서 거절(예외)해 저장이 되돌려지고 잠금이 걸리지 않음 — 28장면 시연의 '잠긴 동안 맞는 비밀번호'가 200을 받아 잡음 → 셈을 먼저 저장한 뒤 거절 ② sqlite3 연결을 with로만 써서 닫히지 않아 Windows에서 임시 DB를 지우지 못했고, 로그인 안에서 연결을 겹쳐 열어 database is locked → 요청마다 커밋·닫기를 하는 연결 도우미, 현재 세션은 쓰기 묶음 앞에서 읽음 ③ 시험용 가짜 비밀번호가 envguard에 걸림 → 띄어쓰기가 든 문장으로 바꿈(envguard 0건) ④ 본문 초안의 PowerShell 비밀번호 입력 줄(ConvertFrom-SecureString -AsPlainText)이 이 PC의 Windows PowerShell 5.1에 없는 옵션이라 NetworkCredential로 바꾸는 방법으로 고쳤고, `$env:이름 = 식` 꼴이 envguard에 걸려 Set-Item 꼴로 바꿈(가짜 값으로 확인).
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(CRUD·scrypt·세션 토큰·CSRF·솔트·IDOR·HTTPS·Argon2id·MFA·OWASP·HttpOnly·SameSite·세션 고정·자리표시자·XSS·트랜잭션·결함 사본·에이전트), 선행 지식은 용어 사전 표기(HTTP·HTTP 상태 코드·JSON·SQL·해시)와 가이드 제목(SW-006). 자동 설명 흉내로 첫 등장 확인 — Python 모듈 이름 secrets가 '비밀정보'로, DB 커밋이 Git '커밋'으로 잡혀 코드 표기·다른 말로 바꿈.
- 검사: check:content 오류 0·경고 0 · check:render 41개 · astro check 0 errors · build·lint 통과 · envguard 0건(글·실습 폴더).
- 다음: 두 번째 순환 AU.

### 3라운드 재확인 반영(둘째 묶음): AD-008 · EN-005 · 용어 사전 CSS

- **AD-008 `db48fc0`** (재확인 review/step02 `4a8d069` — 수정 후 승인 유지, 새 중간 R-1 반영, in_review 유지)
  - R-1: PyYAML·npm yaml이 둘 다 거부하는데 통과하던 꼴 7가지(둘째 단계 줄의 탭, `key:true`, 작은따옴표 안의 `It's`, 큰따옴표 안의 큰따옴표, 콜론 뒤 탭, `- `로 시작하는 값, 덜 들여쓴 블록 줄).
    - 고침: 막을 꼴을 하나씩 더하지 않고 읽을 꼴만 받는 방식(허용 목록)으로 frontmatter 읽기를 다시 짬. 줄(`key: 값`·`- 목록`·한 단계 map·`|`·`>`·`|-`·`>-`), 값(작은따옴표 안 `''`, 큰따옴표 안 `\"`·`\\`·`\n`·`\t`, 한 줄 `[목록]`, true·false, 따옴표 없는 한 줄 글)만 읽고 나머지는 형식 오류(종료 코드 2).
    - 함께 막은 것: 표준 YAML이 숫자·날짜·참거짓·빈 값으로 읽는 따옴표 없는 값(`1.0`·`2026-11-29`·`yes`·`~`), 보이지 않는 글자, `|+`·`|2`, `>` 블록의 더 들여쓴 줄, map 줄의 들여쓰기 차이. `-`·`?`·`:`는 바로 뒤가 빈칸일 때만 예약 문자로 봄(`-good`은 표준 YAML처럼 읽음). `|`·`>`는 끝 줄바꿈 하나를 남김(표준 YAML과 같게).
    - 시험 1개(일곱 꼴과 함께 막은 꼴, 읽어야 하는 꼴), 결함 사본 10종, 실습 7단계에 작은따옴표 안 `It's` 예. 본문: 성공 기준 1을 허용 목록으로, 핵심 교훈·흔한 오류에 `''` 규칙, 하지 못하는 것에 '표준 YAML은 읽는데 이 도구는 멈추는 꼴'(목록 안의 map — Claude Code `hooks` 등)과 '최종 확인은 표준 YAML 파서로', 검증 표의 시험 수(전부터 8개로 남아 있던 것도 10개로).
  - 재실행 passed: 시험 10개, 입력 오류 7종, 결함 사본 34종.
- **EN-005 `c292d50`** (재확인 review/step02 `fbd7991` — 승인 가능, 참고 2건 반영, in_review 유지)
  - (b) 사람 레코드를 고르려고 PERSON·ORGANIZATION·ADDRESS가 글자 어디든 든 문장을 읽어, 제품 설명에 'IP ADDRESS'와 `\P…\`가 함께 있으면 파일 전체가 형식 오류로 멈춤(오탐) → 글자 값을 빼고 레코드 이름('=' 바로 뒤, 복합 인스턴스 안)으로만 고름. 시험 조건 3개(그 문장, 레코드 이름 고르기, 사람 레코드 안의 `\P…\`는 지금처럼 형식 오류)·결함 사본 1종.
  - (a) '하지 못하는 것'에 사람·조직·주소 레코드 밖의 글자 칸(제품 설명·사용자 속성)은 보지 않음과, 실제 CAD 프로그램이 사용자 속성을 어떤 레코드로 내보내는지 확인하지 못했음을 적음. `\P…\` 줄도 '읽는 레코드 안에서만 멈춤'으로 고침.
  - 재실행 passed: 시험 11개, 결함 사본 27종.
- **용어 사전 `da4d9ee`** (총괄 전달 — 개발 담당 참고: 새 '전제' 경고에서 'CSS 기초'가 HTML로 잡힘)
  - 판단: CSS는 HTML과 다른 말이고 5개 글(공개 SW-001·CR-003·CR-005, 검토 중 CR-011·IN-015)과 전제 두 줄('CSS 기초(선택)'·'CSS 선택자 기초')에 나와, 별칭에서 빼기만 하지 않고 따로 항목 `css`를 둠. HTML 항목의 별칭에서 'CSS'를 뺌.
  - 공개 영향: 공개 글 셋의 자동 설명이 바뀜(전에는 CSS에 HTML 설명이 붙었고, HTML·CSS 중 먼저 나온 쪽에만 붙음). 다섯 글 모두 CSS·HTML이 각자 맞는 문장에 처음 붙는 것을 자동 설명 흉내로 확인. 따로 커밋함.
- 검사: check:content 오류 0·경고 0(용어 63개) · check:render 41개 · astro check 0 errors · build·lint 통과 · 단위 테스트 262개 통과 · envguard 0건(두 글·실습 폴더).
- 작성 중 있었던 일: ① AD-008의 '탭' 결함 사본이 살아남음 — 보이지 않는 글자 검사(isprintable)가 탭도 잡아서 → 탭은 따로 알리고 보이지 않는 글자 검사는 탭을 빼고 보게 나눠, 결함 사본을 따로 둠(보이지 않는 글자 시험 추가) ② Bash heredoc 안의 `\t`가 실제 탭으로 바뀌어 코드에 들어감 → Write로 만든 스크립트로 다시 고치고 탭 0개 확인 ③ 기존 시험 `name: -good`이 새 규칙에 막혀, 표준 YAML처럼 `-`·`?`·`:`는 바로 뒤가 빈칸일 때만 막게 고침.
- 다음: 3라운드 두 번째 순환 AU.

### AU-010 기록 (3라운드 두 번째 순환 둘째 글)

- 선정 이유: AU는 입문(AU-001·AU-002)·중급(AU-007)·고급(AU-011)·전문가(AU-016)가 있음. 두 번째 순환이 중급(SW-005)으로 시작해 **고급** AU-010을 고름(첫 순환 기록의 예정대로, AU-014 전문가는 세 번째 순환). 실제 메일을 보내지 않고 127.0.0.1의 시험 서버와 보낼 편지함 폴더만으로 이 PC에서 끝까지 검증 가능.
- 도구 지원: 두 도구 `integration`(메일 기능이 내장된 것이 아니라 템플릿·초안을 쓰고 Python 스크립트를 돌림).
- 출처(2026-11-29 직접 확인 10개): RFC 5322(2.1.1 줄 길이 998·78, 3.6 필수 머리글은 날짜·보내는 사람, 3.6.1 Date는 보낼 준비가 된 때, 3.6.4 Message-ID SHOULD·한 판에 하나·고친 판은 새 ID), RFC 5321(4.2.2 응답 번호, 4.5.2 점으로 시작하는 줄), Python 3.14.10 문서 넷(email.policy SMTP·utf8·verify_generated_headers(3.13), email.utils make_msgid 기본 domain은 이 PC 이름·formatdate·parseaddr strict(3.13), smtplib sendmail 반환 사전·SMTPRecipientsRefused·send_message는 Bcc를 보내지 않음, string.Template substitute KeyError·$$·is_valid·get_identifiers(3.11)), Claude Code 권한 규칙(deny → ask → allow, Bash 규칙은 보안 경계가 아님)·권한 모드, Codex 보안·요금.
  - 이 PC에서 따로 확인: 줄바꿈이 든 값을 머리글·주소에 넣으면 ValueError(3.14.7), parseaddr('kim')은 ('', 'kim')으로 받아 줌 → 주소는 도구가 따로 좁게 검사.
  - 확인하지 못한 것: 실제 SMTP 서버(로그인·암호화)와 메일 프로그램에서 .eml 열기, Codex 샌드박스에서 127.0.0.1 연결, 보내는 도중 프로세스 강제 종료.
- 실습: 단위 테스트 10개, 초안 4개·본문 전체 검토·만든 사람 승인 거부·승인 뒤 바뀜·시험 서버(550 거절, 다시 돌려도 한 번만)·답 없이 끊김(다시 보내지 않고 resolve)·보낼 편지함·입력 오류 4종, 결함 사본 22종 모두 검출, cp949 캡처 — passed. 본문의 PowerShell 명령도 Windows PowerShell 5.1에서 그대로 실행(4통 저장, 종료 코드 0). 기록에서는 Message-ID·날짜·해시·포트를 가림(PC 이름·사용자 이름 0건 확인).
- 이 도구가 정한 것(본문에 밝힘): 한 통에 받는 사람 한 명, Cc·Bcc 없음, 주소는 좁은 꼴만, 칸당 200자, 만든 사람은 승인 못 함(정책으로 끌 수 있음), 127.0.0.1·localhost·::1만.
- 작성 중 발견: ① 처음 검토 화면은 본문 두 줄만 보여 줬는데 승인은 내용 전체의 해시에 묶임 → 본문 전체를 보여 주고 결함 사본으로 고정 ② 줄이 긴 한글 본문은 Python이 base64로 적어 초안을 바이트로 고치는 시험이 실제로는 아무것도 바꾸지 못함(손 시험에서 발견) → 시험·실행기는 메일을 풀어 본문을 바꾼 뒤 다시 씀, 본문에 'review로 본다'고 밝힘 ③ 시험 서버가 '받고도 답하지 않고 끊기'를 할 때 메일을 저장하지 않으면 '모름'의 위험(이미 도착)이 드러나지 않아, 저장한 뒤 끊게 바꿈 ④ 증거의 들여쓴 Date 줄이 가려지지 않아 날짜 꼴로 가리게 고침, resolve 문구의 '이(가)'를 조사 없는 꼴로.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(.eml·해시·CLI·머리글·Message-ID·Cc·Bcc·SMTP·base64·RFC·encoded word·사전(dict)·8bit·에이전트·결함 사본), 선행 지식은 용어 사전 표기(CSV·JSON·해시·Python)와 가이드 제목(AD-007). 자동 설명 흉내로 첫 등장 확인.
- 검사: check:content 오류 0·경고 0 · check:render 42개 · astro check 0 errors · build·lint 통과 · envguard 0건(글·실습 폴더).
- 다음: 두 번째 순환 DA.

### SW-005 검토 반영 (review/step02 `414bb27` '수정 후 승인', 중간 1·낮음 3·참고 — 총괄 전달 2026-11-29)

- **SW-005 `38dffe3`** (in_review 유지)
  - M-1 잠금의 경쟁 조건: 실패 셈을 읽고 → 비밀번호 확인 → '읽은 값+1'을 써서, 동시 요청이 잠금 검사를 한꺼번에 지나가고 셈이 사라짐(검토자: 틀린 40개 동시 → 40개 모두 확인·셈 4, 30개 묶음의 마지막 맞는 비밀번호 → 로그인).
    - 고침: 비밀번호 확인 **전에** 한 쓰기 트랜잭션(`BEGIN IMMEDIATE`) 안에서 잠금을 보고 이번 시도를 셈에 먼저 더함(`count_attempt`). 잠겨 있으면 확인하지 않음. 성공하면 셈을 지움. 동시에 도는 비밀번호 확인은 2개까지(`threading.BoundedSemaphore`, 10초 넘게 자리를 못 얻으면 503) — 동시 로그인마다 128 MiB를 쓰던 메모리 문제도 함께.
    - 시험: 틀린 29개의 확인을 붙잡아 둔 채 같은 묶음의 맞는 비밀번호를 보냄 → 401, 확인까지 간 요청 4개, 셈 4, 동시 확인 최대 2(세 번 되풀이해 모두 통과). 결함 사본 '셈을 확인 뒤에 더함'·'동시 확인 수를 제한하지 않음'.
  - L-1: 비밀번호 15~128자(OWASP Authentication — MFA가 없으면 15자 미만은 약함, 최대 길이는 64자 이상 허용, NIST SP800-63B를 근거로 듦). 요청문도 15~128자로.
  - L-2: 메모 번호 경로를 `\d{1,18}`로(더 길면 없는 경로 404), 숫자가 아닌 `Content-Length`는 400과 연결 닫기, `handle`이 `sqlite3.OperationalError`는 503, 그 밖의 예외는 500(내용은 서버 쪽 출력에 예외 이름만). 시험 1개(실제 서버에 `abc`·`-1`)·조건 2개·결함 사본 3종.
  - L-3: MiB·KiB·scrypt의 N·r·p(OWASP 원문의 'CPU/memory cost·block size·parallelization')·PBKDF2·OpenSSL·`nosniff` 첫 등장에 풀이.
  - 참고 반영: 가짜 해시를 서버를 열 때 미리 만듦(첫 '없는 아이디'만 느리던 것), `http://localhost:포트` 출처도 받음(시험·결함 사본), '하지 못하는 것'에 잠금으로 남을 막을 수 있음(OWASP: 잠금이 서비스 거부에 쓰이지 않게)·없는 아이디의 셈 줄이 쌓임·많은 요청(OWASP: 해시 비용이 크면 CPU를 바닥내는 서비스 거부)·여러 서버면 공유 저장소에서 셈, 고급 확장에 `secure_cookie`는 코드에서 `App(…, secure_cookie=True, origin=…)`로(serve 옵션은 넣지 않음 — HTTPS로 확인하지 못해서), 로그인 화면을 붙이면 로그인 전 세션의 토큰(OWASP CSRF 'Login CSRF').
  - 출처 다시 확인(2026-11-29, 내장 브라우저): OWASP Authentication(15자·64자·잠금의 서비스 거부), Password Storage(해시 비용과 서비스 거부, 1초 기준, scrypt 매개변수의 뜻), CSRF Prevention(로그인 전 세션 pre-session).
  - 재실행 passed: 시험 10개(8 → 10), 28장면, 결함 사본 28종(21 → 28). 검사: check:content 오류 0·경고 0 · check:render 42개 · astro check 0 errors · build·lint 통과 · envguard 0건.
  - 작성 중 있었던 일: 새 시험이 처음에는 동시 확인 수를 `ca.MAX_HASHING`과 비교해, 그 값을 바꾼 결함 사본이 살아남음 → 시험에 기대값 2를 직접 적음.
- **다음에 고칠 때 함께(총괄 전달, 지금은 손대지 않음):** AU-002 재확인 2의 낮음(review/step02 `04eb031`) — `undo`가 원래 자리 경로에 나중에 생긴 정션을 보지 않음. AU-002는 승인 단계로 가므로 이번에는 기록만 함.
- 다음: 3라운드 두 번째 순환 DA.

### DA-014 기록 (3라운드 두 번째 순환 셋째 글)

- 선정 이유: DA는 입문(DA-001·DA-002)·중급(DA-005)·고급(DA-010)·전문가(DA-015)가 있음. 두 번째 순환이 중급(SW-005)·고급(AU-010)으로 와서 **전문가** DA-014를 고름(첫 순환 기록의 예정 중 하나, DA-007 중급은 세 번째 순환). Python에 든 SQLite(이 PC 3.50.4)만으로 이 PC에서 끝까지 검증 가능.
- 도구 지원: 두 도구 `integration`(데이터베이스가 내장된 것이 아니라 SQL·Python을 쓰고 시험을 돌림).
- 출처(2026-11-29 직접 확인 12개, 내장 브라우저): SQLite 문서 여덟 — Datatypes(NUMERIC 형 맞춤·비교·날짜 전용 형 없음), STRICT Tables(3.37.0, 형 여섯, SQLITE_CONSTRAINT_DATATYPE, '123'·'xyz' 예), Aggregate Functions(avg는 글자를 0으로·결과는 실수, count(X)·count(*), sum NULL·total 0.0), Window Functions(기본 틀 RANGE·peer, 3.25.0), Foreign Keys(기본 꺼짐·연결마다·기본값을 짐작하지 말 것), EXPLAIN QUERY PLAN(SCAN·SEARCH, 출력 꼴은 바뀔 수 있음), Query Optimizer Overview(인덱스를 쓰는 WHERE 꼴), Date And Time Functions(date()는 YYYY-MM-DD) · Python sqlite3(isolation_level·autocommit, with는 커밋·되돌림만 하고 닫지 않음, sqlite_version) · 권한 모드·Codex 보안·요금.
  - 이 PC에서 따로 확인: date('2026-02-30')은 '2026-03-02', date('2026-3-5')는 NULL(둘 다 날짜 검사에 걸림), 보통 표의 INTEGER 열에 'n/a'는 글자로 들어감.
  - 확인하지 못한 것: 큰 자료에서의 속도, 다른 SQLite 판의 실행 계획 꼴, 다른 데이터베이스.
- 실습: 단위 테스트 9개(분석 결과 5개를 SQL과 따로 Python으로 다시 계산해 맞춤), 정상 넣기·틀린 줄 7개 되돌림(DB 파일 없음)·거절 파일, 보고서 5개가 기대값과 같음, 실행 계획(범위 SEARCH·함수를 씌우면 SCAN 위반), 함정 8가지, 읽기 전용(DELETE 거절)·입력 오류 3종, 결함 사본 17종(코드 11·SQL 6) 모두 검출, cp949 캡처 — passed. 본문의 PowerShell 명령도 Windows PowerShell 5.1에서 그대로 실행(모두 종료 코드 0).
- 이 도구가 정한 것(본문에 밝힘): 지역 여섯 곳, 금액은 원 단위 정수, 상태 셋, 날짜는 'YYYY-MM-DD'만, 이미 있는 DB에는 넣지 않음, 쿼리 파일 하나에 문장 하나.
- 작성 중 발견: ① 없는 날짜(2026-02-30)도 date()가 다른 날로 바꿔 돌려줘 같은 CHECK가 잡음(본문에 밝힘) ② 결과 표의 한글 칸이 두 칸 너비라 줄이 어긋나 east_asian_width로 맞춤 ③ 실행기 5단계의 계획 발췌가 다른 쿼리의 SCAN 줄까지 섞어 04 블록만 잘라 보이게 고침 ④ 자동 설명 흉내에서 DB의 '커밋'이 Git '커밋'으로 잡혀 COMMIT·확정으로 바꿈.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(STRICT 표·CHECK·외래 키·실행 계획·쿼리·CLI·NULL·형 맞춤·BLOB·ISO 8601·창 함수·자리표시자·에이전트·결함 사본), 선행 지식은 용어 사전 표기(SQL·데이터베이스·CSV·트랜잭션·인덱스·Python)와 가이드 제목(DA-001). 자동 설명 흉내로 첫 등장 확인.
- 검사: check:content 오류 0·경고 0 · check:render 43개 · astro check 0 errors · build·lint 통과 · envguard 0건(글·실습 폴더).
- 다음: 두 번째 순환 AI.

### AU-010 검토 반영 (review/step02 `3df172a` '수정 후 승인', 중간 2·낮음 1·참고 — 총괄 전달 2026-11-29)

- **AU-010 `d425302`** (in_review 유지)
  - M-1 사람이 보지 못한 머리글·첨부가 승인되어 나감: 승인은 파일 전체 해시에 묶이는데 `review`는 받는 사람·제목·본문만 보여 줌. 초안을 고칠 수 있는 쪽(이 절차에서는 AI)이 From·Reply-To·다른 머리글·첨부를 넣으면 보이지 않은 채 승인·발송(첨부면 `review`가 `KeyError`로 멈춤).
    - 고침: 초안은 이 도구가 만드는 꼴만 받음(허용 목록) — 머리글 From·To·Subject·Message-ID·MIME-Version·Content-Type·Content-Transfer-Encoding만 각 한 번, From은 `policy.json`과 같게(이름·주소), 본문은 text/plain 한 부분, Message-ID는 만들 때와 같게. 아니면 승인·보내기를 막음(보내기 직전에도 다시 봄).
    - `review`는 모든 머리글과 여러 부분이면 부분마다 종류·파일 이름·크기·해시를 보여 주고 멈추지 않음. 만든 뒤 바뀐 초안은 `--changed-ok`로만 승인.
    - 시험 1개(검토자 T1·T1b 재현 + 승인 뒤 Reply-To를 더한 초안은 보내지 않음)·결함 사본 5종(허용 목록·From 비교·여러 부분·첨부 목록 보이기·--changed-ok), 실행기 8단계.
  - M-2 send를 동시에 두 번 돌리면 모두 두 번 나감(검토자: 4명에게 8통), `--outbox`는 임시 상태 파일 이름이 겹쳐 PermissionError.
    - 고침: draft·approve·send·resolve는 작업 폴더의 잠금 파일 `.maildraft.lock`을 `os.open(O_CREAT|O_EXCL)`로 잡고, 이미 있으면 종료 코드 2("다른 실행이 … 쓰는 중", 남은 잠금은 사람이 확인하고 지우라고 안내), 끝나면 지움. 상태는 잠금 안에서 읽음. `save_state`는 `tempfile.mkstemp`로 실행마다 다른 임시 이름. 보내기는 해시를 확인한 바로 그 바이트로 만든 메시지를 보냄(참고의 '보내기 직전 다시 읽기' 틈도 없앰).
    - 시험 2개(시험 서버를 한 통에 0.4초로 늦추고 첫 실행이 잠금을 쥔 동안 둘째 실행 → 둘째는 종료 코드 2, 받은 메일 4통, 잠금·임시 파일이 남지 않음 — 네 번 되풀이해 모두 통과 / 남은 잠금이면 approve 거부, review는 됨)·결함 사본 2종, 실행기 9단계. `smtpsink`에 delay(시험용) 추가.
  - L-1: 만든 사람 이름을 NFKC·casefold·빈칸과 구분 글자(유니코드 Pd·Pc·Po) 지우기로 맞춰 비교 — `claude-code␣`·`Claude-Code`·`claude‐code`(U+2010)·`claude_code`·`CLAUDE CODE`·전각 글자 모두 거부, 시험·결함 사본 1종. 본문에 '실수를 막을 뿐 일부러 다른 이름은 막지 못함'.
  - 참고 반영: '하지 못하는 것'에 127.0.0.1에서 받아 바깥으로 전달하는 메일 프로그램이 있으면 실제로 나갈 수 있음(시험 서버 포트만 쓸 것)·여러 PC가 공유 폴더를 함께 쓰는 경우의 잠금은 확인 안 함, '메일의 일부만' 줄을 '다루지 않으며 있으면 막음'으로, 실무 변형에 '정책 파일도 검토 대상으로'.
  - 재실행 passed: 시험 14개(10 → 14), 결함 사본 29종(22 → 29), 실행기 13단계. 검사: check:content 오류 0·경고 0 · check:render 43개 · astro check 0 errors · build·lint 통과 · envguard 0건.
  - 작성 중 있었던 일: 실행기의 '--limit' 결함 사본 기준 문장이 바뀐 코드와 맞지 않아 실행기가 멈춤 → 고침. 여러 부분 메일의 경계 글자(boundary)가 실행마다 달라 증거에서 가림. 완성 결과물의 review 줄을 새 꼴로 바꿈.
- **다음에 고칠 때 함께(총괄 전달, 지금은 손대지 않음):** AD-008 재확인 2의 '다음에 고칠 것' — `|` 블록의 첫 빈 줄, metadata 키 `on`, `yes`에 대한 안내 문구. AD-008은 승인 단계로 가므로 이번에는 기록만 함.
- 다음: 3라운드 두 번째 순환 AI.

### AI-003 기록 (3라운드 두 번째 순환 넷째 글)

- 선정 이유: AI는 입문(AI-002)·중급(AI-006)·고급(AI-010·AI-012)·전문가(AI-014)가 있음. 두 번째 순환이 중급(SW-005)·고급(AU-010)·전문가(DA-014)로 와서 **입문** AI-003을 고름. AI 모델 없이 검색·출처·'모르면 모른다고'·평가까지 이 PC에서 끝까지 검증 가능(답을 만드는 모델 단계는 요청문 파일까지만).
- 도구 지원: 두 도구 `integration`(검색 기능이 내장된 것이 아니라 Python 스크립트를 쓰고 돌림).
- 출처(2026-11-29 직접 확인 7개, 내장 브라우저): Lucene 9.12.0 BM25Similarity API 문서(기본 k1 1.2·b 0.75, k1·b의 뜻, idf 식, 평균 길이, Okapi at TREC-3)·소스(tf = freq / (freq + k1 * (1 - b + b * dl / avgdl))), Elasticsearch CJK bigram 필터(한중일 두 글자씩, Lucene CJKBigramFilter, 옆 글자가 없으면 한 글자 — 주소가 elastic.co/docs/reference/…로 바뀌어 새 주소를 씀), Claude 문서 Reduce hallucinations(모른다고 해도 된다고·주어진 문서만·인용과 출처·없애지는 못함 — 주소가 platform.claude.com으로 넘어가 새 주소를 씀), 권한 모드·Codex 보안·요금.
  - 확인하지 못한 것: 요청문을 실제 모델에 보냈을 때의 답, 큰 문서 묶음의 속도, 한국어 형태소 분석과의 비교.
- 실습: 단위 테스트 8개(BM25 점수를 손계산과 소수 12자리까지 맞춤), 색인(파일 5·조각 24), 질문(찾음·찾지 못함·놓침), 평가 12문항과 네 방식 비교·점수 틈, 흔한 낱말 예, 오래된 색인, 입력 오류 3종, 결함 사본 12종 모두 검출, cp949 캡처 — passed. 본문의 PowerShell 명령도 Windows PowerShell 5.1에서 그대로 실행(index·ask 0, eval 1 — 기대한 결과).
- 평가 결과를 그대로 밝힘: 두 글자씩 + BM25는 1위 8/10·3위 안 9/10, "환불은 언제까지 받을 수 있어?" 하나를 놓쳐 eval은 '기준 미달'(종료 코드 1). 이 작은 묶음에서는 '두 글자씩 + 맞은 수만'이 3위 안 10/10으로 BM25보다 하나 더 맞혔음(본문의 비교표에 그대로) — BM25의 이점(흔한 낱말을 IDF로 낮춤)은 따로 만든 예로 보임.
- 이 도구가 정한 것(본문에 밝힘): '찾았다'의 1위 점수 기준 2.10(이 예시 문서·질문의 점수 틈 1.92~2.34에서 정함, 문서 묶음마다 다시), `##` 제목 단위 조각·600자, `.md`만.
- 작성 중 발견: ① 처음에는 '질문 낱말 중 맞은 IDF 몫'으로 찾았는지 정했는데, 질문 끝말(…하나요·…해야)이 문서에 없어 답이 있는 질문까지 '찾지 못함'이 됨 → 1위 점수 기준으로 바꾸고 eval에 점수 틈을 보이게 함(답이 없는 질문이 평가셋에 없으면 틈을 정할 수 없다고 알림) ② 흔한 낱말 예를 처음 만들었을 때 IDF를 뺀 결함 사본이 살아남음 — 이긴 까닭이 길이 보정이었음 → IDF만으로 갈리는 예(세 글에 '회사', 한 글에 '주차', 질문 '회사 주차 위치')로 바꿈 ③ Bash heredoc이 파이썬 코드의 '\n'을 실제 줄바꿈으로 바꿔 넣음 → Edit로 바로잡음 ④ 도구 문구의 '이(가)'·'22~22줄'을 다듬음.
- 쉬운 말 쓰기: 30초 요약 '한 줄로', 처음 나오는 용어 풀이(색인·BM25·RAG·CLI·MRR·NFKC·Lucene·IDF·임베딩·형태소 분석·Elasticsearch·에이전트·결함 사본), 선행 지식은 용어 사전 표기(터미널·마크다운·CSV)와 가이드 제목(AI-002). 자동 설명 흉내에서 '토큰 필터'가 AI 토큰 설명으로 잡혀 'CJK bigram 필터'로 바꿈.
- 검사: check:content 오류 0·경고 0 · check:render 44개 · astro check 0 errors · build·lint 통과 · envguard 0건(글·실습 폴더).
- 다음: 두 번째 순환 EN.
