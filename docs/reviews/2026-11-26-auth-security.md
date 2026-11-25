# 로그인·사용자 데이터·권한 독립 보안 검토 (ADR-003 단계 1, 배포 전 게이트)

- 검토일: 2026-11-26 · 검토 담당 · 브랜치 `review/step02`(통합 `feature/step02-prototype`을 빨리 감기로 받은 뒤, `88598bd` 포함)
- 범위: `git diff 3deb6fc..88598bd` + `d6d15a5`(단계 1a) — `src/server/*`(`api`·`http`·`session`·`passkey`·`data`·`route`), `src/lib/syncData.ts`·`account.ts`·`accountAuth.ts`, `src/components/AccountPanel.tsx`, `migrations/0001_init.sql`, `wrangler.jsonc`, `src/pages/privacy.astro`, `playwright.worker.config.ts`, `tests/e2e-worker/*`
- 읽은 문서: `docs/ADR-003-cloudflare-full-stack.md`, `docs/SECURITY_DATA_MODEL.md`, `docs/DEPLOY_CLOUDFLARE.md`, `docs/COST_FREE_TIER.md`, `prompts/CROSS_REVIEW.md`, `docs/status/dev.md`
- 원칙: 코드는 고치지 않았다. 우회 시도는 저장소 밖 임시 시험 파일로, 저장소의 Worker E2E 서버(`scripts/e2e-worker-server.mjs`, 로컬 workerd + 로컬 D1, 포트 4479)에 직접 요청해 했다. Cloudflare 계정·실제 D1은 쓰지 않았다.
- 검증 상태: **재현함**(로컬 Worker에서 실제 요청) / **문서 확인**(공식 문서 대조) / **코드 읽기로만 확인** / **추정**

## 0. 배포 가능 여부 권고

**조건부 — 공개 배포는 H-1 해결 뒤를 권고한다.** (권고일 뿐, 결정은 사용자)

- 계정 간 데이터 접근, 관리자 권한 상승, CSRF, 세션 위조, 저장된 데이터의 XSS, SQL 주입은 직접 시도해서 **모두 막혔다**(§3). 개인정보 유출 경로는 찾지 못했다.
- 그러나 ADR-003 §5가 배포 조건으로 계획한 **남용 방지 장치(Turnstile·요청 제한·사용자당 상한)가 아직 없다**. 지금 상태로 주소가 알려지면, 결제는 생기지 않지만 봇 몇십 개로 무료 D1(500 MB)을 가득 채워 **수동 정리 전까지 가입·로그인·동기화가 멈출 수 있다**(H-1). 사용자 방향 ②(지속적으로 사용 가능)와 맞지 않는다.
- 대안: H-1을 고치기 전에 꼭 올려야 한다면, 주소를 공유하지 않는 소수 대상 시험 배포로 한정하고 위험을 수용한다는 기록을 남긴다. 이 경우에도 M-1(버전 URL 끄기·rpID 고정)은 배포 설정이므로 함께 적용하기를 권한다.

| 등급 | 건수 | 항목 |
|---|---|---|
| 치명 | 0 | — |
| 높음 | 1 | H-1 남용 방지 장치 없음: 익명 요청·자동 가입 무제한, 계정 하나로 일일 쓰기 한도 소진, 봇 약 80개로 DB 용량 소진 |
| 중간 | 3 | M-1 rpID·origin을 요청 주소에서 정함 + 버전 URL이 기본으로 켜져 옛 코드가 운영 D1을 씀 · M-2 계정당 최대 6 MB 동기화 데이터를 페이지마다 읽고 직렬화(무료 CPU 10 ms 초과 위험) · M-3 개인정보 안내·보안 문서와 실제 저장(감사 기록·가입 중단 시 이름)이 다름, 보관 기간 미정 |
| 낮음 | 5 | L-1 챌린지 '읽고 지우기'가 원자적이지 않음 · L-2 `items` 없는 PUT이 그 종류를 통째로 지움 · L-3 세션 관리(만료 행 정리·모든 기기 로그아웃·`__Host-` 접두어) · L-4 본문 길이 확인 전 전체 읽기 · L-5 `userVerification: 'preferred'` |

