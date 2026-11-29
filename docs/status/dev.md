# 개발 담당 상태 기록

> 역할: 개발 (`docs/ROLES.md` §2) · 브랜치 `feature/step04-pipeline` · 작업 폴더 `worktrees/dev/`
> 규칙: 실제로 실행한 명령과 결과만 적는다. 설계 완료 ≠ 구현 완료 ≠ 테스트 통과 ≠ 공개.

## 2026-11-29 (23) — 콘텐츠 개발 요청 10: 선행 지식과 본문 '전제' 맞춤 검사(경고만)

배정: 총괄. 요청 원문은 content/round-02 `3b65beb` `docs/status/content.md` §6의 10번입니다. 3라운드 다섯 글 중 넷(EN-005·IN-015·AD-008·CR-010)이 '전제'에서 선행 지식 하나를 빠뜨렸던 일이 계기입니다. 공개 글 MDX는 고치지 않았습니다. 배포·원격 명령·푸시는 하지 않았습니다.

### 규칙(약한 규칙 — `src/lib/pipeline/prereqChecks.ts`)
- **대상:** `prerequisites`가 있는 모든 글(상태와 관계없음). 30초 요약의 첫 `- **전제:**` 목록 항목을 봅니다. 이어지는 줄과 하위 항목도 포함하고, 코드 블록 안은 건너뜁니다.
- **항목마다 찾아볼 표기:**
  - 가이드: 항목에 든 가이드 ID입니다. ID 없이 가이드 제목을 그대로 쓴 항목은 그 가이드로 봅니다. '전제'에 ID, 그 가이드 제목, `/guides/<slug>/` 링크 중 하나가 있으면 됩니다.
  - 용어: 괄호 앞 핵심어에서 찾은 용어 사전 표기입니다(가장 긴 일치). 'Python(함수·dict·예외)'라면 Python만 봅니다. '전제'에서는 그 항목 하나의 표기(대표 표기·별칭)로 찾습니다. 그래서 'HTTP 상태 코드'라고 쓴 '전제'도 HTTP가 나온 것으로 봅니다. 한글 어절 규칙과 exclude는 자동 설명과 같습니다.
- **판정:** 찾아볼 표기 중 하나라도 나오면 통과입니다. 풀어 쓴 문장도 핵심어가 있으면 통과합니다('Git 기본' ↔ 'Git으로 커밋해 본 적'). 가이드 ID도 사전 표기도 없는 항목('웹 브라우저' 등)은 보지 않습니다. 자기 ID는 뺍니다.
- **경고:**
  - `prereq-not-in-premise`: 글마다 한 건입니다. 빠진 항목과 찾아본 표기를 나열하고, 줄 번호는 '전제' 줄입니다.
  - `premise-missing`: 선행 지식이 있는데 '전제' 줄이 없을 때입니다.
  - 둘 다 경고라 빌드를 막지 않습니다(`--strict`일 때만 실패). 승인된 글(approved·published)은 안내문이 '다음에 이 글을 고칠 때 함께'입니다.
- **'이 글이 어렵다면' 상자와 '선행 지식' 칸은 세지 않습니다.** 둘 다 prerequisites를 그대로 그리기 때문에, 세면 늘 통과합니다.

### 실제 자료로 흉내 본 결과
- **대상:** 콘텐츠 `3b65beb`의 가이드 40개(published 29, in_review 11)와 용어 사전 62개입니다. 저장소 밖 스크래치 사본에서 `node scripts/check-content.mjs --guides … --glossary … --json`으로 돌렸습니다.
- **경고:** 22건(글 22개, 빠진 항목 34개)이고 **모두 published**입니다. in_review 11개는 0건입니다(검토 반영을 마친 네 글 포함).
- **네 글:** 검토가 지적한 네 글의 고치기 전 '전제'(`05a3702~1`·`8ab3ab0~1`·`2b87a40~1`·`ed7f4fe~1`)는 넷 다 경고가 납니다. 이것을 단위 시험으로 고정했습니다.
- **콘텐츠 흉내와의 차이:** 콘텐츠 담당의 흉내에서는 27개가 걸렸습니다. 문자열 전체 대신 핵심어만 보기 때문에 그보다 적습니다. 걸린 글의 '전제'는 대부분 'Python 3.11 이상'처럼 실행 조건만 적은 예전 글입니다. 빠진 것이 실제로 없으므로 오탐으로 보기 어렵습니다.
- **이 브랜치:** 가이드 29개, 용어 사전 0개라 가이드 ID만 봅니다. 경고는 12건입니다.

| 글 | 상태 | 빠진 선행 지식(찾아본 표기) |
|---|---|---|
| AD-003 | published | '마크다운 문법'(마크다운) |
| AD-009 | published | '셸 명령과 종료 코드 개념'(터미널·종료 코드), '비밀정보 관리(IN-006, 있으면 좋음)'(IN-006·비밀정보) |
| AI-002 | published | '마크다운 문법'(마크다운) |
| AI-006 | published | 'JSON 형식'(JSON) |
| AI-012 | published | 'JSON과 JSON-RPC 요청·응답 개념'(JSON) |
| AU-001 | published | '정규식(regular expression) 기초'(정규식) |
| AU-007 | published | 'HTTP 요청·응답과 상태 코드 개념'(HTTP·HTTP 상태 코드) |
| AU-011 | published | 'SQL SELECT 기초'(SQL), '파일·폴더 경로 개념'(경로) |
| AU-016 | published | '해시(SHA-256) 개념'(해시), '폴더 파일 일괄 이름 변경과 드라이런(AU-001, 있으면 좋음)'(AU-001·드라이런) |
| CR-003 | published | '마크다운 문법'(마크다운), 'CSS 기초(선택)'(HTML) |
| CR-005 | published | 'HTML 태그 기초(h1·p·img·a·table)'(HTML) |
| CR-016 | published | 'Markdown 문법(링크·제목·코드 블록)'(마크다운), 'HTTP 상태 코드 개념'(HTTP 상태 코드), '접근성 높은 문서 템플릿(CR-005, 있으면 좋음)'(CR-005·접근성) |
| DA-001 | published | 'CSV 파일 구조(헤더·행·구분자)'(CSV) |
| DA-005 | published | 'CSV 파일 다루기'(CSV), 'CSV 데이터 품질 점검(DA-001, 있으면 좋음)'(DA-001·CSV) |
| DA-010 | published | 'CSV 데이터 점검(DA-001)'(DA-001·CSV) |
| EN-004 | published | 'CSV가 무엇인지 아는 정도'(CSV) |
| IN-002 | published | 'PowerShell 기본 명령'(PowerShell) |
| IN-006 | published | '명령줄에서 환경 변수를 써 본 경험'(명령줄·환경 변수) |
| IN-012 | published | 'SQL CREATE TABLE·INSERT 기초'(SQL), '트랜잭션이라는 말을 들어 본 정도'(트랜잭션) |
| SW-001 | published | 'HTML 태그 기초'(HTML), 'CSS 선택자 기초'(HTML) |
| SW-006 | published | 'HTTP 메서드·상태 코드 기초'(HTTP·HTTP 상태 코드) |
| SW-010 | published | 'HTTP 메서드·상태 코드'(HTTP·HTTP 상태 코드), 'SQL 기초(UPDATE·트랜잭션)'(SQL), 'REST API 설계·구현·테스트(SW-006, 있으면 좋음)'(SW-006·API·테스트), '비밀정보 관리(IN-006, 있으면 좋음)'(IN-006·비밀정보) |

- **콘텐츠 담당이 판단할 것:**
  - 'CSS 기초'·'CSS 선택자 기초'가 HTML로 잡히는 것은 용어 사전 `html` 항목의 별칭에 'CSS'가 들어 있기 때문입니다. CSS를 따로 항목으로 둘지는 콘텐츠 담당이 정합니다.
  - 표의 공개 글은 다음 수정 때 맞추면 됩니다. 지금 고치면 내용 판이 바뀌어 다시 승인받아야 합니다.

### 전제 자동 보충(빌드 단계)과 비교 — 경고 방식을 권합니다

| | 경고(이번에 만든 것) | 빌드 때 '전제'를 prerequisites로 보충 |
|---|---|---|
| MDX·내용 판(해시) | 그대로 | 그대로(자동 설명처럼 HTML에만) |
| 승인된 글이 독자에게 보이는 글 | 그대로 | **바뀝니다.** 승인 때 본 30초 요약 문장에 승인받지 않은 문장이 붙습니다. 자동 설명은 문장을 그대로 두고 팝오버만 덧붙이지만, 이것은 본문 문장을 바꿉니다. |
| 같은 내용 반복 | 없음 | 선행 지식이 이미 화면에 두 번 나옵니다('선행 지식' 칸, 30초 요약 바로 위의 '이 글이 어렵다면' 상자). 보충하면 세 번째가 됩니다. |
| 잘못 판정했을 때 | 작성자만 보는 경고 한 줄 | 핵심어 없이 풀어 쓴 글에는 같은 내용이 한 번 더 붙어 **독자에게** 보입니다. |
| 문장 | 사람이 씀 | '…를 읽을 수 있으면 됩니다' 같은 문장 뒤에 조각을 붙이면 어색합니다. 자연스럽게 이을 규칙이 없습니다. |
| 구현 | 이미 있는 표기 찾기 재사용, 단위 시험 10개 | hast에서 `<li><strong>전제:</strong>`를 찾아야 하므로 본문 꾸밈이 바뀌면 조용히 깨집니다. 검색 색인 본문도 바뀝니다. |

- **결론:** 경고 방식을 권합니다. 독자 쪽은 이미 자동으로 채워져 있습니다(상자와 칸이 prerequisites 전체를 그대로 보여 줌). '전제' 문장은 작성자가 맞추고, 승인된 글은 다음 수정 때 맞추면 됩니다.
- **나중에 바꾼다면:** 문장을 고치지 않는 방법이 낫습니다. 예를 들어 '이 글이 어렵다면' 상자를 처음부터 펼쳐 두는 것입니다. 이것은 화면 결정이라 총괄과 사용자가 판단합니다.

### 바꾼 파일
- `src/lib/pipeline/prereqChecks.ts`(새 파일): `findPremise`, `checkPrerequisites`.
- `src/lib/glossaryMatch.ts`: `guideIdsIn`을 밖에서 쓸 수 있게 했습니다(선행 지식 연결과 같은 ID 규칙).
- `src/lib/pipeline/guideDoc.ts`: `prerequisites` 값을 추가했습니다.
- `scripts/check-content.mjs`: 검사를 연결했습니다(용어 사전 폴더의 표기 사용).
- `docs/CONTENT_STANDARD.md` '쉬운 말 쓰기' 3: '전제'에도 선행 지식을 적는다는 규칙과 검사 설명을 한 항목으로 넣었습니다.
- `tests/unit/prereq-checks.test.ts`(새 파일, 10개):
  - '전제' 찾기(이어지는 줄, 코드 블록, 다른 꼴, CRLF)
  - 네 글의 고치기 전 잡기와 고친 뒤 통과
  - 풀어 쓴 문장, 괄호 안 범위는 보지 않음
  - 가이드 ID·제목·링크, 다른 글자 속 ID는 아님
  - 표기 없는 항목과 빈 사전
  - 한글 어절 규칙·exclude
  - 글마다 한 건, 자기 ID
  - `premise-missing`과 승인된 글 안내
  - CLI: 경고만 있으면 exit 0, `--strict`면 exit 1

### 실행한 명령과 결과
- `npx vitest run tests/unit/prereq-checks.test.ts`
  - 1차: 9/10. CLI 시험의 용어 사전 픽스처 분야를 '개발 기본'으로 적어 스키마 오류가 났습니다. `common`으로 고쳤습니다.
  - 2차: 10/10.
- `npx eslint <바꾼 파일>`: 0건.
- `node scripts/check-content.mjs`(이 브랜치): 오류 0건, 경고 12건으로 통과했습니다.
- `E2E_PORT=4418 E2E_WORKER_PORT=4419 npm run test:all`: **통과(exit 0)**.
  - 4399는 다른 세션의 검증 작업(`verify-r3a`)이 이 폴더의 `node_modules`를 빌려 쓰는 중이었습니다. 끄지 않고 포트만 바꿨습니다.

| 단계 | 결과 |
|---|---|
| lint | 0건 |
| astro check | 0 errors · 0 warnings · 2 hints |
| Vitest | 26개 파일, 272/272(새 시험 10개) |
| check:render | 29/29 |
| 운영 빌드 | check:content 오류 0건·경고 12건 → 통과. 53페이지, 비공개 노출 0건, 비밀 키 0건 |
| 정적 E2E | 158/158(3.0분) |
| Worker E2E | 44/44(13.9분) |

- E2E 픽스처 `tests/fixtures/guides/DA-001.mdx`에는 '전제' 줄이 없어 `premise-missing` 경고가 하나 나옵니다. 빌드는 통과합니다. 이 픽스처는 자동 설명 E2E(첫 등장 위치)의 기준이라 바꾸지 않았습니다.

### 미확인·리스크
- **통합 뒤 결과는 아직 안 봤습니다.** 61개 용어가 들어간 통합 빌드에서의 실제 경고 수는 통합 뒤 다시 봐야 합니다. 흉내 결과는 22건입니다.
- **'전제'가 아닌 곳의 선행 지식은 보지 않습니다.** 다른 절이나 표에 적은 선행 지식은 세지 않습니다. 요청대로 30초 요약 '전제'만 봅니다.
- **표기가 맞기만 하면 통과입니다.** 핵심어가 한 번만 나와도 통과하므로, 뜻이 다른 문맥('Python 3.11 이상'은 실행 조건이지 지식이 아님)도 통과합니다. 약한 규칙이라 그렇습니다.

## 2026-11-29 (22) — 비전공자 지원 ②~⑤: 용어 사전 화면, 본문 첫 등장 자동 설명, 선행 지식 연결, 용어 사전 검사

배정: 총괄(사용자 결정 2026-11-29). 시작: `git merge --ff-only feature/step02-prototype` → `09ec673..df3f17e` 빨리 감기 성공(콘텐츠 `4fe6e1b` '쉬운 말 쓰기' 포함, 겹친 파일 없음). 배포·원격 명령·푸시 없음.

### 한 일
| 영역 | 파일 | 내용 |
|---|---|---|
| ② 화면 | `src/pages/glossary.astro`, `BaseLayout.astro`(바닥글 링크 — 항목이 있을 때만), `siteContent.ts` | `/glossary/`: 한국어 정렬(`localeCompare 'ko'` — 한글 먼저, 그다음 영문), 첫 글자 묶음(한글 첫 자음·쌍자음은 기본 자음에, 영문 대문자)과 이동 칩, '분야별로 보기' 색인, 항목마다 고정 앵커 `/glossary/#id`, 다른 표기·쉬운 설명·예·본문·관련 가이드(공개 글만)·출처·고친 날. Pagefind에 들어감. 사이트 콘텐츠 상태 `glossary: 'draft'`(noindex·사이트맵 제외 — 항목 검토 절차가 정해지면 바꿈) |
| ③ 자동 설명 | `src/lib/glossaryPlugin.ts`, `glossaryMatch.ts`, `astro.config.mjs`, `site.ts`, `global.css` | **빌드 때 HTML에만** 붙임(가이드 MDX 원문 그대로). 글마다 용어당 첫 등장 1회: 점선 밑줄 링크(`/glossary/#id` — JS 없으면 그대로 이동) + 숨긴 설명(`aria-describedby`로 화면 읽기 프로그램이 읽음, `data-pagefind-ignore`). JS가 있으면 `role=button`·`aria-expanded`·`aria-controls`, 누르기·Enter·Space로 열고 Esc(초점 복귀)·바깥 누르기로 닫음, 화면 오른쪽 끝이면 상자를 당겨 화면 안에. 건너뜀: 제목·코드·링크·표 머리·버튼·MDX 컴포넌트 안. 표기 규칙은 아래 '용어 사전 검토 §5 조건' |
| ③ 처리기 | `astro.config.mjs`, `package.json` | Astro 7 기본 처리기 **Sätteri**의 hast 플러그인(`markdown.processor: satteri({ hastPlugins })`, `.mdx`도 물려받음). `markdown.rehypePlugins`는 `@astrojs/markdown-remark`(설치 안 됨)를 요구해 쓰지 않음. `@astrojs/markdown-satteri` 0.4.10을 직접 의존성으로 적음 — **이미 Astro가 쓰는 같은 판, 새 패키지 설치 없음**(lock 1줄) |
| 형식 추가(선택 필드) | `src/lib/glossary.ts`, `CONTENT_STANDARD.md` 부록 A | `exclude`: 그 항목으로 잡지 않을 다른 뜻의 말(예: `로그` → `['로그 할인']`, `훅` → `['훅의 법칙']`). 표기를 품은 말만 허용(스키마), 다른 항목 표기와 겹치면 오류(검사). 기존 형식과 호환(스키마는 추가만). 한 항목 안 표기 중복은 이제 공백만 무시(대소문자 변형 허용 — 일치가 대소문자 구별), 항목 사이는 그대로 대소문자·공백 무시 |
| ④ 선행 지식 | `src/pages/guides/[slug].astro`, `glossaryMatch.ts` | `prerequisites` 문자열은 그대로 보이고 링크만: ① 괄호 등의 가이드 ID가 공개 글이면 그 글 ② 가이드 제목과 같거나 품으면 그 글 ③ 용어 사전 표기 → 앵커(쉬운 설명 함께) ④ 없으면 글자 그대로('쉬운 말 쓰기' 3의 표기 규칙에 맞춤). 선행 지식이 있는 글 맨 위에 접힌 상자 '이 글이 어렵다면 먼저 읽어 보세요', 메타 표의 선행 지식도 링크 |
| ⑤ 검사 | `src/lib/pipeline/glossaryChecks.ts`, `glossaryLoad.ts`, `scripts/check-content.mjs`, `src/lib/contentDirs.ts` | `check:content`(빌드 첫 단계)가 용어 사전도 검사: frontmatter, 스키마(쉬운 설명 필수·길이 등 — 한국어 문구), id = 파일 이름, 중복 id, 항목 사이 표기 중복(대소문자·공백 무시), 관련 가이드 실재, 뺄 낱말 충돌. 폴더는 `--glossary`/`GLOSSARY_DIR`, 없으면 가이드 폴더 옆 `glossary` |

### 용어 사전 검토 §5 조건 반영(총괄 전달 2026-11-29, review/step02 `a65a8e3` `docs/reviews/2026-11-29-glossary-01.md`)
`src/lib/glossaryMatch.ts`, 부록 A '본문에서 표기를 맞추는 규칙', 시험 `tests/unit/glossary-build.test.ts` '검토 §5 조건'.
1. 한글 표기는 어절 첫머리에서만(앞에 한글·영문·숫자 없음), 한글로 끝나는 표기는 뒤가 조사(서술격 '이다' 꼴 일부)·'하다'꼴·복수 '들'일 때만. '인'·'인데'는 넣지 않음('로그인'). 시험: 프로그램·나머지·포트폴리오·서브모듈·로그인·로그아웃·커밋메시지 안 잡힘, 로그를·포트를·모듈을·머지했다·커밋했다/하고/한/하기를/들을/에서는/으로만/입니다 잡힘.
2. 가장 긴 일치 먼저 + **이미 쓴 긴 표기가 다시 나와도 그 안의 짧은 표기를 따로 잡지 않음**(전에는 한 글자 뒤에서 다시 찾아 두 번째 '원격 저장소' 안의 '저장소'를 잡을 수 있었음). 파워셸>셸, 패키지 관리자>패키지, 원격 저장소>저장소, API 키>API, SQLite>SQL 시험.
3. 일치는 대소문자 구별(`gu`, 전에는 `giu`), 겹침 검사 `normTerm`(대소문자 무시)과 따로. PATH·CLI·DB vs path·os.path·Path·cli·db·Console 시험. 덧붙임: 영문 낱말 경계에 하이픈도 낱말의 일부로 봄(User-Agent·merge-tree·JSON-RPC·SQL-92를 따로 잡지 않음).
4. `exclude` 선택 필드(위 표). 로그 할인·훅의 법칙·큰 글자 예외 시험.
- 덧붙여 고침: 글자 조각 하나에서 둘째 용어를 찾을 때 잘라 낸 나머지가 아니라 **전체 글자에서 위치만 옮겨** 찾는다(앞 글자가 경계 판정에 그대로 쓰이게).
- **실제 자료로 흉내**(스크래치 폴더, 저장소 밖): 콘텐츠 `1765229`의 용어 61개 + 가이드 29개를 Astro 실제 처리기 + 이 플러그인으로 렌더 → `check:content` 오류 0·경고 0, 설명 619개(용어 58개가 한 번 이상). 검토 §3의 오탐 중 '프로그램'·'나머지'·'로그인'·'포트폴리오'·'서브모듈'은 0. 남은 것은 자료 쪽(아직 `exclude`를 쓴 항목이 없음): AI-006 '로그 할인'·CR-005 '큰 글자 예외'(사본에 `exclude`를 넣으니 사라짐), AD-013 '예외는'(일상어 — 검토가 '말 바꾸기'로 본 곳), EN-001 'SI 경로', AI-006 수식 `log(1 + …)`가 별칭 `log`에 걸림(→ `exclude: ['log(']` 또는 별칭 정리 — 콘텐츠 담당에게 전달 필요). '훅의 법칙'은 새 항목이 긴 표기로 먼저 잡힘.

