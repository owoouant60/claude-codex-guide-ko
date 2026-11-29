# 데이터 모델·권한·위협 모델·개인정보 (ADR-003: Cloudflare Workers + D1)

- 상태: **단계 1 로컬 구현·자동 시험 완료(배포 전).** 스키마는 `migrations/0001_init.sql` + `0002_abuse_limits.sql`, 서버는 `src/server/`, 시험은 `tests/e2e-worker/`(`npm run e2e:worker`).
- 2026-11-26 배포 전 보안 검토(`docs/reviews/2026-11-26-auth-security.md`, 높음 1·중간 3·낮음 5)와 재확인(R-1~R-4) 반영. 항목별 처리는 `docs/status/dev.md` (6)·(7).
- 이전 초안(Supabase Postgres + RLS, STEP 01)은 ADR-003으로 **대체**되었다. 그 SQL은 실행한 적이 없고 git 기록에만 남긴다(`docs/ADR-002` 상단 표시 참고).
- 근거: ADR-003 §4·§7(로컬 POC 17/17), Cloudflare D1·Workers 공식 문서(`docs/ADR-003` 확인일 표, Cron·버전 URL은 §2-2)

## 1. 공개 경계
| 영역 | 데이터 | 저장 위치 | 접근 |
|---|---|---|---|
| 공개 | `published` 가이드, 검색 인덱스, 사이트맵, 업데이트 이력 | 정적 자산(Workers static assets) | 누구나 |
| 개인 | 표시 이름, 패스키 공개키, 즐겨찾기, 학습 진도, 내 프롬프트, 계정별 오늘 쓰기 횟수 | D1(`users`·`credentials`·`favorites`·`progress`·`prompts`) | 본인 세션만 (`/api/me`·`/api/sync`) |
| 관리 | 감사 기록, **공개 승인 기록**(글·결정·내용 판 해시·결정한 관리자·사유), **가이드 목록과 공개 전 글의 검토용 원문** | D1 `audit_log`·`publications`·`guide_manifest` | DB에서 관리자로 지정된 계정만 (`/api/admin/*`, 서버가 세션 → `users.role` 확인). 결정은 추가만, 고치거나 지우는 API 없음 |
| 운영 | 일별 사용량(가입 수·쓰기 행 수 합계), **IP의 하루 가명별 가입 수**, 챌린지 서명 키(Secret이 없을 때만), 사용한 챌린지 해시 | D1 `usage_daily`·`app_config`·`used_challenges` | 서버만 |
| 비밀 | 세션 토큰 원문 | 브라우저 쿠키(`HttpOnly`)에만. DB에는 SHA-256 해시 | 서버만 |
| 백업 | 운영 D1 전체(위 개인·관리·운영 데이터 모두) | 운영자 PC, 저장소 밖 `사용자 폴더\claude-codex-guide-backups`(`npm run backup`) | 운영자만. 나누지 않음(`docs/RUNBOOK.md` §6) |

- **로그인 전·정적 배포:** 즐겨찾기·학습 진도·내 프롬프트·화면 설정은 이 브라우저(`localStorage`)에만 저장한다. 정적 배포(대시보드 업로드)에는 서버가 없어 화면이 `/api/health` 실패로 알아채고 '로그인 (준비 중)'을 비활성으로 둔다.
- **가입을 시작했다가 그만두면 DB에 아무것도 남지 않는다.** 챌린지·새 사용자 ID·입력한 이름은 5분짜리 서명 쿠키(`__Secure-chal`)에만 담긴다.
- **로그인 시 합치기:** 처음 로그인할 때 한 번 이 브라우저의 기록과 계정 기록을 합친다(합집합, 같은 프롬프트 ID는 서버 것 유지). 계정 상한을 넘으면 합치지 않고 안내한다. 그 뒤로는 서버가 기준이고, 페이지를 열 때 서버 판(`sync_rev`)이 바뀌었을 때만 전체를 받는다.
- 화면 설정(테마·밀도)은 서버로 보내지 않는다. **IP 주소 원문은 저장하지 않는다.** 가입 확인 때만 `CF-Connecting-IP`로 하루 가명(HMAC(서명 키, 날짜|IP 묶음) 앞 22자)을 만들어 그날 가입 수를 센다(재확인 R-2, 7일 보관). 묶음: IPv4는 주소 그대로, **IPv6는 앞 64비트(/64)**, IPv4 대응 IPv6는 IPv4(재확인 2 R-2a, `src/server/ip.ts`). 날짜가 바뀌면 같은 IP도 다른 값이 되고, 키 없이는 되돌릴 수 없다.