## 1. 재실행한 시험

| 명령 | 결과 |
|---|---|
| `git merge --ff-only feature/step02-prototype` | 빨리 감기 성공 |
| `npm install` | 취약점 0 |
| `E2E_PORT=4468 E2E_WORKER_PORT=4469 npm run test:all` (4분 38초, 종료 코드 0) | `eslint` 문제 0 · `astro check` 0 errors · `vitest` 16개 파일 **172/172** · `check:render` 8개 렌더 · `build` 35페이지·Pagefind 8페이지·검사 통과 · `e2e` **140/140** · `e2e:worker` **10/10**(계정 흐름 2 + 권한 시험 8) |
| 우회 시도(임시 시험 6개, 로컬 Worker) | 아래 §3 — 모두 실행 완료 |

## 2. 결함

### 높음

#### H-1 남용 방지 장치가 없어, 결제 없이도 서버 기능을 오래 멈추게 할 수 있다 — 재현함 + 문서 확인
- 위치: `src/server/passkey.ts:14-28`(`registerOptions`), `:57-60`(`loginOptions`), `src/server/session.ts:52-61`(`saveChallenge`가 요청마다 쓰기), `src/server/data.ts:28-54`·`:71-81`(`putKind`), `src/lib/syncData.ts:4`(`LIMITS`: 프롬프트 100개 × 20,000자)
- 계획과의 차이: ADR-003 §5·§7과 `docs/DEPLOY_CLOUDFLARE.md` 점검 목록이 "봇 가입 방지에 Turnstile, 사용자·IP별 요청 제한, 사용자당 상한"을 대책으로 적었지만 구현되지 않았다(`DEPLOY_CLOUDFLARE.md`에도 "남은 것: 요청 제한(Turnstile 등)").
- 재현(로컬 Worker):
  1. 로그인 없이 `POST /api/auth/register/options`·`/login/options` 200건을 동시에 보냄 → **200건 모두 200**(3.3초), `auth_challenges` 행 201개. 브라우저가 아닌 도구도 `Origin` 헤더만 넣으면 된다(`Origin`을 빼면 403).
  2. 가입은 소프트웨어 인증기로 자동화된다(이 저장소의 Worker E2E가 CDP 가상 인증기로 하는 것과 같은 방식). 가입마다 사용자·패스키·세션·감사 기록이 쓰인다.
  3. 계정 하나로 `PUT /api/sync/prompts`를 서로 다른 100개 목록으로 번갈아 6번 → 모두 200(194 ms). 요청마다 삭제 100 + 추가 100 = **약 200행 쓰기**. D1 무료 일 쓰기 10만 행(ADR-003 §2·`COST_FREE_TIER.md`)은 계정 하나의 요청 약 500번으로 소진된다.
  4. 한 계정에 한글 20,000자 프롬프트 100개 저장 → 200, D1에 **6,000,000바이트**. D1 무료 DB 최대 500 MB(공식 한도 문서 확인)이므로 **봇 계정 약 80개로 DB가 가득 차고**, 그 뒤에는 가입(사용자 행)·로그인(세션 행)까지 쓰기가 모두 실패한다. 일일 한도와 달리 자정에 풀리지 않는다.