### 승인 내용 판(해시) 불변
- 자동 설명·선행 지식 연결은 빌드 산출물(HTML)에만 있고 가이드 원문(`src/content/guides/*.mdx`)을 읽기만 한다. 용어 사전 파일은 가이드 내용 판(`contentVersion` — 원문 + 원문이 가리키는 git 추적 파일)에 들지 않는다.
- 시험(`tests/unit/glossary-build.test.ts` '승인 내용 판(해시) 불변'): 임시 저장소에 픽스처 DA-001을 두고 해시 → 용어 사전 4개를 더한 뒤 해시(같음, 내용 판 파일 목록에 glossary 없음) → **Astro 실제 처리기로 본문을 렌더해 설명이 붙은 것을 확인**한 뒤 원문 바이트·해시(같음).

### 실행한 명령과 결과
(모두 2026-11-29 이 작업 폴더에서 실행)

| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/glossary-build.test.ts tests/unit/glossary.test.ts` | **21/21** — 표기 규칙(영문 낱말 경계·한글 앞 경계·긴 표기 먼저·뺄 낱말·특수 문자), Sätteri 실제 처리기 렌더(첫 등장 1회·속성·제목/코드/링크/표 머리 건너뜀·표 칸/강조 안은 붙임·폴더 밖 그대로), 선행 지식(ID·제목·용어·그대로), 검사 규칙 8종, **해시 불변** |
| `node scripts/check-content.mjs --guides tests/fixtures/guides --today 2026-11-29` | 용어 사전 4개, 오류 0(기존 경고 1 — AI-002 초안) |
| `npx playwright test --project=chromium` 1차 | 156/158 — `/glossary/` axe `link-in-text-block`(제목 링크에 밑줄 없음 + 옆 글자) 라이트·다크 → 제목을 글자로, 분야는 아랫줄로 |
| `npm run test:all` 1차 | lint 0, astro check 0 errors, Vitest 25파일 257/257, 렌더 검사 29/29, 운영 빌드 통과, 정적 E2E 157/158 — 모바일 시험에서 열린 CSV 상자가 아랫줄 '결측'을 덮어 두 번째 탭이 막힘(시험 순서 문제: 바깥을 눌러 닫은 뒤 탭하도록 고침). 이때 운영 빌드 검색 색인이 26쪽(빈 용어 사전 쪽 포함) → 항목이 있을 때만 색인하도록 고침 |
| `npx playwright test --project=chromium tests/e2e/glossary.spec.ts` | **8/8** |
| `npm run test:all` 2차 | lint 0, astro check 0 errors·0 warnings·2 hints, Vitest 25파일 **257/257**, 렌더 검사 **29/29**, 운영 빌드(53쪽, 가이드 25, 검색 색인 25, 비공개 노출 0·비밀 키 0) 통과, 정적 E2E **158/158**(새 glossary 8 + axe 4 + 가로 넘침 6). `e2e:worker`는 **시작 못 함** — 다른 세션이 이 폴더의 wrangler로 4399 포트를 쓰는 중이었음(그 세션은 건드리지 않음) |
| `npm run test:all` 3차(검토 조건 반영 전 코드) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 257/257, 렌더 29/29, 운영 빌드(검색 색인 25, 용어 사전 없음 → 바닥글 링크 없음·'이 글이 어렵다면' 상자 25개 글), 정적 E2E 158/158, **Worker E2E 44/44(9.0분)** |
| `npx vitest run tests/unit/glossary-build.test.ts tests/unit/glossary.test.ts`(검토 조건 반영 뒤) | **26/26**(조건 1~4·하이픈 경계 시험 포함) |
| `node scripts/check-content.mjs --guides <스크래치>/gl-real/src/content/guides`(콘텐츠 `1765229`의 실제 용어 61개) | 오류 0, 경고 0 |
| `npm run test:all` 4차(**최종 코드**, 검토 조건 반영) | **통과(exit 0)**: lint 0, astro check 0 errors·0 warnings·2 hints, Vitest 25파일 **262/262**, 렌더 검사 **29/29**, 운영 빌드(53쪽, 가이드 25, 검색 색인 25, 비공개 노출 0·비밀 키 0) 통과, 정적 E2E **158/158**, Worker E2E **44/44**(10.7분) |

커밋(브랜치 `feature/step04-pipeline`, 푸시 안 함): 이 기록과 함께 한 커밋.

### 확인 못 한 것·리스크
- 이 브랜치에는 아직 용어 사전 항목이 없다(콘텐츠 `1765229`의 61개는 통합 전). 위 흉내는 스크래치 사본으로만 했고, 통합 뒤 `npm run build`로 실제 화면을 다시 본다. 조사 목록에 없는 꼴(예: '테스트용', '병합된' — '되다'꼴은 검토 조건대로 넣지 않음)은 설명이 붙지 않고 다음 등장으로 미뤄진다(빠뜨림은 틀린 설명보다 덜 해롭다고 봄).
- 두 뜻 용어(저장소·헤더·인덱스·토큰)는 글자만으로 뜻을 가르지 못한다. 첫 등장이 다른 뜻이면 틀린 설명이 붙을 수 있다 → 이런 항목은 표기를 구체적으로(예: 'HTTP 헤더') 잡거나, 글에서 `<span class="not-glossary">`로 감싸는 방법이 있다(원문 수정이라 재승인 필요).
- 화면 읽기 프로그램(NVDA·VoiceOver) 실제 낭독은 확인하지 않았다(속성·axe 검사까지).

## 2026-11-29 (21) — 비전공자 지원 ①: 용어 사전 항목 형식 확정(먼저 커밋 — 콘텐츠 담당 전달용)

배정: 총괄(사용자 결정 2026-11-29 '그렇게 진행'). 이번 커밋은 형식만(화면·자동 설명·선행 지식 연결·검사는 다음 커밋). 배포·푸시 없음.
- 컬렉션 `glossary`(`src/content.config.ts`, 스키마는 추가만): `src/content/glossary/<id>.md`. 폴더는 `GLOSSARY_DIR`, 없으면 가이드 폴더 옆 `glossary`(시험 픽스처 `tests/fixtures/guides` → `tests/fixtures/glossary`), 기본 `src/content/glossary`(빈 폴더 `.gitkeep`).
- 스키마 `src/lib/glossary.ts`: `id`(영문 소문자·하이픈 = 앵커), `term`(40자), `aliases`(10개·각 60자, 한 항목 안 중복 금지 — 대소문자·공백 무시), `plain`(필수 10~250자, 1~3문장), `example`(선택 150자), `category`(선택, `common` 또는 8개 분야 — 화면의 분야 정렬용으로 더함), `related_guides`(가이드 ID 형식), `sources`(https), `updated_at`(필수). 본문 선택.
- 문서: `docs/CONTENT_STANDARD.md` 부록 A(필드 표·예·자동 설명 규칙).
- 시험: `tests/unit/glossary.test.ts` 4/4(기본값, plain 필수·길이, id·관련 가이드·https 형식, 표기 중복·별칭 개수). `npx astro check` 0 errors, `npm run build` 통과(빈 용어 사전).

## 2026-11-29 (20) — 패스키 이름 검토(`docs/reviews/2026-11-29-passkey-naming.md`, review/step02 `cb95dea`) L-1 문구 정정

권고 '배포 가능', 낮음 1건. **L-1 고침**: 내 공간의 "이 형식 전에 만든 패스키는 지원하는 브라우저에서 로그인할 때 이름이 맞춰집니다"가 보장보다 강했다(Chrome 문서: Google 비밀번호 관리자는 이름 변경을 반영하지 않음, Windows Hello는 문서에 없음) → "지원하는 브라우저·패스키 저장소에서 … 이름이 맞춰질 수 있습니다(Google 비밀번호 관리자·Windows Hello 등은 반영하지 않을 수 있음 — 그때는 기기의 패스키 설정에서 직접 지우세요)". `SECURITY_DATA_MODEL` §2 같은 문장도 정정. 동작·시험 변화 없음(문구가 시험에 고정돼 있지 않음 — `account-passkey-name`은 이름 부분만 확인). 확인: `npx astro check` 0 errors, `npx eslint` 0, `npx playwright test -c playwright.worker.config.ts tests/e2e-worker/passkey-signals.spec.ts` **3/3**.

## 2026-11-29 (19) — 구별되는 패스키 이름과 남은 패스키 정리 신호(WebAuthn Signal API)

배정: 총괄(사용자 요청 2026-11-29 '패스키 이름도 구분이 되도록'). 사고: Windows '암호 키 선택' 창에 같은 이름(0365, dks6261 ×2, 관리자 ×2, 실명 ×2…)이 여러 개 — 서버 계정은 3개, 나머지는 지운 계정·가입 도중 서버 확인 실패로 기기에만 남은 패스키. 시작: `git merge --ff-only feature/step02-prototype` → `076c001..f423d2d` 빨리 감기 성공. 배포·원격 명령·푸시 없음.

### 공식 문서 확인(2026-11-29)
- W3C Web Authentication Level 3(https://www.w3.org/TR/webauthn-3/, W3C Recommendation 2026-08-25): §5.4.1·§5.4.3 `user.name`은 계정을 구별해 보여 주는 주된 값, `displayName`은 표시용, 둘 다 저장할 때 **64바이트 이상 기준으로 잘릴 수 있음**, `user.id`는 개인정보를 넣지 말 것(본문 그대로 확인). §5.1.10 Signal 메서드 세 개(이 절은 가져온 요약으로만 확인 — 원문 대조는 못 함): 사이트로 결과를 돌려주지 않음, RP ID 검사 실패는 SecurityError, base64url 형식 오류는 TypeError.
- Chrome for Developers 'WebAuthn Signal API'(https://developer.chrome.com/docs/identity/webauthn-signal-api, 2024-11-29 갱신): Chrome **데스크톱 전 플랫폼과 Android**, 호환 표시 Chrome·Edge 132, Safari 26 표시(본문은 '아직 구현 전'이라 엇갈림), Firefox 미지원. 반영은 Google 비밀번호 관리자 등 패스키 제공자가 정함. `signalUnknownCredential`은 로그인 실패 때(로그인 전에도 됨), `signalAllAcceptedCredentials`는 로그인한 사용자에 대해, 빈 목록은 그 사용자 패스키를 모두 숨길 수 있다는 경고.
- MDN `signalUnknownCredential`·`signalAllAcceptedCredentials`·`signalCurrentUserDetails`(2026-10-12 수정): 제한된 지원·보안 컨텍스트 전용, 앞의 둘 중 `signalAllAcceptedCredentials`·`signalCurrentUserDetails`는 **로그인한 사용자일 때만**(민감 정보), `signalUnknownCredential`은 로그인 전에도(민감 정보 없음). 기능 감지 `if (PublicKeyCredential.signalUnknownCredential)`.
- **Windows Hello**: 읽은 문서 어디에도 Windows Hello(Windows 자체 패스키 저장소)가 이 신호를 반영하는지 나오지 않음 — 확인 못 함. 이번 사고 화면(Windows 보안 '암호 키 선택')의 패스키는 Windows Hello에 저장된 것일 수 있어, 그 경우 자동 정리가 되지 않을 수 있다(그때는 Windows 설정 → 계정 → 패스키에서 직접 지움). 이름 구별은 브라우저·저장소와 상관없이 새로 만드는 패스키부터 적용된다.

### 한 일
| 영역 | 파일 | 내용 |
|---|---|---|
| 이름 규칙(공용) | `src/lib/passkeyName.ts` | `passkeyName(표시 이름, 계정 ID)` = `'<표시 이름> (#ID 앞 4자)'`, 64바이트 안(넘으면 표시 이름 쪽을 '…'로 줄여 구별 표시 유지). `passkeyUserHandle`(Signal API용 user.id base64url). **날짜 대신 ID 조각을 고른 이유**: 같은 날 같은 이름의 여러 계정(이번 사고)도 구별, 무작위 ID 4자는 사람·기기에 대해 알려 주는 것이 없음, 가입 날짜 같은 활동 정보를 클라우드 동기화되는 비밀번호 관리자에 넣지 않음, 내 공간에 같은 표시를 보여 맞춰 볼 수 있음 |
| 서버 | `src/server/passkey.ts` | 가입 옵션 `userName`·`userDisplayName` = 구별 이름(사이트 표시 이름 `users.display_name`은 그대로). 로그인 성공 응답에 **본인 계정의** 패스키 ID 목록·이름(`passkeys`)을 더함. 오류 코드는 그대로 |
| 브라우저 | `src/lib/accountAuth.ts` | Signal API 기능 감지·실패 무시. `signalUnknownCredential`: 로그인 `unknown-credential`일 때 그 ID, 가입 확인이 400·403·429(단 `challenge-used` 제외)일 때 방금 만든 ID — 응답 없음·5xx·이미 처리됨은 서버에 저장됐을 수 있어 보내지 않음. 로그인 성공 뒤 `signalAllAcceptedCredentials`(본인 패스키 목록) + `signalCurrentUserDetails`(구별 이름 — 예전 이름의 패스키도 맞춰짐). 계정 삭제 직후 빈 목록 |
| 화면 | `src/components/AccountPanel.tsx` | 가입 칸 안내 "패스키 목록(기기의 '암호 키 선택' 창)에 이 이름이 '이름 (#계정 표시)'로 보입니다. 기기나 용도를 넣어 구별하세요(예: 관리자-노트북)." 로그인 상태에 "이 계정의 패스키는 기기의 패스키 목록에 '<이름 (#xxxx)>'로 보입니다 … 같은 이름인데 계정 표시가 다른 패스키는 지운 계정이나 가입 도중 남은 것" |
| 문서 | `docs/SECURITY_DATA_MODEL.md` §2·§4 | 패스키 이름, 신호 규칙, **계정 열거 검토** |

### 보안(계정 열거) 검토
- 신호는 브라우저 안에서 그 기기의 인증기·비밀번호 관리자에게만 가고 사이트에 결과가 돌아오지 않는다(공식 문서). 넘기는 값: 이 기기가 만들거나 방금 쓴 패스키 ID, 로그인에 성공한 **본인** 계정의 사용자 ID·패스키 ID·이름뿐.
- 서버가 새로 내주는 것은 로그인 성공 응답(세션 발급 뒤)의 본인 계정 패스키 ID·이름뿐 — 로그인 전·다른 계정에 대해서는 아무것도 늘지 않음. `unknown-credential` 오류는 원래대로(그 기기가 가진 무작위 패스키 ID에 대해서만 답하므로 이름·이메일로 계정을 찾는 열거가 아님).
- 잘못 지우기 방지: '모름'을 서버가 확정한 경우에만 정리 신호. 저장 여부가 불확실한 실패(연결 끊김·5xx·이미 처리됨)는 신호 없음. 빈 목록 신호는 계정 삭제가 성공한 직후 그 계정에만.

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/passkey-name.test.ts`(새) | **4/4**: 형식, 긴 한글 이름 64바이트 안·구별 표시 유지, 정확히 64바이트, 빈 이름 '계정', user handle base64url, 서버 가입 옵션의 name·displayName·id |
| `npx playwright test -c playwright.worker.config.ts tests/e2e-worker/passkey-signals.spec.ts`(새) | **3/3**: 가입 옵션 이름·내 공간 표시 / 로그인 성공 신호 2개(본인 패스키 ID·이름) / 삭제 빈 목록 / 지운 계정 로그인 → 그 ID / 가입 거절 → 방금 만든 ID, `challenge-used`·연결 끊김 → 신호 없음 / Signal API 없는 브라우저 → 흐름 그대로·페이지 오류 0 |
| `npm run test:all` 1차 | Worker E2E 43/44 — `account.spec` 긴 흐름의 마지막 단계(삭제한 계정의 패스키로 로그인 → '등록된 패스키가 아닙니다')가 '패스키 요청이 취소되었거나…'로 바뀜. 원인: **Playwright의 Chromium이 Signal API를 실제로 지원**해, 삭제 직후 빈 목록 신호로 가상 인증기가 그 계정 패스키를 더는 내놓지 않음(의도한 동작이 실제로 일어남을 확인). 시험을 '지원하면 패스키 선택 없음 / 미지원이면 서버 거절'로 고침 |
| `npm run test:all` 2차 | 1차의 다른 단계는 모두 통과(lint 0, astro check 0 errors, Vitest 23파일 **236/236**, 렌더 검사 25/25, 운영 빌드 검사, 정적 E2E **140/140**) — 시험 파일만 고친 뒤 같은 빌드로 `npm run e2e:worker` → **44/44**(7.0분) |

### 확인 못 한 것
- 실제 Chrome·Edge(132+)·Google 비밀번호 관리자·Windows Hello에서 정리·이름 바꾸기가 실제로 반영되는지. 시험에서 확인한 것은 신호 호출과, **Chromium 가상 인증기가 빈 목록 신호 뒤 그 계정 패스키를 더는 내놓지 않는 것**까지(위 1차). 이미 남은 패스키 중 **이 기기에서 다시 로그인을 시도해 '등록되지 않음'을 받은 것**만 신호 대상 — 로그인하지 않는 옛 패스키는 사용자가 직접 지워야 함(Windows: 설정 → 계정 → 패스키, Chrome: 비밀번호 관리자).

## 2026-11-26 (18) — 운영 반영 뒤 화면의 옛 문구 정리(서버 있음·없음에 맞게)

배정: 총괄(관리자 워크플로 운영 반영 c5820f31 뒤). 시작: `git merge --ff-only feature/step02-prototype` → `c82697a..d3ef104` 빨리 감기 성공. 배포·원격 명령·푸시 없음.

| 곳 | 전 | 후 |
|---|---|---|
| 바닥글(모든 페이지) | "시제품(STEP 02) — 공개 배포 전 개발 빌드입니다. 로그인·동기화·관리자 기능은 아직 서버에 연결되지 않았습니다." | **빌드 대상에 따라**(`import.meta.env.HAS_SERVER` — `astro.config.mjs` `vite.define`, 타입 `src/env.d.ts`): 서버 빌드 "미리보기 — 정식 공개 전입니다. 공개 문서는 검토와 관리자 승인을 거친 것만 실립니다. 패스키로 로그인하면 … 동기화합니다." / 정적 빌드 "… 이 배포에는 서버 기능이 없어 로그인·동기화·관리자 기능을 쓸 수 없고, 기록은 이 브라우저에만 저장됩니다." 빌드 때 정해 화면 깜박임 없음 |
| 바닥글 링크 | 관리자(데모) | 관리자 |
| 로드맵 진행 안내 | "이 브라우저에만 저장됩니다(로그인 동기화는 준비 중)" | 서버 빌드: "이 브라우저에 저장되고, 내 공간에서 패스키로 로그인하면 계정과 동기화됩니다." / 정적: "이 브라우저에만 저장됩니다(이 배포에는 로그인·동기화 서버가 없음)." |
| `/privacy/` 머리 | "현재 시제품 단계…", "로그인·동기화는 로컬 시험만 마쳤고, 실제로 연결하기 전에 다시 검토합니다" | "로그인·동기화는 서버 기능이 있는 배포(지금 운영 중인 사이트, Cloudflare)에서 패스키로 씁니다. 서버 기능이 없는 배포에서는 '브라우저에 저장하는 정보'만 해당" |
| `/updates/` | (2026-11-25 '시제품 화면 추가 — 아직 서버에 연결되지 않았습니다'는 그날 기록이라 그대로) | 2026-11-26 '패스키 로그인·기기 간 동기화·관리자 승인 연결' 항목 추가 |
| 코드 주석 | `BaseLayout`·`storage.ts`·`workflow.ts`·`RoadmapChecklist`의 '데모·STEP 03' | 지금 구조로 |

그대로 둔 것: '로그인 (준비 중)'(서버 없는 배포에서만 보임 — 사실), 질문 도우미·프롬프트 생성기·업데이트의 'STEP 06' 안내(아직 결정 전인 AI·변경 감지 — 사실), '준비 중인 주제'(계획된 가이드), `/privacy/`의 `cxg:admin-demo`(예전 키 설명 — 사실).

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx astro check`, `npx eslint`(바꾼 파일) | 0 errors / 0 |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 22파일 **232/232**, 렌더 검사 **17/17**, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **41/41**(7.1분) |

새 시험: 정적 E2E(관리자 화면 시험에 바닥글 '서버 기능이 없어'·링크 '관리자'·'데모' 없음), Worker E2E(서버 배포 시험에 바닥글 '패스키로 로그인하면'·'서버에 연결되지 않았습니다' 없음·링크 '관리자'·로드맵 '계정과 동기화').

## 2026-11-26 (17) — 처음 한 번 승인 이관 `npm run publish:bootstrap`(관리자 워크플로 운영 반영의 막힘 해소)

배정: 총괄(사용자 승인 2026-11-26 '운영에 올리기', 검토 재확인 `e01ef7f` '운영 배포 가능'). 문제: 운영에는 `/admin/`(승인 API)이 없고, 그것을 올리는 배포 빌드는 공개 게이트(공개 글 12개의 승인 기록)를 요구하며, 승인 기록은 `/admin/`에서만 남길 수 있어 서로를 기다린다. 배포·원격 명령·푸시 없음.

### 한 일
- `scripts/publish-bootstrap.mjs`(`npm run publish:bootstrap -- --remote --admin <계정 ID> [--yes]`, 기본 로컬):
  - 거절: `0003` 미적용(`publications`·`guide_manifest` 표 없음), **`publications`가 비어 있지 않음(두 번째부터)**, 계정이 없거나 `role`이 `admin`이 아님, 공개 글의 승인 표시가 `'관리자'`·날짜가 아님(옮긴 뒤 `publish:apply`가 MDX를 바꾸게 되므로 먼저 맞춰 커밋).
  - `--yes` 없으면 목록(공개 글·내용 판·승인일, 넣지 않을 검토 중·승인됨 글, 미추적 파일 경고)만.
  - 넣기: 저장소 `published` 글마다 `publications`(approve, 지금 내용 판, 결정자 = 그 관리자, **결정 시각 = 그 글 `approved_at` 날 12:00 한국 시간** — 채팅 승인 날, 사유 '관리자 워크플로 이전 사용자 채팅 승인 이관 — docs/STATUS.md 승인 기록') + `audit_log`(`guide-approve-bootstrap`, 대상 글, 사유). `in_review`·`approved` 글은 넣지 않음.
  - 넣은 뒤 되읽어 글·동작·내용 판·결정자·시각을 대조(다르면 '배포하지 말 것'), 공개 게이트 통과와 `publish:apply`가 바꿀 글 없음(승인일 그대로)을 확인.
- 문서: RUNBOOK §0(명령 표)·§2 '처음 한 번'(근거: 채팅 승인·STATUS 기록, 순서 0003 → 관리자 지정 → bootstrap(목록 → `--yes`) → `npm run deploy` → 그 뒤 새 글은 §2 1~4), DEPLOY §B-8 같은 내용, SECURITY_DATA_MODEL(감사 동작·시험 표).

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx playwright test -c playwright.worker.config.ts tests/e2e-worker/bootstrap.spec.ts`(새, 새 빈 로컬 D1) | **1/1**(3.3분): 빈 D1 → '0003 미적용' 거절 / 일반 계정 → 거절 / 승인 표시 `TEST-FIXTURE`(원 픽스처) → 거절 / `--yes` 없음 → 목록만(4개, DA-001 검토 중 제외), 0행 / `--yes` → 4행 + 감사 4행 되읽어 일치, 게이트 통과, apply 변경 없음 / 두 번째 거절('이미 4행') / `publish:gate`·`publish:apply --dry-run`도 통과·'바꿀 글 없음' |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 22파일 **232/232**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **41/41**(새 bootstrap 1 포함, 10.8분) |