## 2. 권한 판단 원칙
- D1에는 행 수준 보안(RLS)이 없다. 그래서 **모든 개인 쿼리는 세션에서 얻은 `user_id`로만 범위를 정한다.** 요청 본문·주소의 사용자 ID는 어디서도 읽지 않는다(`src/server/data.ts`).
- 역할은 항상 DB의 `users.role`에서 읽는다. 가입은 언제나 `role = 'user'`로 만든다. 브라우저가 보낸 역할 값(본문·쿠키·헤더·저장소)은 읽지 않는다.
- **관리자 지정은 소유자가 DB에서 직접 한다**(`wrangler d1 execute DB --remote --command "UPDATE users SET role='admin' WHERE id='…'"`, 사용자 승인 후). API로 관리자를 지정하는 경로는 없다.
- **사이트 주소는 설정값(`SITE_ORIGIN`, `wrangler.jsonc` vars)으로 고정**한다(검토 M-1). 패스키 rpID·origin, 같은 출처 검사가 모두 이 값을 쓴다. 다른 호스트(버전 URL·다른 도메인)로 온 요청은 `/api/health` 말고 모두 400 `wrong-host`, 그 주소의 화면은 '로그인할 수 없음'으로 표시. 배포 빌드는 `SITE_URL`과 같은지 검사한다. 버전·미리보기 URL은 `preview_urls: false`로 끈다(옛 버전 코드가 운영 D1을 쓰지 않게).
- 상태를 바꾸는 요청(POST·PUT·PATCH·DELETE)은 **사이트 주소에서 온 Origin + JSON 본문**만 받는다. 다른 사이트의 폼·이미지·`no-cors` 요청으로는 보낼 수 없다(+ 쿠키 `SameSite=Lax`).
- 세션: 32바이트 난수, 쿠키 `__Host-sid`(`HttpOnly; Secure; SameSite=Lax; Path=/`, Domain 없음, 30일). 로그아웃·**모든 기기에서 로그아웃**·계정 삭제 시 DB에서 지운다.
- 챌린지: DB에 저장하지 않고 HMAC 서명 쿠키(`__Secure-chal`, `Path=/api/auth; SameSite=Strict`, 5분). 서명 키는 **Workers Secret `CHALLENGE_KEY`를 우선**(32자 이상), 없을 때만 `app_config`에 한 번 만든 키(재확인 R-4). 교체 때는 옛 키를 `CHALLENGE_KEY_PREVIOUS`로 5분 이상 두면 진행 중인 가입·로그인이 끊기지 않는다(`docs/DEPLOY_CLOUDFLARE.md` §B-7). Secret이 32자 미만이거나 이전 키만 있으면 조용히 D1 키로 바꾸지 않고 가입·로그인을 503으로 멈추며, `/api/health`의 `signingKey`(`secret`·`d1`·`invalid`, 값은 없음)로 출처를 알린다(재확인 2 R-4a). 키를 바꾸면 그날의 IP별 가입 수가 새로 시작된다(R-4b). 비밀 값(`CHALLENGE_KEY`·`TURNSTILE_SECRET`)이 `vars`에 있으면 Worker 빌드가 실패한다. **한 번만 쓰기**는 확인에 성공할 때 챌린지 해시를 `used_challenges` 기본 키로 같은 묶음(트랜잭션)에 넣어 지킨다 — 같은 응답을 동시에·다시 보내면 키 충돌로 묶음 전체 취소(검토 L-1).
- 패스키: SimpleWebAuthn(서버 검증), 발견 가능한 자격 증명(이름 입력 없이 재로그인), **사용자 확인(지문·PIN) 필수**(검토 L-5), 서명 횟수 검사(복제 의심 거부).
- **패스키 이름**(2026-11-29 사용자 요청, `src/lib/passkeyName.ts`): 기기의 패스키 목록에 보이는 `user.name`·`user.displayName` = `<표시 이름> (#계정 ID 앞 4자)`, 64바이트 안(인증기가 그 이상을 자를 수 있어 표시 이름 쪽을 줄임). 날짜 대신 계정 ID 조각 — 같은 날 같은 이름의 여러 계정도 구별되고, 무작위 ID 4자는 사람·기기에 대해 알려 주는 것이 없다(가입 날짜 같은 활동 정보는 클라우드 동기화되는 비밀번호 관리자에 넣지 않음). `user.id`는 계정 ID(개인정보 아님). 사이트 안 표시 이름은 그대로.
- **남은 패스키 정리 신호**(WebAuthn Signal API, `src/lib/accountAuth.ts`, 기능 감지 — 없으면 조용히 넘어감): 서버가 '등록되지 않은 패스키'(`unknown-credential`)라고 확정했을 때와 가입 확인이 거절(400·403·429, `challenge-used` 제외)됐을 때만 그 기기가 방금 쓴 패스키 ID로 `signalUnknownCredential`. 응답이 없거나 5xx·이미 처리됨이면 서버에 저장됐을 수 있어 보내지 않는다. 로그인 성공 뒤에는 본인 계정의 패스키 ID 목록으로 `signalAllAcceptedCredentials`, 구별되는 이름으로 `signalCurrentUserDetails`(지원하는 저장소에서만 예전 이름이 맞춰질 수 있음 — Chrome 문서상 Google 비밀번호 관리자는 이름 변경을 반영하지 않고, Windows Hello는 문서에 없음. 검토 2026-11-29 L-1), 계정 삭제 직후에는 빈 목록으로 `signalAllAcceptedCredentials`.
  - 계정 열거 검토: 신호는 브라우저 안에서 그 기기의 인증기·비밀번호 관리자에게만 가고 사이트로 결과가 돌아오지 않는다(공식 문서). 넘기는 값은 이 기기가 만든·쓴 패스키 ID와, 로그인에 성공한 본인 계정의 사용자 ID·패스키 ID뿐이다. 서버는 로그인 성공 응답에만 본인 계정의 패스키 ID·이름을 더해 주고, 오류 코드는 그대로(`unknown-credential`은 원래도 그 기기가 가진 무작위 ID에 대해서만 답함).