- 영향: 개인정보 유출이나 과금은 없다(결제 수단 미등록이면 한도 초과는 오류). 하지만 로그인·동기화가 하루 또는 수동 정리 때까지 멈춘다. 정적 페이지는 영향 없음.
- 수정 권고(배포 전 최소):
  1. **계정당 저장 상한을 크게 낮춘다**: 프롬프트 본문 합계(예: 계정당 200 KB) 또는 개수·글자 수(예: 50개 × 4,000자). 서버에서 합계를 검사해 넘으면 413.
  2. **쓰기 예산**: 계정·IP별 하루 쓰기 행 수 상한(예: 계정당 2,000행/일)을 D1의 일별 집계 표나 Workers Rate Limiting 바인딩으로 강제. 무료 플랜의 WAF 속도 제한 규칙 1개(경로 기반, IP별, 10초 단위 — 공식 문서 확인)를 `/api/auth/*`에 거는 것도 방법이다.
  3. **가입에 Turnstile**(무료, ADR-003 계획 그대로) — `register/options`에서 토큰을 서버가 검증.
  4. 챌린지는 만료 행을 매 요청이 아니라 정기 작업(Cron Trigger)으로 정리하고, 익명 요청 한 번이 1행 이상 쓰지 않게 한다.
  5. D1 사용량 일별 기록과 80% 경보(ADR-003 §6 운영 장치)를 배포와 함께.
- 수정 확인: 위 재현 1·3·4가 상한에 걸려 429/413을 받고, 상한 안의 정상 사용은 그대로 되는지 Worker E2E에 시험을 추가.

### 중간

#### M-1 rpID·origin을 요청 주소에서 정하는데, workers.dev 버전 URL이 기본으로 켜져 있고 운영 D1을 쓴다 — 문서 확인 + 코드 읽기
- 위치: `src/server/passkey.ts:9-12`(`rp()` = `new URL(request.url).hostname`/`origin`), `wrangler.jsonc`(`workers_dev`·`preview_urls` 지정 없음)
- 근거: Cloudflare 문서(Version URLs) — "`workers_dev`가 켜져 있으면 버전 URL이 기본으로 켜진다", "버전 URL은 그 버전의 기존 설정과 자원을 쓴다 … 운영 자원에 대해 실행한다".
- 영향:
  1. 예전에 올린 모든 Worker 버전이 `<버전>-claude-codex-guide-ko.<계정>.workers.dev` 같은 주소로 계속 열리고, **운영 D1에 그대로 접근**한다. 나중에 보안 결함을 고쳐 배포해도 옛 버전 주소로 고치기 전 코드를 실행할 수 있다.
  2. rpID가 요청 호스트라서, 버전 URL·사용자 도메인·workers.dev 어디서든 패스키를 만들 수 있고, 만든 호스트에만 묶인다. 사용자는 "가입했는데 다른 주소에서 로그인이 안 됨"을 겪는다.
- 수정 권고: `wrangler.jsonc`에 `"preview_urls": false`(사용자 도메인을 붙이면 `"workers_dev": false`도 검토). 서버에서 `RP_ID`·`ORIGIN`을 설정값(`vars`)으로 고정하고, 다른 호스트로 온 `/api/auth/*` 요청은 400으로 거절.
- 수정 확인: 배포 후 버전 URL이 404 또는 접근 불가, 다른 호스트로 보낸 가입 요청이 거절되는지.

#### M-2 계정당 최대 6 MB 동기화 데이터를 페이지마다 통째로 읽고 직렬화한다 — 무료 CPU 10 ms를 넘길 위험(추정)
- 위치: `src/server/data.ts:8-25`(`loadSync`가 프롬프트 본문까지 모두 읽음), `:56-58`(`GET /api/sync`), `:71-81`(PUT도 매번 전체를 읽음), `docs/COST_FREE_TIER.md`("로그인 사용자 = 페이지당 2회(`/api/me`·`/api/sync`)")
- 측정(Node 26, 같은 V8): 상한 끝의 본문(프롬프트 100개 × 한글 20,000자, JSON 2,009,001자·6,009,001바이트) — `JSON.parse` 평균 **15.9 ms**, 파싱+직렬화 **42.8 ms**. Workers 무료 CPU 한도는 요청당 10 ms(공식 문서 확인). 실제 workerd의 CPU 시간은 재지 못했다(로컬 `wrangler dev`는 CPU 한도를 재지 않음 — ADR-003 §7에도 '미측정').
- 영향: 프롬프트를 많이 저장한 사용자는 페이지를 열 때마다 `/api/sync`가 CPU 한도 초과(1102)로 실패할 수 있고, 매번 수 MB를 내려받는다. D1 읽기도 페이지당 최대 약 1,100행.
- 수정 권고: H-1의 저장 상한 축소와 함께, 페이지마다 부르는 동기화는 즐겨찾기·진도·프롬프트 목록(제목·ID·수정 시각)만 돌려주고 본문은 내 공간에서만 받는다. 변경 여부는 버전 값(예: 사용자별 `updated_at`)으로 확인해 바뀐 경우에만 전체를 받는다. 배포 후 Workers Logs의 CPU 시간으로 실제 값을 기록.

