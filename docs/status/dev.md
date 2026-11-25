# 개발 담당 상태 기록

> 역할: 개발 (`docs/ROLES.md` §2) · 브랜치 `feature/step04-pipeline` · 작업 폴더 `worktrees/dev/`
> 규칙: 실제로 실행한 명령과 결과만 적는다. 설계 완료 ≠ 구현 완료 ≠ 테스트 통과 ≠ 공개.

## 2026-11-25 — STEP 04 콘텐츠 파이프라인(외부 계정 없이 되는 부분)

### (1) 지금까지 구현
| 할 일 | 명령 | 상태 |
|---|---|---|
| 콘텐츠 현황 집계 | `npm run content:status` (`--json`, `--out`, `--list`) | 구현·테스트 통과. `/admin/` 현황표가 같은 함수를 씀 |
| 빌드 차단 검사 | `npm run check:content` — `npm run build`의 첫 단계 | 구현·테스트 통과 |
| 출처 링크 점검(네트워크) | `npm run check:links` — 기본 빌드와 분리 | 구현·테스트 통과, 실제 URL 33개 점검 |
| 실습 증거 점검 | `check:content`에 포함(오프라인) | 구현·테스트 통과 |
| 이미지 종류 표시(스크린샷/모식도) | 화면 라벨(CSS) + 검사 | 구현·E2E 통과 |
| 실제 콘텐츠용 검색 품질 평가 | `npm run search:eval` | 구현·픽스처로 실행 확인. 실제 콘텐츠 0개라 실측은 아직 |

규칙 요약 (`docs/CONTENT_STANDARD.md` 기준, 콘텐츠 담당에게 공유한 메모와 같음)
- **항상 오류:** id·slug 중복, 백로그에 없는 id, `related_guides`의 모르는 id, 분야 불일치, 제목·요약 중복(공백·문장부호·대소문자 무시), 본문 거의 같음(문자 5-gram 자카드 ≥ 0.80, 0.60 이상은 경고), 미래 날짜·잘못된 날짜, frontmatter 없는 `.md`/`.mdx`, 없는 참조 파일·이미지·증거 파일, 저장소 밖 경로, 없는 `/guides/<slug>/` 링크, 공개 문서 → 비공개 문서 링크(배포 후 404)
- **`in_review`·`approved`·`published`면 오류, `draft`면 경고:** `source_urls`·`source_checked_at` 없음, 이미지 대체 텍스트에 `스크린샷:`/`모식도:` 접두어 없음, 스크린샷의 캡처 기록(`media.captured_at`·`captured_from`) 없음, 실습 `passed`/`failed`인데 확인 가능한 증거(있는 파일 경로 또는 https URL) 없음
- **경고만:** 제목이 백로그와 다름, 출처 확인일 90일 초과, 스크린샷 `media.rights` 없음, `media`에 적었지만 안 쓰는 이미지, 공개 전 문서가 `public/` 파일 사용(초안이어도 배포 산출물에 복사됨)
- 공개 수는 `published`만 센다. 같은 ID 문서가 여러 개면 가장 덜 진행된 상태로 센다(공개 수 부풀림 방지)