- 본문 상한(바이트, 스트림으로 읽으며 넘는 즉시 중단 — 길이 헤더 없는 청크 전송 포함, 검토 L-4): 로그인 전 경로 16 KB, 동기화 512 KB.
- API 응답은 모두 `cache-control: no-store`, `nosniff`, `x-robots-tag: noindex`, CSP `default-src 'none'`. 내부 오류 내용은 응답에 넣지 않는다.

### 2-1. 남용 방지 상한 (검토 H-1·재확인 R-1~R-3, 새 유료 요소 없음)
**예약 방식(R-1·R-3):** 모든 예산은 '읽고 나서 덮어쓰기'가 아니라 **한 문장 조건부 원자 증가**로 먼저 예약한다(`src/server/limits.ts`). 계정: `UPDATE users SET quota_writes = (오늘이면 기존 값, 아니면 0) + 행 수 … WHERE id = ? AND (같은 식) + 행 수 <= 상한` → 바뀐 행이 0이면 429. 전체·IP: `INSERT … SELECT … WHERE n <= 상한 ON CONFLICT DO UPDATE SET n = n + excluded.n WHERE n + excluded.n <= 상한`. D1(SQLite)은 문장을 하나씩 실행하므로 동시 요청이 와도 예약 합계가 상한을 넘지 않는다. 예약에 성공한 뒤에만 쓰고, 뒤 단계가 실패하면 예약을 돌려준다.

| 장치 | 기본값(설정 이름) | 넘으면 | 근거 |
|---|---|---|---|
| 익명 요청(가입·로그인 옵션) | **DB 쓰기 0행**(서명 쿠키) | — | 봇이 무제한으로 불러도 D1을 쓰지 않음. Workers 요청 한도(일 10만)만 씀 |
| 하루 새 가입(전체) | 30명 (`MAX_SIGNUPS_PER_DAY`) | 429 `signup-limit` | 봇 가입 속도 제한(UTC 0시 초기화) |
| 같은 IP(하루 가명, IPv6는 /64)의 하루 새 가입 | 5명 (`MAX_SIGNUPS_PER_IP_PER_DAY`) | 429 `signup-ip-limit` | 한 출처가 전체 상한을 다 쓰지 못하게(재확인 R-2·R-2a). 학교·회사처럼 IP를 나눠 쓰는 곳은 하루 5명 뒤 막힘 → 값 조정 가능 |
| 전체 가입 인원 | 1,000명 (`MAX_USERS`) | 403 `signup-closed` | 최악 저장량 1,000 × 약 180 KB ≈ 180 MB < D1 무료 500 MB |
| 계정당 저장 | 즐겨찾기 200 · 학습 기록 100 · 내 프롬프트 50개(하나 8,000자, 합계 60,000자) | 413 + 이유 코드 | 가이드 128개·로드맵 19단계·생성기 목표 2,000자 기준. 잘라서 저장하지 않음 |
| 계정별 하루 쓰기 | 500행 (`USER_WRITES_PER_DAY`, 동기화 + 로그인) | 429 `user-write-budget` | 계정 하나로 일 쓰기 한도(10만 행)를 못 씀 |
| 전체 하루 동기화 쓰기 | 40,000행 (`DATA_WRITES_PER_DAY`) | 429 `daily-write-budget` | D1 일 쓰기 10만 행 중. 로그인 쓰기와 따로 셈 |
| 전체 하루 가입·로그인 쓰기 | 20,000행 (`AUTH_WRITES_PER_DAY`) | 429 `daily-write-budget` | 동기화가 막혀도 로그인은 되게 |
| 바뀐 것 없는 저장 | 0행 | — | 차이만 쓰기 |
| 프롬프트 일괄 삭제 | 한 요청에 10개까지 | 409 `bulk-delete-blocked` | 클라이언트 결함으로 전부 지워지는 일 방지(검토 L-2) |
| 형식이 틀린 저장(`items` 없음·문자열 등) | — | 400 `bad-items` | 검토 L-2 |