#### M-3 개인정보 안내·보안 문서가 실제 저장과 다르고, 감사 기록 보관 기간이 없다 — 재현함 + 코드 읽기
- 위치: `src/pages/privacy.astro`("삭제하면 위 정보가 모두 지워지고 감사 기록에는 계정 ID와 '삭제'만 남습니다", "로그인하지 않으면 아무것도 저장하지 않습니다"), `docs/SECURITY_DATA_MODEL.md`(같은 문장), `src/server/session.ts:52-61`
- 재현: 가입·로그인·삭제한 계정 → 삭제 후 `users`·`credentials`·`sessions`·`favorites`·`progress`·`prompts`·`auth_challenges`는 **모두 0행**(완전 삭제 확인), `audit_log`에는 그 계정 ID의 **3행(`register`·`login`·`delete-account`, 각 시각)**이 남는다. 저장소의 권한 시험 8도 이 3행을 기대값으로 쓴다(`permissions.spec.ts:189-190`) — 문서와 시험이 서로 다르다.
- 추가 차이: 로그인하지 않은 사람이 가입을 시작(`register/options`)했다가 그만두면 입력한 **표시 이름이 `auth_challenges`에 남는다**. 만료 행은 다음 사람이 챌린지를 만들 때만 지워지므로 사용이 뜸하면 오래 남는다.
- 보관 기간: 감사 기록·세션·챌린지의 보관 기간이 안내·문서에 없다(`SECURITY_DATA_MODEL.md` §6과 `QUALITY_RELEASE.md`가 요구하는 "보관 기간과 삭제 정책").
- 수정 권고: 안내를 "삭제 후에도 감사 기록(가입·로그인·삭제 시각과 계정 ID)은 ○일 보관"처럼 실제와 맞추고 기간을 정해 정기 삭제(Cron). 가입 챌린지의 이름은 저장하지 않거나(서명된 쿠키로 전달) 정기 정리. "로그인하지 않으면 아무것도 저장하지 않는다"는 "가입을 시작하면 5분 동안 입력한 이름이 임시로 저장된다"로 정정.

### 낮음

#### L-1 챌린지 '한 번만 쓰기'가 읽기와 지우기 두 번의 요청이라 원자적이지 않다 — 코드 읽기(경합은 재현되지 않음)
- 위치: `src/server/session.ts:66-75`
- 재현 시도: 같은 로그인 응답·챌린지 쿠키를 동시에 3번 → `200, 400, 400`, 순차 2번 → `200, 400`, 가입 응답 재전송 → `200, 400 challenge-expired`, 로그인 챌린지로 가입 확인 → 400. 로컬에서는 막혔다.
- 권고: `DELETE FROM auth_challenges WHERE id = ? RETURNING challenge, purpose, user_id, display_name, expires_at` 한 문장으로 바꿔 경합 여지를 없앤다.