### 확인 못 한 것
- 운영 실행(`--remote`). 실제 순서·확인은 RUNBOOK §2 '처음 한 번'. 운영 저장소의 12개 글이 모두 `approved_by: '관리자'`·날짜인지는 이 브랜치에 그 글이 다 있지 않아 확인하지 못함 — 아니면 bootstrap이 목록을 보여 주며 거절한다(안전한 쪽).

## 2026-11-26 (16) — 관리자 보안 재확인·B 검토(review/step02 `388ebb8`) 새 지적 R-1·B-L1

권고 '운영 배포 가능', 처음 지적 9건 해결 확인. 새 지적 2건을 고침. 배포·원격 명령·푸시 없음.

| 항목 | 처리 | 내용 |
|---|---|---|
| **R-1** [중간] 실습 폴더의 `__pycache__`가 내용 판에 들어가 실습만 돌려도 게이트가 막힘 | **고침** | `hashedFiles`가 **git이 추적하는 파일만** 넣는다: 저장소 전체 `git ls-files -z`를 한 번 읽어(`gitTracked`), 실습 폴더는 추적 목록에서 고르고(폴더를 훑지 않음 → 캐시·디렉터리 연결이 애초에 안 들어옴), 본문·media·증거 참조도 추적하지 않는 파일이면 판에서 빼고 `untracked`로 돌려줘 게이트·배포 출력에 **경고만**. git이 없으면(시험용 임시 폴더) 예전처럼 훑되 심볼릭 링크·연결은 따라가지 않음(검토 덧붙임). 배포는 저장소 변경 검사가 커밋 안 한 파일을 어차피 막음 |
| **B-L1** [낮음] 백업 30일이 다음 백업 때만 지켜짐 | **고침** | `npm run backup -- --prune-only`(내보내기 없음, D1에 닿지 않음 — `--prune`도 같음, `--keep-days`, 저장소 안 무시 안 한 폴더 거절). RUNBOOK §0·§6-1·§6-4·§8(주 1회 점검에 넣음), SECURITY_DATA_MODEL §6, `/privacy/` 문장을 실제 동작대로: '백업할 때와 주 1회 정리 때 지움 — 정리 전까지 며칠 더 남을 수 있음(주 1회면 최대 약 37일)' |
| 참고(총괄) 처음 한 번 승인할 기존 공개 글 수 | **문서** | §B-8·RUNBOOK §2의 고정값(9개)을 '그때 `published`인 글 전부(2026-11-26 기준 11개: 1라운드 8 + SW-006 + AU-011 + DA-015)'로 |