- 화면은 모든 경우에 "이 브라우저에는 저장되어 있습니다"와 초기화 시각(한국 시간 오전 9시)을 함께 알린다.
- **남은 위험(정직하게, 재확인 R-2):** IP별 상한은 한 출처만 막는다. IP를 여럿 쓰는 봇(6곳 이상)은 **매일 UTC 0시에 하루 가입 상한(30명)을 채워 그날 실제 가입을 막을 수 있고**, 쌓인 봇 계정(계정당 하루 500행)으로 로그인·동기화 전체 예산도 며칠 안에 매일 채울 수 있다. 과금·유출·데이터 손상은 없고 매일 초기화되지만, 주소를 널리 알리기 전에 아래 선택 장치를 켜야 한다. 1,000명 상한에 닿으면 관리자가 DB에서 봇 계정을 지워야 한다.
- 선택(사용자 대시보드 작업): **Turnstile** — 서버 검증·화면 위젯 코드는 준비됨(`src/server/turnstile.ts`, 사이트 키 vars + 비밀 키 Secret을 둘 다 넣으면 가입 옵션에서 토큰을 검증, CSP는 Worker 빌드가 사이트 키를 보고 `challenges.cloudflare.com`을 허용). **WAF 속도 제한 규칙**(무료 플랜 1개, `/api/auth/*` 경로·IP별). 절차 `docs/DEPLOY_CLOUDFLARE.md` §B-6. Workers Rate Limiting 바인딩은 공식 문서에서 무료 플랜 제공 여부를 확인하지 못해 쓰지 않았다(2026-11-26).
- `CF-Connecting-IP`: 공식 문서(2026-11-15 갱신)는 Worker에 오는 요청에서 "클라이언트 IP를 반영"한다고 적지만 클라이언트가 보낸 값을 덮어쓴다고 명시하지는 않는다 → 배포 후 같은 헤더를 직접 보내 가명이 바뀌지 않는지 확인(경로 B §B-3). 로컬 Miniflare는 헤더가 없을 때만 채운다(시험이 기기별 IP를 흉내 내는 방법).

### 2-2. 정기 정리 (Cron Trigger, 하루 1번 UTC 18:17 = 한국 03:17)
`src/server/worker.ts` → `src/server/maintenance.ts`. 무료 플랜 Cron은 계정당 5개, 실행당 CPU 10 ms(공식 한도 문서, 2026-11-25 갱신본). 삭제 대상은 §6 표.

## 3. 스키마 (`migrations/0001_init.sql` + `0002_abuse_limits.sql` + `0003_publications.sql`, D1/SQLite)
| 표 | 열(요약) | 비고 |
|---|---|---|
| `users` | `id`, `display_name`(40자), `role`(`user`·`admin`), `created_at`, `quota_day`·`quota_writes`(오늘 쓴 행 수), `sync_rev`(동기화 판) | 이메일·비밀번호 없음 |
| `credentials` | `id`(자격 증명 ID), `user_id`, `public_key`, `counter`, `transports`, `created_at`, `last_used_at` | 공개키만 저장 |
| `sessions` | `token_hash`(SHA-256), `user_id`, `created_at`, `expires_at` | 토큰 원문 없음 |
| `used_challenges` | `challenge_hash`, `used_at` | 한 번만 쓰기용. 10분 뒤 정리 |
| `app_config` | `key`, `value` | 챌린지 서명 키(Secret `CHALLENGE_KEY`가 없을 때만) |
| `usage_daily` | (`day`, `kind`), `n` | 가입 수·쓰기 행 수 합계, `signup-ip:<하루 가명>`별 가입 수. 7일 보관 |
| `favorites` | (`user_id`, `guide_id`), `created_at` | 상한 200 |
| `progress` | (`user_id`, `step_id`), `done_at` | 상한 100 |
| `prompts` | (`user_id`, `id`), `title`(80자), `tool`, `text`(8,000자), `created_at` | 상한 50개·합계 60,000자. 키에 `user_id`가 있어 다른 계정과 ID가 겹쳐도 섞이지 않음 |
| `audit_log` | `id`, `actor_id`, `action`(`register`·`login`·`logout-all`·`delete-account`·`guide-approve`·`guide-reject`·`guide-revoke`·`guide-approve-bootstrap`), `target`(관리자 결정이면 글 ID), `detail`, `at` | 추가만. 수정·삭제 API 없음. 보관 기간 후 정리 |
| `publications` | `id`, `guide_id`, `action`(`approve`·`reject`·`revoke`), `content_hash`(승인한 내용 판), `actor_id`, `actor_name`(결정 시점 표시 이름), `reason`(반려·취소 필수, 500자), `at` | **승인 결정의 원천.** 추가만, 글의 현재 결정 = 마지막 행. `actor_id`에 외래 키 없음(관리자 계정을 지워도 근거 유지) |
| `guide_manifest` | `guide_id`, `slug`, `title`, `category`, `editorial_status`, `hands_on_test_status`, 확인일·갱신일, `approved_by`·`approved_at`(MDX 복사본), `content_hash`, `body`(공개 전 글만, 60 KB까지), `synced_at` | 저장소 MDX의 복사본. 배포 때(`npm run deploy`) 통째로 바꿔 올림. 정적 산출물·Worker 번들에는 공개 전 글을 넣지 않는다(빌드 검사) |