### (2) 변경 파일·기능
| 파일 | 내용 |
|---|---|
| `src/lib/pipeline/guideDoc.ts` | 가이드 파일 → 검사용 값(frontmatter 해석, 날짜 정규화, BOM 허용) |
| `src/lib/pipeline/load.ts` | Node 전용 로더(가이드·백로그), 인자 해석 |
| `src/lib/pipeline/inventory.ts` | 현황 집계 `computeInventory` |
| `src/lib/pipeline/checks.ts`, `similarity.ts`, `issues.ts` | 문서 간 규칙, 본문 유사도, 결과 형식 |
| `src/lib/pipeline/evidence.ts`, `imageKind.ts` | 참조·증거 파일, 이미지 종류·캡처 기록 |
| `src/lib/pipeline/links.ts` | 리다이렉트를 직접 따라가는 URL 점검, 보고서(JSON·Markdown) |
| `src/lib/pipeline/searchEval.ts` | 질문 세트 검증, recall@5·top-1·MRR 채점, 누출 검사 |
| `scripts/check-content.mjs`, `content-status.mjs`, `check-links.mjs`, `search-eval.mjs` | 명령줄 도구 |
| `scripts/lib/pagefind-fragments.mjs` | Pagefind 조각 읽기(빌드 후 검사·검색 평가 공용) |
| `scripts/verify-build.mjs` | 위 공용 함수 사용 + **비공개 문서 제목(계획 제목과 다른 것)이 산출물에 있으면 실패** 추가 |
| `scripts/e2e-server.mjs` | E2E 빌드도 실제 빌드와 같은 순서(콘텐츠 검사 먼저) |
| `src/lib/content.ts`, `src/pages/admin.astro` | 관리자 현황표 → `computeInventory` 사용, '공개 수' 열, 집계 제외 문서 수 안내(숫자만) |
| `src/styles/global.css` | `스크린샷:`/`모식도:` 대체 텍스트에 따라 '실제 화면 캡처' / '설명용 그림, 실제 화면 아님' 라벨, 모식도는 점선 테두리 |
| `src/lib/backlog.ts` | import에 `.ts` 확장자(Node 스크립트가 직접 읽도록). 동작 변화 없음 |
| `package.json` | `build` 첫 단계에 `check-content` 추가. `check:content`·`content:status`·`check:links`·`search:eval` 추가 |
| `.gitignore`, `eslint.config.js`, `tsconfig.json` | `reports/`(링크 점검·검색 평가 보고서 기본 위치)를 Git·린트·타입 검사에서 제외. 남길 보고서는 `docs/evidence/`로 복사해 커밋 |
| `tests/search/questions.json` | 1라운드 8개 대상 질문 31개(초안 — 본문이 나오면 콘텐츠 담당과 조정) |
| `tests/unit/pipeline-*.test.ts` (6개) | 단위·음성 테스트 65개 |
| `tests/fixtures/pipeline/` | 정상 1폴더 + 일부러 틀린 5폴더(`bad-duplicates`·`bad-review`·`bad-similar`·`bad-evidence`·`bad-frontmatter`) |
| `tests/fixtures/guides/SW-001.mdx`, `IN-002.mdx`, `img/`, `tests/fixtures/evidence/` | E2E 픽스처에 스크린샷·모식도 이미지와 실재하는 가짜 증거 로그 추가(픽스처임을 본문에 표시) |
| `tests/e2e/journeys.spec.ts`, `quality.spec.ts` | 이미지 라벨·관리자 공개 수 E2E 2개, axe·가로 넘침 대상에 `/guides/test-portfolio/` 추가 |
| `docs/evidence/step04/link-check-sources-2026-11-25.*` | 실제 네트워크 링크 점검 보고서 |
| `docs/evidence/step04/image-labels-light-1280.png`, `image-labels-dark-360.png` | 이미지 종류 라벨 화면 캡처(픽스처) |

**스키마 변경 (`src/content.config.ts`) — 필드 추가만, 삭제·이름 변경 없음**
- `media` (선택, 기본값 `[]`): `[{ src, kind: screenshot|diagram, captured_at, captured_from, rights }]`. 본문 이미지의 종류와 캡처 기록. 필수 여부는 상태별로 `check:content`가 검사한다.

### (3) 실제 실행한 테스트와 결과
(모두 2026-11-25 이 작업 폴더에서 실행. Node v26.13.1, Windows 11)

| 명령 | 결과 |
|---|---|
| `npm install` | 452개 패키지, 취약점 0건 |
| `npx eslint .` | 0 errors, 0 warnings |
| `npx astro check` | 0 errors, 0 warnings, 2 hints(기존: `document.execCommand`, `tseslint.config` deprecated) |
| `npx vitest run` | 10파일 **103개 통과**(기존 38 + 새 65). 첫 실행 3개 실패 — 테스트 입력이 유사도 최소 길이(200자)보다 짧았던 것 2개, 증거 테스트가 링크 대상 문서를 빼고 검사한 것 1개 → 테스트 입력 수정 후 통과 |
| `node scripts/check-content.mjs --guides tests/fixtures/pipeline/<폴더> --today 2026-11-25` | `good` exit 0(오류 0, 경고 2) · `bad-duplicates` 오류 10 · `bad-review` 4 · `bad-similar` 2(자카드 97%) · `bad-evidence` 12 · `bad-frontmatter` 2 — **음성 폴더 5개 모두 exit 1** |
| `node scripts/content-status.mjs --guides tests/fixtures/guides --list` | 계획 122, 초안 1, 공개 5 (E2E 관리자 화면 숫자와 같음) |
| `node scripts/check-links.mjs --url https://developers.openai.com/codex --from-file docs/SOURCES.md` | **실제 네트워크** 33개: 정상 30, 리다이렉트 3, 깨짐 0. `developers.openai.com/codex` **308 → `learn.chatgpt.com/docs`** 기록 |
| 음성: 픽스처 빌드 사본에서 초안 문서 제목을 계획 제목과 다르게 바꾸고 `index.html`에 그 제목을 넣은 뒤 `verify-build` | 넣기 전 exit 0 → 넣은 뒤 **exit 1** ("비공개(draft) 문서 제목(계획 제목과 다름)이 산출물에 있음: AI-002") |
| `node scripts/search-eval.mjs --questions tests/fixtures/search/questions.fixture.json --dist dist-e2e --guides tests/fixtures/guides` | 실제 Chromium 질의. 색인 5개, 질문 8개 중 평가 6·건너뜀 2(초안 AI-002, 없는 AD-003), recall@5 100%, top-1 100%, MRR 1.000, negative 통과, exit 0 |
| `node scripts/search-eval.mjs --min-recall 0.8 --min-top1 0.6` (실제 `dist`, 콘텐츠 0개) | 질문 31개 중 30개 건너뜀(공개 문서 없음), negative 1개 통과, exit 0 |
| 음성: 같은 색인에 대해 SW-001을 `draft`로 바꾼 가이드 폴더로 `search-eval` | **exit 1** ("비공개 문서가 검색 결과에 나온 질의 1개") |
| `npm run test:all` 1차 | **통과(exit 0).** lint 0, astro check 0 errors, Vitest 103/103, 실제 빌드(콘텐츠 0개, 27페이지, 검사 통과), E2E **119/119**(기존 112 + 이미지 라벨·관리자 공개 수 2 + `/guides/test-portfolio/` axe 2·가로 넘침 3) |
| `npm run test:all` 2차(1차 후 증거 경로 판정 보완·`reports/` 린트 제외 반영, **최종 코드 기준**) | **통과(exit 0).** lint 0, astro check 0 errors·0 warnings·2 hints, Vitest 10파일 103/103, 실제 빌드(콘텐츠 검사 통과 → 27페이지 → 검사 통과), E2E **119/119 (1.5분)** |
| Playwright로 픽스처 빌드의 `/guides/test-portfolio/` 캡처(라이트 1280px, 다크 360px) | 두 라벨 모두 보임, 모식도 점선, 가로 넘침 0px → `docs/evidence/step04/image-labels-*.png` |