검토 참고 2건(결함 아님)은 총괄 몫: 첫 배포 전 `npx wrangler d1 migrations list DB --remote`로 0003이 '적용 안 됨'인지 확인(적용됐다면 개발 담당이 0004 ALTER로 옮김), DA-001 실습을 돌리면 샘플 CSV 3개가 CRLF로 다시 써져 배포 변경 검사에 걸림 → 실습 뒤 `git checkout -- docs/practice/DA-001/samples`(콘텐츠 담당에게 전달).

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/publish.test.ts` | **19/19**(새 3): 임시 git 저장소에서 `__pycache__/*.pyc`(무시)·추적 안 한 새 파일을 만들어도 판 같음 + `untracked`에 경고, 추적 실습 코드·본문 이미지를 바꾸면 판 달라짐, git 없을 때 실습 폴더 안 디렉터리 연결(저장소 밖)을 따라가지 않음 |
| `npx vitest run tests/unit/backup-prune.test.ts`(새) | **2/2**: 지난 백업·설명 파일만 지우고 최근 백업·다른 파일은 둠, 내보내기 없음, `--keep-days 1`, 저장소 안 `./src` 거절 |
| `npm run test:all` | lint 0, astro check 0 errors, Vitest 22파일 **232/232**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140** — 마지막 Worker E2E 단계는 다른 세션이 같은 폴더에서 `e2e:worker`를 돌리던 중이라 포트 4399가 막혀 시작하지 못함(종료 1) → 그 실행이 끝난 뒤 `npm run e2e:worker`만 다시 → **40/40**(7.5분). 같은 코드 |

## 2026-11-26 (15) — 관리자 워크플로 보안 검토(`docs/reviews/2026-11-26-admin-security.md`, review/step02 `e944ac9`) 결함 수정

권고 '수정 후 배포'(치명·높음 0, 중간 2, 낮음 7). 배포·원격 명령·푸시 없음. 아래 시험은 모두 로컬.

| 항목 | 처리 | 내용 |
|---|---|---|
| **M-1** 내용 해시가 글이 쓰는 파일 일부를 빠뜨림 | **고침** | `src/lib/pipeline/publish.ts` `hashedFiles`·`contentVersion`: 콘텐츠 검사와 **같은 경로 해석**(`evidence.ts`의 `extractRefs`·`classifyTarget`·`resolveRefPath`(새로 내보냄, `?`·`#` 꼬리 제거)·`resolveEvidencePath`)으로 ① 본문 로컬 이미지(media에 없는 모식도·`<img>`)·링크·MDX import(상대·`public/` 경로) ② `media` ③ 실습 증거에 적은 파일 ④ **`docs/practice/<글 ID>/` 전체**를 저장소 경로 순으로 해시. 검토 이상 글이 가리키는 파일이 없거나 저장소 밖이면 **오류로 멈춤**(초안은 'missing' 기록 — 승인 불가 상태). 배포 1단계 변경 검사를 **저장소 전체**로(`public/`·실습 자료 포함). 무엇을 덮는지 RUNBOOK §2·SECURITY_DATA_MODEL·ADR-003 §4(c)에 적음 |
| **M-2** 게이트·빌드 입력 불일치 | **고침** | `scripts/deploy.mjs`: `GUIDES_DIR`·`OUT_DIR`가 있으면 1단계에서 멈춤(원격 전), 자식 환경에서도 지움. 게이트 통과 시 **게이트 통과 기록**(`.wrangler/publish-gate.json`: 운영 기준·시각·글 폴더·공개 글 ID→내용 판)을 남기고, `build-worker --deploy`가 **빌드 앞뒤로** `scripts/check-publish-gate.mjs`로 대조(다른 폴더·게이트 뒤 변경·게이트 안 거침이면 실패). 빌드 직후 `repoManifest()`를 다시 계산해 게이트 때와 같은지·저장소 변경 없는지 확인 → 다르면 배포 전 멈춤. 끝나거나 실패하면 기록 지움(`process.exit`가 `finally`를 건너뛰므로 실패 경로에서 먼저 지움) |
| **L-1** wrangler가 SQL 파일 속 `BEGIN TRANSACTION;`·`COMMIT;`를 지움 | **고침** | `sqlStr`가 그 낱말을 `'…BEGIN' || ' TRANSACTION…'`처럼 나눠 넣음(대소문자 무관). 배포 3단계는 올린 뒤 `guide_id·content_hash·hashed_files·body`를 **되읽어 보낸 값과 비교**, 다르면 멈춤(원격 동작이 무엇이든 잡힘) |
| **L-2** 미리보기가 약 20,000자에서 잘리고 그림·실습 파일이 안 보임 | **고침** | 자르는 기준을 **이스케이프한 뒤 바이트**로(이분 탐색, 한 문장 100 KB 안). `guide_manifest`에 `hashed_files`·`preview_bytes`·`source_bytes` 열(0003은 운영 미적용이라 그 파일에 더함). 관리자 카드에 '미리보기 n% — 나머지는 저장소 파일에서 확인', 승인 확인에 잘림 경고, 상세에 **내용 판에 든 파일 목록**. 잘린 글의 화면 승인을 막지는 않음(저장소에서 확인하고 승인 — 안내로) |
| **L-3** 공개 화면의 승인 표시가 해시 밖·게이트는 경고만 | **고침** | `guideGate`가 공개 상태 글의 복사본(`approved_by` = '관리자', `approved_at` = 승인한 날(한국))을 확인해 다르면 **막힘**. 관리자 화면 판정도 같음. `publish:apply`는 승인 표시만 다른 공개 글도 맞춤 |
| **L-4** 결정 API의 JSON `null` 본문이 500 | **고침** | `readJson`이 객체가 아니면(null·배열·숫자·문자열) 400 `bad-json`(모든 경로) |
| **L-5** 관리자 결정이 계정 하루 예산 밖 | **고침** | `decide`가 `b.user(admin.id, 2)`도 예약(다른 쓰기와 같은 규칙) |
| **L-6** 게이트를 거치지 않는 배포 경로가 문서에 남음 | **고침(코드+문서)** | 배포 빌드(`build:worker:deploy`·`build:deploy`)가 게이트 통과 기록과 대조 — 없으면 실패. 문서: 경로 A를 '예전 — 쓰지 않음'으로, 따로 빌드는 **긴급 시만**(`npm run publish:gate -- --remote --record`, 운영 기준만 허용) 표시, Git 연동은 게이트를 빌드 환경에 넣기 전까지 보류 |
| **L-7** 시험 시간 초과로 `test:all` 간헐 실패 | **고침(원인 + 제한 시간)** | 총괄 측정(긴 계정 흐름 `account.spec.ts:28` 32~47초 시간 초과, 마지막 단계 직전) 원인: 마지막 단계가 아니라 **바로 앞에서 표 6개를 하나씩 `wrangler d1 execute`로 센 것**(하위 프로세스 6번, 부하 시 각 3~5초) → 한 쿼리로 합침 → 단독 **9.6초**(JSON 보고서 실측). 그 흐름은 `test.slow()`(제한 3배). Worker E2E 기본 30초 → 60초(`playwright.worker.config.ts`), wrangler를 여러 번 띄우는 `abuse` L-3 시험 90초, 관리자 게이트 시험 180초(사본 목록 올리기 포함, 실측 35초), Vitest 기본 5초 → 15초 |

함께(총괄 요청): 백업 파일 보관 기간 **30일을 사용자가 확정**(2026-11-26 '30일로 하기') — 값은 그대로, RUNBOOK §6-1·SECURITY_DATA_MODEL §6·`/privacy/`·`scripts/lib/backup.mjs` 주석의 '제안값' 표시를 '2026-11-26 (사용자) 확정'으로. 정기 자동 실행(작업 스케줄러)은 아직 사용자 승인 전이라 RUNBOOK §6-4 제안 그대로. 지난 기록(이 파일 (14))은 그대로.

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/publish.test.ts` | **16/16**: 본문 모식도·public 경로·링크한 실습 파일·import·media·증거·링크 안 한 실습 파일을 각각 바꾸면 판이 바뀜, 없는 파일·저장소 밖 오류, 초안 missing, 승인 표시 다르면 막힘, 게이트 통과 기록 대조 7가지, 트랜잭션 낱말·주입 문자열이 `node:sqlite`에서 원문 그대로 읽힘, 따옴표만 59 KB·영문 61 KB 미리보기(95% 넘게 보임)·한 문장 100 KB 안, 되읽기 비교 |
| `npx vitest run tests/unit/deploy-guard.test.ts`(새) | **7/7**: `GUIDES_DIR`·`OUT_DIR`면 `npm run deploy`가 원격 전(2단계 전)에 멈춤, SITE_URL 없음 멈춤, `check-publish-gate` 기록 없음 실패·같은 기록 통과·다른 글 폴더 실패·게이트 뒤 변경 실패, `--record`는 `--remote`와만 |
| `npx eslint .`, `npx astro check`, `npx vitest run` | 0 / 0 errors / **227/227** |
| Worker E2E `admin.spec.ts`(늘림) | 트랜잭션 낱말 원문을 배포와 같은 방법으로 올려 되읽으면 그대로, 결정 API `null`·배열·문자열 400, 결정 3번 → 계정 쓰기 6행, 화면 '미리보기 60%'·승인 확인 잘림 경고·파일 목록. 게이트 시험은 픽스처를 저장소 안 무시 폴더(`.wrangler/e2e-gate-guides`)에 복사해: 승인 기록 없음 막힘 → 승인 → **승인 표시(TEST-FIXTURE·옛 날짜) 다름으로 막힘(L-3)** → `publish:apply`로 사본만 맞춤 → 통과 → 취소 막힘 → `--dry-run` 파일 그대로 → 재승인 통과(추적 파일은 안 건드림) |
| `test:all` 1차(L-3 수정 뒤) | Worker E2E 39/40 — 게이트 시험이 L-3 때문에 막힘(픽스처 승인 표시가 `TEST-FIXTURE`라 의도대로) → 위처럼 시험을 실제 흐름(apply 뒤 통과)으로 고침. account+admin 단독 7/7(긴 흐름 9.6초·게이트 35.1초) |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 21파일 **227/227**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **40/40**(6.3분 — 긴 계정 흐름 8.6초, H-1 재현 1 23.2초, 관리자 게이트 30.0초) |

### 남은 것
- 원격 동작(운영 D1 `--file` 가져오기가 트랜잭션 낱말을 어떻게 다루는지) — 되읽기 비교가 다르면 배포를 멈추므로 안전한 쪽. 실제는 첫 `npm run deploy -- --sync-only`에서 확인.
- 다음: 검토 담당의 A 재확인 + B(운영 장치) 검토.

## 2026-11-26 (14) — ADR-003 §8 단계 6: 운영 장치(백업·복원 확인, 사용량 화면, RUNBOOK) (로컬)

배정: 총괄(A 보고 뒤 'B 시작', A 위에 쌓음). 배포·원격 wrangler 명령·푸시 없음. 백업 시험은 임시 폴더의 로컬 D1로만.
총괄 참고 반영: ① SW-006이 예전 방식으로 공개되어, 관리자 워크플로를 처음 운영에 올릴 때 승인할 기존 공개 글은 **9개**(1라운드 8 + SW-006) — §B-8·RUNBOOK §2. ② 목록 올리기가 `in_review` 원문을 운영 D1에 넣는 것은 **의도된 동작**(관리자 검토용, 관리자 API로만 나감, 정적·번들에는 없음, 백업·Time Travel에도 들어감)임을 RUNBOOK §2 끝에 적음.

공식 문서 확인(2026-11-26, 페이지 메타데이터 수정일):
- 가져오기·내보내기(https://developers.cloudflare.com/d1/best-practices/import-export-data/, 11-20): 내보내는 동안 **다른 DB 요청이 막힘**, 가상 표(FTS)는 내보내기 불가(지금 없음), 덤프에서 BEGIN·COMMIT을 빼야 함(wrangler 내보내기에는 없음 — 로컬로 확인), 한 문장 100 KB.
- Time Travel(…/d1/reference/time-travel/, 11-20): 무료 7일, 복원은 그 자리 덮어쓰기, 이전 bookmark로 되돌리기, 10분에 10번, 추가 비용 없음.
- 한도(…/d1/platform/limits/, 11-20): DB 500 MB, 하루 읽기 500만·쓰기 10만 행(UTC 0시), `--file` 5 GiB.
- 결과 meta(…/d1/worker-api/return-object/, 04-21): `size_after`(쿼리 뒤 DB 크기), `rows_read`.
- 읽기 행(…/d1/platform/pricing/, 10-30): 스캔한 행 수만큼 — 그래서 표별 `COUNT(*)`는 누를 때만.
- 되돌리기(…/workers/configuration/versions-and-deployments/rollbacks/, 11-19): 최근 100개 버전, D1 데이터·비밀 값은 안 돌아감. `wrangler rollback [version-id] -m` 문법은 로컬 `--help`로 확인(문서 페이지에 없음).
- `wrangler d1 export`는 `--persist-to`를 받지 않음(로컬 `--help`) → 로컬 시험은 `--cwd <임시 프로젝트>`로.

### 한 일
| 영역 | 파일 | 내용 |
|---|---|---|
| 백업 | `scripts/backup.mjs`(`npm run backup`), `scripts/backup-verify.mjs`(`npm run backup:verify`), `scripts/lib/backup.mjs` | `wrangler d1 export` → **빈 임시 로컬 D1에 넣어 보는 복원 확인**(필수 표 11개, 표별 행 수) → 설명 파일(`.json`: sha256·크기·행 수) → 보관 기간 지난 이 도구의 백업만 삭제. 기본 폴더는 저장소 밖(`사용자 폴더\claude-codex-guide-backups`, `--dir`·`CXG_BACKUP_DIR`), 저장소 안이면 `.gitignore`에 있어야 함. 기본 대상 로컬, `--remote`로 운영. 보관 30일은 **제안값(사용자 확인 필요)** |
| D1 도우미 | `scripts/lib/d1.mjs` | `--cwd` 지원 |
| 사용량 API | `src/server/admin.ts`, `api.ts`, `d1.ts` | `GET /api/admin/usage`(관리자): 오늘 가입·전체 계정·한 IP 최다 가입·동기화 쓰기·가입·로그인 쓰기·앱이 센 D1 쓰기 합계(무료 10만)·D1 크기(`meta.size_after`, 무료 500 MB) — 값·상한·비율·**80% 경보**, 최근 7일. 싼 쿼리만(일별 합계 + 계정 수). `GET /api/admin/usage/tables`: 표별 행 수(누를 때만, 읽은 행 수 함께) |
| 사용량 화면 | `src/components/AdminUsage.tsx`(관리자 화면 안) | 경보 상자(80% 넘은 항목), 표(⚠ 표시·화면 읽기용 '경보'), 7일 표, '표별 행 수 세기' 버튼. 앱이 세지 못하는 값(Workers 요청 수·D1 실제 읽기/쓰기 행)은 대시보드로 안내 |
| 운영 설명서 | `docs/RUNBOOK.md`(새) | 명령 한눈에, 배포, 가이드 한 개 공개(처음 한 번 9개, 공개 전 원문이 운영 D1에 가는 이유와 범위), 되돌리기(코드·데이터·콘텐츠), 서명 키 교체, 관리자 지정·해제, 백업·확인·실제 복원(새 D1에 넣고 바꿔 끼우기)·정기 실행 **제안**(작업 스케줄러 명령, 설정 안 함), 한도 초과·장애 대응 표(오류 코드는 서버 코드와 대조), 주간 점검 |
| 문서 | `docs/DEPLOY_CLOUDFLARE.md` §B-8, `docs/SECURITY_DATA_MODEL.md` §1·§6, ADR-003 §8, `/privacy/`, `.gitignore`(`/backups/`) | |
| 시험 | `tests/e2e-worker/ops.spec.ts`(새), `admin.spec.ts` | 사용량 권한(401·403)·항목·80% 경보(동기화 쓰기 85% → 화면 경보)·표별 행 수는 누를 때만 / 백업 → 복원 확인(작은따옴표 이름·승인 기록 포함 행 수 일치) → 옛 백업만 정리(다른 파일 그대로) → 깨진 백업 실패 → 저장소 안 폴더 거절. 관리자 게이트 시험 시간 제한 120초(wrangler를 다섯 번 띄움 — 30초를 넘어 한 번 실패) |

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| 임시 프로젝트(로컬 D1)에서 `wrangler d1 export` → 빈 로컬 D1에 `execute --file` | 표 구조·`d1_migrations`·작은따옴표 이름·자동 번호까지 복원, 마이그레이션 '적용할 것 없음' |
| `node scripts/backup.mjs --cwd <임시> --dir <임시>` | 내보내기·복원 확인·설명 파일·옛 백업 1개만 삭제(다른 파일 유지), 저장소 안 `./src`는 거절(종료 1) |
| Worker E2E `ops.spec.ts` + `admin.spec.ts` | 1차 4/5 — 관리자 게이트 시험 30초 초과(시험 시간 제한) → 120초로 → admin 3/3, ops 2/2 |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 20파일 **216/216**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **40/40**(새 ops 2 포함, 7.0분) |

### 확인 못 한 것
- 운영 D1 백업(`--remote`) 실제 실행 — 내보내는 동안 요청이 막히는 시간, 파일 크기. 첫 실행은 사용이 적은 시각에 총괄·사용자가.
- `meta.size_after` 값 자체(시험은 항목·상한만 확인. 값이 없으면 화면은 '알 수 없음'으로 보임) — 배포 후 `/admin/` 사용량에서 확인.
- 작업 스케줄러 정기 실행(제안만).

## 2026-11-26 (13) — ADR-003 §8 단계 3: 관리자 워크플로 + `npm run deploy` 한 명령 (로컬)

배정: 총괄(사용자 승인 2026-11-26 '1, 2 진행'), 기준 통합 `984dae8`(운영 버전 8223b8c0). 시작: `git merge --ff-only 984dae8` → `7f01974..984dae8` 빨리 감기 성공.
배포·원격 wrangler 명령·푸시 없음. 원격 명령이 든 스크립트(`npm run deploy`·`publish:* -- --remote`)는 만들기만 하고 실행은 총괄. 시험은 모두 로컬 D1.

### 원천 결정(ADR-003 §4(c)에 기록)
- 글 **내용** = 저장소 MDX. **승인 결정**(승인·반려·승인 취소, 누가·언제·어느 내용 판) = D1 `publications`(관리자 화면에서만, 추가만).
- MDX의 `editorial_status: published`·`approved_by`·`approved_at` = 공개 화면용 **복사본**. `npm run publish:apply`가 D1에서 맞추고, `npm run deploy`의 게이트가 어긋남을 막는다(D1이 이김).
- 승인은 **내용 판 해시**에 묶음: 원문에서 위 세 줄을 뺀 것 + `media` 이미지 바이트. 승인 뒤 고치면 다시 승인.
- `approved_by`는 역할 이름 `관리자`만(공개 페이지에 보임 — 표시 이름은 비공개 약속). 실제 결정한 계정·이름은 D1에만.
- 관리자 화면 목록·공개 전 원문은 D1 `guide_manifest`(배포 때 올림). 정적 산출물·Worker 번들에는 넣지 않는다 — Worker 번들에 넣으면 기존 빌드 검사(비공개 문장 탐지)에도 걸리고 번들·첫 요청 CPU도 커진다.
- Cloudflare Access는 쓰지 않음(사용자 결정).

### 한 일
| 영역 | 파일 | 내용 |
|---|---|---|
| DB | `migrations/0003_publications.sql` | `guide_manifest`(목록·검토용 원문), `publications`(결정, 추가만, `actor_id` 외래 키 없음 — 관리자 계정을 지워도 근거 유지) |
| 규칙(공용) | `src/lib/publishRules.ts` | 공개 판정(`guideGate`: ok·blocked·approved-pending·rejected·changed·review·not-ready), 결정 규칙(승인=검토 중·승인됨·공개 / 반려=공개 전 / 취소=승인된 글, 같은 판 두 번 승인 거절), 사유 500자 |
| 파이프라인(Node) | `src/lib/pipeline/publish.ts` | 내용 해시, 목록 SQL(공개 전 글만 원문, D1 한 문장 상한 안으로 60 KB까지), 게이트, MDX 반영(세 필드만 줄 단위로 — 다른 줄·CRLF 그대로) |
| API | `src/server/admin.ts`, `api.ts` | `GET /api/admin/guides`·`/detail?id=`·`POST /decision`·`GET /audit`. 모두 서버가 세션 → `users.role = 'admin'` 확인, 상태 변경은 같은 출처 + JSON, 본 적 없는 판이면 409 `stale-content`, `publications` + 감사 로그(`guide-*`, 대상 글) 한 묶음, 쓰기 예산(`data_writes` 2행) |
| 화면 | `src/components/AdminPanel.tsx`, `src/pages/admin.astro` | DEMO 제거. 처리할 글(검토 대기·반려·승인됨·막힘) 카드: 상태·실습·출처 확인일·갱신일·내용 판·공개 판정·마지막 결정, 검토용 원문·결정 이력, 승인(확인 단계)·반려·승인 취소(사유 필수), 감사 기록 표. 서버 없음·로그인 필요·권한 없음 안내. 빌드 시점 현황 표(숫자만)와 '한 개 공개 순서' 안내 |
| 스크립트 | `scripts/deploy.mjs`(`npm run deploy`), `publish-gate.mjs`(`publish:gate`), `publish-apply.mjs`(`publish:apply`), `guide-manifest.mjs`, `lib/d1.mjs`·`lib/publish.mjs` | deploy: SITE_URL·가이드 폴더 커밋 확인 → 운영 D1 미적용 마이그레이션 있으면 멈춤 → 목록 올리기 → 게이트 → `build:worker:deploy` → `wrangler deploy`. `--check-only`·`--sync-only`. 기본 대상은 로컬 D1(`--remote`를 줘야 운영) |
| 시험 서버 | `scripts/e2e-worker-server.mjs` | 시작 때 픽스처 목록을 로컬 D1에 올림(배포와 같은 SQL) |
| 문서 | ADR-003 §4(c)·§8, `docs/DEPLOY_CLOUDFLARE.md` §B-1·B-2·B-4·**B-8**(한 개 공개 순서, 처음 한 번 기존 8개 승인), `docs/SECURITY_DATA_MODEL.md` §1·3·4-3·5·6, `/privacy/` | |
| 정리 | `src/components/AdminDemo.tsx` 삭제 | 저장소 키 `cxg:admin-demo`는 '내 데이터 삭제'로 지워지게 남김(안내 문구 갱신) |

### 시험
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/publish.test.ts` | 1차 11/12 — 승인 필드가 없는 파일에 넣을 때 `approved_at`이 `approved_by` 앞에 들어감(내 코드 실수) → 앞 필드 뒤에 넣게 고친 뒤 **12/12** |
| 로컬 D1(임시 폴더)에 마이그레이션 → 픽스처 목록 올리기 → `publish-gate --local` | 공개 픽스처 5개 '승인 기록 없음'으로 종료 1(기대대로). `migrations list`의 '적용할 것 없음' 문구를 deploy 검사와 대조 |
| `npx playwright test -c playwright.worker.config.ts tests/e2e-worker/admin.spec.ts` | **3/3**: API 권한·출처·입력·결정 규칙·기록 / 화면(원문 보기·반려·승인·권한 없음·로그인 필요) / 배포 게이트(막힘 → 모두 승인 후 통과 → 취소 후 막힘, `publish:apply --dry-run`은 파일 그대로) |
| `npm run test:all` | 1차: Worker E2E만 **36/38** — `abuse` H-1 재현 1과 `account` 흐름 시험이 30초 시간 초과(둘 다 새 관리자 시험보다 먼저 도는 시험, 그 실행 전체가 7.8분으로 평소보다 느림 → 부하로 봄). 같은 빌드로 `npm run e2e:worker`만 다시 → **38/38**(5.1분). 2차 `npm run test:all` **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 20파일 **216/216**, 렌더 검사 8/8, 운영 빌드 검사 통과(Worker 번들 비공개 노출 0), 정적 E2E **140/140**, Worker E2E **38/38** |

### 총괄·사용자가 할 일(운영 반영 순서, §B-8)
1. `npx wrangler d1 migrations apply DB --remote`(0003 — 스키마 변경, 확인 후)
2. `$env:SITE_URL=…; npm run deploy -- --sync-only`(목록 올리기)
3. 관리자(사용자)가 `/admin/`에서 '배포 막힘' 8개(이 방식 전에 공개된 글)를 확인하고 승인
4. `npm run publish:apply -- --remote` → 커밋(승인일이 오늘로) → `npm run deploy`

### 확인 못 한 것
- 원격 경로 전부(운영 D1 읽기·목록 올리기·`migrations list --remote` 문구·`d1 execute --remote --file --yes`) — 로컬과 같은 명령이라 같게 동작할 것으로 보지만 실행하지 않았다.
- 관리자 화면 실기기(휴대폰 폭) — 시험은 데스크톱 폭에서 가로 넘침 없음만 확인.
- 120개 규모의 목록 CPU(관리자 API) — 지금 픽스처 6개. 행 수가 작아 문제는 없을 것으로 봄(배포 후 `wrangler tail`).

## 2026-11-26 (12) — 즐겨찾기 미동기화(실기기 보고) 재현·수정, 로그아웃 뒤 안내 표시

배정 1(총괄, 낮음): 실기기 첫 시도 '즐겨찾기가 막힘', 그동안 서버에 `PUT /api/sync/favorites` 0건. 가설 — 계정 힌트가 없는 탭은 서버에 묻지 않아 보내지 않고, 다음 페이지는 `unchanged`라 그대로(조용한 불일치).
배정 2(사용자 결정 2026-11-26 '남기고 안내 표시'): 로그아웃해도 이 브라우저 기록을 남기는 동작은 그대로, 그 사실을 눈에 보이게.
배포·원격 명령 없음, 푸시 없음.

### 재현(수정 전 코드, Worker E2E `tests/e2e-worker/sync-gaps.spec.ts`)
| 경우 | 수정 전 결과 |
|---|---|
| (a) 가입 전에 열어 둔 가이드 탭 → 다른 탭에서 가입 → 그 탭에서 ☆ | 서버 즐겨찾기 `[]` 그대로(PUT 없음) — **가설 (a) 맞음** |
| (b) 로그인 상태에서 ☆ 저장이 연결 끊김으로 실패 → 다음 페이지(서버 판 그대로) | `unchanged`로 끝나 서버 `[]` 그대로 — **가설 (b) 맞음**(다른 원인으로 못 보낸 변경도 같음) |
| (c) 페이지를 연 직후, 동기화 확인(GET /api/sync) 전에 ☆ | 확인 전 클릭은 무시되고 확인은 `unchanged` → 서버 `[]` — **새로 찾음**(느린 휴대폰 망에서 흔할 수 있음) |
| (d) (b)처럼 못 보낸 변경 + 다른 기기도 바꿈 → 다음 페이지 | 서버 기록으로 덮어써 **이 기기의 변경이 사라짐**(서버 `IN-002`만) |
| (e) 이전 판 힌트(지문 없음) + 이 브라우저에만 있는 기록 | 서버 `[]` 그대로 |

실기기 보고의 정확한 원인은 기록이 없어 단정하지 못한다. 위 (a)~(c) 모두 'PUT 0건'과 맞는다.

### 고친 것
- `src/lib/account.ts`: 계정 힌트(`cxg:account`)에 **서버에 있다고 확인한 기록의 종류별 지문**(`sig`, 순서와 무관한 53비트 해시)을 둔다. 확인할 때 이 브라우저 기록의 지문과 다르면 아직 안 보낸 변경이다.
  - 서버 판이 그대로(`unchanged`) → 그 종류만 PUT(이 브라우저 기록대로 — 지운 것도). 보낼 것이 없으면 지금처럼 GET 한 번뿐(시험으로 확인).
  - 서버도 바뀜 → 그 종류만 `/api/sync/merge`(합집합, 어느 쪽도 잃지 않음. 같은 프롬프트 ID는 서버 것 유지 — 로그인 합치기와 같은 규칙, 다른 기기에서 지운 항목이 되살아날 수 있음).
  - 합치기·전체 받기 요청 중에 이 브라우저에서 바뀐 종류는 덮어쓰지 않고 합친 뒤 보낸다.
  - PUT이 성공하면 그 종류의 지문을 맞춘다. 실패(연결 끊김·한도)면 지문이 그대로라 다음 확인 때 다시.
  - 다른 탭에서 로그인·로그아웃하면(브라우저 `storage` 이벤트, 힌트의 계정이 바뀜) 이 탭도 따라간다 — (a)를 다시 불러오지 않아도 해결. 같은 계정의 판·지문 갱신은 무시(탭끼리 요청을 주고받지 않게).
  - 지문이 없는 이전 판 힌트는 한 번 다시 합친다(로그인 직후와 같은 합집합).
  - 한 탭에서 동기화가 겹치지 않게 차례로 실행.
  - 보안·쓰기 예산 규칙은 서버 그대로(같은 API, 같은 상한·예산). 늘어나는 요청은 못 보낸 변경이 있을 때의 PUT·합치기뿐.
- `src/components/AccountPanel.tsx`: 로그아웃(모든 기기 포함) 뒤 계정 칸에 **보이는 안내**(`data-testid="account-notice"`, 기존 `notice` 모양). 기본: "로그아웃했습니다. 즐겨찾기·학습 기록·내 프롬프트는 이 브라우저에 남아 있습니다(계정의 기록은 그대로). 공용 PC라면 아래 '이 브라우저의 내 데이터 삭제'로 지우세요." 체크했으면 "이 브라우저의 기록도 지웠습니다(계정의 기록은 그대로)." 로그아웃 버튼 아래에 한 줄 설명(두 버튼의 `aria-describedby`). 기본값(지우지 않음)은 그대로. 화면 읽기 프로그램에는 지금처럼 `announce`로 한 번(보이는 안내에는 live 역할을 주지 않아 두 번 읽히지 않게). 다시 로그인하면 안내는 사라진다.
- `src/pages/privacy.astro`: `cxg:account` 설명에 판 번호·지문(내용으로 되돌릴 수 없는 값)을 더함.

### 시험
| 명령 | 결과 |
|---|---|
| sync-gaps 5건, 수정 전 코드 | 5건 모두 실패(위 표). (d)·(e)는 앞 실패로 시험 작업자가 다시 시작되며 같은 시험 IP의 가입 상한(3)에 걸려, 따로 돌려 위 결과 확인 |
| sync-gaps 5건 + account 4건, 수정 후 | 1차 8/9 — (b)의 내 시험 실수(`unroute`에 새 함수를 넘겨 '연결 끊김'이 다음 페이지에도 남음) → 같은 함수 참조로 고친 뒤 sync-gaps **5/5** |
| 새 account 시험 '로그아웃 뒤 안내…(좁은 화면)' | 375px 폭: 안내 보임·즐겨찾기 남음·가로 넘침 없음 → 다시 로그인하면 안내 사라짐 → 체크 + 모든 기기 로그아웃 → '이 브라우저의 기록도 지웠습니다'·즐겨찾기 지워짐 |
| 화면 확인(375px, 밝은·어두운 테마 캡처) | 안내 상자·설명 줄 정상, 가로 넘침 없음 |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 19파일 **204/204**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **35/35**(새 sync-gaps 5 + 로그아웃 안내 1) |

### 남은 것
- 실기기 확인(총괄): 가입 전 열어 둔 탭에서 ☆, 느린 망에서 페이지 열자마자 ☆ → 다른 기기에 보이는지.
- 서버도 바뀐 경우의 합집합은 '다른 기기에서 지운 즐겨찾기가 되살아날 수 있음'(잃는 것보다 나음). 더 정확히 하려면 항목별 변경 시각이 필요(서버 스키마 변경) — 지금은 하지 않음.

## 2026-11-26 (11) — 첫 서버 배포의 첫 API 요청 CPU 초과(무료 한도 10 ms) 줄이기

배정: 총괄 측정(버전 d5c48e76, `wrangler tail`) — 새 격리 첫 요청 `/api/health` CPU 47 ms, `/api/me` 58 ms, 두 번째부터 2~3 ms, 시작 시간 20 ms, 아직 1102 없음.
이 세션은 배포·원격 wrangler 명령을 하지 않았다. 측정은 모두 로컬(wrangler dev = 로컬 workerd + 빈 로컬 D1). 푸시 없음.

### 원인(근거)
- **번들**: 배포 Worker의 `/api/*`는 Astro 주입 경로(`route.ts`)였고, Astro는 첫 요청 때 그 경로 모듈을 동적 import한다. 그 덩어리(`chunks/route_*.mjs`)가 **676 KB** — `@simplewebauthn/server` 200 KB, `asn1js` 111 KB, `@peculiar/x509` 98 KB, 그 밖의 `@peculiar/asn1-*`·`tsyringe` 등. API 코드 자체는 약 25 KB.
- **프로파일**(새 스크립트 `scripts/profile-api-cpu.mjs --detail`, DevTools 프로파일러): 바꾸기 전 첫 `/api/health`에서 Astro `loadComponentInstance → _page1`(경로 모듈 import·평가)이 약 40 ms. 대부분 ASN.1·인증서 라이브러리가 모듈을 불러올 때 실행하는 데코레이터·스키마 직렬화(`__decorate`·`serialize`·`toASN`). 나머지는 Astro의 첫 요청 처리(경로 일치·미들웨어)와 첫 D1 호출.
- `@simplewebauthn/server`는 함수별로 나눠 불러올 수 없다: 옵션 생성 함수만 써도 묶음 index와 helpers 때문에 인증서·ASN.1 라이브러리 전부가 따라온다(모듈 의존 추적으로 확인. `exports`는 `.`와 `./helpers`뿐, `sideEffects` 표시 없음).

### 바꾼 것
| 파일 | 내용 |
|---|---|
| `src/server/worker.ts` | `/api`·`/api/*`는 Astro를 거치지 않고 바로 `handleApi`로(정적 import → 최상위 평가는 시작 단계에서 끝남). 그 밖의 주소(정적 자산에 없는 주소)는 그대로 Astro 처리기 |
| `src/server/api.ts` | 패스키 모듈(`passkey.ts`)을 가입·로그인 4개 경로에서만 동적 import. health·me·동기화·로그아웃·내보내기·삭제·관리자 경로는 패스키 라이브러리를 평가하지 않음 |
| `src/server/route.ts` | 동작은 그대로(주석만): 배포 Worker에서는 쓰이지 않지만 Astro가 `/api/*`를 자기 경로로 알게 두고, worker.ts를 거치지 않는 실행에서도 같은 API |
| `tests/unit/api-lazy.test.ts`(새) | health·me·sync·logout·없는 경로는 패스키 모듈을 불러오지 않고, 로그인 옵션에서 처음 불러오며 응답(챌린지·서명 쿠키)은 그대로. `api.ts`에 정적 import를 다시 넣으면 2건 실패하는 것을 직접 확인 |
| `scripts/profile-api-cpu.mjs`(새) | 로컬 측정 도구: 경로마다 새 격리로 첫·두 번째 요청 CPU(`--detail` 함수별, `--case N`), `--startup` 시작 단계 CPU(로컬 Miniflare, `wrangler check startup`과 같은 방식 — 그 명령은 이 프로젝트의 Astro 가상 모듈을 다시 묶지 못해 실패해서 직접 구현). `--remote` 거절, 로컬 D1 모드 확인 |
| `docs/DEPLOY_CLOUDFLARE.md` §B-3 | '첫 요청 CPU' 확인 줄(`wrangler tail`의 `cpuTime`·`outcome`) |

권한·보안 검사 경로는 그대로다(같은 `handleApi`, 같은 순서: 경로 → DB → 사이트 주소 → 서명 키 → 같은 출처). Worker E2E 29건이 모두 새 진입(worker.ts → handleApi)을 지난다.

### 측정(로컬, 프로파일러 켠 상태 — 절대값은 운영보다 크고 흔들림. 전후 비교용)
같은 실제 콘텐츠로 바꾸기 전 코드(HEAD `dea9e22`)와 바꾼 코드를 각각 빌드해, 경로마다 새 격리 3번의 중앙값.

| 요청(새 격리 첫 요청) | 바꾸기 전 | 바꾼 뒤 | 남은 주요 비용 |
|---|---|---|---|
| `GET /api/health` | 83 ms | **27 ms** | 첫 D1 호출(런타임의 D1 래퍼 첫 실행) |
| `GET /api/me`(비로그인) | 70 ms | **10 ms** | 첫 `URL` 생성 |
| `POST /api/auth/login/options` | 79 ms | 62 ms | 패스키 모듈 평가(격리마다 한 번) |
| `POST /api/auth/register/options` | 101 ms | 100 ms | 패스키 모듈 평가 + D1·HMAC |
| 시작 단계(최상위 코드) | 51~53 ms | 52~55 ms | Astro 런타임(전과 같음, api·session 약 30 KB 늘어남) |

운영 측정과 비교하면 바꾸기 전 `/api/me`가 로컬 70 ms·운영 58 ms라, 운영에서는 `/api/me` 첫 요청이 10 ms 안팎, `/api/health`는 첫 D1 호출 몫이 남아 10~20 ms로 예상(추정, 운영 재측정 필요).

### 공식 문서 확인(2026-11-26, 날짜는 각 페이지 메타데이터의 수정일 — 화면에 '마지막 갱신' 줄이 없음)
- Workers 한도(https://developers.cloudflare.com/workers/platform/limits/, 2026-11-25): 무료 플랜 HTTP 요청당 CPU 10 ms. 시작 시간(최상위 코드 해석·실행)은 별도 한도 1초. 네트워크·DB 대기는 CPU 시간에 들지 않는다. 격리마다 가끔 한도를 넘는 경우를 위한 여유가 있지만, 꾸준히 넘으면 그 한도로 중단된다(숫자·평균 규칙은 없음). 넘으면 오류 1102. 시작 시간을 줄이려면 최상위의 무거운 초기화를 처리기 안이나 빌드 때로 옮기라고 안내.
- 오류(https://developers.cloudflare.com/workers/observability/errors/, 2026-11-25): 1102 = CPU 한도 초과. 시작 한도 초과는 배포 때 10021로 거절.
- 요금(https://developers.cloudflare.com/workers/platform/pricing/, 2026-11-18): 무료는 호출당 CPU 10 ms.
- CPU 프로파일링(https://developers.cloudflare.com/workers/observability/dev-tools/cpu-usage/, 2026-10-08): wrangler dev의 DevTools 프로파일러. 운영에서는 타이머가 I/O 때만 움직여 안에서 재기 어렵다.
- **문서에 없는 것**: 시작 단계 CPU가 첫 요청의 10 ms에 함께 세어지는지, 동적 import 같은 첫 요청의 지연 초기화가 어떻게 세어지는지. 이번 변경은 어느 쪽이든 health·me가 가벼워지게(무거운 모듈을 그 경로에서 아예 평가하지 않게) 했다.

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `node scripts/profile-api-cpu.mjs --out <빌드> --runs 3`(전·후), `--startup`, `--detail --case 0·2` | 위 표 |
| `npx vitest run tests/unit/api-lazy.test.ts`(+ server-api·server-security·ip) | 38/38. `api.ts`에 정적 import를 넣은 상태에서는 2건 실패(회귀 검출 확인) 뒤 되돌림 |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 19파일 **204/204**(새 api-lazy 3건), 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **29/29**(로컬 D1 `3f20151b-…`), Worker 설정 검사 통과 |

### 확인 못 한 것·남은 위험
- 운영 수치: 배포 후 총괄이 `wrangler tail`로 다시 잰다.
- 가입·로그인 경로는 격리마다 첫 번째 요청에서 패스키 모듈 평가로 10 ms를 넘을 수 있다(로컬 60~100 ms). 격리마다 한 번이라 문서의 '가끔 넘는 경우'에 해당할 것으로 보지만 기준 숫자는 공개되지 않았다. `exceededCpu`가 보이면 다음 선택지: ① 패스키 모듈을 최상위에서 불러와 시작 단계(별도 1초 한도)로 옮기기 — 시작 CPU가 첫 요청에 세어지지 않을 때만 효과, 배포 후 측정으로 판단 ② 옵션 생성은 라이브러리 없이 직접(검증은 라이브러리 유지) — 프로토콜 코드라 보안 검토 필요 ③ 유료 플랜(요청당 기본 30초).
- 첫 D1 호출 비용(health·로그인 사용자의 me·sync)은 런타임 쪽이라 줄이지 못함. health에서 D1 확인을 빼면 더 줄지만 `db` 값의 뜻이 바뀌어 하지 않음.

## 2026-11-26 (10) — 운영 D1 ID 반영(`docs/DEPLOY_CLOUDFLARE.md` §B-1 ②)

총괄이 `npx wrangler d1 create claude-codex-guide`로 만든 D1(지역 APAC)의 ID를 받아 반영했다. 이 세션은 wrangler 원격 명령·원격 마이그레이션·배포를 하지 않았다. 푸시 없음.

| 파일 | 바꾼 것 |
|---|---|
| `wrangler.jsonc` | `database_id` 자리 표시값 `00000000-…` → `3f20151b-f8ff-4e31-9d15-4ac83561d88d`. 바인딩 이름 `DB`·`database_name` 그대로. 머리 주석을 현재 상태(운영 D1 ID, 비밀 값 아님, 로컬 명령은 로컬 상태 폴더 이름으로만 씀)로 |
| `scripts/lib/e2e-worker.mjs` | `wranglerArgs`가 `--remote`(·`--experimental-remote`) 인자를 거절. `assertLocalOnly`: 시험 빌드 설정에 원격 바인딩(`remote: true`)이 있으면 실패 |
| `scripts/e2e-worker-server.mjs` | 서버를 띄우기 전에 `assertLocalOnly` 검사 |
| `docs/DEPLOY_CLOUDFLARE.md` §B-1 ② | "완료(2026-11-26): D1 생성됨(APAC), ID는 `wrangler.jsonc`, 바인딩 `DB`, 로컬 시험은 로컬 D1만" 한 줄 |

원격에 닿지 않는지 확인:
- 자리 표시값을 전제하던 시험·스크립트는 없음(검색). `experiments/cloudflare-poc/wrangler.jsonc`의 자리값은 POC 전용이라 그대로.
- 시험의 wrangler 호출은 셋뿐: `d1 migrations apply DB --local`, `d1 execute DB --local`, `dev`(기본이 로컬, `--remote` 없음). 이제 `--remote`를 넘기면 시험 도우미가 바로 실패한다(직접 실행해 확인: `--remote`·`--remote=true`·원격 바인딩 → 오류, `--local` → 통과).
- Worker E2E 로그: `Resource location: local`, `Executing on local database DB (3f20151b-…) from .wrangler\e2e-state\v3\d1`, 바인딩 표 `env.DB (claude-codex-guide) D1 Database local`.

| 명령 | 결과 |
|---|---|
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 18파일 **201/201**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **29/29**(위 로컬 D1 로그 포함), Worker 설정 검사 통과 |

남은 것(총괄·사용자): 원격 마이그레이션(§B-1 ③), Secret 등록(§B-7), 배포(§B-2).

## 2026-11-26 (9) — 보관 기간 확정 표시(사용자 확정 2026-11-26 '제안값대로 진행')

값은 그대로 두고 '제안값' 표시만 확정으로 바꿨다. 배포·wrangler 명령 없음, 푸시 없음.

| 파일 | 바꾼 것 |
|---|---|
| `src/pages/privacy.astro` | 보관 기간 제목 꼬리표 "(제안값 — 운영자 확인 전)" → "(2026-11-26 확정)" |
| `src/server/maintenance.ts` | 주석 "제안값 — 사용자 확인 필요" → "2026-11-26 사용자 확정" |
| `docs/SECURITY_DATA_MODEL.md` §6 | 표 머리 "(제안값 — 사용자 확인 필요)" → "(2026-11-26 사용자 확정)" |
| `docs/DEPLOY_CLOUDFLARE.md` §5-2 | 남은 것 목록에서 "보관 기간 확정(제안: 감사 기록 1년)" 삭제 |

그대로 둔 것: 지난 기록(이 파일 (6), `docs/reviews/2026-11-26-auth-security.md`)은 당시 상태라 고치지 않음. `docs/STATUS.md` 65행의 "제안값 — 사용자 확인 필요"는 총괄 파일이라 손대지 않음. 이 문구를 확인하는 시험은 없었음(검색으로 확인).

| 명령 | 결과 |
|---|---|
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 18파일 **201/201**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **29/29** |

## 2026-11-26 (8) — 보안 재확인 2의 낮음 3건(R-2a·R-4a·R-4b, 다음 버전용 — 첫 배포를 막지 않음)

시작: `git merge --ff-only feature/step02-prototype` → `ce484a7..2b06f11` 빨리 감기 성공. 배포·Cloudflare 로그인·푸시 없음.

| 항목 | 처리 | 내용 |
|---|---|---|
| **R-2a** IPv6 주소 바꾸기 | **고침** | `src/server/ip.ts` `ipBucket`: IPv4는 그대로, IPv6는 앞 64비트(`2001:db8:1:2::/64`), IPv4 대응 IPv6(`::ffff:a.b.c.d`)는 IPv4, 형식 오류는 한 묶음(`invalid`). IP 하루 가명은 이 묶음으로 만든다(`session.ts` `ipKey`) |
| **R-4a** 짧은 Secret의 조용한 대체 | **고침** | `config.ts` `signingKey`: `secret`·`d1`·`invalid`(Secret이 32자 미만이거나 이전 키만 있음). `invalid`면 가입·로그인 4개 경로가 503 `challenge-key-invalid`(서버 로그에 이유), `/api/health`에 `signingKey`(값은 없음)·`login:false`. `docs/DEPLOY_CLOUDFLARE.md` §B-3 확인 표에 한 줄 |
| **R-4b** 키 교체와 IP 가명 | **문서** | §B-7에 "교체하면 그날의 IP별 가입 수가 새로 시작됨(전체 상한은 그대로), UTC 0시 직후 교체가 깔끔, 교체 뒤 `signingKey` 확인" 추가. `ipKey` 주석에도 적음 |

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/ip.test.ts tests/unit/server-api.test.ts tests/unit/server-security.test.ts` | 35/35(새 `ip.test.ts`: 묶음 규칙·가명·키 출처·짧은 Secret 503) |
| `npm run e2e:worker`(새로 빌드) | **29/29**(새: 같은 /64 안 IPv6 4번째 가입 429·다른 /64 정상·DB에 IPv6 원문 없음, `/api/health` `signingKey: secret`) |
| `npm run test:all`(최종 코드) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 18파일 **201/201**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **29/29** |

미확인: 실제 Cloudflare에서 IPv6 접속 시 `CF-Connecting-IP` 형식(배포 후 §B-3). 커밋: 아래 git log.

## 2026-11-26 (7) — 보안 재확인(`docs/reviews/2026-11-26-auth-security.md` '재확인') R-1~R-4 수정

시작: `git merge --ff-only feature/step02-prototype` → `3d7c54c..cbca24a` 빨리 감기 성공. Cloudflare 로그인·리소스 생성·배포 없음, 푸시 없음.
공식 문서 확인(2026-11-26): Cloudflare HTTP 헤더(11-15) — `CF-Connecting-IP`는 Worker에 오는 요청에서 "클라이언트 IP를 반영", 클라이언트 값을 덮어쓴다는 명시는 없음 · Turnstile siteverify(11-16)·시험 키(11-05)·CSP(05-05)·요금(08-14, 무료 위젯 20개). 로컬 Miniflare 코드(`entry.worker.js`): `CF-Connecting-IP`가 없을 때만 접속 IP로 채움.

### 항목별 처리
| 항목 | 처리 | 내용 |
|---|---|---|
| **R-1** [중간] 계정 예산 동시 초과 | **고침** | `limits.ts` 전면 교체: 계정 예산을 **한 문장 조건부 원자 증가**(`UPDATE users SET quota_writes = (오늘이면 기존, 아니면 0) + n … WHERE id = ? AND (같은 식) + n <= 상한`)로 먼저 예약, 바뀐 행 0이면 429. 예약 성공 뒤에만 데이터 쓰기, 뒤 단계 실패 시 예약 환불(`withBudget`). 로그인도 같은 경로(`passkey.ts`). 트리거는 쓰지 않음(예약이 쓰기보다 먼저라 묶음 취소가 필요 없음) |
| **R-3** [낮음] 전체 예산 읽고 쓰기 | **고침** | `usage_daily`도 조건부 upsert(`INSERT … SELECT … WHERE n <= cap ON CONFLICT DO UPDATE SET n = n + excluded.n WHERE n + excluded.n <= cap`)로 예약. 하루 가입 수도 같은 방식 |
| **R-2** [중간] 공유 일일 상한 | **고침(코드 쪽)** + **보류(대시보드)** | IP별 하루 가입 상한(기본 5명, `MAX_SIGNUPS_PER_IP_PER_DAY`): `CF-Connecting-IP`로 하루 가명(HMAC(서명 키, 날짜\|IP) 앞 22자)을 만들어 `usage_daily`에 원자 예약, 원문 IP 저장 없음, 7일 뒤 정리. Turnstile 서버 검증(`src/server/turnstile.ts`)·화면 위젯·조건부 CSP 준비 — 사이트 키(vars)+비밀 키(Secret) 둘 다 있을 때만 켜짐. Turnstile 켜기·WAF 규칙은 사용자 대시보드 작업이라 보류(`docs/DEPLOY_CLOUDFLARE.md` §B-6). 남은 위험(여러 IP 봇)은 `docs/SECURITY_DATA_MODEL.md` §2-1에 그대로 적음 |
| R-2 중 관리자 경보·봇 정리 도구 | **보류** | 관리자 화면이 아직 DEMO. 관리자 기능 구현 때 함께(일별 기록은 `usage_daily`에 있음) |
| **R-4** [낮음] 서명 키 평문 | **고침** | Workers Secret `CHALLENGE_KEY`(32자 이상) 우선, 없을 때만 `app_config`. 교체용 `CHALLENGE_KEY_PREVIOUS`(옛 키 서명도 받음). 비밀 값이 vars에 있으면 Worker 빌드 실패. 절차 `docs/DEPLOY_CLOUDFLARE.md` §B-7 |
| 사소: `data.ts` 주석 | **고침** | 계정 삭제 주석을 실제(감사 기록 4종의 시각·계정 ID를 보관 기간 동안 남김)와 맞춤 |

### 바뀐 파일
- 서버: `src/server/limits.ts`(원자 예약 `Budget`·`withBudget`), `passkey.ts`(가입·로그인 예약, IP 가명, Turnstile), `data.ts`(동기화 예약, 주석), `session.ts`(서명 키 Secret 우선·교체, `ipKey`), `http.ts`(`hmac`, 키 바이트), `config.ts`(IP 상한·Secret·Turnstile 설정), `turnstile.ts`(새), `api.ts`(`/api/health`에 `turnstile`)
- 빌드·설정: `scripts/build-worker.mjs`(생성 설정의 Turnstile 사이트 키 → CSP, 비밀 값이 vars에 있으면 실패), `scripts/lib/deploy-files.mjs`(`siteCsp({ turnstile })`), `scripts/write-deploy-files.mjs`
- 화면: `src/lib/account.ts`·`accountAuth.ts`(새 오류 안내), `src/components/AccountPanel.tsx`(Turnstile 위젯, 사이트 키가 있을 때만)
- 시험: `tests/unit/server-security.test.ts`(새 14개), `server-api.test.ts`, `tests/e2e-worker/abuse.spec.ts`(재확인 5개 추가), `helpers.ts`(기기별 IP·사용량 읽기), `scripts/lib/e2e-worker.mjs`(시험값 IP 상한 3·시험용 `CHALLENGE_KEY`)
- 문서: `docs/SECURITY_DATA_MODEL.md`, `docs/DEPLOY_CLOUDFLARE.md`(§B-3 IP 헤더 확인, §B-6 Turnstile 켜는 순서, §B-7 키), `src/pages/privacy.astro`(IP 하루 가명·Turnstile 전달)

### 실행한 명령과 결과
(2026-11-26 이 작업 폴더, Node v26.13.1, Windows 11)

| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/server-security.test.ts …` | 1차 13/14 — Turnstile 공식 시험 비밀 키 형식을 0이 33개로 잘못 셈(실제 31개) → 고친 뒤 **14/14** |
| `npm run e2e:worker`(새로 빌드) | 26/27. 실패 1: R-3 시험이 거절 코드를 전부 `daily-write-budget`으로 가정했으나, 먼저 성공한 요청이 있으면 뒤 요청은 지우기+넣기(22행)라 계정 예산에도 걸림(정상 동작). 핵심 검사(성공 ≤ 2, 전체 사용량 ≤ 상한)는 통과 → 거절 코드 검사를 '예산 429만, 전체 예산 포함'으로 고침 |
| 같은 시험만 다시(빌드 생략) | 1/1 통과 |
| `npm run test:all`(최종 코드) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 17파일 **194/194**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**, Worker E2E **27/27**(재확인 5 + 보안 검토 재현 12 + 권한 8종 + 흐름 2), Worker 설정 검사 통과 |

R-1 재현 결과(시험 R-1): 계정 하나·예산 300·서로 다른 목록 동시 20건 × 4묶음 → 200과 429가 섞이고, 계정 카운터 ≤ 300, **전체 카운터 증가분 = 계정 카운터 증가분**(검토 재현에서는 1,040행 대 278).

### 미확인·리스크
- 실제 D1(원격)에서의 동시성·`meta.changes` 값은 배포 후 확인. 로컬 workerd·D1에서는 위 시험대로 막힘.
- `CF-Connecting-IP`를 클라이언트가 보냈을 때 Cloudflare가 덮어쓰는지는 공식 문서에 명시가 없어 배포 후 확인(§B-3에 확인 항목).
- 여러 IP를 쓰는 봇은 하루 가입 상한·예산을 매일 채울 수 있다(과금·유출 없음, 매일 초기화). Turnstile·WAF(사용자 작업)를 공개 홍보 전에 켜야 한다.
- Turnstile 화면 위젯은 자동 시험하지 않았다(인터넷 필요). 서버 검증은 가짜 응답으로만 시험.

## 2026-11-26 (6) — 배포 전 보안 검토(`docs/reviews/2026-11-26-auth-security.md`) 결함 수정

시작: `git merge --ff-only feature/step02-prototype` → `dec2aae..5e49049` 빨리 감기 성공. Cloudflare 로그인·리소스 생성·배포 없음(로컬만), 푸시 없음.
공식 문서 확인(2026-11-26, 갱신일은 각 쪽 표기): Workers Rate Limiting 바인딩(11-12) — **무료 플랜 제공 여부가 문서에 없음** → 쓰지 않음 · Version URLs(11-19) — "운영 자원으로 실행", `preview_urls: false`로 끔 · Workers 한도(11-25) — 무료 Cron 계정당 5개·실행당 CPU 10 ms · D1 한도(11-20) — 문장 100 KB·바인딩 100개(묶음 안 문장마다).

### 항목별 처리
| 항목 | 처리 | 내용 |
|---|---|---|
| **H-1** 남용 방지 | **고침** | ① 익명 가입·로그인 옵션은 **DB 쓰기 0행**(챌린지를 HMAC 서명 쿠키로, 서명 키는 `app_config`에 한 번) ② 하루 가입 30명·전체 1,000명 상한(429·403) ③ 계정당 저장 상한 축소: 즐겨찾기 200·진도 100·프롬프트 50개(하나 8,000자, 합계 60,000자) — 넘으면 잘라 내지 않고 413 + 이유 코드 ④ 쓰기 예산: 계정별 하루 500행, 전체 동기화 4만·로그인 2만 행(429) ⑤ 바뀐 것 없는 PUT은 0행(시험으로 확인) ⑥ 화면은 이유·초기화 시각·"이 브라우저에는 저장됨"을 알리고 '다시 동기화' 제공 ⑦ 만료 행 정리는 요청마다가 아니라 Cron(하루 1번). 숫자 근거 `docs/SECURITY_DATA_MODEL.md` §2-1 |
| H-1 중 Turnstile·WAF 속도 제한 | **보류**(사용자 작업) | 둘 다 계정 대시보드 설정이 필요. 선택 단계로 `docs/DEPLOY_CLOUDFLARE.md` §B-6에 적음. 남은 위험: 봇이 하루 30명씩 가입하면 약 33일 뒤 전체 인원 상한에 닿아 새 가입이 막힘(용량은 지켜짐) |
| H-1 중 D1 사용량 80% 경보 | **보류** | 일별 사용량(`usage_daily`)은 기록하지만 경보를 보여 줄 관리자 화면이 아직 DEMO. 관리자 기능 구현 때 함께 |
| **M-1** rpID·버전 URL | **고침** | `SITE_ORIGIN`(wrangler vars)으로 rpID·origin·같은 출처 검사 고정, 다른 호스트는 400 `wrong-host`, `/api/health`에 `login` 추가(화면 '로그인할 수 없음'), `preview_urls: false`. `build:worker`가 생성 설정을 검사(`--deploy`면 `SITE_URL`과 일치해야 통과). 실제 배포에서 버전 URL이 닫혔는지는 배포 후 확인(경로 B §B-3) |
| **M-2** 페이지마다 전체 동기화 | **고침** | `users.sync_rev` 추가 → 페이지마다 `GET /api/sync?rev=` 1회, 판이 같으면 내용 없는 `unchanged`(이전: `/api/me` + 전체 `/api/sync` 2회). PUT은 그 종류만 읽음. 측정은 아래 |
| **M-3** 안내·문서 불일치 | **고침** | 가입 중단 시 이름은 DB에 남지 않음(서명 쿠키 5분). `/privacy/`·`SECURITY_DATA_MODEL.md` §6에 실제 저장 항목(감사 기록·계정별 쓰기 횟수·일별 합계)과 **보관 기간 제안값(감사 기록 1년 등) — '사용자 확인 필요'** 표시, Cron으로 정리 |
| **L-1** 챌린지 원자성 | **고침** | 확인 성공 묶음(트랜잭션)의 첫 문장으로 챌린지 해시를 `used_challenges` 기본 키에 넣음 → 동시·재전송은 키 충돌로 전체 취소(`RETURNING`은 D1 문서에서 지원 여부를 확인하지 못해 쓰지 않음) |
| **L-2** `items` 없는 PUT | **고침** | 형식이 틀리면 400 `bad-items`, 프롬프트를 한 번에 10개 넘게 지우면 409 `bulk-delete-blocked` |
| **L-3** 세션 관리 | **고침** | 만료 세션 Cron 정리, '모든 기기에서 로그아웃'(`POST /api/auth/logout-all` + 화면 버튼), 쿠키 `__Host-sid`(챌린지는 `Path=/api/auth`라 `__Secure-chal`) |
| **L-4** 본문 전체 읽기 | **고침** | 스트림으로 읽으며 상한을 넘는 즉시 중단(길이 헤더 없는 청크 포함). 로그인 전 16 KB, 동기화 512 KB |
| **L-5** 사용자 확인 | **고침** | 가입·로그인 모두 `userVerification: 'required'` + 서버 `requireUserVerification: true` |

### 바뀐 파일
- 서버: `migrations/0002_abuse_limits.sql`(챌린지 표 삭제, `used_challenges`·`app_config`·`usage_daily`, `users`에 `quota_day`·`quota_writes`·`sync_rev`, 정리용 색인), `src/server/config.ts`(설정·상한 기본값)·`limits.ts`(예산)·`maintenance.ts`(정리)·`worker.ts`(진입점: 어댑터 처리기 + `scheduled`), `session.ts`·`passkey.ts`·`data.ts`·`api.ts`·`http.ts`·`route.ts`·`d1.ts`
- 설정: `wrangler.jsonc`(`main` → `src/server/worker.ts`, `workers_dev: true`, `preview_urls: false`, Cron `17 18 * * *`, `vars.SITE_ORIGIN`), `scripts/build-worker.mjs`(생성 설정 검사)
- 공용·화면: `src/lib/syncData.ts`(상한·`limitError`·안내 문구), `src/lib/account.ts`·`accountAuth.ts`, `src/components/AccountPanel.tsx`, `src/pages/privacy.astro`
- 시험: `tests/e2e-worker/abuse.spec.ts`(새, 보고서 재현 12개), `helpers.ts`, 기존 두 스펙 갱신, `tests/unit/syncData.test.ts`·`server-api.test.ts`, `scripts/e2e-worker-server.mjs`·`scripts/lib/e2e-worker.mjs`(시험용 상한·`--test-scheduled`)
- 문서: `docs/SECURITY_DATA_MODEL.md`, `docs/DEPLOY_CLOUDFLARE.md`(§B, §B-6), `docs/COST_FREE_TIER.md`
- 스키마 `src/content.config.ts` 변경 없음.

### M-2 측정(로컬 Node, 같은 V8 — 실제 workerd CPU 시간은 아님)
`node bench-sync.mjs <저장소>`(작업 폴더 밖 임시 스크립트: 서버가 하는 본문 파싱·정리·상한 검사·응답 직렬화·HMAC을 반복 측정, 예열 후 평균)
| 구간 | 새 상한(본문 185,921바이트) | 옛 상한(6,035,640바이트) |
|---|---|---|
| PUT·합치기: `JSON.parse` + `cleanSync` + `limitError` | **0.378 ms** | 6.419 ms |
| GET 전체 응답 `JSON.stringify` | **0.393 ms** | 7.096 ms |
| 페이지마다 GET(`unchanged`, 100자) | 0.001 ms | (없었음) |
| 챌린지 서명 확인(HMAC) / 세션 해시(SHA-256) | 0.085 ms / 0.043 ms | — |
- 판단: 무료 CPU 10 ms에 대해 최악 경로(합치기: 파싱 + 직렬화 ≈ 0.8 ms + 패스키 서명 확인)는 한 자릿수 % 수준으로 추정. 검토 보고서의 옛 상한 측정(파싱 15.9 ms·합계 42.8 ms)과 방식이 달라 숫자는 다르지만, 옛 상한이 위험하고 새 상한은 여유가 크다는 결론은 같다. **배포 후 Workers Logs의 CPU 시간으로 실제 값을 기록해야 한다(미확인).**

### 실행한 명령과 결과
(2026-11-26 이 작업 폴더, Node v26.13.1, Windows 11)

| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/syncData.test.ts tests/unit/server-api.test.ts` | 1차 24/25 — 합계 상한 시험의 내 계산 실수(7 × 8,000 = 56,000은 상한 안) → 시험 수정 후 **25/25** |
| `npm run e2e:worker` 1차(새로 빌드) | 19/22. 실패 3: ① 6 MB 본문을 서버가 다 받기 전에 413으로 끊어 클라이언트가 응답 대신 연결 끊김을 받음 ② 정리 작업 호출 주소가 wrangler 4에서 `/cdn-cgi/handler/scheduled`(시험이 옛 주소 `/__scheduled` 사용 — 직접 띄워 확인, 정리 로그 출력됨) ③ 청크 전송도 ①과 같은 이유. 서버 동작은 맞음(curl로 413 확인) → 보내는 도중 온 응답을 읽는 원시 HTTP 시험 도우미로 바꿈 |
| 같은 스펙만 다시(빌드 생략) | 11/12 — 원시 요청을 POST로 고정해 PUT 경로가 404(시험 실수) → 메서드 인자 추가 후 **12/12** |
| `npm run test:all`(최종 코드) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 16파일 **180/180**, 렌더 검사 8/8, 운영 빌드 검사 통과, 정적 E2E **140/140**(정적 배포의 '로그인 (준비 중)' 비활성 그대로), Worker E2E **22/22**(보안 검토 재현 12 + 권한 8종 + 흐름 2), Worker 설정 검사 통과 |

### 미확인·리스크
- 실제 Cloudflare에서 안 돌려 봄(배포는 승인 사항): 버전 URL이 실제로 닫히는지, 운영 workerd의 CPU 시간, 원격 D1에서 `0002` 마이그레이션.
- IP별 제한·사람 확인이 없어 봇이 가입 인원 상한을 채우면 새 가입이 막힌다(용량·비용은 지켜짐). §B-6 선택 장치 권장.
- 보관 기간(감사 기록 1년 등)은 제안값 — 사용자 확정 필요.
- 상한 숫자(가입 하루 30명·전체 1,000명·계정 하루 500행 등)는 운영 전 추정치. `wrangler.jsonc` vars로 바꿀 수 있다.

## 2026-11-26 (5) — ADR-003 단계 1: (b) 패스키 로그인·동기화·권한 시험 8종 (로컬)

Cloudflare 로그인·리소스 생성·배포 없음. 모든 서버 시험은 로컬 `wrangler dev`(workerd + 로컬 D1).

### 한 일
- **서버 API**(`src/server/`, Worker 빌드에만 포함):
  - 패스키 가입·로그인(`passkey.ts`, SimpleWebAuthn 14, 발견 가능한 자격 증명 → 이름 입력 없이 재로그인, 서명 횟수 검사)
  - 세션(`session.ts`: 32바이트 난수, DB에는 SHA-256 해시, `HttpOnly; Secure; SameSite=Lax` 30일), 챌린지(5분·1회, `Path=/api/auth; SameSite=Strict`)
  - 로그아웃, 내 정보·계정 데이터 내보내기·계정 삭제(`data.ts`), 감사 로그(가입·로그인·삭제)와 관리자 조회(`GET /api/admin/audit`)
  - 동기화: `GET /api/sync`, `POST /api/sync/merge`(로그인 시 합치기, 합집합·같은 프롬프트 ID는 서버 우선), `PUT /api/sync/{favorites|progress|prompts}`(종류별 교체, **저장값과 차이만 씀**)
  - 공통(`http.ts`): 상태 변경은 같은 출처 + JSON만(403 `bad-origin`·415 `json-only`), 본문 상한, API 응답 보안 헤더(`no-store`·CSP `default-src 'none'`·noindex). 모든 개인 쿼리는 세션의 `user_id`로만, 역할은 DB에서만(가입은 항상 `user`)
- **브라우저**: `src/lib/account.ts`(서버 감지 `/api/health` 탭당 1회 → 없으면 로컬 모드, 로그인 시 합치기·이후 서버 기준, 바뀐 기록 0.4초 묶어 보내기, 세션 만료 시 로컬 모드로), `src/lib/accountAuth.ts`(패스키 버튼 누를 때만 불러옴), 입력 규칙 `src/lib/syncData.ts`(서버·브라우저 공용).
  - 비로그인 방문은 `/api/health`만 부른다(`/api/me`는 내 공간이거나 이 브라우저가 로그인한 적이 있을 때만 — Workers 일 요청 한도 절약).
  - '이 브라우저의 내 데이터 삭제'는 서버로 보내지 않고(빈 목록 덮어쓰기 방지) 이 브라우저에서 로그아웃한다.
- **내 공간 계정 칸**(`src/components/AccountPanel.tsx`): 서버 없음(정적 배포) → '로그인 (준비 중)' 비활성 + "이 배포에는 서버 기능이 없어(정적 사이트)…" / 서버 있음 → 패스키로 로그인·가입 / 로그인 → 로그아웃(선택: 이 브라우저 기록도 지우기), 계정 데이터 내보내기, 계정 삭제(확인 후).
- **Worker E2E**: `npm run e2e:worker`(`playwright.worker.config.ts`, `scripts/e2e-worker-server.mjs`): 픽스처로 Worker 빌드(`dist-worker-e2e`) → 빈 로컬 D1(`.wrangler/e2e-state`, 실제 상태와 분리) 마이그레이션 → `wrangler dev` → Chromium 가상 인증기(CDP WebAuthn). `test:all`에 포함.
  - `tests/e2e-worker/permissions.spec.ts`: 권한 시험 8종(`docs/SECURITY_DATA_MODEL.md` §4).
  - `tests/e2e-worker/account.spec.ts`: 가입·합치기·두 기기(패스키 복사) 동기화·로그아웃·재로그인·내보내기·계정 삭제(DB 6개 표 0행 확인)·복제 패스키 거부·로컬 삭제가 서버 기록을 지우지 않음, 서버 배포의 404·보안 헤더.
- **문서**: `docs/SECURITY_DATA_MODEL.md`(D1·API 기준 전면 갱신, 권한 시험 8종 표), ADR-002 대체 표시(§2·§4), `docs/COST_FREE_TIER.md`(Workers·D1 행, Supabase 대체 표시), `docs/DEPLOY_CLOUDFLARE.md`(경로 A 정적 / 경로 B 서버 포함 — B는 사용자 승인 단계로만 기술), 개인정보 안내 페이지(로그인 시 서버 저장 항목).
- 스키마(`src/content.config.ts`) 변경 없음. 콘텐츠 폴더 수정 없음.

### 실행한 명령과 결과
(2026-11-26 이 작업 폴더, Node v26.13.1, Windows 11)

| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/syncData.test.ts tests/unit/server-api.test.ts` | 17/17(첫 실행은 시험 파일 문법 오류 1건 → 수정) |
| `npm run e2e:worker` 1차 | 9/10. 실패 1: 두 번째 기기에 패스키를 복사해 쓴 뒤 **첫 기기로 재로그인 400** — 서버의 서명 횟수 검사가 뒤처진 복사본을 거부(의도된 보안 동작). 시험을 '재로그인은 최신 기기에서, 뒤처진 복사본은 거부됨을 확인'으로 바꾸고, 화면 안내를 '등록 안 된 패스키'와 '확인 실패'로 나눔 |
| `npm run e2e:worker` 2·3차(새로 빌드) | **10/10**(권한 시험 8종 + 흐름 2 + 서버 배포 헤더·404 1), 약 1분 |
| `npm run test:all` 1차 | **실패**: `astro check` 1 error(권한 시험 파일의 헤더 배열 타입) → 타입 지정 |
| `npm run test:all` 2차(최종 코드) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 16파일 **172/172**, 렌더 검사 8/8, 운영 빌드 검사 통과(96개 파일), 정적 E2E **140/140**(내 공간 '로그인 (준비 중)' 비활성 포함 — 정적 빌드는 서버가 없어 로컬 모드), Worker E2E **10/10** |

커밋: `1bf21b3` 서버 API·브라우저 동기화·계정 칸 · 이어서 Worker E2E·문서 커밋(아래 git log)

### 미확인·리스크
- **실제 Cloudflare에서 안 돌려 봄**(배포는 승인 사항). 원격 D1 지연, 실제 기기 패스키(휴대폰·Windows Hello·iCloud 동기 패스키), `workers.dev`의 쿠키·rpID는 경로 B 배포 후 확인해야 한다.
- 동기화된 패스키(iCloud·Google)는 서명 횟수를 0으로 보내는 경우가 많아 카운터 검사가 사실상 꺼진다(라이브러리 기본 동작). 시험의 '복제 거부'는 가상 인증기 기준.
- 여러 기기에서 **동시에** 같은 종류를 고치면 마지막 저장이 이긴다(종류별 교체). 페이지를 열 때 서버 값을 받아 대부분 피한다.
- 요청 제한·봇 가입 방지(Turnstile)는 아직 없다(ADR-003 §5 계획). 무료 한도를 넘으면 과금 대신 그날 오류.
- 관리자 콘텐츠 기능(초안 검토·승인)은 없다. `/admin/`은 여전히 DEMO.
- WebKit·Firefox로는 Worker E2E를 돌리지 않았다(가상 인증기가 CDP 전용).

### ff-only 확인(총괄 요청)
- 확인 방법: 병합을 실행하지 않고 `git merge-base --is-ancestor`로만 판정.
- 결과: **ff-only 불가(갈라짐).** `feature/step02-prototype`(`3deb6fc`)에는 이 브랜치에 없는 커밋 4개(병합 커밋 `53bce85`, 총괄 문서 `92d58b3`·`c8ea7bf`·`3deb6fc`)가 있고, 이 브랜치에는 (b) 커밋이 있다. 공통 조상 `d6d15a5`((a) 커밋). 통합 쪽 변경 파일은 `docs/STATUS.md` 하나(9줄 추가)라 (b)와 겹치는 파일은 없다.
- 지시대로 일반 병합은 하지 않았다. 다음 작업 전에 총괄이 (b)를 통합에 병합하면 이 브랜치를 그 결과로 ff-only 할 수 있다.

## 2026-11-26 (4) — ADR-003 단계 1: (a) Cloudflare 어댑터 적용, 정적 배포 경로 유지

시작: `git merge --ff-only feature/step02-prototype` → `27115cd`. Cloudflare 로그인·리소스 생성·배포 없음(로컬만).

### 한 일
- **빌드 대상 두 가지**(`astro.config.mjs`):
  - **정적(기본, 지금 업로드 경로):** `npm run build` / `npm run build:deploy` → `dist` — 어댑터 없이 지금과 똑같다(파일 구조 `dist/index.html`… 그대로, `_worker.js`·`client/` 없음).
  - **Worker:** `npm run build:worker`(`scripts/build-worker.mjs`, `BUILD_TARGET=worker`) → `dist-worker/client`(사전 렌더 정적 자산) + `dist-worker/server`(Worker). 정적 빌드와 같은 검사 순서(콘텐츠 검사 → 빌드 → 검색 색인 → `_headers`·`robots.txt` → 빌드 후 검사, 서버 번들도 비밀 키·비공개 내용 검사). `--deploy`면 `SITE_URL` 필수.
  - 어댑터 설정: `prerenderEnvironment: 'node'`(페이지가 빌드 때 `node:fs`로 백로그를 읽음), `imageService: 'compile'`(IMAGES 바인딩 불필요), Astro `session: false`(어댑터가 SESSION KV 바인딩을 자동 추가하지 않게 → 배포 때 KV 자동 생성 없음). 생성된 `dist-worker/server/wrangler.json`의 바인딩은 D1 `DB`뿐(KV·IMAGES 없음) 확인.
  - `/api/*`는 Worker 빌드에서만 주입(`src/server/route.ts` → `src/server/api.ts`). 정적 빌드에는 서버 경로가 없다(어댑터 없이 서버 경로가 있으면 빌드 실패하므로 `src/pages` 밖에 둠). 지금 API는 `/api/health`만(다음 단계에서 로그인·동기화).
- `wrangler.jsonc`(이름 `claude-codex-guide-ko`, D1 `DB`, `database_id`는 자리값 — D1 생성 승인 후 실제 값), `migrations/0001_init.sql`(사용자·패스키·세션 해시·챌린지·즐겨찾기·진도·내 프롬프트·감사 로그).
- 시험용 빌드가 `wrangler`의 '마지막 빌드' 가리킴(`.wrangler/deploy/config.json`)을 남기면 지움(시험 빌드를 배포로 착각하지 않게).
- 루트 의존성 추가(정확한 판 고정): `@astrojs/cloudflare` 14.4.9, `@simplewebauthn/server` 14.1.0, `@simplewebauthn/browser` 14.0.0, 개발용 `wrangler` 4.168.0. `npm audit --omit=dev` 0건. `workerd`·`esbuild` 설치 스크립트는 npm 정책으로 실행 안 됨(실행 없이 동작).

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npm run build:worker` | 통과 30초. 콘텐츠 8개, 가이드 페이지 8, Pagefind 8, 사이트맵 23, 비밀 키 검사 97개 파일(서버 번들 포함) 0건, 비공개 노출 0 |
| `wrangler d1 migrations apply DB --local` → `wrangler dev`(로컬) | 기동 5.0초. `/`·`/guides/` 200(정적 자산, CSP 헤더 적용), `/api/health` 200 `{"ok":true,"server":true,"db":true}`, 없는 API 404 JSON, 없는 페이지 404 |
| `npx eslint .` / `npx astro check` / 새 단위 시험 `server-api.test.ts` | 0 / 0 errors / 3/3 |
| `npm run test:all` | **통과(exit 0)**: Vitest 158/158, 렌더 검사 8/8, 운영 빌드 검사 통과, E2E 140/140 |
| `SITE_URL=https://claude-codex-guide-ko.owoouant60.workers.dev OUT_DIR=reports/static-check npm run build:deploy` | 통과. 파일 94개, 평평한 `dist` 구조(대시보드 업로드 그대로 가능), 확인 후 삭제 |

### 다음 (b)
패스키 로그인·로그아웃·계정 삭제·내보내기, 즐겨찾기·진도·내 프롬프트 동기화(로컬과 합치기), 서버 없음 감지(정적 배포에서 정직한 로컬 모드), 권한 시험 8종을 D1·API 기준으로 자동화, `wrangler dev` E2E, 문서 갱신.

## 2026-11-26 (3) — 품질 검토(`docs/reviews/2026-11-26-quality.md`) 결함 수정

시작: `git merge --ff-only feature/step02-prototype` → `b830f5f` 빨리 감기 성공(ADR-003 승인, 콘텐츠 8개 공개 병합).

### (1) 항목별 처리
| 항목 | 처리 | 내용 |
|---|---|---|
| **M-1** 공개 문서 0개일 때 검색·질문 도우미가 '인덱스 못 불러옴/개발 서버' 오류 | **고침** | `src/lib/pagefind.ts`: Pagefind를 부르기 전에 `pagefind-entry.json`의 언어 색인이 비었는지 확인 → 비었으면 Pagefind를 부르지 않고 '빈 색인' 상태(Pagefind의 `No language indexes found` 콘솔 오류도 안 남). 검색 대화상자·질문 도우미는 "아직 공개된 문서가 없습니다. 출처 확인과 관리자 승인을 마친 문서부터 검색됩니다.", 진짜 장애는 "잠시 뒤 다시 시도". '개발 서버' 문구는 `astro dev`에서만. 질문 도우미·가이드 목록은 공개 문서 수가 0이면 색인을 아예 부르지 않음 |
| **M-2** WebKit에서 실습 오류가 'Script error.'로만, 무한 루프 안내 사라짐 | **고침** | WebKit에서 직접 확인: 격리 iframe(`sandbox` + `srcdoc`)의 오류 이벤트는 `Script error.`·`e.error` 없음·줄 0, `try/catch`로는 원래 메시지를 얻음. 그래서 ① 반복문 보호가 던지기 전에 안내를 직접 보냄(엔진 무관, 중복 없음) ② 실행 직전 일부러 오류를 한 번 내 보아 **오류를 숨기는 브라우저에서만** 사용자 JS를 `try`로 감싸 원래 `TypeError: …`를 보냄(감싸면 최상위 `let`·`const`가 블록 범위가 되므로 숨기지 않는 브라우저는 그대로 실행) ③ 그래도 숨겨진 오류(이벤트 처리기·타이머 안 등)는 "이 브라우저(Safari 계열)가 오류 내용을 숨겼습니다" 설명을 덧붙임 |
| **M-3** 모바일 메뉴가 늦게 접혀 CLS 0.33~0.35 | **고침** | 첫 페인트 전 인라인 스크립트가 `<html data-js="on">`을 달고, CSS가 그 기준으로 메뉴를 처음부터 접고 메뉴 버튼을 처음부터 보임(JS가 꺼지면 지금처럼 펼침). E2E: 360px에서 `/`·`/guides/`·`/playground/`의 layout-shift 합계 < 0.1 |
| L-1 실습 오류 줄 번호가 문서 기준 | **고침(일부)** | 사용자 JS 실행 중 난 오류는 "(JavaScript 칸 N번째 줄)". 이벤트 처리기 등 나중에 난 오류는 "(줄 N)" 그대로 |
| L-2 WebKit 클립보드 시험(테스트 문제) | **고침** | 권한 부여·클립보드 내용 확인은 Chromium에서만, 다른 엔진은 '복사했습니다' 알림 확인 |
| L-3 WebKit 첫 Tab(엔진 기본 동작) | **고침(시험)** | WebKit에서는 건너뜀 + 이유 기록(Safari 기본 Tab은 링크를 건너뜀). 사이트 수정 없음 |
| L-5 `:has()` 미지원 시 두 판이 함께 보임 | **고침** | 프롬프트 라이브러리에 `@supports not selector(:has(a))`일 때만 보이는 안내 |
| L-6 HSTS 없음 | **고침** | `_headers`에 `Strict-Transport-Security: max-age=31536000`(하위 도메인 포함은 사용자 도메인 때 검토). `unsafe-inline`을 해시로 바꾸는 일은 보류(실습 iframe이 부모 CSP를 물려받아 인라인 허용이 필요 — ADR-003 본구현 때 재검토) |
| (총괄 추가) 요약 카드의 실습 배지 범위 | **고침** | 질문 도우미 답변 카드(`/ask/`)와 분야별 활용 사례 카드(`/explore/[분야]/`)가 '실습 통과'만 표시하던 것을 가이드 목록·카드와 같은 `handsOnView` 문구로("실습: 공통 통과 · Claude Code 미실행 · Codex 차단", 도구별 기록이 없으면 "공통 실습 …"). 점검한 곳: 가이드 상세 배지·가이드 목록·GuideCard(관련 문서·홈 최근 가이드)·분야 카드·질문 도우미·검색 대화상자(실습 표시 없음). `/about/labels/`에 범위 설명 추가. E2E 2개. 실제 콘텐츠 빌드(`dist`)의 `/explore/infra/`·`/ask/`·`/guides/`에서 범위 문구 확인 |
| L-7 `/404`가 200 | 보류 | 정적 자산 설정만으로 상태 코드를 바꿀 수 없음. ADR-003 본구현(Worker)에서 처리하거나 정식 공개 전 점검표에 유지 |
| L-4 Firefox 환경 차단 | 보류 | 이 PC 시스템 구성 문제(검토 보고서 §L-4) |
| (설정) WebKit 프로젝트 | 추가 | `playwright.config.ts`에 `webkit` 프로젝트, `npm run e2e`는 `--project=chromium`(test:all 시간 유지), `npm run e2e:webkit` 추가 |

### (2) 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| WebKit 탐침(임시 스크립트, 저장소 밖에서 지움): 격리 iframe 오류 이벤트 vs `try/catch` | WebKit `Script error.`·`hasErr:false`·줄 0 / `try`로 `TypeError: undefined is not an object (evaluating 'o.name')`. Chromium은 둘 다 원래 메시지 |
| `npx eslint src tests scripts` / `npx astro check` / `npx vitest run` | 0 / 0 errors / 155/155 |
| `npx playwright test --project=chromium -g "품질 검토\|J9\|J8\|J6\|J2\|공통 접근성\|배포 보안"` | 23/23 (새 회귀 시험 4개 포함) |
| `npx playwright test --project=webkit` (전체) | **137 통과, 1 건너뜀(L-3 Tab), 실패 0** — 검토 때 129/134(실패 5) |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 155/155, 렌더 검사 8/8, 운영 빌드 검사 통과, E2E(Chromium) **138/138**(134 + 새 4) |
| (범위 표시 추가 후) `npm run test:all` | **통과(exit 0)**: Vitest 155/155, 렌더 검사 8/8, 운영 빌드 검사 통과, E2E(Chromium) **140/140**(+ 범위 표시 2) |

### (3) 미확인
- 실제 Safari(macOS·iOS)는 확인 못 함(Playwright WebKit Windows 빌드만). 실제 미리보기 주소의 Lighthouse CLS는 새 버전 업로드 후 다시 재야 한다.
- 실습: 오류를 숨기는 브라우저에서는 사용자 코드를 `try`로 감싸므로 최상위 `let`·`const`·`class`를 HTML `onclick` 속성에서 쓸 수 없다(그 브라우저에서만).

## 2026-11-26 (2) — 날짜 기준을 한국 시간(Asia/Seoul)으로 (콘텐츠 개발 요청 7, 급한 수정)

- **문제:** `check-content`의 '오늘'이 UTC라 한국 00~09시에는 오늘(KST) 날짜를 적은 글이 `date-in-future`로 빌드 차단됨. `content/round-01`(`21dee3c`)이 KST 01시에 8건으로 막힘.
- **수정:** `src/lib/projectDate.ts` — 프로젝트 시간대 날짜·시각(기본 `Asia/Seoul`, Node에서는 `PROJECT_TIME_ZONE` 환경 변수로 변경 가능, 잘못된 이름은 오류). '오늘+1일 허용' 같은 완화는 쓰지 않음.
- **같은 방식으로 날짜를 다루던 곳 점검·수정:**

| 위치 | 전 | 후 |
|---|---|---|
| `check-content`(문서 날짜 미래 판정) `checks.ts`·`evidence.ts`(캡처일) | UTC 오늘 | 한국 오늘. CLI에 `--now <ISO>`(시험용), 출력에 `기준일 YYYY-MM-DD (Asia/Seoul)` |
| frontmatter 날짜 정규화(`guideDoc.ts`)·화면 날짜(`content.ts` `isoDate`) | 시각이 있는 값은 UTC 날짜 | 한국 날짜(날짜만 적은 값은 그대로) |
| 가이드 목록 '최근 N일 안에 확인' 필터(`guideFilter.ts`) | UTC 오늘 기준 일수 | 한국 오늘 기준 |
| 내 공간: 내보내기 파일 이름·프롬프트 저장일 | UTC 날짜 | 한국 날짜 |
| 관리자 데모 감사 로그 시각 | UTC 시각을 표시(시간대 표시 없음) | 한국 시각 + `KST` |
| `capture-evidence.mjs` 증거 목차 날짜 | UTC 날짜 | 한국 날짜 |
| 보고서의 `generated_at`·`checkedAt` 등 ISO 시각 | `…Z`(UTC 명시) | 그대로(시간대가 문자열에 있으므로 오해 없음) |

| 명령 | 결과 |
|---|---|
| `node -e projectDate(...)` 경계 확인 | `2026-11-25T14:59:59Z`→11-25, `15:00:00Z`→11-26, `23:59:59Z`→11-26, `11-26T00:00:00Z`→11-26 |
| `npx vitest run tests/unit/projectDate.test.ts …`(관련 4파일) | 56/56. 새 시험 `projectDate.test.ts`: UTC 15:00~23:59 경계 5개, 시간대 변경·잘못된 이름, frontmatter 시각 포함 값, 미래 날짜 판정(UTC 15:00·16:00·23:59:59엔 통과, 14:59:59엔 차단, 다음 날은 계속 차단), 캡처일, 목록 필터 일수, CLI `--now` 2건 |
| 재현: `21dee3c`의 가이드 8개를 임시 폴더로 꺼내 `check-content` (UTC 16:55 = KST 01:55) | 옛 기준(`--today` UTC 날짜): `date-in-future` **8건** → 새 기본값: 기준일 2026-11-26(Asia/Seoul), **오류 0** |
| `npx eslint src scripts tests` / `npx astro check` | 0 / 0 errors |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest **155/155**(138 + 17), 렌더 검사 8/8, 콘텐츠 검사 "기준일 2026-11-26 (Asia/Seoul)", 운영 빌드 검사 통과, E2E 134/134 |

ADR-003 본구현은 시작하지 않았다(사용자 확인 대기).

## 2026-11-26 (1) — ADR-003 운영 기반 결정안 + 로컬 POC

시작: `git merge --ff-only feature/step02-prototype` → `ce62ef8` 빨리 감기 성공. **Cloudflare 계정 로그인·리소스 생성·배포·결제·외부 유료 API 호출은 하지 않았다(로컬만).**

### (1) 한 일
- `docs/ADR-003-cloudflare-full-stack.md`(제안, 사용자 확인 대기): 공식 문서 약 30개 페이지 확인(Workers·정적 자산·D1·KV·R2·Workers AI·Vectorize·Cron·Turnstile·Access·wrangler·Astro 어댑터·Supabase 일시 중지·Neon 요금·SimpleWebAuthn). 후보 비교(Cloudflare / Supabase / Neon), 기능별 설계(패스키 로그인·동기화·관리자 서버 권한·GitHub 없는 공개 절차·AI 예산 장치·주간 출처 확인·MDX 유지), 배포·운영(`wrangler deploy`, 백업, 한도 감시, 장애 시 물러나기), 비용 위험, 이행 계획, 영향 문서.
- **추천안:** Cloudflare Workers(정적 자산 + `/api/*`만 서버) + D1 + 패스키 로그인(관리자는 DB 역할, 선택으로 Access) + Workers AI(무료 한도 안, 초과 시 검색 기반) + Cron, 이 PC에서 `wrangler deploy`, 콘텐츠는 MDX 유지.
- 로컬 POC `experiments/cloudflare-poc/`(자체 `package.json`, 루트 lint·타입 검사에서 제외 — `eslint.config.js`·`tsconfig.json`에 `experiments` 추가). 새 의존성은 이 폴더에만: `@astrojs/cloudflare` 14.4.9(MIT), `wrangler` 4.168.0(MIT/Apache-2.0), `@simplewebauthn/server` 14.1.0·`browser` 14.0.0(MIT), `astro` 7.4.13(루트와 같은 판). 루트 `package.json`·잠금 파일은 바꾸지 않음.

### (2) 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npm view <패키지> version license time.modified peerDependencies` (4개) | 위 판·라이선스, 최근 수정 2026-09~11(유지 중). 어댑터 peer: astro ^7.4.0, wrangler ^4.125.0 |
| `experiments/cloudflare-poc`: `npm install` | 성공. `workerd`·`esbuild` 설치 스크립트는 npm 정책으로 실행 안 됨 — 실행 없이도 `workerd.exe`가 선택 의존성으로 설치되어 동작 |
| `npx astro build` | 성공 27.6초. `dist/client`(사전 렌더 페이지·자산·`_headers`) + `dist/server`(Worker, 1.16 MB/압축 271 KB). 어댑터가 `SESSION`(KV)·`IMAGES` 바인딩을 자동 추가함(ADR §5 주의) |
| `node poc-test.mjs` (로컬 D1 마이그레이션 → `wrangler dev` → Chromium 가상 패스키) | **17/17 통과** — 정적 200, 다른 출처 POST 403, 로그인 전 401, 패스키 가입 392 ms, D1 쓰기·읽기, 일반 사용자 관리자 API 403, 브라우저 역할 조작 후에도 403, 로그아웃·재로그인 169 ms, 내보내기, DB 역할 부여 후 승인·감사 로그, 계정 삭제, `/api/me` 중앙값 26 ms. 결과 `docs/evidence/adr-003/poc-result.json` |
| 루트 `npm run test:all` (experiments 제외 설정 후) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 138/138, 렌더 검사 8/8, 운영 빌드 검사 통과, E2E 134/134 — POC 폴더가 기존 검사에 영향 없음 |

### (3) 미확인·리스크
- 무료 Workers **요청당 CPU 10 ms** 안에 패스키 검증·AI 처리가 드는지 — 로컬은 CPU를 재지 않음, 첫 배포 후 측정.
- `wrangler deploy`를 같은 이름(`claude-codex-guide-ko`)으로 하면 대시보드로 만든 Worker를 대체하고 주소를 유지하는지 — 문서에 없음.
- 본 사이트 전체를 어댑터로 빌드하면 산출물이 `dist` → `dist/client`로 바뀐다 → 빌드 후 검사·검색 색인·E2E 서버 경로 수정 필요(본구현 1단계).
- Zero Trust 무료 사용자 수, D1 FTS5 지원, Workers AI 모델별 Neuron 소모, Vectorize 무료 여부(문서 충돌) — 미확인.

## 2026-11-25 (7) — 배포 문서를 실제 방식(Workers 정적 자산)으로 정정

시작: `git merge --ff-only feature/step02-prototype` → `7019350` 빨리 감기 성공. 코드는 바꾸지 않았다(문서만).

- 사실(총괄 확인, `docs/STATUS.md` 2026-11-25 (4)): 사용자가 대시보드에서 올린 결과 **Workers 정적 자산**, 주소 `https://claude-codex-guide-ko.owoouant60.workers.dev/`. `_headers` 전부 적용, 없는 주소 404 + 사이트 404 페이지, `/_headers` 404, `/_astro/*` 장기 캐시, 코드 실습 동작.
- 공식 문서 재확인(2026-11-25, 11개 페이지: 직접 업로드·정적 자산 요금·한도·롤백·버전과 배포·workers.dev·라우팅·SSG·대시보드 시작·헤더·요금):
  - 확인됨: 주소 형식 `<Worker 이름>.<계정 하위 도메인>.workers.dev`(하위 도메인 변경 경로 포함), 대시보드 되돌리기 경로(Deployments → ⋯ → Rollback, 최근 100개 버전), 정적 자산 요청 무료·무제한, 버전당 20,000개·파일당 25 MiB, `_headers` 파일은 공개 자산이 아님.
  - **미확인:** 대시보드로 폴더를 올려 Worker를 만드는 절차(문서에 없음, 실제로는 성공), **같은 Worker에 새 버전을 대시보드로 올리는 경로**(문서에는 Git·wrangler·API만), 대시보드 업로드 한도, 설정 없을 때의 404 기본값(실제 동작은 문서의 `"404-page"`와 같음), 이름 변경 시 옛 주소 처리.
- 고친 문서: `docs/ADR-002-…` §1-00 추가(실제 방식·대조표, Pages는 §1-0 '대안'으로), `docs/DEPLOY_CLOUDFLARE.md` 전면 정정(주소·`SITE_URL` 순서, PowerShell 예시를 실제 workers.dev 주소로, 새 버전 업로드 미확인과 대안, 확인 결과표, 되돌리기, 사용자 도메인·색인 허용 시 workers.dev 중복 주의), `docs/COST_FREE_TIER.md` Cloudflare 행.
- 남은 개발 과제(기록만): 사용자 도메인 + 색인 허용 때 workers.dev 주소 중복 방지 — 지금 `_headers` 호스트 규칙은 `*.pages.dev`만 다룬다.

| 명령 | 결과 |
|---|---|
| `npm run lint` | 0 problems (문서만 바뀌어 다른 검사는 돌리지 않음) |

## 2026-11-25 (6) — E2E 간헐 실패(즐겨찾기) 수정

시작: `git merge --ff-only feature/step02-prototype` → `dbb3269` 빨리 감기 성공.

- **증상(총괄 재현):** `journeys.spec.ts:300` "즐겨찾기 → 내 공간 → JSON 내보내기 → 삭제"가 10회 중 1회 실패 — 클릭 직후 `aria-pressed`가 `false`로 남음.
- **원인:** `client:load` 섬은 서버에서 그린 버튼이 먼저 보이고, 수화(hydration) 전에는 클릭 처리기가 없다. 테스트(또는 사용자)가 그 사이에 누르면 조작이 사라진다. 검토 M-2와 같은 원인.
- **수정(`dc3d85d`):** `src/lib/useHydrated.ts` — 되돌려 적용할 수 없는 조작 컨트롤은 수화 후에만 활성. Playwright·사용자 모두 비활성 버튼은 '눌러지지 않음'이 분명하고, Playwright는 활성화될 때까지 기다린다. 테스트를 느슨하게 바꾸지 않았다.
- **같은 패턴 점검(섬 9개):**

| 섬 | 수화 전 조작 | 처리 |
|---|---|---|
| FavoriteButton | 버튼 | **비활성(이번 수정)** |
| AdminDemo | 초기화·전환 버튼, 사유 입력 | **비활성** |
| MyArea | 내보내기·삭제 버튼(목록 버튼은 수화 후에만 생김) | **비활성**(`loaded` 기준) |
| RoadmapChecklist | 체크박스·초기화 | **비활성** |
| GuideExplorer | 필터 체크박스·라디오·선택·초기화·펼치기 | **비활성**(`ready` 기준). 검색어 입력은 막지 않고 수화 후 옮김(M-2) |
| PromptBuilder | 만들기 버튼 | 이미 비활성(M-2) |
| AskAssistant | 질문 제출 | 이미 처리(수화 전 제출 → `?q=`로 다시 열려 답함) |
| Playground | 샘플 선택·편집기 / 실행 버튼 | 선택·편집은 수화 후 반영(M-2), 실행 버튼은 수화 직후 자동 실행되므로 잃는 조작 없음 |
| SearchDialog(`client:idle`) | 검색 버튼은 `/guides/` 링크라 수화 전에도 동작 | 해당 없음 |
| RoadmapOverview(`client:idle`) | 표시만 | 해당 없음 |

| 명령 | 결과 |
|---|---|
| `npx playwright test "tests/e2e/journeys.spec.ts:300" --repeat-each=20` | **20/20 통과** |
| `npx playwright test -g "수화 전 클릭\|J4\|J2\|J10\|관리자"` | 13/13 (새 결정적 시험 2개: 섬 스크립트를 1.5초 늦춰 수화 전에는 비활성, 수화 후 클릭·체크가 저장됨) |
| `npx eslint src tests` / `npx astro check` | 0 / 0 errors |
| 깨끗한 checkout: `git worktree add --detach <세션 임시 폴더> dc3d85d` → `npm ci` → `E2E_PORT=4498 npm run test:all` | `npm ci` 취약점 0건. **test:all 통과(exit 0)**: lint 0, astro check 0 errors, Vitest **138/138**, 렌더 검사 8/8, 빌드 검사 통과, E2E **134/134**(132 + 수화 전 클릭 2). 확인 후 임시 worktree 삭제 |

미확인: 새 결정적 시험이 '수정 전 코드에서 실패하는지'는 따로 돌려 보지 않았다(수정 전 실패는 총괄의 10회 반복 결과로 확인). 수화 전에는 버튼이 잠깐(보통 1초 미만) 비활성으로 보인다.

## 2026-11-25 (5) — Cloudflare 대시보드 공개 준비 (배포는 하지 않음)

시작: `git merge --ff-only feature/step02-prototype` → `f3eb393` 빨리 감기 성공. **배포·계정 로그인·계정 생성·원격 푸시·wrangler 배포는 하지 않았다.**

### (1) 결정 (공식 문서 확인 2026-11-25, `docs/ADR-002` §1-0)
- 지금: **Cloudflare Pages 직접 업로드**(대시보드 끌어다 놓기, 파일 1,000개·파일당 25 MiB). 저장소가 없고 wrangler가 승인 사항이라 대시보드만으로 지금 되는 유일한 방식. 직접 업로드 프로젝트는 나중에 Git 연동으로 못 바꿈 → 저장소 승인 후 새 프로젝트(Workers 정적 자산 + Workers Builds 우선 검토)로 이전.
- 확인한 문서 15개(Workers 정적 자산·Astro 가이드·Pages Astro 가이드·직접 업로드·Pages→Workers 이전·빌드 이미지 2종·한도 3종·헤더 2종·미리보기 2종·SSG 404). **확인 못 한 것:** Git 연동의 비공개 저장소 지원, Workers 대시보드 끌어다 놓기, 정적 자산 요청이 Workers 일 10만 회 한도에 드는지, Node 26 지원(목록은 22·24), `_headers`가 미리보기 주소에도 적용되는지, 대시보드 되돌리기(rollback) 문서.
- `docs/COST_FREE_TIER.md` Cloudflare 행 갱신.

### (2) 구현
| 항목 | 내용 |
|---|---|
| 보안 헤더(검토 L-5) | `scripts/write-deploy-files.mjs`가 빌드마다 `dist/_headers` 생성: CSP(`default-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`, Pagefind용 `'wasm-unsafe-eval'`, 코드 실습 srcdoc iframe이 부모 CSP를 물려받으므로 `script-src 'unsafe-inline'` 허용), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy`, `/_astro/*` 장기 캐시. `_headers`는 비밀 키 검사 대상(확장자 없는 파일 포함, H-1) |
| 색인 정책 | 기본 '공개 전': 모든 페이지 `X-Robots-Tag: noindex`, `robots.txt`에 사이트맵 없음(크롤링은 허용해야 noindex를 읽음). `SITE_URL`이 실제 https 주소 + `SITE_INDEXING=on`일 때만 색인 허용·사이트맵 안내. 사용자 도메인이면 `*.pages.dev`에 noindex |
| canonical·OG(검토 L-4) | 모든 페이지 `og:title`·`og:description`·`og:type`·`og:locale`·`og:site_name`. `canonical`·`og:url`은 `SITE_URL`이 있을 때(`build:deploy`)만 — localhost 주소를 박지 않음 |
| 404 | Pages는 `dist/404.html` 사용(Astro 생성, 추가 설정 없음) |
| `verify-build` | `_headers`·`robots.txt` 존재, 규칙 100개·한 줄 2,000자 한도, 필수 헤더, 색인 정책 일치(공개 전 noindex / 색인 허용 시 사이트맵=SITE_URL, 로컬 빌드는 색인 허용 금지) |
| 시험 서버 | `scripts/lib/static-server.mjs`가 `dist/_headers`를 적용 → **E2E 전체가 배포와 같은 CSP 아래에서 실행** |
| 문서 | `docs/DEPLOY_CLOUDFLARE.md`(B안 단계·A안 이전·SITE_URL 순서·색인 전환·되돌리기·도메인·비용·공개 전 점검표) |

### (3) 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/verify-build.test.ts` | 26/26 (배포 파일 생성 4 + verify-build 배포 파일 검사 음성 4 추가) |
| `npx playwright test -g "배포 보안\|J8\|J9\|J2\|사이트맵"` | 17/17 — CSP 아래에서 검색(Pagefind wasm)·실습 iframe·질문 도우미 동작, CSP 위반 0 |
| `npm run test:all` | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest **138/138**, 렌더 검사 8/8, 운영 빌드 검사 통과(색인 정책 공개 전, dist 64개 파일), E2E **132/132**(130 + 배포 헤더 2) |
| `SITE_URL=https://deploy-test.invalid OUT_DIR=reports/deploy-test npm run build:deploy` (시험 전용 예약 도메인) | **통과(exit 0)**: 사이트맵 15개 모두 `https://deploy-test.invalid/…`, noindex 페이지 12, `_headers`(CSP·nosniff·Referrer·Permissions·X-Frame·COOP·`X-Robots-Tag: noindex`·`/_astro/*` 캐시) 생성, `robots.txt` 사이트맵 없음, `canonical`·`og:url` = 시험 주소, 비밀 키 검사 63개 파일(`_headers` 포함) 0건, 파일 64개. 확인 후 산출물 삭제. 로컬 빌드(`dist`)에는 canonical 없음(0건) |

### (4) 리스크·미확인
- CSP가 `script-src 'unsafe-inline'`을 허용한다(실습 iframe·Astro 인라인 스크립트). 해시 기반 강화는 후속.
- 실제 Cloudflare에서 `_headers`·404·noindex가 적용되는지는 배포 후 확인해야 한다(로컬 시험 서버는 우리 해석기로 흉내 냄).
- 끌어다 놓기 1,000개 한도: 지금 약 65개. 128개 공개 때 늘어나는 양은 측정 전.

## 2026-11-25 (4) — 콘텐츠 담당 개발 요청(`docs/status/content.md` §6) 처리

시작: `git merge --ff-only feature/step02-prototype` → `f5902e8`로 빨리 감기 성공(실제 가이드 8개, 모두 `in_review`). 가이드 파일(`src/content/guides/`)은 고치지 않았다.

### (1) 항목별 처리
| 요청 | 처리 | 내용 |
|---|---|---|
| §6-1 도구별 실습 상태 필드 | **고침** | 스키마에 **선택 필드** `hands_on_by_tool: { common?, claude-code?, codex? }`(값 `passed/failed/not-run/blocked`) 추가 — 필드 추가만, 기존 8개 글은 그대로 통과(운영 빌드·렌더 검사 확인). 스키마 규칙: `tools`에 없는 도구 금지, 어느 값이든 `passed`/`failed`면 증거 필요(`check-content`의 '확인 가능한 증거' 규칙도 도구별 값까지 봄). 화면(`src/lib/handsOn.ts`): 필드가 있으면 상세 배지를 '공통 실습 / Claude Code 절차 / Codex 절차'로 나누고 적지 않은 도구는 '미실행', 없으면 배지 이름을 '공통 실습'으로 하고 "도구별 결과는 아직 따로 기록되지 않았다"는 안내를 붙임. 목록 카드도 "공통 실습 통과" / "실습: 공통 통과 · Claude Code 미실행 · Codex 차단"처럼 같은 기준. `docs/CONTENT_STANDARD.md`에 필드와 기록 규칙 추가. **8개 글에 값 채우기는 콘텐츠 담당 몫** |
| §6-2 `__pycache__/` | **고침** | `.gitignore`에 `__pycache__/`, `*.py[cod]` |
| §6-3 초안 렌더 검사 | **고침**, `test:all`에 **넣음** | `npm run check:render`(`scripts/check-render.mjs`): 모든 상태를 `RENDER_ALL_GUIDES=1`로 OS 임시 폴더에 렌더만 하고 지움. 페이지가 빠지거나 '중복' 경고가 나면 실패. 문제 ①(Windows 절대 경로) → `content.config.ts`가 절대 경로를 `file://` URL로 바꿈. 문제 ②(캐시 중복 경고) → `astro.config.mjs`의 `cacheDir`를 `ASTRO_CACHE_DIR`로 바꿀 수 있게 하고, 렌더 검사는 임시 캐시, E2E 빌드는 `node_modules/.astro-e2e`를 씀(운영 캐시를 건드리지 않음 — 시험으로 확인). **`test:all`에 넣은 이유:** 운영 빌드는 `published`만 렌더해 지금 8개 글(전부 `in_review`)의 MDX·스키마 오류를 하나도 검사하지 않음. 추가 시간 약 8초 |
| (메모) `/updates/` 상태 | **고침** | 도구 변경 확인 기록이 관리자 검토 전이라 `UPDATES_STATUS = draft` → M-3 정책대로 noindex + 사이트맵 제외(사이트맵 16 → 15개) |
| §6-4 이미지 자산 규칙, §6-5 구조화된 출처 필드, §6-6 실습 파일 다운로드 | 이번 배정 밖(보류) | 총괄 배정에 없음. 참고: 이미지 종류·캡처 기록은 이미 `media` 필드(STEP 04)로 있음. 상대 경로 이미지는 Astro가 해당 페이지를 만들 때만 산출물에 넣으므로 `public/` 대신 가이드 옆에 두면 승인 전 배포물에 포함되지 않음 |

비공개 글 누출 재확인: 실제 8개(`in_review`)로 `npm run build` → 가이드 페이지 0개, 검색 인덱스 0개, `verify-build` 통과(비공개 요약·제목·본문 문장 노출 0, 비밀 키 0). 렌더 검사용 빌드는 임시 폴더에만 생기고, 그 dist를 배포하면 `verify-build`가 비공개 문서 페이지를 잡아 실패한다.

### (2) 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `node scripts/check-render.mjs` (실제 8개) | 통과, 8개 모두 렌더(약 8초), `node_modules/.astro/data-store.json` 수정 시각 변화 없음 |
| `node scripts/check-render.mjs --guides <절대 경로>/tests/fixtures/guides` | 통과(초안 1 + 공개 5, 절대 경로 오류 없음) |
| 음성: `--guides tests/fixtures/render-bad/mdx` / `.../schema` | 둘 다 **exit 1** — "Expected a closing tag for `<div>`" / "tools에 없는 도구의 실습 상태입니다: codex", "hands_on_by_tool.codex가 passed이면 증거가 1개 이상 필요합니다" |
| `npx eslint .` | 1차 1 error(`check-render.mjs` 쓸모없는 초기값) → 수정 후 0 |
| `npx astro check` | 0 errors, 0 warnings, 2 hints(기존) |
| `npx vitest run` | 13파일 **130/130**(기존 124 + 렌더 검사 3 + 실습 표시 3) |
| `npm run build` (실제 8개, `in_review`) | 통과. 가이드 페이지 0, 사이트맵 15, noindex 12 |
| `npx playwright test -g "실습 상태\|M-3\|사이트맵\|J2\|J1"` | 13/13 통과 |
| 깨끗한 checkout: `git worktree add --detach <세션 임시 폴더> 22296f5` → `npm ci` → `E2E_PORT=4498 npm run test:all` | `npm ci` 취약점 0건. **test:all 통과(exit 0)**: lint 0, astro check 0 errors, Vitest **130/130**, 렌더 검사 8개(`in_review` 8) 통과, 콘텐츠 검사 8개 오류 0·경고 0, 운영 빌드 검사 통과(비공개 노출 0), E2E **130/130**(127 + 실습 상태 3). 확인 후 임시 worktree 삭제 |

### (3) 미확인·리스크
- 렌더 검사는 '빌드가 되는가'까지다. 렌더된 화면이 맞는지(표·이미지·링크)는 보지 않는다.
- `RENDER_ALL_GUIDES`가 켜진 채 배포 빌드를 하면 비공개 글 페이지가 생긴다. `verify-build`가 잡아 실패시키지만, 배포 설정에 이 변수를 넣지 말 것.
- 8개 글은 아직 `hands_on_by_tool`이 없어 화면에 '공통 실습' 안내가 붙는다(의도된 상태). 값을 채우면 도구별 배지로 바뀐다.

## 2026-11-25 (3) — 픽스처 증거 로그 미커밋(통합 시험에서 발견)

### 무엇이 문제였나
총괄이 `feature/step04-pipeline` + `content/round-01`을 합친 깨끗한 폴더에서 `npm run test:all`을 돌리자 Vitest 117/121(4개 실패), E2E 웹 서버 빌드 실패.
원인: 픽스처 증거 로그 3개(`tests/fixtures/evidence/IN-002-run.log`, `tests/fixtures/pipeline/good/evidence/{AU-001-dry-run,SW-001-run}.log`)가 `.gitignore`의 `*.log`에 걸려 **커밋되지 않았고**, 이 작업 폴더에는 파일이 있어서 여기서만 통과했다. 앞선 "test:all 통과" 기록은 이 폴더 기준이었고 깨끗한 checkout에서는 재현되지 않았다.

### 고친 것 (`6b9ec40`)
- `.gitignore`: `*.log`는 유지, 예외 `!docs/evidence/**/*.log`(가이드 실습 증거 — 같은 함정이 콘텐츠 작성에도 생길 수 있어 함께 추가), `!tests/fixtures/**/*.log`
- 빠졌던 픽스처 로그 3개 커밋
- 재발 방지: `check-content`가 참조 파일(이미지·실습 파일·증거)이 **있어도 `git check-ignore` 대상이면 `ref-git-ignored` 오류**. `-z`로 한글 경로 처리, Git 저장소가 아니면 알림만. 단위 테스트 2개 + CLI 음성 테스트 1개(무시되는 `reports/` 안의 증거 → exit 1)

### 실행한 명령과 결과
| 명령 | 결과 |
|---|---|
| `git status --ignored --short` (수정 전) | `!! tests/fixtures/evidence/`, `!! tests/fixtures/pipeline/good/evidence/` — 총괄 보고와 같음 |
| `git check-ignore -v tests/fixtures/evidence/IN-002-run.log` (수정 후) | 예외 규칙 `!tests/fixtures/**/*.log`에 걸림(=무시 안 됨). `app.log`는 여전히 무시 |
| `npx vitest run tests/unit/pipeline-cli.test.ts tests/unit/pipeline-evidence.test.ts` | 34/34 통과 |
| 깨끗한 checkout: `git worktree add --detach <세션 임시 폴더> 6b9ec40` → `npm ci` → `E2E_PORT=4498 npm run test:all` | `npm ci` 취약점 0건. **test:all 통과(exit 0)**: lint 0 problems, astro check 0 errors, Vitest **124/124**(121 + 새 3), 빌드 검사 통과, E2E 픽스처 콘텐츠 검사 오류 0 → E2E **127/127**. 확인 후 임시 worktree 삭제(`git worktree remove`) |

참고: 이 결과는 개발 브랜치 단독 기준이다. 콘텐츠 브랜치와 합친 상태의 재시험은 총괄 몫(콘텐츠 8개 검사는 총괄 시험에서 오류 0이었음).

## 2026-11-25 (2) — STEP 02 검토 결함 수정

입력: 검토 보고서 `docs/reviews/2026-11-25-step02.md`(브랜치 `review/step02`, 커밋 `12d775d`, 읽기만 함), 총괄 지시(H-1 → M-1~M-4 → 작은 낮음 항목, L-10은 메모만).

### (1) 항목별 처리
| 항목 | 처리 | 내용 |
|---|---|---|
| **H-1** 비밀 키 검사 누락 | **고침** | `scripts/lib/secret-scan.mjs` 신설, `verify-build`가 사용. ① `eyJ….eyJ….…` JWT의 payload를 base64url로 풀어 `role === 'service_role'`이면 실패(`anon`은 통과) ② GitHub `\bgh[opsur]_[A-Za-z0-9]{36,}` + `github_pat_` ③ 검사 대상 = 바이너리(이미지·글꼴·wasm 등, NUL 바이트 포함 파일)를 뺀 **모든 파일**(확장자 없는 `_headers`·`_redirects` 포함), gzip 파일은 풀어서 검사 ④ 음성 테스트 고정(`tests/unit/verify-build.test.ts`: 임시 dist에 가짜 `sb_secret_`·인코딩된 service_role JWT·`ghs_`·`gho_`·`ghu_`(확장자 없는 `_headers`)·`ghr_`(gzip)·`github_pat_` → 각각 exit 1, anon JWT만 → exit 0). 가짜 키는 테스트 실행 중에 조립(저장소에 키 모양 문자열 없음) |
| **M-1** 실습 격리 문구 과장 | **고침**(문구 + 완화) | 문구: 실습 화면 '격리 방식과 한계'와 `/privacy/`를 "fetch·XHR·WebSocket·외부 스크립트·이미지는 CSP로 막음 / **실습 영역 자체의 페이지 이동과 WebRTC는 막지 못함**"으로 정정. 완화(보장 아님으로 표시): 프렐류드가 WebRTC 생성자 6개를 지움(하위 iframe 등으로 우회 가능), 실습 문서가 떠날 때(`pagehide`) 부모에 알려 미리보기를 지우고 상태 '페이지 이동 감지'·콘솔 경고("이동 요청은 이미 전송되었을 수 있음") 표시. 격리 샘플에 WebRTC 확인 추가, E2E에 페이지 이동 감지 시험 추가 |
| **M-2** 수화 전 입력 유실 | **고침** | `src/lib/preHydration.ts`: 마운트 직후 DOM 값을 상태로 옮김. 질문 도우미는 제출 시 입력창 실제 값(FormData)을 읽고, 버튼은 '찾는 중'일 때만 비활성(빈 질문은 안내), 수화 전 제출(`?q=`)도 바로 답함. 같은 패턴인 가이드 검색창·프롬프트 생성기·실습 편집기·실습 샘플 선택에도 적용, 생성기 제출 버튼은 수화 전 비활성. E2E: 섬 스크립트를 1.5초 늦춰 수화 전에 조작하는 결정적 재현 시험 3개 + `?q=` 시험 |
| **M-3** 승인 전 콘텐츠가 사이트맵에 | **고침**(권고 1+2) | 정책: 가이드 밖 사이트 콘텐츠(프롬프트·생성기 템플릿, 로드맵, 비교표)는 편집 상태가 `published`가 아니면 **페이지는 초안 라벨을 단 채 보여 주되 `noindex` + 사이트맵 제외**. 상태는 `src/data/siteContent.ts`(비교표에 `COMPARE_STATUS = draft` 추가). 사이트맵은 빌드된 HTML의 noindex를 보고 자동 제외(`astro.config.mjs`), `verify-build`는 "noindex 페이지가 사이트맵에 있으면 실패"를 검사. 결과: 사이트맵 24 → 16개(8개 제외), noindex 11페이지 |
| **M-4** 사이트맵 주소 localhost | **고침**(정책 결정) | 정책: 도메인이 정해지기 전에는 **가짜 도메인을 넣지 않는다.** `SITE_URL` 환경 변수만 배포 주소로 쓴다. ① `npm run build`(로컬 확인·test:all) = SITE_URL 없으면 `http://localhost:4321`, `verify-build --allow-local-site`가 "로컬 확인용 빌드 — 배포하지 않는다" 알림 ② **`npm run build:deploy`** = 시작 전에 `SITE_URL`이 https 실제 주소인지 확인(없음·http·localhost·경로 포함이면 exit 1), 빌드 후 사이트맵 주소가 https·비로컬·SITE_URL과 같은지 다시 확인. 배포 설정(Cloudflare)은 `build:deploy`를 써야 한다 |
| L-1 반복문 보호 우회 집계 | **일부**(문구만) | 한계 목록에 "정규식 리터럴 뒤 코드·인라인 이벤트 속성·문자열 setTimeout"과 "탭이 잠시 멈출 수 있음"을 추가. 토크나이저 수준 수정은 **보류**(범위가 커서 별도 작업, 4초 감시가 최종 방어) |
| L-2 손상 저장값으로 화면 중단 | **고침** | `readPrompts`가 필드를 검사·보정, `/me/`는 날짜가 없으면 '날짜 모름', 관리자 데모는 알 수 없는 상태면 예시 상태로 되돌림. E2E 회귀 시험 |
| L-3 비공개 노출 검사 범위 | **고침** | 요약·(계획과 다른) 제목에 더해 비공개 문서 본문의 고유 평문 줄(최대 3줄)을 검사하고, 압축 푼 Pagefind 조각 텍스트도 검사 대상에 포함 |
| L-4 canonical·OG·robots.txt | 보류 | 배포 도메인(SITE_URL)이 정해진 뒤 함께 넣는 것이 맞음. 지금 넣으면 localhost 주소가 박힘 |
| L-5 보안 헤더(`_headers`) | 보류 | 배포 설정 파일이라 Cloudflare 연결 승인 후. 다만 `_headers`가 생기면 비밀 키 검사 대상에 들어감(H-1) |
| L-6 E2E 서버 재사용 | **고침** | `reuseExistingServer: false`(다른 작업 폴더 서버를 조용히 재사용하지 않음, 포트가 쓰이면 실패로 알림). 병렬 실행은 폴더마다 `E2E_PORT` |
| L-7 테스트 서버 경로 검사 | **고침** | 접두어 비교 → 상대 경로 판정(형제 폴더 차단), 잘못된 `%` 인코딩은 400(프로세스 종료 안 함) |
| L-8 즐겨찾기 저장 실패 | **고침** | 저장 성공일 때만 눌림 상태 변경 |
| L-9 접근성 소소한 항목 | **고침** | '표시 설정'이 Esc(포커스는 열기 버튼으로)·바깥 클릭으로 닫힘(E2E 시험). 관리자 상단 고정 안내 `role="alert"` → `role="note"`(이름 '데모 안내') |
| L-10 STATUS 기록 불일치 | 메모만(총괄 소관) | `docs/STATUS.md:12` "커밋 전"은 실제로 `045b665`에 커밋됨. `:62` "112/112 연속 3회"는 검토 재실행에서 재현 안 됨(M-2 원인) → 수정 후 다시 잰 결과는 아래 (3). 총괄이 STATUS 통합 때 고쳐 주세요 |
| 검토 §2 경고 `DEP0190` | **고침** | E2E 서버가 `npx`+`shell:true` 대신 `node node_modules/astro/bin/astro.mjs`로 실행 |