- `0001`의 `auth_challenges`(이름 포함)는 `0002`에서 지웠다(배포 전이라 옮길 데이터 없음).
- 입력 검사·상한은 `src/lib/syncData.ts` 한곳에서 정하고 서버가 받은 값을 다시 거른다(브라우저 검사는 편의일 뿐).
- 쓰기는 저장된 값과의 **차이만** 기록하고, 데이터가 바뀌면 `sync_rev`를 올린다. 페이지마다 부르는 `GET /api/sync?rev=`는 판이 같으면 내용 없이 `unchanged`(검토 M-2).
- 계정 삭제: 개인 데이터·패스키·세션을 한 번에 지운다(`DELETE /api/me`). 감사 기록은 §6 보관 기간 동안 남는다.
- 관리자 워크플로(ADR-003 §8 단계 3, 2026-11-26): 승인은 **그때 본 내용 판(해시)**에 묶인다. 내용 판 = MDX 원문에서 `editorial_status`·`approved_by`·`approved_at` 세 줄을 뺀 것 + 그 글이 쓰는 저장소 파일의 바이트 — 본문의 로컬 이미지(모식도 포함)·링크 파일·`import` 대상(상대·`public/` 경로), `media`, 실습 증거에 적은 파일, `docs/practice/<글 ID>/`(관리자 보안 검토 M-1, `src/lib/pipeline/publish.ts` `hashedFiles`). git이 추적하는 파일만 넣는다 — 실습 캐시 같은 미추적 파일은 경고만(재확인 R-1), 링크·디렉터리 연결은 따라가지 않음. 검토 이상 글이 가리키는 파일이 없거나 저장소 밖이면 오류. 공개 화면의 승인 표시(`approved_by`·`approved_at`)는 해시 밖이지만 게이트가 승인 기록과 같은지 확인한다(L-3). 목록이 그 사이 바뀌었으면 409 `stale-content`. 공개 반영은 운영자 PC의 `npm run deploy`이고, 그 **게이트가 공개(published·approved) 상태 글마다 같은 내용 판의 유효한 승인 기록을 요구**한다(없거나 취소·반려됐거나 승인 뒤 바뀌면 빌드 중단). 규칙은 `src/lib/publishRules.ts` 한곳(서버·스크립트 공용).

## 4. 시험 (자동, 하나라도 실패하면 출시 차단)
실제 Worker·로컬 D1·가상 인증기(패스키)로 `wrangler dev`에서 돌린다. 공격자처럼 브라우저 밖에서 요청을 직접 만든다. 시험용 상한은 `scripts/lib/e2e-worker.mjs`(계정별 하루 300행 등, 시험이 상한에 실제로 닿게).

### 4-1. 권한 시험 8종 (`tests/e2e-worker/permissions.spec.ts`)
| # | 시험 | 기대 |
|---|---|---|
| 1 | 비로그인으로 개인·관리자 API(읽기·합치기·교체·삭제) | 모두 401 `login-required` |
| 2 | 다른 계정의 데이터 읽기(주소에 `user_id` 끼우기, 내보내기, 추측 경로) | 내 데이터만 / 404 |
| 3 | 다른 계정 데이터 수정·삭제(같은 프롬프트 ID로 덮어쓰기, 본문에 `user_id`, 빈 목록, 계정 삭제에 남의 ID) | 상대 데이터 그대로, 내 것만 바뀜 |
| 4 | 일반 사용자의 관리자 API | 403 `forbidden` |
| 5 | 브라우저 역할 조작(가입 요청 `role:'admin'`, 쿠키·헤더·저장소) | 역할 `user`, 관리자 API 403 |
| 6 | 다른 출처·출처 없음·JSON 아닌 상태 변경(세션 있음), 다른 출처 페이지의 `no-cors` 요청 | 403 `bad-origin` / 415 `json-only`, 데이터 그대로 |
| 7 | 위조 세션(임의 값·긴 값·SQL 문자열·DB의 해시 값), 만료 세션 | 401 |
| 8 | 로그아웃·계정 삭제 후 같은 토큰 재사용 / DB에서만 관리자 지정 → 감사 기록 | 401 / 지정 후 200, `register`·`login`·`delete-account` 기록, 감사 기록 수정 경로 없음 |