커밋(브랜치 `feature/step04-pipeline`, 원격 없음·푸시 안 함): `24cffe0` 현황 집계 · `5859ef7` 빌드 차단 검사·실습 증거 · `4580d11` 링크 점검·검색 평가 · 이 기록 커밋

### (4) 미확인·리스크
- **실제 콘텐츠 0개.** 모든 검사는 픽스처로만 확인했다. 콘텐츠 담당의 8개 가이드가 통합되면 `check:content`가 막을 가능성이 있다(규칙은 공유 메모에 미리 적어 둠). 막히면 규칙이 과한지 콘텐츠가 틀렸는지 총괄과 함께 판단한다.
- 본문 유사도는 단순 문자 5-gram 자카드다. 같은 문장을 순서만 바꾸거나 말만 바꾼 복제(의역)는 못 잡고, 공통 안전 문구가 길면 오탐 가능성이 있다. 기준(0.80/0.60)은 실제 문서로 다시 맞춰야 한다.
- 실습 증거 점검은 '파일이 있는가'까지다. 로그 내용이 진짜인지, 스크린샷이 실제 화면인지는 사람이 확인해야 한다.
- 이미지 라벨은 CSS `:has()`·`::after`에 의존한다. 미지원 브라우저에서는 라벨이 안 보이고 대체 텍스트 접두어만 남는다. Chromium만 검사했다.
- 링크 점검: 일부 사이트는 자동 요청을 막거나(403·429) 지역·시간에 따라 다르게 응답할 수 있다. 결과는 점검 시각 기준 기록이며 출처 내용 확인을 대신하지 않는다.
- 검색 평가 질문 31개는 본문을 보지 않고 제목으로 만든 초안이다. 실제 본문 용어에 맞춰 조정해야 한다. 기준선(`--min-recall`·`--min-top1`)은 아직 정하지 않았다(누출·negative 실패만 항상 실패).
- `docs/SOURCES.md`의 URL 2개가 새로 리다이렉트된다(아래 '다음 작업' 3). SOURCES.md는 총괄 문서라 고치지 않았다.

### (5) 다음 작업
1. 콘텐츠 8개 통합 후: `npm run check:content` → `npm run content:status` → `npm run build` → `npm run search:eval` (질문 세트 조정) → `npm run check:links`.
2. 검토 담당의 결함 목록이 오면 수정.
3. (총괄 판단) `docs/SOURCES.md` 갱신 후보: `https://nodejs.org/blog/release/v26.0.0` → 307 → `/en/blog/release/v26.0.0`, `https://github.com/facebook/docusaurus/releases` → 301 → `github.com/meta/docusaurus/releases`.
4. 남은 STEP 04 항목(외부 계정 필요 또는 범위 밖): 승인 감사 이력·릴리스 PR(STEP 03 Supabase·GitHub 원격 필요), 주간 변경 감지(STEP 06), GitHub 실습 저장소 라이선스 자동 확인(원격 API 필요).

### (6) 승인 필요
- 없음(이번 작업은 로컬 브랜치 커밋까지). 원격 푸시·`main` 병합·배포·외부 계정 연결은 하지 않았다.