### (2) 변경 파일
`scripts/lib/secret-scan.mjs`(신규), `scripts/lib/site-url.mjs`(신규), `scripts/check-site-url.mjs`(신규), `scripts/verify-build.mjs`, `scripts/e2e-server.mjs`, `scripts/lib/static-server.mjs`, `scripts/lib/pagefind-fragments.mjs`(조각 본문 반환), `astro.config.mjs`, `package.json`(`build`에 `--allow-local-site`, `build:deploy` 추가), `playwright.config.ts`, `src/data/siteContent.ts`(신규), `src/data/compare.ts`, `src/data/playgroundSamples.ts`, `src/lib/preHydration.ts`(신규), `src/lib/sandboxDoc.ts`, `src/lib/storage.ts`, `src/components/{Playground,AskAssistant,GuideExplorer,PromptBuilder,AdminDemo,MyArea,FavoriteButton}.tsx`, `src/scripts/site.ts`, `src/pages/{privacy,admin,compare}.astro`, `src/pages/prompts/{index,builder}.astro`, `src/pages/roadmap/{index,[level]}.astro`, `tests/unit/verify-build.test.ts`(신규), `tests/e2e/journeys.spec.ts`.
스키마(`src/content.config.ts`)는 이번에 바꾸지 않았다.

### (3) 실제 실행한 테스트와 결과
| 명령 | 결과 |
|---|---|
| `npx vitest run tests/unit/verify-build.test.ts tests/unit/sandboxDoc.test.ts` | 22/22 통과 |
| `npx eslint .` / `npx astro check` | 0 problems / 처음 1 error(`astro.config.mjs` 필터 인자 암시적 any) → JSDoc 타입 추가 후 0 errors·0 warnings·2 hints(기존) |
| `npx vitest run` | 11파일 **121/121** 통과(기존 103 + 새 18) |
| `npm run build` (SITE_URL 없음) | 통과. 사이트맵 16개(이전 24개), noindex 11페이지, 비밀 키 검사 61개 파일(바이너리 1개 제외), "로컬 확인용 빌드 — 배포하지 않는다" 알림 |
| 검토 H-1 재현: 위 dist 사본의 `_astro/Excerpt.*.js` 끝에 가짜 service_role JWT 추가 후 `verify-build` | **exit 1** ("Supabase service_role JWT(인코딩된 키) 의심") — 수정 전에는 exit 0이었음(검토 보고서) |
| `SITE_URL= npm run build:deploy` | **exit 1** ("배포 빌드 중단: SITE_URL 환경 변수가 없습니다") — 빌드 시작 전 |
| `SITE_URL=https://deploy-test.invalid OUT_DIR=reports/deploy-test npm run build:deploy` (시험 전용 예약 도메인, 산출물은 확인 후 삭제) | 통과, 사이트맵 주소가 모두 `https://deploy-test.invalid/…` |
| `npx playwright test -g "검토\|J8\|J9\|관리자\|사이트맵"` 1차 | 13/14 — 새 페이지 이동 시험 실패: 떠나는 문서의 메시지는 `event.source`가 iframe 창이 아니어서 버려짐(디버그 스크립트로 확인) → 'leave'는 실행 번호만으로 받도록 수정 |
| 같은 명령 2차 | **14/14 통과** |
| `npm run test:all` (1차 세트) | **통과(exit 0)**: lint 0, astro check 0 errors, Vitest 121/121, 빌드 통과, E2E 125/125 |
| 이어서 `npx playwright test` 3회 연속 (1차 세트) | **1회차 124/125 실패 1**, 2회차 125/125, **3회차 124/125 실패 1** — 둘 다 M-2와 같은 원인(수화 전 조작): ① J7 프롬프트 생성기 — 수화 전에 '프롬프트 만들기'를 눌러 브라우저 기본 제출(새로고침)이 일어나 오류 요약이 안 뜸 ② J9 격리 샘플 — 수화 전에 고른 샘플이 무시되고 첫 샘플이 실행됨 |
| 수정 | 생성기: 수화될 때까지 '프롬프트 만들기' 비활성(입력은 수화 후 상태로 옮김). 실습: 수화 전에 고른 샘플을 읽어 그 샘플을 실행. 섬 스크립트를 늦춰 두 상황을 결정적으로 만드는 E2E 2개 추가. 관리자 데모 상태 검사 `in` → `Object.hasOwn`(상속 속성 이름 차단) |
| `npx playwright test -g "수화 전\|J7\|J9\|검토"` | 13/13 통과 |
| `npm run test:all` (2차 세트, **최종 코드 = 커밋 `cf7056b`**) | **통과(exit 0)**: lint 0 problems, astro check 0 errors·0 warnings·2 hints(기존), Vitest 11파일 **121/121**, 빌드 통과(로컬 확인용 알림), E2E **127/127** |
| 이어서 `npx playwright test` **3회 연속** (2차 세트) | **127/127 · 127/127 · 127/127** (각 1.3~1.4분), 실패 0 |