### 4-2. 보안 검토 재현 시험 (`tests/e2e-worker/abuse.spec.ts`)
| 검토 항목 | 재현 | 이제 |
|---|---|---|
| H-1 재현 1 | 익명 가입·로그인 옵션 200건 동시 | 모두 처리, **모든 표의 행 수 그대로**(가입 중단 이름도 없음) |
| H-1 가입 | 하루 가입 상한·전체 인원 상한에 닿게 함 | 429 `signup-limit`(화면 안내) / 403 `signup-closed`, 그 아래에서는 정상 가입 |
| H-1 재현 3 | 계정 하나로 100개 목록·다른 목록 번갈아·본문만 바꿔 반복 | 413 / 409 / 계정별 예산에서 429, 마지막 성공 판 유지, 같은 값 PUT은 0행, 다른 계정 정상 |
| H-1 전체 예산 | 전체 하루 동기화 쓰기 예산에 닿게 함 | 429 `daily-write-budget`, 화면 안내·이 브라우저에는 반영, 로그인은 유지 |
| H-1 재현 4 | 한글 2만 자 × 100개(6 MB) / 하나 8,001자 / 51개 / 합계 60,001자 | 받기 전에 413 / 413 이유 코드, 최대치는 저장되고 DB 180,000바이트 |
| H-1 화면 | 로그인 전 기록이 상한 초과 | 합치지 않고 안내, 줄인 뒤 '다시 동기화'로 합쳐짐 |
| M-1 | 다른 호스트로 가입·로그인·개인 요청, 그 주소의 화면 | 400 `wrong-host`, 화면 '로그인할 수 없음', rpID = 설정값 |
| L-1 | 같은 로그인 응답을 동시에 2번 + 다시 1번 | 200·400·400 |
| L-2 | `items` 없음·문자열·배열 아닌 진도·`null` | 400 `bad-items`, 저장값 그대로 |
| L-3 | 두 기기 로그인 → 모든 기기에서 로그아웃 / 정기 정리 | 두 토큰 모두 401 / 만료 세션·오래된 기록 삭제, 최근 기록 유지 |
| L-4 | 길이 헤더 없는 64 KB 청크 전송(끝을 알리지 않음) | 16 KB에서 바로 413 |
| L-5 | 가입·로그인 옵션 | `userVerification: required` |
| R-1 | 계정 하나가 서로 다른 목록을 동시 20건씩 4묶음(검토 재현: 예산 300에 1,040행) | 계정 카운터 ≤ 300, 전체 카운터 증가분 = 계정 카운터 증가분(덮어쓰기 없음), 429 섞임 |
| R-1 로그인 | 계정 예산이 5행 남은 상태에서 로그인 | 429(화면 안내), 세션 생기지 않음, 카운터 그대로 |
| R-3 | 전체 예산 30행 남기고 동시 20건(각 12행) | 성공 ≤ 2, 전체 사용량 ≤ 상한 |
| R-2 | 같은 IP로 가입 4번 / 다른 IP | 4번째 429 `signup-ip-limit`(화면 안내) / 정상, DB에 원문 IP 없음·가명 22자 |
| R-4 | `CHALLENGE_KEY`가 있는 서버의 챌린지 쿠키 | 그 키의 HMAC 서명, `app_config`에 키 없음. 교체(옛 키 허용·삭제 후 거절)는 단위 시험 |
| R-2a | 같은 /64 안의 IPv6 주소 4개로 가입 / 다른 /64 | 4번째 429 `signup-ip-limit` / 정상, DB에 IPv6 원문 없음. 묶음 규칙(생략형·대소문자·영역 표시·IPv4 대응 주소)은 단위 시험 `tests/unit/ip.test.ts` |
| R-4a | `/api/health` | `signingKey: secret`(값 없음). 짧은 Secret → `invalid`·가입·로그인 503은 단위 시험 |

### 4-3. 관리자 워크플로 시험 (`tests/e2e-worker/admin.spec.ts`, 규칙 단위 시험 `tests/unit/publish.test.ts`)
| 확인 | 기대 |
|---|---|
| 비로그인 / 일반 사용자의 `/api/admin/guides`·`detail`·`audit`·결정 | 401 / 403. 쿠키·저장소에 `role=admin`을 넣어도 403 |
| 다른 출처·JSON 아님 | 403 `bad-origin` / 415 |
| 입력·규칙 | 모르는 동작 400, 본 적 없는 내용 판 409 `stale-content`, 초안 승인 409 `not-reviewable`, 사유 없는 반려 400, 501자 사유 400, 승인 안 된 글 취소 409, 같은 판 두 번 승인 409 |
| 기록 | `publications`에 결정·관리자 ID·내용 판, 감사 로그에 `guide-*`와 대상 글, 수정·삭제 경로(PUT·PATCH·DELETE) 404 |
| 검토용 원문 | 공개 전 글만(공개 글은 `null`) |
| 화면 | 원문 보기 → 사유 없이 반려 버튼 비활성 → 반려 → 승인 → 감사 기록 표, 일반 사용자 '권한 없음', 로그아웃 '로그인 필요' |
| 배포 게이트(로컬 D1) | 승인 기록 없는 공개 글 → 종료 1 / 모두 승인 → 통과 / 승인 취소 → 다시 종료 1, `publish:apply --dry-run`은 내릴 글을 알리고 파일은 그대로 |
| 목록 왕복(검토 L-1) | `BEGIN TRANSACTION;`·`COMMIT;`·주입 문자열이 든 원문을 배포와 같은 방법(`manifestSql` → `wrangler d1 execute --file`)으로 올려 되읽으면 원문 그대로 |
| 본문 형식·예산(L-4·L-5) | 결정 API에 `null`·배열·문자열 본문 400, 관리자 결정이 계정 하루 쓰기 예산에 듦 |
| 처음 한 번 승인 이관(`tests/e2e-worker/bootstrap.spec.ts`, 새 빈 로컬 D1) | `0003` 없음·관리자 아님·승인 표시가 '관리자' 아님 → 거절, `--yes` 없으면 쓰지 않음, 공개 글만(검토 중 제외) 넣고 되읽어 일치·감사 기록, 두 번째 거절, 이관 뒤 게이트 통과·`publish:apply` 변경 없음 |
| 배포 경로 방어(M-2·L-6, `tests/unit/deploy-guard.test.ts`) | `GUIDES_DIR`·`OUT_DIR`가 있으면 `npm run deploy`가 원격 전에 멈춤, 배포 빌드는 게이트 통과 기록 없음·다른 글 폴더·게이트 뒤 변경이면 실패, `--record`는 운영 기준만 |