#### L-2 `items`가 없거나 형식이 틀린 PUT이 그 종류의 데이터를 통째로 지운다 — 재현함
- 위치: `src/server/data.ts:71-81`, `src/lib/syncData.ts:28-31`(`cleanFavorites`가 배열이 아니면 `[]`)
- 재현: 즐겨찾기 2개 저장 후 `PUT /api/sync/favorites` 본문 `{}` → 200, 즐겨찾기 `[]`. `{ "items": "AU-001" }`도 200으로 전부 삭제. 프롬프트도 같은 구조라 클라이언트 결함 하나로 저장된 프롬프트가 모두 지워질 수 있다(되돌리기 없음, 다른 계정에는 영향 없음).
- 권고: `items`가 없거나 기대 형식(배열·객체)이 아니면 400. 프롬프트는 한 번에 일정 비율 이상 지우는 요청을 확인 단계로 돌리거나 삭제 표시 후 지연 삭제.

#### L-3 세션 관리 — 코드 읽기 + 재현함
- 만료된 `sessions` 행을 지우는 경로가 없다(로그아웃·계정 삭제 때만 삭제) → 시간이 지나면 행이 쌓인다.
- 로그아웃은 그 기기 세션만 끝낸다(다른 기기 세션은 계속 유효 — 재현: 로그아웃 뒤 다른 기기 토큰으로 `/api/me` 200). "모든 기기에서 로그아웃"이 없어 기기를 잃어버렸을 때 대처 수단이 계정 삭제뿐이다.
- 쿠키 이름 `sid`에 `__Host-` 접두어가 없다. 같은 계정의 다른 workers.dev 하위 주소(버전 URL 등)가 상위 도메인 쿠키를 심는 경우를 막으려면 `__Host-sid`(Secure·Path=/·Domain 없음)가 안전하다.
- 권고: 정기 작업으로 만료 세션 삭제, 내 공간에 "모든 기기에서 로그아웃"(사용자 세션 전체 삭제), 쿠키 이름 `__Host-sid`.

#### L-4 `Content-Length`가 없으면 본문 전체를 읽은 뒤에야 크기를 확인한다 — 코드 읽기
- 위치: `src/server/http.ts:43-54`(`request.text()` 후 길이 검사)
- 영향: 청크 전송으로 큰 본문을 보내면 거절 전에 메모리(128 MB)·CPU를 쓴다. 로그인 없이도 `/api/auth/*`로 가능. `Content-Length`가 있으면 10 MB에서 바로 거절(재현: 260만 자 본문 → 413).
- 권고: `request.body` 스트림을 읽으며 누적 크기가 상한을 넘는 즉시 중단. 로그인 전 경로(`/api/auth/*`)는 상한을 수 KB로 따로 낮춘다.

#### L-5 `userVerification: 'preferred'` — 코드 읽기
- 위치: `src/server/passkey.ts:25`, `:58`
- 영향: 사용자 확인(지문·PIN)이 없는 보안 키로도 로그인된다. 이 사이트 데이터의 민감도는 낮지만, 관리자 계정은 사용자 확인을 요구하는 편이 맞다.
- 권고: 최소한 관리자 로그인에서 `required`, 가능하면 전체 `required`(대부분의 패스키는 사용자 확인을 한다).

## 3. 확인했고 막혀 있던 것 (재현함)