E2E 127개 = 기존 119 + 새 8개(M-3 사이트맵·noindex 1, M-2 질문 도우미 수화 전 입력 1·`?q=` 1, 실습 샘플 수화 전 선택 1, 생성기 수화 전 1, M-1 페이지 이동 1, L-2 1, L-9 1). 실행 로그는 세션 임시 폴더에만 있고 저장소에는 남기지 않았다.

### (4) 미확인·리스크
- WebRTC 생성자 제거는 우회 가능(하위 iframe의 생성자 등). 페이지 이동은 감지·초기화만 하고 **이동 요청 자체는 막지 못함** — 화면 문구에 그대로 밝혔다. 완전한 차단은 별도 오리진(실습 전용 도메인) 분리가 필요하고 배포 도메인 결정 후 검토할 일.
- M-2 수정은 Chromium(Playwright 번들)에서만 확인. 검토 보고서의 Edge 158 결정적 재현은 다시 돌리지 않았고, 같은 방식(섬 스크립트 지연)을 E2E에 넣었다. 새 결정적 E2E가 '수정 전 코드에서 실패하는지'는 따로 돌려 보지 않았다(수정 전 간헐 실패 2건은 위 로그로 확인).
- 수화 전 조작 대응은 텍스트 입력·샘플 선택·생성기 제출까지다. 가이드 목록의 필터 체크박스·라디오를 수화 전에 바꾸면 여전히 무시될 수 있다(E2E에서는 아직 실패 없음).
- noindex·사이트맵 제외는 검색 엔진 비노출일 뿐 페이지는 열린다(초안 라벨 표시). 이 정책 자체(공개는 하되 색인 제외)는 총괄·사용자 확인 대상.
- `/updates/`(도구 변경 기록)는 이번 범위(M-3 지적 8개)에 넣지 않았다. 상태 값이 없어 그대로 사이트맵에 있다.

### (5) 총괄에게 (STATUS 통합 때)
- M-3·M-4 정책 결정을 `docs/STATUS.md`에 기록해 주세요(위 표의 '정책' 문장). 배포 설정은 `npm run build:deploy` + `SITE_URL`.
- L-10 메모 참고.

---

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