패스키 이름·신호 시험(`tests/e2e-worker/passkey-signals.spec.ts`, 단위 `tests/unit/passkey-name.test.ts`): 가입 옵션 `user.name`·`displayName` = 구별 이름, 내 공간에 같은 이름, 로그인 성공 → 본인 패스키 목록·이름 신호, 삭제 → 빈 목록, 지운 계정 패스키 로그인 → 그 ID로 `signalUnknownCredential`, 가입 거절 → 방금 만든 ID, 연결 끊김·이미 처리됨 → 신호 없음, Signal API 없는 브라우저 → 흐름 그대로·오류 0.

흐름 시험(`tests/e2e-worker/account.spec.ts`): 가입·합치기·두 기기 동기화·로그아웃·재로그인·내보내기·계정 삭제·복제 패스키 거부·'이 브라우저 데이터 삭제'가 서버 기록을 지우지 않음, 서버 배포의 404·보안 헤더.

빌드 검사(모든 빌드, `scripts/verify-build.mjs`): 산출물·Worker 번들에 비밀 키·토큰 패턴 0건, 페이지·검색 인덱스·사이트맵에 비공개 문서 0건, noindex 페이지 사이트맵 제외. Worker 빌드는 추가로 `preview_urls: false`·`SITE_ORIGIN`·Cron 설정 검사(`--deploy`면 `SITE_URL`과 일치). 서버 경로 단위 시험: `tests/unit/server-api.test.ts`.

## 5. 위협 모델 (요약)
| 위협 | 대상 | 대응 | 검증 |
|---|---|---|---|
| 타 사용자 데이터 열람·수정 | 개인 표 | 세션 `user_id`로만 범위, 본문·주소 ID 무시, 복합 키(`user_id`, `id`) | §4-1-2·3 |
| 관리자 권한 상승 | 감사 기록·공개 승인 | 역할은 DB에서만, 가입은 항상 `user`, 지정 API 없음, 관리자 API마다 서버가 역할 확인 | §4-1-4·5·8, §4-3 |
| 승인 없는 공개·승인 뒤 바꿔치기 | 공개 가이드 | 승인은 내용 판 해시에 묶임, 배포 게이트가 공개 글마다 같은 판의 유효한 승인 기록 요구(없으면 빌드 중단), 결정은 추가만 | §4-3, `tests/unit/publish.test.ts` |
| CSRF | 상태 변경 API | 사이트 주소 Origin 일치 + JSON만 + `SameSite=Lax` | §4-1-6 |
| 세션 탈취·위조 | 쿠키 | `__Host-`·`HttpOnly`·`Secure`, DB에는 해시, 30일 만료, 로그아웃·모든 기기 로그아웃·삭제 시 폐기 | §4-1-7·8, §4-2 L-3 |
| 챌린지 재사용 | 패스키 확인 | 서명 쿠키 5분 + 성공 시 해시 기본 키(원자적) | §4-2 L-1 |
| 다른 호스트·옛 버전 | 패스키·운영 D1 | rpID·origin 설정값 고정, 다른 호스트 400, 버전 URL 끔 | §4-2 M-1, 빌드 검사 |
| 패스키 복제 | 자격 증명 | 서명 횟수 검사(뒤처지면 거부) | 흐름 시험 |
| 비용·가용성 악용 | Workers·D1 | 무료 플랜은 초과 시 과금 대신 오류. 익명 쓰기 0행, 가입·IP별 가입·인원·저장·쓰기 상한을 원자 예약(§2-1), 본문 상한, 선택 Turnstile·WAF | §4-2 H-1·L-4·R-1~R-3 |
| 비밀 키 유출 | 토큰·설정 | 배포 설정에 비밀 값 없음(세션은 해시, 서명 키는 D1), 빌드 후 키 패턴 검사 | 빌드 검사 |
| 미승인 콘텐츠 노출 | 초안·검토 중 | `published`만 빌드, 빌드 후 검사(Worker 번들 포함). 공개 전 원문은 D1 `guide_manifest`에만, 관리자 API로만 | 빌드 검사, §4-3 |
| XSS | 내 프롬프트 | 텍스트로만 렌더링(React), 사이트 CSP, API CSP `default-src 'none'` | 기존 E2E |
| 실습 코드의 상위 문서 접근 | 코드 실습 | `sandbox="allow-scripts"`, `srcdoc`+CSP, `postMessage` 출처 검사 | 기존 E2E |
| 공급망 | npm 의존성 | lockfile, 정확한 버전 고정, 의존성 최소(SimpleWebAuthn·Cloudflare 어댑터·wrangler) | `npm audit` |
| 계정 분실 | 패스키 | 기기 2대 이상 권장 안내, 계정 데이터 내보내기, 모든 기기에서 로그아웃, 로그인 없는 로컬 모드 | 화면 안내 |