| 점검 | 시도 | 결과 |
|---|---|---|
| 챌린지 1회 사용·만료·목적 | 가입·로그인 응답 재전송(순차·동시), 로그인 챌린지로 가입 확인 | 첫 요청만 200, 나머지 400. 챌린지 5분 만료·`SameSite=Strict`·`Path=/api/auth` 쿠키 |
| origin·rpID | 코드 읽기 | SimpleWebAuthn에 `expectedOrigin`·`expectedRPID`를 넘김(값의 출처는 M-1) |
| 카운터 | 코드 읽기 | 검증 성공 시 `newCounter` 저장, 라이브러리가 역행 검사 |
| 세션 토큰 | 권한 시험 7 + 코드 | 32바이트 난수, DB에는 SHA-256만, 해시값을 쿠키로 보내면 401, 만료 401, 쿠키 `HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=30일` |
| CSRF·다른 출처 | 권한 시험 6 + 출처 없는 익명 요청 | 다른 출처·출처 없음 403, JSON 아닌 본문 415, 상태를 바꾸는 GET 없음 |
| 계정 간 접근 | 권한 시험 2·3 + 직접 시도 | 본문·주소의 `user_id`·`userId`·`id`를 넣어도 세션 사용자만 바뀜. 모든 개인 쿼리가 `user.id`로 범위 제한(`data.ts` 전부 확인) |
| 관리자 권한 | 권한 시험 4·5·8 | 역할은 DB `users.role`에서만, 가입은 항상 `user`, 쿠키·헤더·본문·저장소의 역할 값 무시, 감사 로그 수정 경로 없음 |
| SQL 주입 | 프롬프트 ID `a'; DROP TABLE users; --` | 형식 검사로 버려짐, 모든 쿼리가 바인딩 매개변수, 표 그대로 |
| 저장된 데이터 XSS | 표시 이름·프롬프트 제목·본문에 `<img src=x onerror=…>` | 내 공간에 글자로 표시, 이미지 요소 0개, 스크립트 실행 없음 |
| 입력 크기 | 260만 자 본문 / 프롬프트 150개 / 2만 자 넘는 본문 | 413 / 100개만 저장 / 2만 자로 자름 |
| 오류 응답 | 잘못된 본문·알 수 없는 경로·내부 오류 | `{"error":"코드"}`만, 내부 예외 내용 없음(서버 로그에만) |
| 계정 삭제 완전성 | 데이터 저장·두 기기 로그인 후 삭제 | 사용자·패스키·세션·즐겨찾기·진도·프롬프트·챌린지 모두 0행(감사 기록은 M-3) |
| 내보내기 | `GET /api/me/export` | 계정(ID·이름·역할·패스키 수)과 즐겨찾기·진도·프롬프트, `Content-Disposition: attachment`, 다른 계정 데이터 없음 |
| API 응답 헤더 | `/api/health` | `content-security-policy: default-src 'none'; frame-ancestors 'none'`, `nosniff`, `no-store`, `referrer-policy`, `x-robots-tag: noindex` |
| Worker 빌드의 정적 페이지 헤더 | `/me/` | `_headers` 적용됨: CSP·HSTS·`x-frame-options: DENY`·`nosniff`·`noindex`(`dist-worker-e2e/client/_headers` 존재) |
| `wrangler.jsonc` | 파일 읽기 | 비밀 값·계정 ID 없음, `database_id`는 자리값(배포 때 교체), 결제 유발 바인딩 없음 |
| 정적 배포에서 정직한 표시 | E2E `journeys.spec.ts:310` + 코드 | 서버가 없으면 '로그인 (준비 중)' 비활성, "이 배포에는 서버 기능이 없어…" 안내 |
| D1 배치 쿼리 수 | Cloudflare D1 한도 문서 | 무료 '호출당 쿼리 50개'에서 `batch()`는 1개로 셈 → 동기화 배치(최대 수백 문장)가 한도에 걸리지 않음 |

권한 시험 8종은 의도한 시나리오(비로그인·교차 계정·역할 조작·출처·위조 세션·로그아웃 후 재사용)를 실제 요청으로 잘 덮는다. 빠진 시나리오: 챌린지 재전송·동시 사용(L-1), 남용·상한(H-1), `items` 없는 PUT(L-2), 다른 호스트로 온 가입 요청(M-1). 이 넷을 Worker E2E에 추가하기를 권한다.

## 4. 한계

- 실제 Cloudflare(workerd 운영 환경)의 CPU 시간·D1 동작은 재지 못했다(로컬 `wrangler dev`). M-2는 Node 측정에 근거한 추정이다.
- 실제 기기의 패스키(Windows Hello·휴대폰)로는 시험하지 않았다. 모든 패스키 시험은 Chromium 가상 인증기다.
- 봇 대량 가입·DB 용량 소진은 계산으로 보였고, 실제로 500 MB를 채우지는 않았다(계정 하나에 6 MB 저장은 재현).