알려진 한계: 여러 기기에서 **동시에** 같은 종류(예: 즐겨찾기)를 고치면 마지막에 저장한 기기의 목록이 남는다(종류별 교체). 판 번호로 다른 기기의 변경을 알아채면 다음 페이지에서 전체를 다시 받는다. 동기화된 패스키(iCloud·Google)는 서명 횟수 0을 보내 복제 검사가 사실상 꺼진다. 실제 Workers의 CPU 시간은 배포 후 Workers Logs로 확인해야 한다(로컬 측정은 `docs/status/dev.md` (6) M-2).

## 6. 개인정보 최소화·보관 기간
- 수집: 표시 이름(필수, 다른 사람에게 보이지 않음), 패스키 공개키·사용 시각, 즐겨찾기, 학습 진도, 내 프롬프트, 계정별 오늘 쓰기 횟수, 가입 때 IP의 하루 가명별 가입 수. 이메일·비밀번호·원문 IP·User-Agent는 저장하지 않는다. Turnstile을 켜면 가입 때 봇 확인 토큰과 IP가 Cloudflare(siteverify)로 간다.
- 사용자 권리: 내 공간에서 계정 데이터 JSON 내보내기, 모든 기기에서 로그아웃, 계정 즉시 삭제. 이 브라우저 기록 내보내기·삭제는 따로 있다.
- 고지: 내 공간 계정 칸과 개인정보 안내 페이지(`/privacy/`)에 저장 항목·위치·보관 기간·삭제 방법·외부 처리자(Cloudflare)를 적는다.

| 항목 | 보관 기간 **(2026-11-26 사용자 확정)** | 삭제 방법 |
|---|---|---|
| 계정·패스키·즐겨찾기·진도·내 프롬프트 | 계정을 삭제할 때까지 | 계정 삭제 즉시 |
| 세션 | 30일(로그아웃·모든 기기 로그아웃 시 즉시) | 만료분은 정기 정리(하루 1번) |
| 가입·로그인 챌린지(이름 포함) | 5분, **서명 쿠키에만**(DB 저장 없음) | 쿠키 만료 |
| 사용한 챌린지 해시 | 10분 | 정기 정리 |
| 감사 기록(가입·로그인·모든 기기 로그아웃·계정 삭제의 시각과 계정 ID) | **1년**(`AUDIT_RETENTION_DAYS`, 30일 이상) — 계정 삭제 후에도 이 기간 동안 남음 | 정기 정리 |
| IP의 하루 가명별 가입 수(원문 IP 없음) | 7일 | 정기 정리 |
| 일별 사용량(합계 숫자, 개인정보 없음) | 7일 | 정기 정리 |
| D1 Time Travel(Cloudflare 자동 복원 기록) | 7일(무료) | Cloudflare가 자동 삭제 |
| 공개 승인 기록(`publications`: 글·결정·내용 판·관리자 ID와 표시 이름·사유·시각) | **계속 보관**(공개된 글의 근거, 배포 게이트가 씀) — 관리자 계정을 지워도 남음. 관리자에게만 해당 | 지우는 API 없음. 필요하면 운영자가 DB에서(근거가 사라진 공개 글은 다음 배포에서 막힘) |
| 가이드 목록·검토용 원문(`guide_manifest`) | 다음 배포 때 통째로 바뀜(공개된 글의 원문은 두지 않음) | 배포 |
| 운영자 PC의 D1 백업 파일(위 모든 항목 포함) | **30일 (2026-11-26 사용자 확정)**. 계정을 삭제한 사용자의 데이터도 백업에는 이 기간 남음 | 백업할 때와 주 1회 점검의 `npm run backup -- --prune-only`로 지난 것 삭제(`--keep-days`). 정리 사이에 며칠 더 남을 수 있음(주 1회면 최대 약 37일, B 검토 B-L1) |
